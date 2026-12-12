"""Where a tile's texels sit on the body: each texel a row's prims draw, its point in that
row's bone space at rest (the model assembled with bones translated, not turned: x along
the bone, y and z across), so that a recipe can paint by place (a bandage from the elbow
down, a logo across the back)."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np

from . import model as G
from .graft import rest, find_tile, band_of

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / 'tools/ttt1/model')]
import fmt as F, simulate as SM                                  # noqa: E402


def slots(m: bytes, upto: int) -> dict:
    """Each row's list (slot -> rest point in the model's space), rows 1..upto."""
    rows = [r for r in range(1, upto + 1) if F.row(m, r - 1)[12] > 2]
    return SM.assemble([(r, None) for r in rows], m, xform=rest(m))


def prims(m: bytes, r: int):
    """Row r's prims: (corner slots, material, UVs), triangles split from quads."""
    b, c = F.row(m, r)[1], F.row(m, r)[2]
    if b <= 2 or c <= 2: return []
    fams = F.parse_b(G.block(m, b))
    cs = F.parse_c_ps1(G.block(m, c))
    out, at = [], {k: 0 for k in range(4)}
    per_fam = {k: [p for p in cs if p[0] == k] for k in range(4)}
    for k in range(4):
        for rec, (_, mat, uv) in zip(fams[k], per_fam[k]):
            v = F.prim_verts(k, rec)
            if len(v) == 3: out.append((v, mat, uv))
            else:
                out.append(([v[0], v[1], v[2]], mat, [uv[0], uv[1], uv[2]]))
                out.append(([v[1], v[3], v[2]], mat, [uv[1], uv[3], uv[2]]))
    return out


def texel_points(m: bytes, tiles, tile, rows, upto: int = 18, pose=None, frame_row: int = 1, grads: bool = False):
    """(h, w, 4) array for `tile`: x, y, z in the drawing row's bone space and the row
    (0: no prim of those rows draws the texel). With a pose (tools/legacy/pose.py): x, y, z
    on that pose in `frame_row`'s frame (the chest's), whichever row draws the texel: the rows'
    rest frames do not lay their meshes out alike. grads: also (h, w, 3, 2), each texel's d(x, y, z) / d(u, v)
    (texels) on the triangle that drew it (exact: the point is linear in the UVs there)."""
    if pose is not None:
        from . import pose as P
        L = P.slots(m, pose, upto)
        R0, T0 = P.world(m, pose)[frame_row]
    else:
        L = slots(m, upto)
    ox, oy = band_of(tile)
    k = 2 if tile.bpp == 8 else 4
    out = np.zeros((tile.h, tile.w, 4))
    jac = np.zeros((tile.h, tile.w, 3, 2))
    for r in rows:
        base = np.array(rest(m)(r)[1], float)
        if pose is not None:
            L = dict(L)
            L[r] = [None if p is None else tuple(R0.T @ (np.array(p, float) - T0)) for p in L[r]]
            base = np.zeros(3)
        for vs, mat, uv in prims(m, r):
            try:
                if find_tile(tiles, mat, uv) is not tile: continue
            except ValueError:
                continue
            pts = [L[r][s] if s < len(L[r]) else None for s in vs]
            if any(p is None for p in pts): continue
            P = np.array(pts, float) - base
            U = np.array([(u - ox * k, v - oy) for u, v in uv], float)
            xs, ys = U[:, 0], U[:, 1]
            x0, x1 = int(np.floor(xs.min())), int(np.ceil(xs.max()))
            y0, y1 = int(np.floor(ys.min())), int(np.ceil(ys.max()))
            d = (U[1, 0] - U[0, 0]) * (U[2, 1] - U[0, 1]) - (U[2, 0] - U[0, 0]) * (U[1, 1] - U[0, 1])
            if abs(d) < 1e-9: continue
            J = np.linalg.solve(U[1:] - U[0], P[1:] - P[0]).T          # P = P0 + J (U - U0)
            for y in range(max(0, y0), min(tile.h, y1 + 1)):
                for x in range(max(0, x0), min(tile.w, x1 + 1)):
                    px, py = x + .5, y + .5
                    a = ((U[1, 0] - px) * (U[2, 1] - py) - (U[2, 0] - px) * (U[1, 1] - py)) / d
                    b = ((U[2, 0] - px) * (U[0, 1] - py) - (U[0, 0] - px) * (U[2, 1] - py)) / d
                    c = 1 - a - b
                    if min(a, b, c) < -.08: continue
                    out[y, x, :3] = a * P[0] + b * P[1] + c * P[2]
                    out[y, x, 3] = r
                    jac[y, x] = J
    return (out, jac) if grads else out
