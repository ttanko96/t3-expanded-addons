"""Yoshimitsu's Legacy costumes, on his TTT1 model (Yoshimitsu-Native-TTT1-arcade-P1; the user's
request, 2026-12-17, docs/handoffs/handoff_legacy_costumes.md).

LEGACY 1, TEKKEN 2: the user's own costume (2026-12-14 .. 17, the TMST Editor and Codex; the
TMST-Workspace's Yoshimitsu-TTT1-Test2-T2-Head), made again from what the player has:
1. the head and the hat of his Tekken 2 first costume (the player's disc, tools/legacy/tekken2.py) on
   the TTT1 P1's body: his own head off (the collar's prims stay), the Tekken 2 head's two halves on
   rows 22 and 23, its five pictures in the old head's tiles (with_head);
2. the user's modelling over it (the swaying plates at the belt, the sword's guard, the collar (in row 1,
   the chest's first mesh: the engine draws no third one on the chest), the ankles and the wrists, the Gouraud normals, the new UVs): the paint pack's layer "model", the difference between
   step 1's .3dm and the user's, byte for byte (paint.made);
3. the textures: the tiles laid out again (LAYOUT: the shins' and shoes' tile 9 four times the texels,
   a new tile 31, the plates'), the user's paint on 24 of them (the pack's tileNN), the head's and three
   of the TTT1 P1's as they are;
4. .relocs from the model's pointers; .acc: the two plates' springs (ACC).
Without the Tekken 2 disc the costume is left out (its head and the pack come from it).
"""
from __future__ import annotations
import math, struct
from collections import defaultdict
from pathlib import Path
import numpy as np
from PIL import Image

from . import model as G, paint as P, tekken2 as T2, tim as T
import fmt as F                                                  # noqa: E402 (model put it on the path)

NAME = 'Yoshimitsu'
P1 = 'Yoshimitsu-Native-TTT1-arcade-P1'
# P1's tiles as the Expanded's converter lays them (VRAM place, words, rows): what the tile numbers
# below mean; another layout is not painted.
P1_LAYOUT = [(96, 97, 16, 31), (113, 101, 14, 27), (32, 0, 12, 64), (96, 48, 16, 31), (120, 1, 8, 31), (32, 65, 12, 63),
             (92, 0, 8, 31), (80, 112, 8, 16), (0, 1, 8, 63), (44, 0, 12, 64), (44, 64, 8, 64), (0, 64, 16, 64),
             (104, 0, 16, 48), (8, 0, 8, 48), (52, 65, 8, 63), (84, 0, 8, 32), (16, 1, 16, 63), (56, 1, 8, 63),
             (64, 1, 8, 63), (16, 65, 15, 63), (75, 63, 8, 29), (88, 48, 8, 16), (60, 65, 4, 31), (88, 113, 8, 15),
             (60, 98, 4, 30), (75, 32, 8, 31), (72, 0, 12, 32), (120, 32, 8, 31), (112, 48, 8, 31), (64, 113, 16, 11),
             (72, 53, 3, 11)]
# The costume's: the same tiles elsewhere, tile 9 larger, tile 31 new.
LAYOUT = [(40, 48, 16, 31), (76, 63, 14, 27), (64, 0, 12, 64), (40, 79, 16, 31), (107, 32, 8, 31), (64, 64, 12, 63),
          (107, 63, 8, 31), (99, 112, 8, 16), (56, 0, 8, 63), (0, 0, 24, 128), (99, 0, 8, 64), (24, 0, 16, 64),
          (40, 0, 16, 48), (99, 64, 8, 48), (56, 63, 8, 63), (107, 0, 8, 32), (24, 64, 16, 63), (91, 0, 8, 63),
          (91, 63, 8, 63), (76, 0, 15, 63), (115, 0, 8, 29), (115, 29, 8, 16), (123, 0, 4, 31), (115, 107, 8, 15),
          (123, 31, 4, 30), (107, 94, 8, 31), (76, 90, 12, 32), (115, 45, 8, 31), (115, 76, 8, 31), (40, 110, 16, 11),
          (123, 61, 3, 11), (123, 72, 5, 52)]
NEW_TILES = {31: (4, (192, 0))}                      # bits a texel, the palette's VRAM place
PAINTED = frozenset(range(32)) - {7, 8, 10, 15, 20, 21, 22, 29}   # the user's, every texel (the rest: the T2 head's, P1's)

# The Tekken 2 head's pictures: its page (T2.yoshimitsu_head) -> P1's tile it goes in (the old head's),
# the part of the page it draws (x0, y0, x1, y1).
HEAD_TILES = {0: (20, (192, 96, 224, 128)), 1: (8, (224, 96, 256, 128)), 2: (7, (32, 96, 48, 112)),
              3: (15, (0, 0, 32, 32)), 11: (10, (64, 0, 128, 64))}
COLLAR_ROWS, COLLAR_MATERIALS = (19, 20, 21), (198, 202, 203, 206)   # the TTT1 head's rows: these prims stay
HEAD_ROWS = ((22, (2, 11)), (23, (0, 1, 3)))         # row: the pages of its half of the head
HEAD_PART = 17                                       # the part they hang on (the TTT1 head's)
HEAD_SCALE, HEAD_AT = 1.04, (9, 0, -9)
CREASE, SAME_NORMAL, MAX_NORMALS = .42, .994, 126

# .acc (ACC1, tools/ttt1/accessories.py): per bone 18..21 its number and twelve words; 0xffff: none. The
# plates hang from the hips on rows 23 and 24 (bones 20, 21).
SPRING = (0x20, 3, 0x97, 0x19, 0xd2, 0, 0, 0, 0, 0, 0, 0)
ACC = ((0xffff, ()), (0xffff, ()), (20, SPRING), (21, SPRING))


# --- the Tekken 2 head on the TTT1 body

def _unit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return tuple(a / max(n, 1e-10) for a in v)


def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _normal(a, b, c):
    u, v = [q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, c)]
    return _unit((u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]))


def _vectors(vs, normals=False) -> bytes:
    return struct.pack('<4I', 4 if normals else 2, 0, 0, len(vs)) + b''.join(struct.pack('<4h', *v, 0) for v in vs) \
        + bytes(8 if normals else 24)


def _place(v) -> tuple:
    """A Tekken 2 head vertex (its bone's frame) in the TTT1 head's."""
    x, y, z = -v[2], -v[0], -v[1]                    # the T-pose's frame
    return tuple(round(a * HEAD_SCALE + b) for a, b in zip((z, x, y), HEAD_AT))


def _uv(tiles, page: int, u: int, v: int) -> tuple[int, int]:
    """(material, packed UV) of a head page's texel in the P1 tile the page goes in."""
    index, (x0, y0, x1, y1) = HEAD_TILES[page]
    t = tiles[index]
    if not (x0 <= u < x1 and y0 <= v < y1): raise ValueError(f'the Tekken 2 head: page {page} drawn at {u}, {v}')
    x, y = t.image_xy
    ox, oy = x % 64 * 4, y + 128 * (x >= 64)
    return t.clut_xy[1] << 6 | t.clut_xy[0] >> 4, \
        ox + round((u - x0) * (t.w - 1) / (x1 - x0 - 1)) | (oy + round((v - y0) * (t.h - 1) / (y1 - y0 - 1))) << 8


def _mesh(tris, tiles) -> tuple[bytes, bytes, bytes, bytes]:
    """Triangles [((vertex, u, v) x 3, page)] as a row's blocks: positions, normals, prims b, prims c.
    Plain Python sums, so every machine makes the same bytes (the model's patch starts from them)."""
    ids = list(dict.fromkeys(p for t, _ in tris for p, _, _ in t))
    at = {p: i for i, p in enumerate(ids)}
    faces = [_normal(*(p for p, _, _ in t)) for t, _ in tris]
    around = defaultdict(list)
    for (t, _), n in zip(tris, faces):
        for p, _, _ in t: around[p].append(n)
    normals, uvs, mats, b, c = [], [], [], [], []

    def index(values, v):
        if v not in values: values.append(v)
        return values.index(v)
    for (t, page), n in zip(tris, faces):
        ci, ui = [], []
        for j in (0, 2, 1):
            p, u, v = t[j]
            s = [a * .4 for a in n]
            for a in around[p]:
                if _dot(a, n) > CREASE: s = [x + y for x, y in zip(s, a)]
            q = _unit(s)
            near = [_dot(m, q) for m in normals]
            if not near or (max(near) < SAME_NORMAL and len(normals) < MAX_NORMALS):
                normals.append(q)
                near.append(_dot(q, q))
            ci.append(1 + near.index(max(near)))
            mat, uv = _uv(tiles, page, u, v)
            ui.append(index(uvs, uv))
        i, j, k = (at[p] for p, _, _ in t)
        b.append(struct.pack('<2I', 4 * i + (k << 9) + (j << 16), 4 * ci[0] + (ci[1] << 9) + (ci[2] << 18)))
        c.append(bytes([index(mats, mat), *ui]))
    if len(ids) > 127 or len(uvs) > 255 or len(c) > 255: raise ValueError('the Tekken 2 head: too large for a row')
    uv_at = 2 + 2 * len(mats)
    cs = struct.pack(f'<{1 + len(mats)}H', uv_at, *mats) + struct.pack(f'<{1 + len(uvs)}H', 2 + 2 * len(uvs), *uvs) \
        + bytes([0, 0, len(c)]) + b''.join(c) + bytes(1)
    return (_vectors(ids), _vectors([[round(a * 4096) for a in n] for n in normals], True),
            struct.pack('<3I', 0, 0, len(b)) + b''.join(b) + bytes(4), cs + bytes(-len(cs) % 4))


def _collar(m: bytes, r: int) -> tuple[bytes, bytes]:
    """Row r's prims (b, c) of the collar's materials only."""
    w = F.row(m, r)
    fams, c = F.parse_b(G.block(m, w[1])), G.block(m, w[2])
    uv_at, = struct.unpack_from('<H', c)
    p = uv_at + struct.unpack_from('<H', c, uv_at)[0]
    b_out, c_out, prims = b'', c[:p], iter(F.parse_c_ps1(c))
    for k, fam in enumerate(fams):
        p += 1
        size, keep, refs = 4 + k % 2, [], []
        for rec in fam:
            if next(prims)[1] in COLLAR_MATERIALS:
                keep.append(rec); refs.append(c[p:p + size])
            p += size
        b_out += struct.pack('<I', len(keep)) + b''.join(keep)
        c_out += bytes([len(keep)]) + b''.join(refs)
    return b_out, c_out + bytes(-len(c_out) % 4)


def with_head(m: bytes, tiles, faces) -> bytes:
    """P1's .3dm with the Tekken 2 head's faces (T2.yoshimitsu_head) for its own head."""
    g = G.Graft(m)
    for r in COLLAR_ROWS:
        b, c = _collar(m, r)
        g.put(r, 1, b); g.put(r, 2, c)
    for r, pages in HEAD_ROWS:
        tris = [([(_place(v), x, y) for v, x, y in t], page) for t, page in faces if page in pages]
        d, a, b, c = _mesh(tris, tiles)
        g.put(r - 1, 12, d); g.put(r, 0, a); g.put(r, 1, b); g.put(r, 2, c)
        g.recs[r][6], g.recs[r][10] = HEAD_PART, 1
    return g.build()[0]


def relocs(m: bytes) -> bytes:
    """A .3dm's relocations from its pointers (the header's, the records', the pose tables')."""
    at = {16}
    for r in range(G.RECORDS):
        w = F.row(m, r)
        at |= {G.HEADER + 56 * r + 4 * k for k in G.POINTERS if w[k] > 2}
        if w[13] > 2: at |= {w[13] + i for i in range(0, len(G.block(m, w[13])), 4)}
    return struct.pack(f'<{len(at)}I', *sorted(at))


# --- the textures

def tim_of(bpp: int, clut_xy, palette, rect, pixels: bytes) -> bytes:
    """One tile as a TIM."""
    n = len(palette)
    return struct.pack('<3I4H', 16, 8 if bpp == 4 else 9, 12 + 2 * n, *clut_xy, n, 1) + struct.pack(f'<{n}H', *palette) \
        + struct.pack('<I4H', 12 + len(pixels), *rect) + pixels


def _picture(page: np.ndarray, box, w: int, h: int) -> tuple[list[int], bytes]:
    """A part of a page at w x h texels, 4 bits: (palette, pixels), entry 0 transparent."""
    im = Image.fromarray(page[box[1]:box[3], box[0]:box[2]], 'RGBA').resize((w, h), Image.LANCZOS)
    q = im.convert('RGB').quantize(colors=15, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    lut = q.getpalette()
    palette = [0] + [max(1, sum(round(c * 31 / 255) << s for c, s in zip(lut[i:i + 3], (0, 5, 10))))
                     for i in range(0, len(lut), 3)]
    index = np.where(np.asarray(im)[..., 3] > 90, np.asarray(q) + 1, 0).astype(np.uint8)
    return (palette + [0] * 16)[:16], (index[:, 0::2] | index[:, 1::2] << 4).tobytes()


def laid_out(data: bytes, pages: dict) -> bytes:
    """P1's .tim in the costume's LAYOUT, the Tekken 2 head's pictures (`pages`) in its tiles. A painted
    tile of another size, or a new one, is empty: its paint has every texel."""
    tiles = T.parse(data)
    if [t.rect for t in tiles] != P1_LAYOUT:
        raise ValueError(f'{P1}.tim: not the layout this recipe knows (another TTT1 import?)')
    head = {i: _picture(pages[p], box, tiles[i].w, tiles[i].h) for p, (i, box) in HEAD_TILES.items()}
    out = b''
    for i, rect in enumerate(LAYOUT):
        bpp, clut_xy = NEW_TILES[i] if i in NEW_TILES else (tiles[i].bpp, tiles[i].clut_xy)
        size = rect[2] * 2 * rect[3]
        if i in NEW_TILES or tiles[i].rect[2:] != rect[2:]:
            palette, pixels = [0] * (16 if bpp == 4 else 256), bytes(size)
        elif i in head:
            palette, pixels = head[i]
        else:
            palette, pixels = T.palette(data, tiles[i]), data[tiles[i].image_at:tiles[i].image_at + size]
        out += tim_of(bpp, clut_xy, palette, rect, pixels)
    return out


def acc(springs=ACC) -> bytes:
    return b'ACC1' + struct.pack('<2H', len(springs), 28) + b''.join(
        struct.pack('<14H', bone, 0, *(words or (0,) * 12)) for bone, words in springs)


def four_springs(data: bytes) -> bytes:
    """An import's .acc cut to the four PS1 bones 18..21: from version 32 on it has six entries, for pieces
    on bones 22 and 23 too; the user's models keep those on their hosts, as the import before it had them."""
    n, size = struct.unpack_from('<2H', data, 4)
    return data if n <= 4 else data[:4] + struct.pack('<2H', 4, size) + data[8:8 + 4 * size]


def tekken2(ttt1: Path, t2_disc=None, say=print) -> dict[str, bytes]:
    """LEGACY 1's files (extension -> bytes) from the TTT1 import's folder and the Tekken 2 disc."""
    if t2_disc is None: raise ValueError('no Tekken 2 disc (his head comes from it)')
    costume = f'{NAME}-Legacy-1'
    P.over_stock(costume, ttt1)
    if {f'tile{i:02d}' for i in PAINTED} - P.layers(costume).keys():
        raise ValueError(f'the paint pack has not all of {costume}\'s tiles')
    data = (ttt1 / f'{P1}.tim').read_bytes()
    faces, pages = T2.yoshimitsu_head(Path(t2_disc))
    textures = laid_out(data, pages)                             # checks P1's layout
    m = P.made(costume, 'model', with_head((ttt1 / f'{P1}.3dm').read_bytes(), T.parse(data), faces))
    return {'tim': P.painted(costume, textures), '3dm': m, 'relocs': relocs(m), 'acc': acc()}


COSTUMES = [(1, tekken2, 'TEKKEN 2')]
