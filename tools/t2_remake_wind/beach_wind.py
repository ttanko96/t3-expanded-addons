"""Test (2026-12-07): the Beach's wind ("meadow" as hills_wind.py's, with
"fin"): the clouds drifting a little, the palms' leaves rustling a little
(hills_wind.Meadow), and far out on the lagoon one shark's fin: over the
loop it rises out of the water, glides along "travel" texels and sinks
again (hidden the rest of the loop), a thin foam at its foot and a short
wake behind it.
"fin": {"x": the start (frame texels, its foot's leading point), "y": the
waterline, "height", "width" (texels; 2 texel rows = 1 screen line),
"travel" (texels a loop, + rightward), "show": [from, to] (loop phase
0..1 it is up), "rise" (phase to come up / go down), "colour", "foam"}.
    python beach_wind.py <frame texel png> <gif> x0 x1 '<json>'   (preview)"""
import numpy as np
from hills_wind import Meadow

SS = 4          # supersampling of the fin's outline


def fin_alpha(w, h, height, width, x, y, facing):
    """Coverage (0..1) of a fin on a w x h texel grid: its foot's leading
    point at (x, y) (y the waterline), "height" above it, its foot "width"
    long, facing +1 right / -1 left. A shark's dorsal fin: the leading edge
    a convex curve back to the tip, the trailing edge concave, nearly
    upright."""
    ys, xs = np.mgrid[0:h * SS, 0:w * SS].astype(float)
    px, py = (xs + 0.5) / SS, (ys + 0.5) / SS
    v = (y - py) / max(height, 1e-3)            # 0 the waterline, 1 the tip
    inside = (v >= 0) & (v <= 1)
    v = np.clip(v, 0, 1)
    u = (x - px) * facing                       # 0 the leading point, + backward
    lead = width * 0.92 * v ** 1.1              # slanted back to the tip, a little convex
    trail = width * (1 - 0.05 * v - 0.38 * np.sin(np.pi * v))   # concave, the tip pointing back
    cov = inside & (u >= lead) & (u <= trail)
    return cov.reshape(h, SS, w, SS).mean((1, 3))


class Beach(Meadow):
    def __init__(self, gen, pic, spec):
        super().__init__(gen, pic, spec)
        self.fin = spec.get('fin')

    def picture(self, k):
        img = super().picture(k)
        if not self.fin:
            return img
        f = self.fin
        phase = k / self.N
        s0, s1 = f.get('show', [0.05, 0.85])
        if not s0 <= phase <= s1:
            return img
        img = img.copy()
        q = (phase - s0) / (s1 - s0)
        rise = f.get('rise', 0.12) / (s1 - s0)
        up = np.clip(min(q, 1 - q) / max(rise, 1e-3), 0, 1)
        up = up * up * (3 - 2 * up)
        travel = f.get('travel', 30)
        facing = 1 if travel >= 0 else -1
        x = f['x'] + travel * q
        y, height, width = f['y'], f.get('height', 9), f.get('width', 7)
        # a window round it (its wake behind)
        bx0 = int(np.floor(x - (width + 14) if facing > 0 else x - 4))
        bx1 = int(np.ceil(x + 4 if facing > 0 else x + width + 14))
        by0, by1 = int(np.floor(y - height - 2)), int(np.ceil(y + 3))
        w, h = bx1 - bx0, by1 - by0
        # the fin rising: its tip up "up" of the height, the rest under water
        a = fin_alpha(w, h, height, width, x - bx0, y - by0 + height * (1 - up), facing)
        a[int(round(y - by0)):] = 0             # under the waterline nothing
        colour = np.array(f.get('colour', [44, 52, 62]), float)
        # the fin's top a little lighter (the sun), its foot darker (wet)
        vv = np.clip((y - by0 - (np.arange(h) + 0.5)) / height, 0, 1)[:, None, None]
        shade = colour * (0.8 + 0.5 * vv)
        xs = (np.arange(bx0, bx1)) % self.W
        win = img[by0:by1][:, xs].astype(float)
        win = win * (1 - a[..., None]) + shade * a[..., None]
        # the foam at its foot and the wake behind: lighter water, fading back
        foam = np.array(f.get('foam', [235, 245, 250]), float)
        yy, xx = np.mgrid[0:h, 0:w].astype(float)
        back = (x - bx0 - (xx + 0.5)) * facing                    # + behind its leading point
        wl = y - by0
        band = np.exp(-((yy + 0.5 - wl) / 0.9) ** 2)
        along = np.where(back < -1, 0, np.where(back < width, 1.0, np.exp(-(back - width) / 6)))
        fm = np.clip(band * along * up * f.get('foam_k', 0.75), 0, 1)
        fm *= (1 - a)
        win = win * (1 - fm[..., None]) + foam * fm[..., None]
        img[by0:by1, xs] = np.clip(win, 0, 255)
        self.cache = {k: img}
        return img


if __name__ == '__main__':
    import json
    import sys
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    spec = json.loads(sys.argv[5])
    m = Beach(None, pic, spec)
    ims = [Image.fromarray(m.picture(k)[m.y0:m.y1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * 2, (m.y1 - m.y0)), Image.LANCZOS) for k in range(m.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    Image.fromarray((np.clip(m.amount * 4 + m.fol.leaf + m.fol.grass + m.fol.crown, 0, 1)[m.y0:m.y1] * 255)
                    .astype(np.uint8)).save(sys.argv[2].replace('.gif', '_mask.png'))
