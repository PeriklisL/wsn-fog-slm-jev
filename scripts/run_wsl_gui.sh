#!/usr/bin/env bash
# Launches the WSLg Desktop Graphical Control Center for WSN-Fog-SLM-JEV
set -euo pipefail

SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${WSL_PROJECT_DIR:-$HOME/wsn-fog-slm-jev}"

# If invoked from /mnt/c/... and ~/wsn-fog-slm-jev is already set up, sync code changes and run from native ext4
if [ "$SRC_DIR" != "$TARGET_DIR" ] && [ -x "$TARGET_DIR/.venv/bin/python" ]; then
  rsync -a \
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
  WORK_DIR="$TARGET_DIR"
elif [ -x "$SRC_DIR/.venv/bin/python" ]; then
  WORK_DIR="$SRC_DIR"
else
  echo "First-time WSL setup has not run yet. Running scripts/setup_wsl.sh now..."
  bash "$SRC_DIR/scripts/setup_wsl.sh"
  WORK_DIR="$TARGET_DIR"
fi

export DISPLAY="${DISPLAY:-:0}"
export _JAVA_AWT_WM_NONREPARENTING=1

cd "$WORK_DIR"
exec "$WORK_DIR/.venv/bin/python" "$WORK_DIR/scripts/wsl_gui_launcher.py"
