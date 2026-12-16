#!/usr/bin/env bash
# =============================================================================
# One-Command WSL2 (Ubuntu + WSLg GUI) Installer for WSN-Fog-SLM-JEV
# - Copies/syncs project to ~/wsn-fog-slm-jev (clean ASCII ext4 path required by
#   Contiki-NG make/gcc and ~10x faster than /mnt/c)
# - Installs Python venv, CMake, GCC, Tkinter (WSLg GUI), and OpenJDK 21 (for
#   native Cooja GUI without needing Docker inside WSL2!)
# - Creates .venv, installs requirements.txt + llama-cpp-python, and downloads
#   Qwen2.5-0.5B-Instruct (Q4_K_M) GGUF model (~491 MB)
# - Clones Contiki-NG and builds Cooja (cooja.jar) natively
# =============================================================================
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${WSL_PROJECT_DIR:-$HOME/wsn-fog-slm-jev}"

echo "============================================================"
echo " WSN-Fog-SLM-JEV | WSL2 + WSLg GUI Automated Setup"
echo " Source : $SRC_DIR"
echo " Target : $TARGET_DIR"
echo "============================================================"

echo "[1/5] Installing Ubuntu system packages (requires sudo password once)..."
sudo apt-get update
sudo apt-get install -y \
  build-essential cmake pkg-config git curl rsync \
  python3-venv python3-pip python3-dev python3-tk \
  openjdk-21-jdk ant

# Sync workspace to ~/wsn-fog-slm-jev if running from /mnt/c (avoids spaces/Greek path issues in GNU Make)
if [ "$SRC_DIR" != "$TARGET_DIR" ]; then
  echo "[2/5] Syncing project to native Linux ext4 filesystem ($TARGET_DIR)..."
  mkdir -p "$TARGET_DIR"
  rsync -a --delete \
    --exclude '.venv/' \
    --exclude 'contiki-ng/' \
    --exclude 'models/' \
    --exclude '.gradle/' \
    --exclude '__pycache__/' \
    --exclude '*.pdf' \
    --exclude '*.docx' \
    --exclude '*.pptx' \
    --exclude '*.zip' \
    "$SRC_DIR/" "$TARGET_DIR/"
else
  echo "[2/5] Already inside native workspace ($TARGET_DIR)."
fi

cd "$TARGET_DIR"
chmod +x scripts/*.sh

# Create /home/user/workspace symlink so Cooja MRM AreaViewer floorplan paths work identically in native WSL & Docker
sudo mkdir -p /home/user
sudo ln -sfn "$TARGET_DIR" /home/user/workspace

echo "[3/5] Creating Python virtual environment (.venv) & installing packages..."
if [ ! -x ".venv/bin/python" ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install --upgrade pip wheel setuptools
.venv/bin/pip install -r requirements.txt

echo "[4/5] Checking quantized SLM Qwen2.5-0.5B-Instruct (Q4_K_M)..."
mkdir -p models
if [ ! -f "models/qwen2.5-0.5b-instruct-q4_k_m.gguf" ]; then
  .venv/bin/python -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='Qwen/Qwen2.5-0.5B-Instruct-GGUF', filename='qwen2.5-0.5b-instruct-q4_k_m.gguf', local_dir='models')"
else
  echo "  -> Model already exists in models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
fi

echo "[5/5] Setting up Contiki-NG & building Cooja Simulator (native WSLg GUI)..."
if [ ! -d "contiki-ng/tools/cooja" ]; then
  git clone --depth 1 --recurse-submodules https://github.com/contiki-ng/contiki-ng.git
fi

if [ ! -f "contiki-ng/tools/cooja/build/libs/cooja.jar" ]; then
  (cd contiki-ng/tools/cooja && ./gradlew jar)
else
  echo "  -> Cooja JAR already built."
fi

# Link wsn/COOJA.testlog -> contiki-ng/tools/cooja/COOJA.testlog for seamless live --follow streaming
touch contiki-ng/tools/cooja/COOJA.testlog
ln -sfn "$TARGET_DIR/contiki-ng/tools/cooja/COOJA.testlog" "$TARGET_DIR/wsn/COOJA.testlog"

echo ""
echo "============================================================"
echo " SETUP COMPLETE!"
echo " Launch the Graphical Control Center (WSLg GUI) anytime with:"
echo "   cd $TARGET_DIR && ./scripts/run_wsl_gui.sh"
echo "============================================================"
