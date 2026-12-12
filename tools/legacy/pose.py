"""A converted model posed with a TTT1 frame (a fighter's <Name>-TTT1-idle.poses: 57 channels a
frame): each row's world rotation and translation, and the slots of every row's list in world
space (tools/ttt1/model/simulate.py replaying the lists). The Legacy costumes' paint is placed
on a pose: the rows' rest frames (translated only) do not lay the meshes out alike.
After the add-on's research renderer (docs/handoffs/test-scripts/skins/f4/render.py)."""
from __future__ import annotations
import struct, sys
from pathlib import Path
import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / d) for d in ('tools/ttt1/model', 'tools/ttt1')]
import fmt as F, simulate as SM                                        # noqa: E402
from . import bones as A


def frames(path) -> list[tuple]:
    b = Path(path).read_bytes()
    return [struct.unpack_from('<57H', b, f * 114) for f in range(len(b) // 114)]


def world(m: bytes, pose) -> dict:
    """Row -> (rotation 3x3, translation): the pose's bones down the rows' parents; a primary
    row's second mesh (2, 4, 20) with it."""
    loc = {}
    for b in range(18):
        R = A.rotation(pose[3 + b * 3:6 + b * 3])
        if b == 0: R[1:, :] *= -1
        loc[b] = R
    out = {0: (loc[0], np.zeros(3))}

    def get(r):
        if r in out: return out[r]
        w = F.row(m, r)
        if r in A.ROW_PARENT:
            Rp, Tp = get(A.ROW_PARENT[r])
            out[r] = (Rp @ loc[A.PART_BONE[A.P2R.index(r)]], Tp + Rp @ np.array(w[3:6], float))
        elif r in (2, 4, 20):
            out[r] = get({2: 1, 4: 3, 20: 19}[r])
        else:
            out[r] = out[0]
        return out[r]
    for r in range(F.nrows(m)): get(r)
    return out


def slots(m: bytes, pose, upto: int) -> dict:
    """Row -> its 128 slots (world points or None) once rows 1..upto are drawn on the pose."""
    W = world(m, pose)
    rows = [r for r in range(1, upto + 1) if F.row(m, r - 1)[12] > 2]
    hands = {r: SM.nvariants(m, r) - 1 for r in rows if SM.nvariants(m, r) > 1}
    return SM.assemble([(r, None) for r in rows], m, False, variants=hands,
                       xform=lambda r: (W[r][0] * 4096, W[r][1], 0, 0, 0))
