"""Test (2026-12-06): the wind in the Great Wall's trees and grass ("foliage"
{"rows": [r0, r1], "frames", "period", ...}): every cell of those rows its
own animation in one shared loop (as aki_wind.py), only the leaves and the
grass moving, the wall, the towers, the rocks, the hazy far hills and the
sky standing still.

The leaves: green texels under the horizon ("from" texel row), the hazy
(little saturated) far ones still; clusters of a few texels (a smooth
random phase field) swaying aside, gusts ("gust" texels apart) running
along the picture, the near trees ("near" row) most ("sway" texels), the
far ones less; the gusts turn the leaves a little paler ("sheen").
The grass: from "grass" texel row down, bending more toward its foot
("blade" texels), the gusts sweeping over it paler.

The lone pines on the rock ("crowns" [[x0, x1, y0, y1], ...] boxes of
texels): their dark crowns against the sky (not the brown trunks, the
bluish hills behind) each swaying as one ("crown_sway" texels, its own
phase), rustling a little, their edge against the sky moving with them.

Seamless: every motion a whole number of times round the loop.

Used by test_360.py: FOLIAGE = Foliage(gen, pic, cfg['foliage']) on the
first call, then FOLIAGE.frames(spec) per cell.
    python gw_wind.py <picture texels png> <out gif> [x0 x1]   (a preview)"""
import numpy as np

LUMA = np.array([0.3, 0.59, 0.11])


def smooth_noise(h, w, scale, rnd):
    """A smooth random field (0..1), features about scale texels, wrapping
    round horizontally."""
    gh, gw = h // scale + 3, max(2, w // scale)
    g = rnd.uniform(0, 1, (gh, gw))
    y = np.arange(h) / scale
    x = np.arange(w) / scale * gw / (w / scale)
    y0, x0 = np.floor(y).astype(int), np.floor(x).astype(int)
    fy, fx = (y - y0)[:, None], (x - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    x1 = (x0 + 1) % gw
    a, b = g[y0][:, x0 % gw], g[y0][:, x1]
    c, d = g[y0 + 1][:, x0 % gw], g[y0 + 1][:, x1]
    return a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy


class Foliage:
    def __init__(self, gen, pic, spec):
        self.gen, self.pic, self.spec = gen, pic.astype(float), spec
        self.r0, self.r1 = spec['rows']
        self.N = spec.get('frames', 48)
        p = self.pic
        H, W = p.shape[:2]
        yy, xx = np.mgrid[0:H, 0:W].astype(float)
        r, g, b = p[..., 0], p[..., 1], p[..., 2]
        mx, mn = p.max(2), p.min(2)
        sat = (mx - mn) / np.maximum(mx, 1)
        y_from, y_near, y_grass = spec.get('from', 236), spec.get('near', 330), spec.get('grass', 338)
        # the leaves: green (not the wall's tan, the rocks' grey, the sky)
        green = (g >= r * 0.92) & (g > b * 1.12) & (yy >= y_from) & (yy < y_grass)
        clear = np.clip((sat - spec.get('haze', 0.16)) / 0.14, 0, 1)        # the haze: far, still
        if spec.get('leaf_warm'):
            # "leaf_warm" (Kyoto at sunset: the green test finds next to nothing
            # in the warm light): the pink blossoms (blue near green) and the
            # warm-lit greens, saturated (not the grey roofs, not the orange
            # wood); the far hills and the town "still" boxes
            lum = p @ LUMA
            pink = (b > 0.7 * g) & (sat > 0.2) & (lum > 40)
            warm = (g > 0.6 * r) & (g > b * 1.05) & (sat > 0.2) & (lum > 20)
            green = (pink | warm) & (yy >= y_from) & (yy < y_grass)
            clear = np.ones_like(clear)
        if spec.get('leaf_dark'):
            # "leaf_dark" lum (the Taj Mahal's monsoon night: the leaves dark
            # teal, bluer than green): darker than it, green well over red
            # (not the sky, the marble, the red sandstone), down to "leaf_to"
            lum = p @ LUMA
            green = (lum < spec['leaf_dark']) & (g > r * 1.3) & (yy >= y_from) & (yy < spec.get('leaf_to', y_grass))
            clear = np.ones_like(clear)
        depth = np.clip((yy - y_from) / (y_near - y_from), 0, 1) ** 1.3
        leaf = green * clear * (0.25 + 0.75 * depth)
        # "lonely" n: a leaf texel with fewer than n leaf neighbours (of 8) still
        # (Athens: the marble's greenish shadow specks)
        if spec.get('lonely'):
            m = leaf > 0
            n = sum(np.roll(np.roll(m, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) - m
            leaf = leaf * (n >= spec['lonely'])
        # "still" [[x0, x1, y0, y1], ...]: boxes standing still (Athens' colonnade)
        for x0, x1, y0, y1 in spec.get('still', []):
            leaf[(xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)] = 0
        # a texel round them too (the crowns' edge against the sky moves), softly
        w = leaf.copy()
        for _ in range(2):
            w = np.maximum(w, 0.6 * np.maximum.reduce([np.roll(w, 1, 0), np.roll(w, -1, 0), np.roll(w, 1, 1), np.roll(w, -1, 1)]))
        w[yy >= y_grass] = 0
        # the lone pines' crowns: dark, not the trunks' brown, not the hills' blue
        cw = np.zeros((H, W))
        self.cph = np.zeros((H, W))
        lum = p @ LUMA
        crnd = np.random.default_rng(spec.get('seed', 17) + 1)
        for x0, x1, y0, y1, *own in spec.get('crowns', []):
            # a fifth number: the crown's phase (a crown across the wrap edge:
            # its two boxes the same, one tree swaying as one)
            box = (xx >= x0) & (xx < x1) & (yy >= y0) & (yy < y1)
            crown = box & (lum < spec.get('crown_dark', 140)) & (r < g * 1.18) & (b < g * spec.get('crown_blue', 1.02))
            m = crown.astype(float)
            for _ in range(2):          # its edge against the sky too
                m = np.maximum(m, 0.7 * np.maximum.reduce([np.roll(m, 1, 0), np.roll(m, -1, 0), np.roll(m, 1, 1), np.roll(m, -1, 1)]))
            m *= box
            cw = np.maximum(cw, m)
            ph0 = crnd.uniform(0, 2 * np.pi)
            self.cph[box] = own[0] if own else ph0
            w[box] = 0
        self.crown = cw
        self.leaf = w
        # the grass: the meadow in front, bending more toward its foot
        grass = (yy >= y_grass) & (mx - mn > 18) & (g > b * 1.1)
        grow = np.clip((yy - y_grass + 2) / max(1, H - y_grass), 0, 1)
        self.grass = grass * (0.35 + 0.65 * grow) * (yy >= y_grass)
        rnd = np.random.default_rng(spec.get('seed', 17))
        self.phase = 2 * np.pi * smooth_noise(H, W, spec.get('cluster', 5), rnd) * 2
        self.amp = 0.6 + 0.8 * smooth_noise(H, W, 9, rnd)
        self.xx, self.yy, self.H, self.W = xx, yy, H, W
        self.cache = {}

    def frame(self, k, y0, y1):
        """Rows y0..y1 of the whole picture's frame k (cached per band)."""
        key = (k, y0, y1)
        if key in self.cache:
            return self.cache[key]
        s, n = self.spec, self.N
        t = 2 * np.pi * k / n
        ys = slice(y0, y1)
        xx, yy = self.xx[ys], self.yy[ys]
        gust = (0.5 + 0.5 * np.cos(2 * np.pi * xx / s.get('gust', 360) - t)) ** 1.5
        # the leaves: the clusters sway (3 times round), rustle (7), the gusts push them
        ph = self.phase[ys]
        lw = self.leaf[ys]
        sway = s.get('sway', 1.3) * self.amp[ys] * (0.35 + 0.65 * gust) * \
            (0.75 * np.sin(3 * t + ph) + 0.25 * np.sin(7 * t + 1.7 * ph)) + 0.35 * s.get('sway', 1.3) * gust
        dyl = 0.3 * s.get('sway', 1.3) * self.amp[ys] * gust * np.sin(5 * t + 2.3 * ph)
        # the grass: blades bending with waves running along, the gusts further
        gw = self.grass[ys]
        blade = s.get('blade', 1.6) * gw * ((0.4 + 0.6 * gust) * np.sin(4 * t - 2 * np.pi * xx / s.get('wave', 46) + 0.5 * yy)
                                            + 0.6 * gust)
        # the lone pines: each crown as one, rustling a little
        cw, cph = self.crown[ys], self.cph[ys]
        cs = s.get('crown_sway', 2.2)
        csway = cs * ((0.45 + 0.55 * gust) * np.sin(3 * t + cph) + 0.4 * gust) + 0.35 * cs * np.sin(7 * t + 2 * ph)
        dx = lw * sway + blade + cw * csway
        dy = lw * dyl + cw * 0.25 * cs * np.sin(6 * t + cph + ph)
        sx, sy = (xx - dx) % self.W, np.clip(yy - dy, 0, self.H - 1)
        x0, yi0 = np.floor(sx).astype(int) % self.W, np.floor(sy).astype(int)
        fx, fy = (sx - np.floor(sx))[..., None], (sy - yi0)[..., None]
        x1, yi1 = (x0 + 1) % self.W, np.minimum(yi0 + 1, self.H - 1)
        p = self.pic
        img = (p[yi0, x0] * (1 - fx) * (1 - fy) + p[yi0, x1] * fx * (1 - fy) + p[yi1, x0] * (1 - fx) * fy
               + p[yi1, x1] * fx * fy)
        img = img * (1 + (s.get('sheen', 0.06) * lw + s.get('grass_sheen', 0.1) * gw) * gust)[..., None]
        img = np.clip(img, 0, 255)
        self.cache[key] = img
        return img

    def frames(self, spec):
        """As weave_frames() returns: the cell, its colours, its frames."""
        row, col = spec['cell']
        y0 = 64 * row
        imgs = [self.frame(k, y0, y0 + 64)[:, 64 * col:64 * col + 64] for k in range(self.N)]
        colours, _ = self.gen.sixteen(np.concatenate(imgs))
        shown = self.gen.rgb_of(np.array(colours, np.uint16))
        idx = [((im.reshape(-1, 1, 3) - shown[None]) ** 2).sum(2).argmin(1).reshape(64, 64) for im in imgs]
        return (row, col), colours, idx


if __name__ == '__main__':
    import sys
    import json
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), float)
    spec = dict(json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}, rows=[3, 5])
    x0, x1 = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, pic.shape[1])
    f = Foliage(None, pic, spec)
    Image.fromarray((np.clip(f.leaf + f.grass + f.crown, 0, 1) * 255).astype(np.uint8)).save(sys.argv[2].replace('.gif', '_mask.png'))
    shots = []
    for k in range(f.N):
        im = f.frame(k, 192, 384)[:, x0:x1]
        shots.append(Image.fromarray(im.astype(np.uint8)).resize(((x1 - x0) * 3, 192 * 3), Image.NEAREST))
    shots[0].save(sys.argv[2], save_all=True, append_images=shots[1:], duration=133, loop=0)
