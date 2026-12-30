#!/usr/bin/env python3
"""The Jukebox's title lists: addons/tmst/workspace/jukebox/<category>.txt (the
add-on's own folder, which the Expanded's setup never cleans up) (run by the add-on's setup, setup/tmst_setup.py).

    python tools/jukebox_titles.py --root <expanded folder>

One file per category of the Jukebox (src/jukebox/tmst_jukebox.c), each line

    file = title

for the music the add-on's lists name: the game lists a category's music in
the order of its lines, and only that (src/jukebox/tmst_jukebox.c: a file or
an xa-NN / cd-track-N of the Tekken 3 disc without a line is left out). A
title with "--disable" in it keeps that music out of the game's list.

data/jukebox/<category>.txt (this add-on) are the lists every install starts
with, and they decide what is made: a piece none of its folder's lists names
is not made at all (skipped(); KEEP excepted). A list not there yet starts as
that file; a list the setup wrote and nobody changed since (WRITTEN) is made
again from it, so a new title reaches it; a list written by hand keeps its
lines (never changed or reordered, the lines of music that is gone too: the
game leaves those out) and gets the lines it lacks of the music the add-on's
list names and this install has.

Tekken 1's lists name files of two folders: the Tekken 1 disc's
(workspace/t1-music) and those the Tekken 2 disc plays again (t2-music).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
EXPANDED = ADDON.parents[1]                 # <expanded>/addons/tmst

# id, file, folders under the Expanded's folder; disc mode for Tekken 3.
# Tekken 1: the Tekken 1 disc's folder and the Tekken 2 disc's (issue #28: a list
# written by hand gets the lines it lacks of those).
CATEGORIES = [
    ('t1-console', 'tekken1-console.txt',
     ['addons/tmst/workspace/t1-music/console', 'addons/tmst/workspace/t2-music/console'], None),
    ('t1-arcade', 'tekken1-arcade.txt',
     ['addons/tmst/workspace/t1-music/arcade', 'addons/tmst/workspace/t2-music/arcade'], None),
    ('t2-console', 'tekken2-console.txt', ['addons/tmst/workspace/t2-music/console'], None),
    ('t2-arcade', 'tekken2-arcade.txt', ['addons/tmst/workspace/t2-music/arcade'], None),
    ('t3-console', 'tekken3-console.txt', [], 0),
    ('t3-arcade', 'tekken3-arcade.txt', [], 1),
    ('ttt-console', 'ttt-console.txt', ['addons/tmst/workspace/ttt-music/console'], None),
    ('ttt-arcade', 'ttt-arcade.txt', ['addons/tmst/workspace/ttt-music/arcade'], None),
    ('t5dr', 'tekken5-dr.txt', ['addons/tmst/workspace/t5dr-music'], None),
]
DEFAULTS = ADDON / 'data/jukebox'
LISTS = 'addons/tmst/workspace/jukebox'
# What the setup last wrote into each list (sha256 by file): a list still the
# same is the setup's, made again from DEFAULTS when those change; a list
# written by hand since stays.
WRITTEN = 'addons/tmst/workspace/jukebox-titles.json'
# The add-on's lists of 0.2.0 .. 1.0.0 (sha256 of data/jukebox/<file>). Before
# WRITTEN (0.x) the setup kept no digest: a list without one that is still one
# of these is the setup's too (issue #28), not written by hand.
FORMER = {
    'f1c29a3d66aad02e369363cd72d16f96477628488941c253f1e368e02939ad92',     # tekken1-arcade.txt
    '9c668e3367d3e055a1cad5dcd8f4a672141c7641a8fa3637ddcdf2ce98c11de0',     # tekken1-console.txt
    'c8dfa14dc7dba6eb4262205f11d6515a3e34740c90639dd6e647c43b5d07de78',     # tekken2-arcade.txt
    '93bfad40aba9dc1c514e0d3426f2f03794ca148b6ca67cb5f2bc3c307a3c9f46',     # tekken2-console.txt
    '20dbb38aa4112b05c258b0679d8577d612439e6099a829315f11f2cdb70b3656',     # tekken3-arcade.txt
    'f8686f351103865be537f47711bfed3c70214a24a329cbb3e4bca85808312d4b',     # tekken3-console.txt
    'c0697a5b3b1c2b2051d2fde202072d156828bfc1d872fe8a8c08d66cca11f497',     # ttt-arcade.txt
    'e28a735899ecd4491d950b88fa47e345db9e4df0358df493a58280aa948d7452',     # ttt-console.txt
    '32f6dad55f55a07dfbfe02f168ece25ed518ba0390ed43f182665340770f3884',     # tekken5-dr.txt (1.0.0)
}

# The music folders whose pieces the setup makes, each with the lists that name
# them (Tekken 1's name the Tekken 2 folders' files too). A piece no list there
# names (or only "--disable") is not made at all (tools/tekken2_music.py,
# tekken1_music.py, ttt_ps2_music.py, tekken5dr_music.py). KEEP: the pieces the
# add-on plays outside the Jukebox too (src/tournament/tmst_tournament_stages.c's
# BGM SELECT), made even when the Jukebox leaves them out.
MADE = {
    't2-music/console': ('tekken2-console.txt', 'tekken1-console.txt'),
    't2-music/arcade': ('tekken2-arcade.txt', 'tekken1-arcade.txt'),
    't1-music/console': ('tekken1-console.txt',),
    't1-music/arcade': ('tekken1-arcade.txt',),
    'ttt-music/console': ('ttt-console.txt',),
    'ttt-music/arcade': ('ttt-arcade.txt',),
    't5dr-music': ('tekken5-dr.txt',),
}
KEEP = {
    't2-music/console': {'bruce.bgm', 'devil.bgm', 'jack2.bgm', 'lee.bgm', 'michelle.bgm', 'pjack.bgm'}
    | {f't2-{n}.bgm' for n in ('anna', 'armor-king', 'baek', 'ganryu', 'heihachi', 'jun', 'kazuya', 'king',
                               'kuma', 'kunimitsu', 'law', 'lei', 'nina', 'paul', 'roger', 'wang', 'yoshimitsu',
                               'music-10')},
    't2-music/arcade': {f't2-{n}.bgm' for n in (
        'anna', 'armor-king', 'baek', 'bruce', 'devil', 'ganryu', 'heihachi', 'jack-2', 'jun', 'kazuya', 'king',
        'kuma', 'kunimitsu', 'law', 'lee', 'lei', 'michelle', 'nina', 'paul', 'pjack', 'roger', 'wang',
        'yoshimitsu', 'music-10')},
    # Tekken 1's Venezia stage (tmst_t1_stage_music); its Staff Roll, Mountain Training Grounds' (BONUS)
    't1-music/console': {'t1-venezia.bgm', 't1-music-12.bgm'},
    't1-music/arcade': {'t1-venezia.bgm'},
    'ttt-music/console': {f'ps2-{n}.bgm' for n in (
        'paul', 'law', 'yoshimitsu', 'xiaoyu', 'hwoarang', 'lei', 'ogre', 'school', 'jin', 'nina', 'eddy', 'king',
        'heihachi', 'unknown')},
    'ttt-music/arcade': {f'arcade-{n}.bgm' for n in (
        'paul', 'law', 'yoshimitsu', 'xiaoyu', 'hwoarang', 'lei', 'ogre', 'school', 'jin', 'nina', 'eddy', 'king',
        'heihachi', 'unknown')},
    't5dr-music': {'t5dr-haikyo.bgm', 't5dr-matsuri.bgm', 't5dr-staff-roll.bgm'},  # BONUS stages
}


def wanted(folder: str) -> set[str]:
    """The pieces of workspace/<folder> the setup makes (see MADE): those its
    lists name (without "--disable") and KEEP's."""
    on = set()
    for file in MADE[folder]:
        for name, line in default_lines(file).items():
            if '--disable' not in line.split('=', 1)[1]:
                on.add(name if name.endswith('.bgm') else name + '.bgm')
    return on | KEEP.get(folder, set())


def skipped(folder: str, names) -> list[str]:
    """The pieces of names (a tool's, workspace/<folder>) not made, see wanted()."""
    want = wanted(folder)
    return sorted(set(names) - want)
HEADER = ('# Jukebox titles, {name}: one line per music file, "file = title".\n'
          '# Write the title you want after the "="; the setup only adds lines for new files.\n'
          '# "--disable" after the "=" (with or without a title) leaves that music out of the list.\n')

# SLUS-00402 (load address 0x80010000, header 0x800): the XA table
# (0x80024D78, 50 x 12 bytes) and the music table (0x80024FD0, per music id
# 4 bytes: the XA of mode 0 (arranged) and its volume, then mode 1 (arcade);
# bit 7 of the XA byte: a CD audio track).
EXE_BASE = 0x80010000 - 0x800
XA_TABLE, XA_COUNT, MUSIC_TABLE, MUSIC_IDS = 0x80024D78, 50, 0x80024FD0, 32


def disc_music(root: Path, mode: int) -> list[str]:
    """The Tekken 3 music the executable names, from the copy the Expanded's
    setup keeps in disc/ (SLUS_004.02)."""
    exe = root / 'disc' / 'SLUS_004.02'
    if not exe.is_file():
        return []
    data = exe.read_bytes()
    xa = set()
    for music in range(MUSIC_IDS):
        b = data[MUSIC_TABLE - EXE_BASE + music * 4 + mode * 2]
        if not b & 0x80 and b < XA_COUNT:
            first, last, channel = struct.unpack_from('<3I', data, XA_TABLE - EXE_BASE + b * 12)
            if channel < 8 and first <= last:
                xa.add(b)
    names = [f'xa-{i:02d}' for i in sorted(xa)]
    if mode == 0:                       # the disc's CD audio, as the game lists it
        names += [f'cd-track-{t}' for t in audio_tracks(root) if t >= 2]
    return names


def audio_tracks(root: Path) -> list[int]:
    cues = sorted((root / 'disc').glob('*.cue'))
    if not cues:
        return []
    tracks = re.findall(r'TRACK\s+(\d+)\s+AUDIO', cues[0].read_text(errors='replace'), re.I)
    return [int(t) for t in tracks]


def music_files(root: Path, folders) -> list[str]:
    names = []
    for folder in folders:
        d = root / folder
        if d.is_dir():
            names += [p.name for p in sorted(d.glob('*.bgm')) if p.name not in names]
    return names


def listed(text: str) -> set[str]:
    names = set()
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            name = line.split('=', 1)[0].strip()
            names.add(name)
            if not name.endswith('.bgm'):
                names.add(name + '.bgm')
    return names


def default_lines(file: str) -> dict[str, str]:
    """data/jukebox/<file>'s lines by the music file they name."""
    path = DEFAULTS / file
    lines = {}
    for line in (path.read_text(encoding='utf-8').splitlines() if path.is_file() else []):
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            lines[line.split('=', 1)[0].strip()] = line.strip()
    return lines


def digest(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def update(root: Path) -> int:
    out = root / LISTS
    out.mkdir(parents=True, exist_ok=True)
    state = root / WRITTEN
    try:
        written = json.loads(state.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        written = {}
    added = 0
    for cid, file, folders, mode in CATEGORIES:
        names = disc_music(root, mode) if mode is not None else music_files(root, folders)
        path = out / file
        old = path.read_text(encoding='utf-8') if path.is_file() else None
        ours = (old is None or written.get(file) == digest(old)
                or (file not in written and digest(old) in FORMER))
        if not ours:                    # written by hand: it stays
            text = old
        elif (DEFAULTS / file).is_file():
            text = (DEFAULTS / file).read_text(encoding='utf-8')
        else:
            text = old if old is not None else HEADER.format(name=cid)
        have = listed(text)
        defaults = default_lines(file)
        named = listed('\n'.join(defaults.values()))
        new = [n for n in names if n not in have and n in named]
        if text and not text.endswith('\n'):
            text += '\n'
        lines = [defaults.get(n, f'{n} = {n[:-4] if n.endswith(".bgm") else n}') for n in new]
        if mode is None:                # files: in the order of their titles (the disc's music: its own)
            lines.sort(key=lambda line: line.split('=', 1)[1].strip().casefold())
        text += ''.join(line + '\n' for line in lines)
        if ours:
            written[file] = digest(text)
        if text == old:
            continue
        path.write_text(text, encoding='utf-8')
        added += len(new)
        print(f'{path.relative_to(root)}: {"made again from " + str(DEFAULTS.name) if ours and old else "written"}'
              f', {len(new)} new line(s)')
    state.write_text(json.dumps(written, indent=1), encoding='utf-8')
    print(f'Jukebox titles: {added} new line(s)')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', type=Path, default=EXPANDED, help='the Expanded folder (default: the one this add-on is in)')
    return update(ap.parse_args(argv).root)


if __name__ == '__main__':
    raise SystemExit(main())
