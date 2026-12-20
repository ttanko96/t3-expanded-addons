# Build-time feature detection: which parts of the Expanded's plugin API this
# release has. Each found item becomes a definition TMST_HAS_<NAME>=1 for the
# add-on's sources only; src/compat/ turns a missing one into a mod that
# switches itself off instead of a build error. Names, not version numbers.

# The Expanded's own sources (src/*.c, *.h) as one text without white space:
# its author splits and moves files between releases, so what a file does not
# name by itself is looked for in all of them.
function(_tmst_game_sources out)
    file(GLOB _files "${CMAKE_SOURCE_DIR}/src/*.c" "${CMAKE_SOURCE_DIR}/src/*.h")
    set(_all "")
    foreach(_file IN LISTS _files)
        file(READ "${_file}" _text)
        string(APPEND _all "${_text}\n")
    endforeach()
    foreach(_blank " " "\t" "\r" "\n")
        string(REPLACE "${_blank}" "" _all "${_all}")
    endforeach()
    set(${out} "${_all}" PARENT_SCOPE)
endfunction()

# TRUE when every text given is in _game (white space aside).
macro(_tmst_game_has out)
    set(${out} TRUE)
    foreach(_want ${ARGN})
        string(REPLACE " " "" _want "${_want}")
        string(FIND "${_game}" "${_want}" _want_at)
        if(_want_at EQUAL -1)
            set(${out} FALSE)
        endif()
    endforeach()
endmacro()

function(tmst_detect_features out)
    _tmst_game_sources(_game)
    set(_header "${CMAKE_SOURCE_DIR}/psxrecomp/runtime/include/mod_plugins.h")
    set(_defs "")
    if(EXISTS "${_header}")
        file(READ "${_header}" _api)
        foreach(_pair
                "ACTIVATION_PLUGIN|psx_mod_register_activation_plugin"
                "VBLANK_PLUGIN|psx_mod_register_vblank_plugin"
                "GUEST_MEMORY|psx_mod_alloc_guest_memory"
                "HIGH_VRAM_UPLOAD|psx_mod_gpu_high_vram_upload"
                "VRAM_WRITE_OBSERVER|psx_mod_add_vram_write_observer")
            string(REPLACE "|" ";" _p "${_pair}")
            list(GET _p 0 _name)
            list(GET _p 1 _sym)
            string(FIND "${_api}" "${_sym}(" _at)
            if(NOT _at EQUAL -1)
                list(APPEND _defs "TMST_HAS_${_name}=1")
            endif()
        endforeach()
    endif()
    if(EXISTS "${CMAKE_SOURCE_DIR}/src/tekken3_game_options.h")
        file(READ "${CMAKE_SOURCE_DIR}/src/tekken3_game_options.h" _opts)
        string(FIND "${_opts}" "tekken3_game_options_add(" _at)
        if(NOT _at EQUAL -1)
            list(APPEND _defs "TMST_HAS_GAME_OPTIONS=1")
        endif()
    endif()
    # GAME OPTION's BGM SELECT with RANDOM (src/tekken3_bgm_select.c): the
    # fight's music version, for the Tekken 2 stages' and the tournaments'
    # pieces (src/core/tmst_music.c tmst_music_version, issue #9).
    if(EXISTS "${CMAKE_SOURCE_DIR}/src/tekken3_bgm_select.h")
        file(READ "${CMAKE_SOURCE_DIR}/src/tekken3_bgm_select.h" _bgm)
        string(FIND "${_bgm}" "int tekken3_bgm_select_version(void)" _at)
        if(NOT _at EQUAL -1)
            list(APPEND _defs "TMST_HAS_BGM_SELECT=1")
        endif()
    endif()
    # The stage engine and the STAGE line (Tekken 2 Content's Stages wraps
    # these functions, called from other files of theirs).
    set(_engine 1)
    foreach(_pair
            "tekken3_stage_source.h|tekken3_stage_source(void)"
            "tekken3_stage_source.h|tekken3_stage_ttt_stage(void)"
            "tekken3_stage_source.h|tekken3_arcade_stages_source_ready(int source)"
            "tekken3_stage_select.h|tekken3_stage_select_fight(unsigned mode)"
            "tekken3_stage_select.h|tekken3_stage_select_input(int player, uint16_t buttons)"
            "tekken3_stage_select.h|tekken3_stage_select_line(const char **label"
            "tekken3_stage_select.h|tekken3_stage_select_arena(void)"
            "tekken3_stage_select.h|tekken3_stage_select_music(void)"
            "tekken3_stage_select.h|tekken3_stage_select_choice(unsigned mode, int *source")
        string(REPLACE "|" ";" _p "${_pair}")
        list(GET _p 0 _file)
        list(GET _p 1 _decl)
        set(_text "")
        if(EXISTS "${CMAKE_SOURCE_DIR}/src/${_file}")
            file(READ "${CMAKE_SOURCE_DIR}/src/${_file}" _text)
        endif()
        string(FIND "${_text}" "${_decl}" _at)
        if(_at EQUAL -1)
            set(_engine 0)
        endif()
    endforeach()
    if(_engine)
        list(APPEND _defs "TMST_HAS_STAGE_ENGINE=1")
    endif()
    # GAME OPTION's STAGES row given TEKKEN 2 (issue #11): the engine, GAME
    # OPTION's rows and the stage source's decision, called from other files.
    # The decision has the guest's own TTT stage too after 1.6.0
    # (STAGE_DECIDE_GUEST_STAGE: one parameter more).
    _tmst_game_has(_decide "void tekken3_stage_source_decide(unsigned mode, int player, const char *guest, int arena)")
    _tmst_game_has(_decide_guest
        "void tekken3_stage_source_decide(unsigned mode, int player, const char *guest, int guest_stage, int arena)")
    _tmst_game_has(_load "int tekken3_stage_source_load_arena(void)")
    if(_engine AND "TMST_HAS_GAME_OPTIONS=1" IN_LIST _defs AND _load AND (_decide OR _decide_guest))
        list(APPEND _defs "TMST_HAS_STAGE_OPTION=1")
        if(_decide_guest)
            list(APPEND _defs "TMST_HAS_STAGE_DECIDE_GUEST_STAGE=1")
        endif()
    endif()
    # Unknown's wolf (src/tekken3_ttt1_wolf.c, built with TTT1 Characters):
    # its two entry points, wrapped to keep the wolf to Unknown's own fights
    # (src/compat/tmst_compat.c, docs/COMPAT.md).
    set(_text "")
    if(EXISTS "${CMAKE_SOURCE_DIR}/src/tekken3_ttt1_wolf.c")
        file(READ "${CMAKE_SOURCE_DIR}/src/tekken3_ttt1_wolf.c" _text)
    endif()
    string(FIND "${_text}" "void tekken3_ttt1_wolf_after_actor(CPUState *cpu,uint32_t actor)" _at1)
    string(FIND "${_text}" "int tekken3_ttt1_wolf_high_vram_used(int x,int y,int w,int h)" _at2)
    if(NOT _at1 EQUAL -1 AND NOT _at2 EQUAL -1 AND (NOT DEFINED TEKKEN3_TTT1_CHARACTERS OR TEKKEN3_TTT1_CHARACTERS))
        list(APPEND _defs "TMST_HAS_UNKNOWN_WOLF=1")
        # The wolf kept out of cinematics by asking tekken3_cine_pending()
        # (src/tekken3_cine_hooks.c): the boss intro lets it ask ours.
        set(_hooks "")
        if(EXISTS "${CMAKE_SOURCE_DIR}/src/tekken3_cine_hooks.c")
            file(READ "${CMAKE_SOURCE_DIR}/src/tekken3_cine_hooks.c" _hooks)
        endif()
        string(FIND "${_text}" "!tekken3_cine_pending()" _at3)
        string(FIND "${_hooks}" "int tekken3_cine_pending(void)" _at4)
        if(NOT _at3 EQUAL -1 AND NOT _at4 EQUAL -1)
            list(APPEND _defs "TMST_HAS_WOLF_CINE=1")
        endif()
    endif()
    # The guest's generation (src/tekken3_ttt1_roster.c, after 1.6.0
    # tekken3_ttt1_catalog.c, built with TTT1 Characters): Big Head Mode moves
    # it when its row turns the voices up or down, so the guest's voice bank is
    # read again (Local #2).
    _tmst_game_has(_found "unsigned tekken3_guest_generation(unsigned player){")
    if(_found AND (NOT DEFINED TEKKEN3_TTT1_CHARACTERS OR TEKKEN3_TTT1_CHARACTERS))
        list(APPEND _defs "TMST_HAS_GUEST_GENERATION=1")
    endif()
    # Tetsujin's tail on Roger's moves (src/tekken3_ttt1_mod.c, after 1.6.0
    # tekken3_ttt1_accessories.c, built with TTT1 Characters): Big Head Mode
    # carries its root out with the grown hips (issue #30).
    _tmst_game_has(_found "int tekken3_ttt1_tail(unsigned player,unsigned parity) {")
    if(_found AND (NOT DEFINED TEKKEN3_TTT1_CHARACTERS OR TEKKEN3_TTT1_CHARACTERS))
        list(APPEND _defs "TMST_HAS_TETSUJIN_TAIL=1")
    endif()
    # The CPU's TTT1 models and guest costumes (tmst.tournament: the player's
    # costume for the opponents): the three asked of src/tekken3_native_moves.c.
    set(_moves "")
    if(EXISTS "${CMAKE_SOURCE_DIR}/src/tekken3_native_moves.c")
        file(READ "${CMAKE_SOURCE_DIR}/src/tekken3_native_moves.c" _moves)
    endif()
    string(FIND "${_moves}" "int tekken3_native_model_variant(unsigned slot,unsigned id,unsigned costume)" _c1)
    string(FIND "${_moves}" "int tekken3_cpu_native_variant(unsigned slot,unsigned id,unsigned costume)" _c2)
    string(FIND "${_moves}" "int tekken3_cpu_guest_costume(unsigned slot,unsigned id,unsigned have)" _c3)
    if(NOT _c1 EQUAL -1 AND NOT _c2 EQUAL -1 AND NOT _c3 EQUAL -1)
        list(APPEND _defs "TMST_HAS_CPU_COSTUME=1")
        # The fight's set-up, before its arena (B167): the school uniforms'
        # costume is settled there (src/skins/tmst_skins.c, issue #49).
        string(FIND "${_moves}" "void tekken3_cpu_costume_fight_set_up(void)" _c4)
        if(NOT _c4 EQUAL -1)
            list(APPEND _defs "TMST_HAS_CPU_COSTUME_SET_UP=1")
        endif()
    endif()
    # The Legacy Costume Pack (src/legacy/tmst_legacy.c): the Expanded reads
    # a native's TTT1 variants P1..P8 by file and answers which it has
    # (src/tekken3_ttt1_mod.c, after 1.6.0 tekken3_ttt1_native_models.c).
    _tmst_game_has(_found "int tekken3_ttt1_native_variant_file(unsigned id,unsigned v) {"
                   "NATIVE_VARIANTS=8" "-Native-TTT1-arcade-P%u.3dm")
    if(_found)
        list(APPEND _defs "TMST_HAS_LEGACY_MODELS=1")
    endif()
    # A gallery card a mod lists (Tekken3OutfitEntry.extra): not in the stock
    # Expanded, a mod's core patch (the Jarkins add-on) adds it. The Skin
    # Selector's EXTRA rows take such cards only where it is (local #6).
    set(_outfits "")
    if(EXISTS "${CMAKE_SOURCE_DIR}/psxrecomp/runtime/include/tekken3_outfits.h")
        file(READ "${CMAKE_SOURCE_DIR}/psxrecomp/runtime/include/tekken3_outfits.h" _outfits)
    endif()
    string(REGEX MATCH "typedef struct Tekken3OutfitEntry {[^}]*int extra;" _x "${_outfits}")
    if(_x)
        list(APPEND _defs "TMST_HAS_OUTFIT_EXTRA=1")
    endif()
    set(${out} "${_defs}" PARENT_SCOPE)
endfunction()
