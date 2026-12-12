"""Nina's Legacy costume, on her TTT1 model (Nina-Native-TTT1-arcade-P3; the user's request,
2026-12-11, docs/handoffs/handoff_legacy_costumes.md L14).

LEGACY 1, the user's navy dress: P3 with the user's own paint (the TMST Editor: a dark blue mini
dress; the paint pack's Nina-Legacy-1) and five of P3's faces hidden (the thigh's top, the user's),
then, the user's asks one by one:
- a yellow satin ribbon round the waist (the bow's yellows), its edges smoothed by the body's
  height; tile 12's gold buckle painted over with the dress first;
- the bare back: Anna P1's shoulder blades and spine (her back's shading, place for place: one
  skeleton), more marked, with soft blades, no outline; its cutout's edge smoothed;
- a red hair tie; glossy dark low-cut pumps with an ankle strap and a gold button, the stocking
  over the instep (Anna P1's way of painting a pump);
- Law's hanging belt end (Law TTT1 P2, row 21) on the left hip, on a spring of its own: the right
  breast's row joins the left one's (the two on one spring), its row (PS1 bone 21) takes Law's
  belt, his spring in the .acc; its texture Law's red strip in the yellows;
- Gouraud on the legs and the bracelets (smooth.gouraud, the TMST Editor's "Smooth shading");
- the thighs' side seam (no V notches) and an armhole under each arm (more skin there);
then the user's touch-ups over it all (the TMST Editor; the paint pack's Nina-Legacy-1/touch..).
Everything but the user's paint is made here, from the TTT1 import (Nina P3, Anna P1, Law P2).
"""
from __future__ import annotations
import math
import struct
from pathlib import Path
import numpy as np

from . import model as G, paint as P, positions as Q, tim as T
from . import graft as GR, smooth as S
from .texmap import Texels, idle, row_triangles, triangles, bind
import fmt as F                                                  # noqa: E402 (graft put it on the path)

NAME = 'Nina'
COSTUME = 'Nina-Legacy-1'
P3 = 'Nina-Native-TTT1-arcade-P3'
ANNA = 'Anna-Native-TTT1-arcade-P1'
LAW = 'Law-Native-TTT1-arcade-P2'
IDLE, ANNA_IDLE, LAW_IDLE = 'Nina-TTT1-idle.poses', 'Anna-TTT1-idle.poses', 'Law-TTT1-idle.poses'
P3_LAYOUT_TILES = 22

# --- the model

HIDDEN = [(5, 0, 0), (5, 2, 20), (5, 2, 21), (5, 3, 12), (5, 3, 13)]   # (row, family, prim): the user's hidden faces
LEGS, BRACELETS = (5, 6, 7, 8, 9, 10), (13, 17)
LEFT, BELT = 23, 24                      # the breasts' rows; the right one's row takes Law's belt (PS1 bone 21)
LAW_ROW, LAW_BONE, HOST = 21, 18, 3      # Law's belt: his row 21 on his hips (row 3), PS1 bone 18
OUT, FLARE = 5.0, 0.11                   # pushed out from the hips (over Nina's skirt)
BELT_RECORD = bytes.fromhex('0002020004020800')   # family 2 (Gouraud, textured), its flag bits
BELT_MAT, BELT_PATCH = 192, (135, 143, 195, 211)   # tile 4's yellow patch (u0, u1, v0, v1): the belt's texture
BELT_UV = [(140, 202), (136, 200), (140, 195)]       # a triangle on it (its tile)


def _set_field(w, shift, value):
    return (w & ~(0x1fc << shift)) | ((value * 4) << shift)


def _set_slots(k, rec, f):
    """A b record with its vertex slots through f."""
    w = struct.unpack_from('<I', rec)[0]
    for sh in ((0, 7, 14) if k in (0, 2) else (0, 7, 14, 23)):
        s = ((w >> sh) & 0x1fc) // 4
        w = (w & ~(0x1fc << sh)) | (f(s) * 4) << sh
    return struct.pack('<I', w & 0xffffffff) + rec[4:]


def hide_faces(m: bytes) -> bytes:
    """The user's hidden faces: every corner on slot 0 (drawn as nothing)."""
    g = G.Graft(m)
    for r in sorted({r for r, _, _ in HIDDEN}):
        fams = S.parse_b(S.block(m, S.row(m, r)[1]))
        for rr, k, i in HIDDEN:
            if rr == r: fams[k][i] = _set_slots(k, fams[k][i], lambda s: 0)
        g.put(r, 1, S.b_bytes(fams))
    return g.build()[0]


def _cpack(g1, g2, verts, dep=([], [])):
    out = struct.pack('<I', 4 * (1 + len(g1) + len(g2)))
    for g in (g1, g2): out += struct.pack('<I', len(g)) + bytes(g) + bytes(-len(g) % 4)
    out += struct.pack('<I', len(verts)) + b''.join(struct.pack('<4h', *v[:3], v[3] if len(v) > 3 else 0) for v in verts)
    for d in dep: out += struct.pack('<I', len(d)) + bytes(d) + bytes(-len(d) % 4)
    return out


def merge_breasts(m: bytes, poses: bytes):
    """Row 23 + row 24 in row 23 (one list, the two breasts on row 23's spring): (positions, colour
    block, b block, c block). Row 24's points into row 23's frame, its borrows of row 23's cells and
    of row 23's deposits by reference."""
    W = S.world(m, S.first_frame(poses))
    (h3, g1a, g2a, va, _), ta = S.vlist(m, LEFT)
    (h4, g1b, g2b, vb, _), tb = S.vlist(m, BELT)
    if g1a or any(len(t) for t in ta[2:]) or any(len(t) for t in tb[2:]) or tb[0]:
        raise ValueError(f'{P3}.3dm: the breasts\' lists are not as this recipe knows them')
    na0, na1 = len(ta[0]), len(ta[1]); nb1 = len(tb[1])
    if nb1 != len(vb): raise ValueError(f'{P3}.3dm: row 24\'s points are not all welded')
    dep_a = {(f & 0xff) // 2: i for i, f in enumerate(ta[0])}           # row 23's deposits: cache entry -> own point
    g2b_keep = [b for b in g2b if b // 2 not in dep_a]
    R3, T3 = (np.array(x, float) for x in W[LEFT]); R4, T4 = (np.array(x, float) for x in W[BELT])
    to23 = lambda v: tuple(int(round(x)) for x in np.linalg.solve(R3, R4 @ np.array(v[:3], float) + T4 - T3)) + (0,)
    verts = list(va[:na0]) + list(va[na0:na0 + na1]) + [to23(v) for v in vb] + list(va[na0 + na1:])
    tails = [list(ta[0]), list(ta[1]) + list(tb[1]), [], [], [], list(ta[5]) + list(tb[5])]
    g2 = list(g2a) + g2b_keep
    pos = {'g1': [], 'g2': g2, 'verts': verts, 'tails': tails}
    s0 = len(g2)

    def own_a(i):
        if i < na0 + na1: return s0 + i
        return s0 + na0 + na1 + nb1 + (i - na0 - na1)

    def cell_a(c):
        return c if c < len(g2a) else own_a(c - len(g2a))
    nb_g1 = len(g1b)

    def cell_b(c):
        if c < nb_g1: return cell_a(g1b[c] // 2 - 1)
        if c < nb_g1 + len(g2b):
            e = g2b[c - nb_g1] // 2
            if e in dep_a: return own_a(dep_a[e])
            return len(g2a) + [b // 2 for b in g2b_keep].index(e)
        return s0 + na0 + na1 + (c - nb_g1 - len(g2b))
    if not all(b // 2 - 1 < len(g2a) + len(va) for b in g1b):
        raise ValueError(f'{P3}.3dm: row 24 borrows past row 23')
    (Na, depa), (Nb, depb) = S.colour_list(m, LEFT), S.colour_list(m, BELT)
    if any(depa) or any(depb): raise ValueError(f'{P3}.3dm: the breasts\' colour lists deposit')
    ca1, ca2, cva = list(Na[1]), list(Na[2]), list(Na[3])
    cb1, cb2, cvb = list(Nb[1]), list(Nb[2]), list(Nb[3])
    nca = len(ca1) + len(ca2) + len(cva)
    g1c = ca1 + list(dict.fromkeys(b for b in cb1 if b // 2 - 1 >= nca and b not in ca1))
    g2c = ca2 + list(dict.fromkeys(e for e in cb2 if e not in ca2))
    rot = np.linalg.solve(R3, R4)
    cverts = cva + [tuple(int(round(x)) for x in rot @ np.array(v[:3], float)) + (0,) for v in cvb]
    for k, b in enumerate(g1c):
        if b // 2 - 1 < k: raise ValueError(f'{P3}.3dm: a colour borrow ahead of its cell')
    c_s1 = len(g1c); c_s2 = c_s1 + len(g2c)

    def ccell_a(c):
        if c < len(ca1): return c
        if c < len(ca1) + len(ca2): return c_s1 + (c - len(ca1))
        return c_s2 + (c - len(ca1) - len(ca2))

    def ccell_b(c):
        if c < len(cb1):
            src = cb1[c] // 2 - 1
            if src < nca: return ccell_a(src)
            return g1c.index(cb1[c])
        if c < len(cb1) + len(cb2): return c_s1 + g2c.index(cb2[c - len(cb1)])
        return c_s2 + len(cva) + (c - len(cb1) - len(cb2))
    colour = _cpack(g1c, g2c, cverts)
    fa = S.parse_b(S.block(m, S.row(m, LEFT)[1])); fb = S.parse_b(S.block(m, S.row(m, BELT)[1]))
    remap = lambda k, r, cell, ccell: GR.remap_colours(k, _set_slots(k, r, cell), {c: ccell(c) for c in range(128)})
    fams = [[remap(k, r, cell_a, ccell_a) for r in fa[k]] + [remap(k, r, cell_b, ccell_b) for r in fb[k]] for k in range(4)]
    ca = S.parse_c_ps1(S.block(m, S.row(m, LEFT)[2])); cb = S.parse_c_ps1(S.block(m, S.row(m, BELT)[2]))
    cc = [p for k in range(4) for p in ca + cb if p[0] == k]
    return pos, colour, S.b_bytes(fams), GR.c_build(cc)


def law_belt(law_m: bytes, law_poses: bytes):
    """Law's belt (his row 21) in his hips' frame: [(slots, 3 points, 3 uv)]."""
    W = S.world(law_m, S.first_frame(law_poses))
    order = S.game_order(law_m)
    rows = [r for r in order if r >= 1 and F.row(law_m, r - 1)[12] > 2]
    hands = {r: SM_nvariants(law_m, r) - 1 for r in rows if SM_nvariants(law_m, r) > 1}
    pts = S.assemble(law_m, rows, W, hands)
    R3, T3 = (np.array(x, float) for x in W[HOST])
    w = F.row(law_m, LAW_ROW)
    fams = F.parse_b(G.block(law_m, w[1])); cs = F.parse_c_ps1(G.block(law_m, w[2]))
    out = []
    for k in range(4):
        of_k = [p for p in cs if p[0] == k]
        for rec, c in zip(fams[k], of_k):
            vs = F.prim_verts(k, rec)
            out.append((vs, [np.linalg.solve(R3, np.array(pts[LAW_ROW][v], float) - T3) for v in vs], c[2]))
    return out


def SM_nvariants(m, r):
    import simulate as SM
    return SM.nvariants(m, r)


def belt(m: bytes, law_m: bytes, law_poses: bytes):
    """Law's belt as row 24's own: (positions, colours, b, c, words 3..9, Law's uv box)."""
    tris = law_belt(law_m, law_poses)
    s = np.array([S.row(m, 5)[3] / S.row(law_m, 5)[3], 1.05, S.row(m, 8)[5] / ((S.row(law_m, 8)[5] - S.row(law_m, 5)[5]) / 2)])
    off = np.array(S.row(law_m, LAW_ROW)[3:6], float) * s            # Law's pivot on his hips, scaled
    pts = {}
    for vs, Ps, uv in tris:
        for v, p in zip(vs, Ps):
            q = p * s
            r = np.hypot(q[1], q[2])
            if r > 1: q = q + np.array([0, q[1], q[2]]) / r * (OUT + FLARE * max(q[0], 0))
            pts[v] = q
    slots = sorted(pts)
    faces = []
    for vs, Ps, uv in tris:
        Q3 = [pts[v] for v in vs]
        n = np.cross(Q3[2] - Q3[0], Q3[1] - Q3[0]); a = np.linalg.norm(n)
        faces.append((vs, n / a if a > 1e-9 else n, a / 2))
    cosc = math.cos(math.radians(70))                                   # the editor's rule: area-weighted, 70 degree crease
    corner = []
    for vs, n, a in faces:
        cn = []
        for v in vs:
            tot = sum((n2 * a2 for vs2, n2, a2 in faces if any(np.linalg.norm(pts[v] - pts[u]) < 1 for u in vs2) and n2 @ n >= cosc), np.zeros(3))
            l = np.linalg.norm(tot); cn.append(tot / l if l > 1e-9 else n)
        corner.append(cn)
    nlist, cidx = [], []
    for cn in corner:
        rr = []
        for n in cn:
            j = next((i for i, q in enumerate(nlist) if q @ n > .999), None)
            if j is None: nlist.append(n); j = len(nlist) - 1
            rr.append(j)
        cidx.append(rr)
    vmap = {v: i for i, v in enumerate(slots)}
    pos = {'g1': [], 'g2': [], 'verts': [tuple(int(round(x)) for x in pts[v] - off) + (0,) for v in slots], 'tails': [[], [], [], [], [], []]}
    colour = _cpack([], [], [tuple(int(round(x)) for x in n * 4096) + (0,) for n in nlist])
    patch = BELT_PATCH
    luv = [q for vs, Ps, uv in tris for q in uv]
    lbox = (min(u for u, v in luv), max(u for u, v in luv), min(v for u, v in luv), max(v for u, v in luv))
    to_patch = lambda u, v: (int(round(patch[0] + (v - lbox[2]) / (lbox[3] - lbox[2]) * (patch[1] - patch[0]))),
                             int(round(patch[2] + (u - lbox[0]) / (lbox[1] - lbox[0]) * (patch[3] - patch[2]))))
    recs, cc = [], []
    for (vs, Ps, uv), ci in zip(tris, cidx):
        w0, w1 = struct.unpack_from('<II', BELT_RECORD)
        for sh, v in zip((0, 7, 14), vs): w0 = _set_field(w0, sh, vmap[v])
        for sh, c in zip((0, 7, 16), ci): w1 = _set_field(w1, sh, c + 1)
        recs.append(struct.pack('<II', w0, w1))
        cc.append((2, BELT_MAT, [to_patch(u, v) for u, v in uv]))
    words = [int(round(x)) for x in off] + [2, 0, 0, 0]              # offset, parent part 2 (the hips), rest rotation 0
    return pos, colour, S.b_bytes([[], [], recs, []]), GR.c_build(cc), words, lbox


def spring_belt(m: bytes, poses: bytes, law_m: bytes, law_poses: bytes):
    """The breasts on one spring, Law's belt on row 24: (3dm, relocs, Law's uv box)."""
    pos23, col23, b23, c23 = merge_breasts(m, poses)
    pos24, col24, b24, c24, words, lbox = belt(m, law_m, law_poses)
    g = G.Graft(m)
    g.put(22, 12, Q.pack(pos23)); g.put(LEFT, 0, col23); g.put(LEFT, 1, b23); g.put(LEFT, 2, c23)
    g.put(LEFT, 12, Q.pack(pos24)); g.put(BELT, 0, col24); g.put(BELT, 1, b24); g.put(BELT, 2, c24)
    g.recs[BELT][3:10] = words
    g.recs[BELT][10] = 1
    m2, rel = g.build()
    return m2, rel, lbox


def spring_acc(acc: bytes, law_acc: bytes) -> bytes:
    """PS1 bone 21 (row 24) swings as Law's bone 18 (his belt): its .acc entry."""
    import accessories as ACC                                        # the Expanded's tools/ttt1
    for d, name in ((acc, P3), (law_acc, LAW)):
        if d[:4] != b'ACC1': raise ValueError(f'{name}.acc: not an ACC1 file')
    count, size = struct.unpack_from('<HH', acc, 4)
    i, j = ACC.BONES.index(BELT - 3), ACC.BONES.index(LAW_BONE)
    out = bytearray(acc)
    out[8 + size * i:8 + size * (i + 1)] = law_acc[8 + size * j:8 + size * (j + 1)]
    return bytes(out)


# --- the paint

def gauss(a, sig):
    r = int(3 * sig); k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sig * sig)); k /= k.sum()
    p = np.pad(a, r, mode='constant')
    p = np.apply_along_axis(lambda v: np.convolve(v, k, 'same'), 0, p)
    p = np.apply_along_axis(lambda v: np.convolve(v, k, 'same'), 1, p)
    return p[r:-r, r:-r]


# the ribbon (pelvis frame, x up)
XC, HW = -22.0, 21.0                     # its middle and half width
SASH_ROWS = (1, 2, 3)
BASE, LIGHT, SHADE, LINE = (222, 172, 57), (252, 222, 96), (188, 132, 34), (150, 88, 14)   # the bow's yellows


def _smooth(a, ok, k=7):
    out = a.copy()
    idx = np.nonzero(ok)[0]
    for c in idx:
        w = idx[np.abs(idx - c) <= k // 2]
        out[c] = np.median(a[w]) * .5 + np.mean(a[w]) * .5
    return out


def _sash(img, mp):
    """A yellow satin ribbon round the waist; its edges by the body's own height per texel, a texel
    and a bit of blending across them."""
    r = np.nan_to_num(mp[..., 3]); x = mp[..., 0]
    on = np.isin(r, SASH_ROWS) & ~np.isnan(x)
    xs = np.where(on, x, np.nan)
    h, w = xs.shape
    inband = on & (np.abs(np.nan_to_num(xs, nan=1e9) - XC) < HW)
    if not inband.any(): return None
    ok = on.astype(float)
    xf = gauss(np.nan_to_num(xs) * ok, 1.0) / np.maximum(gauss(ok, 1.0), 1e-6)
    gy, gx = np.gradient(xf); g = np.maximum(np.hypot(gx, gy), .4)
    dd = np.abs(xf - XC)
    cover = np.clip((HW - dd) / (2.2 * g) + .5, 0, 1) * on
    t = (xf - XC) / HW
    d = dd / g; half = np.broadcast_to(HW / g, d.shape)
    around = np.linspace(0, 2 * np.pi, w)[None] * np.ones((h, 1))
    # satin: a sheen just over the middle, the lower half in shade, soft folds along it
    f = .55 * np.exp(-((t - .25) / .35) ** 2) - .45 * np.clip(-t - .2, 0, 1) / .8
    f += .18 * np.sin(around * 5 + t * 1.3)
    col = np.where(f[..., None] >= 0,
                   np.array(BASE) + (np.array(LIGHT) - BASE) * np.clip(f, 0, 1)[..., None],
                   np.array(BASE) + (np.array(SHADE) - BASE) * np.clip(-f, 0, 1)[..., None])
    col = np.round(col / 6) * 6                                        # a few clean shades: the 16 colours keep them
    rim = np.clip(1 - np.abs(d - (half - .45)) / .55, 0, 1) * .8 * (half >= 2)   # fine lines at both edges
    col = col * (1 - rim[..., None]) + np.array(LINE) * rim[..., None]
    out = img.copy().astype(float)
    a = cover[..., None]
    out[..., :3] = out[..., :3] * (1 - a) + col * a
    out = np.clip(out, 0, 255).astype(np.uint8)
    out[..., 3] = img[..., 3]
    return out


def _unbuckle(img):
    """Tile 12's gold buckle (seen at the side by the bow) painted over with the dress below it."""
    from PIL import Image, ImageFilter
    r, g, b = (img[..., k].astype(int) for k in range(3))
    m = (r - b > 60) & (g - b > 30) & (img[..., 3] > 0)
    m &= np.pad(np.ones((10, 31), bool), ((2, img.shape[0] - 12), (15, img.shape[1] - 46)))
    grow = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(3))) > 0
    m = grow & (img[..., 3] > 0) & np.pad(np.ones((11, 33), bool), ((1, img.shape[0] - 12), (14, img.shape[1] - 47)))
    out = img.copy()
    h, w = m.shape
    for x in range(w):
        y = 0
        while y < h:
            if not m[y, x]: y += 1; continue
            y0 = y
            while y < h and m[y, x]: y += 1
            n = y - y0
            for k in range(y0, y):
                src = min(k + n, h - 1)
                while src < h - 1 and m[src, x]: src += 1
                out[k, x] = img[src, x]
    return out


def sash(tim: bytes, m: bytes, poses: bytes) -> bytes:
    X = Texels(m, tim, poses, frame=1, prefer=SASH_ROWS)
    new, weights = {}, {}
    for t in X.tiles:
        src = T.decode(tim, t)
        if t.index == 12: src = _unbuckle(src)
        p = _sash(src, X.maps[t.index])
        if p is None and t.index == 12: p = src
        if p is not None:
            new[t.index] = p
            w = np.ones(p.shape[:2], int)
            w[(T.decode(tim, t)[..., :3] != p[..., :3]).any(-1)] = 3
            weights[t.index] = w
    d = bytearray(tim); T.encode(d, X.tiles, new, weights)
    return bytes(d)


# the back: Anna P1's
STRENGTH = 1.9                           # the user: a bit more marked than on Anna
BLADE = [(20, 326), (27, 220), (35, 196), (52, 208), (72, 252), (84, 298), (74, 330)]   # |z|, x: a shoulder blade
BACK_ROWS = (1, 2, 11, 15)


def _lum(img): return img[..., :3].astype(float) @ np.array([.299, .587, .114])


def _skin(img): return (img[..., 3] > 0) & (img[..., 0] > 150) & (img[..., 0].astype(int) > img[..., 2].astype(int) + 40)


def _back_points(m, tim, poses):
    X = Texels(m, tim, poses, frame=1)
    out = []
    for i, mp in X.maps.items():
        r = np.nan_to_num(mp[..., 3]); ok = np.isin(r, BACK_ROWS) & (np.nan_to_num(mp[..., 1]) < -20) & (np.nan_to_num(mp[..., 0]) > 100)
        im = T.decode(tim, X.tiles[i]); sk = ok & _skin(im)
        if sk.sum() < 50: continue
        out.append((i, mp, sk, im))
    return X.tiles, out


def _detail(parts):
    pts, ds = [], []
    for i, mp, sk, im in parts:
        L = _lum(im)
        bl = gauss(np.where(sk, L, 0), 4) / np.maximum(gauss(sk.astype(float), 4), 1e-3)   # local mean over the skin
        d = L / np.maximum(bl, 1)
        edge = gauss(sk.astype(float), 1.5) < .9                      # by the dress: the mean is off, left flat
        d = np.where(edge, 1.0, d)
        pts.append(mp[sk][:, [0, 2]]); ds.append(d[sk])
    return np.concatenate(pts), np.concatenate(ds)


def _blades(x, z):
    """The shoulder blades as Anna's are: soft volumes, no outline: the blade a little lighter, a soft
    shade under it and towards the spine (the skeleton's units: shoulders at x 304, |z| 61)."""
    from PIL import Image, ImageDraw
    g = Image.new('F', (120, 360), 0.0)
    ImageDraw.Draw(g).polygon(BLADE, fill=1.0)
    m = np.asarray(g, float)
    v = gauss(m, 9)
    shade = gauss(np.roll(m, 12, 0) * (1 - m), 9) + gauss(np.roll(m, -8, 1) * (1 - m), 8) * .6
    zi, xi = np.clip(np.round(z).astype(int), 0, 119), np.clip(np.round(x).astype(int), 0, 359)
    return 1 + .09 * (v[xi, zi] - .3) - .10 * np.clip(shade[xi, zi], 0, 1)


def back(tim: bytes, m: bytes, poses: bytes, anna_m: bytes, anna_tim: bytes, anna_poses: bytes) -> bytes:
    """Anna's back skin's shading (its luminance over its local mean) carried over by place (one
    skeleton), on Nina's own skin colour, with soft blades."""
    at, aparts = _back_points(anna_m, anna_tim, anna_poses)
    if not aparts: raise ValueError(f'{ANNA}: no bare back found')
    Pa, D = _detail(aparts)
    nt, nparts = _back_points(m, tim, poses)
    new = {}
    for i, mp, sk, im in nparts:
        q = mp[sk][:, [0, 2]]
        q = np.stack([0.0 - (0.0 - q[:, 0]) * 1.0, np.abs(q[:, 1]) * 1.0], 1)
        A2 = np.stack([Pa[:, 0], np.abs(Pa[:, 1])], 1)
        d2 = ((q[:, None, :] - A2[None]) ** 2).sum(-1)
        near = np.argsort(d2, 1)[:, :4]; wts = 1 / (np.take_along_axis(d2, near, 1) + 4)
        dd = (D[near] * wts).sum(1) / wts.sum(1)
        dist = np.sqrt(d2.min(1))
        fade = np.clip(1 - (dist - 5) / 9, 0, 1)                    # beyond Anna's bare back: fades out
        dd = np.clip(dd, .66, 1.16)
        low = np.clip((mp[sk][:, 0] - 150) / 40, 0, 1)               # the cutout's bottom: no brightening there
        dd = 1 + (dd - 1) * low
        f = (1 + (dd - 1) * STRENGTH * fade) * (1 + (_blades(mp[sk][:, 0], np.abs(mp[sk][:, 2])) - 1) * low)
        out = im.copy(); px = out[sk].astype(float)
        px[:, :3] = np.clip(px[:, :3] * f[:, None], 0, 255)
        out[sk] = px.astype(np.uint8)
        new[i] = out
    d = bytearray(tim); T.encode(d, nt, new)
    return bytes(d)


def back_edge(tim: bytes) -> bytes:
    """Tile 14: the back cutout's skin / dark rim / dress boundary along a smoothed contour."""
    tiles = T.parse(tim); t = tiles[14]
    im = T.decode(tim, t).copy(); c = im[..., :3].astype(float)
    skin = (c[..., 0] > 150) & (c[..., 0] > c[..., 2] + 40)
    dark = c.sum(-1) < 140
    near = gauss(skin.astype(float), 1.0) > .02
    rim = dark & near & ~skin
    dress = ~skin & ~rim
    phi = gauss(skin.astype(float), 1.3)                               # the smoothed skin side
    gy, gx = np.gradient(phi); g = np.hypot(gx, gy) + 1e-6
    d = (phi - .5) / g                                                  # texels from the smooth edge (+ skin side)

    def local(mask, sig=2.5):
        w = gauss(mask.astype(float), sig)[..., None]
        return np.stack([gauss(np.where(mask, c[..., k], 0).astype(float), sig) for k in range(3)], -1) / np.maximum(w, 1e-6)
    cs, cd = local(skin), local(dress)
    cr = np.median(c[rim], 0) if rim.any() else np.array([30, 16, 40.])
    a_s = np.clip(d + .5, 0, 1)                                          # skin over d > 0, the rim to -1.4, the dress beyond
    a_r = np.clip(d + 1.9, 0, 1) - a_s
    a_d = 1 - a_s - a_r
    new = cs * a_s[..., None] + cr * a_r[..., None] + cd * a_d[..., None]
    band = (np.abs(d) < 3) & (g > .03) & (im[..., 3] > 0)
    im[band, :3] = np.clip(new[band], 0, 255).astype(np.uint8)
    w = np.where(band, 3, 1)
    data = bytearray(tim); T.encode(data, tiles, {14: im}, {14: w})
    return bytes(data)


# the hair tie
RED = np.array([(96, 8, 14), (150, 16, 22), (200, 30, 32), (236, 70, 60)], float)


def hair_tie(tim: bytes) -> bytes:
    """Tile 16 (the ponytail): the near-black texels at its top left corner red, by their own darkness."""
    tiles = T.parse(tim)
    im = T.decode(tim, tiles[16]).copy()
    s = im[..., :3].astype(int).sum(-1)
    yy, xx = np.mgrid[:im.shape[0], :im.shape[1]]
    tie = (s < 120) & (yy < 9) & (xx < 9) & (im[..., 3] > 0)
    k = np.clip(np.round((s / 120) * 2 + (yy < 3)), 0, 3).astype(int)
    im[tie, :3] = RED[k[tie]].astype(np.uint8)
    w = np.where(tie, 3, 1)
    d = bytearray(tim); T.encode(d, tiles, {16: im}, {16: w})
    return bytes(d)


# the shoes
FEET = (7, 10)
DARK, MID, LIGHTC, SHINE = np.array((22, 16, 52.)), np.array((48, 36, 104.)), np.array((86, 72, 168.)), np.array((170, 160, 230.))
GOLD_D, GOLD, GOLD_L = np.array((164, 98, 16.)), np.array((222, 172, 57.)), np.array((255, 246, 41.))   # the bow's yellows
SHOE = np.array([(14, 10, 34), (22, 16, 52), (34, 26, 78), (48, 36, 104), (66, 54, 136), (86, 72, 168), (150, 140, 215)], float)
BUTTON_R = 13.0
STOCK = np.array([(82, 49, 123), (98, 65, 139), (115, 90, 156), (164, 123, 205)], float)   # the stockings' shades (tile 4)
BACK = .13                               # along the foot: the heel's back, the shoe up to the strap
EDGE = [(0.0, .50), (.28, .47), (.45, .38), (.58, .34), (.72, .40), (1.0, .70)]   # along, the pump's edge (of the shoe's height)


def _other_foot(m, pose):
    """The middle of the left foot (row 7's), the world."""
    tri = triangles(m, pose)
    B = bind(m); rows = [r for r in B for _ in B[r][1]]
    return np.concatenate([t[0] for t, r in zip(tri, rows) if r == 7]).mean(0)


def shoes(tim: bytes, m: bytes, poses: bytes) -> bytes:
    """Dark glossy leather on the feet's dark texels (smoothed normals, light from above), the ankle
    strap with two seams, a gold button on its outer side."""
    X = Texels(m, tim, poses, frame=None)
    N = X.normals
    new = {}
    for i, mp in X.maps.items():
        r = np.nan_to_num(mp[..., 3])
        img = T.decode(tim, X.tiles[i])
        shoe = np.isin(r, FEET) & (img[..., :3].astype(int).sum(-1) < 150) & (img[..., 3] > 0)
        if shoe.sum() < 30: continue
        Pm = mp[..., :3]; n = N[i]
        pts = Pm[shoe]; c = pts.mean(0)
        nn = np.where(((Pm - c) * n).sum(-1, keepdims=True) < 0, -n, n)   # outward: away from the shoe's middle
        ys_, xs_ = np.nonzero(shoe); Qp = Pm[shoe]; Nn = nn[shoe]
        D = np.linalg.norm(Qp[:, None] - Qp[None], axis=-1)
        Ws = np.exp(-(D / 16) ** 2) * (D < 26)
        Ns = Ws @ Nn; Ns /= np.linalg.norm(Ns, axis=1, keepdims=True) + 1e-9
        nn = nn.copy(); nn[ys_, xs_] = Ns
        L = np.array([-.3, -.85, -.42]); L /= np.linalg.norm(L)
        V = np.array([0, -.25, -1.]); V /= np.linalg.norm(V)
        H = (L + V) / np.linalg.norm(L + V)
        lam = np.clip((nn * L).sum(-1), 0, 1)
        spec = np.clip((nn * H).sum(-1), 0, 1) ** 24
        lam = .18 + .72 * lam
        t = np.clip(.15 + .85 * lam, 0, 1)
        col = np.where(t[..., None] < .5, DARK + (MID - DARK) * (t / .5)[..., None], MID + (LIGHTC - MID) * ((t - .5) / .5)[..., None])
        col = col + (SHINE - col) * np.clip(spec * 1.4, 0, .85)[..., None]
        top = pts[:, 1].min()
        y = np.nan_to_num(Pm[..., 1], nan=1e9)
        strap = shoe & (np.abs(y - (top + 24)) < 5.5)
        seam = shoe & (np.abs(np.abs(y - (top + 24)) - 5.5) < 1.4)
        col = np.where(strap[..., None], col * 1.25 + 8, col)
        horiz = pts[:, [0, 2]] - c[[0, 2]]
        w, v = np.linalg.eigh(horiz.T @ horiz)
        lat = np.array([v[0, 0], 0, v[1, 0]])                           # across the foot
        if lat[[0, 2]] @ (c - _other_foot(m, idle(poses)[0]))[[0, 2]] < 0: lat = -lat   # outward
        band = shoe & (np.abs(y - (top + 24)) < 6)
        along = np.array([v[0, 1], 0, v[1, 1]])
        a_ = np.nan_to_num(((Pm - c) * along).sum(-1)); mid = np.median(a_[band])
        k = np.argmax(np.where(band & (np.abs(a_ - mid) < 10), ((Pm - c) * lat).sum(-1), -1e9))   # the ankle's outer side
        bp = Pm.reshape(-1, 3)[k]
        bp = bp + np.array([0, (top + 24) - bp[1], 0])
        d = np.linalg.norm(np.nan_to_num(Pm, nan=1e9) - bp, axis=-1)
        btn = shoe & (d < BUTTON_R)
        g = np.clip(d / BUTTON_R, 0, 1)
        rel = np.nan_to_num(Pm - bp)
        lit = np.clip(.6 - rel[..., 1] / BUTTON_R * .5, 0, 1)
        flat = col.reshape(-1, 3)
        col = SHOE[((flat[:, None] - SHOE[None]) ** 2).sum(-1).argmin(1)].reshape(col.shape)   # seven shades
        col = np.where(seam[..., None], SHOE[0], col)
        gold = np.where((lit * (1 - g) > .45)[..., None], GOLD_L, np.where((g > .72)[..., None], GOLD_D, GOLD))
        col = np.where(btn[..., None], gold, col)
        out = img.copy()
        out[shoe, :3] = np.clip(col[shoe], 0, 255).astype(np.uint8)
        unused = np.isnan(mp[..., 3]) & (out[..., 3] > 0) & (out[..., :3].astype(int).sum(-1) < 150)
        out[unused, :3] = SHOE[1].astype(np.uint8)                       # texels nothing draws
        new[i] = out
    data = bytearray(tim)
    w8 = {i: np.where((im[..., :3] != T.decode(tim, X.tiles[i])[..., :3]).any(-1), 2, 1) for i, im in new.items()}
    T.encode(data, X.tiles, new, w8)
    return bytes(data)


def _foot_frame(Pp, top_y):
    """A foot's own coordinates: along (0 heel .. 1 toe), height above the sole, across (-1..1)."""
    sole = np.percentile(Pp[:, 1], 99.5)
    H = Pp[:, [0, 2]] - Pp[:, [0, 2]].mean(0)
    w, v = np.linalg.eigh(H.T @ H); ax = v[:, 1]; lat = v[:, 0]
    up = Pp[:, 1] < top_y + 15                                          # the ankle: over the heel
    if (H[up] @ ax).mean() > 0: ax = -ax
    al = H @ ax; ac = H @ lat
    a0, a1 = np.percentile(al, 1), np.percentile(al, 99)
    c = np.percentile(np.abs(ac), 99)
    return np.stack([(al - a0) / (a1 - a0), (sole - Pp[:, 1]) / 100.0, ac / c], 1), sole


def pumps(tim: bytes, before: bytes, m: bytes, poses: bytes) -> bytes:
    """The shoe as a low-cut pump (Anna P1's way of painting one): the stocking over the instep and
    above the strap, the leather darker and smooth, a bright edge, a sole stripe, the heel dark.
    `before`: the .tim before shoes() (its dark texels are the shoe)."""
    X = Texels(m, tim, poses, frame=None)
    i = 4; mp = X.maps[i]; r = np.nan_to_num(mp[..., 3])
    base = T.decode(before, X.tiles[i])
    shoe = np.isin(r, FEET) & (base[..., :3].astype(int).sum(-1) < 150) & (base[..., 3] > 0)
    img = T.decode(tim, X.tiles[i]).copy()
    ys, xs = np.nonzero(shoe); Pp = mp[ys, xs, :3]
    top = Pp[:, 1].min(); f, sole = _foot_frame(Pp, top)
    Hs = sole - top
    a, h = f[:, 0], (sole - Pp[:, 1]) / Hs                              # 0 at the sole, 1 at the shoe's top
    e = np.interp(a, *zip(*EDGE))
    hs = 1 - 24 / Hs                                                    # the strap's middle
    gold = img[ys, xs, 0].astype(int) > img[ys, xs, 2].astype(int) + 40
    strap = np.abs(h - hs) < 6.5 / Hs
    bk = a < BACK
    e = np.where(bk, hs, e)
    pump = (h < e) & ~strap
    stock = ~pump & ~strap & ~gold
    t = np.clip(.35 + .5 * a + .15 * f[:, 2], 0, 1)
    img[ys[stock], xs[stock], :3] = STOCK[np.round(t[stock] * 3).astype(int)].astype(np.uint8)
    Sh = SHOE
    body = pump & ~gold
    img[ys[body], xs[body], :3] = np.where((h[body] > .25)[:, None], Sh[1], Sh[0]).astype(np.uint8)
    edge = pump & ~bk & (h > e - 7.5 / Hs) | (pump & bk & (a > BACK - .035) & (h > .3))
    solel = pump & (h < 4.0 / Hs) & (a > .3)
    heel = pump & (a < .3) & (h < .30)
    img[ys[heel], xs[heel], :3] = (Sh[0] * .6).astype(np.uint8)
    img[ys[solel], xs[solel], :3] = Sh[2].astype(np.uint8)
    img[ys[edge & ~gold], xs[edge & ~gold], :3] = Sh[3].astype(np.uint8)
    st = strap & ~gold
    seam = st & (np.abs(np.abs(h - hs) - 5.5 / Hs) < 1.4 / Hs)
    img[ys[st], xs[st], :3] = Sh[2].astype(np.uint8)
    img[ys[seam], xs[seam], :3] = (Sh[0] * .6).astype(np.uint8)
    w = np.where((img[..., :3] != T.decode(tim, X.tiles[i])[..., :3]).any(-1), 3, 1)
    w[ys[gold], xs[gold]] = 4
    data = bytearray(tim); T.encode(data, X.tiles, {i: img}, {i: w})
    return bytes(data)


# the belt's texture
BELT_YEL = np.array([(164, 98, 16), (205, 156, 49), (222, 172, 57), (255, 246, 41)], float)   # the bow's yellows


def belt_paint(tim: bytes, law_tim: bytes, lbox) -> bytes:
    """Law's strip (u along, v across) onto tile 4's patch (x across, y along), in the yellows."""
    tiles = T.parse(tim)
    lts = T.parse(law_tim)
    t4 = GR.find_tile(tiles, BELT_MAT, BELT_UV)
    lm_t = None
    u0, u1, v0, v1 = lbox
    px0, px1, py0, py1 = BELT_PATCH
    for t in lts:
        x0, y0 = GR.band_of(t)
        im = T.decode(law_tim, t)
        per = 16 // t.bpp
        lx, ly = u0 - x0 * per, v0 - y0
        if 0 <= lx and lx + (u1 - u0) < t.w and 0 <= ly and ly + (v1 - v0) < t.h:
            lm_t = (im, x0 * per, y0); break
    if lm_t is None: raise ValueError(f'{LAW}.tim: no tile holds the belt\'s strip')
    lim, ox, oy = lm_t
    img = T.decode(tim, t4).copy()
    x0, y0 = GR.band_of(t4); per = 16 // t4.bpp
    L = []
    for py in range(py0, py1 + 1):
        for px in range(px0, px1 + 1):
            u = u0 + (py - py0) / max(py1 - py0, 1) * (u1 - u0)
            v = v0 + (px - px0) / max(px1 - px0, 1) * (v1 - v0)
            c = lim[int(round(v)) - oy, int(round(u)) - ox, :3].astype(float)
            L.append((px - x0 * per, py - y0, c[0] + .3 * (c[1] + c[2])))
    lv = np.array([l[2] for l in L]); lo, hi = np.percentile(lv, 5), np.percentile(lv, 97)
    for x, y, l in L:
        t = np.clip((l - lo) / (hi - lo + 1e-9), 0, 1)
        img[y, x, :3] = BELT_YEL[int(round(t * 3))].astype(np.uint8)
    data = bytearray(tim); T.encode(data, tiles, {t4.index: img})
    return bytes(data)


# the thighs' side seam
BLEED_TILES, SEAM = (9, 18, 21, 8), (9, 18)


def thigh_seam(tim: bytes, m: bytes, poses: bytes) -> bytes:
    """Tiles 9 and 18's side seam strip (columns 29..31) as column 28; the texels no triangle draws,
    within two of one that is, take the nearest drawn one's colour (no purple wedges on the seams)."""
    X = Texels(m, tim, poses, frame=None)
    new, w8 = {}, {}
    for i in BLEED_TILES:
        used = ~np.isnan(X.maps[i][..., 3])
        im = T.decode(tim, X.tiles[i]).copy()
        if i in SEAM: im[:, 29:32, :3] = im[:, 28:29, :3]
        out = im.copy(); h, w = used.shape
        for y in range(h):
            for x in range(w):
                if used[y, x]: continue
                for d in (1, 2):
                    c = next(((yy, xx) for yy, xx in ((y, x - d), (y, x + d), (y - d, x), (y + d, x))
                              if 0 <= yy < h and 0 <= xx < w and used[yy, xx]), None)
                    if c: out[y, x] = im[c]; break
        new[i] = out; w8[i] = np.where((out != T.decode(tim, X.tiles[i])).any(-1), 3, 1)
    d = bytearray(tim); T.encode(d, X.tiles, new, w8)
    return bytes(d)


# the armholes
ARM_ROWS = (1, 2, 11, 15)
ARMS = {12: (5, 4), 16: (3, 5)}          # the upper arm's two back points (row 12's are row 16's mirrored)
ARM_R, RIM_W = 30.0, 9.0
RIM, RIM2 = (65, 41, 57), (41, 24, 49)


def _is_skin(c): return int(c[0]) > 150 and int(c[0]) > int(c[2]) + 40


def _seg_dist(p, a, b):
    ab = b - a; t = np.clip((p - a) @ ab / (ab @ ab), 0, 1); return np.linalg.norm(p - (a + t * ab))


def armholes(tim: bytes, m: bytes, poses: bytes) -> bytes:
    """The dress round the armpits skin within ARM_R units (3D, idle frame 0) of the upper arms' back
    edge, a dark rim past it: an armhole instead of a tongue of the arm's skin over the dress."""
    ts = T.parse(tim)
    pose = idle(poses)[0]
    tri = triangles(m, pose); RT = row_triangles(m, pose)
    edges = []
    for (pts, mat, uv), (_, r, ti, vs) in zip(tri, RT):
        if r in ARMS and all(s in vs for s in ARMS[r]):
            edges.append((pts[list(vs).index(ARMS[r][0])], pts[list(vs).index(ARMS[r][1])]))
    if not edges: raise ValueError(f'{P3}.3dm: the upper arms\' back edges are not there')
    dist = {}
    for (pts, mat, uv), (_, r, ti, vs) in zip(tri, RT):
        if r not in ARM_ROWS or mat is None or not uv: continue
        try: t = GR.find_tile(ts, mat, uv)
        except ValueError: continue
        if t is None: continue
        ox, oy = GR.band_of(t); k = 2 if t.bpp == 8 else 4
        U = np.array([(u - ox * k, v - oy) for u, v in uv], float)
        d = (U[1, 0] - U[0, 0]) * (U[2, 1] - U[0, 1]) - (U[2, 0] - U[0, 0]) * (U[1, 1] - U[0, 1])
        if abs(d) < 1e-9: continue
        for y in range(max(0, int(U[:, 1].min())), min(t.h, int(U[:, 1].max()) + 1)):
            for x in range(max(0, int(U[:, 0].min())), min(t.w, int(U[:, 0].max()) + 1)):
                px, py = x + .5, y + .5
                a = ((U[1, 0] - px) * (U[2, 1] - py) - (U[2, 0] - px) * (U[1, 1] - py)) / d
                b = ((U[2, 0] - px) * (U[0, 1] - py) - (U[0, 0] - px) * (U[2, 1] - py)) / d
                c = 1 - a - b
                if min(a, b, c) < -.08: continue
                Pp = a * pts[0] + b * pts[1] + c * pts[2]
                dd = min(_seg_dist(Pp, e0, e1) for e0, e1 in edges)
                key = (t.index, y, x); dist[key] = min(dist.get(key, 1e9), dd)
    new = {}
    for (i, y, x), dd in dist.items():
        if dd >= ARM_R + RIM_W: continue
        new.setdefault(i, T.decode(tim, ts[i]).copy())
    for i, im in new.items():
        orig = T.decode(tim, ts[i]); h, w = orig.shape[:2]
        skin = np.array([[_is_skin(orig[y, x]) for x in range(w)] for y in range(h)])
        lum = orig[..., :3].astype(int).sum(-1)
        bright = skin & (lum >= np.percentile(lum[skin], 60))           # the lit skin's, not a shadow's
        sy, sx = np.where(bright)
        for (j, y, x), dd in dist.items():
            if j != i or _is_skin(orig[y, x]) or dd >= ARM_R + RIM_W: continue
            if dd < ARM_R:
                k = np.argmin((sy - y) ** 2 + (sx - x) ** 2); im[y, x, :3] = orig[sy[k], sx[k], :3]
            else:
                im[y, x, :3] = RIM if dd < ARM_R + RIM_W * .45 else RIM2
        rim = {tuple(c) for c in (RIM, RIM2)}
        for (j, y, x), dd in dist.items():                               # a rim texel with no dress beside it: skin
            if j != i or tuple(im[y, x, :3]) not in rim: continue
            nb = [im[yy, xx, :3] for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)) if 0 <= yy < h and 0 <= xx < w]
            if not any(not _is_skin(c) and tuple(c) not in rim for c in nb):
                k = np.argmin((sy - y) ** 2 + (sx - x) ** 2); im[y, x, :3] = orig[sy[k], sx[k], :3]
    d = bytearray(tim); T.encode(d, ts, new)
    return bytes(d)


# --- the costume

def _read(ttt1: Path, name: str) -> bytes:
    p = ttt1 / name
    if not p.is_file(): raise OSError(f'no {name}')
    return p.read_bytes()


def navy_dress(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder."""
    m = _read(ttt1, f'{P3}.3dm'); tim = _read(ttt1, f'{P3}.tim')
    poses = _read(ttt1, IDLE)
    anna_m, anna_tim, anna_poses = _read(ttt1, f'{ANNA}.3dm'), _read(ttt1, f'{ANNA}.tim'), _read(ttt1, ANNA_IDLE)
    law_m, law_tim, law_poses = _read(ttt1, f'{LAW}.3dm'), _read(ttt1, f'{LAW}.tim'), _read(ttt1, LAW_IDLE)
    if len(T.parse(tim)) != P3_LAYOUT_TILES:
        raise ValueError(f'{P3}.tim: not the layout this recipe knows (another TTT1 import?)')
    if not P.layers(COSTUME):
        raise ValueError(f'the paint pack has no {COSTUME} (no Tekken 2 disc?)')
    # the model: the user's hidden faces, Gouraud on the legs and the bracelets, Law's belt on a spring
    m = hide_faces(m)
    m, _ = S.gouraud(m, tim, poses, only=LEGS)
    m, _ = S.gouraud(m, tim, poses, only=BRACELETS)
    m3, relocs, lbox = spring_belt(m, poses, law_m, law_poses)
    # the paint: the user's dress, then the recipe's steps in the order the user asked for them
    tim = P.painted(COSTUME, tim)
    tim = sash(tim, m, poses)
    tim = back(tim, m, poses, anna_m, anna_tim, anna_poses)
    tim = hair_tie(tim)
    before = tim
    tim = shoes(tim, m, poses)
    tim = pumps(tim, before, m, poses)
    tim = back_edge(tim)
    tim = belt_paint(tim, law_tim, lbox)
    tim = thigh_seam(tim, m, poses)
    tim = armholes(tim, m, poses)
    tim = P.painted(COSTUME, tim, 'touch')                            # the user's touch-ups over it all (2026-12-11, the TMST Editor)
    acc = spring_acc(_read(ttt1, f'{P3}.acc'), _read(ttt1, f'{LAW}.acc'))
    return {'3dm': m3, 'relocs': relocs, 'tim': tim, 'face': _read(ttt1, f'{P3}.face'), 'acc': acc}


COSTUMES = [(1, navy_dress, 'NAVY DRESS')]
