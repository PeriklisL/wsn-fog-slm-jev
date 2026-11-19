#!/usr/bin/env bash
# Script to launch Contiki-NG Docker environment with Cooja GUI support

WORKSPACE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Allow local connections to X11 for Cooja GUI
xhost +local:docker >/dev/null 2>&1 || xhost +local:root >/dev/null 2>&1 || true

echo "=================================================="
echo " Launching Contiki-NG Container"
echo " Host workspace: $WORKSPACE"
echo " Contiki-NG:     $WORKSPACE/contiki-ng"
echo "=================================================="

TTY_FLAG=""
if [ -t 0 ]; then
  TTY_FLAG="-t"
fi

mkdir -p "$WORKSPACE/.gradle"

if groups | grep -q "\bdocker\b"; then
    exec docker run --privileged --sysctl net.ipv6.conf.all.disable_ipv6=0 \
      -v "$WORKSPACE/contiki-ng":/home/user/contiki-ng \
      -v "$WORKSPACE":/home/user/workspace \
      -v "$WORKSPACE/.gradle":/home/user/.gradle \
      -v /tmp/.X11-unix:/tmp/.X11-unix \
      -e DISPLAY="$DISPLAY" \
      -w /home/user/contiki-ng \
      -i $TTY_FLAG contiker/contiki-ng "$@"
else
    exec sg docker -c "docker run --privileged --sysctl net.ipv6.conf.all.disable_ipv6=0 \
      -v '$WORKSPACE/contiki-ng':/home/user/contiki-ng \
      -v '$WORKSPACE':/home/user/workspace \
      -v '$WORKSPACE/.gradle':/home/user/.gradle \
      -v /tmp/.X11-unix:/tmp/.X11-unix \
      -e DISPLAY='$DISPLAY' \
      -w /home/user/contiki-ng \
      -i $TTY_FLAG contiker/contiki-ng $(printf '%q ' "$@")"
fi
