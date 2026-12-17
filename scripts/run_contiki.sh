#!/usr/bin/env bash
# Script to launch Contiki-NG environment (supports WSLg X11/Wayland GUI & Docker)

WORKSPACE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Allow local connections to X11 for Cooja GUI when xhost is installed
if command -v xhost >/dev/null 2>&1; then
  xhost +local:docker >/dev/null 2>&1 || xhost +local:root >/dev/null 2>&1 || true
fi

# Fix Java Swing blank window rendering on WSLg / non-reparenting WMs
export _JAVA_AWT_WM_NONREPARENTING=1

# If native Contiki-NG + Cooja is installed in WSL2 and Docker is absent, run natively!
if ! command -v docker >/dev/null 2>&1 && [ -d "$WORKSPACE/contiki-ng" ]; then
  for jdk_bin in "$HOME"/.gradle/jdks/*25*/bin "$HOME"/.gradle/jdks/*/bin /usr/lib/jvm/java-25-*/bin; do
    if [ -x "$jdk_bin/java" ]; then
      export JAVA_HOME="$(cd "$jdk_bin/.." && pwd)"
      export PATH="$jdk_bin:$PATH"
      break
    fi
  done
  echo "=================================================="
  echo " Running natively in WSL2 / Linux (No Docker needed)"
  echo " Workspace : $WORKSPACE"
  echo " DISPLAY   : ${DISPLAY:-unset}"
  echo "=================================================="
  if [ "${1:-}" = "bash" ] && [ "${2:-}" = "-c" ] && [ $# -ge 3 ]; then
    CMD_STR="$3"
  else
    CMD_STR="$*"
  fi
  CMD_STR="${CMD_STR//\/home\/user\/contiki-ng/$WORKSPACE/contiki-ng}"
  CMD_STR="${CMD_STR//\/home\/user\/workspace/$WORKSPACE}"
  CMD_STR="${CMD_STR//\/workspace/$WORKSPACE}"
  cd "$WORKSPACE/contiki-ng" || exit 1
  exec bash -c "$CMD_STR"
fi

echo "=================================================="
echo " Launching Contiki-NG Docker Container"
echo " Host workspace: $WORKSPACE"
echo " Contiki-NG:     $WORKSPACE/contiki-ng"
echo "=================================================="

TTY_FLAG=""
if [ -t 0 ]; then
  TTY_FLAG="-t"
fi

mkdir -p "$WORKSPACE/.gradle"

WSLG_ARGS=()
if [ -d "/mnt/wslg" ]; then
  WSLG_ARGS+=(-v /mnt/wslg:/mnt/wslg -e WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}" -e XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/mnt/wslg/runtime-dir}" -e PULSE_SERVER="${PULSE_SERVER:-/mnt/wslg/PulseServer}")
fi

if groups | grep -q "\bdocker\b"; then
  exec docker run --privileged --sysctl net.ipv6.conf.all.disable_ipv6=0 \
    -v "$WORKSPACE/contiki-ng":/home/user/contiki-ng \
    -v "$WORKSPACE":/home/user/workspace \
    -v "$WORKSPACE/.gradle":/home/user/.gradle \
    -v /tmp/.X11-unix:/tmp/.X11-unix \
    "${WSLG_ARGS[@]}" \
    -e DISPLAY="${DISPLAY:-:0}" \
    -e _JAVA_AWT_WM_NONREPARENTING=1 \
    -w /home/user/contiki-ng \
    -i $TTY_FLAG contiker/contiki-ng "$@"
else
  exec sg docker -c "docker run --privileged --sysctl net.ipv6.conf.all.disable_ipv6=0 \
    -v '$WORKSPACE/contiki-ng':/home/user/contiki-ng \
    -v '$WORKSPACE':/home/user/workspace \
    -v '$WORKSPACE/.gradle':/home/user/.gradle \
    -v /tmp/.X11-unix:/tmp/.X11-unix \
    -e DISPLAY='${DISPLAY:-:0}' \
    -e _JAVA_AWT_WM_NONREPARENTING=1 \
    -w /home/user/contiki-ng \
    -i $TTY_FLAG contiker/contiki-ng $(printf '%q ' "$@")"
fi
