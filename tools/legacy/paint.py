"""Painting a costume's tiles (RGBA arrays at texel resolution, alpha 0 transparent, 128
see-through): the sample's recipes (C:/Games/UltimateTekken3/skin, tools/
heihachi_t2_skin_pack.py, heihachi_dogi_paint.py), made for any tile."""
from __future__ import annotations
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter

# --- sRGB <-> Lab
_M = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
_WHITE = _M.sum(1)
def _lin(c): c = c / 255.0; return np.where(c > .04045, ((c + .055) / 1.055) ** 2.4, c / 12.92)
def _gam(c): return np.clip(np.where(c > .0031308, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - .055, c * 12.92) * 255, 0, 255)
def _f(t): return np.where(t > (6 / 29) ** 3, np.cbrt(t), t / (3 * (6 / 29) ** 2) + 4 / 29)
def _fi(t): return np.where(t > 6 / 29, t ** 3, 3 * (6 / 29) ** 2 * (t - 4 / 29))


def lab(rgb: np.ndarray) -> np.ndarray:
    f = _f(_lin(rgb.astype(float)) @ _M.T / _WHITE)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def rgb(L: np.ndarray) -> np.ndarray:
    fy = (L[..., 0] + 16) / 116
    xyz = np.stack([_fi(fy + L[..., 1] / 500), _fi(fy), _fi(fy - L[..., 2] / 200)], -1) * _WHITE
    return _gam(xyz @ np.linalg.inv(_M).T).round().astype(np.uint8)


def solid(img: np.ndarray) -> np.ndarray:
    return img[..., 3] > 0


def saturation(img: np.ndarray) -> np.ndarray:
    c = img[..., :3].astype(float) / 255
    mx, mn = c.max(-1), c.min(-1)
    return np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)


def luma(img: np.ndarray) -> np.ndarray:
    return img[..., :3].astype(float) @ (0.299, 0.587, 0.114) / 255


def blurred(img: np.ndarray, radius: float) -> np.ndarray:
    """Luminance blurred inside the opaque texels (the transparent ones do not darken it)."""
    l, s = luma(img), solid(img).astype(float)
    b = lambda a: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius)), float) / 255
    return b(l * s) / np.maximum(b(s), 1e-3)


def shaded(img: np.ndarray, colour, light: np.ndarray, contrast: float, where: np.ndarray | None = None) -> np.ndarray:
    """The opaque texels (or `where`) in one colour, lit by `light` (0..1 around its mean)."""
    out = img.copy()
    m = solid(img) if where is None else where & solid(img)
    if not m.any():
        return out
    f = np.clip(1 + (light - light[m].mean()) * contrast, .35, 1.35)
    out[m, :3] = np.clip(np.array(colour, float)[None] * f[m][:, None], 0, 255).astype(np.uint8)
    return out


def wraps(img: np.ndarray, colour=(176, 176, 180), where: np.ndarray | None = None) -> np.ndarray:
    """A bandage: turns across the tile's rows, each edge a little darker, the form's light kept."""
    m = solid(img) if where is None else where & solid(img)
    out = shaded(img, colour, blurred(img, 1.5), 1.1, m)
    y = np.arange(img.shape[0])[:, None] + np.arange(img.shape[1])[None, :] * .25
    turn = .82 + .18 * np.sin(np.pi * ((y / 4.0) % 1.0)) ** .6
    out[m, :3] = np.clip(out[m, :3] * turn[m][:, None], 0, 255).astype(np.uint8)
    return out


def worn(img: np.ndarray, cloth: np.ndarray, where: np.ndarray | None = None) -> np.ndarray:
    """A bandage of another tile's worn cloth (its texels, tiled from the middle), the form's
    light of the tile kept (its own blurred light over its mean)."""
    m = solid(img) if where is None else where & solid(img)
    h, w = img.shape[:2]
    ch, cw = cloth.shape[:2]
    ys = (np.arange(h) + (ch - h) // 2) % ch
    xs = (np.arange(w) + (cw - w) // 2) % cw
    c = cloth[ys][:, xs, :3].astype(float)
    light = blurred(img, 1.5)
    light = light / max(light[m].mean(), 1e-3) if m.any() else light
    out = img.copy()
    out[m, :3] = np.clip(c[m] * np.clip(light[m], .6, 1.3)[:, None], 0, 255).astype(np.uint8)
    return out


def young(img: np.ndarray) -> np.ndarray:
    """Grey hair black (as Tekken 2 drew him): the little saturated texels, their light and
    dark kept low and a little cool; the skin's orange stays."""
    out = img.copy()
    m = solid(img) & (saturation(img) < .28)
    if m.any():
        L = lab(img[m][:, :3])
        out[m, :3] = rgb(np.stack([L[:, 0] * .3 + 3, np.zeros(len(L)), np.full(len(L), -2.0)], -1))
    return out


def black_brows(img: np.ndarray) -> np.ndarray:
    """A face's brows and moustache black: its darkest patches of little orange (on the TTT1
    faces, measured: brows and moustache L < 34, a < 12, b < 22; the teeth lighter, the skin's
    shadows more orange; the stubble's lone dark texels stay), darker still and a little cool."""
    L = lab(img[..., :3])
    hair = solid(img) & (L[..., 0] < 34) & (L[..., 1] < 12) & (L[..., 2] < 22)
    hair = np.asarray(Image.fromarray((hair * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))) > 127
    out = img.copy()
    if hair.any():
        h = L[hair]
        h[:, 0] = h[:, 0] * .75 - 2           # their light and dark kept (the hair's strands)
        h[:, 1:] = h[:, 1:] * .3 + [0, -2]
        out[hair, :3] = rgb(h)
    return out


def skin_mask(img: np.ndarray) -> np.ndarray:
    """Skin-coloured opaque texels: orange hues of some saturation (not the gi's greys, not
    the belt's red)."""
    c = img[..., :3].astype(float) / 255
    mx = c.max(-1)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    hue = np.degrees(np.arctan2(np.sqrt(3) * (g - b), 2 * r - g - b)) % 360
    red = lab(img[..., :3])[..., 1] > 34
    return solid(img) & (hue >= 14) & (hue <= 50) & (saturation(img) >= .2) & (mx >= .25) & ~red


def lab_stats(pixels: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    L = lab(pixels[:, :3])
    return np.median(L, 0), L.std(0)


def transfer(img: np.ndarray, mask: np.ndarray, src, dst, keep: float = .5) -> np.ndarray:
    """Skin onto another's tone: its light and dark kept (lightness moved by the medians'
    difference), its colour the other's, `keep` of its own variation left."""
    out = img.copy()
    if mask.any():
        L = lab(img[mask][:, :3])
        L[:, 0] += dst[0][0] - src[0][0]
        L[:, 1:] = dst[0][1:] + (L[:, 1:] - src[0][1:]) * keep
        out[mask, :3] = rgb(L)
    return out


def as_skin(img: np.ndarray, mask: np.ndarray, dst, spread=.7) -> np.ndarray:
    """Leather (a glove, a strap) as skin: its own light and dark on the skin's colour."""
    out = img.copy()
    if mask.any():
        L = lab(img[mask][:, :3])
        l = L[:, 0]
        new = np.tile(dst[0], (len(l), 1))
        new[:, 0] = dst[0][0] + (l - l.mean()) / (l.std() + 1e-6) * dst[1][0] * spread
        out[mask, :3] = rgb(new)
    return out


def fill(img: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """The masked texels filled from the opaque ones around them, a ring at a time."""
    out = img.copy().astype(float)
    todo = mask & solid(img)
    known = solid(img) & ~todo
    h, w = todo.shape
    while todo.any():
        done = np.zeros_like(todo)
        for y, x in zip(*np.nonzero(todo)):
            ys, xs = slice(max(0, y - 1), y + 2), slice(max(0, x - 1), x + 2)
            k = known[ys, xs]
            if k.any():
                out[y, x, :3] = out[ys, xs][k][:, :3].mean(0)
                done[y, x] = True
        if not done.any(): break
        known |= done
        todo &= ~done
    return out.astype(np.uint8)


def bandage(img: np.ndarray, mask: np.ndarray, along: np.ndarray, colour=(228, 222, 206), pitch=11.0) -> np.ndarray:
    """A white bandage over the masked texels: turns every `pitch` units along the bone
    (`along`: each texel's place on it), each edge darker, the form's light kept."""
    out = shaded(img, colour, blurred(img, 1.5), .8, mask)
    turn = .8 + .2 * np.sin(np.pi * ((along / pitch) % 1.0)) ** .6
    m = mask & solid(img)
    out[m, :3] = np.clip(out[m, :3] * turn[m][:, None], 0, 255).astype(np.uint8)
    return out


def stamp(img: np.ndarray, where: np.ndarray, u: np.ndarray, v: np.ndarray, logo: np.ndarray, light=None) -> np.ndarray:
    """A logo (RGBA) over the texels `where`, each at its logo place (u, v in 0..1), read
    smoothly; `light` (0..1 around 1) the cloth's shading over it."""
    out = img.copy().astype(float)
    h, w = logo.shape[:2]
    L = logo.astype(float)
    for y, x in zip(*np.nonzero(where)):
        fx, fy = u[y, x] * (w - 1), v[y, x] * (h - 1)
        if not (0 <= fx <= w - 1 and 0 <= fy <= h - 1): continue
        x0, y0 = int(fx), int(fy)
        x1, y1 = min(x0 + 1, w - 1), min(y0 + 1, h - 1)
        ax, ay = fx - x0, fy - y0
        p = (L[y0, x0] * (1 - ax) + L[y0, x1] * ax) * (1 - ay) + (L[y1, x0] * (1 - ax) + L[y1, x1] * ax) * ay
        a = p[3] / 255
        if a <= 0: continue
        c = p[:3] * (light[y, x] if light is not None else 1)
        out[y, x, :3] = out[y, x, :3] * (1 - a) + np.clip(c, 0, 255) * a
    return out.astype(np.uint8)


def wrapped(img: np.ndarray, mask: np.ndarray, along: np.ndarray, around: np.ndarray, cloth: np.ndarray,
            length: float = 64.0) -> np.ndarray:
    """A bandage of another tile's cloth (`cloth`, RGBA: the feet's worn wraps) over the masked
    texels: its rows along the bone (`length` units a tile's height), its columns round the
    limb (`around`, radians), the limb's own light and dark over it."""
    out = img.copy()
    m = mask & solid(img)
    if not m.any():
        return out
    h, w = cloth.shape[:2]
    solid_cloth = cloth[..., 3] > 0
    mean = cloth[solid_cloth][:, :3].mean(0)
    cy = ((along / length) % 1.0 * h).astype(int) % h
    cx = ((around / (2 * np.pi)) % 1.0 * w * 2).astype(int) % w
    src = cloth[cy, cx, :3].astype(float)
    src = np.where(solid_cloth[cy, cx][..., None], src, mean)
    light = blurred(img, 1.5)
    f = np.clip(1 + (light - light[m].mean()) * 1.1, .6, 1.3)
    out[m, :3] = np.clip(src[m] * f[m][:, None], 0, 255).astype(np.uint8)
    return out


# --- the user's own paint: the paint pack (tools/legacy/pack.py, tools/data/legacy-paint.t2l, opened by the
# Tekken 2 disc), its layers "<Name>-Legacy-<k>/<layer>" (tileNN: touch-ups over a tile; King's materials)

# the developers' plain layers (tools/legacy_paint_pack.py extract / make; never committed): read when the
# pack was not opened (a recipe run on its own, the tests)
DEV_PAINT = Path(__file__).resolve().parents[2] / 'workspace' / 'dev' / 'legacy-paint'
LAYERS: dict | None = None          # opened: {name: RGBA}; {} without the disc; None: not opened (DEV_PAINT)


def open_layers(disc, say=print) -> dict:
    """The pack opened with the Tekken 2 disc (None: no disc) for the recipes that follow. Without the disc
    or with another one, no layer (said): the touch-ups are left out, a costume that needs a material too."""
    global LAYERS
    from . import pack
    if disc is None:
        say('Legacy costumes: no Tekken 2 disc: the paint pack stays closed (the user\'s paint left out)')
        LAYERS = {}
        return LAYERS
    try:
        LAYERS = pack.decode(pack.PACK.read_bytes(), pack.disc_key(disc))
    except (OSError, ValueError) as error:
        say(f'Legacy costumes: the paint pack does not open: {error} (the user\'s paint left out)')
        LAYERS = {}
    return LAYERS


def over_stock(costume: str, ttt1) -> None:
    """The costume's tiles drawn over the game's own (tools/legacy/stock.py), whole again from the player's
    TTT1 import: a recipe's first step (ValueError: another import, the costume is left out)."""
    global LAYERS
    from . import stock
    if LAYERS: LAYERS = stock.joined(LAYERS, ttt1, costume)


def _layers() -> dict:
    if LAYERS is not None: return LAYERS
    from . import pack
    return pack.read_folder(DEV_PAINT) if DEV_PAINT.is_dir() else {}


def layers(costume: str, prefix: str = 'tile') -> dict:
    """The costume's layers whose names start with prefix: {layer name: RGBA}."""
    head = f'{costume}/{prefix}'
    return {n.split('/', 1)[1]: img for n, img in sorted(_layers().items()) if n.startswith(head)}


def layer(costume: str, name: str) -> np.ndarray:
    """One layer a recipe needs (ValueError without it: the costume is left out)."""
    got = _layers().get(f'{costume}/{name}')
    if got is None: raise ValueError(f'the paint pack has no {costume}/{name} (no Tekken 2 disc?)')
    return got


def made(costume: str, name: str, source: bytes) -> bytes:
    """The user's file from the recipe's `source` and the costume's difference (pack.patched): the layer
    `name`, or `name`-2, `name`-3...: the same file from another version of the TTT1 import (the Expanded's
    version 32 moved swinging pieces to bones of their own; tools/legacy_paint_pack.py rebase)."""
    from . import pack
    changes = [layer(costume, name), *layers(costume, f'{name}-').values()]
    return pack.patched(source, *(pack.from_layer(c) for c in changes))


def painted(costume: str, tim: bytes, prefix: str = 'tile') -> bytes:
    """The .tim with the user's paint of the costume over it (as it is when the pack has none).
    prefix: the layers' (Nina's LEGACY 1: 'tile' the dress under the recipe's steps, 'touch' the
    user's touch-ups over them)."""
    from . import tim as T
    data, tiles = bytearray(tim), T.parse(tim)
    over = user_paint(costume, tiles, tim, prefix)
    if over: T.encode(data, tiles, over, full=True)
    return bytes(data)


def user_paint(costume: str, tiles, data: bytes, prefix: str = 'tile') -> dict:
    """The user's hand paint (the TMST Editor's, decals projected from the user's own pictures) over the
    recipe's, as the user painted it: on the written tiles (`data`, the recipe's paint already in
    its palettes). Per tile a layer at texel resolution, alpha 0 where the recipe's paint stays. Only
    the user's texels are kept there (none of the game's). Returns tile -> RGBA for tim.encode."""
    from . import tim as T
    out = {}
    for name, over in layers(costume, prefix).items():
        i = int(name[len(prefix):])
        img = T.decode(data, tiles[i])
        if over.shape != img.shape:
            raise ValueError(f'{costume}/{name}: {over.shape[1]}x{over.shape[0]}, the tile is {img.shape[1]}x{img.shape[0]}')
        m = over[..., 3] > 0
        img[m] = over[m]
        out[i] = img
    return out
