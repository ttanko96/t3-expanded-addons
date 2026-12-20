"""Kazuya's Legacy costumes, on his TTT1 model (a guest's: Kazuya-TTT1-arcade-P1; the user's request,
2026-12-18, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, FARMER: the user's own costume (the TMST Editor; the TMST-Workspace's "Kazuya TTT1 P1 - Farmer"):
a white tank top, ripped blue jeans, red gloves and sneakers, made again from the player's P1:
- the textures: the user's paint on ten tiles (PAINTED; the paint pack's tileNN), the others as they are;
- the model: the paint pack's layer "model", the difference between P1's .3dm and the user's (shape, UVs,
  materials), byte for byte (paint.made); .relocs from its pointers, .face P1's, .acc P1's
  first four springs (yoshimitsu.four_springs).
Without the Tekken 2 disc the costume is left out (the pack opens with it).
"""
from __future__ import annotations
from pathlib import Path

from . import paint as P, tim as T, yoshimitsu as Y

NAME = 'Kazuya'
P1 = 'Kazuya-TTT1-arcade-P1'
# P1's tiles as the Expanded's converter lays them (VRAM place, words, rows); another layout is not painted.
P1_LAYOUT = [(0, 0, 16, 64), (0, 64, 16, 64), (80, 104, 16, 24), (80, 40, 16, 32), (16, 0, 16, 64), (16, 64, 16, 64),
             (32, 0, 16, 64), (32, 64, 16, 64), (120, 0, 8, 32), (48, 0, 16, 64), (80, 0, 16, 40), (80, 72, 16, 32),
             (96, 0, 16, 32), (64, 64, 16, 56), (96, 32, 16, 32), (96, 64, 16, 32), (96, 96, 16, 32), (112, 0, 8, 64),
             (64, 120, 16, 8), (48, 64, 16, 64), (120, 32, 8, 32), (64, 0, 16, 64), (112, 64, 16, 24), (112, 88, 8, 40),
             (120, 88, 8, 40)]
PAINTED = frozenset((2, 3, 4, 7, 14, 15, 16, 18, 21, 22))


def farmer(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder and the paint pack."""
    costume = f'{NAME}-Legacy-1'
    P.over_stock(costume, ttt1)
    if {f'tile{i:02d}' for i in PAINTED} - P.layers(costume).keys():
        raise ValueError(f'the paint pack has not all of {costume}\'s tiles')
    read = lambda ext: (ttt1 / f'{P1}.{ext}').read_bytes()
    data = read('tim')
    if [t.rect for t in T.parse(data)] != P1_LAYOUT:
        raise ValueError(f'{P1}.tim: not the layout this recipe knows (another TTT1 import?)')
    m = P.made(costume, 'model', read('3dm'))
    return {'tim': P.painted(costume, data), '3dm': m, 'relocs': Y.relocs(m), 'face': read('face'), 'acc': Y.four_springs(read('acc'))}


COSTUMES = [(1, farmer, 'FARMER')]
