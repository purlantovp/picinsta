import os
import random
import asyncio
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload

from database import engine, get_db, Base
from models import Character, Session, Generation
import comfyui_client as comfy

app = FastAPI(title="PicInsta API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

OUTPUTS_DIR = Path("outputs")
SESSIONS_DIR = Path("sessions")
REF_IMAGES_DIR = SESSIONS_DIR / "reference_images"


@app.get("/")
async def root():
    return {"name": "PicInsta API", "docs": "/docs", "health": "/health"}


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.on_event("startup")
async def startup():
    REF_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# Mount outputs as static files for the frontend
if OUTPUTS_DIR.exists():
    app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")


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
    width: int = 512
    height: int = 512
    steps: int = 20
    cfg: float = 7.0
    seed: int = -1
    checkpoint: str = "v1-5-pruned-emaonly.ckpt"


# ── Characters ────────────────────────────────────────────────────────────────


@app.get("/characters")
async def list_characters(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(select(Character).order_by(desc(Character.created_at)))
    return result.scalars().all()


@app.post("/characters", status_code=201)
async def create_character(
    body: CharacterCreate, db: Annotated[AsyncSession, Depends(get_db)]
):
    char = Character(**body.model_dump())
    db.add(char)
    await db.commit()
    await db.refresh(char)
    return char


@app.post("/characters/{char_id}/reference-image")
async def upload_reference_image(
    char_id: int,
    file: Annotated[UploadFile, File()],
    db: Annotated[AsyncSession, Depends(get_db)],
):
    char = await db.get(Character, char_id)
    if not char:
        raise HTTPException(404, "Character not found")
    dest = REF_IMAGES_DIR / f"{char_id}_{file.filename}"
    dest.write_bytes(await file.read())
    char.reference_image_path = str(dest)
    await db.commit()
    return {"path": str(dest)}


@app.delete("/characters/{char_id}", status_code=204)
async def delete_character(char_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    char = await db.get(Character, char_id)
    if not char:
        raise HTTPException(404)
    await db.delete(char)
    await db.commit()


# ── Sessions ─────────────────────────────────────────────────────────────────


@app.get("/sessions")
async def list_sessions(db: Annotated[AsyncSession, Depends(get_db)]):
    result = await db.execute(
        select(Session)
        .options(selectinload(Session.character))
        .order_by(desc(Session.created_at))
    )
    return result.scalars().all()


@app.post("/sessions", status_code=201)
async def create_session(
    body: SessionCreate, db: Annotated[AsyncSession, Depends(get_db)]
):
    sess = Session(**body.model_dump())
    db.add(sess)
    await db.commit()
    await db.refresh(sess)
    return sess


@app.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    sess = await db.get(Session, session_id)
    if not sess:
        raise HTTPException(404)
    await db.delete(sess)
    await db.commit()


# ── Generations ───────────────────────────────────────────────────────────────


@app.get("/sessions/{session_id}/generations")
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
            gen.status = f"error: {exc}"
        await db.commit()


@app.post("/generate", status_code=202)
async def generate(
    body: GenerateRequest,
    background_tasks: BackgroundTasks,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    sess = await db.get(Session, body.session_id)
    if not sess:
        raise HTTPException(404, "Session not found")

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


@app.get("/generations/{gen_id}")
async def get_generation(gen_id: int, db: Annotated[AsyncSession, Depends(get_db)]):
    gen = await db.get(Generation, gen_id)
    if not gen:
        raise HTTPException(404)
    return gen


# ── ComfyUI passthrough ───────────────────────────────────────────────────────


@app.get("/comfyui/checkpoints")
async def get_checkpoints():
    try:
        return await comfy.list_checkpoints()
    except Exception:
        return []


@app.get("/comfyui/status")
async def comfyui_status():
    try:
        return {"online": True, **(await comfy.system_stats())}
    except Exception:
        return {"online": False}
