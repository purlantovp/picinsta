# CPU-only base — swap for nvidia/cuda:12.1.0-cudnn8-runtime-ubuntu22.04 for GPU
FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    git curl ffmpeg libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git

WORKDIR /app/ComfyUI

# CPU torch — replace index URL for CUDA: https://download.pytorch.org/whl/cu121
RUN pip install --no-cache-dir torch torchvision torchaudio \
    --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir -r requirements.txt

# Install popular custom nodes for character consistency
RUN git clone --depth 1 https://github.com/cubiq/ComfyUI_IPAdapter_plus.git \
    custom_nodes/ComfyUI_IPAdapter_plus && \
    git clone --depth 1 https://github.com/Fannovel16/comfyui_controlnet_aux.git \
    custom_nodes/comfyui_controlnet_aux && \
    sed -i 's/onnxruntime-gpu/onnxruntime/g' custom_nodes/comfyui_controlnet_aux/requirements.txt && \
    pip install --no-cache-dir -r custom_nodes/comfyui_controlnet_aux/requirements.txt

EXPOSE 8188

CMD python main.py $COMFYUI_ARGS
