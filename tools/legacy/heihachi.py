"""Heihachi's Legacy costumes, on his TTT1 models (the user's request, 2026-11-30,
docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, TEKKEN 2 HAKAMA: Heihachi as Tekken 2 drew him, painted on his TTT1 model of
Tekken 3's hakama (P3, the cabinet's RP; the user's choice). No outside art: his own
tiles repainted texel by texel, their shading kept (the sample's
tools/heihachi_t2_skin_pack.py, there on the PS1 costume):
- the sash white;
- the hakama plain dark maroon, its woven pattern (and its front's silver plate)
  blurred away, its waist band maroon, its legs' lining a darker maroon;
- the leather wristbands and the palms grey bandage wraps (the fingers and the backs of
  the hands bare);
- his hair black, his brows and moustache black: young.
The skin, the geta and the model stay; the model's other files (.3dm, .relocs, .face,
.acc) are P3's.
"""
from __future__ import annotations
import struct
from pathlib import Path
import numpy as np

from . import paint as P, tim as T

NAME = 'Heihachi'
P3 = 'Heihachi-Native-TTT1-arcade-P3'
# P3's tiles as the Expanded's converter lays them (VRAM place, words, rows): what the
# tile numbers below mean; another layout is not painted.
P3_LAYOUT = [(0, 0, 16, 64), (0, 64, 16, 64), (16, 0, 16, 64), (16, 64, 16, 64), (32, 0, 16, 64), (64, 0, 12, 48),
             (72, 96, 8, 32), (56, 0, 8, 48), (80, 48, 8, 32), (110, 24, 16, 32), (96, 32, 6, 24), (80, 112, 4, 16),
             (96, 56, 6, 24), (32, 64, 16, 64), (96, 80, 6, 24), (48, 0, 8, 64), (48, 64, 8, 64), (56, 48, 8, 48),
             (64, 48, 8, 48), (80, 80, 8, 32), (84, 0, 8, 32), (84, 32, 4, 16), (96, 104, 6, 24), (92, 0, 4, 32),
             (96, 0, 4, 32), (72, 48, 8, 48), (88, 32, 8, 32), (84, 112, 4, 16), (100, 0, 6, 24), (88, 64, 8, 32),
             (104, 24, 6, 24), (104, 48, 6, 24), (104, 72, 6, 24), (104, 96, 6, 24), (76, 0, 8, 48), (88, 96, 8, 32),
             (108, 0, 6, 24)]
FACES = (0, 1, 2, 3, 4, 13)            # the face's expressions (8-bit, one palette with the side of the head)
HAIR = (5, 9, 10, 23)                  # the hair's wings, the side of the head, the back
SASH = (7, 8)                          # the waist's sash and its front fold (rows 3, 4)
LINING = 21                            # the hakama's legs' lining (rows 22, 23)
HAKAMA = (19, 20, 25, 34, 35)          # the patterned hakama (one palette)
FRONT = 6                              # the hakama's front (its silver plate goes)
WAIST = 11                             # the hakama's waist band
WRAPS = (33, 31)                       # the wristband (forearm), the palm (hand rows 14, 18)
WHITE, MAROON, LINED, WRAP = (236, 232, 220), (56, 13, 46), (38, 8, 30), (176, 176, 180)


def tekken2_hakama_tiles(data: bytes) -> dict[int, np.ndarray]:
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P3_LAYOUT:
        raise ValueError(f'{P3}.tim: not the layout this recipe knows (another TTT1 import?)')
    new = {}
    for t in tiles:
        k, img = t.index, T.decode(data, t)
        if k in FACES:
            new[k] = P.black_brows(img)
        elif k in HAIR:
            new[k] = P.young(img)
        elif k in SASH:
            new[k] = P.shaded(img, WHITE, P.blurred(img, 1.0), .9)
        elif k in HAKAMA or k == FRONT:
            new[k] = P.shaded(img, MAROON, P.blurred(img, 1.8), 1.6)
        elif k == LINING:
            new[k] = P.shaded(img, LINED, P.blurred(img, 1.0), 1.0)
        elif k == WAIST:
            new[k] = P.shaded(img, MAROON, P.blurred(img, .6), 1.2)
        elif k in WRAPS:
            new[k] = P.wraps(img, WRAP)
    return new


def tekken2_hakama(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder."""
    from . import smooth as SM
    data = bytearray((ttt1 / f'{P3}.tim').read_bytes())
    T.encode(data, T.parse(bytes(data)), tekken2_hakama_tiles(bytes(data)))
    P.over_stock('Heihachi-Legacy-1', ttt1)
    files = {'tim': P.painted('Heihachi-Legacy-1', bytes(data))}      # the user's paint (2026-12-12, the TMST Editor)
    for ext in ('3dm', 'relocs', 'face', 'acc'):
        f = ttt1 / f'{P3}.{ext}'
        if f.is_file():
            files[ext] = f.read_bytes()
    poses = ttt1 / 'Heihachi-TTT1-idle.poses'                      # Gouraud (the user's, 2026-12-12: the editor's Smooth)
    if not poses.is_file(): raise OSError(f'no {poses.name}')
    files['3dm'], files['relocs'] = SM.gouraud(files['3dm'], files['tim'], poses.read_bytes())
    return files


# --- LEGACY 2, BLACK DOGI: Paul's TTT1 black gi (P1) under Heihachi's head (P3), his
# skeleton (the sample's tools/heihachi_dogi.py, there on the PS1 models; the user's
# choices: Heihachi's P3 head, no red mark on the gi, the feet's bandages kept). The model:
# tools/legacy/graft.py. His arms are Paul's own, whole (the sample's recipe; the user's
# request, 2026-12-12: P3's arms, first the forearms, then whole, never sat well), painted
# as the sample's tools/heihachi_dogi_paint.py: the gloves off (their leather the skin's
# colour, its own light and dark kept), a bandage from below the elbow to the wrist and the
# hand's root, of Paul's worn foot bandage (the user's choice: it may hide the gloves' shape).
# The paint on Paul's tiles: his skin in Heihachi's tone, the red kanji off the gi (the belt
# stays red), the tiger of Heihachi's Tekken 2 gi on the back (tools/legacy/tekken2.py;
# without the Tekken 2 disc none, logged).
PAUL_P1 = 'Paul-Native-TTT1-arcade-P1'
HEAD_JOIN, BODY_JOIN = (12, 16), (11, 12, 15, 16)   # the skin either side of the joins: his upper arms (his neck alike in
                                         # tone, its row the face too: yellower), Paul's skin (shoulders, upper arms)
SKIN_KEEP = .2                           # of Paul's own skin colour's variation (more: his arms yellower)
TATTOO = 7                               # Paul's scorpion (upper arm; the shoulders' rows may draw some of it)
GI_MARKED = (9, 12, 28)                  # the gi's tiles with the red kanji (front, back)
# the tiger painted on the gi's back: the texels the shoulders' rows draw there (each its half,
# split at the spine: they turn with the arms, the paint with them), placed on the idle's first
# frame in the chest's frame (x up, z across, -y the back); the trousers' few texels of those
# tiles (row 3) left as they are
TIGER_TILES, TIGER_ROWS, TIGER_KEEP = (9, 28), (11, 15), (3,)
TIGER_SIZE = 220                         # its box's side on the back (chest frame units), in the back's middle
TIGER_BACK = -1                          # the chest frame's back: -y (measured: +y its front)
TIGER_WEIGHT = 6                         # its texels' weight in the tile's palette (16 colours with the gi's)
BELT_WEIGHT = 4                          # and the belt's (the tiles' bottom rows) and the skin's on them
IDLE = 'Heihachi-TTT1-idle.poses'          # the pose the tiger is placed on
BELT = 29                                # the belt's own tile
SHIN_CLOTH = 27                          # Paul's worn shin bandage (the arms' bandage in it; the user's choice)
CLOTH_LENGTH = 173                       # bone units its tile's height takes on the shin (measured: 5.4 a texel row)
GLOVES = (4, 5)                          # Paul's gloves: the fingers with the strap, the back (black leather)
ARM_SKIN = (6, 8)                        # the arms' skin (upper arm, forearm; the hand's row draws the wrist from them)
FOREARMS = ((13, 14), (17, 18))          # (forearm, hand) rows, right and left
FOREARM_WRAP = 40                        # the bandage from this far below the elbow (the forearm 229 long, the sample's 40)
HAND_WRAP = 60                           # to this far past the wrist: a quarter of the hand (258 long; the sample's
                                         # 25, the user's: over the back's patchy middle, the fingers bare)
PALM, BACK = GLOVES                      # the palm with its fingers (the user: "its palm is good") and the back
                                         # (black leather): the palm's fingers drawn on the back (the user's
                                         # request, 2026-12-12: where the fingers run, as if bare)
FINGERS_FROM = (.40, .50)                # along the hand (0..1): the palm's creases and strap before, its fingers
                                         # after; the back's middle smooth skin there (the user: "patchy dark"),
                                         # blended across


def hand_points(m: bytes, tiles, i: int, row: int):
    """Tile i's texels the hand's row draws, and their places at rest along the hand (x) and
    across it (z), each scaled to the tile's own box (0..1)."""
    from . import surface as S
    p = S.texel_points(m, tiles, tiles[i], (row,))
    ys, xs = np.nonzero(p[..., 3] > 0)
    q = p[ys, xs][:, [0, 2]]
    lo, hi = q.min(0), q.max(0)
    return (ys, xs), (q - lo) / np.maximum(hi - lo, 1e-6)


def fingers_on_back(body: bytes, body_tim: bytes, palm: np.ndarray, back: np.ndarray) -> np.ndarray:
    """The glove's back drawn as the palm (its fingers, their lines): each texel the palm's texel
    at the nearest place along and across the hand (the right hand's row; the left mirrors it)."""
    bt = T.parse(body_tim)
    (py, px), src = hand_points(body, bt, PALM, FOREARMS[0][1])
    (by, bx), dst = hand_points(body, bt, BACK, FOREARMS[0][1])
    near = ((dst[:, None, :] - src[None]) ** 2).sum(-1).argmin(1)
    from PIL import Image, ImageFilter
    skin = P.solid(palm) & P.skin_mask(palm)
    mid = np.median(palm[skin][:, :3], 0)
    soft = np.asarray(Image.fromarray(palm).filter(ImageFilter.GaussianBlur(3))).astype(float)[..., :3]
    smooth = (soft + mid) / 2                            # the back of the hand: the palm's light, no creases
    a, b = FINGERS_FROM
    w = np.clip((dst[:, 0] - a) / (b - a), 0, 1)[:, None]   # 0: the back's middle, 1: the fingers
    out = back.copy()
    out[by, bx, :3] = np.clip(palm[py[near], px[near], :3] * w + smooth[py[near], px[near]] * (1 - w), 0, 255)
    drawn = np.zeros(out.shape[:2], bool)
    drawn[by, bx] = True
    # the texels at the prims' edges no rest point reached (the leather's black showed): from around
    return P.fill(out, P.solid(out) & ~drawn)


def arm_bandage(m: bytes, tiles, i: int):
    """Tile i's texels the bandage wraps (forearm FOREARM_WRAP below the elbow to HAND_WRAP past the
    wrist), with their place along the forearm and round it (radians), from where its forearm's and
    hand's rows draw them at rest (the sample's bone_x)."""
    from . import surface as S
    from .graft import rest
    R = rest(m)
    t = tiles[i]
    mask = np.zeros((t.h, t.w), bool)
    along, around = np.zeros((t.h, t.w)), np.zeros((t.h, t.w))
    for fore, hand in FOREARMS:
        a, b = np.array(R(fore)[1], float), np.array(R(hand)[1], float)
        length = np.linalg.norm(b - a)
        axis = (b - a) / length
        e1 = np.cross(axis, (0, 0, 1.0))
        e1 = e1 / np.linalg.norm(e1) if np.linalg.norm(e1) > 1e-6 else np.array((0, 1.0, 0))
        e2 = np.cross(axis, e1)
        for r in (fore, hand):
            p = S.texel_points(m, tiles, t, (r,))
            on = p[..., 3] > 0
            q = p[..., :3] + np.array(R(r)[1], float) - a
            s = q @ axis
            on &= (s >= FOREARM_WRAP) & (s <= length + HAND_WRAP)
            mask |= on
            along[on] = s[on]
            around[on] = np.arctan2(q @ e2, q @ e1)[on]
    return mask, along, around


def black_dogi(ttt1: Path, t2_disc=None, say=print, young=False) -> dict[str, bytes]:
    from . import graft as GR, tekken2 as K
    rd = lambda n, e: (ttt1 / f'{n}.{e}').read_bytes()
    head, body = rd(P3, '3dm'), rd(PAUL_P1, '3dm')
    head_tim, body_tim = rd(P3, 'tim'), rd(PAUL_P1, 'tim')
    if [t.rect for t in T.parse(head_tim)] != P3_LAYOUT:
        raise ValueError(f'{P3}.tim: not the layout this recipe knows (another TTT1 import?)')
    logo = None
    if t2_disc:
        try: logo = K.tiger(Path(t2_disc))
        except (OSError, ValueError) as error: say(f'Legacy costumes: no tiger ({error})')
    if logo is None:
        say('Legacy costumes: BLACK DOGI without the tiger on its back (no Tekken 2 disc)')
    g = GR.graft_model(head, body, say=say, head_tim=head_tim, arms=(), seated=())
    ht, bt = T.parse(head_tim), T.parse(body_tim)
    # the tone: Paul's skin (his shoulders, the chest's opening) onto Heihachi's where they
    # meet (his upper arms; his neck alike), the whole body moved alike (its own light and
    # dark kept): the joins had shown (Paul's lighter and yellower, the user's report)
    skin_of = lambda px: px[P.skin_mask(px[None])[0]]
    dst = P.lab_stats(skin_of(GR.row_texels(head, head_tim, HEAD_JOIN)))
    src = P.lab_stats(skin_of(GR.row_texels(body, body_tim, BODY_JOIN)))

    def paint_body(i, img):
        if i == TATTOO:                                  # the scorpion: the arm's skin
            dark = P.skin_mask(img) | P.solid(img)
            dark &= P.luma(img) < P.blurred(img, 3) - .08
            img = P.fill(img, dark)
        belt = np.zeros(img.shape[:2], bool)
        if i in GI_MARKED or i == BELT:
            c = img[..., :3].astype(int)
            red = P.solid(img) & (c[..., 0] > 40) & (c[..., 0] > 1.4 * c[..., 1]) & (c[..., 0] > 1.4 * c[..., 2]) &                 ~P.skin_mask(img)
            # the belt: the tile's bottom rows mostly red (as the converter lays the gi's tiles)
            share = red.mean(1)
            top = len(share)
            while top > 0 and share[top - 1] > .5: top -= 1
            belt[max(0, top - 1):] = True
            if i == BELT: belt[:] = True
            if i in GI_MARKED:
                # the red kanji off, above the belt: every dark reddish texel (the kanji's, L < 46)
                # but the chest opening's skin (its light patch, L >= 46, and its rim)
                from PIL import Image, ImageFilter
                L = P.lab(img[..., :3])
                bare = P.skin_mask(img) & (L[..., 0] >= 46)
                rim = np.asarray(Image.fromarray((bare * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
                kanji = P.solid(img) & (L[..., 1] > 8) & (L[..., 0] < 46) & ~rim & ~belt
                img = P.fill(img, (red | kanji) & ~belt)
        skin = P.skin_mask(img) & ~belt
        if i in GI_MARKED: skin &= P.lab(img[..., :3])[..., 0] >= 25   # no dark reddish left to take for skin
        img = P.transfer(img, skin, src, dst, keep=SKIN_KEEP)
        if i in GLOVES:                                  # the gloves off: the palm bare, its fingers on the back
            img = palm()
            if i == BACK: img = fingers_on_back(body, body_tim, img, T.decode(body_tim, bt[BACK]))
        if i in GLOVES or i in ARM_SKIN:                 # the bandage, below the elbow to the hand's root
            wrap, along, around = arm_bandage(body, bt, i)
            img = P.wrapped(img, wrap, along, around, cloth, CLOTH_LENGTH)
        if logo is not None and i in TIGER_TILES:
            img = tiger_on(img, i, belt)
        return img

    pose, weights = None, {}
    if logo is not None:
        from .pose import frames
        pose = frames(ttt1 / IDLE)[0]

    def back_texels(i):
        from . import surface as S
        pts = S.texel_points(g.first, bt, bt[i], TIGER_ROWS, pose=pose)
        keep = S.texel_points(g.first, bt, bt[i], TIGER_KEEP)[..., 3] > 0
        return pts, (pts[..., 3] > 0) & (pts[..., 1] * TIGER_BACK > 40) & ~keep
    middle = []

    def tiger_on(img, i, belt):
        if not middle:                          # the back's middle: half its height, across at the spine
            p = np.concatenate([q[w] for q, w in map(back_texels, TIGER_TILES)])   # (where the halves meet)
            lo, hi = np.percentile(p[:, 0], 5), np.percentile(p[:, 0], 95)
            left, right = p[p[:, 3] == TIGER_ROWS[0]], p[p[:, 3] == TIGER_ROWS[1]]
            spine = (np.percentile(left[:, 2], 95) + np.percentile(right[:, 2], 5)) / 2
            middle.append(((lo + hi) / 2, 0, spine))
        cx, _, cz = middle[0]
        pts, where = back_texels(i)
        x, z = pts[..., 0], pts[..., 2]
        u = (z - cz) / TIGER_SIZE + .5
        v = (cx - x) / TIGER_SIZE + .5
        luma = P.luma(img)
        mean = luma[where].mean() if where.any() else 1
        light = np.clip(luma / max(mean, 1e-3), .6, 1.4) ** .5        # the cloth's folds over it
        on = where & (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
        lab = P.lab(img[..., :3])
        colour = (lab[..., 0] > 30) | (np.hypot(lab[..., 1], lab[..., 2]) > 15)   # the belt, the skin: not the gi's black
        weights[i] = np.where(on, TIGER_WEIGHT, np.where(colour, BELT_WEIGHT, 1))   # the palette: colours for
                                         # it and them (else the skin took the belt's red)
        return P.stamp(img, where, u, v, logo, light)

    cloth = T.decode(body_tim, bt[SHIN_CLOTH])

    def palm():                                          # Paul's palm in Heihachi's tone, its strap skin
        img = T.decode(body_tim, bt[PALM])
        img = P.transfer(img, P.skin_mask(img), src, dst, keep=SKIN_KEEP)
        from PIL import Image, ImageFilter
        strap = P.solid(img) & ~P.skin_mask(img)         # with its dark edges (filled from them: a brown band)
        strap = np.asarray(Image.fromarray((strap * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))) > 0
        return P.fill(img, strap)

    def paint_head(i, img):
        if young and i in FACES: return P.black_brows(img)
        if young and i in HAIR: return P.young(img)
        return img

    tim, face = GR.graft_textures(g, head, head_tim, body, body_tim, FACES[:-1], rd(P3, 'face'),
                                  paint_body=paint_body, paint_head=paint_head, weights=weights)
    model, relocs = g.build()
    GR.check_body(g.first, model, [r for r in range(1, 19) if r not in g.arms])
    faults = GR.engine_faults(model)
    if faults: raise ValueError(f"BLACK DOGI breaks the engine's rules (stray triangles): {faults[:4]}")
    acc = bytearray(rd(P3, 'acc'))
    struct.pack_into('<H', acc, 8 + 2 * 28, 0xffff)      # bone 20: the hakama's flap, gone
    costume = f'Heihachi-Legacy-{3 if young else 2}'
    P.over_stock(costume, ttt1)
    change = P.layers(costume, 'model').get('model')
    if change is not None:                               # the user's model fixes (2026-12-18, the TMST Editor: the neck
        from . import pack, yoshimitsu as Y              # join), the difference from this recipe's model
        model = pack.patched(model, pack.from_layer(change))
        relocs = Y.relocs(model)
    tim = P.painted(costume, tim)                        # the user's paint (2026-12-12; 2026-12-18 the fists; the TMST Editor)
    return {'3dm': model, 'relocs': relocs, 'tim': tim, 'face': face, 'acc': bytes(acc)}


def young_dogi(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """YOUNG DOGI: the BLACK DOGI, his hair, brows and moustache black."""
    return black_dogi(ttt1, t2_disc, say, young=True)


# (costume number, its recipe, what it is made of)
COSTUMES = [(1, tekken2_hakama, 'TEKKEN 2 HAKAMA'), (2, black_dogi, 'BLACK DOGI'), (3, young_dogi, 'YOUNG DOGI')]
