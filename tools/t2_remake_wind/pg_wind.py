"""Test (2026-12-07): the Pagoda Temple's candles and censer ("temple"
{...}): the user's "the candle flames should move" and "the censer's smoke
should move".

The flames: lp_lamps.Lamps finds them (points of warm light well over a
blurred local minimum; "floor" texel row: the floor's reflections still)
and each one's light round it ("reach"). Each frame every flame's light
times its level (a candle's flicker: a few sines a loop, integers so it
closes, and a quick jitter), and its core (the flame itself, "core" texels
round its brightest texel, from "below" under it to "above" over it)
drawn again from its foot: swaying ("sway" texels at its tip) and taller
or shorter ("stretch").

The smoke ("smoke" {"at": [x, y] texels, the incense sticks' tips,
"height", "width", "box": [x0, x1] the picture's own plume's columns}):
the picture's own plume taken out (its grey over the local minimum, in its
box), then a wisp rising from the sticks drawn each frame: its line
snaking, the snake and the puffs along it moving up, wider and fainter
higher up, the loop one round.

"eyes": [[x, y], ...] the statues' eyes (flicker "eyes", palettes): their
cells not animated here (a cell is one or the other).

Used by test_360.py ("temple" key): every cell with flame light or the
smoke a "weave".
    python pg_wind.py <picture texels png> <out gif> x0 x1 [json]   (a preview)"""
import numpy as np
import lp_lamps

LUMA = lp_lamps.LUMA


def bilinear(a, ys, xs):
    """a (H, W, 3) sampled at float ys, xs (clamped, x wrapping)."""
    H, W = a.shape[:2]
    ys = np.clip(ys, 0, H - 1.001)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[:, None]
    x0 %= W
    x1 = (x0 + 1) % W
    return (a[y0, x0] * (1 - fy) * (1 - fx) + a[y0, x1] * (1 - fy) * fx
            + a[y0 + 1, x0] * fy * (1 - fx) + a[y0 + 1, x1] * fy * fx)


def find_flames(path, shape, white=190, bright=236, big=60, floor=None):
    """The flames in the full picture (path): their white cores (every
    channel over "white", luma over "bright"), each a blob; its middle in
    the texels (shape: H, W), and whether it is a lantern's glow (over "big"
    pixels: not swayed). Under "floor" (texel row) none."""
    from PIL import Image
    q = np.asarray(Image.open(path).convert('RGB'), float)
    m = (q.min(2) > white) & (q @ LUMA > bright)
    lab, n = lp_lamps.label(m[:, :q.shape[1] - 1])
    H, W = shape
    sy, sx = H / q.shape[0], W / q.shape[1]
    pts, lanterns = [], []
    for i in range(1, n + 1):
        ys, xs = np.nonzero(lab == i)
        x, y = int(xs.mean() * sx), int(ys.max() * sy)
        if floor is not None and y >= floor:
            continue
        if len(ys) > big:
            lanterns.append([x, int(ys.mean() * sy)])
        else:
            pts.append([x, y])
    return pts, lanterns


class Temple(lp_lamps.Lamps):
    def __init__(self, gen, pic, spec):
        spec = dict({'frames': 48, 'dying': 0, 'reach': 5, 'snap': 1}, **spec)
        # (tools/data/t2_remake_backgrounds.json) the flames found once in the
        # full-size picture: "points" (the lanterns among them), "lanterns"
        self.lanterns = spec.get('lanterns', [])
        if spec.get('source'):
            pts, self.lanterns = find_flames(spec['source'], pic.shape[:2], spec.get('white', 190),
                                             spec.get('bright', 236), spec.get('big', 60), spec.get('floor'))
            # the same texel twice: once; "skip" [[x0, x1, y0, y1], ...] texels: no flame there (a gleam)
            seen, uniq = set(), []
            for pt in pts + self.lanterns:
                if any(x0 <= pt[0] < x1 and y0 <= pt[1] < y1 for x0, x1, y0, y1 in spec.get('skip', [])):
                    continue
                if tuple(pt) not in seen:
                    seen.add(tuple(pt)); uniq.append(pt)
            spec['points'] = uniq
        super().__init__(gen, pic, spec)
        self.lantern_ids = {i for i, pt in enumerate(spec.get('points', []), 1) if pt in self.lanterns}
        p, H, W, N = self.pic, *self.pic.shape[:2], self.N
        # the eyes' cells: not here
        self.eye_cells = set()
        for x, y in spec.get('eyes', []):
            for dx in (-6, 6):
                self.eye_cells.add((y // 64, ((x + dx) % W) // 64))
        for r, c in self.eye_cells:
            self.lab[64 * r:64 * r + 64, 64 * c:64 * c + 64] = 0
        self.light = np.where(self.lab[..., None] > 0, self.light, 0)
        # the flames' cores: (label, y, x) of the texels, the foot (y) per flame
        pts = []
        lum = p @ LUMA
        for i in range(1, self.n + 1):
            ys, xs = np.nonzero(self.lab == i)
            if not len(ys):
                pts.append(None)
                continue
            k = int(lum[ys, xs].argmax())
            pts.append((ys[k], xs[k]))
        below, above, side = spec.get('below', 1), spec.get('above', 3), spec.get('core', 2)
        cl, cy, cx, self.foot = [], [], [], np.zeros(self.n + 1)
        for i, pt in enumerate(pts, 1):
            if pt is None or i in self.lantern_ids:     # a lantern: its light flickering, not swayed
                continue
            y, x = pt
            self.foot[i] = y + below + 0.5
            for yy in range(y - above, y + below + 1):
                for dx in range(-side, side + 1):
                    if 0 <= yy < H:
                        cl.append(i); cy.append(yy); cx.append((x + dx) % W)
        self.cl, self.cy, self.cx = np.array(cl), np.array(cy), np.array(cx)
        self.reach_up = above + below + 1
        # the levels, the sway, the stretch
        rnd = np.random.default_rng(spec.get('seed', 66))
        t = 2 * np.pi * np.arange(N) / N
        amp = spec.get('amp', 0.22)
        lev = np.ones((self.n + 1, N))
        sway = np.zeros((self.n + 1, N))
        stretch = np.ones((self.n + 1, N))
        for i in range(1, self.n + 1):
            k = rnd.permutation([2, 3, 5, 7, 9, 11])[:3]
            ph = rnd.uniform(0, 2 * np.pi, 6)
            jit = rnd.uniform(-1, 1, N)
            lev[i] = 1 + amp * (0.45 * np.sin(k[0] * t + ph[0]) + 0.3 * np.sin(k[1] * t + ph[1]) + 0.25 * jit)
            sway[i] = spec.get('sway', 0.9) * (0.7 * np.sin(k[2] * t + ph[2]) + 0.3 * np.sin(2 * k[0] * t + ph[3]))
            stretch[i] = 1 + spec.get('stretch', 0.25) * (0.6 * np.sin(k[1] * t + ph[4]) + 0.4 * np.sin(k[2] * t + ph[5]))
        self.lev, self.sway, self.stretch = lev, sway, stretch
        self.dying = []
        # the smoke
        self.smoke = spec.get('smoke')
        self.base = self.bg + self.light               # the picture (the flames' light at level 1)
        self.base = np.where(self.lab[..., None] > 0, self.base, p)
        if self.smoke:
            sm = self.smoke
            sx, sy = sm['at']
            hgt = sm.get('height', 56)
            bx0, bx1 = sm.get('box', [sx - 9, sx + 9])
            y0 = sy - hgt - 4
            # the plume: brighter than its row in the box (by "over"), grown a texel;
            # each of its texels the mean of the plume-free ones round it
            reg = self.base[y0:sy, bx0:bx1].copy()
            lum = reg @ LUMA
            ref = np.median(lum, 1, keepdims=True)
            m = lum > ref + sm.get('over', 10)
            m = m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
            self.smoke_colour = np.array(sm.get('colour', [150, 140, 128]), float)
            out = reg.copy()
            for y, x in zip(*np.nonzero(m)):
                for r in (3, 5, 8):
                    ys, xs = slice(max(0, y - r), y + r + 1), slice(max(0, x - r), x + r + 1)
                    keep = ~m[ys, xs]
                    if keep.any():
                        out[y, x] = reg[ys, xs][keep].mean(0)
                        break
            self.base[y0:sy, bx0:bx1] = out
            self.pic_clean = self.base.copy()
            self.sbox = (y0, sy + 1, sx - sm.get('reach', 14), sx + sm.get('reach', 14) + 1)

    def smoke_alpha(self, k):
        """The wisp's alpha over its box at frame k."""
        sm = self.smoke
        sx, sy = sm['at']
        y0, y1, x0, x1 = self.sbox
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(float)
        hgt = sm.get('height', 56)
        s = np.clip(sy - yy, 0, None)
        u = s / hgt
        t = 2 * np.pi * k / self.N
        lam, P = sm.get('wave', 26), sm.get('puff', 14)
        # the snake: its curve moving up (whole waves a loop: hgt / lam waves of phase per round)
        cx = sx + sm.get('swing', 4.5) * u ** 1.1 * (np.sin(2 * np.pi * s / lam - t * sm.get('turns', 2))
                                                      + 0.35 * np.sin(2 * np.pi * s / (lam * 0.55) - t * 3 + 1.3))
        w = sm.get('thin', 0.9) + sm.get('spread', 2.2) * u ** 1.3
        dens = np.clip(1 - u, 0, 1) ** sm.get('fade', 1.1)
        puffs = 0.65 + 0.35 * np.sin(2 * np.pi * s / P - t * sm.get('rise', 4))
        a = sm.get('alpha', 0.45) * dens * puffs * np.exp(-(xx - cx) ** 2 / (2 * w ** 2))
        a[(s <= 0) | (u >= 1)] = 0
        return a

    def frame(self, k, y0, y1, x0=0, x1=None):
        if not hasattr(self, '_cache'):
            self._cache = {}
        if k not in self._cache:
            img = self.bg + self.light * self.lev[:, k][self.lab][..., None]
            img = np.where(self.lab[..., None] > 0, img, self.base)
            if len(self.cl):
                # the cores again from their feet: swayed, stretched
                foot = self.foot[self.cl]
                up = np.clip(foot - self.cy, 0, None)
                st = self.stretch[self.cl, k]
                sy = foot - up / st
                sx = self.cx - self.sway[self.cl, k] * up / self.reach_up
                core = bilinear(self.light, sy, sx.astype(float))
                img[self.cy, self.cx] = self.bg[self.cy, self.cx] + core * self.lev[self.cl, k][:, None]
            if self.smoke:
                a = self.smoke_alpha(k)[..., None]
                ys0, ys1, xs0, xs1 = self.sbox
                img[ys0:ys1, xs0:xs1] = img[ys0:ys1, xs0:xs1] * (1 - a) + self.smoke_colour * a
            self._cache[k] = np.clip(img, 0, 255).astype(np.float32)
        return self._cache[k][y0:y1, x0:x1]

    def cells(self, cols):
        out = set(super().cells(cols))
        if self.smoke:
            y0, y1, x0, x1 = self.sbox
            for r in range(y0 // 64, (y1 - 1) // 64 + 1):
                for c in range(x0 // 64, (x1 - 1) // 64 + 1):
                    out.add((r, c % cols))
        return sorted(out - self.eye_cells)


if __name__ == '__main__':
    import sys
    import json
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), float)
    spec = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    f = Temple(None, pic, spec)
    print('flames', f.n, 'cells', len(f.cells(pic.shape[1] // 64)))
    m = (f.lab > 0).astype(np.uint8) * 160
    m[f.cy, f.cx] = 255
    Image.fromarray(m).save(sys.argv[2].replace('.gif', '_mask.png'))
    shots = [Image.fromarray(f.frame(k, 0, pic.shape[0], x0, x1).astype(np.uint8)).resize(((x1 - x0) * 3, pic.shape[0] * 3), Image.NEAREST)
             for k in range(f.N)]
    shots[0].save(sys.argv[2], save_all=True, append_images=shots[1:], duration=50, loop=0)
    shots[0].save(sys.argv[2].replace('.gif', '_f0.png'))
