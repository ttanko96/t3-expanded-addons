# Sourced by the add-on's shell scripts (macOS, Linux): tmst_find_python <the
# Expanded's folder> sets TMST_PYTHON to the Expanded's own Python, the one its
# releases bring (runtime/python, on macOS runtime/python-<arm64 or x86_64>,
# after 1.6.0) or else the one its setup makes (.setup/venv), in its
# launcher's order. Returns 1 and an empty TMST_PYTHON without one.
tmst_find_python() {
    local own="$1/runtime/python" p
    if [ "$(uname)" = Darwin ]; then own="$own-$(uname -m)"; fi
    for p in "$own/bin/python3" "$own/bin/python" "$1/.setup/venv/bin/python"; do
        if [ -x "$p" ]; then TMST_PYTHON=$p; return 0; fi
    done
    TMST_PYTHON=
    return 1
}
