import asyncio
import uuid
import json
import httpx
import websockets
from database import settings


BASE = settings.comfyui_url

GENERATION_TIMEOUT = 600.0  # seconds


def _txt2img_workflow(
    prompt: str,
    negative: str,
    width: int,
    height: int,
    steps: int,
    cfg: float,
    seed: int,
    checkpoint: str,
) -> dict:
    return {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "cfg": cfg,
                "denoise": 1,
                "latent_image": ["5", 0],
                "model": ["4", 0],
                "negative": ["7", 0],
                "positive": ["6", 0],
                "sampler_name": "euler",
                "scheduler": "normal",
                "seed": seed,
                "steps": steps,
            },
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": checkpoint},
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"batch_size": 1, "height": height, "width": width},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"clip": ["4", 1], "text": prompt},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"clip": ["4", 1], "text": negative},
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "picinsta", "images": ["8", 0]},
        },
    }


async def queue_prompt(workflow: dict) -> tuple[str, str]:
    """Returns (prompt_id, client_id)."""
    client_id = str(uuid.uuid4())
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{BASE}/prompt",
            json={"prompt": workflow, "client_id": client_id},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["prompt_id"], client_id


async def get_history(prompt_id: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{BASE}/history/{prompt_id}", timeout=10)
        resp.raise_for_status()
        return resp.json()


async def get_image_bytes(
    filename: str, subfolder: str = "", folder_type: str = "output"
) -> bytes:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{BASE}/view",
            params={"filename": filename, "subfolder": subfolder, "type": folder_type},
            timeout=30,
        )
        resp.raise_for_status()
        return resp.content


async def wait_for_completion(prompt_id: str, client_id: str) -> list[str]:
    """Stream WebSocket until the prompt finishes, return output image filenames."""
    ws_url = BASE.replace("http://", "ws://").replace("https://", "wss://")

    async def _listen(ws):
        async for raw in ws:
            if isinstance(raw, bytes):
                continue
            msg = json.loads(raw)
            if msg.get("type") == "executing" and msg["data"].get("node") is None:
                return

    async with websockets.connect(f"{ws_url}/ws?clientId={client_id}") as ws:
        await asyncio.wait_for(_listen(ws), timeout=GENERATION_TIMEOUT)

    history = await get_history(prompt_id)
    images = []
    for node_output in history.get(prompt_id, {}).get("outputs", {}).values():
        for img in node_output.get("images", []):
            images.append(img["filename"])
    return images


async def list_checkpoints() -> list[str]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{BASE}/object_info/CheckpointLoaderSimple", timeout=10
        )
        resp.raise_for_status()
        data = resp.json()
        return data["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]


async def system_stats() -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{BASE}/system_stats", timeout=5)
        resp.raise_for_status()
        return resp.json()
