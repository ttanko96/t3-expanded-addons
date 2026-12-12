"""A converted TTT1 model's texels on its body: the PS1 assembly replayed on an idle frame (the
Expanded's tools/ttt1/model/simulate.py), each triangle's texels with the point of the body they
show. The recipes that paint by place (Nina LEGACY 1's ribbon, back, shoes, armholes) read it.

The rows' world (rows without a parent left at the root; the accessories on their part), as the
F4 skin renderer of the TMST editor's tests laid it (tools/legacy/pose.py is the game's posing,
which puts the accessory rows on the root: not this).
"""
from __future__ import annotations
import numpy as np

from . import bones as A
from . import graft as GR                         # also puts the Expanded's tools/ttt1/model on the path
from . import tim as T
import fmt as F                                   # noqa: E402
import simulate as SM                             # noqa: E402

SECOND_OF = {1: 2, 3: 4, 19: 20}


def idle(data: bytes) -> list:
    """A .poses file's frames (57 channels each)."""
    import struct
    n = len(data) // (57 * 2)
    return [struct.unpack_from('<57H', data, f * 114) for f in range(n)]


def bind(m: bytes) -> dict:
    """row -> (its list, its triangles as slot triples), in drawing order: a primary row's second
    mesh (2, 4, 20) after it, the accessories (25, 26) after their part."""
    scratch = [None] * 128; cache = {}; out = {}; order = []
    for p in range(1, 22):
        r0 = A.P2R[p]; order.append(r0)
        if r0 in SECOND_OF: order.append(SECOND_OF[r0])
        for r in (25, 26):
            if r < F.nrows(m) and F.row(m, r)[10] and F.row(m, r)[1] > 2 and (F.row(m, r)[6] & 0xff) == p and r not in order:
                order.append(r)
    for r in order:
        if r >= F.nrows(m): continue
        w = F.row(m, r)
        if not w[10] or w[1] <= 2: continue
        a = SM.vlist(m, r)
        if not a: continue
        L = [scratch[b // 2 - 1] if 0 < b // 2 <= 128 else None for b in a['g1']]
        L += [cache.get(b // 2) for b in a['g2']]
        s0 = len(L); L += [(r, tuple(v[:3])) for v in a['verts']]
        s = s0; copies = []
        for gi, grp in enumerate(a['tails'][:5]):
            for f in grp:
                if s >= len(L): break
                idx = (f & 0xff) // 2
                if gi in (0, 3): cache[idx] = L[s]
                elif gi == 4: copies.append(((f & 0xff) // 2 - 1, s))
                s += 1
        scratch[:len(L)] = L
        for t, sl in copies:
            if 0 <= t < 128: scratch[t] = L[sl]
        tris = []
        for k, fam in enumerate(F.parse_b(F.block(m, w[1]))):
            for p_ in fam:
                vs = F.prim_verts(k, p_)
                tris.append(vs[:3])
                if len(vs) == 4: tris.append([vs[1], vs[3], vs[2]])
        out[r] = (list(L), tris)
    return out


def world(m: bytes, pose) -> dict:
    """row -> (rotation, translation) on a frame (the TTT1 pose as it is: a TTT1 skeleton)."""
    loc = {}
    for b in range(18):
        R = A.rotation(pose[3 + b * 3:6 + b * 3])
        if b == 0: R[1:, :] *= -1
        loc[b] = R
    Wd = {0: (loc[0], np.array([0., 0., 0.]))}

    def get(r):
        if r in Wd: return Wd[r]
        w = F.row(m, r); pp = w[6] & 0xff
        if r in A.ROW_PARENT:
            Rp, Tp = get(A.ROW_PARENT[r]); b = A.PART_BONE[A.P2R.index(r)]
            Wd[r] = (Rp @ loc[b], Tp + Rp @ np.array(w[3:6], dtype=float))
        elif r in (2, 4, 20):
            Wd[r] = get({2: 1, 4: 3, 20: 19}[r])
        elif r in (21, 22, 23, 24) and pp < len(A.P2R):
            Rp, Tp = get(A.P2R[pp])
            Wd[r] = (Rp @ A.rotation(w[7:10], neg=False), Tp + Rp @ np.array(w[3:6], dtype=float))
        elif r in (25, 26) and pp < len(A.P2R):
            Wd[r] = get(A.P2R[pp])
        else:
            Wd[r] = Wd[0]
        return Wd[r]
    for r in range(F.nrows(m)): get(r)
    return Wd


def _assembled(m, pose):
    B = bind(m); Wd = world(m, pose)
    order = list(B)
    hands = {r: SM.nvariants(m, r) - 1 for r in order if SM.nvariants(m, r) > 1}   # the idle's: the fist
    slots = SM.assemble([(r, None) for r in order], m, False, variants=hands,
                        xform=lambda r: (Wd[r][0] * 4096, Wd[r][1], 0, 0, 0))
    return B, Wd, order, slots


def triangles(m: bytes, pose) -> list:
    """[(3 points, material, 3 uv)] in drawing order (welds as the PS1 averages them)."""
    B, Wd, order, slots = _assembled(m, pose)
    out = []
    for r in order:
        L, tris = B[r]
        buf = slots.get(r) or []
        uvs = []
        for k, mat, uv in F.parse_c_ps1(F.block(m, F.row(m, r)[2])):
            uvs.append((mat, uv[:3]))
            if len(uv) == 4: uvs.append((mat, [uv[1], uv[3], uv[2]]))
        for ti, t in enumerate(tris):
            pts = []
            for s in t:
                p = buf[s] if s < len(buf) else None
                if p is None: break
                pts.append(np.array(p, float))
            if len(pts) != 3: continue
            mat, uv = uvs[ti] if ti < len(uvs) else (None, None)
            out.append((np.array(pts), mat, uv))
    return out


def row_triangles(m: bytes, pose) -> list:
    """[(3 points, row, its triangle index, slots)]: triangles() with each one's row."""
    B, Wd, order, slots = _assembled(m, pose)
    out = []
    for r in order:
        L, ts = B[r]; buf = slots.get(r) or []
        for ti, t in enumerate(ts):
            if all(s < len(buf) and buf[s] is not None for s in t):
                out.append((np.array([buf[s] for s in t], float), r, ti, t))
    return out


class Texels:
    """Each tile's texels with their body point and row: maps[tile] (h, w, 4: x y z row, NaN where no
    triangle draws it), normals[tile] (the face's), spread[tile][y][x] (every row drawing it). frame:
    the points in that row's frame (1 the chest, ...), None the world. prefer: rows that keep a texel
    another row draws too."""

    def __init__(self, m: bytes, tim: bytes, poses: bytes, frame=1, prefer=()):
        tiles = T.parse(tim)
        pose = idle(poses)[0]
        tri = triangles(m, pose)
        B = bind(m); rows = [r for r in B for _ in B[r][1]]
        R, Tr = world(m, pose)[frame] if frame is not None else (np.eye(3), np.zeros(3))
        maps = {t.index: np.full((t.h, t.w, 4), np.nan) for t in tiles}
        normals = {t.index: np.full((t.h, t.w, 3), np.nan) for t in tiles}
        spread = {t.index: [[[] for _ in range(t.w)] for _ in range(t.h)] for t in tiles}
        for j, ((pts, mat, uv), r) in enumerate(zip(tri, rows)):
            if mat is None or not uv: continue
            P = (pts - Tr) @ R          # R.T @ (p - T)
            nn = np.cross(P[2] - P[0], P[1] - P[0]); nn = nn / (np.linalg.norm(nn) + 1e-9)
            try: t = GR.find_tile(tiles, mat, uv)
            except ValueError: continue
            ox, oy = GR.band_of(t); k = 2 if t.bpp == 8 else 4
            U = np.array([(u - ox * k, v - oy) for u, v in uv], float)
            d = (U[1, 0] - U[0, 0]) * (U[2, 1] - U[0, 1]) - (U[2, 0] - U[0, 0]) * (U[1, 1] - U[0, 1])
            if abs(d) < 1e-9: continue
            mp = maps[t.index]
            for y in range(max(0, int(U[:, 1].min())), min(t.h, int(U[:, 1].max()) + 1)):
                for x in range(max(0, int(U[:, 0].min())), min(t.w, int(U[:, 0].max()) + 1)):
                    px, py = x + .5, y + .5
                    a = ((U[1, 0] - px) * (U[2, 1] - py) - (U[2, 0] - px) * (U[1, 1] - py)) / d
                    b = ((U[2, 0] - px) * (U[0, 1] - py) - (U[0, 0] - px) * (U[2, 1] - py)) / d
                    c = 1 - a - b
                    if min(a, b, c) < -.08: continue
                    spread[t.index][y][x].append((r, j, (a * P[0] + b * P[1] + c * P[2])[0]))
                    if not np.isnan(mp[y, x, 3]) and mp[y, x, 3] in prefer and r not in prefer: continue
                    normals[t.index][y, x] = nn
                    mp[y, x, :3] = a * P[0] + b * P[1] + c * P[2]; mp[y, x, 3] = r
        self.tiles, self.maps, self.normals, self.spread = tiles, maps, normals, spread
