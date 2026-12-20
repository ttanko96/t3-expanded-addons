"""Wang's Legacy costumes, on the TTT1 models (a guest's; the user's request, 2026-12-18,
docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, SHAOLIN: the user's own costume (the TMST Editor; the TMST-Workspace's "Wang TTT1 P1 - Shaolin"):
P1 in an orange robe and a striped cap, green sash, cuffs and leg bands, made again from the player's TTT1 import:
- the model and the textures: the paint pack's layers "model" and "tim", the differences between P1's .3dm
  and .tim and the user's, byte for byte (paint.made): the pack holds what is the user's only, the robe's
  back (BACK) as P1 has it;
- the robe's back: the dragon of Wang's orange costume in Tekken 1, from the player's Tekken 1 disc (disc_art),
  laid over the back as the user laid it (back). Without that disc P1's own dragon in its own colours, its
  dark green cloth the robe's orange (stock_back). The pack has neither;
- .relocs from the model's pointers; .face, .acc P1's.
Without the Tekken 2 disc the costume is left out (the pack opens with it).
"""
from __future__ import annotations
import hashlib, struct
from pathlib import Path

import numpy as np
from PIL import Image

from . import graft as GR, paint as P, smooth as SM, texmap as X, tim as T, yoshimitsu as Y

NAME = 'Wang'
P1 = 'Wang-TTT1-arcade-P1'
TEKKEN1 = True                           # its recipes take t1_disc too (tools/legacy_costumes.py)

# The dragon: a TIM (8-bit, 64 x 64) of his first costume's file on the Tekken 1 disc.
ART_FILE = 'CHAR_CD/OMOTE/ROUSHI.ARC'
ART = (bytes.fromhex('10000000090000000c0200000001e10100010100'), 4640,
       'ac7605604d368eab78d6beda3f363600007e87afaa81114d767b02c80ca7fbdf')

BACK = (19, 22, 25)                      # the back's tiles, 8-bit on the palette the skin and the shoes share
BACK_ROWS = (1, 3, 11, 15, 12, 16)       # the rows that show them: the body, the shoulders, the arms
KEPT = range(248, 256)                   # palette entries left as they are (the user's first shoes')
SCALE = 64 / 362                         # the dragon's texels a model unit
CREAM = np.array((222, 192, 152))        # P1's dragon's light thread
TOP = 218                                # its middle's height on the back


def disc_art(disc: Path) -> np.ndarray:
    """The Tekken 1 dragon (64 x 64, RGBA) from the player's disc (ValueError: not there)."""
    from disc_image import DiscError, open_disc
    from .tekken2 import _find
    try:
        with open_disc(disc) as d:
            data = d.read_file(ART_FILE)
    except (DiscError, OSError) as error:
        raise ValueError(f'{Path(disc).name}: {error}') from None
    tim = _find(data, *ART) if data else None
    if tim is None: raise ValueError(f'{Path(disc).name}: Wang\'s Tekken 1 dragon not found (another version of the disc?)')
    return T.decode(tim, T.parse(tim)[0])


def places(model: bytes, poses: bytes, tiles) -> dict[int, np.ndarray]:
    """Each back tile's texels' places on the body (height, depth, width: the body bone's axes)."""
    _, world, _, slots = X._assembled(model, X.idle(poses)[0])
    turn, move = world[1]
    out = {}
    for i in BACK:
        b = tiles[i]
        ox, oy = GR.band_of(b)
        y, x = np.indices((b.h, b.w))
        texels = np.stack([x, y, np.ones_like(x)], -1)
        best, place = np.full(x.shape, -1e9), np.zeros((*x.shape, 3))
        for r in BACK_ROWS:
            fams = SM.parse_b(GR.G.block(model, GR.F.row(model, r)[1]))
            prims = ((k, p) for k, fam in enumerate(fams) for p in fam)
            for (_, mat, uv), (k, p) in zip(GR.F.parse_c_ps1(GR.G.block(model, GR.F.row(model, r)[2])), prims):
                if GR.find_tile(tiles, mat, uv).index != i: continue
                corners = np.c_[np.array(uv) - [ox * 2, oy], np.ones(len(uv))]
                points = (np.array([slots[r][j] for j in GR.F.prim_verts(k, p)]) - move) @ turn
                if abs(np.linalg.det(corners)) < 1: continue
                w = texels @ np.linalg.inv(corners)            # each texel by the nearest triangle (inside: all >= 0)
                inside = w.min(-1)
                take = inside > best
                place[take], best[take] = w[take] @ points, inside[take]
        out[i] = place
    return out


def cloth(place: np.ndarray) -> np.ndarray:
    """The robe's orange on the back, a little light and dark over it."""
    h, depth, width = place.transpose(2, 0, 1)
    light = np.clip(226 + depth * .13 + np.cos(width * .06 + h * .042) * 9, 160, 240)
    return np.stack([light, light * .49, light * .09], -1)


def back(place: np.ndarray, art: np.ndarray) -> np.ndarray:
    """A back tile (RGB) with the Tekken 1 dragon on it, its square's edge melting into the robe."""
    art = art[..., :3].astype(float)
    h, _, width = place.transpose(2, 0, 1)
    u0, v0 = 31.5 - width * SCALE, 31.5 + (TOP - h) * SCALE
    u, v = np.clip(u0, 0, 62.999), np.clip(v0, 0, 62.999)
    a, b = u.astype(int), v.astype(int)
    rgb = sum(art[b + j, a + k] * ((1 - abs(u - a - k)) * (1 - abs(v - b - j)))[..., None] for j in (0, 1) for k in (0, 1))
    mix = np.clip(np.minimum(32 - abs(u0 - 31.5), 32 - abs(v0 - 31.5)) / 5, 0, 1)[..., None]
    return np.rint(rgb * mix + cloth(place) * (1 - mix)).astype(np.uint8)


def stock_back(place: np.ndarray, stock: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A back tile (RGB) with P1's own dragon, and where its texels stay P1's (their very colours): the green
    cloth (no red in it) and the yellow hem the robe's orange, at the light stitches' edges the green's share too."""
    c = stock[..., :3].astype(float)
    r, g, b = c.transpose(2, 0, 1)
    hem = (b < 45) & (g > 70) & (abs(r - g) < 25)
    kept = (r > 25) & (r >= g * 1.05) & ~hem                   # redder than green: the dragon's own
    thread = (np.clip((r - 8) / (CREAM[0] - 8), 0, 1) * ~hem)[..., None]   # else the cream thread's share over the green
    out = CREAM * thread + cloth(place) * (1 - thread)
    return np.where(kept[..., None], c, np.rint(out)).astype(np.uint8), kept


def laid(tim: bytes, new: dict[int, np.ndarray], kept: dict[int, np.ndarray] | None = None) -> bytes:
    """The .tim with the back's tiles, their colours on the shared palette's entries no other tile uses.
    kept: where a tile's texels stay as the .tim has them (their entries kept too)."""
    tiles, data = T.parse(tim), bytearray(tim)
    shared = [t for t in tiles if t.bpp == 8]
    used = set().union(*(set(T.indices(tim, t).ravel().tolist()) for t in shared if t.index not in new))
    kept = kept or {i: np.zeros(new[i].shape[:2], bool) for i in new}
    for i in new: used |= set(T.indices(tim, tiles[i])[kept[i]].tolist())
    free = sorted(set(range(256)) - used - set(KEPT))
    strip = np.vstack([new[i][~kept[i]] for i in sorted(new)])[None]
    lut = np.array(Image.fromarray(strip).quantize(len(free)).getpalette()).reshape(-1, 3)
    colours = [T.to15(*c) for c in lut]
    pal = T.palette(tim, tiles[BACK[0]])
    for at, colour in zip(free, colours): pal[at] = colour
    for t in shared:
        struct.pack_into('<256H', data, t.clut_at, *pal)
        if t.index in new:
            img = np.dstack((new[t.index], np.full((t.h, t.w), 255, np.uint8)))
            raw = np.where(kept[t.index], T.indices(tim, t), np.array(free)[T._nearest(img, colours)]).astype(np.uint8)
            data[t.image_at:t.image_at + raw.size] = raw.tobytes()
    return bytes(data)


def without_back(tim: bytes, stock: bytes) -> bytes:
    """The user's .tim as the pack may have it: the back's tiles P1's, and the palette's entries only they use."""
    tiles, data = T.parse(tim), bytearray(tim)
    shared = [t for t in tiles if t.bpp == 8]
    used = set().union(*(set(T.indices(tim, t).ravel().tolist()) for t in shared if t.index not in BACK))
    pal = [c if k in used else s for k, (c, s) in enumerate(zip(T.palette(tim, shared[0]), T.palette(stock, shared[0])))]
    for t in shared:
        struct.pack_into('<256H', data, t.clut_at, *pal)
        if t.index in BACK:
            size = t.words_w * 2 * t.h
            data[t.image_at:t.image_at + size] = stock[t.image_at:t.image_at + size]
    return bytes(data)


def shaolin(ttt1: Path, t2_disc=None, say=print, t1_disc=None) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder, the paint pack and the Tekken 1 disc."""
    files = {ext: (ttt1 / f'{P1}.{ext}').read_bytes() for ext in ('3dm', 'tim', 'face', 'acc')}
    stock = dict(files)
    model, tim = (P.made(f'{NAME}-Legacy-1', name, stock[ext]) for name, ext in (('model', '3dm'), ('tim', 'tim')))
    art = None
    if t1_disc:
        try:
            art = disc_art(t1_disc)
        except ValueError as error:
            say(f'Legacy costumes: {error}')
    if art is None: say('Legacy costumes: Wang LEGACY 1 with his Tekken Tag dragon (the Tekken 1 one needs the Tekken 1 disc)')
    tiles = T.parse(stock['tim'])
    at = places(stock['3dm'], (ttt1 / 'Wang-TTT1-idle.poses').read_bytes(), tiles)
    if art is not None:
        tim = laid(tim, {i: back(at[i], art) for i in BACK})
    else:
        made = {i: stock_back(at[i], T.decode(stock['tim'], tiles[i])) for i in BACK}
        tim = laid(tim, {i: m[0] for i, m in made.items()}, {i: m[1] for i, m in made.items()})
    return {'3dm': model, 'relocs': Y.relocs(model), 'tim': tim, 'face': files['face'], 'acc': files['acc']}


COSTUMES = [(1, shaolin, 'SHAOLIN')]
