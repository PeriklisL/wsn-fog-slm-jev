#!/usr/bin/env bash
# Launches Cooja Simulator GUI natively in WSL2 (WSLg) or via Docker fallback.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/.." && pwd)"
COOJA_DIR="$WORKSPACE/contiki-ng/tools/cooja"
COOJA_JAR="$COOJA_DIR/build/libs/cooja.jar"

export _JAVA_AWT_WM_NONREPARENTING=1
export DISPLAY="${DISPLAY:-:0}"

# Default to 16-mote simulation.csc if no argument passed
ARGS=("$@")
if [ ${#ARGS[@]} -eq 0 ] && [ -f "$WORKSPACE/wsn/simulation.csc" ]; then
  ARGS=("$WORKSPACE/wsn/simulation.csc")
fi

# Prefer fast native WSLg Java execution when cooja.jar & java exist
if command -v java >/dev/null 2>&1 && [ -f "$COOJA_JAR" ]; then
  echo "Launching Native Cooja Simulator GUI on WSLg (DISPLAY=$DISPLAY)..."
  cd "$COOJA_DIR" || exit 1
  exec java -Xshare:off -Xmx2G -jar "$COOJA_JAR" "${ARGS[@]}"
fi

echo "Launching Cooja Simulator via Contiki-NG Container..."
"$SCRIPT_DIR/run_contiki.sh" bash -c "cd /home/user/contiki-ng/tools/cooja && java -Xshare:off -jar build/libs/cooja.jar $*"
