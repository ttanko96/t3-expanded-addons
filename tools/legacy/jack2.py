"""Jack-2's Legacy costumes, on his TTT1 model (a guest's: Jack2-TTT1-arcade-P1; the user's
request, 2026-12-01, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, TEKKEN 1 KHAKI: his TTT1 P1 (the grey tank top, the green camouflage) in the
lighter khaki of his Tekken 1 look (the user's reference picture): the camouflage trousers
sand and brown (the olive belt with them), the tank top light khaki, texel by texel, their
pattern and shading kept; only the clothes (the gloves, the boots, the buckle, the skin and
the hair stay). The model's other files (.3dm, .relocs) are P1's.
"""
from __future__ import annotations
import math
from pathlib import Path
import numpy as np

from . import paint as P, tim as T

NAME = 'Jack2'
P1 = 'Jack2-TTT1-arcade-P1'
# P1's tiles as the Expanded's converter lays them (VRAM place, words, rows): what the tile
# numbers below mean; another layout is not painted.
P1_LAYOUT = [(64, 80, 8, 32), (72, 80, 8, 32), (32, 64, 8, 64), (88, 0, 32, 34), (84, 34, 32, 34), (0, 0, 16, 64),
             (0, 64, 16, 64), (16, 0, 16, 64), (40, 64, 8, 64), (80, 0, 8, 32), (16, 64, 16, 64), (48, 80, 16, 32),
             (32, 0, 16, 64), (80, 32, 4, 24)]
CAMO = (2, 3, 4)                       # the trousers (3, 4: the belt, olive too, and its buckle on their top)
TOP = (6, 7)                           # the tank top (the shoulders' skin on the same tiles: kept)
# The trousers' texels: all of them, the camouflage's dark patches (nearly grey, Lab chroma
# under 3: a green filter left them dark blue-grey among the brown, the user's report,
# 2026-12-01) and the olive belt with them, but the buckle (tiles 3, 4: in the top BUCKLE_ROWS
# rows, warm and saturated: chroma over 10, hue 40..100 degrees, gold; the camouflage's greens
# are 108..144, the belt loops' greys bluish). Each one L * k + l0, its hue from brown (dark) to sand (light), chroma c0 + C * c.
# The reference's trousers: L 15..48, C about 24.
BUCKLE_ROWS, BUCKLE_CHROMA, BUCKLE_HUE = 8, 10, (40, 100)
CAMO_TONE = (1.6, -7, 16, .7)
CAMO_HUE = (66, 86, 20, 45)            # hue at L <= 20 .. hue at L >= 20 + 45
# The tank top's texels: its greys (Lab chroma under 12; the skin's is about 41), each one
# L * k + l0 at one khaki (the reference's tank top: L 35..74, C about 25, hue about 73).
TOP_CHROMA = 12
TOP_TONE = (1.1, 18)
TOP_KHAKI = (76, 22)                   # hue, chroma


def _lab(img: np.ndarray):
    lab = P.lab(img[..., :3].astype(float))
    return lab, np.hypot(lab[..., 1], lab[..., 2])


def buckle(img: np.ndarray) -> np.ndarray:
    """The buckle's texels (tiles 3, 4)."""
    lab, chroma = _lab(img)
    hue = np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))
    top = np.indices(chroma.shape)[0] < BUCKLE_ROWS
    return P.solid(img) & top & (chroma > BUCKLE_CHROMA) & (hue > BUCKLE_HUE[0]) & (hue < BUCKLE_HUE[1])


def camo(img: np.ndarray) -> np.ndarray:
    """The tile's camouflage sand and brown, every texel but the buckle's."""
    k, l0, c0, c = CAMO_TONE
    dark, light, at, span = CAMO_HUE
    out = img.copy()
    lab, chroma = _lab(img)
    mask = P.solid(img) & ~buckle(img)
    L = lab[..., 0] * k + l0
    h = np.radians(dark + (light - dark) * np.clip((L - at) / span, 0, 1))
    C = c0 + chroma * c
    new = np.stack([L, C * np.cos(h), C * np.sin(h)], -1)
    out[mask, :3] = P.rgb(new[mask])
    return out


def tank_top(img: np.ndarray) -> np.ndarray:
    """The tile's greys khaki, the others (the skin) as they are."""
    k, l0 = TOP_TONE
    hue, c = TOP_KHAKI
    out = img.copy()
    lab, chroma = _lab(img)
    mask = P.solid(img) & (chroma < TOP_CHROMA)
    h = math.radians(hue)
    L = lab[..., 0] * k + l0
    new = np.stack([L, np.full_like(L, c * math.cos(h)), np.full_like(L, c * math.sin(h))], -1)
    out[mask, :3] = P.rgb(new[mask])
    return out


def tekken1_khaki_tiles(data: bytes) -> dict[int, np.ndarray]:
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P1_LAYOUT:
        raise ValueError(f'{P1}.tim: not the layout this recipe knows (another TTT1 import?)')
    new = {}
    for t in tiles:
        if t.index in CAMO:
            new[t.index] = camo(T.decode(data, t))
        elif t.index in TOP:
            new[t.index] = tank_top(T.decode(data, t))
    return new


def tekken1_khaki(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder."""
    data = bytearray((ttt1 / f'{P1}.tim').read_bytes())
    T.encode(data, T.parse(bytes(data)), tekken1_khaki_tiles(bytes(data)))
    files = {'tim': bytes(data)}
    for ext in ('3dm', 'relocs', 'face', 'acc'):
        f = ttt1 / f'{P1}.{ext}'
        if f.is_file():
            files[ext] = f.read_bytes()
    return files


COSTUMES = [(1, tekken1_khaki, 'TEKKEN 1 KHAKI')]
