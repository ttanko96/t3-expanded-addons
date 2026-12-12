"""Michelle's Legacy costumes, on her TTT1 model (a guest's: Michelle-TTT1-arcade-P2; the user's
request, 2026-12-01, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, TEKKEN 1 SWEATER: her TTT1 P2 (the zebra) in the look of her Tekken 1 second costume
(the user's reference pictures): a short black sweater (the white top and the sleeves, to the
wrists and the neck; the belly under it bare), long white trousers (the shorts, the thighs and
the zebra socks), a brown belt with a gold buckle, the shoes darker brown with white laces and
an open back (a mule's: the red sock's heel in it), a green earring. Painted by hand, as it
were: one colour a garment, soft folds and a fine grain, nothing of the old pattern.

Two tiles were shared by limbs that now differ: tile 2 (plain skin) by the thighs and the
arms, tiles 14/15 (the zebra) by the shins and the forearms; there is no room for copies, so
the thighs' prims move onto a clean patch of the trousers' tile 7 and the forearms' onto tile 2
(their UVs and materials only: the meshes and the bones stay). .3dm/.relocs made again, .face
and .acc P2's.

Then Gouraud-shaded (smooth.gouraud, the TMST Editor's "Smooth shading" run until nothing is
left, on her idle pose; the user's request, 2026-12-11): the white trousers no longer show
every face as its own grey. Bit for bit the file the user made in the editor.

Over the paint, the user's own (2026-12-04, the TMST Editor: the sweater, the trousers and the
shoes projected from the user's pictures; the paint pack's Michelle-Legacy-1, paint.user_paint;
built in 2026-12-11): every texel as the user left it.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from . import model as G, paint as P, tim as T
from . import graft as GR, smooth as SM
import fmt as F                                                  # noqa: E402 (graft put it on the path)

NAME = 'Michelle'
P2 = 'Michelle-TTT1-arcade-P2'
IDLE = 'Michelle-TTT1-idle.poses'                    # the pose the Gouraud normals are made on
# P2's tiles as the Expanded's converter lays them (VRAM place, words, rows): what the tile
# numbers below mean; another layout is not painted.
P2_LAYOUT = [(0, 0, 16, 64), (0, 64, 16, 64), (112, 88, 2, 8), (16, 0, 16, 64), (16, 64, 16, 64), (96, 0, 32, 32),
             (32, 0, 16, 64), (32, 64, 16, 64), (48, 0, 16, 64), (48, 64, 16, 64), (112, 64, 16, 24), (64, 0, 16, 64),
             (96, 32, 32, 32), (96, 96, 12, 32), (80, 64, 8, 64), (88, 64, 8, 64), (96, 64, 16, 32), (64, 64, 16, 64),
             (80, 0, 16, 64), (108, 96, 8, 32), (116, 88, 8, 16), (116, 104, 4, 16)]
THIGHS, FOREARMS = (5, 8), (13, 17)                  # rows
THIGH_PATCH = (7, (10, 30, 22, 46))                  # tile, texels (x0, y0, x1, y1): plain trouser cloth
FOREARM_PATCH = (2, (1, 1, 6, 6))
TOP, SLEEVE_NECK, TROUSERS_BELT, LEGS, SHOE, EAR = (3, 4, 6), (2, 5), (7, 8), (14, 15), 13, 19
BELLY = 10                                           # stays: the sweater is short

SWEATER, TROUSERS, BELT, SOCK = (36, 36, 40), (226, 224, 220), (110, 66, 38), (196, 30, 34)
LACE, EAR_GREEN = (236, 232, 222), (40, 170, 70)
BUCKLE_TILE, BUCKLE_X = 8, 0         # the front's tile is mirrored: half a buckle at its x = 0 axis
LACE_BOX = (0, 0, 24, 17)            # the shoe tile's corner with the laces (x0, y0, x1, y1)
EAR_LOBE = (5, 28)                   # the ear tile's lobe (x, y)
HEEL_X, HEEL_Y = 33, 20              # the shoe tile's open back: from x (towards the heel), down to y
STEP = .012                          # the cloth's shades (a few clean ones: the 8-bit palette keeps them)


# --- the prims moved off the shared tiles

def _patch(tiles, ti, rect):
    t = tiles[ti]
    ox, oy = GR.band_of(t)
    mat = 0x8000 if t.bpp == 8 else (t.clut_xy[1] << 6) | (t.clut_xy[0] >> 4)
    n = 2 if t.bpp == 8 else 4
    x0, y0, x1, y1 = rect
    return mat, (ox * n + x0, oy + y0, ox * n + x1, oy + y1)


def _mover(tiles, src, dst):
    """A prim on the `src` tiles: onto the `dst` patch, its UVs' layout scaled into it."""
    mat_new, (X0, Y0, X1, Y1) = dst

    def fn(mat, uv):
        if GR.find_tile(tiles, mat, uv).index not in src:
            return mat, uv
        us, vs = [u for u, v in uv], [v for u, v in uv]
        bu, bv = max(max(us) - min(us), 1), max(max(vs) - min(vs), 1)
        return mat_new, [(round(X0 + (u - min(us)) / bu * (X1 - X0)), round(Y0 + (v - min(vs)) / bv * (Y1 - Y0)))
                         for u, v in uv]
    return fn


def unshared(m: bytes, tiles) -> tuple[bytes, bytes]:
    """The model with the thighs off tile 2 and the forearms off tiles 14/15: (.3dm, .relocs)."""
    g = G.Graft(m)
    for rows, src, (ti, rect) in ((THIGHS, {2}, THIGH_PATCH), (FOREARMS, set(LEGS), FOREARM_PATCH)):
        for r in rows:
            g.put(r, 2, GR.c_rebuild(G.block(m, F.row(m, r)[2]), _mover(tiles, src, _patch(tiles, ti, rect))))
    return g.build()


def drawn(m: bytes, tiles, ti: int, rows) -> np.ndarray:
    """Tile ti's texels the rows' prims draw."""
    t = tiles[ti]
    ox, oy = GR.band_of(t)
    n = 2 if t.bpp == 8 else 4
    im = Image.new('L', (t.words_w * n, t.h))
    for r in rows:
        c = F.row(m, r)[2]
        if c <= 2: continue
        for k, mat, uv in F.parse_c_ps1(G.block(m, c)):
            if GR.find_tile(tiles, mat, uv) is t:
                ImageDraw.Draw(im).polygon([(u - ox * n, v - oy) for u, v in uv], fill=255)
    return np.array(im) > 0


# --- the paint

def noise(rng, h, w, cell_w, cell_h, amp):
    """Smooth noise (-amp..amp): random on a coarse grid (cell_w x cell_h texels), bicubic up."""
    gw, gh = max(2, w // cell_w + 2), max(2, h // cell_h + 2)
    n = rng.standard_normal((gh, gw)).astype(np.float32)
    a = np.asarray(Image.fromarray(n, 'F').resize((gw * cell_w, gh * cell_h), Image.BICUBIC))[:h, :w]
    return a / (np.abs(a).max() + 1e-6) * amp


def _fill(img, colour, f, where, step):
    out = img.copy()
    m = where & P.solid(img)
    f = 1 + np.round((f - 1) / step) * step
    out[m, :3] = np.clip(np.array(colour, float)[None] * f[m][:, None], 0, 255).astype(np.uint8)
    return out


def cloth(rng, img, colour, where=None, folds=.03, grain=.01, along=(6, 16)):
    """A flat hand-painted cloth: one colour, soft folds (`along`: the noise's cell, w x h: tall
    cells streak down the limb) and a fine grain."""
    h, w = img.shape[:2]
    where = np.ones((h, w), bool) if where is None else where
    f = 1 + noise(rng, h, w, *along, folds) + noise(rng, h, w, 1, 1, grain)
    return _fill(img, colour, f, where, STEP)


def sweater(rng, img, folds: bool):
    """Deep black-grey, shaded: the old top's own folds (smoothed) where it had them, else soft
    synthetic ones."""
    h, w = img.shape[:2]
    if folds:
        light = P.blurred(img, 3.0)
        f = 1 + np.clip((light - np.median(light[P.solid(img)])) * 1.1, -.4, .35)
    else:
        f = 1 + noise(rng, h, w, 5, 5, .16)
    f = f + noise(rng, h, w, 1, 1, .02)
    return _fill(img, SWEATER, f, np.ones((h, w), bool), .02)


def belt_rows(src: np.ndarray) -> tuple[int, int, list]:
    """The old belt on a trousers tile: its rows (the top ones mostly dark) and its loops (the
    light columns across it)."""
    dark = (P.luma(src) < .32) & P.solid(src)
    rows = [y for y in range(12) if dark[y].mean() > .25]
    if not rows:
        raise ValueError(f'{P2}.tim: no belt on the trousers\' tile')
    y0, y1 = min(rows), max(rows) + 1
    return y0, y1, [x for x in range(src.shape[1]) if dark[y0:y1, x].mean() < .3]


def trousers(rng, src: np.ndarray, buckle: bool) -> np.ndarray:
    """White trousers; the belt drawn again on the old one's rows: a brown band, dark edges, a
    light top edge, the white loops over it, a gold buckle on the front."""
    out = cloth(rng, src, TROUSERS)
    y0, y1, loops = belt_rows(src)
    band = np.zeros(src.shape[:2], bool)
    band[y0:y1] = True
    out = cloth(rng, out, BELT, band, folds=.04, grain=.04, along=(4, 2))
    out[y0, :, :3] = (68, 38, 22)
    out[y1 - 1, :, :3] = (74, 42, 24)
    out[y0 + 1, :, :3] = np.clip(out[y0 + 1, :, :3].astype(int) + 28, 0, 255)
    if y1 - y0 >= 5:
        out[y1 - 2, 0::3, :3] = (150, 102, 62)                          # a stitch line
    for x in loops:
        out[max(0, y0 - 1):y1 + 1, x, :3] = (222, 220, 214)
    if buckle:                                                          # frame, belt, prong, light on top
        x = BUCKLE_X
        out[max(0, y0 - 1):y1 + 1, x:x + 4, :3] = (206, 172, 92)
        out[y0:y1, x:x + 3, :3] = (90, 52, 30)
        out[y0 + (y1 - y0) // 2, x:x + 2, :3] = (226, 196, 120)
        out[max(0, y0 - 1), x:x + 4, :3] = (238, 210, 140)
    out[~P.solid(src)] = src[~P.solid(src)]
    return out


def lace_mask(src: np.ndarray) -> np.ndarray:
    """The laces: the dark strokes and their light eyelets in the shoe tile's corner, two texels wide."""
    x0, y0, x1, y1 = LACE_BOX
    yy, xx = np.indices(src.shape[:2])
    box = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1) & P.solid(src)
    l = P.luma(src)
    m = box & ((l < .2) | (l > .5))
    return (m | np.roll(m, 1, 1) | np.roll(m, 1, 0)) & box


def heel_mask(shape) -> tuple[np.ndarray, np.ndarray]:
    """The shoe's open back (its front edge curving back towards the sole) and the dark rim round it."""
    yy, xx = np.indices(shape)
    front = HEEL_X + 6 * (yy / HEEL_Y) ** 2
    hole = (xx >= front) & (yy < HEEL_Y)
    rim = ((xx >= front - 1.2) & (xx < front) & (yy < HEEL_Y + 1)) | (hole & (yy == HEEL_Y - 1))
    return hole, rim


def shoe(rng, src: np.ndarray) -> np.ndarray:
    """Chocolate brown (the old leather's light and dark kept), white laces, the red heel in the open back."""
    out = src.copy()
    m = P.solid(src)
    L = P.lab(src[m][:, :3].astype(float))
    L[:, 0] = L[:, 0] * .62 - 2
    L[:, 1:] *= .85
    out[m, :3] = P.rgb(L)
    hole, rim = heel_mask(src.shape[:2])
    out = cloth(rng, out, SOCK, hole, folds=.08, grain=.02, along=(3, 3))
    out[rim & m, :3] = (out[rim & m, :3] * .55).astype(np.uint8)
    laces = lace_mask(src)
    light = P.luma(src)
    out[laces, :3] = np.clip(np.array(LACE)[None] * (.92 + .08 * light[laces] / light[laces].max())[:, None],
                             0, 255).astype(np.uint8)
    return out


def earring(src: np.ndarray) -> np.ndarray:
    """A small green stud on the lobe: a bright centre, a darker rim."""
    out = src.copy()
    yy, xx = np.indices(src.shape[:2])
    d = np.hypot(xx - EAR_LOBE[0], (yy - EAR_LOBE[1]) / 1.4)
    g = np.array(EAR_GREEN, float)
    out[d < 2.2, :3] = (g * .6).astype(np.uint8)
    out[d < 1.5, :3] = g.astype(np.uint8)
    out[d < .8, :3] = np.clip(g * 1.4, 0, 255).astype(np.uint8)
    return out


def tekken1_sweater_tiles(data: bytes) -> dict[int, np.ndarray]:
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P2_LAYOUT:
        raise ValueError(f'{P2}.tim: not the layout this recipe knows (another TTT1 import?)')
    rng = np.random.default_rng(7)                                      # the same paint every time
    new = {}
    for t in tiles:
        img = T.decode(data, t)
        if t.index in TOP: new[t.index] = sweater(rng, img, True)
        elif t.index in SLEEVE_NECK: new[t.index] = sweater(rng, img, False)
        elif t.index in TROUSERS_BELT: new[t.index] = trousers(rng, img, t.index == BUCKLE_TILE)
        elif t.index in LEGS: new[t.index] = cloth(rng, img, TROUSERS)
        elif t.index == SHOE: new[t.index] = shoe(rng, img)
        elif t.index == EAR: new[t.index] = earring(img)
    return new


def tekken1_sweater(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder."""
    data = bytearray((ttt1 / f'{P2}.tim').read_bytes())
    tiles = T.parse(bytes(data))
    poses = ttt1 / IDLE
    if not poses.is_file():
        raise OSError(f'no {poses.name}')
    m, relocs = unshared((ttt1 / f'{P2}.3dm').read_bytes(), tiles)
    m, relocs = SM.gouraud(m, bytes(data), poses.read_bytes())
    T.encode(data, tiles, tekken1_sweater_tiles(bytes(data)))
    T.encode(data, tiles, P.user_paint(f'{NAME}-Legacy-1', tiles, bytes(data)))
    files = {'tim': bytes(data), '3dm': m, 'relocs': relocs}
    for ext in ('face', 'acc'):
        f = ttt1 / f'{P2}.{ext}'
        if f.is_file():
            files[ext] = f.read_bytes()
    return files


COSTUMES = [(1, tekken1_sweater, 'TEKKEN 1 SWEATER')]
