"""Test (2026-12-07): the Serene Forest's wind and falling leaves ("meadow"
with "leaffall", as hills_wind.Meadow; test_360.py picks it):
- the leaves: hills_wind's "leaf_warm" (the sunlit leaves and the mist)
  and the dark canopy too: texels of leafy texture (the brightness changing
  up and down, "texture" at least, more than across: not the trunks, whose
  edges run up and down) and greenish; the "still" boxes standing;
- the falling leaves ("leaffall" {"count", "colours", "size", "seed",
  "margin"}): small brown leaves drifting down through the animated rows,
  tumbling (their width turning) and swaying aside, each once a loop from
  the rows' top to their foot at its own phase, fading in and out at the
  ends (the loop seamless, nothing cut at the rows' edges);
- the wolves ("eyes" {"at": [[x, y], ...] the eyes' middles in the bushes,
  or "count" of the darkest places in "band"; "gap", "length", "colour",
  "head", "head_dark", "rim", "rim_alpha"}): in turn, once a loop, a
  wolf's head darkening out of the bush, its outline faintly lit, the
  lower half behind the bush's leaves, then the eyes lighting up,
  blinking once, going out. A cell of an eye pair outside the rows is
  animated on its own (test_360.py adds it: Forest.extra_cells).
    python sf_wind.py <frame texel png> <gif> x0 x1 ['{spec json}']   (preview)"""
import numpy as np
from hills_wind import Meadow, LUMA


def _blur(a, n=2):
    for _ in range(n):
        a = (a + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 5
    return a


def head_box(eyes):
    """A wolf's head's size: the scale, the box (screen pixels, lines), the
    eyes' place in it."""
    sc = eyes.get('gap', 4) / 0.6          # the eyes at x +-0.3 of the head
    bw, bh = int(2.2 * sc + 6), int(2.0 * sc + 6)
    return sc, bw, bh, bw / 2, 0.75 * sc + 3


def cells_of(eyes, r0, r1):
    """The cells the wolves' heads touch outside rows r0..r1 (test_360.py
    animates them too)."""
    if not eyes or not eyes.get('at'):
        return []
    sc, bw, bh, ox, oy = head_box(eyes)
    out = set()
    for x, y, *_ in eyes['at']:
        x0, y0 = int(round(x - ox)), int(round(y - 2 * oy))
        for r in range(y0 // 64, (y0 + 2 * bh - 1) // 64 + 1):
            for c in range(x0 // 64, (x0 + bw - 1) // 64 + 1):
                if not r0 <= r <= r1:
                    out.add((r, c % 24))
    return sorted(out)


class Forest(Meadow):
    def __init__(self, gen, pic, spec):
        super().__init__(gen, pic, spec)
        p = self.pic
        H, W = p.shape[:2]
        yy, xx = self.yy, self.xx
        lum = p @ LUMA
        gy = _blur(np.abs(np.roll(lum, -1, 0) - np.roll(lum, 1, 0)))
        gx = _blur(np.abs(np.roll(lum, -1, 1) - np.roll(lum, 1, 1)))
        g, b = p[..., 1], p[..., 2]
        leafy = (gy > spec.get('texture', 3)) & (gy > 0.7 * gx) & (g > b * 1.1) & (lum > 5)
        leafy = _blur(leafy.astype(np.float32), 1) > 0.4
        f0, near = spec.get('from', 40), spec.get('near', 200)
        depth = np.clip((yy - f0) / (near - f0), 0, 1) ** 1.3
        dark = leafy * (yy >= f0) * (0.25 + 0.75 * depth)
        for x0, x1, a0, a1 in spec.get('still', []):
            dark[(xx >= x0) & (xx < x1) & (yy >= a0) & (yy < a1)] = 0
        self.fol.leaf = np.maximum(self.fol.leaf, dark * spec.get('dark_sway', 1.0))
        # the falling leaves
        fall = spec.get('leaffall')
        self.leaves = []
        if fall:
            rnd = np.random.default_rng(fall.get('seed', 31))
            m = fall.get('margin', 6)
            cols = fall.get('colours', [[128, 84, 42], [108, 70, 36], [146, 100, 50], [96, 64, 34]])
            n = fall.get('count', 36)
            for i in range(n):
                self.leaves.append(dict(
                    x=(i + rnd.uniform(0, 1)) * W / n, phase=rnd.uniform(0, 1),
                    top=self.y0 + m, foot=self.y1 - m - rnd.uniform(0, 40),
                    sway=rnd.uniform(3, 8), swings=int(rnd.integers(1, 3)), ph=rnd.uniform(0, 2 * np.pi),
                    spins=int(rnd.integers(3, 7)), sph=rnd.uniform(0, 2 * np.pi),
                    size=fall.get('size', 2.2) * rnd.uniform(0.75, 1.25),
                    tilt=rnd.uniform(-0.6, 0.6), colour=np.array(cols[i % len(cols)], np.float32)
                    * rnd.uniform(0.85, 1.1)))
        # the wolves' eyes ("eyes" {"count", "band": [y0, y1], "apart", "gap",
        # "colour", "length", "seed"}): pairs in the darkest places of the
        # band (the shade between the trunks, far apart), each lighting up
        # once a loop at its own time, blinking once, going out again
        eyes = spec.get('eyes')
        self.eyes = []
        if eyes:
            rnd = np.random.default_rng(eyes.get('seed', 41))
            a0, a1 = eyes.get('band', [230, 310])
            a0, a1 = max(a0, self.y0 + 4), min(a1, self.y1 - 4)
            dim = _blur(lum, 4)
            cand = dim[a0:a1].copy()
            for x0, x1, b0, b1 in spec.get('still', []):      # not on the big trunks
                cand[max(b0 - a0, 0):max(b1 - a0, 0), max(x0 - 6, 0):x1 + 6] = 1e9
            n = len(eyes['at']) if eyes.get('at') else eyes.get('count', 5)
            starts = list(rnd.permutation(n) / n)
            for i, (x, y, *st) in enumerate(eyes.get('at', [])):   # "at": the bushes' places, picked by hand
                self.eyes.append(dict(x=float(x), y=float(y), start=st[0] if st else starts[i]))   # (a pack: near starts)
            for i in range(n - len(self.eyes)):
                y, x = np.unravel_index(np.argmin(cand), cand.shape)
                xs = (np.arange(W) - x + W // 2) % W - W // 2
                cand[:, np.abs(xs) < eyes.get('apart', 150)] = 1e9
                self.eyes.append(dict(x=float(x), y=float(y + a0), start=starts[i]))
        self.eyespec = eyes or {}
        # the wolves' heads (a front view: ears up, cheek ruff, the muzzle),
        # their fill and outline masks in texels, the bush in front of their
        # lower half (the picture's leafy highlights cover it)
        self.occl = np.clip((lum - _blur(lum, 3)) / 5, 0, 1)
        for e in self.eyes:
            e['head'] = self._head(e) if self.eyespec.get('head', True) else None
        # the eyes' cells outside the animated rows (in the bushes): their own
        self.extra_cells = cells_of(self.eyespec, self.r0, self.r1)
        self.cache2 = {}

    HEAD = [(-0.62, 0.72), (-1.05, 0.42), (-0.9, 0.08), (-0.82, -0.5), (-0.48, -0.14), (0, -0.2),
            (0.48, -0.14), (0.82, -0.5), (0.9, 0.08), (1.05, 0.42), (0.62, 0.72), (0.3, 0.9),
            (0.2, 1.32), (0, 1.4), (-0.2, 1.32), (-0.3, 0.9)]

    def _head(self, e):
        """The head's fill and outline (alpha, texels), its box's corner."""
        from PIL import Image, ImageDraw
        sc, bw, bh, ox, oy = head_box(self.eyespec)
        ss = 8
        pts = [((ox + x * sc) * ss, (oy + (y - 0.25) * sc) * ss) for x, y in self.HEAD]
        fill, line = Image.new('L', (bw * ss, bh * ss)), Image.new('L', (bw * ss, bh * ss))
        ImageDraw.Draw(fill).polygon(pts, fill=255)
        ImageDraw.Draw(line).line(pts + pts[:1], fill=255, width=int(0.9 * ss), joint='curve')
        size = (bw, bh * 2)                             # 2 texel rows a line
        f = np.asarray(fill.resize(size, Image.BOX), np.float32) / 255
        o = np.asarray(line.resize(size, Image.BOX), np.float32) / 255
        x0, y0 = int(round(e['x'] - ox)), int(round(e['y'] - 2 * oy))
        yy = np.arange(size[1])[:, None] / 2 - oy       # lines below the eyes
        fade = np.clip(1 - (yy - 0.35 * sc) / (0.7 * sc), 0.15, 1)      # the bush over the muzzle and neck
        H, W = self.pic.shape[:2]
        ys, xs = np.arange(y0, y0 + size[1]), np.arange(x0, x0 + size[0]) % W
        bush = 1 - 0.7 * self.occl[np.ix_(ys, xs)] * (yy > 0)
        return dict(x0=x0, y0=y0, fill=f * fade * bush, line=o * fade * bush)

    def _eyes(self, img, k):
        s = self.eyespec
        H, W = img.shape[:2]
        length, gap = s.get('length', 0.3), s.get('gap', 4)
        colour = np.array(s.get('colour', [255, 196, 70]), np.float32)
        for e in self.eyes:
            t = (k / self.N - e['start']) % 1
            if t >= length:
                continue
            u = t / length
            a = np.clip(min(u, 1 - u) / 0.2, 0, 1)
            if 0.55 <= u < 0.62:         # a blink
                a *= 0.1
            ah = np.clip(min(u, 1 - u) / 0.12, 0, 1)      # the head a little before the eyes
            hd = e.get('head')
            if hd is not None and ah > 0:
                h, w = hd['fill'].shape
                Y, X = np.ix_(np.arange(hd['y0'], hd['y0'] + h), np.arange(hd['x0'], hd['x0'] + w) % W)
                part = img[Y, X]
                dark = part * (1 - s.get('head_dark', 0.75) * ah * hd['fill'][..., None])
                rim = np.array(s.get('rim', [64, 76, 58]), np.float32)
                la = (s.get('rim_alpha', 0.55) * ah * hd['line'])[..., None]
                img[Y, X] = dark * (1 - la) + np.maximum(dark, rim) * la
            if a <= 0:
                continue
            for side in (-0.5, 0.5):
                cx, cy = e['x'] + side * gap, e['y']
                ys = np.arange(int(cy) - 4, int(cy) + 6)
                xs = np.arange(int(cx) - 3, int(cx) + 5)
                Y, X = np.meshgrid(ys, xs, indexing='ij')
                d = np.hypot(X + 0.5 - cx, (Y + 0.5 - cy) / 2)
                core = np.clip(s.get('eye', 1.4) - d, 0, 1)
                glow = 0.35 * np.exp(-(d / (1.15 * s.get('eye', 1.4))) ** 2)
                al = np.clip(core + glow, 0, 1) * a * s.get('eye_alpha', 1.0)
                Xw = X % W
                img[Y, Xw] = img[Y, Xw] * (1 - al[..., None]) + colour * al[..., None]

    def picture(self, k):
        if k in self.cache2:
            return self.cache2[k]
        img = np.array(super().picture(k), np.float32)
        H, W = img.shape[:2]
        for lf in self.leaves:
            t = (k / self.N + lf['phase']) % 1
            a = np.clip(min(t, 1 - t) / 0.12, 0, 1)
            if a <= 0:
                continue
            cx = (lf['x'] + lf['sway'] * np.sin(2 * np.pi * lf['swings'] * t + lf['ph'])) % W
            cy = lf['top'] + (lf['foot'] - lf['top']) * t
            spin = 2 * np.pi * lf['spins'] * t + lf['sph']
            L = lf['size']
            wdt = L * (0.15 + 0.4 * abs(np.cos(spin)))
            ang = lf['tilt'] + 0.5 * np.sin(spin)
            # screen space: 1 texel across = 1 pixel, 2 texel rows = 1 line
            ys = np.arange(int(cy - 2 * L - 3), int(cy + 2 * L + 4))
            xs = np.arange(int(cx - L - 3), int(cx + L + 4))
            ys = ys[(ys >= self.y0) & (ys < self.y1)]
            if not len(ys):
                continue
            Y, X = np.meshgrid(ys, xs, indexing='ij')
            dx, dy = X + 0.5 - cx, (Y + 0.5 - cy) / 2
            u = dx * np.cos(ang) + dy * np.sin(ang)
            v = -dx * np.sin(ang) + dy * np.cos(ang)
            r = np.sqrt((u / L) ** 2 + (v / max(wdt, 0.3)) ** 2)
            al = np.clip((1.15 - r) / 0.5, 0, 1) * a
            shade = lf['colour'] * (0.8 + 0.25 * np.cos(spin))
            Xw = X % W
            img[Y, Xw] = img[Y, Xw] * (1 - al[..., None]) + shade * al[..., None]
        if self.eyes:
            self._eyes(img, k)
        self.cache2 = {k: img}
        return img

    def frames(self, spec):
        """As Meadow.frames(), the eyes' own cells (outside the rows) too."""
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
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    spec = dict({'rows': [1, 4]}, **(json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}))
    m = Forest(None, pic, spec)
    ims = [Image.fromarray(m.picture(k)[m.y0:m.y1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * 2, (m.y1 - m.y0) * 2), Image.NEAREST) for k in range(m.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    Image.fromarray((np.clip(m.fol.leaf, 0, 1)[m.y0:m.y1] * 255).astype(np.uint8)).save(sys.argv[2].replace('.gif', '_mask.png'))
    ims[10].save(sys.argv[2].replace('.gif', '_f10.png'))
