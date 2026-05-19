# ROCm base for AMD GPU support (Vega/RDNA)
FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    python3.11 python3.11-dev python3.11-venv python3-pip \
    git curl ffmpeg libgl1 libglib2.0-0 \
    && ln -sf /usr/bin/python3.11 /usr/local/bin/python3 \
    && ln -sf /usr/bin/python3.11 /usr/local/bin/python \
    && curl -sS https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py \
    && python3.11 /tmp/get-pip.py \
    && rm -f /tmp/get-pip.py \
    && python3.11 -m pip install --no-cache-dir --upgrade pip setuptools wheel \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git

WORKDIR /app/ComfyUI

# PyTorch with ROCm 6.3 — bundled HIP runtime, no extra ROCm install needed
RUN python3.11 -m pip install --no-cache-dir torch torchvision torchaudio \
    --index-url https://download.pytorch.org/whl/rocm6.3

RUN python3.11 -m pip install --no-cache-dir -r requirements.txt

# Newer ComfyUI startup paths import SQLAlchemy-backed asset DB modules.
RUN python3.11 -m pip install --no-cache-dir sqlalchemy aiosqlite

# Install popular custom nodes for character consistency
RUN git clone --depth 1 https://github.com/cubiq/ComfyUI_IPAdapter_plus.git \
    custom_nodes/ComfyUI_IPAdapter_plus && \
    git clone --depth 1 https://github.com/Fannovel16/comfyui_controlnet_aux.git \
    custom_nodes/comfyui_controlnet_aux && \
    sed -i 's/onnxruntime-gpu/onnxruntime/g' custom_nodes/comfyui_controlnet_aux/requirements.txt && \
    python3.11 -m pip install --no-cache-dir -r custom_nodes/comfyui_controlnet_aux/requirements.txt

EXPOSE 8187

CMD rm -f /app/ComfyUI/user/comfyui.db.lock && python main.py $COMFYUI_ARGS
