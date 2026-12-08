"""Test (2026-12-06): Cambodia's sky and lake (the 180-degree v5 picture,
rows "rows" of the frame picture), every cell of those rows its own
animation in one shared loop (frames x period the same ticks for all: they
stay in step, as aki_wind.py's).

The clouds drift in the wind as Akihabara's (two copies of the sky a loop's
length apart, each fading in and out: seamless). The land (green: G > B, or
dark) stands still; the drift fades to nothing toward it ("drift" texels a
loop at most, never more than the distance to the land), toward the rows'
top ("fade_top") and toward the horizon (far clouds slower, "fade_foot").
Under the shore ("water" texel row, the frame picture's) the clouds'
reflections drift with them (the horizon's mirror: as fast as the cloud
they mirror), the trees' reflections stay; then ripples draw the water
aside, more toward the near water (the harbour's, "ripple", "wave",
"cycles" rounds a loop), and on the brightest reflections "glitter" of the
pixels flash now and then.

Used by test_360.py ("lake"): LAKE = Lake(gen, pic, cfg['lake']) on the
first call, then LAKE.frames(spec) per cell.
    python cam_wind.py <frame texel png> <gif> x0 x1 ['{spec json}']   (preview)"""
import numpy as np

LUMA = np.array([0.3, 0.59, 0.11])


class Lake:
    def __init__(self, gen, pic, spec):
        self.gen, self.spec = gen, spec
        pic = pic.astype(np.float32)
        self.r0, self.r1 = spec['rows']
        self.N, self.D = spec.get('frames', 48), spec.get('drift', 12)
        y0, y1 = 64 * self.r0, 64 * self.r1 + 64
        self.y0 = y0
        self.src = pic[y0:y1]
        H, W = self.src.shape[:2]
        self.W = W
        r, g, b = self.src[..., 0], self.src[..., 1], self.src[..., 2]
        lum = self.src @ LUMA
        land = (((g > b + spec.get('green', 8)) | (r > b + spec.get('warm', 8))) & (lum < spec.get('bright', 180))) | (self.src.sum(2) < 150)
        land = land & (np.roll(land, 1, 1) | np.roll(land, -1, 1))     # no lone texels (a cloud's warm edge)
        # the trees and the buildings stand from their top down: in each column
        # everything under the topmost land texel above the shore (the palms'
        # grey trunks, the clouds between them), and its reflection
        wy_, hz_ = spec['water'] - y0, spec.get('horizon', 157) - y0
        above = land[:wy_]
        top = np.where(above.any(0), above.argmax(0), wy_)
        rows = np.arange(H)[:, None]
        land |= (rows >= top[None, :]) & (rows < wy_)
        land |= (rows >= wy_) & (rows <= 2 * hz_ - top[None, :] + spec.get('mirror_margin', 4)) & (top[None, :] < wy_)
        for _ in range(spec.get('margin', 2)):
            land[1:] |= land[:-1].copy(); land[:-1] |= land[1:].copy()
            land |= np.roll(land, 1, 1) | np.roll(land, -1, 1)
        dist = np.where(land, 0.0, float(self.D))
        cur = land.copy()
        for k in range(1, self.D):          # the distance to the land (chessboard; round the picture)
            nxt = cur.copy()
            nxt[1:] |= cur[:-1]; nxt[:-1] |= cur[1:]
            nxt |= np.roll(cur, 1, 1) | np.roll(cur, -1, 1)
            dist[nxt & ~cur] = k
            cur = nxt
        wy = spec['water']                  # the shore's foot (frame texels)
        hz = spec.get('horizon', 157)       # the mirror's line
        y = np.arange(y0, y1, dtype=float)[:, None]
        sky_y = np.where(y < wy, y, 2 * hz - y)     # the water: the sky it mirrors
        taper = np.where(y < wy, np.clip((y - y0) / spec.get('fade_top', 10), 0, 1), 1) * \
            np.clip((hz - sky_y) / spec.get('fade_foot', 60), 0, 1) ** 0.8
        self.amount = (dist / self.D * taper).astype(np.float32)
        # the ripples: from the shore down, more toward the near water
        yy, xx = np.mgrid[y0:y1, 0:W].astype(np.float32)
        grow = np.clip((yy - wy + 1) / max(1, y1 - wy), 0, 1) * (yy >= wy)
        self.grow, self.yy, self.xx = grow, yy, xx
        water = yy >= wy
        self.path = water & (lum > np.percentile(lum[water], spec.get('path', 88)))
        self.spark = np.percentile(self.src[water].reshape(-1, 3), 99.7, axis=0)
        self.twinkle = np.random.default_rng(spec.get('seed', 33)).uniform(0, 1, (H, W))
        self.cache = {}
        self.leaf = None
        if spec.get('tree'):
            self._tree(spec['tree'])

    def _tree(self, tree):
        """"tree" {"crown": [x0, x1, y0, y1], "mirror": [y0, y1] (its reflection's
        rows), "sway" texels, "cluster", "gust", "sheen"}: the big tree's crown
        in the wind (gw_wind.py's leaves): clusters of leaves swaying aside
        (3 and 7 times round the loop), gusts running along, its edge against
        the sky moving with it; its reflection in the water the same, upside down."""
        from gw_wind import smooth_noise
        p, (H, W) = self.src, self.src.shape[:2]
        r, g, b = p[..., 0], p[..., 1], p[..., 2]
        yy, xx = self.yy, self.xx
        green = (g >= r * 0.92) & (g > b * 1.12)
        x0, x1, c0, c1 = tree['crown']
        m0, m1 = tree.get('mirror', [0, 0])
        crown = green & (xx >= x0) & (xx < x1) & (yy >= c0) & (yy < c1)
        refl = green & (xx >= x0) & (xx < x1) & (yy >= m0) & (yy < m1)
        leaf = (crown | refl).astype(np.float32)
        for _ in range(2):          # its edge against the sky too, softly
            leaf = np.maximum(leaf, 0.6 * np.maximum.reduce([np.roll(leaf, 1, 0), np.roll(leaf, -1, 0),
                                                             np.roll(leaf, 1, 1), np.roll(leaf, -1, 1)]))
        box = (xx >= x0 - 3) & (xx < x1 + 3) & (((yy >= c0 - 3) & (yy < c1)) | ((yy >= m0) & (yy < m1 + 3)))
        self.leaf = leaf * box
        self.flip = np.where(yy >= m0, -1.0, 1.0) if m1 else 1.0    # the reflection: dy upside down
        rnd = np.random.default_rng(tree.get('seed', 17))
        self.lph = (2 * np.pi * smooth_noise(H, W, tree.get('cluster', 5), rnd) * 2).astype(np.float32)
        self.lamp = (0.6 + 0.8 * smooth_noise(H, W, 9, rnd)).astype(np.float32)
        self.tree = tree

    def _leaves(self, img, phase):
        s, t = self.tree, 2 * np.pi * phase
        lw, ph, xx, yy = self.leaf, self.lph, self.xx, self.yy
        sw = s.get('sway', 1.0)
        gust = (0.5 + 0.5 * np.cos(2 * np.pi * xx / s.get('gust', 360) - t)) ** 1.5
        dx = lw * (sw * self.lamp * (0.35 + 0.65 * gust) * (0.75 * np.sin(3 * t + ph) + 0.25 * np.sin(7 * t + 1.7 * ph))
                   + 0.35 * sw * gust)
        dy = lw * self.flip * 0.3 * sw * self.lamp * gust * np.sin(5 * t + 2.3 * ph)
        H = img.shape[0]
        sx, sy = (xx - dx) % self.W, np.clip(yy - self.y0 - dy, 0, H - 1)
        i0, j0 = np.floor(sx).astype(int) % self.W, np.floor(sy).astype(int)
        fx, fy = (sx - np.floor(sx))[..., None], (sy - j0)[..., None]
        i1, j1 = (i0 + 1) % self.W, np.minimum(j0 + 1, H - 1)
        out = (img[j0, i0] * (1 - fx) * (1 - fy) + img[j0, i1] * fx * (1 - fy) + img[j1, i0] * (1 - fx) * fy
               + img[j1, i1] * fx * fy)
        out = out * (1 + s.get('sheen', 0.05) * lw * gust)[..., None]
        return np.clip(out, 0, 255).astype(np.float32)

    def _shift(self, img, dx):
        sx = (self.xx - dx) % self.W
        i0 = np.floor(sx).astype(int) % self.W
        fx = (sx - np.floor(sx))[..., None]
        rows = (self.yy - self.y0).astype(int)
        return img[rows, i0] * (1 - fx) + img[rows, (i0 + 1) % self.W] * fx

    def strip(self, k):
        """The rows' picture at frame k of the loop."""
        if k in self.cache:
            return self.cache[k]
        spec, phase = self.spec, k / self.N
        # the two copies' weights: "sharp" > 1 the cross-fade shorter (most of
        # the loop one copy alone, crisp; 1 the triangle: always a blend)
        sh = spec.get('sharp', 1)
        wa = np.clip((1 - abs(2 * phase - 1)) * sh - (sh - 1) / 2, 0, 1)
        wa = wa * wa * (3 - 2 * wa)
        out = 0
        for off, wt in ((phase, wa), ((phase + 0.5) % 1, 1 - wa)):
            if wt > 0:
                out = out + wt * self._shift(self.src, self.D * off * self.amount)
        if self.leaf is not None:
            out = self._leaves(out.astype(np.float32), phase)
        t = 2 * np.pi * spec.get('cycles', 4) * phase
        amp, g, yy, xx = spec.get('ripple', 1.5), self.grow, self.yy, self.xx
        dx = amp * (0.35 + g) * g * (np.sin(t - 2 * np.pi * xx / spec.get('wave', 48) + 0.9 * yy)
                                     + 0.4 * np.sin(2 * t + 2 * np.pi * xx / 23 + 1.7 * yy))
        out = self._shift(out.astype(np.float32), dx)
        f = (k * spec.get('cycles', 4)) % self.N        # the glitter: once a ripple round
        on = self.path & (np.abs(self.twinkle - (f + 0.5) / self.N) < spec.get('glitter', 0.04) / 2)
        out[on] = self.spark
        self.cache[k] = out.astype(np.float32)
        return self.cache[k]

    def frames(self, spec):
        """As weave_frames() returns: the cell, its colours, its frames."""
        row, col = spec['cell']
        ys = slice(64 * row - self.y0, 64 * row - self.y0 + 64)
        imgs = [self.strip(k)[ys, 64 * col:64 * col + 64] for k in range(self.N)]
        colours, _ = self.gen.sixteen(np.concatenate(imgs))
        shown = self.gen.rgb_of(np.array(colours, np.uint16))
        idx = [((im.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for im in imgs]
        return (row, col), colours, idx


if __name__ == '__main__':
    import json
    import sys
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    spec = dict({'rows': [1, 3], 'water': 163}, **(json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}))
    lake = Lake(None, pic, spec)
    ims = [Image.fromarray(np.concatenate([pic[:64 * lake.r0, x0:x1], lake.strip(k)[:, x0:x1]]).clip(0, 255)
                           .astype(np.uint8)).resize(((x1 - x0) * 2, 256 * 2), Image.NEAREST) for k in range(lake.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    Image.fromarray((lake.amount * 255).astype(np.uint8)).save(sys.argv[2].replace('.gif', '_amount.png'))
