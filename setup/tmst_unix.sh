# Sourced by Setup TMST.sh (Linux, Steam Deck) and Setup TMST.command (macOS),
# from the add-on's folder: the add-on's setup with the Expanded's own Python
# (setup/tmst_python.sh), in its window when Tk and a display are there, else with
# questions in the terminal. tmst_main "$@" runs it; a Tekken 2 (or 1) disc given as
# the first argument is filled in. None of the Expanded's own files change.

TMST_ROOT=$(cd ../.. && pwd)
. setup/tmst_python.sh
tmst_find_python "$TMST_ROOT"
if [ "$(uname)" = Darwin ]; then
    TMST_SCRIPT=command
else
    TMST_SCRIPT=sh
fi

tmst_pause() { [ -t 0 ] && read -r -p "Press Return to close." _; }

# A path dragged onto the terminal: quotes and escaped spaces taken off.
tmst_ask() {
    local answer
    read -r -p "$1: " answer
    answer=${answer%\'}; answer=${answer#\'}; answer=${answer%\"}; answer=${answer#\"}; answer=${answer%\ }
    printf '%s' "${answer//\\ / }"
}

tmst_window() {
    if [ "$(uname)" = Darwin ]; then
        "$TMST_PYTHON" -c 'import tkinter' 2>/dev/null
    else
        [ -n "${DISPLAY}${WAYLAND_DISPLAY}" ] && "$TMST_PYTHON" -c 'import tkinter; tkinter.Tk().destroy()' 2>/dev/null
    fi
}

tmst_main() {
    if [ ! -f "$TMST_ROOT/game.toml" ]; then
        echo "This folder is not inside Tekken 3 Expanded."
        echo "Put it exactly at <Tekken 3 Expanded>/addons/tmst and run this again."
        tmst_pause; return 1
    fi
    if [ -z "$TMST_PYTHON" ] || [ ! -f "$TMST_ROOT/.setup/ready.json" ] || [ ! -f "$TMST_ROOT/build-release/CMakeCache.txt" ]; then
        echo "Tekken 3 Expanded has not been set up yet."
        echo "Run \"Setup Tekken 3.$TMST_SCRIPT\" in $TMST_ROOT first and let it finish"
        echo "(the game starts). Close the game, then run this again."
        tmst_pause; return 1
    fi
    if tmst_window; then
        exec "$TMST_PYTHON" setup/tmst_gui.py "$@"
    fi

    echo "TMST add-on for Tekken 3 Expanded: Jukebox, Photo Mode, Tournament Mode, Tekken 2 Content."
    if "$TMST_PYTHON" -c 'import sys; sys.path.insert(0, "setup"); import tmst_gui; sys.exit(not tmst_gui.game_running())' 2>/dev/null; then
        echo "Tekken 3 Expanded is running: close the game first (a running game cannot be built again)."
        tmst_pause; return 1
    fi
    local args=() disc known which=
    if [ $# -gt 0 ]; then
        # a Tekken 1 disc fills the Tekken 1 field, anything else the Tekken 2 field
        which=$("$TMST_PYTHON" -c 'import sys; sys.path.insert(0, "setup"); import tmst_gui; print("t1" if tmst_gui.dropped(sys.argv[1])[1] else "t2")' "$1" 2>/dev/null)
        if [ "$which" = t1 ]; then args=(--t1-disc "$1"); else args=(--t2-disc "$1"); which=t2; fi
    fi
    if [ "$which" != t2 ]; then
        known=$("$TMST_PYTHON" -c 'import sys; sys.path.insert(0, "setup"); import tmst_gui; print(tmst_gui.known_disc("tekken2_disc", "tekken2-disc"))' 2>/dev/null)
        if [ -n "$known" ]; then
            echo "Tekken 2 disc: $known"
        else
            echo "Optional: your Tekken 2 disc (USA SLUS-00213 or Europe SCES-00255; .cue, .bin or .chd) gives the"
            echo "Jukebox's Tekken 1 and 2 music and the Tekken 2 stages. Drag it onto this window (or type its path)."
            disc=$(tmst_ask "Tekken 2 disc, or Return to go on without it")
            if [ -n "$disc" ]; then args+=(--t2-disc "$disc"); else args+=(--no-t2-disc); fi
        fi
    fi
    if [ "$which" != t1 ]; then
        known=$("$TMST_PYTHON" -c 'import sys; sys.path.insert(0, "setup"); import tmst_gui; print(tmst_gui.known_disc("tekken1_disc", "tekken1-disc"))' 2>/dev/null)
        if [ -n "$known" ]; then
            echo "Tekken 1 disc: $known"
        else
            echo "Optional: your Tekken 1 disc (USA SLUS-00006, Europe SCES-00005 or Japan SLPS-00040; .cue, .bin or .chd)"
            echo "gives the Tekken 1 stages and the Jukebox's Tekken 1 music. Drag it onto this window (or type its path)."
            disc=$(tmst_ask "Tekken 1 disc, or Return to go on without it")
            if [ -n "$disc" ]; then args+=(--t1-disc "$disc"); else args+=(--no-t1-disc); fi
        fi
    fi
    # The add-on's steps, then the game built again with it (dev/build.py).
    "$TMST_PYTHON" -u setup/tmst_setup.py "${args[@]}"
    local status=$?
    if [ $status -ne 0 ]; then
        echo "The setup stopped (what it printed is above)."
        tmst_pause; return $status
    fi
    echo
    echo "The TMST add-on is installed. Switch on its mods in the game's Mods tab (TMST group), then restart the game."
    if [ -t 0 ]; then
        local play
        read -r -p "Open the game's launcher now? [Y/n] " play
        case "$play" in
        [nN]*) ;;
        *) cd "$TMST_ROOT" && exec "$TMST_PYTHON" -c 'import sys; sys.path.insert(0, "launcher"); import setup_backend as b; b.launch_game(settings=True)' ;;
        esac
    fi
    return 0
}
