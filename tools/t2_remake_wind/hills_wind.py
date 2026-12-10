"""Test (2026-12-06): the Hills' wind ("meadow" {"rows": [r0, r1], "frames",
"period", ...}): every cell of those rows its own animation in one shared
loop (as aki_wind.py's), two motions on one picture:
- the clouds drift a little (cam_wind.py's: two copies of the sky a loop's
  length apart fading in and out, seamless; "drift" texels a loop at most,
  never more than the distance to the land, fading toward the rows' top
  "fade_top" and toward the horizon "fade_foot" from "horizon"). The land
  stands: in each column everything from its skyline down (the first
  texel under "skyline_from" that is not sky: green, warm, or darker than
  "sky_lum"), so the far blue hills, the oak and the bluff too;
- then the leaves and the grass in the wind (gw_wind.py's Foliage on the
  drifted picture: "from", "near", "grass", "crowns", "still", ...); the
  meadow from "grass" down all moves, its flowers too (yellow and white),
  except in the "still" boxes (the bluff's rock).
Used by test_360.py ("meadow"): MEADOW = Meadow(gen, pic, cfg['meadow'])
on the first call, then MEADOW.frames(spec) per cell.
    python hills_wind.py <frame texel png> <gif> x0 x1 ['{spec json}']   (preview)"""
import numpy as np
from gw_wind import Foliage

LUMA = np.array([0.3, 0.59, 0.11])


class Meadow:
    def __init__(self, gen, pic, spec):
        self.gen, self.spec = gen, spec
        pic = pic.astype(np.float32)
        self.pic = pic
        self.r0, self.r1 = spec['rows']
        self.N, self.D = spec.get('frames', 48), spec.get('drift', 4)
        H, W = pic.shape[:2]
        self.H, self.W = H, W
        y0, y1 = 64 * self.r0, 64 * self.r1 + 64
        self.y0, self.y1 = y0, y1
        r, g, b = pic[..., 0], pic[..., 1], pic[..., 2]
        lum = pic @ LUMA
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        sky_from = spec.get('skyline_from', 320)
        if spec.get('solid_blue') is not None:
            # Kyoto at sunset: the sky orange (warm, so not the Hills' test):
            # the land bluer than "solid_blue" or darker than "sky_lum", three
            # texels down at least (not a cloud's dark edge)
            solid = ((b > spec['solid_blue']) | (lum < spec.get('sky_lum', 8))) & (yy >= sky_from)
            solid[:-2] &= solid[1:-1] & solid[2:]
        elif spec.get('sky_b') is not None:
            # the Korean temple: the sky deep blue (blue 238+), the far ridges
            # bluish green too: the land is what is less blue than "sky_b"
            solid = (b < spec['sky_b']) & (yy >= sky_from)
        else:
            solid = ((g > b + 8) | (r > b + 8) | (lum < spec.get('sky_lum', 150))) & (yy >= sky_from)
        solid &= np.roll(solid, 1, 1) | np.roll(solid, -1, 1)          # no lone texels
        top = np.where(solid.any(0), solid.argmax(0), H)
        land = yy >= top[None, :]
        # "land" [[x0, x1, y0, y1], ...]: boxes standing still too (Kyoto: the
        # pagoda, the temple, the gate and the pine above the skyline, the sun)
        for x0, x1, a0, a1 in spec.get('land', []):
            land |= (xx >= x0) & (xx < x1) & (yy >= a0) & (yy < a1)
        for _ in range(spec.get('margin', 2)):
            land[1:] |= land[:-1].copy()
            land |= np.roll(land, 1, 1) | np.roll(land, -1, 1)
        dist = np.where(land, 0.0, float(self.D))
        cur = land.copy()
        for k in range(1, self.D):          # the distance to the land (round the picture)
            nxt = cur.copy()
            nxt[1:] |= cur[:-1]; nxt[:-1] |= cur[1:]
            nxt |= np.roll(cur, 1, 1) | np.roll(cur, -1, 1)
            dist[nxt & ~cur] = k
            cur = nxt
        hz = spec.get('horizon', 374)
        taper = np.clip((yy - y0) / spec.get('fade_top', 12), 0, 1) * \
            np.clip((hz - yy) / spec.get('fade_foot', 60), 0, 1) ** 0.8
        self.amount = (dist / max(1, self.D) * taper).astype(np.float32)
        self.amount[:y0] = 0
        self.xx, self.yy = xx, yy
        # the leaves and the grass: gw_wind's maps on the still picture
        fol = dict(spec, rows=[self.r0, self.r1])
        self.fol = Foliage(gen, pic, fol)
        y_grass = spec.get('grass', 392)
        grow = np.clip((yy - y_grass + 2) / max(1, H - y_grass), 0, 1)
        grass = (yy >= y_grass).astype(np.float32)
        for x0, x1, a0, a1 in spec.get('still', []):
            grass[(xx >= x0) & (xx < x1) & (yy >= a0) & (yy < a1)] = 0
        self.fol.grass = grass * (0.35 + 0.65 * grow)
        self.cache = {}

    def _shift(self, img, dx):
        sx = (self.xx - dx) % self.W
        i0 = np.floor(sx).astype(int) % self.W
        fx = (sx - np.floor(sx))[..., None]
        rows = self.yy.astype(int)
        return img[rows, i0] * (1 - fx) + img[rows, (i0 + 1) % self.W] * fx

    def picture(self, k):
        """The whole frame picture at frame k of the loop."""
        if k in self.cache:
            return self.cache[k]
        spec, phase = self.spec, k / self.N
        sh = spec.get('sharp', 1)
        wa = np.clip((1 - abs(2 * phase - 1)) * sh - (sh - 1) / 2, 0, 1)
        wa = wa * wa * (3 - 2 * wa)
        out = 0
        for off, wt in ((phase, wa), ((phase + 0.5) % 1, 1 - wa)):
            if wt > 0:
                out = out + wt * self._shift(self.pic, self.D * off * self.amount)
        self.fol.pic = out.astype(np.float32)
        self.fol.cache = {}
        img = np.array(self.pic)
        img[self.y0:self.y1] = self.fol.frame(k, self.y0, self.y1)
        self.cache = {k: img}          # one at a time (the cells ask in frame order per cell)
        return img

    def frames(self, spec):
        """As weave_frames() returns: the cell, its colours, its frames."""
        row, col = spec['cell']
        if not hasattr(self, 'strips'):
            # all frames once: each frame's rows kept (the cells of every column)
            self.strips = [self.picture(k)[self.y0:self.y1].astype(np.float32) for k in range(self.N)]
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
    spec = dict({'rows': [3, 7]}, **(json.loads(sys.argv[5]) if len(sys.argv) > 5 else {}))
    m = Meadow(None, pic, spec)
    ims = [Image.fromarray(m.picture(k)[m.y0:m.y1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * 2, (m.y1 - m.y0) * 2), Image.NEAREST) for k in range(m.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    Image.fromarray((np.clip(m.amount * 4 + m.fol.leaf + m.fol.grass + m.fol.crown, 0, 1)[m.y0:m.y1] * 255)
                    .astype(np.uint8)).save(sys.argv[2].replace('.gif', '_mask.png'))
