"""King's Legacy costume, on his TTT1 models (the user's request, 2026-12-11,
docs/handoffs/handoff_legacy_costumes.md, L15).

LEGACY 1, SUSPENDERS: the sample's King Suspenders (tools/king_suspenders_skin_pack.py, there
on the PS1 street costume) on his TTT1 street costume (P2, its own head under P1's jaguar mask:
its art taken texel by texel from P1's head surface, p1_mask), in the materials of the user's texture map (2026-12-11, drawn on the sample's PS1
layout; cut out at texel size into the paint pack, King-Legacy-1). His own tiles
repainted texel by texel, their shading kept:
- the T-shirt blue denim (its back print gone), two stitch lines above the sleeves' hems, a
  placket with pearl buttons down the front, the neck's opening denim;
- the trousers cream herringbone (the snow-leopard panels' spots gone);
- the trainers black leather;
- tan suspenders with gold clips, crossed at the back, drawn where the body puts them (each
  texel's place on the idle's first frame, in the chest's frame: x up from the waist, y to
  the front, z across);
- P1's tail, a swinging tie (the user's red tie with its flowers), a gold watch on the right wrist.

LEGACY 2, TEKKEN 1 P3: LEGACY 1 recoloured (tekken1_p3, LOOK_2): white shirt, red trousers, brown straps
and buttons.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np

from . import paint as P, tim as T

NAME = 'King'
P1, P2 = 'King-Native-TTT1-arcade-P1', 'King-Native-TTT1-arcade-P2'
HEAD_ROW = 19                          # King's head, face and neck: one row (20 is empty)
IDLE = 'King-TTT1-idle.poses'
# the tail: P1's rows 21..23 (a three-vertex segment each, the next borrowing the one before's,
# their springs P1's .acc bones 18..20), its root on three hip points the hips (row 3) leave in
# the cache on P1: on P2 deposited again by its hips (anchors), whole, on free entries
TAIL_ROWS, HIPS = (21, 22, 23), 4     # the hips' second mesh (row 4: drawn after them, in their frame)
# P2's tiles as the Expanded's converter lays them (VRAM place, words, rows)
P2_LAYOUT = [(32, 0, 8, 64), (88, 48, 8, 32), (64, 112, 4, 16), (92, 0, 8, 32), (104, 64, 12, 24), (80, 96, 16, 32),
             (96, 32, 8, 32), (80, 48, 6, 48), (32, 64, 8, 64), (40, 0, 8, 64), (40, 64, 8, 64), (48, 0, 8, 64),
             (48, 64, 8, 64), (56, 0, 8, 64), (0, 0, 16, 64), (56, 64, 8, 64), (0, 64, 16, 64), (16, 0, 16, 64),
             (96, 64, 8, 32), (64, 64, 16, 48), (16, 64, 16, 64), (64, 0, 4, 64), (68, 48, 4, 16), (104, 32, 4, 28),
             (84, 0, 6, 48), (96, 96, 8, 32), (100, 0, 8, 32), (68, 0, 16, 48)]
TORSO = (9, 10, 11, 12)                # the shirt's body: front (9, 10), back (11, 12, the print)
PRINTED = (11, 12)
SLEEVES = (3, 6)                       # rows 12, 16 (the upper arms)
NECK = 5                               # the chest's opening (skin, P2's mane): shirt
TROUSERS, PANELS = (16, 18, 25), (13, 15, 26)
SHOES = (17, 24)                       # the shoe, its sole's bottom
FEET = (7, 10)
FULL_LISTS = (3, 6)                     # rows whose colour list has no room: Gouraud with its own normals
TORSO_ROWS = (1, 2, 3, 11, 12, 15, 16) # the rows drawing the shirt's body (the shoulders' and the upper
                                       # arms' too: they draw much of the chest and the back)
SLEEVE_ROWS = (12, 16)

# the lines' colours (multiples of 8: exact in 15 bits), each a palette entry of its own; a tile
# has 15 colours, the rest are the shirt's blues
STRAP = (208, 176, 152)                # the user's map: tan straps
GOLD, GOLD_DARK = (232, 184, 72), (120, 80, 16)
# the strap's edge smoothed: two fixed steps from the strap to the denim (a third and two thirds of
# the way), so the 16 colours keep them (a texel's own mix snaps to the nearest)
STRAP_AA = ((152, 136, 144), (88, 88, 136))
PEARL, PLACKET = (240, 240, 248), (16, 24, 72)
LINES = (STRAP, *STRAP_AA, (168, 160, 160), (56, 40, 40), GOLD, GOLD_DARK, PEARL, PLACKET, (152, 16, 24), (56, 0, 8), (72, 96, 200))   # + the neck band's red and edge
# the suspenders' centre lines (x up, z across; chest frame units): the front straight down,
# the back from each shoulder to the spine and on to the other side's waist
SHOULDER, WAIST = 470, -10
FRONT = [((SHOULDER, 105), (WAIST, 92))]
BACK_X = ((SHOULDER, 165), (WAIST, 135))  # the back's straps: a shoulder (up, across) to the other side's waist
STRAP_W = 36                           # the strap's width (body units)
STRIPE_W, STRIPE = 12, (168, 160, 160)  # the user's wish: a greyish stripe down the straps' middle
OUTLINE, STRAP_EDGE = 5, (56, 40, 40)  # the back straps' outlines (the second's over the first)
CLIP_X, CLIP_W, CLIP_H = 70, 34, 26    # the clips on the front straps: height, across, tall
BUTTONS = (360, 300, 240, 180, 120, 60)
BUTTON_R, PLACKET_Z, PLACKET_W = 9, 15, 7
# the watch: on the right wrist only (the user's choice). The wristband's tile (4) is both
# wrists'; a copy of it on a palette of its own (WATCH_CLUT, free in P2) takes the right
# forearm's and hand's prims (rows 13, 14), and is painted a gold watch over the band's plate
BAND, WATCH_ROWS, WATCH_CLUT = 4, (13, 14), (240, 3)
# the tie (the sample's tie_blocks, made again for P2's chest): a box of five-point rings, the knot
# under the jaguar's mane, the blade widening down to its point, on the free accessory row 24
# (PS1 part 21), its parent the chest (part 1). Its art a tile of its own (16 x 64, TIE_CLUT free in
# P2). Chest frame: x up, y to the front, z across. It swings from the knot: the solver pulls an
# accessory bone's +x down, so the bone rests turned half round y (TIE_REST, bone space = (-x, y, -z)),
# its tip TIE_LENGTH down the body; collision mode 2 keeps that tip outside a cylinder of
# TIE_RADIUS round the chest's x axis (the tip rests at the knot's y, 165: it cannot swing into the belly).
TIE_ROW, CHEST_PART = 24, 1
SURFACE = ((-20, 152), (0, 170), (40, 178), (80, 191), (120, 204), (160, 214), (200, 219), (240, 223),
           (280, 220), (320, 215), (340, 199), (360, 184), (380, 171), (400, 160))   # the shirt's front at z 0
GAP, THICK = 5, 6                      # the tie's back off the shirt; the blade's thickness
LEVELS = ((402, 24, 20), (360, 13, 12), (300, 20, 9), (236, 27, 9), (150, 33, 9), (60, 38, 9))  # x, half width, ridge
TIP_X = 12
TIE_CLUT, TIE_IMAGE, TIE_W, TIE_H = (224, 3), (124, 0), 16, 64
# free in P2's tim: the tail's tile copied from P1, the watch's copy of the band
TAIL_CLUT, TAIL_IMAGE = (208, 3), (108, 0)
WATCH_IMAGE = (108, 16)
TIE_REST, TIE_LENGTH, TIE_RADIUS = (0, 0x8000, 0), 390, 160
# the .acc block (accessories.py): switch, smoothing, pull, damping, length, gravity, mode 2, bone 1 (chest),
# its axis through (0, 0, 0), radius; pull and damping as Hwoarang's belt (stiffer than King's tail)
TIE_SPRING = (32, 2, 192, 48, TIE_LENGTH, 192, 2, CHEST_PART, 0, 0, 0, TIE_RADIUS)
TIE_LINE = (56, 0, 8)
SUB = 6                                # sub-samples a texel side (the lines' edges smooth)
SMOOTH = 2.0                           # the texels' body points smoothed on the tile (texels, a Gaussian's sigma):
                                       # the rows drawing the chest meet a few units apart, the straps followed
                                       # those steps (the user: "crooked, pixelated")
# the user's texture map (2026-12-11, drawn on the sample's PS1 layout): its materials cut out at texel
# size (the paint pack's King-Legacy-1 layers: denim and cream swatches, the tie, the watch; tools/legacy/
# pack.py) and put on P2's own tiles: the fabrics tiled in each tile's texels under the tile's shading
ART = 'King-Legacy-1'


def _inpaint(values, hole, steps=200):
    out = values.copy()
    if not hole.any() or hole.all(): return out
    out[hole] = out[~hole].mean()
    for _ in range(steps):
        p = np.pad(out, 1, mode='edge')
        out[hole] = ((p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4)[hole]
    return out


def _grow(m):
    p = np.pad(m, 1)
    return m | p[2:, 1:-1] | p[:-2, 1:-1] | p[1:-1, 2:] | p[1:-1, :-2]


def _shading(img, hole=None):
    """The tile's light around 1 (its median), its holes filled from around them."""
    L, s = P.luma(img), P.solid(img)
    if hole is not None: L = _inpaint(L, hole & s)
    return L / max(np.median(L[s]) if s.any() else 1, 1e-3)


def _art(name):
    return P.layer(ART, name)[..., :3].astype(float) / 255


def _fabric(img, swatch, s, contrast=.7, where=None, detail=1.0):
    """The swatch tiled over the tile's texels (its weave `detail` strong), lit by the tile's light,
    softened (the 16 colours' bands)."""
    swatch = swatch.mean((0, 1)) + (swatch - swatch.mean((0, 1))) * detail
    p = np.pad(s, 1, mode='edge')
    s = 1 + ((2 * s + p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 6 - 1) * contrast
    h, w = img.shape[:2]
    sw = np.tile(swatch, (h // swatch.shape[0] + 1, w // swatch.shape[1] + 1, 1))[:h, :w]
    rgb = sw * np.clip(.2 + .8 * s, 0, 1.2)[..., None]
    out = img.copy()
    m = P.solid(img) if where is None else where & P.solid(img)
    out[m, :3] = np.clip(rgb[m] * 255, 0, 255).astype(np.uint8)
    return out


# the fabrics' look (LEGACY 2 sets its own, _look): the shirt's swatch, tinted (None: as drawn), its weave's
# strength; the trousers' tint over the cream swatch (None: cream)
SHIRT_ART, SHIRT_TINT, SHIRT_DETAIL, TROUSER_TINT = 'denim', None, 1.0, None


def _tinted(name, tint):
    """The swatch, or its weave (its light round its mean) in `tint`: the surface kept, the colour new."""
    sw = _art(name)
    if tint is None: return sw
    L = sw.mean(-1, keepdims=True)
    return np.array(tint, float) / 255 * L / L.mean()


def shirt_swatch():
    return _tinted(SHIRT_ART, SHIRT_TINT)


def shirt(i, img):
    hole = None
    if i in PRINTED:                   # the print: anything not the shirt's orange
        c = img[..., :3].astype(int)
        hole = _grow(~((c[..., 0] > c[..., 2] + 60) & (c[..., 0] > c[..., 1] + 20)))
    return _fabric(img, shirt_swatch(), _shading(img, hole), detail=SHIRT_DETAIL)


def trousers(i, img):
    hole = None
    if i in PANELS:                    # the snow leopard's spots
        L = P.luma(img)
        hole = _grow(L < np.median(L[P.solid(img)]) * .75)
    return _fabric(img, _tinted('cream', TROUSER_TINT), .62 + .38 * _shading(img, hole), detail=.4)   # the herringbone: a checker at texel size


# the shoes as Tekken 1's King's street shoes: black leather, a white sole round them (the foot bone's
# y up from its lowest, -128: under SOLE_H the sole, a grey welt line over it); tile 24 the sole's bottom
SOLE_Y, SOLE_H, WELT = -128, 30, 4
SOLE, SOLE_BOTTOM, WELT_GREY = (236, 234, 226), (200, 198, 190), (112, 112, 112)


def shoes(i, img, y=None):
    out, m = img.copy(), P.solid(img)
    L = np.clip(P.luma(img), 0, 1)
    v = (.03 + .22 * L ** 1.8)[..., None] * np.array((1, 1, 1.06))           # black leather, a sheen
    if i == SHOES[1]:
        v = (.85 + .15 * L)[..., None] * np.array(SOLE_BOTTOM) / 255
    elif y is not None:
        h = y - SOLE_Y
        sole = (h < SOLE_H)[..., None]
        welt = ((h >= SOLE_H) & (h < SOLE_H + WELT))[..., None]
        v = np.where(sole, (.88 + .12 * L)[..., None] * np.array(SOLE) / 255, v)
        v = np.where(welt, np.array(WELT_GREY) / 255, v)
    out[m, :3] = np.clip(v[m] * 255, 0, 255).astype(np.uint8)
    return out


def _seg_dist(x, z, a, b):
    (ax, az), (bx, bz) = a, b
    dx, dz = bx - ax, bz - az
    t = np.clip(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz), 0, 1)
    return np.hypot(x - ax - t * dx, z - az - t * dz)


def _subsamples(pts, jac):
    """Each texel's SUB x SUB points (h, w, SUB*SUB, 3) on its triangle's plane."""
    o = (np.arange(SUB) + .5) / SUB - .5
    du, dv = [a.ravel() for a in np.meshgrid(o, o)]
    return pts[..., None, :3] + jac[..., None, :, 0] * du[:, None] + jac[..., None, :, 1] * dv[:, None]


def _offsets():
    """The SUB x SUB sub-samples' (du, dv) in a texel, (2, SUB*SUB)."""
    o = (np.arange(SUB) + .5) / SUB - .5
    return np.stack([a.ravel() for a in np.meshgrid(o, o)])


def _smooth(values, on):
    """`values` (h, w) blurred over the texels `on` only (a normalised Gaussian, SMOOTH texels)."""
    r = int(np.ceil(3 * SMOOTH))
    k = np.exp(-.5 * (np.arange(-r, r + 1) / SMOOTH) ** 2)
    def blur(a):
        a = np.pad(a, r)
        a = sum(k[i] * a[i:i + a.shape[0] - 2 * r] for i in range(2 * r + 1))
        return sum(k[i] * a[:, i:i + a.shape[1] - 2 * r] for i in range(2 * r + 1))
    w = blur(on.astype(float))
    inner = w > blur(np.ones(on.shape)) * .97            # its whole neighbourhood drawn: at an island's edge
    return np.where(on & inner, blur(np.where(on, values, 0)) / np.maximum(w, 1e-9), values)   # (the spine) one-sided


def _over(img, cover, colour):
    """`colour` over the texels, each by its coverage (0..1)."""
    a = cover[..., None]
    out = img.astype(float)
    out[..., :3] = out[..., :3] * (1 - a) + np.array(colour, float) * a
    return out.astype(np.uint8)


def torso_lines(img, pts, jac):
    """The suspenders, their clips, the placket and its buttons over the shirt's body."""
    on = pts[..., 3] > 0
    q = _subsamples(pts, jac)
    x, y, z = q[..., 0], q[..., 1], q[..., 2]
    front = y > 0
    cov = lambda inside: np.where(on, inside.mean(-1), 0)
    # the placket and the buttons (the front's middle, above the trousers)
    tall = (x > WAIST + 20) & (x < SHOULDER - 80) & front
    img = _over(img, cov(tall & (np.abs(z - PLACKET_Z) < PLACKET_W / 2)), PLACKET)
    near = np.zeros(x.shape, bool)
    for bx in BUTTONS:
        near |= front & (np.hypot(x - bx, z - PLACKET_Z / 2) < BUTTON_R)
    img = _over(img, cov(near), PEARL)
    # the straps: the front's over the front, the back's over the back, both mirrored across; on the
    # smoothed points (straight on the body, no steps at the rows' seams), each texel by its coverage
    sm = np.stack([_smooth(pts[..., k], on)[..., None] + jac[..., k, :] @ _offsets() for k in range(3)], -1)
    sx, sz = sm[..., 0], sm[..., 2]
    d = np.full(sx.shape, 1e9)
    for side in (1, -1):
        for a, b in FRONT:
            d = np.where(front, np.minimum(d, _seg_dist(sx, sz, (a[0], side * a[1]), (b[0], side * b[1]))), d)
    # the back's: one straight strap a side, a shoulder to the other side's waist, straight on the back's
    # own plane (the back leans and bows: the chest frame's x, z would bend them)
    top = sx < SHOULDER + 40
    img = _over(img, cov(top & (d < STRAP_W / 2)), STRAP)
    img = _over(img, cov(top & (d < STRIPE_W / 2)), STRIPE)          # the grey stripe down its middle
    # one after the other, the second with its outline over the first (lying on it where they cross)
    ba, bz = back_plane(sm, ~front[..., 0] & on)
    (ax, az), (bx, bz_) = BACK_X
    for side in (1, -1):
        e = np.where(~front, _seg_dist(ba, bz, (ax, side * az), (bx, -side * bz_)), 1e9)
        img = _over(img, cov(top & (e < STRAP_W / 2 + OUTLINE)), STRAP_EDGE)
        img = _over(img, cov(top & (e < STRAP_W / 2)), STRAP)
        img = _over(img, cov(top & (e < STRIPE_W / 2)), STRIPE)
    # the clips: where the front straps meet the trousers
    (sx, sz), (ex, ez) = FRONT[0]
    cz = sz + (ez - sz) * (CLIP_X - sx) / (ex - sx)
    for side in (1, -1):
        box = lambda w, h: front & (np.abs(x - CLIP_X) < h / 2) & (np.abs(z - side * cz) < w / 2)
        img = _over(img, cov(box(CLIP_W, CLIP_H)), GOLD_DARK)
        img = _over(img, cov(box(CLIP_W - 5, CLIP_H - 5)), GOLD)
    return img


def back_plane(q, back):
    """The points q (..., 3) on the back's best plane: (up, across) — up along the chest frame's x as the
    plane has it, across the plane's other axis (z's way); its origin the back's x = 0, z = 0 line's point."""
    p = q[back].reshape(-1, 3)
    c = p.mean(0)
    _, _, vt = np.linalg.svd(p - c, full_matrices=False)
    n = vt[2]
    up = np.array((1., 0, 0)) - n * n[0]; up /= np.linalg.norm(up)
    across = np.cross(n, up)
    if across[2] < 0: across = -across
    o = np.array((0., c[1], 0.))
    return (q - o) @ up, (q - o) @ across


def _quantize(imgs: dict, fixed) -> dict:
    """The tiles of one palette in at most 15 colours: the line colours they show (`fixed`) as
    they are, the rest a median cut of their other texels; every texel its nearest."""
    from PIL import Image
    solid = {i: P.solid(im) for i, im in imgs.items()}
    px = np.concatenate([im[solid[i]][:, :3] for i, im in imgs.items()]).astype(int)
    fx = np.array([c for c in fixed if (np.abs(px - c).sum(1) == 0).any()], int).reshape(-1, 3)
    rest = px[~(np.abs(px[:, None] - fx[None]).sum(2) == 0).any(1)] if len(fx) else px
    n = 15 - len(fx)
    if len(rest):
        q = Image.fromarray(rest.astype(np.uint8).reshape(1, -1, 3)).quantize(n, method=Image.Quantize.MEDIANCUT)
        cut = np.array(q.getpalette()[:3 * n], int).reshape(-1, 3)[:len(np.unique(np.asarray(q)))]
        pal = np.concatenate([fx, cut])
    else:
        pal = fx
    out = {}
    for i, im in imgs.items():
        o = im.copy()
        c = im[solid[i]][:, :3].astype(int)
        o[solid[i], :3] = pal[((c[:, None] - pal[None]) ** 2).sum(2).argmin(1)].astype(np.uint8)
        out[i] = o
    return out


def graft_tail(g, head: bytes, say=print):
    """P1's tail rows (blocks, bones, lists) on the graft; its root's hip points deposited by
    the body's hips on entries no later row reads or writes."""
    from . import model as G, graft as GR, positions as Q
    import fmt as F
    for r in TAIL_ROWS:
        g.recs[r][3:12] = list(F.row(head, r)[3:12])
        for k in (0, 1, 2): g.take(r, k, head)
        g.take(r - 1, 12, head)
    root = Q.parse(G.block(head, F.row(head, TAIL_ROWS[0] - 1)[12]))
    if len(root) != 1 or any(root[0]['tails']) or root[0]['g1']: raise ValueError('the tail root: not a plain list')
    a = root[0]
    reads = [b // 2 for b in a['g2']]
    _, hc = GR.cache_before(head, TAIL_ROWS[0])
    mid, _ = g.build()
    busy = GR.touched(mid, range(HIPS + 1, TAIL_ROWS[-1] + 1)) | GR.touched(mid, range(1, HIPS + 1))
    free = [e for e in range(1, GR.CACHE) if e not in busy]
    if len(free) < len(reads): raise ValueError('no free cache entries for the tail root')
    new = dict(zip(reads, free))
    t = GR.rest(mid)(HIPS)[1]
    GR.add_deposits(g, HIPS, [tuple(int(round(hc[e][k] - t[k])) for k in range(3)) for e in reads],
                    [new[e] * 2 for e in reads])
    g.put(TAIL_ROWS[0] - 1, 12, Q.pack(dict(a, g2=[new[b // 2] * 2 for b in a['g2']])))
    say(f'graft: the tail on its hip points ({reads} -> {[new[e] for e in reads]})')


def _surface_y(x):
    xs, ys = zip(*SURFACE)
    return float(np.interp(x, xs, ys))


def _tie_levels():
    """Each ring: height, half width, ridge, back y, and its texel row and half width on the strip."""
    out, c = [], TIE_W / 2 - .5
    knot = LEVELS[1][0]
    for i, (x, half, ridge) in enumerate(LEVELS):
        if i == 0: v, hw = 1.5, 5.0
        elif i == 1: v, hw = 9.0, 3.0
        else: v, hw = 9 + (knot - x) * (TIE_H - 2 - 9) / (knot - TIP_X), half * (c - .5) / LEVELS[-1][1]
        out.append(dict(x=x, half=half, ridge=ridge, back=_surface_y(x) + GAP, v=v, hw=hw))
    return out


def _orient(face, pos, out):
    """The corner order the game draws (cross(v1 - v0, v2 - v0) into the body, as every stock face)."""
    p = [np.array(pos[i], float) for i in face]
    if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), out) > 0:
        face = (face[1], face[0], face[2]) if len(face) == 3 else (face[1], face[0], face[3], face[2])
    return face


def tie_geometry():
    """(points (chest frame), UVs on the strip (texels), faces with their outward directions)."""
    lv = _tie_levels()
    c = TIE_W / 2
    pos, uvs, rings = [], [], []
    for l in lv:
        x, h, b = l['x'], l['half'], l['back']
        side = b + max(THICK, l['ridge'] * .65)
        rings.append(list(range(len(pos), len(pos) + 5)))
        pos += [(x, side, -h), (x, b + l['ridge'], 0), (x, side, h), (x, b, h), (x, b, -h)]
        uvs += [(c - l['hw'], l['v']), (c, l['v']), (c + l['hw'], l['v']), (c + l['hw'], l['v']), (c - l['hw'], l['v'])]
    tf, tb = len(pos), len(pos) + 1
    yb = _surface_y(TIP_X) + GAP
    pos += [(TIP_X, yb + lv[-1]['ridge'], 0), (TIP_X, yb, 0)]
    uvs += [(c, TIE_H - 1.5), (c, TIE_H - 1.5)]
    faces = []
    for a, b in zip(rings, rings[1:]):
        fl, fc, fr, br, bl = a; gl, gc, gr, hr, hl = b
        faces += [((fl, fc, gl, gc), (0, 1, -.3)), ((fc, fr, gc, gr), (0, 1, .3)),
                  ((br, bl, hr, hl), (0, -1, 0)), ((bl, fl, hl, gl), (0, 0, -1)), ((fr, br, gr, hr), (0, 0, 1))]
    fl, fc, fr, br, bl = rings[0]
    faces += [((fl, fc, bl), (1, 0, 0)), ((fc, fr, br), (1, 0, 0)), ((fc, br, bl), (1, 0, 0))]
    fl, fc, fr, br, bl = rings[-1]
    faces += [((fl, fc, tf), (-.2, 1, -.3)), ((fc, fr, tf), (-.2, 1, .3)), ((br, bl, tb), (-.2, -1, 0)),
              ((bl, fl, tb, tf), (0, 0, -1)), ((fr, br, tf, tb), (0, 0, 1))]
    return pos, uvs, [(_orient(f, pos, np.array(o, float)), o) for f, o in faces]


def tie_strip(collar=None):
    """The tie's art (RGBA, TIE_H x TIE_W) as tie_geometry maps it: the user's tie (its knot and
    blade, row by row) stretched onto the strip's knot and blade; a dark outline round it (the
    narrow sides show it too)."""
    from PIL import Image
    art = (_art('tie') * 255).astype(int)
    r, g, b = art[..., 0], art[..., 1], art[..., 2]
    red = (r > 90) & (g < 70) & (b < 70)
    rows = np.flatnonzero(red.sum(1) > 2)
    y0, y2 = rows[0], rows[-1]
    lo = np.array([np.flatnonzero(red[y]).min() if red[y].any() else 0 for y in range(len(red))], float)
    hi = np.array([np.flatnonzero(red[y]).max() + 1 if red[y].any() else 0 for y in range(len(red))], float)
    width = hi - lo
    top = y0 + 5 + int(np.argmin(width[y0 + 5:y0 + (y2 - y0) // 4]))          # the knot's bottom: the narrowest
    lv, c, S = _tie_levels(), TIE_W / 2, 8
    vs, hws = [l['v'] for l in lv] + [TIE_H - 1.5], [l['hw'] for l in lv] + [0]
    v, u = (np.mgrid[0:TIE_H * S, 0:TIE_W * S] + .5) / S
    y = np.where(v < lv[1]['v'], np.interp(v, [lv[0]['v'], lv[1]['v']], [y0, top]),
                 np.interp(v, [lv[1]['v'], TIE_H - 1.5], [top, y2]))
    yi = np.clip(np.round(y).astype(int), 0, len(art) - 1)
    hw = np.interp(v, vs, hws)
    t = (u - c) / np.maximum(hw, 1e-3)                                          # -1..1 across the strip
    x = (lo[yi] + hi[yi]) / 2 + t * np.maximum(width[yi] / 2 - 1, 0)
    xi = np.clip(np.round(x).astype(int), 0, art.shape[1] - 1)
    out = np.empty(v.shape + (4,), np.uint8)
    out[..., :3] = art[yi, xi]
    out[..., 3] = 255
    edge = (np.abs(t) > 1) | (v < lv[0]['v']) | (v > TIE_H - 1.5)
    out[edge, :3] = TIE_LINE
    img = np.asarray(Image.fromarray(out).resize((TIE_W, TIE_H), Image.Resampling.LANCZOS)).copy()
    if collar:                                         # the shirt's collar points over the knot's sides (a
        x = np.interp(v, vs, [l['x'] for l in lv] + [TIP_X])                    # texel's own: no blend)
        z = t * np.interp(v, vs, [l['half'] for l in lv] + [0])
        inside, rim = _in_tris(x, z, collar)
        cover = lambda m: (m & ~edge).reshape(TIE_H, S, TIE_W, S).mean((1, 3))
        img[cover(inside) > .5, :3] = COLLAR
        img[cover(inside & rim) > .3, :3] = PLACKET
    return img


def with_tie(body: bytes, body_tim: bytes, collar=None) -> tuple[bytes, bytes, int]:
    """The tie on row 24 of the body (blocks, bone words) and its tile: (model, tim, the tile's index);
    collar: the shirt's collar points (collar_points) painted over its knot too."""
    import struct
    from . import model as G, positions as Q, graft as GR
    import fmt as F
    tiles = T.parse(body_tim)
    if any(t.clut_xy == TIE_CLUT for t in tiles): raise ValueError('the tie palette slot is taken')
    if F.row(body, TIE_ROW)[1] > 2 or F.row(body, TIE_ROW - 1)[12] > 2: raise ValueError('row 24 is not free')
    pos, uvs, faces = tie_geometry()
    pivot = np.array((LEVELS[0][0], _surface_y(LEVELS[0][0]), 0), float)     # the bone: at the knot
    flip = np.array((-1, 1, -1))                                                 # TIE_REST
    # the tile: palette and image (4-bit, 16 colours)
    img = _quantize({0: tie_strip(collar)}, (COLLAR, PLACKET) if collar else ())[0]
    words = TIE_W // 4
    pal = [0] + sorted({T.to15(*map(int, p[:3])) for p in img.reshape(-1, 4)})
    if len(pal) > 16: raise ValueError('the tie strip: more than 15 colours')
    pal += [0] * (16 - len(pal))
    lut = {c: k for k, c in enumerate(pal) if k}
    idx = np.vectorize(lambda r, g, b: lut[T.to15(int(r), int(g), int(b))])(img[..., 0], img[..., 1], img[..., 2])
    raw = (idx[:, 0::2] | idx[:, 1::2] << 4).astype(np.uint8).tobytes()
    tim = body_tim + struct.pack('<II', 0x10, 8) + struct.pack('<I4H', 12 + 32, *TIE_CLUT, 16, 1) + struct.pack('<16H', *pal) \
        + struct.pack('<I4H', 12 + len(raw), *TIE_IMAGE, words, TIE_H) + raw
    t = T.parse(tim)[-1]
    ox, oy = GR.band_of(t)
    mat = (TIE_CLUT[1] << 6) | (TIE_CLUT[0] >> 4)
    uv = lambda i: (int(round(ox * 4 + uvs[i][0])), int(round(oy + uvs[i][1])))
    # normals (flat, one a face: the outward one), prims, their UVs
    normals, fams, prims = [], [[], [], [], []], []
    for face, _ in faces:
        p = [np.array(pos[i], float) for i in face]
        n = -np.cross(p[1] - p[0], p[2] - p[0])
        n = n / max(np.linalg.norm(n), 1e-9)
        normals.append(tuple(int(round(c * 4096)) for c in n * flip) + (0,))
        k = 0 if len(face) == 3 else 1
        slots = sum((s * 4) << sh for s, sh in zip(face, (0, 7, 14, 23)))
        fams[k].append(struct.pack('<2I', slots, 4 * len(normals)))
        prims.append((k, mat, [uv(i) for i in face]))
    b = b''.join(struct.pack('<I', len(f)) + b''.join(f) for f in fams)
    a = struct.pack('<4I', 4, 0, 0, len(normals)) + b''.join(struct.pack('<4h', *n) for n in normals) + bytes(8)
    d = Q.pack(dict(g1=[], g2=[], verts=[tuple(int(round(v)) for v in (np.array(q) - pivot) * flip) + (0,) for q in pos],
                    tails=[[], [], [], [], [], []]))
    g = G.Graft(body)
    g.put(TIE_ROW, 0, a); g.put(TIE_ROW, 1, b); g.put(TIE_ROW, 2, GR.c_build(prims)); g.put(TIE_ROW - 1, 12, d)
    g.recs[TIE_ROW][3:12] = [*map(int, np.round(pivot)), CHEST_PART, *TIE_REST, 1, 0]
    return g.build()[0], tim, t.index


def with_tie_spring(acc: bytes) -> bytes:
    """P1's .acc (the tail's springs, PS1 bones 18..20) with the tie's on bone 21 (TTT1 bone 21)."""
    import struct
    if acc[:4] != b'ACC1': raise ValueError('not an ACC1 file')
    count, size = struct.unpack_from('<HH', acc, 4)
    at = 8 + size * (TIE_ROW - 21)
    if count != 4 or size != 28 or struct.unpack_from('<H', acc, at)[0] != 0xFFFF:
        raise ValueError('P1.acc: bone 21 is not free')
    return acc[:at] + struct.pack('<HH12h', 21, 0, *TIE_SPRING) + acc[at + size:]


def watch(img):
    """The user's watch (a gold bracelet, a round face) over the band's copy."""
    from PIL import Image
    h, w = img.shape[:2]
    art = Image.fromarray((_art('watch') * 255).astype(np.uint8)).resize((w, h), Image.Resampling.LANCZOS)
    out, m = img.copy(), P.solid(img)
    out[m, :3] = np.asarray(art)[m]
    return out


# the sleeves rolled up (the user's picture): ROLL texels over the hem a turned-back band (the sleeve's
# tile is small, a texel some 14 units: the lines a texel each), the denim's lighter inside, its top
# texel the fold's light, the texel over it the roll's shadow on the sleeve, the hem's texel darker
ROLL = 3


def cuff(img, along, hem):
    """The sleeve's rolled-up hem: `along` (h, w) each texel's place along the arm, the hem at `hem`."""
    out = img.astype(float)
    m = P.solid(img)
    g = np.abs(np.diff(np.where(m, along, np.nan), axis=0))
    unit = np.nanmedian(g[g > 0]) if np.isfinite(g).any() else 14.0
    d = (hem - along) / unit                                        # texels from the hem
    for lo, hi, f, add in ((0, ROLL, 1.18, 12), (ROLL - 1, ROLL, 1.25, 10), (ROLL, ROLL + 1, .55, 0),
                           (0, .8, .75, 0)):
        t = m & (d >= lo) & (d < hi)
        out[t, :3] = np.clip(out[t, :3] * f + add, 0, 255)
    return out.astype(np.uint8)


HEAD_TILES = (0, 14, 19, 20, 21, 22, 23, 27)  # P2's snow-leopard mask, its mane (0): P1's jaguar copied on
                                               # (5: the mane's white fur at the neck, its head-row texels likewise;
                                               # the user touches the fur up by hand)
def _head_tris(m: bytes, tiles, pose=None):
    """The head row's triangles: corners (n, 3, 3) in its bone's frame, outward normals (n, 3), tiles,
    UVs (n, 3, 2) in their tile's texels; with a pose also the corners on it in the chest's frame (n, 3, 3)
    and their slots (n, 3)."""
    from . import surface as S, graft as GR
    L, base = S.slots(m, HEAD_ROW)[HEAD_ROW], np.array(GR.rest(m)(HEAD_ROW)[1], float)
    if pose is not None:
        from . import pose as PZ
        Lp = PZ.slots(m, pose, HEAD_ROW)[HEAD_ROW]
        R0, T0 = PZ.world(m, pose)[1]
    pts, tl, uvs, posed, slots = [], [], [], [], []
    for vs, mat, uv in S.prims(m, HEAD_ROW):
        if any(s >= len(L) or L[s] is None for s in vs): continue
        try: t = GR.find_tile(tiles, mat, uv)
        except ValueError: continue
        ox, oy = GR.band_of(t)
        k = 2 if t.bpp == 8 else 4
        pts.append([np.array(L[s], float) - base for s in vs]); tl.append(t.index)
        uvs.append([(u - ox * k, v - oy) for u, v in uv])
        if pose is not None:
            posed.append([R0.T @ (np.array(Lp[s], float) - T0) for s in vs]); slots.append(list(vs))
    pts = np.array(pts)
    n = -np.cross(pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0])        # the game's order: cross into the body
    out = pts, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9), np.array(tl), np.array(uvs, float)
    return out if pose is None else out + (np.array(posed), np.array(slots))


def _closest(q, a, b, c):
    """The closest points to q (m, 3) on the triangles (a, b, c: (n, 3)): barycentrics (m, n, 3), distances (m, n)."""
    q = q[:, None]
    ab, ac, ap = b - a, c - a, q - a
    d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1)
    bp = q - b
    d3, d4 = (ab * bp).sum(-1), (ac * bp).sum(-1)
    cp = q - c
    d5, d6 = (ab * cp).sum(-1), (ac * cp).sum(-1)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    den = np.where(np.abs(va + vb + vc) < 1e-12, 1e-12, va + vb + vc)
    v, w = vb / den, vc / den                                            # inside
    bc = np.stack((1 - v - w, v, w), -1)
    def edge(t, i, j, cond):
        nonlocal bc
        t = np.clip(t, 0, 1)
        e = np.zeros(bc.shape); e[..., i] = 1 - t; e[..., j] = t
        bc = np.where(cond[..., None], e, bc)
    edge(d1 / np.where(d1 - d3 == 0, 1e-12, d1 - d3), 0, 1, (vc <= 0) & (d1 >= 0) & (d3 <= 0))
    edge(d2 / np.where(d2 - d6 == 0, 1e-12, d2 - d6), 0, 2, (vb <= 0) & (d2 >= 0) & (d6 <= 0))
    edge((d4 - d3) / np.where((d4 - d3) + (d5 - d6) == 0, 1e-12, (d4 - d3) + (d5 - d6)), 1, 2,
         (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0))
    for i, cond in ((0, (d1 <= 0) & (d2 <= 0)), (1, (d3 >= 0) & (d4 <= d3)), (2, (d6 >= 0) & (d5 <= d6))):
        e = np.zeros(bc.shape); e[..., i] = 1
        bc = np.where(cond[..., None], e, bc)
    p = bc[..., :1] * a + bc[..., 1:2] * b + bc[..., 2:] * c
    return bc, np.linalg.norm(q - p, axis=-1)


FACING = .2                                    # P1's triangle must face P2's texel's way (cosine) to give it colour
INSET = .5                                     # P1's UV moved this many texels into its triangle (not its island's edge)
SHARED = 30                                    # a texel P2 draws at places this far apart (mirror halves alike): no band


def p1_mask(head: bytes, head_tim: bytes, body: bytes, body_tim: bytes, tiles, pose=None) -> dict:
    """P1's jaguar mask on P2's head (the user's wish: the mask copied whole from P1, without P1's head):
    the head rows' meshes differ (164 / 170 prims, their UVs too), both in the head bone's frame. Each
    texel P2's head row draws: its point on its triangle, the closest point on P1's head surface (on a
    triangle facing the same way), there P1's UV, its texel's colour (sharp: no texels averaged).
    Tile -> (RGBA, the texels taken); with a pose also each texel's point on it (h, w, 4: chest frame, 1 where
    one place draws it, 0 where none or P2 reuses the art at places SHARED apart)."""
    ht, bt = T.parse(head_tim), T.parse(body_tim)
    P1, N1, T1, U1 = _head_tris(head, ht)
    imgs = {i: T.decode(head_tim, ht[i]) for i in set(T1.tolist())}
    P2, N2, T2, U2, *Q2 = _head_tris(body, bt, pose)
    Q2 = Q2[0] if Q2 else None
    out = {}
    for i in tiles:
        t = bt[i]
        img, on = T.decode(body_tim, t), np.zeros((t.h, t.w), bool)
        qs, ns, where, posed = [], [], [], []
        pos = np.zeros((t.h, t.w, 4))
        for k in np.flatnonzero(T2 == i):                # P2's texels on its triangles (as surface.texel_points)
            U = U2[k]
            x0, x1 = int(np.floor(U[:, 0].min())), int(np.ceil(U[:, 0].max()))
            y0, y1 = int(np.floor(U[:, 1].min())), int(np.ceil(U[:, 1].max()))
            d = (U[1, 0] - U[0, 0]) * (U[2, 1] - U[0, 1]) - (U[2, 0] - U[0, 0]) * (U[1, 1] - U[0, 1])
            if abs(d) < 1e-9: continue
            yy, xx = np.mgrid[max(0, y0):min(t.h, y1 + 1), max(0, x0):min(t.w, x1 + 1)]
            px, py = xx.ravel() + .5, yy.ravel() + .5
            a = ((U[1, 0] - px) * (U[2, 1] - py) - (U[2, 0] - px) * (U[1, 1] - py)) / d
            b = ((U[2, 0] - px) * (U[0, 1] - py) - (U[0, 0] - px) * (U[2, 1] - py)) / d
            c = 1 - a - b
            keep = np.minimum(np.minimum(a, b), c) >= -.08
            qs.append(a[keep, None] * P2[k, 0] + b[keep, None] * P2[k, 1] + c[keep, None] * P2[k, 2])
            ns.append(np.repeat(N2[k][None], keep.sum(), 0))
            if Q2 is not None:
                posed.append(a[keep, None] * Q2[k, 0] + b[keep, None] * Q2[k, 1] + c[keep, None] * Q2[k, 2])
            where.append(np.stack((yy.ravel()[keep], xx.ravel()[keep]), 1))
        if not qs:
            out[i] = (img, on) if Q2 is None else (img, on, pos); continue
        q, n, wh = np.concatenate(qs), np.concatenate(ns), np.concatenate(where)
        if Q2 is not None:
            pz = np.concatenate(posed)
            pos[wh[:, 0], wh[:, 1], :3], pos[wh[:, 0], wh[:, 1], 3] = pz, 1
            pm = np.column_stack((pz[:, :2], np.abs(pz[:, 2])))         # the mirrored halves share art: alike
            lo, hi = np.full((t.h, t.w, 3), np.inf), np.full((t.h, t.w, 3), -np.inf)
            np.minimum.at(lo, (wh[:, 0], wh[:, 1]), pm); np.maximum.at(hi, (wh[:, 0], wh[:, 1]), pm)
            seen = np.isfinite(lo[..., 0])
            pos[seen & (np.linalg.norm(np.where(seen[..., None], hi - lo, 0), axis=-1) > SHARED), 3] = 0
        for s in range(0, len(q), 512):
            bc, dist = _closest(q[s:s + 512], P1[:, 0], P1[:, 1], P1[:, 2])
            facing = (n[s:s + 512] @ N1.T) > FACING
            best = np.where(facing, dist, dist + 1e6).argmin(1)
            r = np.arange(len(best))
            uv = (bc[r, best][:, :, None] * U1[best]).sum(1)
            mid = U1[best].mean(1)                       # half a texel in from the island's edge
            uv = uv + (mid - uv) * np.minimum(1, INSET / np.maximum(np.linalg.norm(mid - uv, axis=1), 1e-9))[:, None]
            for (y, x), tile, (u, v) in zip(wh[s:s + 512], T1[best], uv):
                src = imgs[tile]
                img[y, x] = src[min(max(int(v), 0), src.shape[0] - 1), min(max(int(u), 0), src.shape[1] - 1)]
                on[y, x] = True
        out[i] = (img, on) if Q2 is None else (img, on, pos)
    return out


# the tie's band round the neck (the user's wish: the tie goes all round the head, on the mask's skin and
# fur at its foot too): along the line where the head row's surface goes into the shirt's (on the idle, chest
# frame: the head's points within SEAM_ON of the nearest shirt triangle's plane, in head triangles with
# points both sides of it), BAND_W wide across it (half on the mask, half on the shirt), its edges BAND_EDGE
# dark, the tie's red between
BAND_W, BAND_EDGE, SEAM_ON, SEAM_NEAR, SEAM_GRID = 30, 4, 1.0, 12, 40
BAND_RED = (152, 16, 24)
SOFT = 8                                                           # a head texel's size on the body (units, about)


def _rows_posed(m: bytes, rows, pose):
    """The rows' triangles on the pose, chest frame: corners (n, 3, 3), outward normals (n, 3)."""
    from . import surface as S, pose as PZ
    L = PZ.slots(m, pose, HEAD_ROW)
    R0, T0 = PZ.world(m, pose)[1]
    tri = []
    for r in rows:
        for vs, _, _ in S.prims(m, r):
            if any(s >= len(L[r]) or L[r][s] is None for s in vs): continue
            tri.append([R0.T @ (np.array(L[r][s], float) - T0) for s in vs])
    tri = np.array(tri)
    n = -np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    return tri, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def _nearest(q, cloud, chunk=512, index=False):
    """Each point's (n, 3) distance to the nearest cloud point (and that point's index)."""
    d, k = [np.zeros(0)], [np.zeros(0, int)]
    for i in range(0, len(q), chunk):
        dd = ((q[i:i + chunk, None] - cloud[None]) ** 2).sum(-1)
        j = dd.argmin(1)
        k.append(j); d.append(np.sqrt(dd[np.arange(len(j)), j]))
    return (np.concatenate(d), np.concatenate(k)) if index else np.concatenate(d)


def neck_seam(head_posed, shirt, shirt_n, chunk=256):
    """Where the head row goes into the shirt: points (n, 3)."""
    g = np.array([(i, j) for i in range(SEAM_GRID + 1) for j in range(SEAM_GRID + 1 - i)], float) / SEAM_GRID
    w = np.column_stack((g, 1 - g.sum(1)))
    head_posed = head_posed[head_posed[..., 0].min(1) < shirt[..., 0].max() + SEAM_NEAR]   # those reaching it
    q = np.einsum('bk,tkc->tbc', w, head_posed)
    flat = q.reshape(-1, 3)
    side, dist = np.zeros(len(flat)), np.zeros(len(flat))
    for i in range(0, len(flat), chunk):
        bc, d = _closest(flat[i:i + chunk], shirt[:, 0], shirt[:, 1], shirt[:, 2])
        k = d.argmin(1)
        p = (bc[np.arange(len(k)), k, :, None] * shirt[k]).sum(1)
        side[i:i + chunk] = ((flat[i:i + chunk] - p) * shirt_n[k]).sum(1)
        dist[i:i + chunk] = d[np.arange(len(k)), k]
    side, near = side.reshape(q.shape[:2]), dist.reshape(q.shape[:2]) < SEAM_NEAR
    both = ((side > 0) & near).any(1) & ((side < 0) & near).any(1)
    return q[both[:, None] & near & (np.abs(side) <= SEAM_ON)]


def _band_paint(img, on, d):
    """The band over the texels `on`: d (n, samples) each sample's distance to the seam."""
    band = d < BAND_W / 2
    core = d < BAND_W / 2 - BAND_EDGE
    out = img.astype(float)
    sub = out[on]
    for m, colour in ((band, TIE_LINE), (core, BAND_RED)):
        a = m.mean(1)[:, None]
        sub[:, :3] = sub[:, :3] * (1 - a) + np.array(colour, float) * a
    out[on] = sub
    return out.astype(np.uint8)


def neck_band(img, pts, jac, seam, skip=None):
    """The band over the shirt's texels near the seam (each texel by its sub-samples' cover)."""
    on = pts[..., 3] > 0
    if skip is not None: on &= ~skip
    if on.any():
        near = np.zeros(on.shape, bool)
        near[on] = _nearest(pts[on][:, :3], seam) < BAND_W / 2 + 8
        on &= near
    if not on.any(): return img
    q = _subsamples(pts, jac)[on]
    return _band_paint(img, on, _nearest(q.reshape(-1, 3), seam).reshape(q.shape[:2]))


# the shirt's collar points at the front (the user's sketch): a triangle a side, its top along the neck
# seam (over the tie's band there) from COL_IN to COL_OUT across, its tip COL_DROP under the seam at COL_TIP across (by the tie's
# knot); the rolled sleeve's lighter denim, a dark edge COL_EDGE wide
COL_IN, COL_OUT, COL_TIP, COL_DROP, COL_EDGE = 3, 95, 14, 70, 4
COL_UP = 18                            # the collar's top over the seam: the band's front under it
COLLAR = (72, 96, 200)                 # the rolled sleeve's lighter denim (a fixed entry: the cut keeps it)


def collar_points(seam):
    """The collar's two triangles [(x, z) a corner, ...] from the seam's front."""
    f = seam[seam[:, 1] > 0]
    def at(z0):
        n = f[np.abs(f[:, 2] - z0) < 12]
        return (n[:, 0].min() if len(n) else np.median(f[:, 0])) + COL_UP          # over the band (the user's)
    tris = []
    for side in (1, -1):
        a, b = (at(side * COL_IN), side * COL_IN), (at(side * COL_OUT), side * COL_OUT)
        tris.append((a, b, (min(a[0], b[0]) - COL_DROP, side * COL_TIP)))
    return tris


def collar(img, pts, jac, tris, skip=None):
    """The collar points over the shirt's front texels."""
    on = pts[..., 3] > 0
    if skip is not None: on &= ~skip
    q = _subsamples(pts, jac)
    x, y, z = q[..., 0], q[..., 1], q[..., 2]
    inside, rim = _in_tris(x, z, tris)
    inside &= y > 0
    img = _over(img, np.where(on, inside.mean(-1), 0), COLLAR)
    return _over(img, np.where(on, (inside & rim).mean(-1), 0), PLACKET)


def _in_tris(x, z, tris):
    """Inside the triangles (x, z), and within COL_EDGE of their sides."""
    inside, edge = np.zeros(x.shape, bool), np.full(x.shape, 1e9)
    for t in tris:
        s = [((x - t[k][0]) * (t[(k + 1) % 3][1] - t[k][1]) - (z - t[k][1]) * (t[(k + 1) % 3][0] - t[k][0]))
             for k in range(3)]
        inside |= ((s[0] >= 0) & (s[1] >= 0) & (s[2] >= 0)) | ((s[0] <= 0) & (s[1] <= 0) & (s[2] <= 0))
        for k in range(3): edge = np.minimum(edge, _seg_dist(x, z, t[k], t[(k + 1) % 3]))
    return inside, edge < COL_EDGE


def head_band(img, pos, seam, tris=None):
    """The band over the mask's texels near the seam (their points on the pose; a texel's cover from the
    distance at its centre, softened a texel's worth)."""
    on = pos[..., 3] > 0
    if not on.any(): return img
    big = np.zeros(on.shape, bool)                                 # a texel stretched over the body: a blotch
    for ax in (0, 1):
        a, b = [np.take(pos, np.arange(k, pos.shape[ax] - 1 + k), axis=ax) for k in (0, 1)]
        far = (a[..., 3] > 0) & (b[..., 3] > 0) & (np.linalg.norm(a[..., :3] - b[..., :3], axis=-1) > STRETCH)
        pad = [(0, 0), (0, 0)]; pad[ax] = (0, 1)
        big |= np.pad(far, pad); pad[ax] = (1, 0); big |= np.pad(far, pad)
    on &= ~big
    if not on.any(): return img
    q = pos[on][:, :3]
    d, k = _nearest(q, seam, index=True)
    d = np.where(q[:, 0] >= seam[k, 0] - BELOW, d, 1e9)            # not the mane's fur lying on the shoulders
    img = _band_paint(img, on, d[:, None] + (np.arange(5) - 2) / 4 * SOFT)
    if tris is None: return img
    inside, rim = _in_tris(q[:, 0], q[:, 2], tris)                 # the collar over it at the front
    inside &= q[:, 1] > 0
    out = img.copy()
    sub = out[on]
    sub[inside, :3] = COLLAR
    sub[inside & rim, :3] = PLACKET
    out[on] = sub
    return out


STRETCH = 18                                                       # a texel's neighbour this far: stretched
BELOW = 3                                                          # a head texel this far under the seam: no band


def with_tile(body: bytes, body_tim: bytes, src_tim: bytes, src: T.Tile, image_xy, clut_xy, rows,
              src_model: bytes | None = None) -> tuple[bytes, bytes, int]:
    """Tile `src` (of src_tim) appended to the body's tim at image_xy on palette clut_xy, and the
    prims of `rows` (of src_model, else of the body) that draw it moved onto the copy."""
    import struct
    from . import model as G, graft as GR
    import fmt as F
    pal = src_tim[src.clut_at:src.clut_at + 2 * src.clut_w]
    px = src_tim[src.image_at:src.image_at + src.words_w * 2 * src.h]
    tim = body_tim + struct.pack('<II', 0x10, 8) + struct.pack('<I4H', 12 + len(pal), *clut_xy, src.clut_w, 1) + pal \
        + struct.pack('<I4H', 12 + len(px), *image_xy, src.words_w, src.h) + px
    new = T.parse(tim)[-1]
    (ox, oy), (nx, ny) = GR.band_of(src), GR.band_of(new)
    code = (clut_xy[1] << 6) | (clut_xy[0] >> 4)
    model = src_model or body
    tiles = T.parse(src_tim)
    g, moved = G.Graft(body), 0
    for r in rows:
        def fn(mat, uv):
            nonlocal moved
            if GR.find_tile(tiles, mat, uv).index != src.index: return mat, uv
            moved += 1
            return code, [(u + (nx - ox) * 4, v + (ny - oy)) for u, v in uv]
        g.put(r, 2, GR.c_rebuild(G.block(model, F.row(model, r)[2]), fn))
    if not moved: raise ValueError(f'rows {rows} draw no prim of tile {src.index}')
    return g.build()[0], tim, new.index


# P2's shirt front is welded half to the upper arms (an air bubble under a plain shirt): four of those points lie
# under the suspenders, and a raised arm dragged the straps off the chest (issue #50). Arm row -> the cache
# entries of those points (the chest's second mesh, CHEST_MESH, leaves its halves there).
CHEST_MESH, PINNED = 2, {12: (33, 31), 16: (48, 47)}


def pin_straps(m: bytes) -> bytes:
    """The PINNED points the chest's alone: left whole in the cache, borrowed there by the arms' rows."""
    from . import model as G, graft as GR, positions as Q
    import fmt as F
    lists = lambda r: Q.parse(G.block(m, F.row(m, r - 1)[12]))[0]
    g, chest = G.Graft(m), lists(CHEST_MESH)
    whole = {e for entries in PINNED.values() for e in entries}
    left = {(f & 0xff) // 2 for f in chest['tails'][3] if f & 0x100}
    if not whole <= left: raise ValueError('the shirt\'s front: not the welds this recipe knows')
    tails = list(chest['tails'])
    tails[3] = [f & 0xff if (f & 0xff) // 2 in whole else f for f in tails[3]]
    g.put(CHEST_MESH - 1, 12, Q.pack(dict(chest, tails=tails)))
    for r, entries in PINNED.items():
        a = lists(r)
        s0, n0 = len(a['g1']) + len(a['g2']), len(a['tails'][0])
        welds = [(f & 0xff) // 2 for f in a['tails'][1]]
        if not set(entries) <= set(welds): raise ValueError(f'row {r}: not the welds this recipe knows')
        own = [n0 + welds.index(e) for e in entries]
        rest = [i for i in range(len(a['verts'])) if i not in own]
        tails = list(a['tails'])
        tails[1] = [f for f in tails[1] if (f & 0xff) // 2 not in entries]
        g.put(r - 1, 12, Q.pack(dict(a, g2=list(a['g2']) + [2 * e for e in entries],
                                     verts=[a['verts'][i] for i in rest], tails=tails)))
        GR.renumber(g, r, {s0 + i: s0 + k for k, i in enumerate(own + rest)})
    return g.build()[0]


def suspenders(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder: P2 whole (its head
    recoloured a jaguar's), P1's tail, the tie."""
    return _suspenders(ttt1, say, lambda bt, data: P.user_paint('King-Legacy-1', bt, data))


def _suspenders(ttt1: Path, say, user_paint) -> dict[str, bytes]:
    from . import model as G, graft as GR, surface as S
    import fmt as F
    from .pose import frames
    rd = lambda n, e: (ttt1 / f'{n}.{e}').read_bytes()
    head, body, head_tim, body_tim = rd(P1, '3dm'), rd(P2, '3dm'), rd(P1, 'tim'), rd(P2, 'tim')
    bt = T.parse(body_tim)
    if [t.rect for t in bt] != P2_LAYOUT:
        raise ValueError(f'{P2}.tim: not the layout this recipe knows (another TTT1 import?)')
    pose = frames(ttt1 / IDLE)[0]
    # the tail: P1's rows on the body, its hip points deposited by the body's hips, its tile copied
    saved = GR.HEAD_ROWS
    GR.HEAD_ROWS = TAIL_ROWS
    try:
        g = G.Graft(body)
        first, _ = g.build()
        graft_tail(g, head, say)
        GR.own_colours(g, head, say=say)
        body, _ = g.build()
    finally:
        GR.HEAD_ROWS = saved
    ht = T.parse(head_tim)
    tail = [ht[i] for i in GR.prims_tiles(head, TAIL_ROWS, ht)]
    if len(tail) != 1: raise ValueError('the tail: not one tile')
    body, body_tim, _ = with_tile(body, body_tim, head_tim, tail[0], TAIL_IMAGE, TAIL_CLUT, TAIL_ROWS, src_model=body)
    band = T.parse(body_tim)[BAND]
    body, body_tim, band2 = with_tile(body, body_tim, body_tim, band, WATCH_IMAGE, WATCH_CLUT, WATCH_ROWS)
    bt = T.parse(body_tim)
    seam = neck_seam(_head_tris(body, bt, pose)[4], *_rows_posed(body, TORSO_ROWS, pose))
    collar_tris = collar_points(seam)
    body, body_tim, _ = with_tie(body, body_tim, collar_tris)
    bt = T.parse(body_tim)
    mask = p1_mask(head, head_tim, body, body_tim, HEAD_TILES + (NECK,), pose)

    def shirt_body(i):
        img = T.decode(body_tim, bt[i])
        img = shirt(i, img) if i in TORSO else _fabric(img, shirt_swatch(), np.ones(img.shape[:2]), detail=SHIRT_DETAIL)
        pts, jac = S.texel_points(body, bt, bt[i], TORSO_ROWS, upto=HEAD_ROW, pose=pose, grads=True)
        img = torso_lines(img, pts, jac)
        skip = None
        if i in mask:                                # the neck's fur (the head row's texels): P1's
            p1, skip, _ = mask[i]
            img[skip] = p1[skip]
        img = neck_band(img, pts, jac, seam, skip)
        img = collar(img, pts, jac, collar_tris, skip)
        return head_band(img, mask[i][2], seam, collar_tris) if i in mask else img

    new = {}
    torso = [i for i in TORSO + (NECK,)]
    for clut in {bt[i].clut_xy for i in torso}:      # each palette's tiles together (11, 12 share one)
        new.update(_quantize({k: shirt_body(k) for k in torso if bt[k].clut_xy == clut}, LINES))
    for i in SLEEVES:
        img = T.decode(body_tim, bt[i])
        pts = S.texel_points(body, bt, bt[i], SLEEVE_ROWS, upto=HEAD_ROW)
        new[i] = cuff(shirt(i, img), pts[..., 0], pts[..., 0][pts[..., 3] > 0].max())
    for i in TROUSERS + PANELS: new[i] = trousers(i, T.decode(body_tim, bt[i]))
    for i in SHOES:
        foot = S.texel_points(body, bt, bt[i], FEET, upto=HEAD_ROW)
        new[i] = shoes(i, T.decode(body_tim, bt[i]), np.where(foot[..., 3] > 0, foot[..., 1], 1e9))
    new[band2] = _quantize({band2: watch(T.decode(body_tim, bt[band2]))}, ())[band2]
    for i in HEAD_TILES: new[i] = head_band(mask[i][0], mask[i][2], seam, collar_tris)
    buf = bytearray(body_tim)
    T.encode(buf, bt, new)                          # quantized tiles: their own colours, exact
    T.encode(buf, bt, user_paint(bt, bytes(buf)))   # the user's touch-ups (2026-12-11, final)
    # Gouraud: the TMST Editor's Smooth shading (tools/legacy/smooth.py), as Michelle's LEGACY 1
    from . import smooth as SM
    GR.check_body(first, body)
    body = pin_straps(body)                         # after the check: these points do move
    model, relocs = SM.gouraud(body, bytes(buf), (ttt1 / IDLE).read_bytes(), reuse=FULL_LISTS)
    faults = GR.engine_faults(model, upto=TIE_ROW + 1)
    if faults: raise ValueError(f"SUSPENDERS breaks the engine's rules (stray triangles): {faults[:4]}")
    return {'3dm': model, 'relocs': relocs, 'tim': bytes(buf), 'acc': with_tie_spring(rd(P1, 'acc'))}


# LEGACY 2, TEKKEN 1 P3 (the user's request, 2026-12-11): LEGACY 1 recoloured, nothing else changed (the
# same model, tie, watch, shoes, short sleeves): Tekken 1's King's P3 colours: the shirt white (LEGACY 1's
# trousers' herringbone, whitened), the trousers red, the straps and the buttons brown. Every colour over
# the tiles' own light (their creases kept: the swatch's weave in the new colour, as LEGACY 1's fabrics).
WHITE, RED = (224, 222, 216), (208, 52, 48)
BROWN, BROWN_STRIPE, BROWN_EDGE = (120, 72, 40), (152, 104, 64), (56, 32, 16)
LOOK_1 = dict(STRAP=STRAP, STRAP_AA=STRAP_AA, STRIPE=STRIPE, STRAP_EDGE=STRAP_EDGE, PEARL=PEARL, PLACKET=PLACKET,
              COLLAR=COLLAR, LINES=LINES, SHIRT_ART=SHIRT_ART, SHIRT_TINT=SHIRT_TINT, SHIRT_DETAIL=SHIRT_DETAIL,
              TROUSER_TINT=TROUSER_TINT)
LOOK_2 = dict(STRAP=BROWN, STRAP_AA=((160, 128, 104), (192, 176, 160)), STRIPE=BROWN_STRIPE, STRAP_EDGE=BROWN_EDGE,
              PEARL=(104, 64, 32), PLACKET=(176, 176, 176), COLLAR=(240, 240, 232),
              SHIRT_ART='cream', SHIRT_TINT=WHITE, SHIRT_DETAIL=.4, TROUSER_TINT=RED)
LOOK_2['LINES'] = (BROWN, *LOOK_2['STRAP_AA'], BROWN_STRIPE, BROWN_EDGE, GOLD, GOLD_DARK, LOOK_2['PEARL'],
                   LOOK_2['PLACKET'], (152, 16, 24), (56, 0, 8), LOOK_2['COLLAR'])


def _look(look: dict):
    """The module's colours set to `look` while the recipe runs (LOOK_1 back after)."""
    from contextlib import contextmanager
    @contextmanager
    def run():
        g = globals()
        g.update(look)
        try: yield
        finally: g.update(LOOK_1)
    return run()


def _luma(c):
    return np.asarray(c, float) @ (.299, .587, .114)


def recolour_layer(i: int, over: np.ndarray) -> np.ndarray:
    """LEGACY 1's touch-up layer of tile i in LEGACY 2's colours (each texel its new colour at its own
    light): the denim's blues the white shirt, the cream the red trousers, the straps' tans brown; the
    mask's and the fur's texels as they are."""
    out = over.copy()
    if i in HEAD_TILES: return out
    m = over[..., 3] > 0
    c = over[..., :3].astype(float)
    L = _luma(c)
    def put(where, colour, ref):
        v = np.clip(np.array(colour, float) * (L / _luma(ref))[..., None], 0, 255)
        out[where, :3] = v[where].astype(np.uint8)
    blue = m & (c[..., 2] > c[..., 0] + 40) & (c[..., 2] > c[..., 1] + 30)
    put(blue, WHITE, (255 * _art('denim').mean((0, 1))))
    rest = m & ~blue
    if i in TROUSERS + PANELS:
        put(rest, RED, 255 * _art('cream').mean((0, 1)))
    elif i in TORSO:
        old = [LOOK_1[k] for k in ('STRAP', 'STRIPE', 'STRAP_EDGE', 'PEARL', 'PLACKET')] + list(LOOK_1['STRAP_AA'])
        new = [LOOK_2[k] for k in ('STRAP', 'STRIPE', 'STRAP_EDGE', 'PEARL', 'PLACKET')] + list(LOOK_2['STRAP_AA'])
        d = np.linalg.norm(c[..., None, :] - np.array(old, float), axis=-1)
        k = d.argmin(-1)
        for j, (a, b) in enumerate(zip(old, new)):
            put(rest & (k == j) & (d.min(-1) < 60), b, a)
    return out


def recoloured_paint(bt, data: bytes) -> dict:
    """LEGACY 1's touch-ups (the paint pack's King-Legacy-1 tiles) in LEGACY 2's colours, as user_paint lays them."""
    out = {}
    for name, layer in P.layers('King-Legacy-1').items():
        i = int(name[4:])
        over = recolour_layer(i, layer)
        img = T.decode(data, bt[i])
        if over.shape != img.shape: raise ValueError(f'King-Legacy-1/{name}: not the tile\'s size')
        on = over[..., 3] > 0
        img[on] = over[on]
        out[i] = img
    return out


def _with(data: bytes, bt, new: dict) -> bytes:
    """`data` with the tiles `new` written (encoded)."""
    buf = bytearray(data)
    T.encode(buf, bt, new)
    return bytes(buf)


def tekken1_p3(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 2's files: LEGACY 1 in Tekken 1's P3 colours (Gouraud as LEGACY 1)."""
    with _look(LOOK_2):
        # then the user's own touch-ups of LEGACY 2 (the TMST Editor, 2026-12-11: the paint pack's King-Legacy-2)
        return _suspenders(ttt1, say, lambda bt, data: {**(r := recoloured_paint(bt, data)),
                                                       **P.user_paint('King-Legacy-2', bt, _with(data, bt, r))})


# LEGACY 3, TEKKEN 2 (the user's request, 2026-12-11): P1 (the wrestler: jaguar mask, trunks, tail) as the
# original King, the user's four pictures blended (Tekken 1's art, Tekken 2's game): Tekken 2's materials taken
# from the player's own disc (tools/legacy/tekken2.py KING), each laid on P1's tiles by the tile's own light
# (_ramp: a texel's light picks the colour at that rank of the material's own colours). P1's model as it is:
# - the skin Tekken 2's bronze; the trunks black leather, a yellow-green belt at the waist (Tekken 1);
# - long blue trousers (Tekken 2) over the thighs and the shins, a yellow lightning down each thigh's front;
# - the knee pads Tekken 2's knee band; the boots black from below the shin's middle, Tekken 2's white
#   band at their top, Tekken 1's yellow laces criss-crossed down the front, white soles;
# - black elbow pads on both arms (Tekken 1: the left's yellow pad black, the right's painted where it is);
# - the right hand's glove Tekken 2's studded black glove, and the same glove on the left hand: the left
#   hand's texels (its tiles the right hand's, mirrored: y) take the right hand's painted texel nearest them.
P1_LAYOUT = [(0, 0, 16, 64), (122, 24, 4, 16), (122, 0, 6, 24), (108, 48, 8, 32), (114, 0, 8, 32), (108, 0, 6, 48),
             (0, 64, 16, 64), (16, 0, 16, 64), (76, 96, 24, 24), (92, 0, 8, 64), (116, 48, 8, 32), (124, 68, 4, 16),
             (16, 64, 16, 64), (32, 0, 16, 64), (32, 64, 16, 64), (64, 0, 12, 64), (64, 64, 12, 64), (92, 64, 16, 32),
             (108, 80, 16, 16), (114, 32, 8, 16), (116, 96, 8, 32), (48, 0, 16, 64), (76, 0, 16, 48), (100, 0, 8, 64),
             (124, 84, 4, 16), (124, 40, 4, 28), (76, 48, 16, 48), (48, 64, 16, 64), (100, 96, 16, 32)]
W_HIPS, W_THIGH, W_SHIN, W_FOOT, W_FOREARM, W_HAND = (3, 4), 5, 6, 7, 13, 14     # P1's right side (the
W_FOREARM_L, W_HAND_L = 17, 18                                                     # tiles' left copies mirror them)
W_SKIN = (5, 6, 7, 8, 13, 14, 17, 28)       # skin only (the thighs' and the hands' are painted on their own)
W_THIGHS = (21, 27)                         # the thighs' and the knees' skin: the trousers
W_TRUNKS = (9, 23)
W_KNEE = 20
W_BOOTS = (15, 16)
W_SOLE, W_FOOT_TOP = 19, 26
W_PAD_L = 10                                # the left elbow's yellow pad (P1 has none on the right)
W_GLOVE, W_PALM = 3, 2                      # the right glove's back and palm
W_HAND_TILES = (1, 4)                       # the fingers' and the left hand's skin
W_WRIST_L = 11                              # the left wrist's band: the glove's cuff
W_FULL_LISTS = (3,)                         # the hips: their colour list full (Gouraud with its own normals)
BELT_X = -70                                # the waistband: on the pose, the chest frame's x over this (the waist ~0)
# the waistband an elastic (the user's wish, 2026-12-12: the black dominant, the yellow a narrow stripe): black with a
# soft sheen (WAIST_SHEEN), a dark seam at its foot (WAIST_SEAM units), the yellow only in BELT_STRIPE: units below
# the trunks' top edge (its highest band texel in the same column of the tile: the front's top lies higher than the back's)
BELT_STRIPE = (10, 28)
BELT = (188, 200, 64)                       # Tekken 1's yellow-green
WAIST_SHEEN, WAIST_SEAM = 1.12, 8
STRIPE_KEEP = .15                           # the stripe: the material's own colour showing through
STUD = (208, 208, 216)
# the boots on the shin (its bone's x: the knee ~-40, the ankle ~440): the trousers down to BOOT_TOP, black leather
# below (the user's wish, 2026-12-12: black, worked, only the laces yellow, the belt's yellow): grained (leather_grain),
# a rolled collar with a stitched seam under it, a stitched seam round the ankle (BOOT_ANKLE), a darker tongue under
# the laces, grey eyelets; the laces criss-cross on the front only (y < LACE_Y, toward the toes: the left leg mirrors y;
# in the idle stance the feet turn out, so the front is seen half from the side), round the front line of both tiles,
# on down the foot's instep (_foot) to its toes' end
BOOT_TOP, BOOT_COLLAR, BOOT_ANKLE = 175, 12, 372
LACE_TOP, LACE_PITCH, LACE_HALF, LACE_W, LACE_Y = 200, 42, 22, 6.5, -60
BOOT_BLACK, BOOT_LIGHT = (30, 28, 32), .15
EYELET = (120, 118, 122)
LACE_WEIGHT = 14                            # the palette: the laces' texels counted so many times
FOOT_LACE_START, FOOT_LACE_END, FOOT_LACE_DROP = 20, -110, 45   # the foot's x (heel +: its top there is the heel's back), its ridge
ELBOW_X = 72                                # the right elbow's pad: the forearm's x under this (the left's pad edge)


def _luma01(img):
    return img[..., :3].astype(float) @ (.299, .587, .114) / 255


def _ramp(img, swatch: np.ndarray, where, contrast=1.0, light=None, top=.8):
    """`where`'s texels in the material `swatch` (its colours, N x 3): a texel's light (`light`, else its
    own; round its median, in its spread) picks the colour at that rank of the swatch's colours sorted by light."""
    out = img.copy()
    m = where & P.solid(img)
    if not m.any() or not len(swatch): return out
    sw = swatch[np.argsort(_luma01(swatch[:, None, :])[:, 0])].astype(float)
    L = _luma01(img) if light is None else light
    l = L[m]
    z = (l - np.median(l)) / (l.std() + 1e-6)
    q = np.clip(.5 + z * .22 * contrast, 0, top)
    k = (q * (len(sw) - 1)).round().astype(int)
    out[m, :3] = np.clip(sw[k], 0, 255).astype(np.uint8)
    return out


def _leather(img, where, light=None):
    """Black leather (Tekken 2's trunks, glove, boots): the texel's light (`light`, else its own, against
    the brightest of `where`) a soft sheen on black."""
    out = img.copy()
    m = where & P.solid(img)
    if not m.any(): return out
    L = _luma01(img) if light is None else light
    n = np.clip(L / max(np.percentile(L[m], 97), 1e-3), 0, 1)
    v = (.035 + .2 * n ** 2.2)[..., None] * np.array((1, 1, 1.08))
    out[m, :3] = np.clip(v[m] * 255, 0, 255).astype(np.uint8)
    return out


def _overlay(img, colour, where, keep=STRIPE_KEEP):
    """`colour` laid over `where` as a print on the material: lit by the texel's own light against the median of
    `where` (its folds and sheen kept, the full range), `keep` of the material's own colour left showing through."""
    out = img.copy()
    m = where & P.solid(img)
    if not m.any(): return out
    L = _luma01(img)
    f = np.clip(L / max(np.median(L[m]), 1e-3), .4, 1.6)[..., None]
    rgb = np.array(colour, float) * f * (1 - keep) + img[..., :3].astype(float) * keep
    out[m, :3] = np.clip(rgb[m], 0, 255).astype(np.uint8)
    return out


def _boot_leather(img, where, light, seed):
    """Black boot leather over `where`: BOOT_BLACK, the form's light kept faintly (BOOT_LIGHT of its spread: P1's
    buckles left blotches, and the engine's Gouraud gives the form), a mild grain (leather_grain)."""
    out = img.copy()
    m = where & P.solid(img)
    if not m.any(): return out
    z = np.clip((light - np.median(light[m])) / (light[m].std() + 1e-6), -2, 2)
    g = _luma01(leather_grain(*img.shape[:2], seed))
    f = (1 + BOOT_LIGHT * z) * np.clip(1 + .6 * (g / g.mean() - 1), .8, 1.2)
    out[m, :3] = np.clip(np.array(BOOT_BLACK, float) * f[m][:, None], 0, 255).astype(np.uint8)
    return out


def _laces(out, front, a, c):
    """The laces over `front` (a: along the lacing, from its top; c: across it, 0 its middle): a darker tongue,
    grey eyelets at its edges, the laces criss-crossing in the belt's yellow, lit across their width."""
    tongue = front & (np.abs(c) < LACE_HALF)
    out[tongue, :3] = (out[tongue, :3] * .7).astype(np.uint8)
    d = a % LACE_PITCH / LACE_PITCH
    eyelet = front & (np.abs(np.abs(c) - LACE_HALF - 2) < 3) & ((d < .18) | (d > .82))
    out[eyelet, :3] = EYELET
    k = np.minimum(np.abs(c - LACE_HALF * (2 * d - 1)), np.abs(c + LACE_HALF * (2 * d - 1))) / LACE_W
    lace = tongue & (k < 1)
    f = np.clip(1.08 - .35 * k, .7, 1.08)
    out[lace, :3] = np.clip(np.array(BELT, float) * f[lace][:, None], 0, 255).astype(np.uint8)
    return out


def _boot(img, boot, light, x, y, z, on, seed=31):
    """The boot's black leather over `boot` (shin coordinates x, y, z: z from the front line), worked: grain, the
    collar and its seam, the ankle's seam, the tongue, the eyelets and the laces down to the foot."""
    out = _boot_leather(img, boot, light, seed)
    rows = np.arange(img.shape[0])[:, None] + np.arange(img.shape[1])[None, :]
    front = boot & on & (y < LACE_Y) & (x >= LACE_TOP)
    def seam(at):                                    # a dark groove, a lighter stitch every third texel beside it
        line = boot & on & (np.abs(x - at) < 3) & ~front
        out[line, :3] = (out[line, :3] * .4).astype(np.uint8)
        st = boot & on & (np.abs(x - at - 5) < 2) & (rows % 3 == 0) & ~front
        out[st, :3] = np.clip(out[st, :3].astype(int) + 26, 0, 255).astype(np.uint8)
    collar = boot & on & (x < BOOT_TOP + BOOT_COLLAR)
    out[collar, :3] = np.clip(out[collar, :3] * 1.5 + 8, 0, 255).astype(np.uint8)
    seam(BOOT_TOP + BOOT_COLLAR + 2)
    seam(BOOT_ANKLE)
    return _laces(out, front, x - LACE_TOP, z)


def _foot(img, x, y, z, on, seed=41):
    """The foot's top (foot coordinates: x from the heel (+) to the toes (-), y up, z across): the boot's leather,
    the laces on down the instep's ridge (its highest texels, FOOT_LACE_DROP under them) to FOOT_LACE_END, carried
    on from the shin's (their pitch counted from FOOT_LACE_START)."""
    s = P.solid(img)
    out = _boot_leather(img, s, _luma01(img), seed)
    front = np.zeros(on.shape, bool)
    c = np.zeros(on.shape)
    for lo in np.arange(FOOT_LACE_END, FOOT_LACE_START, 20.):
        b = on & (x >= lo) & (x < lo + 20)
        if not b.any(): continue
        top = y[b].max()
        ridge = b & (y > top - FOOT_LACE_DROP)
        zc = np.median(z[ridge])
        front |= ridge
        c[b] = z[b] - zc
    return _laces(out, front & s, FOOT_LACE_START - x, c)


def _pixels(img, keep=None):
    m = P.solid(img) if keep is None else keep & P.solid(img)
    return img[m][:, :3]


def t2_materials(t2: dict) -> dict:
    """The materials (colours, N x 3) from King's Tekken 2 TIMs (tekken2.king_tiles)."""
    c = lambda k: t2[k][..., :3].astype(int)
    tr = c('trousers')
    blue = (tr[..., 2] > tr[..., 0] + 40) & (tr[..., 2] > tr[..., 1] + 40) & (tr[..., 2] > 60)
    yellow = (tr[..., 0] > 140) & (tr[..., 1] > 120) & (tr[..., 2] < 120)
    L = lambda k: _luma01(t2[k])
    return dict(skin=_pixels(t2['chest'], P.skin_mask(t2['chest'])),
                trousers=_pixels(t2['trousers'], blue),
                bolt=_pixels(t2['trousers'], yellow),
                trunks=np.concatenate([_pixels(t2['trunks']), _pixels(t2['trunks_back'])]),
                boot=_pixels(t2['boot']),
                band=_pixels(t2['boot_top'], L('boot_top') > .55),
                glove=_pixels(t2['glove'], L('glove') < .45))


def _points(m, ts, i, rows, pose=None):
    from . import surface as S
    p = S.texel_points(m, ts, ts[i], rows, upto=HEAD_ROW, pose=pose)
    return p[..., :3], p[..., 3] > 0


def _knee(img, x, on, t2_knee):
    """The knee pad as Tekken 2's knee band: its colours by the band's rows, from the pad's top to its bottom
    (the shin's x), each over the texel's own light."""
    out = img.copy()
    k = t2_knee
    rows = [k[r][P.solid(k[r:r + 1])[0]] for r in range(k.shape[0])]
    prof = np.array([r[:, :3].astype(float).mean(0) if len(r) else (16, 16, 16) for r in rows])
    m = on & P.solid(img)
    if not m.any(): return out
    lo, hi = x[m].min(), x[m].max()
    r = np.clip(((x - lo) / max(hi - lo, 1) * (len(prof) - 1)).round().astype(int), 0, len(prof) - 1)
    L = _luma01(img)
    f = np.clip(.75 + .5 * (L - np.median(L[m])) / (L[m].std() + 1e-6) * .3, .55, 1.3)
    out[m, :3] = np.clip(prof[r[m]] * f[m, None], 0, 255).astype(np.uint8)
    return out


def tekken2_tiles(m: bytes, data: bytes, t2: dict, pose) -> dict:
    """P1's tiles painted (index -> RGBA)."""
    ts = T.parse(data)
    mat = t2_materials(t2)
    dec = lambda i: T.decode(data, ts[i])
    new = {}
    p1_skin = P.lab_stats(np.concatenate([_pixels(dec(i), P.skin_mask(dec(i))) for i in W_SKIN]))
    skin = lambda img: P.transfer(img, P.skin_mask(img), p1_skin, P.lab_stats(mat['skin']), keep=.6)
    for i in W_SKIN:                                 # the skin: Tekken 2's bronze, its own light and dark kept
        new[i] = skin(dec(i))
    for i in W_TRUNKS:                               # the trunks black leather, the belt at the waist
        img = _leather(dec(i), P.solid(dec(i)))
        q, on = _points(m, ts, i, W_HIPS + (W_THIGH,), pose)
        x = q[..., 0]
        band = on & (x > BELT_X)
        img[band, :3] = np.clip(img[band, :3] * WAIST_SHEEN + 3, 0, 255).astype(np.uint8)
        seam = on & (x > BELT_X) & (x < BELT_X + WAIST_SEAM)
        img[seam, :3] = (img[seam, :3] * .45).astype(np.uint8)
        top = np.where(band, x, -np.inf).max(0)[None, :]
        depth = top - x
        stripe = band & (depth > BELT_STRIPE[0]) & (depth < BELT_STRIPE[1])
        new[i] = _overlay(img, BELT, stripe)
    for i in W_THIGHS:                               # the trousers (plain: no lightning, the user's wish)
        new[i] = _ramp(dec(i), mat['trousers'], P.solid(dec(i)))
    img = dec(W_KNEE)                                # the knee band
    q, on = _points(m, ts, W_KNEE, (W_SHIN,))
    new[W_KNEE] = _knee(img, q[..., 0], on, t2['knee'])
    shin = {i: _points(m, ts, i, (W_SHIN,)) for i in W_BOOTS}
    zc = np.median(np.concatenate([q[..., 2][on & (q[..., 1] < LACE_Y)] for q, on in shin.values()]))
    for k, i in enumerate(W_BOOTS):                  # trousers, the black boot, its laces
        img = dec(i)
        q, on = shin[i]
        x, y, z = q[..., 0], q[..., 1], q[..., 2]
        s = P.solid(img)
        c = img[..., :3].astype(int)
        plain = (c[..., 2] > c[..., 0] + 30) | (c.max(-1) < 40)      # P1's blue and black, not its buckles
        light = _inpaint(_luma01(img), s & ~plain)
        img = _ramp(img, mat['trousers'], s & (x < BOOT_TOP), light=light)
        new[i] = _boot(img, s & (x >= BOOT_TOP), light, x, y, z - zc, on, seed=31 + k)
    q, on = _points(m, ts, W_FOOT_TOP, (W_FOOT,))     # the foot: the boot's leather, the laces down the instep
    new[W_FOOT_TOP] = _foot(dec(W_FOOT_TOP), q[..., 0], q[..., 1], q[..., 2], on)
    new[W_SOLE] = P.shaded(dec(W_SOLE), (226, 224, 216), _luma01(dec(W_SOLE)), .4)
    glove = lambda img, where=None: _leather(img, P.solid(img) if where is None else where)
    new[W_PAD_L] = glove(dec(W_PAD_L))               # the elbow pads: the left's, and the right's where it is
    for i in (7, 8):
        img = new.get(i, dec(i))
        q, on = _points(m, ts, i, (W_FOREARM,))
        _, left = _points(m, ts, i, (W_FOREARM_L,))
        new[i] = glove(img, on & ~left & (q[..., 0] < ELBOW_X))
    new.update(glove_tiles(t2, ts))                  # the gloves (glove_uvs)
    return new


def tekken2_weights(new: dict) -> dict:
    """The palette weights: the boots' yellow laces and grey eyelets few texels, given colours of their own (else
    the median cut melts them into the leather: olive specks)."""
    out = {}
    for i in W_BOOTS + (W_FOOT_TOP,):
        c = new[i][..., :3].astype(int)
        lace = (c[..., 0] > 90) & (c[..., 2] < c[..., 0] * .6)
        eyelet = np.all(np.abs(c - EYELET) < 6, -1)
        out[i] = np.where(lace, LACE_WEIGHT, np.where(eyelet, 4, 1))
    return out


# the gloves (the user's wishes, 2026-12-11: both hands alike, Tekken 2's own glove art on the back of the hand only,
# six studs, the fingers plain black). P1's tiles are too coarse for it (the back of the hand ~14 x 18 texels): the
# hands' prims get new UVs instead, by their place on the hand (its bone space at rest: x from the wrist to the
# fingertips, y < 0 the back, z across; the left hand's y mirrored: the two meshes are each other's mirror so):
# - the back of the hand (a prim facing -y, its centre over the wrist and short of the fingers): on the right glove's
#   tile (W_GLOVE, 32 x 32), now the six studs of Tekken 2's glove (its texels GLOVE_ART, its first two rows of studs,
#   enlarged to the tile), laid flat over the whole back (GLOVE_X, GLOVE_Z: linear, nothing clamped, so whatever the
#   triangles, a point of the hand shows the art at its place);
# - the palm (a prim facing +y, as far): on the palm's tile (W_PALM, 24 x 24), leather with Tekken 2's palm lines;
# - the fingers (from GLOVE_KNUCKLES on: they bend), the sides and the cuffs: leather (W_GLOVE_REST, see below).
#   Tiles 1, 11 are then drawn by none.
GLOVE_CUFF_X, GLOVE_KNUCKLES = -12, 100                    # the hand: its centre's x between these
GLOVE_CENTRE = (50, -10, 0)                                # inside the hand (its prims' normals turned outward of it)
GLOVE_FACING = .5                                          # the back / the palm: the outward normal's y beyond this
GLOVE_ART = (slice(3, 19), slice(3, 27))                  # Tekken 2's glove: its six studs (rows, columns)
GLOVE_X, GLOVE_Z = (-10, 110), (-76, 76)                   # the back's span: the tile's rows over x, its columns over z
# the right hand's wrist ring (its points at x < 0, the forearm's end) lies turned a quarter round x against the left's
# mirror: turned back (WRIST_TWIST, y towards z) before the hand is placed, its big triangles from the wrist to the
# knuckles show the art as the left's do
WRIST_TWIST = -90
GLOVE_ROWS_ALL = ((W_HAND, 1), (W_HAND_L, -1), (W_FOREARM, 1))
# the rest of the glove (the user's wish, 2026-12-12: not plain black paint, leather): the fingers, the sides and the
# cuffs on P1's free tile W_GLOVE_REST, a dark leather grain (`leather_grain`), laid flat on each prim (LEATHER_SCALE
# texels a unit, along the hand and across it); the palm the same grain with Tekken 2's palm lines pressed in; the
# back's art fades into the same grain towards the knuckles and the sides, a dark stitched seam round it
W_GLOVE_REST = 4
LEATHER_SCALE = .22
GRAIN = (32, 29, 34)                                       # the leather's mean colour
ART_FADE = (6, 4)                                          # the back's art: rows (at the knuckles), columns (sides)
# the cuffs (the user's wish, 2026-12-12: the shiny white rim of the earlier glove back): on P1's free tile W_CUFF, its
# rows from the forearm's end of the cuff to the hand's (CUFF_X: the right's in the forearm's bone, the left's in its
# hand's), the forearm's CUFF_RIM of it shiny white, a dark line, then the leather
W_CUFF = 11
CUFF_X = {W_FOREARM: (197, 256), W_HAND_L: (-67, -8), W_HAND: (-67, -8)}
CUFF_RIM = .4
CUFF_WHITE = (236, 236, 232)


def leather_grain(h: int, w: int, seed: int = 7) -> np.ndarray:
    """Dark leather, h x w RGBA: fine pores, soft mottling and a few creases on near black (it tiles: wrapped)."""
    rng = np.random.default_rng(seed)
    def smooth(a, n):
        for _ in range(n):
            a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
        return (a - a.mean()) / (a.std() + 1e-9)
    pores = smooth(rng.standard_normal((h, w)), 1)
    mottle = smooth(rng.standard_normal((h, w)), 6)
    v = 1 + .3 * pores + .2 * mottle
    yy, xx = np.mgrid[:h, :w]
    for _ in range(max(3, h * w // 160)):                  # creases: a dark line, its upper edge caught by the light
        cy, cx, a = rng.uniform(0, h), rng.uniform(0, w), rng.uniform(-.5, .5)
        ln = rng.uniform(4, w / 2.5)
        dy = ((yy - cy - np.tan(a) * (xx - cx)) + h / 2) % h - h / 2
        along = np.exp(-(((xx - cx) + w / 2) % w - w / 2) ** 2 / ln ** 2)
        v -= .6 * along * np.exp(-dy ** 2 / .6)
        v += .45 * along * np.exp(-(dy + 1) ** 2 / .6)
    rgb = np.clip(np.array(GRAIN, float) * v[..., None], 6, 80)
    return np.dstack([rgb, np.full((h, w), 255.)]).astype(np.uint8)


def glove_tiles(t2: dict, ts) -> dict:
    """The glove's three tiles: Tekken 2's glove fading into leather (W_GLOVE), the palm (W_PALM), the leather for
    the rest (W_GLOVE_REST)."""
    from PIL import Image
    tg, tp, tr = ts[W_GLOVE], ts[W_PALM], ts[W_GLOVE_REST]
    g = np.asarray(Image.fromarray(np.ascontiguousarray(t2['glove'][GLOVE_ART])).resize(
        (tg.w, tg.h), Image.LANCZOS)).astype(float)
    base = leather_grain(tg.h, tg.w, 11).astype(float)
    r, c = np.arange(tg.h)[:, None], np.arange(tg.w)[None, :]
    keep = np.minimum(np.clip((tg.h - 1 - r) / ART_FADE[0], 0, 1),
                      np.clip(np.minimum(c, tg.w - 1 - c) / ART_FADE[1], 0, 1)) ** 1.5
    seam = (np.abs(keep - .5) < .18).astype(float)     # the seam: darker, a lighter stitch every other texel
    stitch = seam * ((r + c) % 3 == 0)
    a = keep[..., None]
    rgb = g[..., :3] * a + base[..., :3] * (1 - a)
    rgb *= (1 - .45 * seam)[..., None]
    rgb += (stitch * 22)[..., None]
    back = np.dstack([np.clip(rgb, 0, 255), np.full((tg.h, tg.w), 255.)]).astype(np.uint8)
    pl = np.asarray(Image.fromarray(t2['palm'][:16]).resize((tp.w, tp.h), Image.LANCZOS))
    lines = _luma01(pl)
    lines = (lines - np.median(lines)) / (lines.std() + 1e-6)
    palm = leather_grain(tp.h, tp.w, 13).astype(float)
    palm[..., :3] *= np.clip(1 + .18 * lines, .55, 1.5)[..., None]
    palm = np.clip(palm, 0, 255).astype(np.uint8)
    tc = ts[W_CUFF]
    cuff = leather_grain(tc.h, tc.w, 19).astype(float)
    t = (np.arange(tc.h) + .5) / tc.h
    rim = t < CUFF_RIM
    shine = 1 - .35 * ((t / CUFF_RIM - .45) / .55) ** 2               # bright in the rim's middle, greyer at its edges
    cuff[rim, :, :3] = (np.array(CUFF_WHITE, float) * shine[rim, None])[:, None, :]
    edge = (t >= CUFF_RIM) & (t < CUFF_RIM + 1.5 / tc.h)
    cuff[edge, :, :3] *= .45
    return {W_GLOVE: back, W_PALM: palm, W_GLOVE_REST: leather_grain(tr.h, tr.w, 17),
            W_CUFF: np.clip(cuff, 0, 255).astype(np.uint8)}


def glove_uvs(m: bytes, ts) -> bytes:
    """The hands' prims (and the right forearm's on the glove's tile: its cuff) on the glove's tiles, by place."""
    from . import model as G, graft as GR, surface as S
    import fmt as F
    L = S.slots(m, HEAD_ROW)
    tile_uv = lambda t, x, y: (GR.band_of(t)[0] * 4 + int(np.clip(round(x), 0, t.w - 1)),
                               GR.band_of(t)[1] + int(np.clip(round(y), 0, t.h - 1)))
    code = lambda t: (t.clut_xy[1] << 6) | (t.clut_xy[0] >> 4)
    back, palm, rest, cf = ts[W_GLOVE], ts[W_PALM], ts[W_GLOVE_REST], ts[W_CUFF]
    g = G.Graft(m)
    for r, f in GLOVE_ROWS_ALL:
        base = np.array(GR.rest(m)(r)[1], float)
        fams = F.parse_b(G.block(m, F.row(m, r)[1]))
        seen = {k: 0 for k in range(4)}
        out = []
        for k, mat, uv in F.parse_c_ps1(G.block(m, F.row(m, r)[2])):
            rec = fams[k][seen[k]]; seen[k] += 1
            if r == W_FOREARM and GR.find_tile(ts, mat, uv).index != W_GLOVE:
                out.append((k, mat, uv)); continue
            vs = F.prim_verts(k, rec)
            pts = np.array([np.array(L[r][s], float) - base for s in vs]) * (1, f, 1)
            if r == W_HAND:
                a = np.radians(WRIST_TWIST)
                wrist = pts[:, 0] < 0
                y, z = pts[wrist, 1].copy(), pts[wrist, 2].copy()
                pts[wrist, 1], pts[wrist, 2] = y * np.cos(a) - z * np.sin(a), y * np.sin(a) + z * np.cos(a)
            c = pts.mean(0)
            n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
            n = n / (np.linalg.norm(n) + 1e-9)
            if np.dot(n, c - GLOVE_CENTRE) < 0: n = -n
            on_hand = r != W_FOREARM and GLOVE_CUFF_X < c[0] < GLOVE_KNUCKLES
            if on_hand and n[1] < -GLOVE_FACING:
                out.append((k, code(back), [tile_uv(back, (z - GLOVE_Z[0]) / (GLOVE_Z[1] - GLOVE_Z[0]) * back.w,
                                                    (x - GLOVE_X[0]) / (GLOVE_X[1] - GLOVE_X[0]) * back.h)
                                            for x, _, z in pts]))
            elif on_hand and n[1] > GLOVE_FACING:
                out.append((k, code(palm), [tile_uv(palm, (z - GLOVE_Z[0]) / (GLOVE_Z[1] - GLOVE_Z[0]) * palm.w,
                                                    (x - GLOVE_X[0]) / (GLOVE_X[1] - GLOVE_X[0]) * palm.h)
                                            for x, _, z in pts]))
            elif r == W_FOREARM or c[0] < GLOVE_CUFF_X:  # the cuff: its rows by the place along the arm
                xa, xb = CUFF_X[r]
                vv = np.clip((pts[:, 0] - xa) / (xb - xa), 0, 1) * (cf.h - 1)
                uu = np.linspace(2, cf.w - 3, len(pts))
                out.append((k, code(cf), [tile_uv(cf, a, b) for a, b in zip(uu, vv)]))
            else:                                    # leather, flat on the prim: along x, across its other free axis
                ax = 1 if abs(n[1]) < abs(n[2]) else 2
                uu, vv = pts[:, ax] * LEATHER_SCALE, pts[:, 0] * LEATHER_SCALE
                fit = lambda a, n_: (a - a.min()) * min(1, (n_ - 1) / max(np.ptp(a), 1e-6)) + (
                    (a.min() * 7.3) % max(n_ - 1 - min(np.ptp(a), n_ - 1), 1e-6))
                out.append((k, code(rest), [tile_uv(rest, a, b) for a, b in zip(fit(uu, rest.w), fit(vv, rest.h))]))
        g.put(r, 2, GR.c_build(out))
    return g.build()[0]


def tekken2(ttt1: Path, t2_disc=None, say=print, t2: dict | None = None) -> dict[str, bytes]:
    """LEGACY 3's files: P1 as Tekken 1 / 2's King (Tekken 2's materials from the player's disc; `t2`: those
    TIMs given, as tekken2.king_tiles makes them). Gouraud as LEGACY 1."""
    from .pose import frames
    from . import smooth as SM, graft as GR
    if t2 is None:
        if not t2_disc: raise ValueError('needs the Tekken 2 disc (King\'s Tekken 2 materials)')
        from .tekken2 import king_tiles
        t2 = king_tiles(Path(t2_disc))
    rd = lambda e: (ttt1 / f'{P1}.{e}').read_bytes()
    m, data = rd('3dm'), rd('tim')
    ts = T.parse(data)
    if [t.rect for t in ts] != P1_LAYOUT:
        raise ValueError(f'{P1}.tim: not the layout this recipe knows (another TTT1 import?)')
    pose = frames(ttt1 / IDLE)[0]
    buf = bytearray(data)
    new = tekken2_tiles(m, data, t2, pose)
    T.encode(buf, ts, new, tekken2_weights(new))
    m = glove_uvs(m, ts)                             # the hands on the glove's tiles
    T.encode(buf, ts, P.user_paint('King-Legacy-3', ts, bytes(buf)))   # the user's touch-ups (2026-12-12: belt, boot rims, lightning)
    model, relocs = SM.gouraud(m, bytes(buf), (ttt1 / IDLE).read_bytes(), reuse=W_FULL_LISTS)
    faults = GR.engine_faults(model, upto=TAIL_ROWS[-1] + 1)
    if faults: raise ValueError(f"TEKKEN 2 breaks the engine's rules (stray triangles): {faults[:4]}")
    return {'3dm': model, 'relocs': relocs, 'tim': bytes(buf), 'acc': rd('acc')}


# (costume number, its recipe, what it is made of)
COSTUMES = [(1, suspenders, 'SUSPENDERS'), (2, tekken1_p3, 'TEKKEN 1 P3'), (3, tekken2, 'TEKKEN 2')]
