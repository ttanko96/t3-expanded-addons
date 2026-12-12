"""Law's Legacy costumes, on his TTT1 models (natives': Law-Native-TTT1-arcade-P4, and P3 for LEGACY 2 (below); the user's request,
2026-12-01, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, TEKKEN 2 ORANGE: his TTT1 P4 (white tank top, purple trousers, red sash) in the colours of his
Tekken 2 second costume (its textures on the player's T2 disc the guide: TEKKEN2.BNS): the tank top orange,
cut and folded as the white one is (the user's choice), a dark anti-aliased outline along its edge, a dark
shirt under it (the bare skin round the tank
on the torso, a deep V in front with a V neckline, short sleeves on the upper arms, the outline along their hem); the sash and its hanging tail black, the trousers orange,
the shoes black. The wristbands, the ankle bands, the socks, the soles, the head and the hands stay (red /
white already, as in Tekken 2).

With the disc the chest is Tekken 2's own: the T2 vest's front (its skin V, the black inset, the outline)
on the front tile's upper half, faded into the painted vest, its skin in Law's face's tone (the user's
choice); the back follows it along both seams. The orange takes the blotches of Law's T2 trousers' cloth.
Without the disc the chest painted (a deep V, a V neckline) and a seeded synthetic mottle (said). The sleeves are placed by where each texel sits on the upper arm
(tools/legacy/surface.py): its tiles are shared by the deltoid and the forearm.

The sash's tail (row 21) is drawn from tile 10, which the ankle and the wrist bands share (they stay red):
its prims move onto a patch of the front's sash band (their UVs and materials only: the mesh and the bones
stay). .3dm/.relocs made again, .face and .acc P4's.
"""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

from . import model as G, paint as P, tim as T, surface as S, positions as Q
from . import graft as GR
import fmt as F                                                  # noqa: E402 (graft put it on the path)

NAME = 'Law'
P4 = 'Law-Native-TTT1-arcade-P4'
# P4's tiles as the Expanded's converter lays them (VRAM place, words, rows): what the tile numbers below
# mean; another layout is not painted.
P4_LAYOUT = [(48, 64, 16, 44), (96, 52, 16, 44), (64, 48, 16, 44), (72, 0, 16, 44), (64, 96, 16, 32), (56, 48, 4, 16),
             (32, 0, 8, 64), (0, 0, 16, 64), (96, 0, 4, 32), (56, 112, 8, 8), (48, 112, 8, 16), (32, 64, 8, 64),
             (40, 0, 8, 64), (40, 64, 8, 64), (0, 64, 16, 64), (88, 0, 8, 28), (16, 0, 16, 64), (80, 96, 16, 32),
             (48, 0, 8, 64), (16, 64, 16, 64), (80, 48, 16, 44), (96, 32, 32, 20)]
FRONT, BACK = 14, 19                 # the torso's tiles (with the shoulders, the upper arms' tops, the neck)
UPPER_ARMS = (13, 18)
TROUSERS, SHOE, BANDS = (4, 7), 6, 10
TAIL_ROW = 21
TORSO_ROWS = (1, 2, 3, 11, 12, 15, 16, 20)

# Tekken 2's P2 (measured on its textures): vest orange L 44..66, C 69, h 63; trousers L 39..64, C 65, h 68;
# black L 0..23
VEST = dict(hue=63.0, chroma=69.0, lo=40.0, hi=72.0)
TROU = dict(hue=67.0, chroma=66.0, lo=34.0, hi=68.0)
BLACK_LO, BLACK_HI = 6.0, 26.0
SLEEVE_END = 140.0                   # along the upper arm's bone (shoulder ~-50 .. elbow ~290): the short sleeve
SS, EDGE_BLUR = 8, 1.4               # the borders: supersampling, their smoothing (texels)
ARMHOLE_GROW = 4                     # the straps widened into the armholes (texels; the user's choice: Tekken 2's)
V_TIP, V_UV_SLOPE = 32.0, .6         # the V cut into the front: its tip's texel row, its edge's texels across per row up
LINE, LINE_W = (4, 3, 5), 1.6        # the dark outline round the orange and along the sleeves' hem: colour, width (texels)
SKIN_TIP = 22.0                      # the shirt's V neckline (the skin inside it, parallel to the vest's V): its tip's row
T2_CHEST_ROWS, T2_FEATHER = 32, 6      # the T2 vest's front on the front tile: its rows down to here, faded into
                                     # the painted vest over the next ones (the user's choice: "ilyenre gondoltam")
FACE_TILES = (0, 1, 2, 3, 20)         # Law's faces: the chest's skin takes their tone
BACK_COLLAR = (25, 3.5)               # the back tile's neck: from this column, a dark collar this many rows deep
SEAM_DEPTH = 3                       # the shoulder seam: the texel rows by it where the front's and the back's straps agree
SASH_TOP = 52                        # the torso tiles' sash band: rows from here


# --- masks

def _lab(img): return P.lab(img[..., :3].astype(float))


def red(img):
    L = _lab(img); C = np.hypot(L[..., 1], L[..., 2]); h = np.degrees(np.arctan2(L[..., 2], L[..., 1]))
    return (C > 40) & (h > 8) & (h < 45) & P.solid(img)


def white(img):
    L = _lab(img)
    return (np.hypot(L[..., 1], L[..., 2]) < 24) & P.solid(img)


def grow(mask, n=1):
    im = Image.fromarray(mask.astype(np.uint8) * 255)
    for _ in range(n): im = im.filter(ImageFilter.MaxFilter(3))
    return np.asarray(im) > 0


def median(mask, n=1):
    im = Image.fromarray(mask.astype(np.uint8) * 255)
    for _ in range(n): im = im.filter(ImageFilter.MedianFilter(3))
    return np.asarray(im) > 0


def _erode(a, n):
    """n steps of erosion, square and plus alternating (an octagon)."""
    for k in range(n):
        b = a.copy()
        b[1:] &= a[:-1]; b[:-1] &= a[1:]; b[:, 1:] &= a[:, :-1]; b[:, :-1] &= a[:, 1:]
        if k % 2:
            b[1:, 1:] &= a[:-1, :-1]; b[:-1, :-1] &= a[1:, 1:]; b[1:, :-1] &= a[:-1, 1:]; b[:-1, 1:] &= a[1:, :-1]
        a = b
    return a


def aa_cover(mask, width, cut=None):
    """`mask` smoothed at SS x (less `cut`: a function of the texel coordinates y, x giving what to take away,
    exact): per texel the share inside it past the edge band and the share in the band `width` texels wide
    along its border (the rest is outside). The tile's own border is no edge."""
    h, w = mask.shape
    pad = 2
    m = np.pad(mask, pad, mode='edge').astype(np.uint8) * 255
    big = Image.fromarray(m).resize(((w + 2 * pad) * SS, (h + 2 * pad) * SS), Image.BILINEAR)
    big = np.asarray(big.filter(ImageFilter.GaussianBlur(SS * EDGE_BLUR))) >= 128
    if cut is not None:
        y, x = (np.indices(big.shape) + .5) / SS - pad
        big = big & ~cut(y, x)
    inner = _erode(big, int(round(width * SS)))
    share = lambda x: x.reshape(h + 2 * pad, SS, w + 2 * pad, SS).mean((1, 3))[pad:-pad, pad:-pad]
    return share(inner), share(big & ~inner)


def v_dist(y, x, w, tip, slope):
    """Signed distance (texels) into a V on the front tile (its right border the body's middle, mirrored):
    its tip at row `tip` there, its edge `slope` texels across per row up; > 0 inside."""
    return (x - slope * y - (w - tip * slope)) / math.hypot(1, slope)


def v_cover(shape, tip, slope, width):
    """Per texel, exactly at SS x SS: the share inside the V and in the band `width` wide round it."""
    h, w = shape
    y, x = (np.indices((h * SS, w * SS)) + .5) / SS
    d = v_dist(y, x, w, tip, slope)
    share = lambda m: m.reshape(h, SS, w, SS).mean((1, 3))
    return share(d > 0), share((d <= 0) & (d > -width))


def seams(m: bytes, tiles) -> dict:
    """The front and the back tiles' shared borders, as the mesh's shared corners pair them: 'top' (the
    shoulders' top: the tiles' top rows, (front column, back column) and rows) and 'side' (under the arms:
    the tiles' left columns, (front row, back row)); each a list of ((front u, v), (back u, v)) along it."""
    from collections import defaultdict
    at = defaultdict(set)
    for r in range(1, 23):
        for vs, mat, uv in S.prims(m, r):
            try: t = GR.find_tile(tiles, mat, uv)
            except ValueError: continue
            if t.index not in (FRONT, BACK): continue
            ox, oy = GR.band_of(t)
            n = 2 if t.bpp == 8 else 4
            for slot, (u, v) in zip(vs, uv): at[(r, slot)].add((t.index, u - ox * n, v - oy))
    pairs = set()
    for a in at.values():
        for i, fu, fv in a:
            for j, bu, bv in a:
                if i == FRONT and j == BACK: pairs.add(((fu, fv), (bu, bv)))
    top = sorted(q for q in pairs if q[0][1] < 4 and q[1][1] < 4)
    side = sorted((q for q in pairs if q[0][0] == 0 and q[1][0] == 0), key=lambda q: q[0][1])
    return {'top': top, 'side': side}


def seam_follow(front: np.ndarray, back: np.ndarray, seam: list, inward) -> None:
    """The back's vest along a seam as the front's (fixed): walking the seam's pairs, the back's SEAM_DEPTH
    texels in (`inward`: (dy, dx)) orange where any of the front's are (`front`: its orange and its skin; a
    thin outline crossing the seam is no black on the back)."""
    for (f0, b0), (f1, b1) in zip(seam, seam[1:]):
        steps = int(max(abs(f1[0] - f0[0]), abs(f1[1] - f0[1]), abs(b1[0] - b0[0]), abs(b1[1] - b0[1])) * 4) + 1
        for k in range(steps + 1):
            a = k / steps
            fx, fy = f0[0] + (f1[0] - f0[0]) * a, f0[1] + (f1[1] - f0[1]) * a
            bx, by = b0[0] + (b1[0] - b0[0]) * a, b0[1] + (b1[1] - b0[1]) * a
            fs = [(int(fy + inward[0] * d), int(fx + inward[1] * d)) for d in range(SEAM_DEPTH)]
            on = any(front[y, x] for y, x in fs if 0 <= y < front.shape[0] and 0 <= x < front.shape[1])
            for d in range(SEAM_DEPTH):
                byy, bxx = int(by + inward[0] * d), int(bx + inward[1] * d)
                if 0 <= byy < back.shape[0] and 0 <= bxx < back.shape[1]:
                    back[byy, bxx] = on


def straighten(vest: np.ndarray, img: np.ndarray, rows: int = 9) -> None:
    """The back's armhole edge below the shoulder seam one straight line: the strap's left edge from where
    the seam set it (row 0) to where the tank's own is (`rows` down), no step where the seam's rows end."""
    drawn = P.solid(img)
    cols = [np.nonzero(vest[y] & (np.arange(vest.shape[1]) > 4))[0] for y in range(rows + 1)]
    if not len(cols[0]) or not len(cols[rows]): return
    e0, e1 = cols[0][0], cols[rows][0]
    for y in range(1, rows):
        if not len(cols[y]): continue
        t = int(round(e0 + (e1 - e0) * y / rows))
        right = cols[y][0]
        vest[y, min(t, right):max(t, right)] = t < right
        vest[y] &= drawn[y]


def t2_chest(painted: np.ndarray, src: np.ndarray, t2: np.ndarray, face) -> np.ndarray:
    """The front tile with the T2 vest's front on its chest: the T2 texture's left half (the body's middle
    its right border, as the tile's) texel for texel down to T2_CHEST_ROWS, faded into the painted vest over
    T2_FEATHER rows; its skin (the V under the neck) in Law's face's tone; the tile's transparency kept."""
    h, w = painted.shape[:2]
    top = t2[:h, :w].copy()
    skin = P.skin_mask(top) & (np.arange(h)[:, None] < T2_CHEST_ROWS)
    top = P.transfer(top, skin, P.lab_stats(top[skin]), face, keep=.8) if skin.any() else top
    wt = np.clip((T2_CHEST_ROWS + T2_FEATHER - np.arange(h) - .5) / T2_FEATHER, 0, 1)[:, None]
    out = painted.copy()
    m = P.solid(src)
    mix = top[..., :3].astype(float) * wt[..., None] + painted[..., :3].astype(float) * (1 - wt[..., None])
    out[m, :3] = np.clip(np.round(mix[m]), 0, 255).astype(np.uint8)
    return out


def is_orange(img) -> np.ndarray:
    L = _lab(img)
    h = np.degrees(np.arctan2(L[..., 2], L[..., 1]))
    return (np.hypot(L[..., 1], L[..., 2]) > 35) & (h > 45) & (h < 85) & P.solid(img)


def seam_agree(front: np.ndarray, back: np.ndarray, pairs) -> None:
    """The vest's straps meet on the shoulders' top: along the seam, a column orange on either side is
    orange on both (SEAM_DEPTH rows down from the tiles' tops)."""
    if len(pairs) < 2: return
    fs, bs = zip(*pairs)
    for f in range(int(min(fs)), int(max(fs)) + 1):
        b = int(round(np.interp(f, fs, bs)))
        if not (0 <= f < front.shape[1] and 0 <= b < back.shape[1]): continue
        if front[:SEAM_DEPTH, f].any() or back[:SEAM_DEPTH, b].any():
            front[:SEAM_DEPTH, f] = True
            back[:SEAM_DEPTH, b] = True


def blend(out, where, layers):
    """out[where] = the colour layers (h, w, 3) weighted by their shares (h, w)."""
    acc = np.zeros(out.shape[:2] + (3,))
    for col, wt in layers: acc += np.asarray(col, float) * wt[..., None]
    out[where, :3] = np.clip(np.round(acc[where]), 0, 255).astype(np.uint8)
    return out


# --- the cloths

def blotches(src: np.ndarray | None, shape, rng) -> np.ndarray:
    """-1..1: the T2 cloth's blotches (its lightness minus its blur), tiled; without it, seeded noise."""
    h, w = shape
    if src is None:
        n = rng.standard_normal((h // 3 + 2, w // 3 + 2)).astype(np.float32)
        a = np.asarray(Image.fromarray(n, 'F').resize(((w // 3 + 2) * 3, (h // 3 + 2) * 3), Image.BICUBIC))[:h, :w]
        return a / (np.abs(a).max() + 1e-6)
    L = _lab(src)[..., 0]
    k = 5
    pad = np.pad(L, k, mode='wrap')
    blur = sum(pad[k + dy:k + dy + L.shape[0], k + dx:k + dx + L.shape[1]]
               for dy in range(-k, k + 1) for dx in range(-k, k + 1)) / (2 * k + 1) ** 2
    hp = L - blur
    return np.tile(hp, (h // hp.shape[0] + 1, w // hp.shape[1] + 1))[:h, :w] / (np.abs(hp).max() + 1e-6)


def orange(img, where, blot, hue, chroma, lo, hi, amp=5.0, soften=.6):
    """Orange cloth lit by the texels' own (softened) light, stretched to lo..hi, the blotches on it."""
    out = img.copy()
    m = where & P.solid(img)
    if not m.any(): return out
    L = P.blurred(img, soften)
    a, b = np.percentile(L[m], [3, 97])
    Ln = lo + np.clip((L - a) / max(b - a, 1e-3), 0, 1) * (hi - lo) + blot * amp
    hh = math.radians(hue)
    lab = np.stack([Ln, np.full_like(Ln, chroma * math.cos(hh)), np.full_like(Ln, chroma * math.sin(hh))], -1)
    out[m, :3] = np.clip(P.rgb(lab[m]), 0, 255).astype(np.uint8)
    return out


def black(img, where, lo=BLACK_LO, hi=BLACK_HI, absolute=False):
    """Black cloth lit by the texels' own light: normalized per call, or `absolute` (one scale on every tile:
    the sleeve's pieces on four tiles alike)."""
    out = img.copy()
    m = where & P.solid(img)
    if not m.any(): return out
    L = P.blurred(img, .7) if absolute else P.luma(img)
    a, b = (.30, .80) if absolute else np.percentile(L[m], [3, 97])
    Ln = lo + np.clip((L - a) / max(b - a, 1e-3), 0, 1) * (hi - lo)
    lab = np.stack([Ln, np.zeros_like(Ln), np.full_like(Ln, -1.5)], -1)
    out[m, :3] = np.clip(P.rgb(lab[m]), 0, 255).astype(np.uint8)
    return out


def vest_mask(img, rows, back: bool = False) -> np.ndarray:
    """A torso tile's vest: the white tank top's texels, the straps widened into the armholes; behind, up to
    the neck (Tekken 2's back: no shirt showing there). `rows`: each texel's drawing row
    (surface.texel_points), for the armholes and the neck."""
    sash = grow(red(img)) & (np.arange(img.shape[0])[:, None] >= SASH_TOP)
    drawn = P.solid(img) & ~sash
    vest = median(white(img) & drawn, 1) & drawn
    armhole = drawn & np.isin(rows, (11, 12, 15, 16))           # the shoulders' and the deltoids' texels
    vest |= grow(vest, ARMHOLE_GROW) & armhole                  # the straps wider there: a smaller armhole
    if back:
        neck = drawn & (rows == 20)
        vest |= (neck | grow(neck, 1) & (rows == 0)) & drawn
    return vest


def top(img, blot, front: bool, vest) -> np.ndarray:
    """A torso tile: the white tank top an orange one, cut as it is (the user's choice, 2026-12-01: "as the
    white one is painted"), its own cloth folds the light; the bare skin round it (the scoop, the armholes,
    the shoulders) a dark shirt under it; in front Tekken 2's deep V cut into the vest (the shirt's black)
    and the shirt's V neckline inside it (the chest's skin); the sash black. The straight edges exact, the
    tank's anti-aliased (its mask smoothed), a dark outline along the orange and the neckline."""
    h, w = img.shape[:2]
    sash = grow(red(img)) & (np.arange(h)[:, None] >= SASH_TOP)
    drawn = P.solid(img) & ~sash
    vest = vest & drawn
    cut = None
    if front:
        cut = lambda y, x: v_dist(y, x, w, V_TIP, V_UV_SLOPE) > 0
        yy, xx = np.indices((h, w)) + .5
        vest &= ~cut(yy, xx)
    shirt = drawn & ~vest
    near_belt = grow(sash, 3)
    lit = orange(img, vest | grow(vest, 2) & drawn, blot, **VEST)[..., :3].astype(float)
    dark = black(img, drawn, absolute=True)[..., :3].astype(float)
    out = orange(img, vest, blot, **VEST)
    out = black(out, shirt, absolute=True)
    out = black(out, sash, 4, 30)
    # the vest's border: orange inside, the dark outline along it, the shirt outside, each texel blended by its
    # shares; not by the belt (black already)
    inn, band = aa_cover(vest | near_belt & ~shirt, LINE_W, cut)
    zone = drawn & grow(vest, 2) & ~near_belt
    line = np.broadcast_to(np.array(LINE, float), lit.shape)
    out = blend(out, zone, [(lit, inn), (line, band), (dark, np.clip(1 - inn - band, 0, 1))])
    if not front:                # behind: the shirt's collar round the neck, a dark band along the tile's top
        cw = np.clip(BACK_COLLAR[1] - np.arange(h) , 0, 1)[:, None] * (np.arange(w) >= BACK_COLLAR[0])[None, :]
        zone3 = drawn & (cw > 0)
        out = blend(out, zone3, [(line, cw), (out[..., :3].astype(float), 1 - cw)])
    if front:                    # the shirt's V neckline: the skin inside, its dark edge, the shirt outside
        skin_in, skin_ring = v_cover((h, w), SKIN_TIP, V_UV_SLOPE, LINE_W)
        zone2 = shirt & (skin_in + skin_ring > 0)
        cloth = out[..., :3].astype(float)
        out = blend(out, zone2, [(img[..., :3].astype(float), skin_in), (line, skin_ring),
                                 (cloth, np.clip(1 - skin_in - skin_ring, 0, 1))])
    return out


def sleeve(img, pts) -> np.ndarray:
    """An upper arm's tile: its top (the deltoid's rows, to SLEEVE_END along the bone) black."""
    s = np.isin(pts[..., 3], (12, 16)) & (pts[..., 0] < SLEEVE_END)
    s |= grow(s, 2) & (pts[..., 3] == 0)
    out = black(img, s, absolute=True)
    # the dark outline along the hem (inside the sleeve, by the bare arm; not at the tile's border)
    _, band = aa_cover(s, LINE_W)
    zone = s & grow(P.solid(img) & ~s, 2)
    line = np.broadcast_to(np.array(LINE, float), out.shape[:2] + (3,))
    return blend(out, zone, [(out[..., :3].astype(float), 1 - band), (line, band)])


def trousers(img, blot) -> np.ndarray:
    tail = grow(red(img))                                       # the sash's tail painted on them: black
    out = orange(img, ~tail, blot, **TROU)
    return black(out, tail, 4, 30)


def tekken2_orange_tiles(data: bytes, m: bytes, cloth: list | None, t2_front=None) -> dict[int, np.ndarray]:
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P4_LAYOUT:
        raise ValueError(f'{P4}.tim: not the layout this recipe knows (another TTT1 import?)')
    rng = np.random.default_rng(11)                             # the same paint every time
    vests = {}
    for k in (FRONT, BACK):
        rows = S.texel_points(m, tiles, tiles[k], TORSO_ROWS, upto=20)[..., 3].astype(int)
        vests[k] = vest_mask(T.decode(data, tiles[k]), rows, k == BACK)
    front_src = T.decode(data, tiles[FRONT])
    chest = None
    if t2_front is not None:                                    # the T2 vest's front on the chest; the back follows
        face = P.lab_stats(np.concatenate([T.decode(data, tiles[k])[P.skin_mask(T.decode(data, tiles[k]))]
                                           for k in FACE_TILES]))
        painted = top(front_src, blotches(cloth and cloth[0], front_src.shape[:2], np.random.default_rng(11)),
                      True, vests[FRONT])
        chest = t2_chest(painted, front_src, t2_front, face)
        sm = seams(m, tiles)
        fo = is_orange(chest) | P.skin_mask(chest)              # the front's skin: the neck, orange behind
        seam_follow(fo, vests[BACK], sm['top'], (1, 0))
        seam_follow(fo, vests[BACK], sm['side'], (0, 1))
        straighten(vests[BACK], T.decode(data, tiles[BACK]))
    else:
        sm = seams(m, tiles)
        seam_agree(vests[FRONT], vests[BACK], [(f[0], b[0]) for f, b in sm['top']])
    new = {}
    for t in tiles:
        img = T.decode(data, t)
        shape = img.shape[:2]
        if t.index == FRONT and chest is not None:
            new[t.index] = chest
        elif t.index in (FRONT, BACK):
            new[t.index] = top(img, blotches(cloth and cloth[0], shape, rng), t.index == FRONT, vests[t.index])
        elif t.index in UPPER_ARMS:
            new[t.index] = sleeve(img, S.texel_points(m, tiles, t, (12, 16), upto=20))
        elif t.index in TROUSERS:
            new[t.index] = trousers(img, blotches(cloth and cloth[1], shape, rng))
        elif t.index == SHOE:
            new[t.index] = black(img, np.ones(shape, bool), 4, 26)
    return new


# --- the sash's tail off the bands' tile

def _patch(m, tiles, ti, rect):
    t = tiles[ti]
    ox, oy = GR.band_of(t)
    mat = next(mt for r in range(1, 23) for _, mt, uv in S.prims(m, r) if GR.find_tile(tiles, mt, uv) is t)
    n = 2 if t.bpp == 8 else 4
    x0, y0, x1, y1 = rect
    return mat, (ox * n + x0, oy + y0, ox * n + x1, oy + y1)


def _mover(tiles, src, dst):
    mat_new, (X0, Y0, X1, Y1) = dst

    def fn(mat, uv):
        if GR.find_tile(tiles, mat, uv).index not in src:
            return mat, uv
        us, vs = [u for u, v in uv], [v for u, v in uv]
        bu, bv = max(max(us) - min(us), 1), max(max(vs) - min(vs), 1)
        return mat_new, [(round(X0 + (u - min(us)) / bu * (X1 - X0)), round(Y0 + (v - min(vs)) / bv * (Y1 - Y0)))
                         for u, v in uv]
    return fn


def tail_moved(m: bytes, data: bytes) -> tuple[bytes, bytes]:
    """The model with the sash's tail (row 21) off tile 10, on the front's sash band: (.3dm, .relocs)."""
    tiles = T.parse(data)
    band = red(T.decode(data, tiles[FRONT]))
    band[:SASH_TOP] = False
    ys = np.nonzero(band)[0]
    if not len(ys):
        raise ValueError(f'{P4}.tim: no sash on the front\'s tile')
    patch = _patch(m, tiles, FRONT, (4, int(ys.min()) + 1, 14, int(ys.max()) - 1))
    g = G.Graft(m)
    g.put(TAIL_ROW, 2, GR.c_rebuild(G.block(m, F.row(m, TAIL_ROW)[2]), _mover(tiles, {BANDS}, patch)))
    return g.build()


def tekken2_orange(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder (and the T2 disc's cloth); over the paint the
    user's touch-ups in the TMST Editor (2026-12-04: the shoulders' tops, the back's neck, the hair's tips; made on this
    recipe's paint with the T2 disc, the paint pack's Law-Legacy-1)."""
    cloth = t2_front = None
    if t2_disc:
        from .tekken2 import law_cloth, law_front
        try:
            cloth = law_cloth(Path(t2_disc))
            t2_front = law_front(Path(t2_disc))
        except (OSError, ValueError) as error:
            say(f'Legacy costumes: Law\'s Tekken 2 textures not read ({error}): his chest painted, a made-up mottle')
    else:
        say('Legacy costumes: no Tekken 2 disc: Law\'s chest painted, his orange with a made-up mottle')
    data = bytearray((ttt1 / f'{P4}.tim').read_bytes())
    m0 = (ttt1 / f'{P4}.3dm').read_bytes()
    new = tekken2_orange_tiles(bytes(data), m0, cloth, t2_front)
    m, relocs = tail_moved(m0, bytes(data))
    tiles = T.parse(bytes(data))
    T.encode(data, tiles, new)
    T.encode(data, tiles, P.user_paint('Law-Legacy-1', tiles, bytes(data)))   # the user's touch-ups (2026-12-04)
    files = {'tim': bytes(data), '3dm': m, 'relocs': relocs}
    for ext in ('face', 'acc'):
        f = ttt1 / f'{P4}.{ext}'
        if f.is_file():
            files[ext] = f.read_bytes()
    return files



# --- LEGACY 2: the black jacket over yellow (the user's request and reference, 2026-12-01)

"""LEGACY 2, on his TTT1 P3 (the white Chinese jacket, dark blue trousers; docs/handoffs/handoff_legacy_costumes.md, Law
LEGACY 2), as the user painted it (2026-12-04): the jacket navy (the yoke, the sleeves, the collar) over yellow, across
it a yellow stripe and a navy band under it, black lines along their edges (behind level, in front rising to the side:
STRIPE), the yellow belly down to the bottom, the jacket's tails shortened, their bottom level all round (no new
vertex: their own vertices pulled up, short_tails), a zipper down the middle; the cuffs lavender grey; the collar P3's own stand
collar, navy, its edges black; the trousers yellow, a navy cuff at their foot, the bare ankle under it (in Law's face's tone),
white socks, white laced sneakers. Painted by place on the idle pose (surface.texel_points, the chest's frame: x up,
y front, z side); the light the white cloth's own folds (the dragon on the back and the buttons filled first)."""

P3 = 'Law-Native-TTT1-arcade-P3'
# P3's tiles as the Expanded's converter lays them (VRAM place, words, rows)
P3_LAYOUT = [(32, 84, 16, 44), (64, 0, 16, 44), (72, 48, 16, 44), (80, 0, 16, 44), (120, 0, 8, 64), (56, 100, 4, 16),
             (72, 92, 16, 32), (104, 0, 16, 64), (48, 100, 8, 16), (16, 96, 8, 8), (96, 28, 8, 16), (64, 44, 8, 64),
             (24, 96, 8, 8), (88, 92, 16, 32), (0, 96, 16, 32), (48, 84, 16, 16), (32, 20, 16, 64), (48, 20, 16, 64),
             (0, 32, 16, 64), (0, 0, 32, 32), (16, 32, 16, 64), (88, 48, 16, 44), (104, 64, 16, 64), (32, 0, 32, 20),
             (120, 64, 8, 64), (96, 0, 8, 28)]
J_TORSO = {16: (3, 11, 15), 17: (1, 3, 11), 20: (1, 3, 15)}      # the chest's front (both halves), the back's halves
J_TAILS = {11: (5, 8), 19: (3, 5, 8)}                            # the jacket's tails, in front and behind
J_FRONT, J_SLEEVES, J_COLLAR, J_CUFFS = 16, 18, 12, 15
J_TROUSERS, J_TROUSER_CUFFS, J_SOCKS, J_SHOE, J_SOLES = (4, 7), 10, 5, 6, (8, 9)
J_FACE_TILES = (0, 1, 2, 3, 21)

# the chest's frame (row 1 on the idle pose's first frame); th: 0 the front's middle, 90 the side, 180 behind.
# Measured on the user's painting (2026-12-04, the jacket unwrapped round the chest).
STRIPE_TH, STRIPE_X = (0.0, 60.0, 90.0, 180.0), (150.0, 232.0, 207.0, 207.0)   # the stripe's top edge by th
STRIPE_W, BAND_W, J_LINE_W = 22.0, 55.0, 4.0   # the yellow stripe, the navy band under it, the black lines
J_SS = 6                              # the bands' edges: samples a texel across (smoothed, not stair-stepped)
J_LINE_MIN, J_EDGE_WEIGHT = 1.5, 3    # a black line at least this many texels wide; the palette's weight of a mixed texel
J_LINE_MAX = 8.0                      # ... but never wider than this (the navy band beside it is BAND_W)
J_NECK_X = 400.0                      # the zipper's top
ZIP_COLS, ZIP_PITCH = 4, 16.0         # the zipper: the front tile's last columns (the jacket's middle), its teeth's pitch
YELLOW = (86.0, 72.0)                 # hue, chroma (Lab)
NAVY = (4.6, -10.2)                   # a, b (Lab)
J_NAVY = (11.0, 12.0)                 # L from, span (by the cloth's light)
J_LINE = 4.0                          # the black lines' L
J_YELLOW = (50.0, 34.0)
J_WEIGHT = 12                         # the palette's weight of the zipper's teeth
COLLAR_EDGE = .25                     # the collar's tile: its texels darker than this (its edges) black
COLLAR_ROW, COLLAR_ZIP = 20, 6.0      # the neck row (the collar's); the zipper up it: half-width at the front's middle
CUFF_LAB = (40.0, 44.0, 2.0, -4.0)    # the sleeves' cuffs: L from, span, a, b (lavender grey)
TROUSER_HEM = (7, 55)                 # the trousers' tile with their foot, its row of the black line (the navy cuff below)
# the shoe's tile (32 rows of 64 texels), as the user drew it (2026-12-04): masks of 64 bits a row (left to right) from a row
SHOE_EYELETS = (10, '000222220000000000000000000000000000000000000000000000000000000000000000000000000000000000000000'
                   '00000000000000000000000000000000000000000000000000000000000000000002222200000000')
SHOE_LACES = (11, '00022222c000000000026664000000000001555400000000000111110000000000008888800000000001111000000000'
                 '00015554c0000000000266640000000000022222000000000000000110000000')
SHOE_STITCHES = (3, '20402000a2888aa800000000000000000000000000080000000000000000000000000000000000000000000000000000'
                   '000000000000000000011111000000000000000000000000000000000000000000000000000000000000000000000000'
                   '000400002000000000000000100000000000000008000000000000000600000000000000000000000001111000000000'
                   '000000000000000000000000000000000000000000000000000000000000000000800000000000000040000000100000'
                   '000000000050000000028208a8aaaa28')
TAIL_ROWS = (3, 5, 8)                 # the rows drawing the jacket's tails (the hips, the thighs)
TAIL_KEEP = .5                        # the tails shortened along the legs: this share of their length kept
TAIL_PASSES = 4                       # the pulls (a welded vertex's slot follows it part way)


def lab_fill(img, where, L, a=0.0, b=0.0):
    out = img.copy()
    m = where & P.solid(img)
    L = np.broadcast_to(np.asarray(L, float), m.shape)
    lab = np.stack([L, np.full_like(L, a), np.full_like(L, b)], -1)
    out[m, :3] = np.clip(P.rgb(lab[m]), 0, 255).astype(np.uint8)
    return out


def stretched(light, mask):
    a, b = np.percentile(light[mask], [3, 97])
    return np.clip((light - a) / max(b - a, 1e-3), 0, 1)


def yellow_ab():
    h = math.radians(YELLOW[0])
    return YELLOW[1] * math.cos(h), YELLOW[1] * math.sin(h)


def clean(img):
    """The white cloth without the dragon and the buttons: the coloured or dark texels filled from round them."""
    L = P.lab(img[..., :3].astype(float))
    bad = ((np.hypot(L[..., 1], L[..., 2]) > 14) | (L[..., 0] < 72)) & P.solid(img)
    return P.fill(img, bad)


def navy_fill(img, where, lt):
    return lab_fill(img, where, J_NAVY[0] + lt * J_NAVY[1], *NAVY)


def jacket(img, pts, lt, zipper=False, jac=None):
    """A torso or tails tile, from the top: the navy yoke, a black line, the yellow stripe, a black line, the navy band,
    a black line, the yellow belly down to the bottom; on the front's tile the zipper (its last columns: the mirror's
    seam, the jacket's middle, from the neck to the bottom). The edges smoothed: each texel's share of every band,
    sampled J_SS x J_SS across it on its triangle (`jac`: texel_points' d(x, y, z) / d(u, v)), its colour the bands'
    mixed by their shares (a texel half on the line half black). Returns the tile and its palette weights."""
    drawn = P.solid(img)
    h, w = img.shape[:2]
    o = (np.arange(J_SS) + .5) / J_SS - .5
    du, dv = (a.ravel() for a in np.meshgrid(o, o))
    if jac is None: jac = np.zeros((h, w, 3, 2))
    q = pts[..., None, :3] + jac[..., 0][..., None, :] * du[:, None] + jac[..., 1][..., None, :] * dv[:, None]
    x, y, z = q[..., 0], q[..., 1], q[..., 2]                  # (h, w, samples)
    th = np.degrees(np.arctan2(np.abs(z), y))
    top = np.interp(th, STRIPE_TH, STRIPE_X)                    # the stripe's top edge
    s1 = top - J_LINE_W                                         # the stripe's bottom edge, the band's, the belly's top
    s2 = s1 - STRIPE_W
    s3 = s2 - J_LINE_W - BAND_W
    # a line never thinner than a texel's height (x) on the body (else only grey shares of it)
    wide = np.clip(J_LINE_MIN * (np.abs(jac[..., 0, 0]) + np.abs(jac[..., 0, 1])), J_LINE_W, J_LINE_MAX)
    grow = (wide - J_LINE_W)[..., None]                        # widened into the navy beside it: the yellow keeps its width
    lines = (((x >= s1) & (x < top + grow)) | ((x >= s2 - J_LINE_W - grow) & (x < s2))
             | ((x >= s3 - J_LINE_W) & (x < s3 + grow)))
    navy = (((x >= top) | ((x < s2 - J_LINE_W) & (x >= s3))) & ~lines).mean(-1)
    line = lines.mean(-1)
    yellow = 1 - navy - line
    ya, yb = yellow_ab()
    L = (yellow * (J_YELLOW[0] + lt * J_YELLOW[1]) + navy * (J_NAVY[0] + lt * J_NAVY[1]) + line * J_LINE)
    out = img.copy()
    lab = np.stack([L, yellow * ya + navy * NAVY[0], yellow * yb + navy * NAVY[1]], -1)
    out[drawn, :3] = np.clip(P.rgb(lab[drawn]), 0, 255).astype(np.uint8)
    cols = np.arange(w)[None, :] + np.zeros((h, w), int)
    x0 = pts[..., 0]
    zipper = drawn & (cols >= w - ZIP_COLS) & (x0 < J_NECK_X) if zipper else np.zeros_like(drawn)
    teeth = zipper & (np.abs(cols - (w - 2.5)) < 1) & ((x0 % ZIP_PITCH) < ZIP_PITCH / 2)   # its middle two
    out = lab_fill(out, zipper, 8 + lt * 6, *NAVY)
    out = lab_fill(out, teeth, 82 + lt * 10, 0, -1)
    edge = drawn & (np.maximum(np.maximum(navy, line), yellow) < .9)       # the mixed texels: their shades in the palette
    return out, np.where(teeth, J_WEIGHT, np.where(zipper | (drawn & (line > .5)), 4, np.where(edge, J_EDGE_WEIGHT, 1)))


def mask(spec, shape) -> np.ndarray:
    """A (first row, hex) mask of 64-bit rows on a tile of `shape`."""
    row, hexes = spec
    out = np.zeros(shape, bool)
    for k in range(len(hexes) // 16):
        bits = int(hexes[k * 16:(k + 1) * 16], 16)
        out[row + k, :64] = [(bits >> (63 - c)) & 1 for c in range(64)]
    return out


def sneaker(img):
    """The shoe white, as the user drew it: dotted stitches along it, the laces' crosses on the instep, their eyelets
    dark. Returns the tile and its palette weights."""
    d = P.solid(img)
    lt = stretched(P.blurred(img, .6), d)
    eyelets, laces, stitches = (mask(m, img.shape[:2]) & d for m in (SHOE_EYELETS, SHOE_LACES, SHOE_STITCHES))
    out = lab_fill(img, d, 84 + lt * 12, 0, -1)
    out = lab_fill(out, stitches, 74, 0, -2)
    out = lab_fill(out, laces, 52, 0, -3)
    out = lab_fill(out, eyelets, 22, 0, -2)
    return out, np.where(eyelets | laces, 8, np.where(stitches, 4, 1))


def black_jacket_tiles(data: bytes, m: bytes, pose) -> tuple[dict, dict]:
    """LEGACY 2's painted tiles (index -> RGBA) and their palette weights, from P3's .tim and .3dm."""
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P3_LAYOUT:
        raise ValueError(f'{P3}.tim: not the layout this recipe knows (another TTT1 import?)')
    dec = lambda k: T.decode(data, tiles[k])
    white = np.concatenate([P.blurred(clean(dec(k)), .6)[P.solid(dec(k))] for k in (J_FRONT, J_SLEEVES)])
    wa, wb = np.percentile(white, [3, 97])
    light = lambda img: np.clip((P.blurred(img, .6) - wa) / max(wb - wa, 1e-3), 0, 1)
    ya, yb = yellow_ab()
    new, weights = {}, {}
    for k, rows in {**J_TORSO, **J_TAILS}.items():
        img = clean(dec(k))
        pts, jac = S.texel_points(m, tiles, tiles[k], rows, upto=20, pose=pose, grads=True)
        new[k], weights[k] = jacket(img, pts, light(img), k == J_FRONT, jac)
    img = clean(dec(J_SLEEVES))
    new[J_SLEEVES] = navy_fill(img, P.solid(img), light(img))
    img = dec(J_COLLAR)                                         # the stand collar: navy, its dark edges black, the zipper up it
    d = P.solid(img)
    new[J_COLLAR] = navy_fill(img, d, stretched(P.luma(img), d))
    new[J_COLLAR] = lab_fill(new[J_COLLAR], d & (P.luma(img) < COLLAR_EDGE), J_LINE, 0, 0)
    pts = S.texel_points(m, tiles, tiles[J_COLLAR], (COLLAR_ROW,), upto=20, pose=pose)
    zip_ = d & (pts[..., 3] > 0) & (pts[..., 1] > 0) & (np.abs(pts[..., 2]) < COLLAR_ZIP)
    rows = np.arange(img.shape[0])[:, None] + np.zeros(img.shape[:2], int)
    new[J_COLLAR] = lab_fill(new[J_COLLAR], zip_, 8, *NAVY)
    new[J_COLLAR] = lab_fill(new[J_COLLAR], zip_ & (rows % 2 == 1), 86, 0, -1)
    weights[J_COLLAR] = np.where(zip_, J_WEIGHT, 1)
    img = dec(J_CUFFS)
    L0, span, ca, cb = CUFF_LAB
    new[J_CUFFS] = lab_fill(img, P.solid(img), L0 + stretched(P.blurred(img, 1.2), P.solid(img)) * span, ca, cb)
    for k in J_TROUSERS:
        img = dec(k)
        lt = stretched(P.blurred(img, .6), P.solid(img))
        new[k] = lab_fill(img, P.solid(img), 50 + lt * 36, ya, yb)
        if k == TROUSER_HEM[0]:                                 # the navy cuff at their foot, a black line on it
            rows = np.arange(img.shape[0])[:, None] + np.zeros(img.shape[:2], int)
            new[k] = navy_fill(new[k], P.solid(img) & (rows > TROUSER_HEM[1]), lt)
            new[k] = lab_fill(new[k], P.solid(img) & (rows == TROUSER_HEM[1]), J_LINE, 0, 0)
    face = P.lab_stats(np.concatenate([dec(k)[P.skin_mask(dec(k))] for k in J_FACE_TILES]))
    img = dec(J_TROUSER_CUFFS)                                  # the bare ankle under the cuff (its stitches smoothed)
    soft = img.copy()
    soft[..., :3] = (P.blurred(img, 2.0) * 255).astype(np.uint8)[..., None]
    new[J_TROUSER_CUFFS] = P.as_skin(soft, P.solid(img), face)
    img = dec(J_SOCKS)
    new[J_SOCKS] = lab_fill(img, P.solid(img), 72 + stretched(P.luma(img), P.solid(img)) * 22, 0, -2)
    new[J_SHOE], weights[J_SHOE] = sneaker(dec(J_SHOE))
    for k in J_SOLES:
        img = dec(k)
        new[k] = lab_fill(img, P.solid(img), 80 + stretched(P.luma(img), P.solid(img)) * 14, 0, 0)
    return new, weights


def short_tails(m: bytes, tiles) -> tuple[bytes, bytes]:
    """The jacket's tails shortened along the legs, as the cloth hangs: on the rest pose (the bones translated, not
    turned: x down the body, along the hips' and the thighs' bones alike; the tails hang level there, from the waist's
    ring to about x 260 all round) each own vertex of the tails' rows only the tails' prims use (not the trousers', not
    the torso's) moved up its own bone, towards the tails' top (their highest corner), keeping TAIL_KEEP of the way:
    across the body nothing moves, so the cloth keeps its shape, only shorter. No vertex added or taken away, the welds
    as they were. (.3dm, .relocs)."""
    R = S.slots(m, 20)
    g = G.Graft(m)
    found, top = {}, []                                         # row -> (list, its block, [(vertex, its target x)])
    for r in TAIL_ROWS:
        src = g.src[(r - 1, 12)]
        lists = Q.parse(G.block(*src))
        if len(lists) != 1:
            raise ValueError(f'{P3}.3dm: row {r} is not the one this recipe knows')
        a = lists[0]
        s0 = len(a['g1']) + len(a['g2'])
        tail, other = set(), set()
        for vs, mat, uv in S.prims(m, r):
            try: k = tiles.index(GR.find_tile(tiles, mat, uv))
            except ValueError: k = -1
            (tail if k in J_TAILS else other).update(vs)
        top += [R[r][s][0] for s in tail if R[r][s] is not None]
        found[r] = (a, src, [s - s0 for s in sorted(tail - other) if s >= s0 and R[r][s] is not None])
    x0 = min(top)
    target = {(r, i): x0 + (R[r][len(a['g1']) + len(a['g2']) + i][0] - x0) * TAIL_KEEP
              for r, (a, _, own) in found.items() for i in own}
    verts = {r: [list(v) for v in a['verts']] for r, (a, _, _) in found.items()}
    for _ in range(TAIL_PASSES):                                # a welded vertex's slot moves by part of it: again
        for r, (a, src, own) in found.items():
            g.put(r - 1, 12, Q.pack(dict(a, verts=[tuple(v) for v in verts[r]])), like=src if (r - 1, 13) in g.src else None)
        now, _ = g.build()
        L = S.slots(now, 20)
        for r, (a, src, own) in found.items():
            s0 = len(a['g1']) + len(a['g2'])
            for i in own:
                verts[r][i][0] = int(round(verts[r][i][0] + target[(r, i)] - L[r][s0 + i][0]))
    for r, (a, src, own) in found.items():
        g.put(r - 1, 12, Q.pack(dict(a, verts=[tuple(v) for v in verts[r]])), like=src if (r - 1, 13) in g.src else None)
    return g.build()


def black_jacket(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 2's files (extension -> bytes) from the TTT1 import's folder (P3 and Law's idle)."""
    from . import pose as PO
    data = bytearray((ttt1 / f'{P3}.tim').read_bytes())
    m0 = (ttt1 / f'{P3}.3dm').read_bytes()
    poses = ttt1 / 'Law-TTT1-idle.poses'
    if not poses.is_file():
        raise OSError(f'no {poses.name}')
    pose = PO.frames(poses)[0]
    tiles = T.parse(bytes(data))
    if [t.rect for t in tiles] != P3_LAYOUT:
        raise ValueError(f'{P3}.tim: not the layout this recipe knows (another TTT1 import?)')
    m, relocs = short_tails(m0, tiles)
    if GR.engine_faults(m) != GR.engine_faults(m0):
        raise ValueError(f'{P3}.3dm: the tails shortened break the engine\'s rules')
    new, weights = black_jacket_tiles(bytes(data), m, pose)    # painted where the shortened tails are
    T.encode(data, tiles, new, weights)
    # the user's paint: the trousers of the P3 the user painted in the TMST Editor (2026-12-03), as LEGACY 2 is in
    # the game (the user, 2026-12-12: "AZ a tökéletes recept")
    files = {'tim': P.painted('Law-Legacy-2', bytes(data)), '3dm': m, 'relocs': relocs}
    for ext in ('face', 'acc'):
        f = ttt1 / f'{P3}.{ext}'
        if f.is_file():
            files[ext] = f.read_bytes()
    return files


COSTUMES = [(1, tekken2_orange, 'TEKKEN 2 ORANGE'), (2, black_jacket, 'BLACK JACKET')]
