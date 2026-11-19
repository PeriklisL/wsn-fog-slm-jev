#!/usr/bin/env bash
# Script to launch Cooja Simulator GUI

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Launching Cooja Simulator..."
"$SCRIPT_DIR/run_contiki.sh" bash -c "cd /home/user/contiki-ng/tools/cooja && java -jar build/libs/cooja.jar $*"
