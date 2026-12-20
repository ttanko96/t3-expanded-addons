#!/bin/bash
# The add-on's unit tests and repository check with the Expanded's own Python
# (it has numpy), on macOS and Linux, as dev\test.cmd on Windows.
ROOT="$(cd "$(dirname "$0")/../../.." && pwd)"
. "$(dirname "$0")/../setup/tmst_python.sh"
if ! tmst_find_python "$ROOT"; then
    echo "TMST tests: run Setup Tekken 3 first (no Python of its own)."
    exit 1
fi
cd "$(dirname "$0")/.." || exit 1
"$TMST_PYTHON" -m unittest discover -s tests "$@" || exit $?
exec "$TMST_PYTHON" tools/check_repo.py
