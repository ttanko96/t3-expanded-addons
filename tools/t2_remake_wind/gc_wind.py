"""Test (2026-12-08): the Grand Canyon's round 2 ("meadow" with "canyon"; the
user: "2 3 5 mehet"):
- the clouds drift slowly (hills_wind.Meadow on "rows", Akihabara's values:
  drift 12, sharp 1, fade_foot 90); the far rim and the canyon stand ("land"
  box from the horizon down);
- the river far below glints ("river" {"box": [x0, x1, y0, y1] texels,
  "gain", "glint", "wave", "turns"}): its bright texels (brighter than their
  surroundings by "bright") shimmer, glints running downstream (down the
  picture), the loop "turns" times round;
- the pines on the right-hand rock sway ("pines" {"box": [x0, x1, y0, y1],
  "sway", "cluster", "seed"}): their mask from the full-size picture (olive:
  green over 0.72 red and 1.1 blue, the rock and the purple haze not),
  boxed down to texels and smoothed; each tree's crown swaying more toward
  its top, gusts running along.
The river's and the pines' cells lie outside "rows": animated on their own
(cells_of(); test_360.py adds them).

Used by test_360.py ("meadow" with "canyon"): Canyon(gen, pic, cfg['meadow']).
    python gc_wind.py <frame texel png> <gif> x0 x1 y0 y1 ['{spec json}']   (preview)"""
import numpy as np
from PIL import Image
from hills_wind import Meadow, LUMA
from gw_wind import smooth_noise



def _blur(a, n=2):
    for _ in range(n):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a


def _cells(box):
    x0, x1, y0, y1 = box
    return {(r, c % 24) for r in range(y0 // 64, (y1 - 1) // 64 + 1) for c in range(x0 // 64, (x1 - 1) // 64 + 1)}


def cells_of(spec):
    """The river's and the pines' cells outside the cloud rows."""
    r0, r1 = spec['rows']
    out = set()
    for key in ('river', 'pines'):
        if spec.get(key):
            out |= _cells(spec[key]['box'])
    return sorted(rc for rc in out if not r0 <= rc[0] <= r1)


class Canyon(Meadow):
    def __init__(self, gen, pic, spec):
        super().__init__(gen, pic, spec)
        p, H, W = self.pic, self.H, self.W
        lum = p @ LUMA
        # the river
        rv = spec.get('river')
        self.rv = rv
        if rv:
            x0, x1, y0, y1 = rv['box']
            local = _blur(lum, 4)
            m = np.clip((lum - local - rv.get('bright', 6)) / 10, 0, 1)
            # the water silver-blue (not the lit red cliff edges)
            m *= np.clip((p[..., 2] - p[..., 0] * rv.get('blue', 1.0) + 6) / 12, 0, 1)
            box = np.zeros((H, W), bool)
            box[y0:y1, x0:x1] = True
            m = _blur(m * box, 1) * box
            self.rmask = np.clip(m * 1.6, 0, 1).astype(np.float32)
            rnd = np.random.default_rng(rv.get('seed', 23))
            self.rph = (2 * np.pi * smooth_noise(H, W, 2, rnd)).astype(np.float32)
        # the pines
        pn = spec.get('pines')
        self.pn = pn
        if pn:
            x0, x1, y0, y1 = pn['box']
            # the pines' box at the picture's full size (tools/data/t2_remake_pictures.json
            # "grand-canyon-pines.png": the source's [y0 * 2:y1 * 2, x0 * 4:x1 * 4])
            q = np.asarray(Image.open(spec['pines_picture']).convert('RGB'), np.float32)
            r, g, b = q[..., 0], q[..., 1], q[..., 2]
            m = ((g > r * pn.get('red', 0.72)) & (g > b * 1.1)).astype(np.uint8) * 255
            m = np.asarray(Image.fromarray(m).resize((x1 - x0, y1 - y0), Image.BOX), np.float32) / 255
            mask = np.zeros((H, W), np.float32)
            mask[y0:y1, x0:x1] = np.clip((m - 0.12) / 0.35, 0, 1)
            # specks off, then a texel round the crowns (their edge moves too)
            mask = np.where(_blur(mask, 1) > 0.25, mask, 0)
            for _ in range(1):
                mask = np.maximum(mask, 0.6 * np.maximum.reduce(
                    [np.roll(mask, 1, 0), np.roll(mask, -1, 0), np.roll(mask, 1, 1), np.roll(mask, -1, 1)]))
            box = np.zeros((H, W), bool)
            box[y0:y1, x0:x1] = True
            self.pmask = mask * box
            # higher in a crown sways more: how far up the green run goes below each texel
            run = np.zeros((H, W), np.float32)
            g = self.pmask > 0.2
            for y in range(y1 - 2, y0 - 1, -1):
                run[y] = np.where(g[y], run[y + 1] + 1, 0)
            self.ptop = np.clip(run / pn.get('height', 14), 0.3, 1)
            rnd = np.random.default_rng(pn.get('seed', 29))
            self.pph = (2 * np.pi * smooth_noise(H, W, pn.get('cluster', 10), rnd)).astype(np.float32)
        self.extra_cells = cells_of(spec)

    def _river(self, img, k):
        rv = self.rv
        x0, x1, y0, y1 = rv['box']
        t = 2 * np.pi * k / self.N
        yy, m, ph = self.yy[y0:y1, x0:x1], self.rmask[y0:y1, x0:x1], self.rph[y0:y1, x0:x1]
        run = np.sin(2 * np.pi * yy / rv.get('wave', 9) - rv.get('turns', 3) * t)
        spark = np.clip(np.sin(rv.get('twinkle', 5) * t + 3 * ph), 0, 1) ** 4
        gain = rv.get('gain', 0.22) * run + rv.get('glint', 0.45) * spark
        lift = np.array(rv.get('colour', [220, 225, 235]), np.float32)
        a = np.clip(gain, 0, 1)[..., None] * m[..., None]
        d = np.clip(-gain, 0, 1)[..., None] * m[..., None]
        sub = img[y0:y1, x0:x1]
        img[y0:y1, x0:x1] = sub * (1 - a) + lift * a - sub * d * 0.6

    def _pines(self, img, k):
        pn = self.pn
        x0, x1, y0, y1 = pn['box']
        t = 2 * np.pi * k / self.N
        ys, xs = slice(y0, y1), slice(x0, x1)
        xx, yy = self.xx[ys, xs], self.yy[ys, xs]
        m, top, ph = self.pmask[ys, xs], self.ptop[ys, xs], self.pph[ys, xs]
        gust = (0.5 + 0.5 * np.cos(2 * np.pi * xx / pn.get('gust', 90) - t)) ** 1.5
        sw = pn.get('sway', 1.0)
        dx = m * top * sw * ((0.45 + 0.55 * gust) * np.sin(3 * t + ph) + 0.4 * gust
                             + 0.25 * np.sin(7 * t + 2 * ph))
        dy = m * top * 0.2 * sw * np.sin(6 * t + ph)
        src = self.pic          # the still picture under the crowns (rock, haze)
        sx, sy = xx - dx, np.clip(yy - dy, 0, self.H - 1)
        i0, j0 = np.floor(sx).astype(int) % self.W, np.floor(sy).astype(int)
        fx, fy = (sx - np.floor(sx))[..., None], (sy - j0)[..., None]
        i1, j1 = (i0 + 1) % self.W, np.minimum(j0 + 1, self.H - 1)
        out = (src[j0, i0] * (1 - fx) * (1 - fy) + src[j0, i1] * fx * (1 - fy)
               + src[j1, i0] * (1 - fx) * fy + src[j1, i1] * fx * fy)
        out = out * (1 + pn.get('sheen', 0.05) * (m * gust)[..., None])
        img[ys, xs] = np.clip(out, 0, 255)

    def picture(self, k):
        if getattr(self, '_done', None) == k:
            return self.cache[k]
        img = super().picture(k)
        if self.rv:
            self._river(img, k)
        if self.pn:
            self._pines(img, k)
        self._done = k
        return img

    def frames(self, spec):
        row, col = spec['cell']
        if not hasattr(self, 'strips'):
            self.strips, self.extra = [], {c: [] for c in self.extra_cells}
            for k in range(self.N):
                img = self.picture(k)
                self.strips.append(img[self.y0:self.y1].astype(np.float32))
                for r, c in self.extra_cells:
                    self.extra[(r, c)].append(img[64 * r:64 * r + 64, 64 * c:64 * c + 64].astype(np.float32))
        if (row, col) in self.extra:
            imgs = self.extra[(row, col)]
        else:
            ys = slice(64 * row - self.y0, 64 * row - self.y0 + 64)
            imgs = [s[ys, 64 * col:64 * col + 64] for s in self.strips]
        colours, _ = self.gen.sixteen(np.concatenate(imgs))
        shown = self.gen.rgb_of(np.array(colours, np.uint16))
        idx = [((im.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for im in imgs]
        return (row, col), colours, idx


if __name__ == '__main__':
    import json
    import sys
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1, y0, y1 = map(int, sys.argv[3:7])
    spec = json.loads(sys.argv[7])
    m = Canyon(None, pic, spec)
    sc = 4 if (x1 - x0) < 400 else 1
    ims = [Image.fromarray(m.picture(k)[y0:y1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * sc, (y1 - y0) * sc), Image.NEAREST) for k in range(m.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    strip = np.concatenate([np.asarray(im) for im in ims[::12]], axis=1)
    Image.fromarray(strip).save(sys.argv[2].replace('.gif', '_strip.png'))
    mk = np.zeros(pic.shape[:2], np.float32)
    if m.rv:
        mk = np.maximum(mk, m.rmask)
    if m.pn:
        mk = np.maximum(mk, m.pmask)
    Image.fromarray((mk[y0:y1, x0:x1] * 255).astype(np.uint8)).resize(((x1 - x0) * sc, (y1 - y0) * sc),
                                                                        Image.NEAREST).save(sys.argv[2].replace('.gif', '_mask.png'))
    print('extra cells', m.extra_cells)
