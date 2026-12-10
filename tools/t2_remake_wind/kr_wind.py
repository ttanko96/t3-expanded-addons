"""Test (2026-12-07): the Korean temple's wind ("meadow" as hills_wind.py's,
with "bell"): the clouds drifting a little, the leaves in the wind
(hills_wind.Meadow), and the bronze bell in the pavilion swinging gently
on its hanger.
"bell": {"box": [x0, x1, y0, y1] (frame texels between the pavilion's
columns: the bell drawn only inside, behind the front columns), "pivot":
[x, y] (the hanger's top), "centre" x, "profile" [[y, half width], ...]
and "hanger" [x0, x1, y0, y1] (the outline by hand), "fill" [[x0, x1],
[x0, x1]] (the background strips either side), "angle" (degrees at most,
either way), "swings" (whole swings a loop: seamless)}.
The bell's place is filled first, row by row, from the background strips
either side of it (the wall, its coping, the shrubs: all level bands), then the
bell drawn turned about the pivot (2 texel rows = 1 screen line: the turn
is done in screen space, so it swings round, not squashed).
    python kr_wind.py <frame texel png> <gif> x0 x1 '<json>'   (preview)"""
import numpy as np
from hills_wind import Meadow

LUMA = np.array([0.3, 0.59, 0.11])
SS = 4          # supersampling of the turned bell


class Temple(Meadow):
    def __init__(self, gen, pic, spec):
        super().__init__(gen, pic, spec)
        self.bell = spec.get('bell')
        if not self.bell:
            return
        b = self.bell
        x0, x1, y0, y1 = b['box']
        p = self.pic[y0:y1, x0:x1].astype(np.float32)
        # the bell's outline drawn by hand ("profile": [[y, half width], ...]
        # round "centre" x, interpolated, soft at its edge; "hanger": [x0, x1,
        # y0, y1]): the picture's bell too small and busy to find by colour
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        ys, hw = zip(*b['profile'])
        half = np.interp(yy[:, 0] + 0.5, ys, hw, left=-1, right=-1)[:, None]
        cov = np.clip(half - np.abs(xx + 0.5 - b['centre']) + 0.5, 0, 1)
        hx0, hx1, hy0, hy1 = b['hanger']
        cov = np.maximum(cov, ((xx >= hx0) & (xx < hx1) & (yy >= hy0) & (yy < hy1)).astype(np.float32))
        self.bmask = cov
        self.bgrow = cov > 0
        self.bgrow[:, 1:] |= cov[:, :-1] > 0
        self.bgrow[:, :-1] |= cov[:, 1:] > 0
        self.bpix = p
        # "fill": [[x0, x1], [x0, x1]]: the background between the columns
        # and the bell (the wall's level bands), each row's mean
        (a0, a1), (c0, c1) = b['fill']
        self.left = self.pic[y0:y1, a0:a1].mean(1)
        self.right = self.pic[y0:y1, c0:c1].mean(1)

    def _fill(self, win):
        """The bell's place: each row from the background beyond the columns."""
        out = win.copy()
        h, w = self.bgrow.shape
        t = (np.arange(w) + 0.5) / w
        bg = self.left[:, None] * (1 - t[None, :, None]) + self.right[:, None] * t[None, :, None]
        out[self.bgrow] = bg[self.bgrow]
        return out

    def picture(self, k):
        img = super().picture(k)
        if not self.bell:
            return img
        b = self.bell
        x0, x1, y0, y1 = b['box']
        px, py = b['pivot']
        img = img.copy()
        win = self._fill(img[y0:y1, x0:x1].astype(np.float32))
        a = np.radians(b.get('angle', 4)) * np.sin(2 * np.pi * b.get('swings', 3) * k / self.N)
        ca, sa = np.cos(a), np.sin(a)
        h, w = win.shape[:2]
        # each (supersampled) texel back to the still bell, in screen space
        # (y halved: 2 texel rows a screen line)
        ys, xs = np.mgrid[0:h * SS, 0:w * SS].astype(np.float32)
        X = x0 + (xs + 0.5) / SS - px
        Y = (y0 + (ys + 0.5) / SS - py) / 2
        sx = ca * X + sa * Y + px - x0 - 0.5
        sy = (-sa * X + ca * Y) * 2 + py - y0 - 0.5
        i0 = np.clip(np.floor(sx).astype(int), 0, w - 2)
        j0 = np.clip(np.floor(sy).astype(int), 0, h - 2)
        fx = np.clip(sx - i0, 0, 1)[..., None]
        fy = np.clip(sy - j0, 0, 1)[..., None]
        inside = ((sx >= -0.5) & (sx <= w - 0.5) & (sy >= -0.5) & (sy <= h - 0.5)).astype(np.float32)

        def sample(arr):
            arr = arr if arr.ndim == 3 else arr[..., None]
            v = (arr[j0, i0] * (1 - fx) * (1 - fy) + arr[j0, i0 + 1] * fx * (1 - fy)
                 + arr[j0 + 1, i0] * (1 - fx) * fy + arr[j0 + 1, i0 + 1] * fx * fy)
            return v

        al = sample(self.bmask)[..., 0] * inside
        col = sample(self.bpix * self.bmask[..., None]) / np.maximum(sample(self.bmask), 1e-3)
        al = al.reshape(h, SS, w, SS).mean((1, 3))[..., None]
        col = col.reshape(h, SS, w, SS, 3).mean((1, 3))
        win = win * (1 - al) + col * al
        img[y0:y1, x0:x1] = np.clip(win, 0, 255)
        self.cache = {k: img}
        return img


if __name__ == '__main__':
    import json
    import sys
    from PIL import Image
    pic = np.asarray(Image.open(sys.argv[1]).convert('RGB'), np.float32)
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    spec = json.loads(sys.argv[5])
    m = Temple(None, pic, spec)
    ims = [Image.fromarray(m.picture(k)[m.y0:m.y1, x0:x1].clip(0, 255).astype(np.uint8))
           .resize(((x1 - x0) * 2, (m.y1 - m.y0)), Image.LANCZOS) for k in range(m.N)]
    ims[0].save(sys.argv[2], save_all=True, append_images=ims[1:], duration=133, loop=0)
    Image.fromarray((np.clip(m.amount * 4 + m.fol.leaf + m.fol.grass + m.fol.crown, 0, 1)[m.y0:m.y1] * 255)
                    .astype(np.uint8)).save(sys.argv[2].replace('.gif', '_mask.png'))
