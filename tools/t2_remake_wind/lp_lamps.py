"""Test (2026-12-06): the Launch Pad hangar's lamps flickering ("lamps"
{"frames", "period", ...}): the user's "the lamps on the background should
flicker, some flashing up suddenly as if about to burn out".

The lamps: texels much brighter than their surroundings (the picture less a
blurred local minimum) form cores ("core" light, "bright" luma); each core's
light (the picture over that local background) round it ("reach" texels) is
its lamp's. Each frame the background plus every lamp's light times its
level. Under "floor" (texel row: the floor's reflections) all still.

Levels: every lamp a gentle flicker (a step-held random level, "amp", new
every "hold" frames). "dying" lamps (the big ones, spread round): dimmer and
more restless, and once a loop (two for some) a burst: a sudden bright flash,
dark, a stutter, back. Seamless: the levels a loop's table, read round.

Used by test_360.py ("lamps" key): every cell with lamp light a "weave".
    python lp_lamps.py <picture texels png> <out gif> [x0 x1 [json]]   (a preview)"""
import numpy as np

LUMA = np.array([0.3, 0.59, 0.11])


def box(a, r):
    """A box blur of radius r, wrapping round horizontally, clamped vertically."""
    out = a.copy()
    for axis in (0, 1):
        acc = np.zeros_like(out)
        for d in range(-r, r + 1):
            if axis == 1:
                acc += np.roll(out, d, 1)
            else:
                idx = np.clip(np.arange(out.shape[0]) + d, 0, out.shape[0] - 1)
                acc += out[idx]
        out = acc / (2 * r + 1)
    return out


def min_filter(a, r):
    out = a.copy()
    for d in range(1, r + 1):
        out = np.minimum.reduce([out, np.roll(a, d, 1), np.roll(a, -d, 1)])
    col = out.copy()
    for d in range(1, r + 1):
        up = col[np.clip(np.arange(a.shape[0]) - d, 0, a.shape[0] - 1)]
        dn = col[np.clip(np.arange(a.shape[0]) + d, 0, a.shape[0] - 1)]
        out = np.minimum.reduce([out, up, dn])
    return out


def label(mask):
    """4-connected components (wrapping horizontally): an int map, 0 none."""
    H, W = mask.shape
    lab = np.zeros((H, W), int)
    n = 0
    for y, x in zip(*np.nonzero(mask)):
        if lab[y, x]:
            continue
        n += 1
        stack = [(y, x)]
        lab[y, x] = n
        while stack:
            cy, cx = stack.pop()
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, (cx + 1) % W), (cy, (cx - 1) % W)):
                if 0 <= ny < H and mask[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = n
                    stack.append((ny, nx))
    return lab, n


class Lamps:
    def __init__(self, gen, pic, spec):
        self.gen, self.pic, self.spec = gen, pic.astype(float), spec
        self.N = spec.get('frames', 96)
        p = self.pic
        H, W = p.shape[:2]
        floor = spec.get('floor', 356)
        lum = p @ LUMA
        bg = np.stack([box(min_filter(p[..., c], spec.get('radius', 5)), 3) for c in range(3)], 2)
        bg = np.minimum(bg, p)
        light = p - bg
        llum = light @ LUMA
        # a lamp: a point of light, the brightest texel round it ("near"
        # texels), well over its background ("contrast"), bright (white or
        # warm), and dim all round at "ring" texels (a railing's or a pipe's
        # gleam stays bright along it)
        near, ring = spec.get('near', 3), spec.get('ring', 3)
        top = lum.copy()
        for d in range(1, near + 1):
            top = np.maximum.reduce([top, np.roll(lum, d, 1), np.roll(lum, -d, 1)])
        col = top.copy()
        for d in range(1, near + 1):
            top = np.maximum.reduce([top, col[np.clip(np.arange(H) - d, 0, H - 1)], col[np.clip(np.arange(H) + d, 0, H - 1)]])
        blum = bg @ LUMA
        dirs = [(dy, dx) for dy in (-ring, 0, ring) for dx in (-ring, 0, ring) if dy or dx]
        around = np.max([np.roll(lum, (-dy, -dx), (0, 1)) for dy, dx in dirs], 0)
        warm = p[..., 0] > 1.35 * p[..., 2]
        peak = (lum >= top) & (lum - blum > spec.get('contrast', 25))             & (around < blum + spec.get('point', 0.6) * (lum - blum))             & (lum > np.where(warm, spec.get('peak_warm', 45), spec.get('peak', 70)))
        peak[floor:] = False
        yy, xx = np.nonzero(peak)
        pts = [(y, x) for y, x in zip(yy, xx)
               if not any(x0 <= x < x1 and y0 <= y < y1 for x0, x1, y0, y1 in spec.get('still', []))]
        if spec.get('points'):
            # "points" [[x, y], ...] (texels, by hand): each to the brightest
            # texel within "snap" texels round it
            r = spec.get('snap', 3)
            pts = []
            for x, y in spec['points']:
                ys = np.clip(np.arange(y - r, y + r + 1), 0, H - 1)
                xs = np.arange(x - r, x + r + 1) % W
                w = lum[np.ix_(ys, xs)]
                iy, ix = np.unravel_index(w.argmax(), w.shape)
                pts.append((int(ys[iy]), int(xs[ix])))
        n = len(pts)
        lab = np.zeros((H, W), int)
        for i, (y, x) in enumerate(pts, 1):
            lab[y, x] = i
        strength = np.array([0] + [lum[y, x] - blum[y, x] for y, x in pts])
        # each core's light round it: the label grown "reach" texels
        grown = lab.copy()
        for _ in range(spec.get('reach', 7)):
            nb = np.maximum.reduce([np.roll(grown, 1, 1), np.roll(grown, -1, 1),
                                    np.vstack([grown[:1], grown[:-1]]), np.vstack([grown[1:], grown[-1:]])])
            grown = np.where(grown == 0, nb, grown)
        grown[floor:] = 0
        grown[llum < spec.get('glow', 4)] = 0
        self.lab, self.n = grown, n
        self.bg, self.light = np.where(grown[..., None] > 0, bg, p), np.where(grown[..., None] > 0, light, 0)
        # the levels
        rnd = np.random.default_rng(spec.get('seed', 13))
        N, hold, amp = self.N, spec.get('hold', 4), spec.get('amp', 0.1)
        steps = rnd.uniform(-1, 1, (n + 1, N // hold))
        lev = 1 + amp * np.repeat(steps, hold, 1)[:, :N]
        # the dying: the biggest lamps, spread round (not two within "apart" texels)
        cx = np.array([0] + [x for _, x in pts], float)
        order = np.argsort(-strength[1:]) + 1
        dying = []
        for x, y in spec.get('dying_at', []):
            dying.append(1 + int(np.argmin([min(abs(px - x), W - abs(px - x)) + abs(py - y) for py, px in pts])))
        for i in order if not spec.get('dying_at') else []:
            if len(dying) >= spec.get('dying', 6):
                break
            if all(min(abs(cx[i] - cx[j]), W - abs(cx[i] - cx[j])) > spec.get('apart', 160) for j in dying):
                dying.append(int(i))
        burst = [1.9, 1.9, 0.05, 0.05, 0.05, 1.4, 0.05, 0.05, 1.2, 0.3, 1.0]
        for k, i in enumerate(dying):
            lev[i] = 0.82 + 0.22 * np.repeat(rnd.uniform(-1, 1, N // 2), 2)[:N]
            for _ in range(1 + (k % 2)):
                s = int(rnd.integers(0, N))
                for j, v in enumerate(burst):
                    lev[i, (s + j) % N] = v
        lev[0] = 1
        self.lev, self.dying = lev, dying

    def frame(self, k, y0, y1, x0=0, x1=None):
        lab = self.lab[y0:y1, x0:x1]
        f = self.lev[:, k][lab][..., None]
        return np.clip(self.bg[y0:y1, x0:x1] + self.light[y0:y1, x0:x1] * f, 0, 255)

    def cells(self, cols):
        """The cells (row, column) with lamp light in them."""
        H = self.lab.shape[0]
        return [(r, c) for r in range(H // 64) for c in range(cols) if self.lab[64 * r:64 * r + 64, 64 * c:64 * c + 64].any()]

    def frames(self, spec):
        """As weave_frames() returns: the cell, its colours, its frames."""
        row, col = spec['cell']
        y0, x0 = 64 * row, 64 * col
        imgs = [self.frame(k, y0, y0 + 64, x0, x0 + 64) for k in range(self.N)]
        colours, _ = self.gen.sixteen(np.concatenate(imgs))
        shown = self.gen.rgb_of(np.array(colours, np.uint16))
        idx = [((im.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for im in imgs]
        return (row, col), colours, idx


if __name__ == '__main__':
    import sys
    import json
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), float)
    spec = json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}
    x0, x1 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, pic.shape[1])
    f = Lamps(None, pic, spec)
    print('lamps', f.n, 'dying', f.dying, 'cells', len(f.cells(pic.shape[1] // 64)))
    m = (f.lab > 0).astype(np.uint8) * 120
    for i in f.dying:
        m[f.lab == i] = 255
    Image.fromarray(m).save(sys.argv[2].replace('.gif', '_mask.png'))
    shots = [Image.fromarray(f.frame(k, 0, pic.shape[0], x0, x1).astype(np.uint8)).resize(((x1 - x0) * 2, pic.shape[0] * 2), Image.NEAREST)
             for k in range(f.N)]
    shots[0].save(sys.argv[2], save_all=True, append_images=shots[1:], duration=50, loop=0)
