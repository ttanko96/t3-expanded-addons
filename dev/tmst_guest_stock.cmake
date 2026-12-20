# The TTT1 import's own copy of the guest costumes that an add-on's packs
# replace (local #14). The Jarkins add-on puts its packs' files over
# mods/ttt1 at launch, and the import's back from mods/jarkins-stock, which
# each build makes again from workspace/ttt1-import/roster. The Expanded's
# "free up disk space" deletes that folder: the next build staged an empty
# mods/jarkins-stock, and the launch after it lost the costumes for good
# (Kazuya's and Devil's P2, Angel's and Devil's P1).
#
# So this add-on keeps a copy in its own workspace/, which that step leaves
# alone, and adds what is missing to the folder Jarkins stages. Run at each
# configure (the Expanded's setup, dev/build.py and the Android APK alike),
# after Jarkins' addon.cmake: the Expanded includes the add-ons by name.
# No pack, or nothing to copy: nothing happens. It never stops a build.

# TRUE when the costume <name> ("Kazuya-TTT1-arcade-P2") in dir is there and
# is no pack's. The paint and the model: packs of one costume share the model.
function(_tmst_guest_original dir name packs out)
    set(${out} FALSE PARENT_SCOPE)
    if(NOT EXISTS "${dir}/${name}.3dm" OR NOT EXISTS "${dir}/${name}.tim")
        return()
    endif()
    file(SHA256 "${dir}/${name}.3dm" _model)
    file(SHA256 "${dir}/${name}.tim" _paint)
    foreach(_pack IN LISTS packs)
        if(EXISTS "${_pack}/${name}.3dm" AND EXISTS "${_pack}/${name}.tim")
            file(SHA256 "${_pack}/${name}.3dm" _m)
            file(SHA256 "${_pack}/${name}.tim" _p)
            if(_m STREQUAL _model AND _p STREQUAL _paint)
                return()
            endif()
        endif()
    endforeach()
    set(${out} TRUE PARENT_SCOPE)
endfunction()

# The costume's files of from put in to, in place of those there.
function(_tmst_guest_copy from to name out)
    file(GLOB _files LIST_DIRECTORIES false "${from}/${name}.*")
    file(GLOB _old LIST_DIRECTORIES false "${to}/${name}.*")
    file(MAKE_DIRECTORY "${to}")
    if(_old)
        execute_process(COMMAND ${CMAKE_COMMAND} -E rm -f ${_old} ERROR_QUIET)
    endif()
    execute_process(COMMAND ${CMAKE_COMMAND} -E copy ${_files} "${to}" RESULT_VARIABLE _failed ERROR_QUIET)
    if(_failed)
        message(STATUS "TMST: ${name} could not be copied to ${to}")
        set(${out} FALSE PARENT_SCOPE)
    else()
        set(${out} TRUE PARENT_SCOPE)
    endif()
endfunction()

# game: the Expanded's folder. kept: this add-on's copies. stock: the folder
# Jarkins' addon.cmake just made, staged as mods/jarkins-stock.
function(tmst_keep_guest_stock game kept stock)
    file(GLOB _packs LIST_DIRECTORIES true "${game}/addons/*/mods/guest-mods/*/data")
    if(NOT _packs OR NOT IS_DIRECTORY "${stock}")
        return()
    endif()
    set(_names "")
    foreach(_pack IN LISTS _packs)
        file(GLOB _models LIST_DIRECTORIES false RELATIVE "${_pack}" "${_pack}/*-TTT1-arcade-P[1-3].3dm")
        list(APPEND _names ${_models})
    endforeach()
    list(REMOVE_DUPLICATES _names)
    # The import first; without it, what an earlier build or the game still
    # has (the setup and dev/build.py move mods/ttt1 to mods.kept meanwhile).
    set(_roster "${game}/workspace/ttt1-import/roster")
    set(_others "${game}/build-release/mods/jarkins-stock" "${game}/build-release/mods.kept/ttt1"
        "${game}/build-release/mods/ttt1")
    set(_added 0)
    set(_have 0)
    foreach(_name IN LISTS _names)
        string(REGEX REPLACE "\\.3dm$" "" _name "${_name}")
        _tmst_guest_original("${_roster}" "${_name}" "${_packs}" _is)
        if(_is)
            _tmst_guest_copy("${_roster}" "${kept}" "${_name}" _ok)
        else()
            _tmst_guest_original("${kept}" "${_name}" "${_packs}" _is)
            foreach(_from IN LISTS _others)
                if(_is)
                    break()
                endif()
                _tmst_guest_original("${_from}" "${_name}" "${_packs}" _found)
                if(_found)
                    _tmst_guest_copy("${_from}" "${kept}" "${_name}" _is)
                endif()
            endforeach()
        endif()
        _tmst_guest_original("${kept}" "${_name}" "${_packs}" _is)
        if(_is)
            math(EXPR _have "${_have} + 1")
            _tmst_guest_original("${stock}" "${_name}" "${_packs}" _staged)
            if(NOT _staged)
                _tmst_guest_copy("${kept}" "${stock}" "${_name}" _ok)
                if(_ok)
                    math(EXPR _added "${_added} + 1")
                endif()
            endif()
        endif()
    endforeach()
    message(STATUS "TMST: ${_have} guest costumes of the TTT1 import kept, ${_added} put back for Jarkins")
endfunction()

# Alone (the tests): cmake -DGAME= -DKEPT= -DSTOCK= -P tmst_guest_stock.cmake
if(CMAKE_SCRIPT_MODE_FILE STREQUAL CMAKE_CURRENT_LIST_FILE)
    tmst_keep_guest_stock("${GAME}" "${KEPT}" "${STOCK}")
endif()
