"""A converted TTT1 model's skeleton, as Tekken 3 lays it out (the Expanded removed its
tools/ttt1/anim_model.py in 1.6.0; the Legacy costumes' pose.py and texedit need these):

- P2R: the engine's part -> row table (0x8001A05C), PART_BONE: part -> bone (0x8001A074);
- ROW_PARENT: the primary rows' parents (the hips 0, the chest 1, the legs 3.., the arms 11..);
- rotation(): a bone's 3x3 rotation from a frame's three angles, with the game's own sine
  table (TEKKEN3_SIN_TABLE, 0x8001E8C4 in SLUS_004.02, the Expanded's disc/ folder), the
  first two angles negated for an animation frame (neg), as the runtime turns them.
"""
from __future__ import annotations
import struct
from pathlib import Path
import numpy as np

P2R = [0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 24]
PART_BONE = [0, 1, 11, 12, 13, 14, 15, 16, 17, 3, 4, 5, 6, 7, 8, 9, 10, 2, 18, 19, 20, 21]
ROW_PARENT = {1: 0, 3: 0, 5: 3, 6: 5, 7: 6, 8: 3, 9: 8, 10: 9, 11: 1, 12: 11, 13: 12, 14: 13,
              15: 1, 16: 15, 17: 16, 18: 17, 19: 1}
SIN_TABLE = 0xE8C4                     # the table's place in the executable's RAM image (0x8001E8C4, loaded at 0x80010000)
EXE_HEADER = 0x800                     # SLUS_004.02's header before its RAM image
EXE = Path(__file__).resolve().parents[4] / 'disc' / 'SLUS_004.02'
_exe: bytes | None = None


def sin(offset: int) -> int:
    """The game's table at a byte offset: sine, 4096 = 1 (cosine 0x800 bytes on)."""
    global _exe
    if _exe is None:
        if not EXE.is_file():
            raise OSError(f'{EXE}: the Expanded\'s setup puts the Tekken 3 executable there')
        _exe = EXE.read_bytes()
    return struct.unpack_from('<h', _exe, EXE_HEADER + SIN_TABLE + offset)[0]


def rotation(angle, neg: bool = True) -> np.ndarray:
    """A bone's rotation (rows of a 3x3, 1.0 = 1) from three 16-bit angles (0x10000 = a turn)."""
    s, c = [], []
    for i in range(3):
        a = int(angle[i]) & 0xffff
        if neg and i < 2:
            a = -a & 0xffff
        o = (a >> 3) & 0x1ffe
        s.append(sin(o))
        c.append(sin(o + 0x800))
    m = lambda x, y: (x * y) >> 12
    cc, cs, sc, ss = m(c[0], c[2]), m(c[0], s[2]), m(s[0], c[2]), m(s[0], s[2])
    return np.array([[m(c[1], c[2]), m(sc, s[1]) - cs, ss + m(cc, s[1])],
                     [m(c[1], s[2]), cc + m(ss, s[1]), m(cs, s[1]) - sc],
                     [-s[1], m(s[0], c[1]), m(c[0], c[1])]], dtype=float) / 4096
