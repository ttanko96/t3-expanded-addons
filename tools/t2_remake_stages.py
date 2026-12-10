#!/usr/bin/env python3
"""Tekken 2 Content's Stages, Remake: the 23 packs of
addons/tmst/workspace/t2-stages/remake/stageNN.ast (as the Classic's
classic/: NN Tekken 2's stage; the runtime, src/tekken2/tmst_tekken2_stages.c,
draws them when GAME OPTION's TEKKEN 2 STAGES says REMAKE).

    python tools/t2_remake_stages.py [--disc <Tekken 2 disc>] [--tekken3 <tekken3.zip>] [--stage N ...] [--workers N]

- the 22 stages of tools/data/t2_remake_backgrounds.json: from the Tekken 2
  disc, tekken3.zip (the Tekken 3 arcade stage a recipe takes its floor and
  its pictures from) and the stage's background, the user's own picture
  (tools/t2_remake_patch.py opens it with the disc: out/pictures/), each in
  a process of its own (tools/t2_remake_background.py: the user's builds of
  2026-12-04..08, 180 degrees, the background's animations, Unknown's wolf
  and the letters' place free, one pack), workers at a time;
- Mirror Darkness: its recipe as it is (no background; mirror_like());
- every stage without tekken3.zip: the Classic's pack as it is.

Sections: the engine's (VRAM, TILE, FARB, FLOR, TRIG, ANIM), the old fork's
that the Expanded's engine does not read (DUST, GULL, FTHR, ...: the
add-on's runtime), the animations' frames past the VRAM (T2AN), its objects
under the add-on's names (OBJS T2OB, ROTT T2RT, OBJA T2OA: the engine's T3
path would take them as Tekken 3's stage 3 or 11 objects, and turns a pack
of more than 4 models away), and the add-on's own as the Classic's (T2FX
the fighters' light, T2MR Mirror Darkness's mirror). Nothing of the disc
goes into git.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
import t2_remake_stage as gen  # noqa: E402
import tekken2_stages as classic  # noqa: E402
from disc_image import open_disc  # noqa: E402

# Increase whenever the packs this writes change: the setup makes them again.
VERSION = 14
REMAKE = 'remake'
PICTURES = 'pictures'                       # tools/t2_remake_patch.py's (in t2-stages/, never staged)
RENAMED = {b'OBJS': b'T2OB', b'ROTT': b'T2RT', b'OBJA': b'T2OA'}
# tools/tekken2_stages.py's: TTT Hitspark's fixed cells (never), Unknown's
# wolf (only when the pack does not fit without it: R3, the user's, 2026-11-03)
RESERVED = list(classic.HIT_EFFECT_CELLS)
WOLF = classic.WOLF
# The old fork's last five (tools/data/t2_remake_stages.json "own_frame"):
# their lights' palette frames past the VRAM (t2_remake_stage.PALETTE_RAM)
OWN_FRAME = frozenset(gen.DATA.get('own_frame', []))
# Palettes a run (t2_remake_stage.CLUT_RUN): as the old fork's, or, for one
# of the last five whose runs find no room otherwise, a slot's width
LONG_RUN, SHORT_RUN = 64, 4
# ... and its lights' palettes (t2_remake_stage.PG_CHUNK) in runs of this many
SHORT_CHUNK = 4
# What the wolf's pack (the Expanded's tools/ttt1/spirit.py,
# Unknown-TTT1-wolf.glow, measured 2026-11-05) draws in WOLF: all but x
# 768..1023 at y 708..767 and x 676..767 at y 740..767, where the Expanded's
# pack.Relocation may put palettes.
WOLF_DRAWN = ((640, 512, 384, 196), (640, 708, 128, 32), (640, 740, 36, 28))
# The add-on's letters (src/core/tmst_overlay.c place_atlas(): a sheet of
# 192 x 61 (the UI font, Fira Sans, since 2026-11-06; FONT_ROOM's 64 rows
# hold it) in one row of pages, sought from the half's bottom right, y down 8
# and x left 64 at a time, off the stage's rectangles, TTT Hitspark's cells
# and, while Unknown fights, her whole wolf); FONT_ROOM the slots kept free
# for it when a "wolf_cut" stage leaves no place otherwise.
FONT_W, FONT_H = 192, 61
FONT_ROOM = (1024 - FONT_W, 960, FONT_W, 64)


def owners() -> dict:
    """{Tekken 2 stage: the recipe's key} of the stages with a Remake."""
    return {gen.stage_of(k): k for k in gen.DATA['arcade']}


def tekken3_zip() -> Path | None:
    """The Expanded setup's tekken3.zip (.setup/last-inputs.json), if it is still there."""
    try:
        path = json.loads((gen.ROOT / '.setup/last-inputs.json').read_text(encoding='utf-8')).get('tekken3')
    except (OSError, ValueError):
        return None
    return Path(path) if path and Path(path).is_file() else None


def sections(pack: bytes) -> list:
    n = struct.unpack_from('<I', pack, 8)[0]
    out = []
    for i in range(n):
        sid, off, size = struct.unpack_from('<4s2I', pack, 16 + 12 * i)
        out.append((sid, pack[off:off + size]))
    return out


ANIMATIONS = (b'ANIM', b'ANI2', b'ANI3', b'ANI4')


def frames_out(parts: list) -> list:
    """The animations' frames out of the VRAM (t2_remake_stage.Vram.ram():
    rectangles from y 1024, which the engine could not upload) into T2AN:
    u32 count, then each: the section it was (4 bytes), u16 x, y, w, h (its
    shown place, halfwords), period, entries, frames, mode (ANIx's; 0
    ANIM's), u16 per entry its frame (padded to 4 bytes), then the frames'
    pixels (w x h each). Its section goes; the runtime
    (src/tekken2/tmst_tekken2_stages.c) uploads the frame in turn, as the
    engine's ANIM does from the VRAM."""
    vram = dict(parts)[b'VRAM']
    n, o = struct.unpack_from('<I', vram)[0], 4
    kept, ram, every = [], {}, {}
    for _ in range(n):
        x, y, w, h = struct.unpack_from('<4H', vram, o)
        rect = vram[o:o + 8 + 2 * w * h]
        o += 8 + 2 * w * h
        every.setdefault((x, y), np.frombuffer(rect[8:], '<u2').reshape(h, w))
        if y >= 1024:
            ram[x, y] = every[x, y]
        else:
            kept.append(rect)
    if not ram:
        return parts
    out, anims = [], []
    for sid, data in parts:
        if sid not in ANIMATIONS:
            out.append((sid, data))
            continue
        x, y, w, h, period, count = struct.unpack_from('<6H', data)
        places = [struct.unpack_from('<2H', data, 12 + 4 * i) for i in range(count)]
        if not any(fy >= 1024 for _, fy in places):
            out.append((sid, data))
            continue
        mode = struct.unpack_from('<H', data, 12 + 4 * count)[0] if sid != b'ANIM' and len(data) >= 14 + 4 * count else 0
        unique = list(dict.fromkeys(places))
        pixels = b''
        for fx, fy in unique:
            frame = np.zeros((h, w), np.uint16)
            for k in range(0, w, 16):
                # the rectangle holding (fx + k, fy): a picture's 16 x 64 (its
                # top h rows), or a row of palettes (palette_frames()); in
                # RAM, or the shown one in the VRAM (Eternal Darkness's web)
                rx, ry = next((rx, ry) for (rx, ry), a in every.items()
                              if rx <= fx + k < rx + a.shape[1] and ry <= fy < ry + a.shape[0])
                frame[:, k:k + 16] = every[rx, ry][fy - ry:fy - ry + h, fx + k - rx:fx + k - rx + 16]
            pixels += frame.astype('<u2').tobytes()
        order = struct.pack(f'<{count}H', *(unique.index(p) for p in places))
        anims.append(sid + struct.pack('<8H', x, y, w, h, period, count, len(unique), mode)
                     + order + bytes(-len(order) % 4) + pixels)
    out = [(b'VRAM', struct.pack('<I', len(kept)) + b''.join(kept)) if sid == b'VRAM' else (sid, data)
           for sid, data in out]
    return out + [(b'T2AN', struct.pack('<I', len(anims)) + b''.join(anims))]


# The floor's cells under the fighters' shadows. The engine links a floor
# cell at main rank 1021 - FLOR's rank of it (its 100 bytes after the cells
# and the halves, 8 + 4000 in); Tekken 3 puts the fighters' shadows at rank
# 1007. The old fork's floors carry a Tekken 3 arcade stage's ranks (up to
# 33): a cell of more than 13 was drawn after the shadow, over it (the user:
# "the shadow is swallowed in a square, further on it shows again",
# 2026-11-05; Arizona 49 cells of 100). Its ranks capped at 9 (rank 1012):
# their order among themselves kept, all before the tiles (1010), the shadows
# and what walks on the floor (the critters, 1005) over them.
FLOOR_RANKS_AT, SHADOW_RANK = 8 + 4000, 1007
# 1011 above them: the Church's window light (T2GL, the runtime's glass_draw),
# under the tiles' 1010
FLOOR_RANK_MAX = 1021 - 1012


def floor_under_shadows(flor: bytes) -> bytes:
    """FLOR with no cell drawn after the fighters' shadows."""
    ranks = bytes(min(b, FLOOR_RANK_MAX) for b in flor[FLOOR_RANKS_AT:FLOOR_RANKS_AT + 100])
    return flor[:FLOOR_RANKS_AT] + ranks + flor[FLOOR_RANKS_AT + 100:]


def own_tiles(parts: list) -> list:
    """A stage fixed to the floor (FIXW: the Church): its tiles drawn by the
    add-on (src/tekken2/tmst_tekken2_extras.c own_tiles_draw), not by the
    engine: T2TL their copy, TILE empty (its tile size, no tiles). The
    engine's cone drops every tile as near to the camera as its grid's
    centre; fixed, the stage's centre is not where the fighters are, and the
    scenery near them went as they came to it (the user: "they may go up to
    the objects, only these must not vanish", 2026-11-05)."""
    ids = [sid for sid, _ in parts]
    if b'FIXW' not in ids or b'TILE' not in ids:
        return parts
    out = []
    for sid, data in parts:
        if sid == b'TILE':
            out.append((b'TILE', data[:4] + struct.pack('<I', 0)))
            out.append((b'T2TL', data))
        else:
            out.append((sid, data))
    return out


def rewritten(pack: bytes, extra: list) -> bytes:
    """The pack with its animations' frames out of the VRAM (frames_out()),
    its objects' sections under the add-on's names, its floor under the
    fighters' shadows (floor_under_shadows()) and extra added."""
    parts = [(RENAMED.get(sid, sid), floor_under_shadows(data) if sid == b'FLOR' else data)
             for sid, data in frames_out(sections(pack))] + list(extra)
    parts = own_tiles(parts)
    table, body, off = b'', b'', 16 + 12 * len(parts)
    for sid, data in parts:
        data = data + bytes(-len(data) % 4)
        table += struct.pack('<4s2I', sid, off, len(data))
        body += data
        off += len(data)
    return pack[:8] + struct.pack('<2I', len(parts), off) + table + body


# The fighters' light (T2LT), the Classic's rule (tools/tekken2_stages.py):
# our fights are Tekken 3's arena 9's, whose light is dim and orange; every
# Remake stage takes arena 8's (Tekken 3's daylight: back 0x898, a white
# light) but the dark ones, which keep arena 9's and their FDIM (D15 b, the
# user's, 2026-11-05): Church, Pagoda, Serene Forest, Taj Mahal, Mirror
# Darkness (and Eternal Darkness, the Classic's for now).
DAY_ARENA = classic.DAY_ARENA
DARK_LIGHT = classic.DARK_LIGHT
# Dark on the Remake only: Nowhere Desert's Remake is at night (its recipe's
# "fighter_light", FDIM), its Classic by day (D3 a, the user's, 2026-11-07).
REMAKE_DARK = frozenset({12})


def ours(stage: int, cfg: dict) -> list:
    """The add-on's sections, as the Classic writes them: T2FX the fighters'
    light (the recipe's "fighter_light", else as the game sets it; Mirror
    Darkness dark as the Classic's), T2LT the arena whose light the fighters
    take (DAY_ARENA, not on DARK_LIGHT), T2MR the mirror."""
    lay = classic.layout(stage)
    dim = round(0x80 * cfg['fighter_light']) if cfg.get('fighter_light') else \
        lay.get('dim', classic.NO_DIM) if cfg.get('night') else classic.NO_DIM
    out = [(b'T2FX', struct.pack('<2H', dim, 0))]
    if stage not in DARK_LIGHT and stage not in REMAKE_DARK:
        out.append((b'T2LT', struct.pack('<2H', DAY_ARENA, 0)))
    if lay.get('mirror'):
        out.append((b'T2MR', struct.pack('<6i', *lay['mirror'])))
    return out


def high_cells(pack: bytes) -> int:
    """The high half's 16 x 64 cells the pack's VRAM rectangles touch."""
    data = dict(sections(pack))[b'VRAM']
    n, o, used = struct.unpack_from('<I', data)[0], 4, set()
    for _ in range(n):
        x, y, w, h = struct.unpack_from('<4H', data, o)
        o += 8 + 2 * w * h
        used |= {(cx, cy) for cx in range(x // 16, (x + w + 15) // 16) for cy in range(max(y, 512) // 64, (y + h + 63) // 64)
                 if cy >= 8}
    return len(used)


# The storm the lightning's flashes and thunder come from: the Expanded's TTT
# stage 4 (Hwoarang's temple; TTT1 Stages' pack, format 4, STRM and THND),
# the same storm (0x8015C2A8) the old fork took from its TTT1 import
# ("like": workspace/ttt1-import/stages/arcade-baek.ast).
STORM_PACKS = ['build-release/mods/ttt-stages/stage04.ast', 'mods/ttt-stages/stage04.ast',
               'workspace/ttt-stages/pack/stage04.ast']
LIGHT_FRAMES = 48                       # the flash's light on the fighters fades over these (the old LGHT's)
LIKE_NAME = 'storm-like.ast'            # out/: the "like" pack made from it (not staged)


def storm_pack(root: Path | None = None) -> Path | None:
    """The Expanded's TTT stage 4 pack, if its setup made one."""
    for rel in STORM_PACKS:
        p = (root or gen.ROOT) / rel
        if p.is_file():
            return p
    return None


def ttt_sections(pack: bytes) -> dict:
    """A format 4 pack's sections (its table from byte 24)."""
    magic, version, _, n = struct.unpack_from('<4s2HI', pack)
    if magic != b'ASTG' or version != 4:
        raise ValueError('not a TTT stage pack')
    out = {}
    for i in range(n):
        sid, off, size = struct.unpack_from('<4s2I', pack, 24 + 12 * i)
        out[sid] = pack[off:off + size]
    return out


def storm_like(ttt: bytes) -> dict:
    """{LGHT, THND} as the old fork's runtime reads them (its TTT1 pack's),
    from a TTT stage pack's STRM and THND:
    LGHT: s16 thresholds x 5; u16 forced frames x 2; u8 their counters x 2;
      u8 patterns, 0; u8 lengths, u8 next (4 then 5, else 0xFF); the
      patterns (1 the lit sky, 0 the plain one); padded; u16 lights, frames
      the light fades over; u32 rgb per flash type.
    THND: u16 sounds, u16 flash types; u8 sound per type (0xFF none),
      padded; per sound u32 frames, s16 L, R at 44 100 Hz (the TTT pack's
      mono on both sides, as the Expanded plays it)."""
    sec = ttt_sections(ttt)
    s = sec[b'STRM']
    thresholds = struct.unpack_from('<5h', s)
    colours = [s[12 + 4 * k:15 + 4 * k] for k in range(6)]
    seqs, p = [], 36
    for _ in range(6):
        n = s[p]
        seqs.append([x - 256 if x > 127 else x for x in s[p + 1:p + 1 + n]])
        p += 1 + n
    tail = struct.unpack_from('<14H', s, len(s) - 28)
    sounds = [tail[2 * k] for k in range(5)]                    # (sound, voice) per flash type 0..4
    forced = [(tail[10], tail[11]), (tail[12], tail[13])]       # (idle frame, counter)
    pats = [[v for v in q if v != -1] for q in seqs]
    lg = struct.pack('<5h', *thresholds) + struct.pack('<2H', *(f for f, _ in forced)) \
        + bytes(c for _, c in forced) + bytes([len(pats), 0]) + bytes(len(q) for q in pats) \
        + bytes(5 if k == 4 else 0xFF for k in range(len(pats))) + b''.join(bytes(q) for q in pats)
    lg += bytes(-len(lg) % 4) + struct.pack('<2H', len(colours), LIGHT_FRAMES) \
        + b''.join(struct.pack('<I', c[0] | c[1] << 8 | c[2] << 16) for c in colours)
    th = sec[b'THND']
    have = {}
    for i in range(struct.unpack_from('<I', th)[0]):
        sound, _, frames, off = struct.unpack_from('<2H2I', th, 4 + 12 * i)
        have[sound] = np.frombuffer(th, '<i2', frames, off)
    order = list(dict.fromkeys(x for x in sounds if x in have))
    table = bytes(order.index(x) if x in order else 0xFF for x in sounds) + b'\xff'      # type 5: none
    thnd = struct.pack('<2H', len(order), len(table)) + table + bytes(-len(table) % 4)
    for x in order:
        mono = have[x]
        thnd += struct.pack('<I', len(mono)) + np.repeat(mono, 2).astype('<i2').tobytes()
    return {b'LGHT': lg, b'THND': thnd}


def write_like(path: Path, parts: dict) -> None:
    """A format 3 pack holding only the given sections (the generator's "like")."""
    body, table, off = b'', b'', 16 + 12 * len(parts)
    for sid, data in parts.items():
        data = data + bytes(-len(data) % 4)
        table += struct.pack('<4s2I', sid, off, len(data))
        body += data
        off += len(data)
    path.write_bytes(b'ASTG' + struct.pack('<2H2I', 3, 0, len(parts), off) + table + body)


def fitted(owner: str, src, tekken3: Path, temp: Path, cfg: dict, room: tuple = ()) -> tuple[dict, str]:
    """gen.build() off Unknown's wolf, else (only when it does not fit
    without it) on it too: its report and "free" or "used". room: more
    rectangles kept free (FONT_ROOM)."""
    try:
        gen.RESERVED[:] = RESERVED + [WOLF, *room]
        return gen.build(owner, src, tekken3, temp, cfg), 'free'
    except SystemExit as error:
        if 'do not fit' not in str(error):
            raise
    gen.RESERVED[:] = RESERVED + [*room]
    return gen.build(owner, src, tekken3, temp, cfg), 'used'


def on_wolf(pack: bytes) -> int:
    """Texels of the pack's VRAM rectangles (pictures and palettes) on what
    the wolf draws (WOLF_DRAWN)."""
    data = dict(sections(pack)).get(b'VRAM', b'')
    if not data:
        return 0
    n, o, hit = struct.unpack_from('<I', data)[0], 4, 0
    for _ in range(n):
        x, y, w, h = struct.unpack_from('<4H', data, o)
        o += 8 + 2 * w * h
        for wx, wy, ww, wh in WOLF_DRAWN:
            hit += max(0, min(x + w, wx + ww) - max(x, wx)) * max(0, min(y + h, wy + wh) - max(y, wy))
    return hit


def font_place(pack: bytes, wolf: bool = True) -> tuple[int, int] | None:
    """Where the add-on's letters go beside the pack while Unknown fights
    (FONT_W x FONT_H, as tmst_overlay.c place_atlas() seeks it; wolf False:
    while she does not), or None."""
    data = dict(sections(pack)).get(b'VRAM', b'')
    taken = list(classic.HIT_EFFECT_CELLS) + ([WOLF] if wolf else [])
    if data:
        n, o = struct.unpack_from('<I', data)[0], 4
        for _ in range(n):
            x, y, w, h = struct.unpack_from('<4H', data, o)
            o += 8 + 2 * w * h
            taken.append((x, y, w, h))
    for y in range(1024 - FONT_H, 511, -8):
        if (y - 512) // 256 != (y + FONT_H - 1 - 512) // 256:    # in one row of pages
            continue
        for x in range(1024 - FONT_W, -1, -64):
            if not any(x < rx + rw and rx < x + FONT_W and y < ry + rh and ry < y + FONT_H for rx, ry, rw, rh in taken):
                return x, y
    return None


def wolf_name(name: str) -> str:
    """The pack drawn while Unknown fights, when a stage has one
    (stageNNw.ast beside stageNN.ast; the runtime's hand_over()). The
    Remake has none since 2026-12 (its packs leave the wolf's area free):
    an old one is removed."""
    return name[:-4] + 'w' + name[-4:]


def low_priority() -> tuple[list[str], dict]:
    """(a command's prefix, subprocess options) for a stage's process at a
    lower priority than the player's programs: the setup keeps the computer
    usable, and takes the same time when nothing else wants the processors.
    Windows: below normal; macOS, Linux: nice 5 (nothing where there is no
    nice)."""
    if os.name == 'nt':
        return [], {'creationflags': subprocess.BELOW_NORMAL_PRIORITY_CLASS}
    nice = shutil.which('nice')
    return ([nice, '-n', '5'] if nice else []), {}


# What a process short of memory leaves: Python's MemoryError (numpy's
# "_ArrayMemoryError: Unable to allocate"), Linux's OOM killer (SIGKILL),
# Windows' STATUS_NO_MEMORY.
MEMORY_WORDS = ('MemoryError', 'Unable to allocate', 'Cannot allocate memory')
NO_MEMORY_CODES = (-9, 0xC0000017)


def short_of_memory(code: int, text: str) -> bool:
    """A stage's process failed for want of memory (run_background()'s code
    and text): worth building again alone."""
    return code != 0 and (code in NO_MEMORY_CODES or any(w in text for w in MEMORY_WORDS))


def run_background(stage: int, out: Path, disc: Path, tekken3: Path, like: Path | None) -> tuple[dict | None, str, int]:
    """One stage of tools/data/t2_remake_backgrounds.json built by
    tools/t2_remake_background.py in a process of its own (the generator's
    settings and hooks are its module's), at a low priority (low_priority()):
    (its report, None on a failure; what it printed; its exit code)."""
    prefix, options = low_priority()
    cmd = prefix + [sys.executable, str(ADDON / 'tools/t2_remake_background.py'), '--stage', str(stage),
                    '--out', str(out), '--disc', str(disc), '--tekken3', str(tekken3)]
    if like:
        cmd += ['--like', str(like)]
    env = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
    p = subprocess.run(cmd, cwd=ADDON, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env,
                       **options)
    text = p.stdout + p.stderr
    result = next((json.loads(line[7:]) for line in reversed(p.stdout.splitlines()) if line.startswith('RESULT ')), None)
    return (result if p.returncode == 0 else None), text, p.returncode


def last_line(text: str) -> str:
    """A failed build's reason: its last line that says something."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else 'no output'


def convert(disc: Path, out: Path, tekken3: Path | None, say=print, only=None, storm: Path | None = None,
            workers: int = 1) -> list[str]:
    """The 23 packs into out/remake: the stages of
    tools/data/t2_remake_backgrounds.json from their backgrounds (out/pictures,
    where tools/t2_remake_patch.py puts them; run_background(), workers at a
    time), Mirror Darkness from its recipe (no background); the lightning's
    flashes and thunder from storm, TTT's stage 4 pack, when given. Without
    tekken3.zip every stage is the Classic's pack. A stage whose process ran
    short of memory (short_of_memory()) is built again alone once the others
    are done; a stage that fails is said ("FAILED: ..."), what it printed
    too, and has no pack. Returns the packs' names relative to out."""
    import concurrent.futures
    import t2_remake_background as background
    folder = out / REMAKE
    # without tekken3.zip only the Classic's copies come here, and gen.build()
    # (which makes the folder otherwise) never runs: a fresh install had none (issue #32)
    folder.mkdir(parents=True, exist_ok=True)
    stages = list(only if only is not None else range(len(classic.NAMES)))
    for stage in stages:                        # the packs of the stages made now: again (no old one left)
        (folder / classic.pack_name(stage)).unlink(missing_ok=True)
        (folder / wolf_name(classic.pack_name(stage))).unlink(missing_ok=True)
    names = []
    if not tekken3:
        for stage in stages:
            name = classic.pack_name(stage)
            shutil.copyfile(out / classic.CLASSIC / name, folder / name)
            names.append(f'{REMAKE}/{name}')
            say(f'Tekken 2 stage {stage:2} {classic.NAMES[stage]}: the Classic, {(folder / name).stat().st_size} bytes')
        return names
    like = out / LIKE_NAME
    like.unlink(missing_ok=True)
    if storm:
        try:
            write_like(like, storm_like(storm.read_bytes()))
        except (OSError, ValueError, KeyError, struct.error) as error:
            say(f'lightning: {storm}: {error}; no flashes')
            like.unlink(missing_ok=True)
    like = like if like.is_file() else None
    built = background.backgrounds()
    by_stage = owners()

    def done(stage: int, result: dict | None, text: str) -> None:
        print(text.rstrip(), flush=True)        # what the build printed (the setup: its details)
        if result is None:
            say(f'Tekken 2 stage {stage:2} {classic.NAMES[stage]}: FAILED: {last_line(text)}')
            return
        names.append(result['name'])
        say(f'Tekken 2 stage {stage:2} {classic.NAMES[stage]}: Remake {result["bytes"]} bytes, far {result["far"]}')

    # the slowest first (the most rows of animation), so that the last to finish are short ones
    queue = sorted((s for s in stages if s in built), key=lambda s: -len(json.dumps(built[s])))
    again = []                                  # short of memory beside the others: alone at the end
    with concurrent.futures.ThreadPoolExecutor(max(1, workers)) as pool:
        jobs = {pool.submit(run_background, s, out, disc, tekken3, like): s for s in queue}
        for stage in [s for s in stages if s not in built]:
            text = ''
            try:
                text = mirror_like(stage, by_stage, out, disc, tekken3, like)
                done(stage, {'name': f'{REMAKE}/{classic.pack_name(stage)}',
                             'bytes': (folder / classic.pack_name(stage)).stat().st_size, 'far': 'none'}, text)
            except (SystemExit, ValueError, OSError, KeyError) as error:
                done(stage, None, f'{text}\n{type(error).__name__}: {error}')
        for job in concurrent.futures.as_completed(jobs):
            result, text, code = job.result()
            if result is None and workers > 1 and short_of_memory(code, text):
                print(text.rstrip(), flush=True)
                again.append(jobs[job])
                continue
            done(jobs[job], result, text)
    for stage in again:
        print(f'Tekken 2 stage {stage:2} {classic.NAMES[stage]}: short of memory beside the others, again alone',
              flush=True)
        done(stage, *run_background(stage, out, disc, tekken3, like)[:2])
    order = {f'{REMAKE}/{classic.pack_name(s)}': s for s in stages}
    return sorted(names, key=lambda n: order.get(n, 99))


def mirror_like(stage: int, by_stage: dict, out: Path, disc: Path, tekken3: Path, like: Path | None) -> str:
    """A stage without a background (Mirror Darkness): its recipe as it is
    (no panorama), off Unknown's wolf (fitted()). Returns what it printed."""
    import contextlib
    import io
    owner = by_stage[stage]
    name = classic.pack_name(stage)
    temp = out / REMAKE / (name + '.part')
    gen.PICTURES[:] = [str(out / PICTURES)]
    gen.LIKE.clear()
    if like:
        for c in gen.DATA['arcade'].values():
            if c.get('lightning', {}).get('like'):
                gen.LIKE[c['lightning']['like']] = str(like)
    gen.PALETTE_RAM = owner in OWN_FRAME
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed), open_disc(disc) as d:
            cfg = gen.DATA['arcade'][owner]
            fitted(owner, classic.Source(d), tekken3, temp, cfg)
            pack = rewritten(temp.read_bytes(), ours(stage, cfg))
    finally:
        gen.PALETTE_RAM = False
        temp.unlink(missing_ok=True)
    (out / REMAKE / name).write_bytes(pack)
    return printed.getvalue()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--disc', type=Path, help='the Tekken 2 disc (default: the one the setup remembered)')
    ap.add_argument('--tekken3', type=Path, help="tekken3.zip (default: the Expanded setup's)")
    ap.add_argument('--root', type=Path, default=classic.EXPANDED, help='the Expanded folder')
    ap.add_argument('--stage', type=int, nargs='*', help='only these stages')
    ap.add_argument('--workers', type=int, default=1, help='stages built at once')
    args = ap.parse_args(argv)
    disc = args.disc or classic.find_disc(ADDON / 'workspace')
    if not disc:
        print('no Tekken 2 disc (give --disc, or run the setup)')
        return 1
    convert(disc, args.root / classic.OUT, args.tekken3 or tekken3_zip(), only=args.stage,
            storm=storm_pack(args.root), workers=args.workers)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
