"""Ganryu's Legacy costumes, on his TTT1 model (a guest's: Ganryu-TTT1-arcade-P3; the user's
request, 2026-12-12, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, WHITE DOGI: his TTT1 P3 (the black kimono over the striped hakama) recoloured in the
look of his Tekken 1/2 white karate gi (the user's reference picture), the model untouched:
an overlay, texel by texel, so the cloth's folds and grain stay (each garment's Lab lightness
around one new mean, its contrast scaled, its hue the new colour's):
- the kimono (the top, its sleeves, the collar, the hanging pieces) white;
- the hakama white, its vertical pinstripes softened into the grain (blurred across, a part
  of them kept);
- the white crests (the chest, the back, the shoulders) the obi's blue (the cloth around them white);
- the obi (the striped band at the waist, the knot in front) blue: it runs round the waist,
  the top covers it at the back (the model's own layering).
The skin, the face, the hair and the sandals stay. Then Gouraud-shaded (smooth.gouraud on his
idle pose, as Michelle's LEGACY 1; the hanging skirt's row reusing its list's normals, as King's legs). .face and .acc P3's.
"""
from __future__ import annotations
from pathlib import Path
import numpy as np

from . import paint as P, tim as T, smooth as SM

NAME = 'Ganryu'
P3 = 'Ganryu-TTT1-arcade-P3'
IDLE = 'Ganryu-TTT1-idle.poses'                      # the pose the Gouraud normals are made on
# P3's tiles as the Expanded's converter lays them (VRAM place, words, rows): what the tile
# numbers below mean; another layout is not painted.
P3_LAYOUT = [(0, 0, 16, 64), (96, 80, 6, 24), (96, 104, 4, 24), (80, 0, 20, 32), (0, 64, 16, 64), (16, 0, 16, 64),
             (92, 32, 16, 24), (16, 64, 16, 64), (32, 0, 16, 64), (32, 64, 16, 64), (96, 56, 16, 24), (104, 0, 4, 16),
             (48, 0, 16, 64), (100, 104, 6, 16), (48, 64, 16, 64), (104, 16, 2, 16), (64, 0, 16, 64), (64, 64, 16, 64),
             (104, 80, 2, 16), (80, 64, 6, 32), (80, 32, 12, 32), (100, 0, 4, 24), (108, 0, 2, 16), (92, 56, 2, 8),
             (80, 96, 8, 32), (108, 16, 2, 16), (100, 24, 2, 8), (108, 32, 4, 16), (100, 120, 2, 8), (88, 64, 6, 32),
             (88, 96, 8, 32)]
TOP = (4, 5, 6, 14, 16, 17, 23, 29, 30)              # the kimono: chest, back, sleeves, collar, the hanging pieces
CRESTS = (14, 16)                                    # the white crests on the chest
HAKAMA = (3, 9, 12, 25)                              # the striped trousers (3: the obi on its top rows)
OBI_TILE, OBI_ROWS = 3, 12                           # tile 3's rows 0..11: the obi's black and white bands
KNOT = (1,)                                          # the obi's knot in front

# Lab: (mean lightness, contrast around it, a, b). The reference's gi: a cool white, its
# shadows grey-blue; its belt a royal blue.
WHITE = (80, .95, -.5, -3)                            # the folds' contrast as Hwoarang's white dobok (the user's choice C, 2026-12-12)
HAKAMA_WHITE = (78, .90, -.5, -3)
OBI_BLUE = (34, .16, 14, -52)
CREST = (34, .16, 14, -52)                           # the crests: the obi's blue (the user's choice, 2026-12-12)
CREST_LUMA = (120, 170)                              # a texel's original luma: cloth below, crest above (soft between)
# the hips' row (3: the top's skirt hanging over the hakama, behind and at the sides) has no room for a new
# normal: its prims take the nearest ones already in its list (the user's request, 2026-12-12)
GOURAUD_REUSE = (3,)
STRIPES_SIGMA, STRIPES_KEPT = 1.6, .3                # the hakama's pinstripes blurred across, this much of them kept


def _lab(img: np.ndarray) -> np.ndarray:
    return P.lab(img[..., :3].astype(float))


def overlay(img: np.ndarray, where: np.ndarray, colour, L: np.ndarray | None = None) -> np.ndarray:
    """The texels `where` in `colour` (mean L, contrast, a, b), their own lightness (or `L`)
    kept around the mean: the material shows through."""
    mean, k, a, b = colour
    out = img.copy()
    m = where & P.solid(img)
    if not m.any():
        return out
    L = _lab(img)[..., 0] if L is None else L
    new = np.stack([np.clip(mean + (L - L[m].mean()) * k, 0, 100), np.full_like(L, a), np.full_like(L, b)], -1)
    out[m, :3] = P.rgb(new[m])
    return out


def destriped(img: np.ndarray) -> np.ndarray:
    """The tile's Lab lightness with its vertical stripes softened: blurred across (x only),
    STRIPES_KEPT of the stripes added back."""
    L = _lab(img)[..., 0]
    s = P.solid(img).astype(float)
    k = np.exp(-.5 * (np.arange(-4, 5) / STRIPES_SIGMA) ** 2)

    def across(a):
        p = np.pad(a, ((0, 0), (4, 4)), mode='edge')
        return sum(w * p[:, i:i + a.shape[1]] for i, w in enumerate(k))
    soft = across(L * s) / np.maximum(across(s), 1e-6)
    return soft + (L - soft) * STRIPES_KEPT


def crest_weight(img: np.ndarray) -> np.ndarray:
    """0 (cloth) .. 1 (crest) by the texel's original luma."""
    lo, hi = CREST_LUMA
    return np.clip((P.luma(img) * 255 - lo) / (hi - lo), 0, 1)


def top(img: np.ndarray, crests: bool) -> np.ndarray:
    out = overlay(img, P.solid(img), WHITE)
    if crests:
        w = crest_weight(img)
        black = overlay(img, P.solid(img) & (w > 0), CREST)
        out[..., :3] = np.round(out[..., :3] * (1 - w[..., None]) + black[..., :3] * w[..., None]).astype(np.uint8)
    return out


def hakama(img: np.ndarray, obi_rows: int = 0) -> np.ndarray:
    rows = np.indices(img.shape[:2])[0]
    out = overlay(img, rows >= obi_rows, HAKAMA_WHITE, destriped(img))
    if obi_rows:
        out = overlay(out, rows < obi_rows, OBI_BLUE, _lab(img)[..., 0])
    return out


def white_dogi_tiles(data: bytes) -> dict[int, np.ndarray]:
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P3_LAYOUT:
        raise ValueError(f'{P3}.tim: not the layout this recipe knows (another TTT1 import?)')
    new = {}
    for t in tiles:
        img = T.decode(data, t)
        if t.index in TOP: new[t.index] = top(img, t.index in CRESTS)
        elif t.index in HAKAMA: new[t.index] = hakama(img, OBI_ROWS if t.index == OBI_TILE else 0)
        elif t.index in KNOT: new[t.index] = overlay(img, P.solid(img), OBI_BLUE)
    return new


def white_dogi(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder."""
    data = bytearray((ttt1 / f'{P3}.tim').read_bytes())
    tiles = T.parse(bytes(data))
    poses = ttt1 / IDLE
    if not poses.is_file():
        raise OSError(f'no {poses.name}')
    T.encode(data, tiles, white_dogi_tiles(bytes(data)))
    T.encode(data, tiles, P.user_paint(f'{NAME}-Legacy-1', tiles, bytes(data)))
    m, relocs = SM.gouraud((ttt1 / f'{P3}.3dm').read_bytes(), bytes(data), poses.read_bytes(), reuse=GOURAUD_REUSE)
    files = {'tim': bytes(data), '3dm': m, 'relocs': relocs}
    for ext in ('face', 'acc'):
        f = ttt1 / f'{P3}.{ext}'
        if f.is_file():
            files[ext] = f.read_bytes()
    return files


COSTUMES = [(1, white_dogi, 'WHITE DOGI')]
