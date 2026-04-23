FROM python:3.11-slim AS base

WORKDIR /app
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Optional model bundle: place files in ./comfyui_models before build.
COPY comfyui_models/ /tmp/comfyui_models/
RUN mkdir -p /opt/ComfyUI/models/vae /opt/ComfyUI/models/clip /opt/ComfyUI/models/unet \
	&& if [ -f /tmp/comfyui_models/ae.safetensors ]; then cp /tmp/comfyui_models/ae.safetensors /opt/ComfyUI/models/vae/ae.safetensors; fi \
	&& if [ -f /tmp/comfyui_models/qwen_3_4b.safetensors ]; then cp /tmp/comfyui_models/qwen_3_4b.safetensors /opt/ComfyUI/models/clip/qwen_3_4b.safetensors; fi \
	&& if [ -f /tmp/comfyui_models/z_image_turbo_bf16.safetensors ]; then cp /tmp/comfyui_models/z_image_turbo_bf16.safetensors /opt/ComfyUI/models/unet/z_image_turbo_bf16.safetensors; fi

FROM base AS dev
# dev target: source mounted at runtime via compose volume

FROM base AS prod
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
