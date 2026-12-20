"""Armor King's Legacy costumes, on his TTT1 model (a guest's: Armorking-TTT1-arcade-P1; the user's
request, 2026-12-17, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, BLACK BAND: the user's own costume (the TMST Editor; the TMST-Workspace's
Armorking-TTT1-arcade-P1-BlackBand): his P1 without the armour on the chest and the arms, bare skin and
a black band on each wrist, made again from the player's P1:
- the textures: the user's paint on seven tiles (PAINTED; the paint pack's tileNN), the others as they are;
- the model: the paint pack's layer "model", the difference between P1's .3dm and the user's (the arms'
  rows 12, 13, 16, 17 and two prims of the shoulders' spikes: UVs and materials; the shape is P1's), byte
  for byte (paint.made). Its pointers stay where they were, so .relocs is P1's; .acc P1's first four
  springs (yoshimitsu.four_springs).
Without the Tekken 2 disc the costume is left out (the pack opens with it).
"""
from __future__ import annotations
from pathlib import Path

from . import paint as P, tim as T, yoshimitsu as Y

NAME = 'Armorking'
P1 = 'Armorking-TTT1-arcade-P1'
# P1's tiles as the Expanded's converter lays them (VRAM place, words, rows); another layout is not painted.
P1_LAYOUT = [(84, 56, 12, 24), (80, 96, 4, 16), (122, 36, 4, 32), (84, 80, 6, 24), (114, 40, 8, 32), (122, 0, 6, 36),
             (92, 0, 6, 56), (48, 64, 16, 32), (16, 96, 16, 32), (16, 64, 32, 32), (0, 0, 16, 64), (126, 36, 2, 16),
             (16, 0, 16, 64), (32, 0, 16, 64), (48, 0, 16, 64), (114, 0, 8, 40), (68, 0, 16, 56), (64, 0, 4, 64),
             (68, 56, 16, 40), (0, 64, 16, 40), (84, 0, 8, 56), (32, 96, 16, 32), (98, 0, 16, 48), (90, 80, 8, 16),
             (98, 48, 16, 48), (64, 64, 4, 24), (48, 96, 16, 32), (114, 72, 12, 24), (64, 96, 16, 32)]
PAINTED = frozenset((7, 11, 12, 14, 16, 17, 26))     # the chest, the back, the arms, the collar, the head (17)


def black_band(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder and the paint pack."""
    costume = f'{NAME}-Legacy-1'
    P.over_stock(costume, ttt1)
    if {f'tile{i:02d}' for i in PAINTED} - P.layers(costume).keys():
        raise ValueError(f'the paint pack has not all of {costume}\'s tiles')
    read = lambda ext: (ttt1 / f'{P1}.{ext}').read_bytes()
    data = read('tim')
    if [t.rect for t in T.parse(data)] != P1_LAYOUT:
        raise ValueError(f'{P1}.tim: not the layout this recipe knows (another TTT1 import?)')
    return {'tim': P.painted(costume, data), '3dm': P.made(costume, 'model', read('3dm')),
            'relocs': read('relocs'), 'acc': Y.four_springs(read('acc'))}


COSTUMES = [(1, black_band, 'BLACK BAND')]
