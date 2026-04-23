# PicInsta API

A FastAPI backend that bridges a front-end client with a local [ComfyUI](https://github.com/comfyanonymous/ComfyUI) instance to generate AI images. It manages **characters** (reusable LoRA-style subject definitions), **sessions** (grouped generation histories), and **generations** (individual image jobs).

## Features

- Async REST API built with FastAPI + SQLAlchemy (async)
- SQLite database (easily swappable via `DATABASE_URL`)
- Background image generation via ComfyUI's WebSocket API
- Reference image uploads per character
- Static file serving for generated outputs
- Docker support with separate `dev` and `prod` build targets

## Requirements

- Python 3.11+
- A running [ComfyUI](https://github.com/comfyanonymous/ComfyUI) instance (default: `http://comfyui:8188`)

### Required ComfyUI models

Make sure these model files are installed in your ComfyUI models directory before running generations:

- `ae.safetensors`
- `qwen_3_4b.safetensors`
- `z_image_turbo_bf16.safetensors`

To include them in this API Docker image, place them in `./comfyui_models/` before building:

- `comfyui_models/ae.safetensors`
- `comfyui_models/qwen_3_4b.safetensors`
- `comfyui_models/z_image_turbo_bf16.safetensors`

Typical locations (depending on node/workflow expectations):

- `ComfyUI/models/vae/ae.safetensors`
- `ComfyUI/models/clip/qwen_3_4b.safetensors`
- `ComfyUI/models/unet/z_image_turbo_bf16.safetensors`

## Setup

### Local (without Docker)

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

### Docker (dev)

```bash
docker build --target dev -t picinsta-api .
docker run -p 8000:8000 -v $(pwd):/app picinsta-api uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### Docker (prod)

```bash
docker build --target prod -t picinsta-api .
docker run -p 8000:8000 picinsta-api
```

## Configuration

Settings are loaded from environment variables or a `.env` file:

| Variable       | Default                                      | Description                    |
| -------------- | -------------------------------------------- | ------------------------------ |
| `COMFYUI_URL`  | `http://comfyui:8188`                        | Base URL of the ComfyUI server |
| `DATABASE_URL` | `sqlite+aiosqlite:///./sessions/picinsta.db` | SQLAlchemy async database URL  |

## API Overview

Interactive docs are available at `http://localhost:8000/docs` after starting the server.

### Characters

| Method | Endpoint                                | Description              |
| ------ | --------------------------------------- | ------------------------ |
| GET    | `/characters`                           | List all characters      |
| POST   | `/characters`                           | Create a character       |
| POST   | `/characters/{char_id}/reference-image` | Upload a reference image |
| DELETE | `/characters/{char_id}`                 | Delete a character       |

**Create character body:**

```json
{
  "name": "Alice",
  "description": "A futuristic explorer",
  "trigger_words": "alice_v1",
  "default_negative": "blurry, low quality"
}
```

### Sessions

| Method | Endpoint         | Description       |
| ------ | ---------------- | ----------------- |
| GET    | `/sessions`      | List all sessions |
| POST   | `/sessions`      | Create a session  |
| DELETE | `/sessions/{id}` | Delete a session  |

**Create session body:**

```json
{
  "name": "Sci-fi portraits",
  "character_id": 1
}
```

### Generations

| Method | Endpoint                             | Description                       |
| ------ | ------------------------------------ | --------------------------------- |
| POST   | `/generate`                          | Queue a new image generation      |
| GET    | `/sessions/{session_id}/generations` | List all generations in a session |

**Generate request body:**

```json
{
  "session_id": 1,
  "prompt": "a futuristic city at sunset",
  "negative_prompt": "blurry",
  "width": 512,
  "height": 512,
  "steps": 20,
  "cfg": 7.0,
  "seed": -1,
  "checkpoint": "v1-5-pruned-emaonly.ckpt"
}
```

A seed of `-1` picks a random seed at runtime. The job is processed in the background; poll the session's generations list to check `status` (`pending` → `running` → `done` | `error: …`).

### Outputs

Generated images are served as static files:

```
GET /outputs/<filename>
```

## Project Structure

```
.
├── main.py              # FastAPI app, routes, background tasks
├── models.py            # SQLAlchemy ORM models (Character, Session, Generation)
├── database.py          # Engine, session factory, settings
├── comfyui_client.py    # ComfyUI workflow builder & WebSocket client
├── requirements.txt
├── Dockerfile
├── outputs/             # Generated images (served as static files)
└── sessions/
    ├── picinsta.db      # SQLite database (auto-created)
    └── reference_images/
```
