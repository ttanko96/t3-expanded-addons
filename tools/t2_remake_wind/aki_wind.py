"""Test (2026-12-05): the wind blowing Akihabara's clouds (rows "rows" of the
frame picture), every cell of those rows its own animation in one shared
loop (frames x period the same ticks for all: they stay in step), the
flame, the smoke and the warning lamps drawn on the moving sky.

The sky moves where it is sky: "skyline" [[x0, x1, y top], ...] (frame
texels) marks the structures (static below it); the drift fades to nothing
toward them ("drift" texels a loop at most, never more than the distance to
a structure), toward the rows' top and toward their foot (the horizon:
far clouds slower). Two copies of the sky drifting a loop's length apart,
each fading in and out (seamless, no jump at the loop's end).

Used by test_360.py: WIND = Wind(gen, pic, cfg['wind'], specials) on the
first call, then WIND.frames(spec) per cell."""
import numpy as np

LUMA = np.array([0.3, 0.59, 0.11])


def lamp_off(img, lamps):
    """img with its lamps ([x, y] texels, and their glow: the neighbours
    brighter than round them) out: the colour round them in their place."""
    img = img.copy()
    h, w = img.shape[:2]
    lum = img @ LUMA
    mask = np.zeros((h, w), bool)
    for x, y in lamps:
        if 0 <= x < w and 0 <= y < h:
            mask[y, x] = True
    ring = mask.copy()
    for _ in range(2):
        ring[1:] |= ring[:-1]; ring[:-1] |= ring[1:]; ring[:, 1:] |= ring[:, :-1]; ring[:, :-1] |= ring[:, 1:]
    rest = ~ring
    if rest.any():
        mask |= ring & (lum > np.median(lum[rest]) + 15)
    out = img.copy()
    for y, x in zip(*np.nonzero(mask)):
        y0, y1, x0, x1 = max(0, y - 3), min(h, y + 4), max(0, x - 3), min(w, x + 4)
        keep = ~mask[y0:y1, x0:x1]
        if keep.any():
            out[y, x] = img[y0:y1, x0:x1][keep].mean(0)
    return out


def fill_rows(a, band):
    """a with band's pixels the row's colour either side (linear across)."""
    bg = a.copy()
    W = a.shape[1]
    for y in range(a.shape[0]):
        xs = np.nonzero(band[y])[0]
        if len(xs):
            lft = [x for x in range(xs.min() - 4, xs.min()) if x >= 0]
            rgt = [x for x in range(xs.max() + 1, xs.max() + 5) if x < W]
            lv = a[y, lft].mean(0) if lft else a[y, rgt].mean(0)
            rv = a[y, rgt].mean(0) if rgt else lv
            t = (xs - xs.min() + 1) / (xs.max() - xs.min() + 2)
            bg[y, xs] = lv * (1 - t[:, None]) + rv * t[:, None]
    return bg


class Smoke:
    """The chimneys' smoke (as test_360.smoke_frames()): its band, the sky
    in its place, its shape and colour; puffs along it at a loop's phase."""

    def __init__(self, pic, spec):
        self.row, (self.c0, self.c1) = spec['cell'][0], spec['span']
        a = pic[64 * self.row:64 * self.row + 64, 64 * self.c0:64 * self.c1 + 64]
        H, W = a.shape[:2]
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.array(spec.get('dir', [0.67, -0.74]), float)
        d /= np.linalg.norm(d)
        nv = np.array([-d[1], d[0]])
        L = spec.get('length', 60)
        self.geo, band = [], np.zeros((H, W), bool)
        for sx, sy in spec['sources']:
            s = (xx - sx) * d[0] + (yy - sy) * d[1]
            n = (xx - sx) * nv[0] + (yy - sy) * nv[1]
            band |= (s >= -1) & (s <= L) & (np.abs(n) <= 2.5 + 0.18 * s) & (yy < sy)
            self.geo.append((s, n))
        bg = fill_rows(a, band)
        diff = (a - bg) * band[..., None]
        dl = diff @ LUMA
        self.tint = diff.sum((0, 1)) / max(dl.sum(), 1)
        env = np.clip(dl, 0, None)
        for _ in range(3):
            e = env.copy()
            e[1:-1, 1:-1] = (env[1:-1, 1:-1] * 4 + env[:-2, 1:-1] + env[2:, 1:-1] + env[1:-1, :-2] + env[1:-1, 2:]) / 8
            env = e * band
        self.band, self.bg, self.env, self.spec = band, bg, env, spec
        rnd = np.random.default_rng(spec.get('seed', 9))
        self.phs = [rnd.uniform(0, 2 * np.pi, 3) for _ in self.geo]

    def clean(self, out):
        """The sky without the smoke (into the whole picture out)."""
        r, c0, c1 = self.row, self.c0, self.c1
        part = out[64 * r:64 * r + 64, 64 * c0:64 * c1 + 64]
        part[self.band] = self.bg[self.band]

    def draw(self, sky, phase):
        """sky (the span's moving sky) with the puffs at the loop's phase:
        "loop" texels a puff rises in a round, "harmonics" the puffs' size
        (puff size "loop" / harmonics / 2)."""
        spec = self.spec
        P, m = spec.get('loop', 72), spec.get('harmonics', 3)
        dens, wsum = np.zeros(self.band.shape), np.zeros(self.band.shape)
        for (s, n), ph in zip(self.geo, self.phs):
            u = 2 * np.pi * (s - P * phase) / P
            tex = (1 + 0.55 * np.sin(2 * m * u + 0.35 * n + ph[0]) + 0.35 * np.sin(3 * m * u - 0.5 * n + ph[1])
                   + 0.2 * np.sin(5 * m * u + 0.8 * n + ph[2]))
            w = np.exp(-n ** 2 / (2 * (2 + 0.18 * np.clip(s, 0, None)) ** 2))
            dens += w * np.clip(tex, 0, None); wsum += w
        dens = dens / np.maximum(wsum, 1e-6)
        dens = spec.get('gain', 1.0) * (dens / 2.1) ** spec.get('sharp', 1.0) * 2.1
        return np.where(self.band[..., None], np.clip(sky + (self.env * dens)[..., None] * self.tint, 0, 255), sky)


class Flame:
    """The flare's flame (as test_360.flame_frames()): taken out, then drawn
    from its foot, its own loop of "frames"."""

    def __init__(self, pic, spec):
        self.row, self.col = spec['cell']
        cell = pic[64 * self.row:64 * self.row + 64, 64 * self.col:64 * self.col + 64]
        px, py = spec['pivot']
        hgt = spec.get('height', 11)
        lum = cell @ LUMA
        yy, xx = np.mgrid[0:64, 0:64]
        near = (yy <= py + 1) & (yy >= py - hgt - 3) & (np.abs(xx - px - (py - yy) * 0.45) <= 6)
        flame = near & (lum > spec.get('bright', 70)) & (cell[..., 0] > 1.3 * cell[..., 2])
        grow = flame.copy()
        for _ in range(2):
            grow[1:] |= grow[:-1]; grow[:-1] |= grow[1:]; grow[:, 1:] |= grow[:, :-1]; grow[:, :-1] |= grow[:, 1:]
        grow &= near
        bg = cell.copy()
        for y in range(64):
            xs = np.nonzero(grow[y])[0]
            if len(xs):
                side = [x for x in list(range(xs.min() - 4, xs.min())) + list(range(xs.max() + 1, xs.max() + 5))
                        if 0 <= x < 64]
                bg[y, xs] = cell[y, side].mean(0)
        self.alpha = np.clip((lum - bg @ LUMA) / spec.get('soft', 45), 0, 1) * grow
        self.cell, self.grow, self.bg, self.px, self.py, self.hgt = cell, grow, bg, px, py, hgt
        n = self.n = spec.get('frames', 16)
        t = 2 * np.pi * np.arange(n) / n
        ph = np.random.default_rng(spec.get('seed', 5)).uniform(0, 2 * np.pi, 6)
        self.scale = 1 + 0.14 * np.sin(2 * t + ph[0]) + 0.07 * np.sin(5 * t + ph[1])
        self.sway = spec.get('sway', 1.6) * (np.sin(t + ph[2]) + 0.4 * np.sin(3 * t + ph[3]))
        self.bright = 1 + 0.12 * np.sin(3 * t + ph[4]) + 0.06 * np.sin(7 * t + ph[5])

    def clean(self, out):
        r, c = self.row, self.col
        part = out[64 * r:64 * r + 64, 64 * c:64 * c + 64]
        part[self.grow] = self.bg[self.grow]

    @staticmethod
    def _sample(img, u, v):
        u0, v0 = np.clip(np.floor(u).astype(int), 0, 62), np.clip(np.floor(v).astype(int), 0, 62)
        fu, fv = np.clip(u - u0, 0, 1), np.clip(v - v0, 0, 1)
        if img.ndim == 3:
            fu, fv = fu[..., None], fv[..., None]
        return (img[v0, u0] * (1 - fu) * (1 - fv) + img[v0, u0 + 1] * fu * (1 - fv)
                + img[v0 + 1, u0] * (1 - fu) * fv + img[v0 + 1, u0 + 1] * fu * fv)

    def draw(self, sky, k):
        """sky (the cell's moving sky) with the flame's frame k."""
        f = k % self.n
        yy, xx = np.mgrid[0:64, 0:64]
        up = np.clip(self.py - yy, 0, None)
        v = self.py - up / self.scale[f]
        u = xx - self.sway[f] * up / self.hgt
        a = self._sample(self.alpha, u, v) * (yy <= self.py + 1)
        c = self._sample(self.cell, u, v) * self.bright[f]
        return sky * (1 - a[..., None]) + np.clip(c, 0, 255) * a[..., None]


class Wind:
    def __init__(self, gen, pic, spec, specials):
        self.gen, self.pic = gen, pic.astype(float)
        self.r0, self.r1 = spec['rows']
        self.N, self.D = spec.get('frames', 48), spec.get('drift', 12)
        self.lamp_on, self.lamp_cycle = spec.get('lamp_on', 5), spec.get('lamp_cycle', 16)
        self.smokes, self.flame = {}, None
        clean = self.pic.copy()
        for s in specials:
            if s.get('smoke'):
                key = (s['cell'][0], *s['span'])
                if key not in self.smokes:
                    self.smokes[key] = Smoke(self.pic, s)
                    self.smokes[key].clean(clean)
            elif s.get('flame'):
                self.flame = Flame(self.pic, s)
                self.flame.clean(clean)
        self.clean = clean
        y0, y1 = 64 * self.r0, 64 * self.r1 + 64
        H, W = y1 - y0, pic.shape[1]
        top = np.full(W, 10 ** 6)
        for x0, x1, yt in spec['skyline']:
            top[x0:x1] = np.minimum(top[x0:x1], yt)
        yy = np.arange(y0, y1)[:, None]
        reach = yy >= top[None, :] - spec.get('margin', 2)
        dist = np.where(reach, 0.0, float(self.D))
        cur = reach.copy()
        for k in range(1, self.D):          # the distance to a structure (chessboard; round the picture)
            nxt = cur.copy()
            nxt[1:] |= cur[:-1]; nxt[:-1] |= cur[1:]
            nxt |= np.roll(cur, 1, 1) | np.roll(cur, -1, 1)
            dist[nxt & ~cur] = k
            cur = nxt
        y = np.arange(y0, y1)[:, None].astype(float)
        taper = np.clip((y - y0) / spec.get('fade_top', 20), 0, 1) * \
            np.clip((y1 - y) / spec.get('fade_foot', 90), 0, 1) ** 0.8
        self.amount = dist / self.D * taper           # 0..1 of the drift
        self.y0, self.W = y0, W

    def sky(self, row, c0, c1, phase):
        """The moving sky of cells row, columns c0..c1 at the loop's phase."""
        ys = slice(64 * row - self.y0, 64 * row - self.y0 + 64)
        xs = np.arange(64 * c0, 64 * c1 + 64)
        amt = self.amount[ys][:, xs]
        src = self.clean[64 * row:64 * row + 64]
        wa = 1 - abs(2 * phase - 1)
        out = 0
        for off, wt in ((phase, wa), ((phase + 0.5) % 1, 1 - wa)):
            if wt <= 0:
                continue
            sx = (xs[None, :] - self.D * off * amt) % self.W
            i0 = np.floor(sx).astype(int) % self.W
            fx = (sx - np.floor(sx))[..., None]
            rows = np.arange(64)[:, None]
            img = src[rows, i0] * (1 - fx) + src[rows, (i0 + 1) % self.W] * fx
            out = out + wt * img
        return out

    def frames(self, spec):
        """As weave_frames() returns: the cell, its colours, its frames (the
        flame's cell twice as many: its period half the others')."""
        row, col = spec['cell']
        kind = 'flame' if spec.get('flame') else 'smoke' if spec.get('smoke') else 'sky'
        n = self.N * (2 if kind == 'flame' else 1)
        imgs = []
        for k in range(n):
            phase = k / n
            if kind == 'flame':
                img = self.flame.draw(self.sky(row, col, col, phase), k)
            elif kind == 'smoke':
                sm = self.smokes[(row, *spec['span'])]
                span = sm.draw(self.sky(row, sm.c0, sm.c1, phase), phase)
                img = span[:, 64 * (col - sm.c0):64 * (col - sm.c0) + 64]
            else:
                img = self.sky(row, col, col, phase)
            lamps = spec.get('lamps')
            if lamps and k % self.lamp_cycle >= self.lamp_on:
                img = lamp_off(img, [(x - 64 * col, y - 64 * row) for x, y in lamps])
            imgs.append(img)
        colours, _ = self.gen.sixteen(np.concatenate(imgs))
        shown = self.gen.rgb_of(np.array(colours, np.uint16))
        idx = [((im.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for im in imgs]
        return (row, col), colours, idx
