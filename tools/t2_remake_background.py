#!/usr/bin/env python3
"""Tekken 2 Content's Stages, Remake: one stage's pack from its background
(tools/data/t2_remake_backgrounds.json, its picture from the patches
tools/t2_remake_patch.py opened: workspace/t2-stages/pictures/), as the
user's builds of 2026-12-04..08 made them (workspace/dev/clean-t2/
test_360.py and the stages' *_build.sh: this is that, its previews and
paths left out).

    python tools/t2_remake_background.py --stage N [--out <t2-stages folder>] [--disc ...] [--tekken3 ...] [--like ...]

- the picture: 24 columns of 64 texels, twice round (repeat 2: 180
  degrees a picture), its rows exactly the frame (no fill), turned "roll"
  texels; "twice" side by side with itself (48 columns, the second half's
  cells the first's);
- the stage's recipe (tools/data/t2_remake_stages.json) in the Classic's
  frame (t2_remake_stage.classic_cfg()), "extra" merged into it (its
  "scenery_merge" into the scenery, "ship_wake" the ship's foam);
- its animations: the generator's own, and the background's (the wind,
  the clouds drifting, the water, the flames, the lamps; tools/
  t2_remake_wind/): every cell of their rows a weave of one shared loop;
  a flare's flame, chimney smoke, blinking lamps (flame_frames(),
  smoke_frames(), blink_frames()), the harbour's water (harbour_animation());
- Unknown's wolf area and the letters' place kept free (no wolf cut: one
  pack), the palettes in long runs, else short ones; the animations'
  frames past the VRAM (T2AN, t2_remake_stages.rewritten()).

Each stage in a process of its own (the generator's settings and the
animations' hooks are the module's: t2_remake_stages.convert() runs this
file once per stage). The last line it prints: "RESULT {json}".
"""
from __future__ import annotations

import argparse
import copy
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
sys.path.insert(1, str(ADDON / 'tools/t2_remake_wind'))
import tekken2_stages as classic  # noqa: E402
import t2_remake_stages as rs  # noqa: E402
from disc_image import open_disc  # noqa: E402

gen = rs.gen
COLS = 24
BACKGROUNDS = ADDON / 'tools/data/t2_remake_backgrounds.json'
PICTURE_LIST = ADDON / 'tools/data/t2_remake_pictures.json'


def backgrounds() -> dict:
    """{stage: its entry} of tools/data/t2_remake_backgrounds.json."""
    return {int(k): v for k, v in json.loads(BACKGROUNDS.read_text(encoding='utf-8'))['stages'].items()}


def flame_frames(pic, spec):
    """"weave" {"flame": true, "cell": [row, column], "pivot": [x, y] the
    flame's foot in the cell, "height" its texels, "frames", "lean"}: a
    flare's flame burning in one cell of the picture: the flame taken out
    (the sky round it in its place), then drawn again each frame from its
    foot, longer or shorter, swaying, brighter or dimmer; nothing else of
    the cell moves. As weave_frames() returns: the cell, its 16 colours,
    per frame its indices."""
    row, col = spec['cell']
    cell = pic[64 * row:64 * row + 64, 64 * col:64 * col + 64].astype(float)
    px, py = spec['pivot']
    hgt = spec.get('height', 11)
    lum = cell @ np.array([0.3, 0.59, 0.11])
    yy, xx = np.mgrid[0:64, 0:64]
    near = (yy <= py + 1) & (yy >= py - hgt - 3) & (np.abs(xx - px - (py - yy) * 0.45) <= 6)
    flame = near & (lum > spec.get('bright', 70)) & (cell[..., 0] > 1.3 * cell[..., 2])
    grow = flame.copy()
    for _ in range(2):                              # a texel round it too (its glow's edge)
        grow[1:] |= grow[:-1]; grow[:-1] |= grow[1:]; grow[:, 1:] |= grow[:, :-1]; grow[:, :-1] |= grow[:, 1:]
    grow &= near
    bg = cell.copy()
    for y in range(64):                             # the sky in its place: the row's sky either side
        xs = np.nonzero(grow[y])[0]
        if len(xs):
            side = [x for x in list(range(xs.min() - 4, xs.min())) + list(range(xs.max() + 1, xs.max() + 5))
                    if 0 <= x < 64]
            bg[y, xs] = cell[y, side].mean(0)
    bgl = bg @ np.array([0.3, 0.59, 0.11])
    alpha = np.clip((lum - bgl) / spec.get('soft', 45), 0, 1) * grow
    n = spec.get('frames', 16)
    t = 2 * np.pi * np.arange(n) / n
    rnd = np.random.default_rng(spec.get('seed', 5))
    ph = rnd.uniform(0, 2 * np.pi, 6)
    scale = 1 + 0.14 * np.sin(2 * t + ph[0]) + 0.07 * np.sin(5 * t + ph[1])
    sway = spec.get('sway', 1.6) * (np.sin(t + ph[2]) + 0.4 * np.sin(3 * t + ph[3]))
    bright = 1 + 0.12 * np.sin(3 * t + ph[4]) + 0.06 * np.sin(7 * t + ph[5])

    def sample(img, u, v):
        u0, v0 = np.clip(np.floor(u).astype(int), 0, 62), np.clip(np.floor(v).astype(int), 0, 62)
        fu, fv = np.clip(u - u0, 0, 1), np.clip(v - v0, 0, 1)
        if img.ndim == 3:
            fu, fv = fu[..., None], fv[..., None]
        return (img[v0, u0] * (1 - fu) * (1 - fv) + img[v0, u0 + 1] * fu * (1 - fv)
                + img[v0 + 1, u0] * (1 - fu) * fv + img[v0 + 1, u0 + 1] * fu * fv)
    frames = []
    for f in range(n):
        up = np.clip(py - yy, 0, None)              # texels above the foot
        v = py - up / scale[f]
        u = xx - sway[f] * up / hgt
        a = sample(alpha, u, v) * (yy <= py + 1)
        c = sample(cell, u, v) * bright[f]
        frames.append(bg * (1 - a[..., None]) + np.clip(c, 0, 255) * a[..., None])
    colours, _ = gen.sixteen(np.concatenate(frames + [cell]))
    shown = gen.rgb_of(np.array(colours, np.uint16))
    idx = [((fr.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for fr in frames]
    return (row, col), colours, idx


_smoke = {}


def smoke_frames(pic, spec):
    """"weave" {"smoke": true, "cell": [row, column], "span": [first, last]
    column the plume covers, "sources": [[x, y], ...] the chimneys' tops (in
    the span's texels), "dir": [dx, dy] the plume's way, "length", "frames",
    "seed"}: chimney smoke rising: the smoke taken out (the row's sky either
    side in its place), then each frame puffs drawn along the plume, moved
    on by a step, a whole loop one round; the plume's shape (where it is,
    how thick) the picture's own. One call per cell of the span, the same
    frames (the cells in step)."""
    row, col = spec['cell']
    c0, c1 = spec['span']
    key = (row, c0, c1)
    if key not in _smoke:
        a = pic[64 * row:64 * row + 64, 64 * c0:64 * c1 + 64].astype(float)
        H, W = a.shape[:2]
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.array(spec.get('dir', [0.67, -0.74]), float)
        d /= np.linalg.norm(d)
        nv = np.array([-d[1], d[0]])
        L = spec.get('length', 60)
        geo, band = [], np.zeros((H, W), bool)
        for sx, sy in spec['sources']:
            s = (xx - sx) * d[0] + (yy - sy) * d[1]
            n = (xx - sx) * nv[0] + (yy - sy) * nv[1]
            band |= (s >= -1) & (s <= L) & (np.abs(n) <= 2.5 + 0.18 * s) & (yy < sy)
            geo.append((s, n))
        bg = a.copy()
        for y in range(H):                          # the sky in its place: the row's either side
            xs = np.nonzero(band[y])[0]
            if len(xs):
                lft = [x for x in range(xs.min() - 4, xs.min()) if x >= 0]
                rgt = [x for x in range(xs.max() + 1, xs.max() + 5) if x < W]
                lv = a[y, lft].mean(0) if lft else a[y, rgt].mean(0)
                rv = a[y, rgt].mean(0) if rgt else lv
                t = (xs - xs.min() + 1) / (xs.max() - xs.min() + 2)
                bg[y, xs] = lv * (1 - t[:, None]) + rv * t[:, None]
        diff = (a - bg) * band[..., None]
        dl = diff @ np.array([0.3, 0.59, 0.11])
        tint = diff.sum((0, 1)) / max(dl.sum(), 1)  # the smoke's colour per unit of light
        env = np.clip(dl, 0, None)
        for _ in range(3):                          # its shape, softened
            e = env.copy()
            e[1:-1, 1:-1] = (env[1:-1, 1:-1] * 4 + env[:-2, 1:-1] + env[2:, 1:-1] + env[1:-1, :-2] + env[1:-1, 2:]) / 8
            env = e * band
        n_fr = spec.get('frames', 24)
        P = spec.get('loop', 32)                    # texels a puff rises in one round
        rnd = np.random.default_rng(spec.get('seed', 9))
        phs = [rnd.uniform(0, 2 * np.pi, 3) for _ in geo]
        frames = []
        for f in range(n_fr):
            dens, wsum = np.zeros((H, W)), np.zeros((H, W))
            for (s, n), ph in zip(geo, phs):
                u = 2 * np.pi * (s - P * f / n_fr) / P
                tex = (1 + 0.55 * np.sin(2 * u + 0.35 * n + ph[0]) + 0.35 * np.sin(3 * u - 0.5 * n + ph[1])
                       + 0.2 * np.sin(5 * u + 0.8 * n + ph[2]))
                w = np.exp(-n ** 2 / (2 * (2 + 0.18 * np.clip(s, 0, None)) ** 2))
                dens += w * np.clip(tex, 0, None); wsum += w
            dens = dens / np.maximum(wsum, 1e-6)
            dens = spec.get('gain', 1.0) * (dens / 2.1) ** spec.get('sharp', 1.0) * 2.1   # distinct puffs
            frames.append(np.where(band[..., None], np.clip(bg + (env * dens)[..., None] * tint, 0, 255), a))
        if spec.get('lamps'):
            # the chimneys' warning lamps blinking with the smoke ("lamps"
            # [x, y] of the picture, lit the first "on" frames of the loop)
            lamps = [(x - 64 * c0, y - 64 * row) for x, y in spec['lamps']]
            frames = [fr if f < spec.get('on', n_fr // 3) else lamp_off(fr, lamps) for f, fr in enumerate(frames)]
        _smoke[key] = (a, frames)
    a, frames = _smoke[key]
    x0 = 64 * (col - c0)
    cut = [fr[:, x0:x0 + 64] for fr in frames]
    colours, _ = gen.sixteen(np.concatenate(cut + [a[:, x0:x0 + 64]]))
    shown = gen.rgb_of(np.array(colours, np.uint16))
    idx = [((fr.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for fr in cut]
    return (row, col), colours, idx


def harbour_animation(cfg, cells, vr, pic):
    """"clouds" {"harbour": true, "row", "water": {"row": the next}, "extras":
    false, "from" (texels of the first row: the shoreline's foot), "ripple",
    "wave", "frames", "glitter"}: the harbour's two rows as one strip of
    water (laid side by side as Cambodia's cloud and lake rows, one ANIM):
    from the shoreline down the picture drawn aside by ripples, more toward
    the strip's foot (the nearer water), running along it; on the
    brightest reflections "glitter" of the pixels take the cell's brightest
    colour now and then. Each cell's own 16 colours, only its indices
    change. As cloud_animation() returns."""
    spec = cfg['clouds']
    n, amp, y0 = spec.get('frames', 16), spec.get('ripple', 1.5), spec.get('from', 28)
    r0 = spec['row']
    r1 = spec['water']['row'] if 'water' in spec else r0    # one row: still at its foot (the row under it)
    assert r1 in (r0, r0 + 1), 'the harbour: one row, or two one under the other'
    strip = pic[64 * r0:64 * r1 + 64].astype(float)
    h, w = strip.shape[:2]
    cols = len(cells) // (r1 - r0 + 1)
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    grow = np.clip((yy - y0 + 1) / max(1, h - y0), 0, 1) * (yy >= y0)
    if r1 == r0:
        grow = np.sin(np.pi * grow) * (yy < h - 1)        # most in the middle of the water, none at the foot
    lum = strip @ np.array([0.3, 0.59, 0.11])
    path = (yy >= y0) & (lum > np.percentile(lum[int(y0):], spec.get('path', 85)))
    twinkle = np.random.default_rng(spec.get('seed', 33)).uniform(0, 1, (h, w))
    places = []
    for f in range(n):
        t = 2 * np.pi * f / n
        dx = amp * (0.35 + grow) * grow * (np.sin(t - 2 * np.pi * xx / spec.get('wave', 48) + 0.9 * yy)
                                           + 0.4 * np.sin(2 * t + 2 * np.pi * xx / 23 + 1.7 * yy))
        sx = (xx - dx) % w
        x0 = np.floor(sx).astype(int) % w
        fx = (sx - np.floor(sx))[..., None]
        yi = yy.astype(int)
        img = strip[yi, x0] * (1 - fx) + strip[yi, (x0 + 1) % w] * fx
        g = vr.frame_run(len(cells))        # (past the VRAM: T2AN)
        for k, (idx, colours, clut, _) in enumerate(cells):
            rr, c = divmod(k, cols)
            sl = (slice(64 * rr, 64 * rr + 64), slice(64 * c, 64 * c + 64))
            shown = gen.rgb_of(np.array(colours, np.uint16))
            new = ((img[sl].reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64)
            new = np.where(grow[sl] > 0, new, idx)
            on = path[sl] & (np.abs(twinkle[sl] - (f + 0.5) / n) < spec.get('glitter', 0.04) / 2)
            new = np.where(on, int((shown @ np.array([0.3, 0.59, 0.11])).argmax()), new)
            vr.picture(new.astype(np.uint16), None, at=g + k, clut=clut)
        places.append(((g % 64) * 16, 512 + (g // 64) * 64))
    return None, cells[0][3], places, None


def lamp_off(img, lamps):
    """img with its lamps ([x, y] texels, and their glow: the neighbours
    brighter than round them) out: the colour round them in their place."""
    img = img.copy()
    h, w = img.shape[:2]
    lum = img @ np.array([0.3, 0.59, 0.11])
    mask = np.zeros((h, w), bool)
    for x, y in lamps:
        if 0 <= x < w and 0 <= y < h:
            mask[y, x] = True
    ring = mask.copy()
    for _ in range(2):
        ring[1:] |= ring[:-1]; ring[:-1] |= ring[1:]; ring[:, 1:] |= ring[:, :-1]; ring[:, :-1] |= ring[:, 1:]
    rest = ~ring
    glow = ring & (lum > np.median(lum[rest]) + 15) if rest.any() else ring
    mask |= glow
    out = img.copy()
    for y, x in zip(*np.nonzero(mask)):
        y0, y1, x0, x1 = max(0, y - 3), min(h, y + 4), max(0, x - 3), min(w, x + 4)
        keep = ~mask[y0:y1, x0:x1]
        if keep.any():
            out[y, x] = img[y0:y1, x0:x1][keep].mean(0)
    return out


def blink_frames(pic, spec):
    """"weave" {"blink": true, "cell": [row, column], "lamps": [[x, y], ...]
    of the picture (texels), "frames", "on"}: warning lamps blinking: lit
    the first "on" frames of the loop, out the rest (their glow too), the
    cell otherwise as it is. As weave_frames() returns."""
    row, col = spec['cell']
    cell = pic[64 * row:64 * row + 64, 64 * col:64 * col + 64].astype(float)
    lamps = [(x - 64 * col, y - 64 * row) for x, y in spec['lamps']]
    dark = lamp_off(cell, lamps)
    n, on = spec.get('frames', 24), spec.get('on', 8)
    colours, _ = gen.sixteen(np.concatenate([cell, dark]))
    shown = gen.rgb_of(np.array(colours, np.uint16))
    lit, out = [((im.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for im in (cell, dark)]
    return (row, col), colours, [lit if f < on else out for f in range(n)]

def build(stage: int, out: Path, disc: Path, tekken3: Path, like: Path | None) -> dict:
    """The stage's pack into out/remake/stageNN.ast (out: workspace/t2-stages,
    its pictures/ from the patches); like: the lightning's "like" pack
    (t2_remake_stages.write_like()), None: no flashes. Returns its report."""
    spec = backgrounds()[stage]
    entry = json.loads(PICTURE_LIST.read_text(encoding='utf-8'))['pictures'][spec['picture']]
    pictures = out / rs.PICTURES
    cols, repeat, rows = COLS, spec.get('repeat', 2), entry['rows']
    picture = np.asarray(Image.open(pictures / spec['picture']).convert('RGB'), np.float32)
    if picture.shape[:2] != (64 * rows, 64 * cols):
        raise ValueError(f'{spec["picture"]}: {picture.shape[1]} x {picture.shape[0]}, not {64 * cols} x {64 * rows}')
    # roll (texels of the frame): what the camera sees when the fight starts
    if spec.get('roll'):
        picture = np.roll(picture, spec['roll'], axis=1)

    owner = rs.owners()[stage]
    base = gen.DATA['arcade'][owner]
    frame = gen.DATA['frames'].get(owner) or {'shift': 0, 'y': [1.0, 0], 'old': [1536, 512], 'hd': [2000, 667]}
    frame = dict(frame, shift=0)
    cfg = gen.classic_cfg(base, picture, 0, frame, repeat)
    for key in ('sea', 'pool', 'clouds', 'water'):
        if key in cfg:
            cfg[key]['row'] = min(max(cfg[key]['row'], 0), rows - 1)
    extra = copy.deepcopy(spec.get('extra', {}))
    meadow = extra.get('meadow')
    if isinstance(meadow, dict) and meadow.get('pines_picture'):
        meadow['pines_picture'] = str(pictures / meadow['pines_picture'])
    cfg.update(extra)
    if spec.get('twice'):
        # the old recipes' "twice": the picture side by side with itself (48
        # columns, repeat 1, the same degrees), the second half's cells the
        # first's (no VRAM) but where the moon is: the moon there once a round
        cfg['twice'] = True
        cfg['_picture'] = np.concatenate([cfg['_picture'], cfg['_picture']], axis=1)
        cfg['columns'] *= 2
        cols *= 2
    if cfg.get('moon'):
        cfg['_moonless'] = cfg['_picture'].astype(float).copy()
        cfg['_picture'] = gen.moon_over(cfg['_moonless'], cfg['moon'], 0.0)
    # "scenery_merge": keys merged into the recipe's scenery (a dict value into its dict)
    for k, v in cfg.pop('scenery_merge', {}).items():
        cfg['scenery'][k] = dict(cfg['scenery'].get(k, {}), **v) if isinstance(v, dict) else v
    if 'ship_wake' in cfg:
        cfg['ship'] = dict(cfg['ship'], wake=cfg.pop('ship_wake'))     # the ship's foam (its wake)

    wind = {}
    wind_frames = None
    if cfg.get('wind'):
        # the wind (aki_wind.py): every cell of its rows an animation in one shared
        # loop, the weave's cells (flame, smoke, lamps) among them on the moving sky
        import aki_wind
        specials = cfg.get('weave') if isinstance(cfg.get('weave'), list) else [cfg['weave']] if cfg.get('weave') else []
        by_cell = {tuple(w['cell']): w for w in specials}
        r0, r1 = cfg['wind']['rows']
        period = cfg['wind'].get('period', 8)
        cfg['weave'] = [dict(by_cell.get((r, c), {}), cell=[r, c], wind=True,
                             period=period // 2 if by_cell.get((r, c), {}).get('flame') else period)
                        for r in range(r0, r1 + 1) for c in range(cols)]
        cfg['weave'] += [w for w in specials if not r0 <= w['cell'][0] <= r1]

        def wind_frames(pic, s):
            if 'w' not in wind:
                wind['w'] = aki_wind.Wind(gen, pic, cfg['wind'], specials)
            return wind['w'].frames(s)
    elif cfg.get('foliage'):
        # the wind in the trees and the grass (gw_wind.py, the Great Wall's): every
        # cell of its rows an animation in one shared loop, only the leaves and grass moving
        import gw_wind
        r0, r1 = cfg['foliage']['rows']
        period = cfg['foliage'].get('period', 8)
        cfg['weave'] = [dict(cell=[r, c], wind=True, period=period) for r in range(r0, r1 + 1) for c in range(cols)]

        def wind_frames(pic, s):
            if 'w' not in wind:
                wind['w'] = gw_wind.Foliage(gen, pic, cfg['foliage'])
            return wind['w'].frames(s)
    elif cfg.get('meadow'):
        # the Hills' wind (hills_wind.py): the clouds drifting a little, the
        # leaves and the meadow (its flowers too) in the wind, one shared loop
        import hills_wind
        r0, r1 = cfg['meadow']['rows']
        period = cfg['meadow'].get('period', 8)
        cfg['weave'] = [dict(cell=[r, c], wind=True, period=period) for r in range(r0, r1 + 1) for c in range(cols)]
        # the Serene Forest's wolves in the bushes (sf_wind.py): their cells outside the rows too
        if cfg['meadow'].get('eyes'):
            import sf_wind
            for r, c in sf_wind.cells_of(cfg['meadow']['eyes'], r0, r1):
                cfg['weave'].append(dict(cell=[r, c], wind=True, period=period))
        # the Grand Canyon: the river's and the pines' cells outside the rows (gc_wind.py)
        if cfg['meadow'].get('canyon'):
            import gc_wind
            for r, c in gc_wind.cells_of(cfg['meadow']):
                cfg['weave'].append(dict(cell=[r, c], wind=True, period=period))

        def wind_frames(pic, s):
            if 'w' not in wind:
                m = cfg['meadow']
                if m.get('canyon'):             # the Grand Canyon: the river glinting, the pines (gc_wind.py)
                    import gc_wind
                    wind['w'] = gc_wind.Canyon(gen, pic, m)
                elif m.get('fin'):              # the Beach: a shark's fin far out (beach_wind.py)
                    import beach_wind
                    wind['w'] = beach_wind.Beach(gen, pic, m)
                elif m.get('bell'):             # the Korean temple: the bell swinging (kr_wind.py)
                    import kr_wind
                    wind['w'] = kr_wind.Temple(gen, pic, m)
                elif m.get('leaffall') or m.get('eyes'):
                    # the Serene Forest: the dark canopy too, falling leaves, wolves' eyes (sf_wind.py)
                    import sf_wind
                    wind['w'] = sf_wind.Forest(gen, pic, m)
                elif m.get('chimney'):          # Morning Fields: the farmhouse's chimney smoking (mf_wind.py)
                    import mf_wind
                    wind['w'] = mf_wind.Farm(gen, pic, m)
                elif m.get('dust'):             # Arizona: a dusty haze drifting low (az_wind.py)
                    import az_wind
                    wind['w'] = az_wind.Desert(gen, pic, m)
                else:
                    wind['w'] = hills_wind.Meadow(gen, pic, m)
            return wind['w'].frames(s)
    elif cfg.get('lake'):
        # Cambodia's sky and lake (cam_wind.py): every cell of its rows an
        # animation in one shared loop, the clouds drifting, the water rippling
        import cam_wind
        r0, r1 = cfg['lake']['rows']
        period = cfg['lake'].get('period', 8)
        cfg['weave'] = [dict(cell=[r, c], wind=True, period=period) for r in range(r0, r1 + 1) for c in range(cols)]

        def wind_frames(pic, s):
            if 'w' not in wind:
                wind['w'] = cam_wind.Lake(gen, pic, cfg['lake'])
            return wind['w'].frames(s)
    elif cfg.get('temple'):
        # the Pagoda's candle flames swaying, its lanterns flickering, the
        # censer's smoke rising (pg_wind.py): every cell with flame light or the
        # smoke an animation in one shared loop (the statues' eyes' cells not)
        import pg_wind
        wind['w'] = pg_wind.Temple(gen, cfg['_picture'], cfg['temple'])
        period = cfg['temple'].get('period', 3)
        cfg['weave'] = [dict(cell=[r, c], wind=True, period=period) for r, c in wind['w'].cells(cols)]
        print(f"temple: {wind['w'].n} flames, cells {len(cfg['weave'])}", flush=True)

        def wind_frames(pic, s):
            if 'p' not in wind:         # the picture as the generator has it (graded)
                wind['p'] = pg_wind.Temple(gen, pic, cfg['temple'])
            return wind['p'].frames(s)
    elif cfg.get('hk'):
        # Hong Kong Rooftop's clouds drifting, harbour rippling, neon flickering,
        # beacons blinking (hk_wind.py): every cell that changes an animation in one shared loop
        import hk_wind
        wind['w'] = hk_wind.Harbour(gen, cfg['_picture'], cfg['hk'])
        period = cfg['hk'].get('period', 8)
        cfg['weave'] = [dict(cell=[r, c], wind=True, period=period) for r, c in wind['w'].cells(cols)]
        print(f"hk: beacons {wind['w'].n_beacons}, cells {len(cfg['weave'])}", flush=True)

        def wind_frames(pic, s):
            if 'p' not in wind:         # the picture as the generator has it (graded)
                wind['p'] = hk_wind.Harbour(gen, pic, cfg['hk'])
            return wind['p'].frames(s)
    elif cfg.get('nyc'):
        # New York City's clouds drifting, harbour rippling, the torch's flame,
        # two windows going out and lighting again (nyc_wind.py): every cell that
        # changes an animation in one shared loop
        import nyc_wind
        wind['w'] = nyc_wind.City(gen, cfg['_picture'], cfg['nyc'])
        period = cfg['nyc'].get('period', 8)
        cfg['weave'] = [dict(cell=[r, c], wind=True, period=period) for r, c in wind['w'].cells(cols)]
        print(f"nyc: flame {getattr(wind['w'], 'n_flame', 0)} px, cells {len(cfg['weave'])}", flush=True)

        def wind_frames(pic, s):
            if 'p' not in wind:         # the picture as the generator has it (graded)
                wind['p'] = nyc_wind.City(gen, pic, cfg['nyc'])
            return wind['p'].frames(s)
    elif cfg.get('lamps'):
        # the Launch Pad hangar's lamps flickering (lp_lamps.py): every cell with
        # lamp light an animation in one shared loop
        import lp_lamps
        wind['w'] = lp_lamps.Lamps(gen, cfg['_picture'], cfg['lamps'])
        period = cfg['lamps'].get('period', 3)
        cfg['weave'] = [dict(cell=[r, c], wind=True, period=period) for r, c in wind['w'].cells(cols)]
        print(f"lamps: {wind['w'].n}, dying {len(wind['w'].dying)}, cells {len(cfg['weave'])}", flush=True)

        def wind_frames(pic, s):
            if 'p' not in wind:         # the picture as the generator has it (graded)
                wind['p'] = lp_lamps.Lamps(gen, pic, cfg['lamps'])
            return wind['p'].frames(s)
    if extra.get('flicker') and owner != 'kuma':
        gen.pagoda_pictures = lambda vr: {}         # the Pagoda's own pictures: not this stage's

    clouds, weave = gen.cloud_animation, gen.weave_frames
    gen.cloud_animation = lambda c, cl, vr, pic: (harbour_animation(c, cl, vr, pic) if c['clouds'].get('harbour')
                                                  else clouds(c, cl, vr, pic))
    gen.weave_frames = lambda pic, s: (wind_frames(pic, s) if s.get('wind') else
                                       flame_frames(pic, s) if s.get('flame') else
                                       smoke_frames(pic, s) if s.get('smoke') else
                                       blink_frames(pic, s) if s.get('blink') else weave(pic, s))

    folder = out / rs.REMAKE
    folder.mkdir(parents=True, exist_ok=True)
    name = classic.pack_name(stage)
    gen.PICTURES[:] = [str(pictures)]
    gen.LIKE.clear()
    if like:
        for c in gen.DATA['arcade'].values():
            if c.get('lightning', {}).get('like'):
                gen.LIKE[c['lightning']['like']] = str(like)
    temp = folder / (name + '.part')
    gen.PALETTE_RAM = owner in rs.OWN_FRAME or bool(spec.get('palette_ram'))
    gen.RESERVED[:] = rs.RESERVED + [rs.WOLF, rs.FONT_ROOM]
    gen.pack.HIT_EFFECT_64_CELLS = tuple(gen.pack.HIT_EFFECT_64_CELLS) + (rs.WOLF, rs.FONT_ROOM)    # the palettes too
    with open_disc(disc) as d:
        src = classic.Source(d)
        for run, chunk in ((rs.LONG_RUN, None), (rs.SHORT_RUN, rs.SHORT_CHUNK)):
            gen.CLUT_RUN, gen.PG_CHUNK = run, chunk     # the palettes in long runs, else short ones
            try:
                used = copy.deepcopy(cfg)
                report = gen.build(owner, src, tekken3, temp, used)
                break
            except ValueError as e:
                if 'no room for' not in str(e) or run == rs.SHORT_RUN:
                    raise
                print('palettes: short runs', flush=True)
    cfg = used
    pack = rs.rewritten(temp.read_bytes(), rs.ours(stage, cfg))
    temp.unlink()
    # an animation whose frames are all in the VRAM (y < 1024: the launch pad's
    # beacon) the engine plays itself, as the old Remake pack: allowed
    left = [sid for sid, d in rs.sections(pack) if sid in rs.ANIMATIONS
            and any(struct.unpack_from('<2H', d, 12 + 4 * i)[1] >= 1024 for i in range(struct.unpack_from('<6H', d)[5]))]
    if left:
        raise ValueError(f'animations left in the pack (not T2AN): {left}')
    if rs.on_wolf(pack) or not rs.font_place(pack):
        raise ValueError('on the wolf area or no place for the letters')
    (folder / name).write_bytes(pack)
    (folder / rs.wolf_name(name)).unlink(missing_ok=True)       # no wolf cut: one pack
    return {'stage': stage, 'name': f'{rs.REMAKE}/{name}', 'bytes': len(pack), 'far': report['far_cells']}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--stage', type=int, required=True)
    ap.add_argument('--out', type=Path, help='the t2-stages folder (default: the Expanded\'s workspace)')
    ap.add_argument('--disc', type=Path, help='the Tekken 2 disc (default: the one the setup remembered)')
    ap.add_argument('--tekken3', type=Path, help="tekken3.zip (default: the Expanded setup's)")
    ap.add_argument('--like', type=Path, help='the lightning\'s "like" pack (default: out/storm-like.ast if there)')
    args = ap.parse_args(argv)
    out = args.out or classic.EXPANDED / classic.OUT
    disc = args.disc or classic.find_disc(ADDON / 'workspace')
    tekken3 = args.tekken3 or rs.tekken3_zip()
    like = args.like or (out / rs.LIKE_NAME if (out / rs.LIKE_NAME).is_file() else None)
    if not disc or not tekken3:
        print('no Tekken 2 disc or no tekken3.zip')
        return 1
    result = build(args.stage, out, disc, tekken3, like)
    print('RESULT ' + json.dumps(result), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
