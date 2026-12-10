"""Test (2026-12-08): Morning Fields' wind (the Hills' "meadow", hills_wind.py)
and the farmhouse's chimney smoking ("chimney" {"at": [x, y] texels, the
chimney's top, "height", "colour", "alpha", "lean", ...}): the user's "meg a
ház kéménye füstöljön". The picture has no smoke of its own: a wisp drawn
each frame over the wind's picture (pg_wind.py's incense smoke): its line
snaking, the snake and the puffs along it moving up, wider and fainter
higher up, leaning with the wind ("lean" texels across a texel up, the way
the clouds drift), the loop one round.

Used by test_360.py ("meadow" with "chimney"): Farm(gen, pic, cfg['meadow']).
    python mf_wind.py <frame texel png> <gif> x0 x1 y0 y1 ['{spec json}']   (preview)"""
import numpy as np
from hills_wind import Meadow


class Farm(Meadow):
    def __init__(self, gen, pic, spec):
        super().__init__(gen, pic, spec)
        sm = spec['chimney']
        self.sm = sm
        sx, sy = sm['at']
        hgt = sm.get('height', 40)
        reach = sm.get('reach', 12) + int(abs(sm.get('lean', 0.3)) * hgt)
        self.sbox = (max(self.y0, sy - hgt - 2), sy + 1, sx - reach, sx + reach + 1)
        self.colour = np.array(sm.get('colour', [226, 228, 232]), np.float32)

    def alpha(self, k):
        sm = self.sm
        sx, sy = sm['at']
        y0, y1, x0, x1 = self.sbox
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        hgt = sm.get('height', 40)
        s = np.clip(sy - yy, 0, None)
        u = s / hgt
        t = 2 * np.pi * k / self.N
        lam, P = sm.get('wave', 22), sm.get('puff', 12)
        cx = sx + sm.get('lean', 0.3) * s ** 1.15 / hgt ** 0.15 + sm.get('swing', 2.5) * u ** 1.1 * (
            np.sin(2 * np.pi * s / lam - t * sm.get('turns', 2))
            + 0.35 * np.sin(2 * np.pi * s / (lam * 0.55) - t * 3 + 1.3))
        w = sm.get('thin', 0.8) + sm.get('spread', 3.0) * u ** 1.2
        dens = np.clip(1 - u, 0, 1) ** sm.get('fade', 1.2)
        puffs = 0.6 + 0.4 * np.sin(2 * np.pi * s / P - t * sm.get('rise', 4))
        a = sm.get('alpha', 0.55) * dens * puffs * np.exp(-(xx - cx) ** 2 / (2 * w ** 2))
        a[(s <= 0) | (u >= 1)] = 0
        return a[..., None]

    def picture(self, k):
        if getattr(self, '_smoked', None) == k:
            return self.cache[k]
        img = super().picture(k)
        y0, y1, x0, x1 = self.sbox
        a = self.alpha(k)
        img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + self.colour * a
        self._smoked = k
        return img


if __name__ == '__main__':
    import json
    import sys
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1, y0, y1 = map(int, sys.argv[3:7])
    spec = json.loads(sys.argv[7])
    m = Farm(None, pic, spec)
    ims = [Image.fromarray(m.picture(k)[y0:y1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * 4, (y1 - y0) * 4), Image.NEAREST) for k in range(m.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    strip = np.concatenate([np.asarray(im) for im in ims[::8]], axis=1)
    Image.fromarray(strip).save(sys.argv[2].replace('.gif', '_strip.png'))
