#!/bin/bash
# TEMPORARY developer build with the TMST add-on on macOS and Linux
# (dev/build.py --help), as dev\build.cmd on Windows.
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
. "$(dirname "$0")/../setup/tmst_python.sh"
if ! tmst_find_python "$ROOT"; then
    echo "TMST build: run Setup Tekken 3 first (no Python of its own)."
    exit 1
fi
exec "$TMST_PYTHON" "$(dirname "$0")/build.py" "$@"
