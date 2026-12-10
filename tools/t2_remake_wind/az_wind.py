"""Test (2026-12-07): Arizona's wind ("meadow" with "dust" {...}): the
Hills' Meadow (hills_wind.py: the clouds drifting, everything from the
skyline down standing) and over it a dusty haze drifting low across the
desert: soft warm veils of fine dust (two smooth noise layers, each
wrapping round horizontally and sliding a whole number of its periods a
loop, so the loop is seamless; a still, slower envelope breaks up the
repeat), densest a little above the horizon and fading up into the sky and
down toward the ground.
"dust": {"colour": [r, g, b], "amount" (the densest veil's opacity),
"horizon" (frame texel row of the densest band), "up", "down" (texels of
the fade above and below), "scale" [s1, s2] (texels of each layer's puffs),
"speed" [k1, k2] (periods a loop), "seed"}.
Used by test_360.py ("meadow" with "dust"): Desert(gen, pic, cfg['meadow']).
    python az_wind.py <frame texel png> <gif> x0 x1 ['{spec json}']   (preview)"""
import numpy as np
from hills_wind import Meadow
from gw_wind import smooth_noise


class Desert(Meadow):
    def __init__(self, gen, pic, spec):
        super().__init__(gen, pic, spec)
        d = spec['dust']
        self.dust = d
        rnd = np.random.default_rng(d.get('seed', 5))
        H, W = self.H, self.W
        s1, s2 = d.get('scale', [96, 48])
        # each layer's period: W / n, its puffs about s texels
        self.layers = []
        for s, k in zip((s1, s2), d.get('speed', [1, 2])):
            divs = [n for n in range(1, W + 1) if W % n == 0]
            n = min(divs, key=lambda n: abs(n - W / (s * 4)))     # about 4 puffs a period, W / n whole
            p = W // n
            tile = smooth_noise(H, p, s, rnd)
            self.layers.append((np.tile(tile, (1, n))[:, :W].astype(np.float32), p, k))
        env = smooth_noise(H, W, d.get('envelope', 256), rnd)
        env = np.clip((env - 0.25) / 0.5, 0, 1)
        hz, up, down = d.get('horizon', 216), d.get('up', 60), d.get('down', 30)
        yy = self.yy
        band = np.where(yy < hz, np.clip(1 - (hz - yy) / up, 0, 1), np.clip(1 - (yy - hz) / down, 0, 1))
        band = band * band * (3 - 2 * band)
        self.weight = (band * (0.45 + 0.55 * env) * d.get('amount', 0.3)).astype(np.float32)
        self.colour = np.array(d.get('colour', [226, 178, 128]), np.float32)

    def _veil(self, k):
        t = k / self.N
        v = 0
        for tile, p, kk in self.layers:
            v = v + np.roll(tile, int(round(t * kk * p)), axis=1)      # whole periods a loop: seamless
        v = v / len(self.layers)
        v = np.clip((v - 0.3) / 0.45, 0, 1)
        return v * self.weight

    def picture(self, k):
        if k in self.cache:
            return self.cache[k]
        img = Meadow.picture(self, k).copy()
        a = self._veil(k)[..., None]
        img = img * (1 - a) + self.colour * a
        self.cache = {k: img}
        return img


if __name__ == '__main__':
    import json
    import sys
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    spec = json.loads(sys.argv[5])
    m = Desert(None, pic, spec)
    ims = [Image.fromarray(m.picture(k)[m.y0:m.y1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * 2, (m.y1 - m.y0) * 2), Image.NEAREST) for k in range(m.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    Image.fromarray((np.clip(m.amount * 4 + m.weight * 2, 0, 1)[m.y0:m.y1] * 255)
                    .astype(np.uint8)).save(sys.argv[2].replace('.gif', '_mask.png'))
