import logging
import random
from pathlib import Path
from typing import Annotated

from contextlib import asynccontextmanager

from fastapi import FastAPI, APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func, text, update
from sqlalchemy.orm import selectinload

from database import engine, get_db, Base, settings
from models import Character, Session, Generation
import comfyui_client as comfy
from auth import verify_credentials, create_token, get_current_user

log = logging.getLogger(__name__)

OUTPUTS_DIR = Path("outputs")
SESSIONS_DIR = Path("sessions")
REF_IMAGES_DIR = SESSIONS_DIR / "reference_images"

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_QUEUED_GENERATIONS = 20

# Must exist before StaticFiles is instantiated below
OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    REF_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        if "sqlite" in settings.database_url:
            await conn.execute(text("PRAGMA journal_mode=WAL"))
        await conn.run_sync(Base.metadata.create_all)
        # Background tasks don't survive restarts — mark orphaned jobs as failed
        # so the queue reflects reality and users can resubmit.
        await conn.execute(
            update(Generation)
            .where(Generation.status.in_(["queued", "running"]))
            .values(status="error")
        )
    yield


app = FastAPI(title="PicInsta API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directory is guaranteed to exist by lifespan, so this mount always succeeds
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")

# All data routes are mounted on this router — the dependency enforces auth.
protected = APIRouter(dependencies=[Depends(get_current_user)])


@app.get("/")
async def root():
    return {"name": "PicInsta API", "docs": "/docs", "health": "/health"}


@app.get("/health")
async def health():
    return {"status": "ok"}


# ── Auth ─────────────────────────────────────────────────────────────────────


class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/auth/login")
async def login(body: LoginRequest):
    if not verify_credentials(body.username, body.password):
        raise HTTPException(401, "Invalid credentials")
    return {"token": create_token()}


# ── Schemas ──────────────────────────────────────────────────────────────────


class CharacterCreate(BaseModel):
    name: str
    description: str = ""
    trigger_words: str = ""
    default_negative: str = ""


class SessionCreate(BaseModel):
    name: str
    character_id: int | None = None


class GenerateRequest(BaseModel):
    session_id: int
    prompt: str
    negative_prompt: str = ""
    width: int = Field(512, ge=64, le=2048)
    height: int = Field(512, ge=64, le=2048)
    steps: int = Field(20, ge=1, le=150)
    cfg: float = Field(7.0, ge=1.0, le=30.0)
    seed: int = Field(-1, ge=-1, le=2**32 - 1)
    checkpoint: str = "v1-5-pruned-emaonly.ckpt"

    @field_validator("checkpoint")
    @classmethod
    def _no_path_traversal(cls, v: str) -> str:
        if "/" in v or "\\" in v or ".." in v:
            raise ValueError("Invalid checkpoint name")
        return v


# ── Characters ────────────────────────────────────────────────────────────────


@protected.get("/characters")
async def list_characters(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(Character).order_by(desc(Character.created_at)))
    return result.scalars().all()


@protected.post("/characters", status_code=201)
async def create_character(
    body: CharacterCreate, db: Annotated[AsyncSession, Depends(get_db)]
):
    char = Character(**body.model_dump())
    db.add(char)
    await db.commit()
    await db.refresh(char)
    return char


@protected.post("/characters/{char_id}/reference-image")
async def upload_reference_image(
    char_id: int,
    file: Annotated[UploadFile, File()],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    char = await db.get(Character, char_id)
    if not char:
        raise HTTPException(404, "Character not found")

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(415, "Unsupported file type")

    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File too large (max 10 MB)")

    safe_name = Path(file.filename).name  # strip any directory components
    dest = REF_IMAGES_DIR / f"{char_id}_{safe_name}"
    dest.write_bytes(data)
    char.reference_image_path = str(dest)
    await db.commit()
    return {"path": str(dest)}


@protected.delete("/characters/{char_id}", status_code=204)
async def delete_character(char_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    char = await db.get(Character, char_id)
    if not char:
        raise HTTPException(404)
    await db.delete(char)
    await db.commit()


# ── Sessions ─────────────────────────────────────────────────────────────────


@protected.get("/sessions")
async def list_sessions(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(Session)
        .options(selectinload(Session.character))
        .order_by(desc(Session.created_at))
    )
    return result.scalars().all()


@protected.post("/sessions", status_code=201)
async def create_session(
    body: SessionCreate, db: Annotated[AsyncSession, Depends(get_db)]
):
    sess = Session(**body.model_dump())
    db.add(sess)
    await db.commit()
    await db.refresh(sess)
    return sess


@protected.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    sess = await db.get(Session, session_id)
    if not sess:
        raise HTTPException(404)
    await db.delete(sess)
    await db.commit()


# ── Generations ───────────────────────────────────────────────────────────────


@protected.get("/sessions/{session_id}/generations")
async def list_generations(
    session_id: int, db: Annotated[AsyncSession, Depends(get_db)]
):
    result = await db.execute(
        select(Generation)
        .where(Generation.session_id == session_id)
        .order_by(desc(Generation.created_at))
    )
    return result.scalars().all()


async def _run_generation(generation_id: int):
    from database import AsyncSessionLocal

    async with AsyncSessionLocal() as db:
        gen = await db.get(
            Generation, generation_id, options=[selectinload(Generation.session)]
        )
        if not gen:
            return
        try:
            seed = gen.params.get("seed", -1)
            if seed == -1:
                seed = random.randint(0, 2**32 - 1)

            workflow = comfy._txt2img_workflow(
                prompt=gen.prompt,
                negative=gen.negative_prompt,
                width=gen.params.get("width", 512),
                height=gen.params.get("height", 512),
                steps=gen.params.get("steps", 20),
                cfg=gen.params.get("cfg", 7.0),
                seed=seed,
                checkpoint=gen.params.get("checkpoint", "v1-5-pruned-emaonly.ckpt"),
            )
            prompt_id, client_id = await comfy.queue_prompt(workflow)
            gen.comfyui_prompt_id = prompt_id
            gen.status = "running"
            await db.commit()

            image_files = await comfy.wait_for_completion(prompt_id, client_id)
            gen.image_paths = image_files
            gen.status = "done"
        except Exception as exc:
            log.error("Generation %s failed: %s", generation_id, exc)
            gen.status = "error"
        await db.commit()


@protected.post("/generate", status_code=202)
async def generate(
    body: GenerateRequest,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    sess = await db.get(Session, body.session_id)
    if not sess:
        raise HTTPException(404, "Session not found")

    pending = await db.scalar(
        select(func.count(Generation.id)).where(
            Generation.status.in_(["queued", "running"])
        )
    )
    if pending >= MAX_QUEUED_GENERATIONS:
        raise HTTPException(429, "Generation queue is full, try again later")

    gen = Generation(
        session_id=body.session_id,
        prompt=body.prompt,
        negative_prompt=body.negative_prompt,
        params={
            "width": body.width,
            "height": body.height,
            "steps": body.steps,
            "cfg": body.cfg,
            "seed": body.seed,
            "checkpoint": body.checkpoint,
        },
        status="queued",
    )
    db.add(gen)
    await db.commit()
    await db.refresh(gen)

    background_tasks.add_task(_run_generation, gen.id)
    return gen


@protected.get("/generations/{gen_id}")
async def get_generation(gen_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    gen = await db.get(Generation, gen_id)
    if not gen:
        raise HTTPException(404)
    return gen


# ── ComfyUI passthrough ───────────────────────────────────────────────────────


@protected.get("/comfyui/checkpoints")
async def get_checkpoints():
    try:
        return await comfy.list_checkpoints()
    except Exception:
        return []


@protected.get("/comfyui/status")
async def comfyui_status():
    try:
        return {"online": True, **(await comfy.system_stats())}
    except Exception:
        return {"online": False}


app.include_router(protected)
