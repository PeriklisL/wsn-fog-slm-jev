#!/usr/bin/env bash
# Launches Cooja Simulator GUI natively in WSL2 (WSLg) or via Docker fallback.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/.." && pwd)"
COOJA_DIR="$WORKSPACE/contiki-ng/tools/cooja"
COOJA_JAR="$COOJA_DIR/build/libs/cooja.jar"

export _JAVA_AWT_WM_NONREPARENTING=1
export DISPLAY="${DISPLAY:-:0}"

# Find Java 25+ (Gradle toolchain downloads JDK 25 into ~/.gradle/jdks, while system java may be 21)
JAVA_BIN=""
for candidate in \
  "$HOME"/.gradle/jdks/*25*/bin/java \
  "$HOME"/.gradle/jdks/*/bin/java \
  /usr/lib/jvm/java-25-*/bin/java; do
  if [ -x "$candidate" ]; then
    JAVA_BIN="$candidate"
    break
  fi
done
if [ -z "$JAVA_BIN" ] && command -v java >/dev/null 2>&1; then
  JAVA_BIN="$(command -v java)"
fi

# Default to 16-mote simulation.csc if no argument passed
ARGS=("$@")
if [ ${#ARGS[@]} -eq 0 ] && [ -f "$WORKSPACE/wsn/simulation.csc" ]; then
  ARGS=("$WORKSPACE/wsn/simulation.csc")
fi

# Prefer fast native WSLg Java execution when cooja.jar & java exist
if [ -n "$JAVA_BIN" ] && [ -f "$COOJA_JAR" ]; then
  JAVA_HOME_DIR="$(cd "$(dirname "$JAVA_BIN")/.." && pwd)"
  export JAVA_HOME="$JAVA_HOME_DIR"
  export PATH="$JAVA_HOME_DIR/bin:$PATH"
  echo "Launching Native Cooja Simulator GUI on WSLg (DISPLAY=$DISPLAY, Java=$JAVA_BIN)..."
  cd "$COOJA_DIR" || exit 1
  exec "$JAVA_BIN" -Xshare:off -Xmx2G -jar "$COOJA_JAR" "${ARGS[@]}"
fi

echo "Launching Cooja Simulator via Contiki-NG Container..."
"$SCRIPT_DIR/run_contiki.sh" bash -c "cd /home/user/contiki-ng/tools/cooja && java -Xshare:off -jar build/libs/cooja.jar $*"
