# ComfyUI Native Windows Setup with DirectML (Snapdragon X Elite / Adreno GPU)
# Run this script from PowerShell as a regular user (no admin needed)

$ErrorActionPreference = "Stop"
$InstallDir = "$env:USERPROFILE\ComfyUI-native"

Write-Host "=== ComfyUI Native DirectML Setup ===" -ForegroundColor Cyan
Write-Host "Install directory: $InstallDir"

# ---- Check for Python 3.10 / 3.11 (torch-directml requires <= 3.11) ----
$python = $null
foreach ($candidate in @("py -3.10", "py -3.11", "python3.10", "python3.11")) {
    try {
        $ver = & ($candidate.Split()[0]) ($candidate.Split()[1..99] + @("--version")) 2>&1
        if ($ver -match "3\.(10|11)") { $python = $candidate; break }
    } catch {}
}

if (-not $python) {
    Write-Host ""
    Write-Host "Python 3.10 or 3.11 not found." -ForegroundColor Yellow
    Write-Host "torch-directml requires Python <= 3.11. Please install from:" -ForegroundColor Yellow
    Write-Host "  https://www.python.org/downloads/release/python-31011/"
    Write-Host "  (Choose 'Windows installer (ARM64)' for Snapdragon)"
    Write-Host ""
    Write-Host "After installing Python 3.11, re-run this script."
    exit 1
}

Write-Host "Found Python: $python" -ForegroundColor Green

# ---- Create virtual environment ----
if (-not (Test-Path "$InstallDir\venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Cyan
    New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
    & ($python.Split()[0]) ($python.Split()[1..99] + @("-m", "venv", "$InstallDir\venv"))
} else {
    Write-Host "Virtual environment already exists, skipping creation." -ForegroundColor Gray
}

$pip = "$InstallDir\venv\Scripts\pip.exe"
$pythonExe = "$InstallDir\venv\Scripts\python.exe"

# ---- Clone ComfyUI ----
if (-not (Test-Path "$InstallDir\ComfyUI")) {
    Write-Host "Cloning ComfyUI..." -ForegroundColor Cyan
    git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git "$InstallDir\ComfyUI"
} else {
    Write-Host "ComfyUI already cloned, skipping." -ForegroundColor Gray
}

Set-Location "$InstallDir\ComfyUI"

# ---- Install torch + torch-directml ----
Write-Host "Installing PyTorch (CPU base) and torch-directml..." -ForegroundColor Cyan
& $pip install --upgrade pip
& $pip install torch torchvision torchaudio
& $pip install torch-directml

# ---- Install ComfyUI requirements ----
Write-Host "Installing ComfyUI requirements..." -ForegroundColor Cyan
& $pip install -r requirements.txt

# ---- Install custom nodes (same as Docker setup) ----
Write-Host "Installing custom nodes..." -ForegroundColor Cyan
if (-not (Test-Path "custom_nodes\ComfyUI_IPAdapter_plus")) {
    git clone --depth 1 https://github.com/cubiq/ComfyUI_IPAdapter_plus.git custom_nodes\ComfyUI_IPAdapter_plus
}
if (-not (Test-Path "custom_nodes\comfyui_controlnet_aux")) {
    git clone --depth 1 https://github.com/Fannovel16/comfyui_controlnet_aux.git custom_nodes\comfyui_controlnet_aux
    (Get-Content "custom_nodes\comfyui_controlnet_aux\requirements.txt") -replace "onnxruntime-gpu", "onnxruntime" |
        Set-Content "custom_nodes\comfyui_controlnet_aux\requirements.txt"
    & $pip install -r custom_nodes\comfyui_controlnet_aux\requirements.txt
}

# ---- Create symlinks to shared volumes ----
Write-Host "Linking model/output volumes from Docker setup..." -ForegroundColor Cyan
$repoRoot = "c:\Git\picinsta\volumes"
foreach ($link in @(
    @{ Link = "models";       Target = "$repoRoot\models" },
    @{ Link = "output";       Target = "$repoRoot\outputs" },
    @{ Link = "custom_nodes"; Target = "$repoRoot\custom_nodes" }
)) {
    if (-not (Test-Path $link.Link)) {
        New-Item -ItemType Junction -Path $link.Link -Target $link.Target | Out-Null
        Write-Host "  Linked $($link.Link) -> $($link.Target)" -ForegroundColor Gray
    }
}

# ---- Create run script ----
$runScript = @"
@echo off
call "$InstallDir\venv\Scripts\activate.bat"
cd /d "$InstallDir\ComfyUI"
python main.py --listen 0.0.0.0 --port 8187 --directml
"@
$runScript | Set-Content "$InstallDir\run-comfyui.bat"

Write-Host ""
Write-Host "=== Setup complete! ===" -ForegroundColor Green
Write-Host ""
Write-Host "To start ComfyUI with DirectML (Adreno GPU acceleration):"
Write-Host "  $InstallDir\run-comfyui.bat"
Write-Host ""
Write-Host "Or run manually:"
Write-Host "  & '$InstallDir\venv\Scripts\activate.ps1'"
Write-Host "  cd '$InstallDir\ComfyUI'"
Write-Host "  python main.py --listen 0.0.0.0 --port 8187 --directml"
Write-Host ""
Write-Host "ComfyUI will be available at http://localhost:8187"
Write-Host "Models/outputs are shared with your Docker setup in c:\Git\picinsta\volumes"
