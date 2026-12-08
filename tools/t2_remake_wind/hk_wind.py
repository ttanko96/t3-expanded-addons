"""Test (2026-12-07): Hong Kong Rooftop's sky, harbour and lights (the
180-degree v3 picture, 5 rows: extend.py's one more on top), every cell of
rows "rows" its own animation in one shared loop (as cam_wind.py's).

- The clouds drift in the wind as Akihabara's / Cambodia's (two copies a loop's
  length apart, cross-faded), fading out toward the rows' top ("fade_top")
  and toward the hills ("horizon" texel row, "fade_foot"); the moon ("moon"
  [x0, x1, y0, y1]) and the buildings ("still" [[x0, x1, y top], ...]) stand.
- The harbour from the shore ("water" texel row) down: ripples draw it aside
  (more toward the near water), "glitter" on the brightest reflections. The
  buildings, the roofs ("still") and dark grey things (poles, aerials) not.
- The neon signs ("neon" [[x, y, w, h], ...], frame texels) flicker now and
  then each its own way (off: "neon_off" of their light, a stutter now and then).
- The towers' red beacons (red specks between "beacons" [y0, y1]) blink
  together ("blink" [on, every] frames).

Used by test_360.py ("hk"): HK = Harbour(gen, pic, cfg['hk']); HK.frames(spec) per cell.
    python hk_wind.py <frame texel png> <gif> x0 x1 ['{spec json}']   (preview)"""
import numpy as np
import cam_wind
from aki_wind import lamp_off

LUMA = np.array([0.3, 0.59, 0.11])


def blobs(mask):
    """The 4-connected pieces of mask: (ys, xs) each."""
    from collections import deque
    seen = np.zeros_like(mask)
    h, w = mask.shape
    out = []
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        q, ys, xs = deque([(y0, x0)]), [], []
        seen[y0, x0] = True
        while q:
            y, x = q.popleft()
            ys.append(y); xs.append(x)
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]:
                    seen[yy, xx] = True
                    q.append((yy, xx))
        out.append((np.array(ys), np.array(xs)))
    return out


class Harbour(cam_wind.Lake):
    def __init__(self, gen, pic, spec):
        self.gen, self.spec = gen, spec
        pic = pic.astype(np.float32)
        self.r0, self.r1 = spec['rows']
        self.N, self.D = spec.get('frames', 48), spec.get('drift', 4)
        y0, y1 = 64 * self.r0, 64 * self.r1 + 64
        self.y0 = y0
        self.src = pic[y0:y1]
        H, W = self.src.shape[:2]
        self.W = W
        yy, xx = np.mgrid[y0:y1, 0:W].astype(np.float32)
        self.yy, self.xx = yy, xx
        r, g, b = self.src[..., 0], self.src[..., 1], self.src[..., 2]
        lum = self.src @ LUMA
        wy, hz = spec['water'], spec['horizon']
        # what stands: the buildings and roofs, the moon, all under the hills' line above the water
        still = np.zeros((H, W), bool)
        for x0, x1, top in spec.get('still', []):
            still |= (xx >= x0) & (xx < x1) & (yy >= top)
        mx0, mx1, my0, my1 = spec['moon']
        still |= (xx >= mx0) & (xx < mx1) & (yy >= my0) & (yy < my1)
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
        taper = np.clip((yy - y0) / spec.get('fade_top', 10), 0, 1) * \
            np.clip((hz - yy) / spec.get('fade_foot', 40), 0, 1) ** 0.8
        cx0, cx1 = spec.get('clouds_x', [0, W])        # where the clouds are (the plain sky: no cells)
        self.amount = (dist / self.D * taper * (yy < hz) * (xx >= cx0) * (xx < cx1)).astype(np.float32)
        # the water: under the shore, not the buildings, roofs, poles (dark grey)
        grey = (lum < spec.get('grey_lum', 70)) & (r > b - spec.get('grey_blue', 6))
        water = (yy >= wy) & ~still & ~grey
        soft = water.astype(np.float32)
        for _ in range(2):          # no hard edge where the ripples stop
            soft = np.minimum(soft, 0.5 * (soft + np.minimum.reduce([np.roll(soft, 1, 0), np.roll(soft, -1, 0),
                                                                     np.roll(soft, 1, 1), np.roll(soft, -1, 1)])))
        grow = np.clip((yy - wy + 1) / max(1, y1 - wy), 0, 1) * (yy >= wy)
        self.grow = grow * soft
        self.path = water & (lum > np.percentile(lum[water], spec.get('path', 88)))
        self.spark = np.percentile(self.src[water].reshape(-1, 3), 99.7, axis=0)
        self.twinkle = np.random.default_rng(spec.get('seed', 33)).uniform(0, 1, (H, W))
        self.cache, self.leaf = {}, None
        rnd = np.random.default_rng(spec.get('seed', 33) + 1)
        # the neon signs: their strong colours
        sat = self.src.max(-1) - self.src.min(-1)
        self.signs = []
        for x, y, w, h in spec.get('neon', []):
            m = np.zeros((H, W), bool)
            ys, ye = max(0, y - y0), max(0, y + h - y0)
            m[ys:ye, x:x + w] = (sat[ys:ye, x:x + w] > 60) & (self.src[ys:ye, x:x + w].max(-1) > 110)
            lv = np.ones(self.N)
            for _ in range(int(rnd.integers(1, 4))):
                s, n = int(rnd.integers(self.N)), int(rnd.integers(1, 4))
                lv[[(s + i) % self.N for i in range(n)]] = spec.get('neon_off', 0.45)
                if rnd.uniform() < 0.5:
                    lv[(s + n + 1) % self.N] = spec.get('neon_off', 0.45)     # a stutter: off, on, off
            self.signs.append((m, lv))
        # the beacons: small red specks with dark sky over them
        self.beacons = np.zeros((H, W), bool)
        if spec.get('beacons'):
            by0, by1 = spec['beacons']
            for ys, xs in blobs((r > 130) & (r > 1.7 * g) & (r > 1.7 * b) & (yy >= by0) & (yy < by1) & ~still):
                above = lum[max(0, ys.min() - 6):max(0, ys.min() - 2), max(0, xs.min() - 1):xs.max() + 2]
                if len(ys) <= spec.get('beacon_size', 12) and above.size and above.mean() < 60:
                    self.beacons[ys, xs] = True
            lamps = [(x, y) for y, x in zip(*np.nonzero(self.beacons))]
            self.unlit = lamp_off(self.src, lamps) if lamps else self.src
        self.n_beacons = len(blobs(self.beacons)) if self.beacons.any() else 0

    def strip(self, k):
        if k in self.cache:
            return self.cache[k]
        out = super().strip(k).copy()
        on, every = self.spec.get('blink', [3, 12])
        if self.beacons.any() and k % every >= on:
            ring = self.beacons.copy()
            for _ in range(2):
                ring[1:] |= ring[:-1]; ring[:-1] |= ring[1:]; ring[:, 1:] |= ring[:, :-1]; ring[:, :-1] |= ring[:, 1:]
            out[ring] = self.unlit[ring]
        for m, lv in self.signs:
            if lv[k] < 1:
                out[m] = out[m] * lv[k]
        self.cache[k] = out
        return out

    def cells(self, cols):
        """The cells that change in the loop (the others: no animation)."""
        r0 = self.r0
        moving = (self.amount > 0) | (self.grow > 0) | self.beacons
        for m, _ in self.signs:
            moving |= m
        return [(r0 + r, c) for r in range(self.r1 - r0 + 1) for c in range(cols)
                if moving[64 * r:64 * r + 64, 64 * c:64 * c + 64].any()]


if __name__ == '__main__':
    import json
    import sys
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    spec = json.loads(sys.argv[5])
    hk = Harbour(None, pic, spec)
    print('beacons', hk.n_beacons, 'neon texels', [int(m.sum()) for m, _ in hk.signs])
    ims = [Image.fromarray(np.concatenate([pic[:64 * hk.r0, x0:x1], hk.strip(k)[:, x0:x1]]).clip(0, 255)
                           .astype(np.uint8)).resize(((x1 - x0) * 2, pic.shape[0] * 2), Image.NEAREST) for k in range(hk.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    Image.fromarray(((hk.amount / max(hk.amount.max(), 1e-6) * 0.5 + hk.grow * 0.5) * 255).astype(np.uint8)) \
        .save(sys.argv[2].replace('.gif', '_mask.png'))
