"""Test (2026-12-08): New York City's sky, harbour, torch and two windows (the
180-degree v2 picture, 8 rows), every cell that changes its own animation in
one shared loop (as hk_wind.py's).

- The clouds drift in the wind (cam_wind.Lake's two copies a loop's length
  apart, cross-faded), fading out toward the picture's top ("fade_top") and
  toward the far shore ("horizon" texel row, "fade_foot"); the skyline, the
  statue and the buildings ("still" [[x0, x1, top], ...]: from top down to the
  water) and everything between the horizon and the water stand.
- The harbour from the shore ("water" texel row) down: ripples draw it aside
  (more toward the near water), "glitter" on the brightest reflections.
- The statue's torch ("torch" {"box": [x0, y0, x1, y1] the old flame's
  place, "at": [x, y] the flame's foot}): the painted flame taken out, a
  small flame drawn each frame, swaying, its height and light flickering,
  a faint glow round it.
- "windows" [[x, y, w, h], ...] (frame texels): each window's lit pixels go
  out slowly and light again, once a loop, each at its own time ("window_off"
  [start, length] in parts of the loop, "window_fade" frames).

Used by test_360.py ("nyc"): NYC = City(gen, pic, cfg['nyc']); NYC.frames(spec) per cell.
    python nyc_wind.py <frame texel png> <gif> x0 x1 y0 y1 '{spec json}'   (preview)"""
import numpy as np
import cam_wind
from aki_wind import lamp_off

LUMA = np.array([0.3, 0.59, 0.11])


class City(cam_wind.Lake):
    def __init__(self, gen, pic, spec):
        self.gen, self.spec = gen, spec
        pic = pic.astype(np.float32)
        self.r0, self.r1 = spec['rows']
        self.N, self.D = spec.get('frames', 48), spec.get('drift', 10)
        y0, y1 = 64 * self.r0, 64 * self.r1 + 64
        self.y0 = y0
        src = pic[y0:y1].copy()
        H, W = src.shape[:2]
        self.W = W
        yy, xx = np.mgrid[y0:y1, 0:W].astype(np.float32)
        self.yy, self.xx = yy, xx
        wy, hz = spec['water'], spec['horizon']
        # the torch: the painted flame out (the sky round it in its place)
        self.torch = spec.get('torch')
        if self.torch:
            bx0, by0, bx1, by1 = self.torch['box']
            part = src[by0 - y0:by1 - y0, bx0:bx1]
            lum = part @ LUMA
            flame = (lum > self.torch.get('lum', 150)) & (part[..., 0] > part[..., 2] + 60)
            lamps = [(bx0 + x, by0 + y) for y, x in zip(*np.nonzero(flame))]
            if lamps:
                src = lamp_off(src, [(x, y - y0) for x, y in lamps])
            self.n_flame = len(lamps)
        self.src = src
        lum = src @ LUMA
        still = np.zeros((H, W), bool)
        for x0, x1, top in spec.get('still', []):
            still |= (xx >= x0) & (xx < x1) & (yy >= top) & (yy < wy)
        land = still | ((yy >= hz) & (yy < wy))
        for _ in range(spec.get('margin', 2)):
            land[1:] |= land[:-1].copy(); land[:-1] |= land[1:].copy()
            land |= np.roll(land, 1, 1) | np.roll(land, -1, 1)
        dist = np.where(land, 0.0, float(self.D))
        cur = land.copy()
        for k in range(1, self.D):
            nxt = cur.copy()
            nxt[1:] |= cur[:-1]; nxt[:-1] |= cur[1:]
            nxt |= np.roll(cur, 1, 1) | np.roll(cur, -1, 1)
            dist[nxt & ~cur] = k
            cur = nxt
        taper = np.clip((yy - spec.get('cloud_top', 0)) / spec.get('fade_top', 10), 0, 1) * \
            np.clip((hz - yy) / spec.get('fade_foot', 25), 0, 1) ** 0.8
        self.amount = (dist / self.D * taper * (yy < hz)).astype(np.float32)
        self.still = still
        # the water: under the shore
        water = yy >= wy
        # ("water_foot": where the ripples are full, below the rows when the
        # recipe's own water row goes on under them)
        grow = np.clip((yy - wy + 1) / max(1, spec.get('water_foot', y1) - wy), 0, 1) * water
        self.grow = grow.astype(np.float32)
        self.path = water & (lum > np.percentile(lum[water], spec.get('path', 88)))
        self.spark = np.percentile(src[water].reshape(-1, 3), 99.7, axis=0)
        self.twinkle = np.random.default_rng(spec.get('seed', 33)).uniform(0, 1, (H, W))
        self.cache, self.leaf = {}, None
        # the windows: their lit pixels, the picture with them out
        self.windows = []
        fade = spec.get('window_fade', 8)
        offs = spec.get('window_off', [[0.15, 0.35], [0.6, 0.3]])
        for n, (x, y, w, h) in enumerate(spec.get('windows', [])):
            part = src[y - y0:y + h - y0, x:x + w]
            pl = part @ LUMA
            m = np.zeros((H, W), bool)
            lit = (pl > max(pl.min() + spec.get('window_cut', 0.35) * (pl.max() - pl.min()), spec.get('window_lum', 90))) \
                & (part[..., 0] > part[..., 2] + 50)
            m[y - y0:y + h - y0, x:x + w] = lit
            # out: the window's dark glass (the darker of the facade round it)
            glass = np.percentile(part[~lit].reshape(-1, 3), spec.get('window_dark', 30), axis=0) if (~lit).any() \
                else part.min((0, 1))
            dark = src.copy()
            dark[m] = glass
            s, ln = offs[n % len(offs)]
            lv = np.ones(self.N)
            for k in range(self.N):
                t = ((k / self.N - s) % 1) * self.N          # frames since it began going out
                lv[k] = 1 - np.clip(min(t, ln * self.N - t) / fade, 0, 1) if t < ln * self.N else 1
            self.windows.append((m, dark, lv))
        self.flames = []
        if self.torch:
            rnd = np.random.default_rng(spec.get('seed', 33) + 7)
            for k in range(self.N):
                self.flames.append((rnd.uniform(-1, 1), rnd.uniform(0, 1), rnd.uniform(0, 1)))

    def flame(self, out, k):
        """The torch's flame drawn on out (the rows' strip) at frame k."""
        t = self.torch
        fx, fy = t['at']
        fy -= self.y0
        sway_n, tall_n, light_n = self.flames[k]
        ph = 2 * np.pi * k / self.N
        sway = t.get('sway', 0.8) * (0.6 * np.sin(ph * 6) + 0.4 * sway_n)
        tall = t.get('height', 7) * (0.8 + 0.35 * tall_n)          # texels (2 a screen line)
        width = t.get('width', 2.2) * (0.9 + 0.2 * light_n)
        light = 0.85 + 0.3 * light_n
        S = 4                                                       # supersampled
        r = int(tall + 6)
        ys, xs = np.mgrid[-r * S:4 * S, -6 * S:6 * S] / S
        u = np.clip(-ys / tall, 0, 1)                               # 0 at the foot, 1 at the tip
        cx = sway * u ** 1.5
        half = width / 2 * np.sqrt(np.clip(u, 0, 1)) * (1 - u) ** 0.6 * 2.2
        half = np.where(ys > 0, width / 2 * np.clip(1 - ys / 1.5, 0, 1), half)
        d = np.abs(xs - cx) - half
        body = np.clip(0.5 - d * 1.5, 0, 1) * ((ys > -tall) & (ys < 1.5))
        core = np.clip(0.5 - (np.abs(xs - cx * 0.7) - half * 0.45) * 1.5, 0, 1) * (u < 0.55) * (ys < 1)
        glow = np.exp(-((xs - cx * 0.5) ** 2 + ((ys + tall * 0.35) / 1.6) ** 2) / (2 * t.get('glow', 3.0) ** 2))

        def down(a):
            return a.reshape(a.shape[0] // S, S, a.shape[1] // S, S).mean((1, 3))
        body, core, glow = down(body), down(core), down(glow)
        y0, x0 = int(fy - r), int(fx - 6)
        sl = (slice(y0, y0 + body.shape[0]), slice(x0, x0 + body.shape[1]))
        bg = out[sl]
        outer = np.array(t.get('outer', [255, 140, 40]), np.float32) * light
        inner = np.array(t.get('inner', [255, 236, 170]), np.float32) * light
        g = glow[..., None] * t.get('glow_level', 0.35) * light
        img = bg + (np.array([255, 170, 80], np.float32) - bg) * np.clip(g, 0, 1) * 0.6
        img = img * (1 - body[..., None]) + outer * body[..., None]
        img = img * (1 - core[..., None]) + inner * core[..., None]
        out[sl] = np.clip(img, 0, 255)

    def strip(self, k):
        if k in self.cache:
            return self.cache[k]
        out = super().strip(k).copy()
        for m, dark, lv in self.windows:
            if lv[k] < 1:
                out[m] = out[m] * lv[k] + dark[m] * (1 - lv[k])
        if self.torch:
            self.flame(out, k)
        self.cache[k] = out
        return out

    def cells(self, cols):
        """The cells that change in the loop (the others: no animation)."""
        moving = (self.amount > 0) | (self.grow > 0)
        for m, _, _ in self.windows:
            moving |= m
        if self.torch:
            fx, fy = self.torch['at']
            moving[max(0, fy - self.y0 - 20):fy - self.y0 + 5, fx - 7:fx + 7] = True
        return [(self.r0 + r, c) for r in range(self.r1 - self.r0 + 1) for c in range(cols)
                if moving[64 * r:64 * r + 64, 64 * c:64 * c + 64].any()]


if __name__ == '__main__':
    import json
    import sys
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1, py0, py1 = (int(v) for v in sys.argv[3:7])
    spec = json.loads(sys.argv[7])
    c = City(None, pic, spec)
    print('flame px', getattr(c, 'n_flame', 0), 'window px', [int(m.sum()) for m, _, _ in c.windows],
          'cells', len(c.cells(24)))
    sc = int(spec.get('scale', 2))
    whole = [np.concatenate([pic[:64 * c.r0], c.strip(k)]) for k in range(c.N)]
    ims = [Image.fromarray(im[py0:py1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * sc, (py1 - py0) * sc // 2), Image.LANCZOS) for im in whole]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    m = np.zeros(c.amount.shape + (3,), np.uint8)
    m[..., 0] = (c.amount / max(c.amount.max(), 1e-6) * 255).astype(np.uint8)
    m[..., 1] = (c.grow * 255).astype(np.uint8)
    m[..., 2] = c.still * 255
    Image.fromarray(m).save(sys.argv[2].replace('.gif', '_mask.png'))
