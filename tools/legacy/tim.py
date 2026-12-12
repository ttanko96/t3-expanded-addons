"""A converted TTT1 model's textures (<Name>-Native-TTT1-arcade-P<n>.tim, the Expanded's
tools/ttt1_native_model.py): standard PlayStation TIMs one after another, each a tile of
the costume band with its palette (4-bit: 16 colours, 8-bit: 256), tiles of one palette
each carrying a copy of it (the game loads them in order: the copies must agree).

Read into tiles (RGBA at texel resolution), painted, and written back in place: the same
sizes, so the model's UVs and materials stay as they are. A palette shared by several
tiles is made once for all of them.
"""
from __future__ import annotations
import struct
import numpy as np
from PIL import Image


class Tile:
    def __init__(self, index, bpp, clut_at, clut_xy, clut_w, image_at, image_xy, words_w, h):
        self.index, self.bpp = index, bpp
        self.clut_at, self.clut_xy, self.clut_w = clut_at, clut_xy, clut_w   # data offset, VRAM place, colours
        self.image_at, self.image_xy, self.words_w, self.h = image_at, image_xy, words_w, h

    @property
    def w(self) -> int:
        return self.words_w * (4 if self.bpp == 4 else 2)

    @property
    def rect(self) -> tuple:
        return (*self.image_xy, self.words_w, self.h)


def parse(data: bytes) -> list[Tile]:
    tiles, p = [], 0
    while p + 8 <= len(data):
        magic, flags = struct.unpack_from('<II', data, p)
        if magic != 0x10 or flags not in (8, 9):
            raise ValueError(f'not a TIM at byte {p}')
        p += 8
        size, cx, cy, cw, ch = struct.unpack_from('<I4H', data, p)
        clut_at = p + 12
        p += size
        isize, ix, iy, iw, ih = struct.unpack_from('<I4H', data, p)
        tiles.append(Tile(len(tiles), 4 if flags == 8 else 8, clut_at, (cx, cy), cw, p + 12, (ix, iy), iw, ih))
        p += isize
    if p != len(data):
        raise ValueError('trailing bytes after the last TIM')
    return tiles


def palette(data: bytes, t: Tile) -> list[int]:
    return list(struct.unpack_from(f'<{t.clut_w}H', data, t.clut_at))


def indices(data: bytes, t: Tile) -> np.ndarray:
    raw = np.frombuffer(data, np.uint8, t.words_w * 2 * t.h, t.image_at).reshape(t.h, t.words_w * 2)
    if t.bpp == 8:
        return raw.astype(int)
    return np.stack([raw & 15, raw >> 4], -1).reshape(t.h, t.w).astype(int)


def rgba15(c: int) -> tuple:
    if not c:
        return (0, 0, 0, 0)
    return (((c & 31) * 255) // 31, ((c >> 5 & 31) * 255) // 31, ((c >> 10 & 31) * 255) // 31, 128 if c & 0x8000 else 255)


def decode(data: bytes, t: Tile) -> np.ndarray:
    lut = np.array([rgba15(c) for c in palette(data, t)], np.uint8)
    return lut[indices(data, t)]


def to15(r, g, b, stp=False) -> int:
    c = (int(r) >> 3) | (int(g) >> 3) << 5 | (int(b) >> 3) << 10 | (0x8000 if stp else 0)
    return c if c & 0x7fff or stp else 0x0421          # 0 is transparent: black is the darkest grey


def _colours(img: np.ndarray) -> np.ndarray:
    """Each texel's 15-bit colour (0 transparent)."""
    r, g, b, a = (img[..., k].astype(int) for k in range(4))
    c = (r >> 3) | (g >> 3) << 5 | (b >> 3) << 10 | np.where(a == 128, 0x8000, 0)
    c = np.where((c & 0x7fff) == 0, c | 0x0421, c)
    return np.where(a == 0, 0, c)


def _palette_for(images: list[np.ndarray], size: int, weights: list | None = None, full: bool = False) -> list[int]:
    """At most size - 1 colours for the texels of all `images` (entry 0 transparent):
    their own when they fit (with `full`, all size of them when none is transparent), else a median cut of them (see-through bits by majority; a
    texel of weight w counted w times: a logo's get more of the colours)."""
    cs = np.concatenate([_colours(i).ravel() for i in images])
    see_through = bool((cs == 0).any())
    cs = cs[cs != 0]
    own = sorted(set(cs.tolist()))
    if len(own) <= size - 1:
        return [0] + own + [0] * (size - 1 - len(own))
    if full and len(own) == size and not see_through:   # nothing transparent: entry 0 a colour too (the PS1's
        return own                               # transparent is the colour 0, not the entry; the TMST Editor's paint uses all 16)
    parts = []
    for n, i in enumerate(images):
        w = weights[n] if weights and weights[n] is not None else np.ones(i.shape[:2], int)
        m = i[..., 3] > 0
        parts.append(np.repeat(i[m], w[m].astype(int), axis=0))
    px = np.concatenate(parts)
    q = Image.fromarray(px[:, :3].reshape(1, -1, 3)).quantize(size - 1, method=Image.Quantize.MEDIANCUT)
    lut = np.array(q.getpalette()[:3 * (size - 1)], np.uint8).reshape(-1, 3)
    which = np.array(q.getdata())
    pal = [0]
    for k in range(size - 1):
        pick = which == k
        stp = bool(pick.any() and (px[pick, 3] == 128).mean() > .5)
        pal.append(to15(*lut[k], stp) if k < len(lut) else 0)
    return pal


def _nearest(img: np.ndarray, pal: list[int]) -> np.ndarray:
    cs = _colours(img)
    first = 0 if pal[0] else 1                   # entry 0: transparent, or a colour (a full palette, nothing transparent)
    exact = {c: k for k, c in enumerate(pal) if c and k >= first}
    out = np.zeros(cs.shape, int)
    ref = np.array([rgba15(c)[:3] for c in pal], float)
    for c in np.unique(cs):
        if c == 0:
            continue
        k = exact.get(int(c))
        if k is None:
            d = ((ref[first:] - np.array(rgba15(int(c))[:3], float)) ** 2).sum(1)
            k = int(d.argmin()) + first
        out[cs == c] = k
    return out


def encode(data: bytearray, tiles: list[Tile], new: dict[int, np.ndarray], weights: dict | None = None,
           full: bool = False) -> None:
    """Writes the painted tiles (`new`: tile index -> RGBA) into `data`: each palette the
    painted tiles use made again from every tile on it (painted or not), its copies alike.
    full: a palette of as many colours as entries, none transparent, kept whole (the user's paint)."""
    groups: dict[tuple, list[Tile]] = {}
    for t in tiles:
        groups.setdefault((t.clut_xy, t.bpp), []).append(t)
    for (xy, bpp), members in groups.items():
        if not any(t.index in new for t in members):
            continue
        images = {t.index: new.get(t.index, decode(bytes(data), t)) for t in members}
        pal = _palette_for(list(images.values()), 16 if bpp == 4 else 256,
                           [(weights or {}).get(i) for i in images], full)
        for t in members:
            struct.pack_into(f'<{t.clut_w}H', data, t.clut_at, *pal[:t.clut_w])
            idx = _nearest(images[t.index], pal)
            if bpp == 8:
                raw = idx.astype(np.uint8)
            else:
                raw = (idx[:, 0::2] | idx[:, 1::2] << 4).astype(np.uint8)
            data[t.image_at:t.image_at + raw.size] = raw.tobytes()
