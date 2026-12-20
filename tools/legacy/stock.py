"""The user's tiles drawn over the game's own pictures (the user, 2026-12-20: no game data in the paint
pack, not even recoloured): a recoloured hand, fold or plate of the TTT1 models. The paint pack holds none
of those pictures, only what the user did to them: STOCK says whose tile is under which layer, and the
layer "stockNN" (for "tileNN") holds
- a colour table: each colour of the game's tile, the user's for it;
- per texel what the user's differs from that by (0: nothing), no picture by itself.
On the tiles of REDRAWN the user's lines differ from the game's a little everywhere, and that difference would
show the game's drawing faintly: there the layer holds no texel of it, only a colouring rule (the colour table,
what the eight neighbours add, the user's palette) and the rows that are all the user's own paint. Those
tiles come out close to the user's (2026-12-20, the user's choice), the own rows exactly.
The recipes read the game's tile from the player's TTT1 import and put the user's together again, the
others texel for texel (joined). tools/legacy_paint_pack.py make takes the pictures out (split), extract puts them back.

A stock layer, bytes as a picture (pack.as_layer): "T2LEGS01"; the SHA-256 of the game's tile as it lies
under the user's and of the user's (their 15-bit colours, u16); u16 width, height, colours, 0; per colour
u16 the game's, u16 the user's; per texel u16 the difference (each 5-bit channel and the see-through bit
modulo its size).
A redrawn one: "T2LEGR01"; the same two SHA-256s (the second: of the tile as it comes out); u16 width, height,
colours, the palette's, the first own row, 0; per colour u16 the game's; per colour 3 i32, then 27 x 3 i32 (the 3 x 3
texels' channels), 4096 a step; the palette, u16; the own rows' texels, u16.
"""
from __future__ import annotations
import hashlib, struct
from pathlib import Path

import numpy as np

from . import pack, tim as T

MAGIC, RULE = b'T2LEGS01', b'T2LEGR01'
_ANNA, _NINA, _YOSHIMITSU = 'Anna-Native-TTT1-arcade-P1', 'Nina-Native-TTT1-arcade-P', 'Yoshimitsu-Native-TTT1-arcade-P1'
_HAIR = ('Heihachi-Native-TTT1-arcade-P1', 5, 0)
# costume: {the layer's tile: (the import's .tim, its tile, the row of it that lies on the layer's first)}
STOCK = {
    'Anna-Legacy-1': {4: (_ANNA, 7, 0), 8: (_ANNA, 15, 0), 9: (_ANNA, 16, 0), 15: (_NINA + '4', 10, 0), 20: (_NINA + '1', 17, 0)},
    'Armorking-Legacy-1': {26: ('Armorking-TTT1-arcade-P1', 26, 0)},
    'Heihachi-Legacy-1': {5: _HAIR},
    'Heihachi-Legacy-3': {5: _HAIR},
    'Kazuya-Legacy-1': {22: ('Kazuya-TTT1-arcade-P1', 22, 0)},
    'Yoshimitsu-Legacy-1': {**{i: (_YOSHIMITSU, i, 0) for i in (0, 4, 6, 12, 13, 16, 24, 25, 27, 28)},
                            **{i: (_YOSHIMITSU, i, 1) for i in (3, 19)}},
}
# a tile whose lines are redrawn: its first row of the user's own paint alone, to the bottom (None: no such row)
REDRAWN = {'Yoshimitsu-Legacy-1': {**dict.fromkeys((0, 3, 4, 6, 13, 16, 24, 27, 28)), 12: 42, 19: 55}}   # the red hems
_SHIFTS, _MASKS = (0, 5, 10, 15), (31, 31, 31, 1)


def _sha(c: np.ndarray) -> bytes:
    return hashlib.sha256(np.ascontiguousarray(c, '<u2').tobytes()).digest()


def _fields(c: np.ndarray) -> np.ndarray:
    return np.stack([c >> s & m for s, m in zip(_SHIFTS, _MASKS)], -1)


def _words(f: np.ndarray) -> np.ndarray:
    return sum((f[..., k] & m) << s for k, (s, m) in enumerate(zip(_SHIFTS, _MASKS)))


def colours(img: np.ndarray) -> np.ndarray:
    """A picture's 15-bit colours (0 transparent), as tim.rgba15 reads them."""
    c = _words(np.dstack([img[..., :3].astype(int) >> 3, (img[..., 3] == 128).astype(int)]))
    c[img[..., 3] == 0] = 0
    return c


def picture(c: np.ndarray) -> np.ndarray:
    values, at = np.unique(c, return_inverse=True)
    return np.array([T.rgba15(int(v)) for v in values], np.uint8)[at.reshape(c.shape)]


def under(ttt1: Path, source: tuple, shape) -> np.ndarray:
    """The game's tile as it lies under a layer of this shape (its colours; 0 where it has none)."""
    name, tile, row = source
    data = (Path(ttt1) / f'{name}.tim').read_bytes()
    got = colours(T.decode(data, T.parse(data)[tile]))[row:row + shape[0], :shape[1]]
    out = np.zeros(shape, int)
    out[:got.shape[0], :got.shape[1]] = got
    return out


def _table(want: np.ndarray, at: np.ndarray, n: int, middle: bool) -> np.ndarray:
    """The user's colour (fields) for each of the game's: the most frequent, or the middle of them all."""
    out = np.zeros((n, 4), int)
    for k in range(n):
        here = want[at == k]
        own, count = np.unique(here, axis=0, return_counts=True)
        out[k] = np.rint(here.mean(0)) if middle else own[count.argmax()]
    return out


def taken_out(img: np.ndarray, base: np.ndarray) -> bytes:
    """The stock layer of the user's tile `img` over the game's `base`."""
    want = colours(img)
    if not (picture(want) == img).all(): raise ValueError('not a tile of 15-bit colours')
    values, at = np.unique(base, return_inverse=True)
    at = at.reshape(base.shape)
    h, w = img.shape[:2]
    f = _fields(want)
    table = _table(f, at, len(values), False)
    if (f != table[at]).any(-1).mean() > .5:                        # not a recolouring only: the closest to it all
        table = _table(f, at, len(values), True)
    rest = _words(f - table[at])
    table = _words(table)
    return MAGIC + _sha(base) + _sha(want) + struct.pack('<4H', w, h, len(values), 0) \
        + np.stack([values, table], -1).astype('<u2').tobytes() + rest.astype('<u2').tobytes()


def put_back(data: bytes, base) -> np.ndarray:
    """The user's tile from its stock layer; base(shape): the game's tile under it."""
    if data[:8] == RULE: return _by_rule(data, base)
    if data[:8] != MAGIC: raise ValueError('not a stock layer')
    w, h, n, _ = struct.unpack_from('<4H', data, 72)
    game = base((h, w))
    if _sha(game) != data[8:40]: raise ValueError('the tile under the user\'s paint is not the one it was painted on (another TTT1 import?)')
    values, table = np.frombuffer(data, '<u2', 2 * n, 80).reshape(n, 2).astype(int).T
    rest = np.frombuffer(data, '<u2', w * h, 80 + 4 * n).reshape(h, w).astype(int)
    out = _words(_fields(table[np.searchsorted(values, game)]) + _fields(rest))
    if _sha(out) != data[40:72]: raise ValueError('a damaged stock layer')
    return picture(out)


def _around(base: np.ndarray) -> np.ndarray:
    """Each texel's 3 x 3 neighbourhood's channels (27)."""
    f, (h, w) = _fields(base)[..., :3].astype(np.int64), base.shape
    wide = np.pad(f, ((1, 1), (1, 1), (0, 0)), mode='edge')
    return np.concatenate([wide[y:y + h, x:x + w] for y in range(3) for x in range(3)], -1)


def _coloured(base: np.ndarray, values, table, weights, colour) -> np.ndarray:
    """The game's tile by the rule, in the user's palette (whole numbers: every machine alike)."""
    f = table[np.searchsorted(values, base)] + _around(base) @ weights
    away = f[..., None, :] - _fields(colour)[:, :3].astype(np.int64) * 4096
    return colour[(away * away * np.array([3, 6, 1])).sum(-1).argmin(-1)]


def ruled(img: np.ndarray, base: np.ndarray, own: int | None) -> bytes:
    """The stock layer of a REDRAWN tile: the rule that brings the game's closest to the user's."""
    want, (h, w) = colours(img), base.shape
    own = h if own is None else own
    if not want.all(): raise ValueError('a redrawn tile with transparent texels')
    values, at = np.unique(base, return_inverse=True)
    a = np.hstack([np.eye(len(values))[at.ravel()], _around(base).reshape(h * w, 27)])[:own * w]
    goal, trust = _fields(want)[:own, :, :3].reshape(-1, 3).astype(float), np.ones(own * w)
    for _ in range(12):                                             # what the user changed outright counts less
        b = a * trust[:, None]
        rule = np.linalg.solve(a.T @ b + .3 * np.eye(a.shape[1]), b.T @ goal)
        trust = 1 / np.maximum(np.abs(goal - a @ rule).max(1), .5)
    rule = np.rint(rule * 4096).astype(np.int64)
    table, weights, colour = rule[:len(values)], rule[len(values):], np.unique(want[:own])
    out = _coloured(base, values, table, weights, colour)
    out[own:] = want[own:]
    return RULE + _sha(base) + _sha(out) + struct.pack('<6H', w, h, len(values), len(colour), own, 0) \
        + values.astype('<u2').tobytes() + rule.astype('<i4').tobytes() + colour.astype('<u2').tobytes() + want[own:].astype('<u2').tobytes()


def _by_rule(data: bytes, base) -> np.ndarray:
    w, h, n, colours_, own, _ = struct.unpack_from('<6H', data, 72)
    game = base((h, w))
    if _sha(game) != data[8:40]: raise ValueError('the tile under the user\'s paint is not the one it was painted on (another TTT1 import?)')
    at, parts = 84, []
    for kind, count in (('<u2', n), ('<i4', 3 * (n + 27)), ('<u2', colours_), ('<u2', w * (h - own))):
        parts.append(np.frombuffer(data, kind, count, at).astype(np.int64))
        at += count * int(kind[2])
    values, rule, colour, rows = parts
    rule = rule.reshape(-1, 3)
    out = _coloured(game, values, rule[:n], rule[n:], colour)
    out[own:] = rows.reshape(h - own, w)
    if _sha(out) != data[40:72]: raise ValueError('a damaged stock layer')
    return picture(out)


def split(layers: dict, ttt1: Path) -> dict:
    """The layers as the pack has them: the game's pictures taken out of the user's tiles on them."""
    out = dict(layers)
    for costume, tiles in STOCK.items():
        for i, source in tiles.items():
            img = out.pop(f'{costume}/tile{i:02d}', None)
            if img is not None:
                base, redrawn = under(ttt1, source, img.shape[:2]), REDRAWN.get(costume, {})
                out[f'{costume}/stock{i:02d}'] = pack.as_layer(ruled(img, base, redrawn[i]) if i in redrawn else taken_out(img, base))
    return out


def joined(layers: dict, ttt1: Path, only: str | None = None) -> dict:
    """The layers with their whole tiles again, from the player's TTT1 import (of one costume: `only`)."""
    out = dict(layers)
    for costume, tiles in STOCK.items():
        if only not in (None, costume): continue
        for i, source in tiles.items():
            got = out.pop(f'{costume}/stock{i:02d}', None)
            if got is not None:
                out[f'{costume}/tile{i:02d}'] = put_back(pack.from_layer(got), lambda shape: under(ttt1, source, shape))
    return out
