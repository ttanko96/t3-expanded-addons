#!/usr/bin/env python3
"""Tekken 2 Content's Stages, Performance: the Remake's packs with only their
background and the floor (issue #13; the user's, 2026-12-08: "a Remakek
hátterei + animációi, viszont a padlón meg a pályán egyetlen hozzáadott 3d
animációt se ..., csak natúran a padló és az új háttér").

    python tools/t2_performance_stages.py [--root <the Expanded folder>]

From addons/tmst/workspace/t2-stages/remake/stageNN.ast into .../performance/
under the same names, each pack's sections filtered (performance(); no
stage built again: all 23 in about a second); the runtime
(src/tekken2/tmst_tekken2_stages.c) draws them when GAME OPTION's TEKKEN 2
STAGES says PERFORMANCE. The Remake's packs are only read.

- kept: the background (VRAM, CLUT, FARB, the animations ANIx and T2AN,
  the sunset's palettes), the floor (FLOR, TRIG; Hong Kong's running lights
  T2CH, T2BL, Tekken 2's own), the fighters' light (T2FX, T2LT, FDIM), the
  lightning (FARV, T2LW, LGHT, THND, FLIT), the mirror, and what the measure
  found free (docs: handoff_issue13; the user's: "ha ingyen vannak akkor
  maradjon, mert a hangulathoz hozzáad"): the dust where a fighter falls
  (DUST), the falling leaves and petals (FTHR), the fireflies and
  butterflies (FFLY), the rain (RAIN);
- left out (DROP): the 3D scenery (TILE emptied: its tile size, no tiles;
  T2TL, the Church's, its walls COLL and its anchor FIXW, its window light
  on the floor T2GL) and every moving object on the stage (the models
  T2OB, T2RT, T2OA; the eagle EAGL, the grass GRAS, the ship SHIP, the birds
  and creatures GULL) and the oil lamps' flames on the gone lamps (DIYA);
- fewer (tools/data/t2_performance_stages.json "stages"): Taj Mahal's
  fireflies none, its petals 90 -> 30 (155 us and 52 translucent
  triangles measured), Serene Forest's leaves 80 -> 30.

A Remake pack that is the Classic's copy (no tekken3.zip): copied as it is.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
import sys
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
import tekken2_stages as classic  # noqa: E402

# Increase whenever the packs this writes change: the setup makes them again.
VERSION = 4
REMAKE = 'remake'
PERFORMANCE = 'performance'
RECIPE = ADDON / 'tools/data/t2_performance_stages.json'
DROP = (b'T2TL', b'COLL', b'FIXW', b'T2GL', b'T2OB', b'T2RT', b'T2OA', b'EAGL', b'GRAS', b'SHIP', b'GULL', b'DIYA')
# the sections whose first int16 is how many there are
COUNTED = (b'FTHR', b'FFLY', b'RAIN')


def recipe(path: Path = RECIPE) -> dict:
    """{stage: its rule} (the recipe's "stages")."""
    data = json.loads(path.read_text(encoding='utf-8'))
    return {int(k): v for k, v in data['stages'].items()}


def sections(pack: bytes) -> list:
    n = struct.unpack_from('<I', pack, 8)[0]
    out = []
    for i in range(n):
        sid, off, size = struct.unpack_from('<4s2I', pack, 16 + 12 * i)
        out.append((sid, pack[off:off + size]))
    return out


def packed(head: bytes, parts: list) -> bytes:
    """A format 3 pack of parts after head's first 8 bytes (magic, format,
    number), as tools/t2_remake_stages.py rewritten() writes it."""
    table, body, off = b'', b'', 16 + 12 * len(parts)
    for sid, data in parts:
        data = data + bytes(-len(data) % 4)
        table += struct.pack('<4s2I', sid, off, len(data))
        body += data
        off += len(data)
    return head[:8] + struct.pack('<2I', len(parts), off) + table + body


def lowered(data: bytes, n: int) -> bytes:
    have = struct.unpack_from('<h', data)[0]
    return struct.pack('<h', min(have, n)) + data[2:] if have > n else data


def remade(pack: bytes) -> bool:
    """The Remake's own pack (not the Classic's copy: no tekken3.zip)."""
    return any(sid in (b'T2AN', b'T2OB', b'FDIM', b'DUST') for sid, _ in sections(pack))


def performance(pack: bytes, rule: dict | None = None) -> bytes:
    """The pack with only its background and floor (DROP gone, TILE
    emptied), rule's "drop" also gone and its "counts" lowered."""
    rule = rule or {}
    drop = set(DROP) | {s.encode() for s in rule.get('drop', [])}
    counts = {k.encode(): v for k, v in rule.get('counts', {}).items()}
    parts = []
    for sid, data in sections(pack):
        if sid in drop:
            continue
        if sid == b'TILE' and len(data) >= 8:
            data = data[:4] + struct.pack('<I', 0)          # its tile size, no tiles
        if sid in counts and sid in COUNTED and len(data) >= 2:
            data = lowered(data, counts[sid])
        parts.append((sid, data))
    return packed(pack, parts)


def stage_of(name: str) -> int | None:
    m = re.fullmatch(r'stage(\d\d)w?\.ast', name)
    return int(m.group(1)) if m else None


def convert(out: Path, say=print, rules: dict | None = None) -> list[str]:
    """out/remake/stage*.ast into out/performance (nothing else stays there).
    Returns their names relative to out."""
    rules = recipe() if rules is None else rules
    src, dst = out / REMAKE, out / PERFORMANCE
    dst.mkdir(parents=True, exist_ok=True)
    names, made = [], set()
    for path in sorted(src.glob('stage*.ast')):
        stage = stage_of(path.name)
        if stage is None:
            continue
        pack = path.read_bytes()
        if remade(pack):
            result = performance(pack, rules.get(stage))
            (dst / path.name).write_bytes(result)
            say(f'Tekken 2 stage {stage:2} {classic.NAMES[stage]}: Performance {path.name}, '
                f'{len(pack)} -> {len(result)} bytes')
        else:
            shutil.copyfile(path, dst / path.name)
            say(f'Tekken 2 stage {stage:2} {classic.NAMES[stage]}: Performance {path.name}, the Classic, '
                f'{len(pack)} bytes')
        names.append(f'{PERFORMANCE}/{path.name}')
        made.add(path.name)
    for old in dst.glob('*.ast'):
        if old.name not in made:
            old.unlink()
    return names


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', type=Path, default=classic.EXPANDED, help='the Expanded folder')
    args = ap.parse_args(argv)
    out = args.root / classic.OUT
    if not (out / REMAKE).is_dir():
        print(f'no Remake packs in {out / REMAKE} (run the setup)')
        return 1
    convert(out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
