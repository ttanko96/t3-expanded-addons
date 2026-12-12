"""P.Jack's Legacy costumes, on his TTT1 model (a guest's: Pjack-TTT1-arcade-P1; the user's
request, 2026-12-01, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, TEKKEN 2 BLUE: his TTT1 P1 (the green camouflage) in the colours of his Tekken 2
second costume (the user's reference picture): the camouflage trousers, the tank top and the
cap blue, texel by texel, their pattern and shading kept; only the clothes ("only the clothes,
not the metal parts": the metal body, its red and green cables, the boots and the belt stay).
The model's other files (.3dm, .relocs) are P1's.
"""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np

from . import paint as P, tim as T

NAME = 'Pjack'
P1 = 'Pjack-TTT1-arcade-P1'
# P1's tiles as the Expanded's converter lays them (VRAM place, words, rows): what the tile
# numbers below mean; another layout is not painted.
P1_LAYOUT = [(80, 32, 16, 32), (0, 0, 32, 32), (96, 32, 8, 64), (96, 96, 16, 32), (116, 0, 8, 32), (120, 32, 8, 32),
             (0, 32, 32, 32), (124, 0, 4, 16), (100, 0, 16, 32), (0, 64, 32, 32), (0, 96, 32, 32), (104, 32, 16, 32),
             (104, 64, 16, 32), (32, 0, 32, 32), (32, 32, 32, 32), (112, 96, 16, 32), (32, 64, 16, 64), (48, 64, 16, 64),
             (64, 0, 16, 64), (64, 64, 32, 32), (80, 0, 20, 32), (64, 96, 32, 32), (120, 64, 8, 32)]
CAMO = (2, 3, 4, 5)                    # the trousers (4, 5: the belt on their top, grey: kept)
TOP = (6, 9, 10, 13, 14, 15)           # the tank top (9, 10, 13, 14 with the metal chest: its green texels only)
CAP = (7,)
# The clothes' texels: green (Lab chroma over 6, hue 80..180 degrees); the metal's cables
# are on other tiles. Each one blue (Lab hue -80 degrees, the reference's navy: its trousers
# L 4..19, b -21..-37) with its lightness and chroma scaled: L * k + l0, C * c + c0.
GREEN_CHROMA, GREEN_HUE = 6, (80, 180)
# the tank top's tiles share theirs with the metal chest: its greenish greys are under 8, the
# cloth's green 9 and over (measured on tiles 9, 10, 13, 14)
TOP_CHROMA = 8.5
BLUE_HUE = -80
CAMO_TONE, TOP_TONE, CAP_TONE = (.5, 1, 1.6, 6), (.6, 2, 1.3, 8), (.5, 1, 1.6, 8)


REGION = 24                            # a patch of cloth: at least this many green texels side by side
# (the metal chest beside the tank top, tiles 9, 10, 13, 14, has scattered greenish greys:
# they went blue as specks on the back, the user's report, 2026-12-01)


def regions(mask: np.ndarray, least: int) -> np.ndarray:
    """The mask's 4-connected patches of `least` texels or more."""
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    keep = np.zeros_like(mask, bool)
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        seen[y0, x0] = True
        patch, todo = [], [(y0, x0)]
        while todo:
            y, x = todo.pop()
            patch.append((y, x))
            for v, u in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= v < h and 0 <= u < w and mask[v, u] and not seen[v, u]:
                    seen[v, u] = True
                    todo.append((v, u))
        if len(patch) >= least:
            ys, xs = zip(*patch)
            keep[list(ys), list(xs)] = True
    return keep


def cloth_mask(img: np.ndarray, least_chroma: float = GREEN_CHROMA) -> np.ndarray:
    """The tile's cloth: its green texels in patches (not the metal's lone greenish ones),
    and the small holes inside a patch (a darker fold) with them."""
    lab = P.lab(img[..., :3].astype(float))
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))
    green = P.solid(img) & (chroma > least_chroma) & (hue > GREEN_HUE[0]) & (hue < GREEN_HUE[1])
    cloth = regions(green, REGION)
    holes = P.solid(img) & ~cloth & ~regions(P.solid(img) & ~cloth, REGION)
    return cloth | holes


def blue(img: np.ndarray, tone, least_chroma: float = GREEN_CHROMA) -> np.ndarray:
    """The tile's cloth blue (`tone`: L * k + l0, C * c + c0), the others as they are."""
    k, l0, c, c0 = tone
    out = img.copy()
    lab = P.lab(img[..., :3].astype(float))
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    cloth = cloth_mask(img, least_chroma)
    h = math.radians(BLUE_HUE)
    c_new = c0 + chroma * c
    new = np.stack([l0 + lab[..., 0] * k, c_new * math.cos(h), c_new * math.sin(h)], -1)
    out[cloth, :3] = P.rgb(new[cloth])
    return out


def tekken2_blue_tiles(data: bytes) -> dict[int, np.ndarray]:
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P1_LAYOUT:
        raise ValueError(f'{P1}.tim: not the layout this recipe knows (another TTT1 import?)')
    new = {}
    for t in tiles:
        tone = CAMO_TONE if t.index in CAMO else TOP_TONE if t.index in TOP else CAP_TONE if t.index in CAP else None
        if tone:
            new[t.index] = blue(T.decode(data, t), tone, TOP_CHROMA if t.index in TOP else GREEN_CHROMA)
    return new


def tekken2_blue(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder."""
    data = bytearray((ttt1 / f'{P1}.tim').read_bytes())
    T.encode(data, T.parse(bytes(data)), tekken2_blue_tiles(bytes(data)))
    files = {'tim': bytes(data)}
    for ext in ('3dm', 'relocs', 'face', 'acc'):
        f = ttt1 / f'{P1}.{ext}'
        if f.is_file():
            files[ext] = f.read_bytes()
    return files


COSTUMES = [(1, tekken2_blue, 'TEKKEN 2 BLUE')]
