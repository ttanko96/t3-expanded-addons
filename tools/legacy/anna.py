"""Anna's Legacy costumes, on the TTT1 models (the user's request, 2026-12-17,
docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, FMV: the user's own costume (the TMST Editor; the TMST-Workspace's Anna-FMV): a red top, black
leather trousers and boots, black hair, white earrings, made again from the player's TTT1 import:
- the model: Anna's P1 (the head) and Nina's P4 (the body, its moves' bones the same) with the user's
  modelling: the paint pack's layer "model", the difference between those two .3dm (one after the other)
  and the user's, byte for byte (paint.made);
- the textures (LAYOUT): eight tiles of those two as they are (TAKEN: the face and its expressions, the
  leather), the user's paint on the others, every texel (the pack's tileNN; what it has not is
  transparent: the hair's ends, round the earring);
- .relocs from the model's pointers; .face: the face's expressions in this layout; .acc: the springs (ACC).
Without the Tekken 2 disc the costume is left out (the pack opens with it).
"""
from __future__ import annotations
import struct
from pathlib import Path

from . import paint as P, tim as T, yoshimitsu as Y

NAME = 'Anna'
HEAD, BODY = 'Anna-Native-TTT1-arcade-P1', 'Nina-Native-TTT1-arcade-P4'
# Their tiles as the Expanded's converter lays them (VRAM place, words, rows); another layout is not taken.
HEAD_LAYOUT = [(40, 0, 16, 48), (40, 48, 16, 48), (88, 0, 16, 48), (104, 0, 16, 48), (0, 0, 16, 64), (0, 64, 16, 64),
               (40, 96, 16, 32), (16, 0, 16, 64), (72, 0, 16, 48), (72, 48, 8, 32), (72, 80, 4, 30), (16, 64, 16, 64),
               (72, 112, 8, 16), (88, 48, 16, 32), (32, 0, 8, 64), (32, 64, 8, 64), (76, 80, 4, 32), (80, 48, 8, 16)]
BODY_LAYOUT = [(0, 0, 16, 64), (0, 64, 16, 64), (16, 0, 16, 64), (16, 64, 16, 64), (112, 0, 8, 32), (104, 48, 16, 32),
               (32, 0, 16, 64), (88, 64, 16, 48), (32, 64, 16, 64), (64, 64, 8, 64), (72, 64, 8, 64), (96, 0, 16, 48),
               (80, 0, 4, 64), (48, 0, 16, 64), (48, 64, 8, 64), (104, 80, 16, 32), (88, 112, 8, 16), (120, 0, 4, 32),
               (80, 64, 8, 64), (88, 0, 8, 64), (64, 0, 16, 64)]
# The costume's: VRAM place, bits a texel, the palette's VRAM place.
LAYOUT = [((28, 64, 16, 48), 8, (0, 0)), ((44, 64, 16, 48), 8, (0, 0)), ((64, 0, 16, 48), 8, (0, 0)),
          ((80, 0, 16, 48), 8, (0, 0)), ((0, 0, 16, 64), 8, (0, 0)), ((96, 0, 16, 48), 8, (0, 0)),
          ((16, 0, 16, 64), 8, (0, 1)), ((28, 112, 8, 16), 4, (48, 2)), ((48, 0, 8, 64), 4, (80, 2)),
          ((60, 64, 4, 32), 4, (96, 2)), ((112, 48, 8, 32), 4, (0, 3)), ((80, 48, 16, 32), 4, (16, 3)),
          ((112, 0, 16, 48), 4, (32, 3)), ((32, 0, 16, 64), 8, (0, 1)), ((56, 0, 8, 64), 4, (48, 3)),
          ((0, 64, 8, 64), 4, (64, 3)), ((64, 48, 16, 48), 4, (80, 3)), ((24, 64, 4, 64), 4, (192, 3)),
          ((8, 64, 8, 64), 4, (208, 3)), ((96, 48, 16, 32), 4, (96, 3)), ((16, 64, 8, 64), 4, (144, 3))]
TAKEN = {HEAD: {0: 0, 1: 1, 2: 2, 3: 3, 5: 8}, BODY: {12: 7, 14: 9, 16: 11}}    # tile: theirs
PAINTED = frozenset(range(21)) - {i for t in TAKEN.values() for i in t}

# .face (tools/ttt1_import.py): the shown face's place and size, the blink, the expressions' places (tiles
# 5; 0, 1, 2, 3), the flags' expressions.
FACE = (*LAYOUT[5][0], 4, 4, *(v for i in (0, 1, 2, 3) for v in LAYOUT[i][0][:2]), 1, 2)
# .acc (ACC1, tools/ttt1/accessories.py): per bone 18..21 its number and twelve words; 0xffff: none. The
# earrings (row 23) and the chest (row 24).
ACC = ((0xffff, ()), (0xffff, ()), (22, (32, 1, 128, 32, 128, 128, 0, 0, 0, 0, 0, 0)),
       (21, (32, 2, 18, 14, 112, 191, 0, 0, 0, 0, 0, 0)))


def textures(ttt1: Path) -> bytes:
    """The .tim before the user's paint: TAKEN's tiles, the others empty (transparent)."""
    data = b''.join(Y.tim_of(bpp, clut, [0] * (16 if bpp == 4 else 256), rect, bytes(rect[2] * 2 * rect[3]))
                    for rect, bpp, clut in LAYOUT)
    new = {}
    for name, layout in ((HEAD, HEAD_LAYOUT), (BODY, BODY_LAYOUT)):
        src = (ttt1 / f'{name}.tim').read_bytes()
        tiles = T.parse(src)
        if [t.rect for t in tiles] != layout:
            raise ValueError(f'{name}.tim: not the layout this recipe knows (another TTT1 import?)')
        new.update({i: T.decode(src, tiles[j]) for i, j in TAKEN[name].items()})
    out = bytearray(data)
    T.encode(out, T.parse(data), new, full=True)
    return bytes(out)


def fmv(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder and the paint pack."""
    costume = f'{NAME}-Legacy-1'
    P.over_stock(costume, ttt1)
    if {f'tile{i:02d}' for i in PAINTED} - P.layers(costume).keys():
        raise ValueError(f'the paint pack has not all of {costume}\'s tiles')
    tim = P.painted(costume, textures(ttt1))
    m = P.made(costume, 'model', b''.join((ttt1 / f'{n}.3dm').read_bytes() for n in (HEAD, BODY)))
    return {'tim': tim, '3dm': m, 'relocs': Y.relocs(m), 'face': b'FACE' + struct.pack('<16H', *FACE), 'acc': Y.acc(ACC)}


COSTUMES = [(1, fmv, 'FMV')]
