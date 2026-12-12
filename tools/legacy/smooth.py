"""Gouraud shading for a converted TTT1 model (PS1-format .3dm): the TMST Editor's "Smooth shading"
command (C:/Games/TMST Editor, src/TekkenStageMaker.Skins/SkinSmooth.cs, with the parts of
SkinModel, Ttt1Format, Ttt1Pose, Ttt1Assembler and Ttt1Writer it reads), ported line for line so
a recipe gives the same bytes the editor saves (checked on Michelle's LEGACY 1, the user's
2026-12-11 file).

Flat prims (family 0 tri / 1 quad, one colour entry for the whole face) become Gouraud prims
(family 2 / 3, one entry a corner), so a light texture (white trousers) no longer shows every
face as its own shade of grey:
- a corner's normal: the area-weighted face normals of every drawn triangle touching the same
  point whose face turns at most `crease` degrees away (hard edges stay hard); the faces' normals
  are the model's own stored ones (geometry only where there are none), on the idle pose;
- the normals go into the row's own colour list (appended: every entry keeps its number; at most
  COLOUR_LIMIT a piece); a normal close to an entry already there reuses it, the closeness
  widening until the list fits;
- family 0 -> 2 keeps its 8 bytes, family 1 -> 3 gets a third word; its texture entry moves along;
- a row changes only if its blocks are its own and every other read of the colour buffer
  (borrows, cache, prims) finds the same value afterwards.

    apply(m, tim, poses) -> (3dm, relocs, converted, added, rows, skipped)
"""
from __future__ import annotations
import math, struct

from . import tim as T, graft as GR

COLOUR_LIMIT = 90
POINTERS = (0, 1, 2, 12, 13)

P2R = [0, 1, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 24]
PART_BONE = [0, 1, 11, 12, 13, 14, 15, 16, 17, 3, 4, 5, 6, 7, 8, 9, 10, 2, 18, 19, 20, 21]
ROW_PARENT = {1: 0, 3: 0, 5: 3, 6: 5, 7: 6, 8: 3, 9: 8, 10: 9, 11: 1, 12: 11, 13: 12, 14: 13,
              15: 1, 16: 15, 17: 16, 18: 17, 19: 1}


# --- vectors (the C# Vector3D: doubles, the same order of operations)

def add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def mul(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def length(a): return math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
def cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
ZERO = (0.0, 0.0, 0.0)


def mat_vec(r, v):
    return (r[0][0] * v[0] + r[0][1] * v[1] + r[0][2] * v[2],
            r[1][0] * v[0] + r[1][1] * v[1] + r[1][2] * v[2],
            r[2][0] * v[0] + r[2][1] * v[1] + r[2][2] * v[2])


def mat_mat(a, b):
    return [[a[i][0] * b[0][j] + a[i][1] * b[1][j] + a[i][2] * b[2][j] for j in range(3)] for i in range(3)]


# --- the .3dm (Ttt1Format)

def nrows(m): return struct.unpack_from('<I', m, 0)[0]
def row(m, r): return list(struct.unpack_from('<14i', m, 24 + r * 56))
def u32(b, p): return struct.unpack_from('<I', b, p)[0]


def offsets(m):
    s = set()
    for r in range(nrows(m)):
        w = row(m, r)
        for k in POINTERS:
            if w[k] > 2: s.add(w[k])
    return sorted(s) + [len(m)]


def block(m, o):
    so = offsets(m)
    if o not in so: raise ValueError(f'offset {o} is not a block')
    return bytes(m[o:min(so[so.index(o) + 1], len(m))])


def parse_a(b):
    """(head, g1, g2, verts, used): a normals / positions list."""
    head = u32(b, 0)
    p, groups = 4, []
    for _ in range(2):
        n = u32(b, p); p += 4
        groups.append(bytes(b[p:p + n])); p += (n + 3) & ~3
    nv = u32(b, p); p += 4
    verts = [struct.unpack_from('<4h', b, p + i * 8) for i in range(nv)]
    p += 8 * nv
    return head, groups[0], groups[1], verts, p


def parse_b(b):
    p, fams = 0, []
    for k in range(4):
        n = u32(b, p); p += 4
        st = 12 if k == 3 else 8
        fams.append([bytes(b[p + i * st:p + (i + 1) * st]) for i in range(n)])
        p += n * st
    return fams


def prim_verts(k, rec):
    w = u32(rec, 0)
    f = lambda s: ((w >> s) & 0x1fc) // 4
    return [f(0), f(7), f(14)] if k in (0, 2) else [f(0), f(7), f(14), f(23)]


def colour_slots(k, rec):
    W = lambda i: u32(rec, 4 * i)
    if k == 0: f = [W(1) & 0x1fc] * 3
    elif k == 1: f = [W(1) & 0x1fc] * 4
    elif k == 2: f = [W(1) & 0x1fc, (W(1) >> 7) & 0x1fc, (W(1) >> 16) & 0x1fc]
    else: f = [W(1) & 0x1fc, W(2) & 0x1fc, (W(2) >> 7) & 0x1fc, (W(2) >> 16) & 0x1fc]
    return [x // 4 - 1 for x in f]


def u16(b, p): return struct.unpack_from('<H', b, p)[0]


def parse_c_ps1(c):
    """[(family, material or None, [uv or None])]."""
    uvoff = u16(c, 0)
    mats = [u16(c, o) for o in range(2, uvoff, 2)]
    srcoff = u16(c, uvoff)
    uvs = [u16(c, uvoff + 2 + 2 * i) for i in range((srcoff - 2) // 2)]
    p, prims = uvoff + srcoff, []
    for k in range(4):
        n = c[p]; p += 1
        nv = 4 if k & 1 else 3
        for _ in range(n):
            mat = c[p]
            uv = [(uvs[ix] & 255, uvs[ix] >> 8) if ix < len(uvs) else None for ix in c[p + 1:p + 1 + nv]]
            p += 1 + nv
            prims.append((k, mats[mat] if mat < len(mats) else None, uv))
    return prims


class PrimsC:
    """Prims c taken apart and put back (Ttt1Writer.PrimsC): the tail (padding) made again."""

    def __init__(self, c):
        uvoff = u16(c, 0)
        self.materials = [u16(c, p) for p in range(2, uvoff, 2)]
        srcoff = u16(c, uvoff)
        self.uvs = [u16(c, uvoff + 2 + 2 * i) for i in range((srcoff - 2) // 2)]
        q = uvoff + srcoff
        self.fams = [[], [], [], []]
        for k in range(4):
            n = c[q]; q += 1
            nv = 4 if k & 1 else 3
            for _ in range(n):
                self.fams[k].append((c[q], bytes(c[q + 1:q + 1 + nv]))); q += 1 + nv

    def bytes(self):
        out = bytearray(struct.pack('<H', 2 + 2 * len(self.materials)))
        for x in self.materials: out += struct.pack('<H', x)
        out += struct.pack('<H', 2 + 2 * len(self.uvs))
        for x in self.uvs: out += struct.pack('<H', x)
        for k in range(4):
            if len(self.fams[k]) > 255: raise OverflowError(f'more than 255 prims of family {k}')
            out.append(len(self.fams[k]))
            for mat, uv in self.fams[k]: out.append(mat); out += uv
        return bytes(out)


# --- positions lists (Ttt1Format.Variants / VList, the PS1 layout)

LAYOUT = (9, 9, 9, 9, 9, 2)
PER = {9: 3, 2: 16}


def tails_of(b, start):
    p, out = start, []
    for bits in LAYOUT:
        n = u32(b, p); p += 4
        per = PER[bits]
        words = (n + per - 1) // per
        vals = []
        for wi in range(words):
            w = u32(b, p + 4 * wi)
            for k in range(per):
                if len(vals) < n: vals.append((w >> (bits * k)) & ((1 << bits) - 1))
        p += 4 * words
        out.append(vals)
    return out


def variants(b):
    out, p = [], 0
    while p + 16 <= len(b):
        span = b[p:]
        a = parse_a(span)
        t = tails_of(span, a[4])
        q = a[4]
        for bits, vals in zip(LAYOUT, t):
            per = PER[bits]
            q += 4 + 4 * ((len(vals) + per - 1) // per)
        out.append((a, t))
        p += q
        if q <= 0: break
    return out


def vlist(m, r, variant=0):
    wp = row(m, r - 1)
    if wp[12] <= 2: return None
    b = block(m, wp[12])
    try:
        vs = variants(b)
        if not vs: raise ValueError
        return vs[min(variant, len(vs) - 1)]
    except (ValueError, IndexError, struct.error):
        return parse_a(b), [[] for _ in range(6)]


def nvariants(m, r):
    wp = row(m, r - 1)
    if wp[12] <= 2: return 0
    try: return len(variants(block(m, wp[12])))
    except (ValueError, IndexError, struct.error): return 1


# --- the pose (Ttt1Pose)

SIN = [round(math.sin(i * 2 * math.pi / 4096) * 4096) for i in range(5120)]


def rotation(angle, neg=True):
    s, c = [0] * 3, [0] * 3
    for i in range(3):
        a = angle[i] & 0xffff
        if neg and i < 2: a = (-a) & 0xffff
        o = (a >> 3) & 0x1ffe
        s[i], c[i] = SIN[o // 2], SIN[(o + 0x800) // 2]
    m12 = lambda a, b: (a * b) >> 12
    A, B, D, E = m12(c[0], c[2]), m12(c[0], s[2]), m12(s[0], c[2]), m12(s[0], s[2])
    r = [[m12(c[1], c[2]), m12(D, s[1]) - B, E + m12(A, s[1])],
         [m12(c[1], s[2]), A + m12(E, s[1]), m12(B, s[1]) - D],
         [-s[1], m12(s[0], c[1]), m12(c[0], c[1])]]
    return [[x / 4096.0 for x in rr] for rr in r]


def first_frame(poses: bytes):
    return struct.unpack_from('<57H', poses, 0)


def world(m, frame):
    """Row -> (R, T) on the frame (Ttt1Pose.World)."""
    loc = {}
    for b in range(18):
        R = rotation(frame[3 + b * 3:6 + b * 3])
        if b == 0:
            for i in (1, 2):
                R[i] = [-x for x in R[i]]
        loc[b] = R
    W = {0: (loc[0], ZERO)}

    def get(r):
        if r in W: return W[r]
        w = row(m, r)
        part = w[6] & 0xff
        off = (float(w[3]), float(w[4]), float(w[5]))
        if r in ROW_PARENT:
            pR, pT = get(ROW_PARENT[r])
            res = (mat_mat(pR, loc[PART_BONE[P2R.index(r)]]), add(pT, mat_vec(pR, off)))
        elif r in (2, 4, 20):
            res = get({2: 1, 4: 3, 20: 19}[r])
        elif r in (21, 22, 23, 24) and w[6] >= 0 and part < len(P2R):
            pR, pT = get(P2R[part])
            res = (mat_mat(pR, rotation([w[7], w[8], w[9]], neg=False)), add(pT, mat_vec(pR, off)))
        elif r in (25, 26) and w[6] >= 0 and part < len(P2R):
            res = get(P2R[part])
        else:
            res = W[0]
        W[r] = res
        return res
    for r in range(nrows(m)): get(r)
    return W


# --- the model as the editor sees it (SkinModel)

def game_order(m):
    n = nrows(m)
    order, second = [], {1: 2, 2: 4, 17: 20}
    for p in range(1, 22):
        order.append(P2R[p])
        if p in second: order.append(second[p])
        for r in (25, 26):
            if r >= n: continue
            w = row(m, r)
            if w[10] != 0 and w[1] > 2 and w[6] >= 0 and (w[6] & 0xff) == p and r not in order: order.append(r)
    return [r for r in order if r < n]


def assemble(m, rows, W, hands):
    """Row -> its list of points (Ttt1Assembler.Assemble)."""
    cache, scratch, out = {}, [None] * 128, {}
    for ri in rows:
        a = vlist(m, ri, hands.get(ri, 0))
        if a is None: out[ri] = list(scratch); continue
        (head, g1, g2, verts, used), tails = a
        R, Tr = W[ri]
        L = []
        for b in g1:
            i = b // 2 - 1
            L.append(scratch[i] if 0 <= i < 128 and i < len(scratch) else None)
        for b in g2: L.append(cache.get(b // 2))
        s0 = len(L)
        for v in verts: L.append(add(Tr, mat_vec(R, (float(v[0]), float(v[1]), float(v[2])))))
        s = s0
        copies, before, cache0 = [], list(scratch), dict(cache)
        avg = lambda x, y: ((x[0] + y[0]) / 2, (x[1] + y[1]) / 2, (x[2] + y[2]) / 2)
        for gi in range(min(5, len(tails))):
            for f in tails[gi]:
                if s >= len(L): break
                idx, flag, t = (f & 0xff) // 2, f >> 8, (f & 0xff) // 2 - 1
                if gi in (0, 1):
                    c0 = cache0.get(idx)
                    if flag and c0 is not None and L[s] is not None: L[s] = avg(L[s], c0)
                    if gi == 0: cache[idx] = L[s]
                elif gi == 2:
                    if flag and 0 <= t < 128 and t < len(before) and before[t] is not None and L[s] is not None:
                        L[s] = avg(L[s], before[t])
                elif gi == 3: cache[idx] = L[s]
                else: copies.append((t, s))
                s += 1
        for i, p in enumerate(L):
            if i < len(scratch): scratch[i] = p
            else: scratch.append(p)
        for t, sl in copies:
            if 0 <= t < 128 and L[sl] is not None: scratch[t] = L[sl]
        out[ri] = list(scratch)
    return out


def colour_list(m, r):
    """Row r's normals list and its two colour stores (deposits into the cache, into the buffer)."""
    b = block(m, row(m, r)[0])
    N = parse_a(b)
    p, dep = N[4], []
    for _ in range(2):
        n = u32(b, p) if p + 4 <= len(b) else 0
        p += 4
        dep.append(list(b[p:p + n]) if p < len(b) else [])
        p += (n + 3) & ~3
    return N, dep


def normals(m, W, order):
    """Row -> the colour buffer after it: entry -> unit normal in model space (None unknown)."""
    buf, table, out = [None] * 128, {}, {}
    for r in order:
        if row(m, r)[0] <= 2: out[r] = list(buf); continue
        (head, g1, g2, verts, used), dep = colour_list(m, r)
        R = W[r][0]
        own = []
        for v in verts:
            n = mat_vec(R, (float(v[0]), float(v[1]), float(v[2])))
            l = length(n)
            own.append(mul(n, 1 / l) if l > 1e-9 else None)
        lst = []
        for b in g1:
            i = b // 2
            lst.append(buf[i - 1] if 0 < i <= 128 else None)
        for e in g2: lst.append(table.get(e))
        s0 = len(lst)
        lst += own
        for i, x in enumerate(lst):
            if i < len(buf): buf[i] = x
            else: buf.append(x)
        for j, e in enumerate(dep[0]):
            if s0 + j < len(lst): table[e] = lst[s0 + j]
        for j, e in enumerate(dep[1]):
            k = s0 + len(dep[0]) + j
            if 0 < e // 2 <= 128 and k < len(lst): buf[e // 2 - 1] = lst[k]
        out[r] = list(buf)
    return out


def find_tile(tiles, mat, uv):
    try: return GR.find_tile(tiles, mat, uv)
    except ValueError: return None


def row_prims(m, r):
    """(prim number, slots, colour slots) per drawn triangle (a quad as (0, 1, 2), (1, 3, 2)), with
    its material and UVs. Every face of the model's own is kept (a recipe hides none)."""
    w = row(m, r)
    if w[1] <= 2 or w[2] <= 2: return
    fams = parse_b(block(m, w[1]))
    cs = parse_c_ps1(block(m, w[2]))
    n = 0
    for k in range(4):
        of_k = [p for p in cs if p[0] == k]
        for i in range(min(len(fams[k]), len(of_k))):
            rec = fams[k][i]
            v, c, uv, mat = prim_verts(k, rec), colour_slots(k, rec), of_k[i][2], of_k[i][1]
            if len(v) == 3: yield n, v, c, mat, uv
            else:
                yield n, [v[0], v[1], v[2]], [c[0], c[1], c[2]], mat, [uv[0], uv[1], uv[2]]
                yield n, [v[1], v[3], v[2]], [c[1], c[3], c[2]], mat, [uv[1], uv[3], uv[2]]
            n += 1


class Model:
    """What SkinSmooth reads of a SkinModel: the triangles (positions, stored normals, row, prim),
    each row's transform and its colour buffer."""

    def __init__(self, m: bytes, tim: bytes, frame):
        self.m = m
        self.world = world(m, frame)
        order = game_order(m)
        rows = [r for r in order if r >= 1 and row(m, r - 1)[12] > 2]
        hands = {r: nvariants(m, r) - 1 for r in rows if nvariants(m, r) > 1}
        points = assemble(m, rows, self.world, hands)
        self.colour = normals(m, self.world, order)
        tiles = T.parse(tim)
        self.mesh = []                       # (p0, p1, p2, n0, n1, n2, row, prim)
        for r in range(nrows(m) if points else 0):
            if r not in points: continue
            L, N = points[r], self.colour.get(r, [])
            for n, vs, cs, mat, uv in row_prims(m, r):
                pts = [L[s] if s < len(L) else None for s in vs]
                if any(p is None for p in pts): continue
                if mat is None or any(u is None for u in uv): continue
                if find_tile(tiles, mat, uv) is None: continue
                nrm = lambda c: N[c] if 0 <= c < len(N) and N[c] is not None else ZERO
                self.mesh.append((pts[0], pts[1], pts[2], nrm(cs[0]), nrm(cs[1]), nrm(cs[2]), r, n))

    def colour_normals(self, r):
        return self.colour.get(r, [])


# --- the normals wanted

def corner_normals(model: Model, crease: float):
    Tm = model.mesh
    fn, area = [], []
    lo, hi = [math.inf] * 3, [-math.inf] * 3
    for t in Tm:
        p0, p1, p2, n0, n1, n2 = t[:6]
        n = cross(sub(p2, p0), sub(p1, p0))
        l = length(n)
        area.append(l / 2)
        f = mul(n, 1 / l) if l > 1e-12 else ZERO
        stored = add(add(n0, n1), n2)
        if length(stored) > 1e-9: f = mul(stored, 1 / length(stored))
        fn.append(f)
        for p in (p0, p1, p2):
            for a in range(3):
                lo[a], hi[a] = min(lo[a], p[a]), max(hi[a], p[a])
    tol = max(1e-6, length((hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])) * 0.002)
    cell = lambda p: (math.floor(p[0] / tol), math.floor(p[1] / tol), math.floor(p[2] / tol))
    grid = {}
    for i, t in enumerate(Tm):
        for c in range(3):
            grid.setdefault(cell(t[c]), []).append((i, t[c]))
    cos_crease = math.cos(crease * math.pi / 180)

    def smooth(tri, p):
        if length(fn[tri]) < .5: return None
        cx, cy, cz = cell(p)
        seen, total = set(), ZERO
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for u, q in grid.get((cx + dx, cy + dy, cz + dz), ()):
                        if length(sub(q, p)) > tol or u in seen: continue
                        seen.add(u)
                        if length(fn[u]) < .5 or dot(fn[u], fn[tri]) < cos_crease: continue
                        total = add(total, mul(fn[u], area[u]))
        l = length(total)
        return mul(total, 1 / l) if l > 1e-12 else fn[tri]

    by_prim = {}
    for i, t in enumerate(Tm): by_prim.setdefault((t[6], t[7]), []).append(i)
    out = {}
    for key, tris in by_prim.items():
        a = tris[0]
        ta = Tm[a]
        if len(tris) == 1: out[key] = [smooth(a, ta[0]), smooth(a, ta[1]), smooth(a, ta[2])]
        else:
            b = tris[1]
            out[key] = [smooth(a, ta[0]), smooth(a, ta[1]), smooth(a, ta[2]), smooth(b, Tm[b][1])]
    return out


# --- one row

def list_len(m, r):
    N = parse_a(block(m, row(m, r)[0]))
    return len(N[1]) + len(N[2]) + len(N[3])


def own_block(m, off):
    refs = 0
    for r in range(nrows(m)):
        w = row(m, r)
        refs += sum(1 for k in (0, 1, 2, 12, 13) if w[k] == off)
    return refs == 1


def b_bytes(fams):
    out = bytearray()
    for f in fams:
        out += struct.pack('<I', len(f))
        for rec in f: out += rec
    return bytes(out)


def stores(b, used):
    p, dep = used, []
    for _ in range(2):
        n = u32(b, p) if p + 4 <= len(b) else 0
        p += 4
        dep.append(list(b[p:p + n]) if p < len(b) else [])
        p += (n + 3) & ~3
    return dep


def first_store_cell(m, r, ll):
    b = block(m, row(m, r)[0])
    N = parse_a(b)
    p, first = N[4], 128
    for k in range(2):
        cnt = u32(b, p) if p + 4 <= len(b) else 0
        p += 4
        if k == 1:
            for j in range(cnt):
                if p + j >= len(b): break
                c = b[p + j] // 2 - 1
                if c >= ll: first = min(first, c)
        p += (cnt + 3) & ~3
    return first


def first_needed_cell(m, order, r, ll):
    TAINT = -100000
    buf, first, after = [-1] * 128, 128, False
    for u in order:
        w = row(m, u)
        if w[0] > 2:
            b = block(m, w[0])
            N = parse_a(b)
            lst = []
            for g in N[1]:
                i = g // 2 - 1
                v = buf[i] if 0 <= i < len(buf) else -1
                if after and v <= TAINT: first = min(first, TAINT - v)
                lst.append(v)
            lst += [-1] * len(N[2]) + [0] * len(N[3])
            for i in range(min(len(lst), len(buf))): buf[i] = lst[i]
            dep = stores(b, N[4])
            s0 = len(N[1]) + len(N[2])
            for j, e in enumerate(dep[1]):
                k = s0 + len(dep[0]) + j
                if 0 < e // 2 <= 128 and k < len(lst): buf[e // 2 - 1] = lst[k]
        if after and w[1] > 2:
            for k, fam in enumerate(parse_b(block(m, w[1]))):
                for rec in fam:
                    for c in colour_slots(k, rec):
                        if 0 <= c < len(buf) and buf[c] <= TAINT: first = min(first, TAINT - buf[c])
        if u == r:
            for c in range(ll, len(buf)): buf[c] = TAINT - c
            after = True
    return first


def bend(want):
    worst = 0
    for a in range(len(want)):
        for b in range(a + 1, len(want)): worst = max(worst, 1 - dot(want[a], want[b]))
    return worst


def entry(want, existing, fresh, ll, cos_snap):
    best, best_dot = -1, cos_snap
    for i, e in enumerate(existing):
        if e is not None and dot(e, want) >= best_dot: best_dot, best = dot(e, want), i
    for i, f in enumerate(fresh):
        if dot(f, want) > best_dot: best_dot, best = dot(f, want), ll + i
    if best >= 0: return best
    fresh.append(want)
    return ll + len(fresh) - 1


def short(x): return max(-32768, min(32767, round(x)))


def convert_row(model: Model, m, r, corner, room, reuse=False):
    w = row(m, r)
    if not (own_block(m, w[0]) and own_block(m, w[1]) and own_block(m, w[2])):
        return None, 0, 0, 'its blocks are shared'
    nb = block(m, w[0])
    N = parse_a(nb)
    ll = len(N[1]) + len(N[2]) + len(N[3])
    bb = block(m, w[1])
    fams = parse_b(bb)
    pc = PrimsC(block(m, w[2]))
    if b_bytes(fams) != bb[:min(len(bb), len(b_bytes(fams)))]: return None, 0, 0, 'unknown prims block'
    if any(len(fams[k]) != len(pc.fams[k]) for k in range(4)): return None, 0, 0, 'prims and textures differ'
    for k in range(4):
        for rec in fams[k]:
            if any(c >= ll for c in colour_slots(k, rec)): return None, 0, 0, 'reads a colour past its list'
    R = model.world[r][0]
    have = model.colour_normals(r)
    existing = [have[i] if i < len(have) else None for i in range(ll)]

    jobs, n = [], 0
    for k in range(4):
        for i in range(len(fams[k])):
            if k < 2:
                v = prim_verts(k, fams[k][i])
                want = corner.get((r, n))
                if not all(x == v[0] for x in v) and want is not None and len(want) == len(v) \
                        and all(x is not None for x in want):
                    jobs.append((k, i, want))
            n += 1
    if not jobs: return None, 0, 0, None
    if room <= 0 and not reuse: return None, 0, 0, 'no room for a new normal in the colour list'
    room = max(room, 0)
    jobs.sort(key=lambda j: -bend(j[2]))
    snap = 4.0
    while True:
        last = snap > 22
        cos_snap = math.cos(snap * math.pi / 180)
        fresh, slots, keep = [], [], []
        for job in jobs:
            trial = list(fresh)
            s = [entry(x, existing, trial, ll, cos_snap) for x in job[2]]
            if len(trial) > room:
                if not last: break
                continue
            fresh = trial
            slots.append(s)
            keep.append(job)
        if not last and len(keep) < len(jobs):
            snap += 3
            continue
        if not keep: return None, 0, 0, 'no room for a new normal in the colour list'
        return build(m, r, w, nb, N, fams, pc, keep, slots, fresh, R, ll)


def F4(e): return 4 * (e + 1)


def build(m, r, w, nb, N, fams, pc, jobs, slots, fresh, R, ll):
    move, new_rec = set(), {}
    for (k, i, _), s in zip(jobs, slots):
        own = colour_slots(k, fams[k][i])[0]
        if all(x == own for x in s): continue
        rec = fams[k][i]
        ws0, ws1 = u32(rec, 0), u32(rec, 4)
        if k == 0: o = bytearray(struct.pack('<II', ws0, F4(s[0]) | F4(s[1]) << 7 | F4(s[2]) << 16))
        else: o = bytearray(struct.pack('<III', ws0, (ws1 & ~0x1fc & 0xffffffff) | F4(s[0]),
                                        F4(s[1]) | F4(s[2]) << 7 | F4(s[3]) << 16))
        move.add((k, i))
        new_rec[(k, i)] = o
    if not move: return None, 0, 0, None

    used = sorted({e for (k, i, _), s in zip(jobs, slots) if (k, i) in move for e in s if e >= ll})
    renum = {e: ll + j for j, e in enumerate(used)}
    for (k, i), o in new_rec.items():
        cs = [renum.get(e, e) for e in colour_slots(k + 2, bytes(o))]
        if k == 0: struct.pack_into('<I', o, 4, F4(cs[0]) | F4(cs[1]) << 7 | F4(cs[2]) << 16)
        else:
            ws1 = u32(o, 4)
            struct.pack_into('<I', o, 4, (ws1 & ~0x1fc & 0xffffffff) | F4(cs[0]))
            struct.pack_into('<I', o, 8, F4(cs[1]) | F4(cs[2]) << 7 | F4(cs[3]) << 16)

    nf, nc = [[], [], [], []], [[], [], [], []]
    for k in range(4):
        for i in range(len(fams[k])):
            if (k, i) not in move: nf[k].append(fams[k][i]); nc[k].append(pc.fams[k][i])
    for k in range(2):
        for i in range(len(fams[k])):
            if (k, i) in move: nf[k + 2].append(bytes(new_rec[(k, i)])); nc[k + 2].append(pc.fams[k][i])
    if any(len(x) > 255 for x in nc): return None, 0, 0, 'more than 255 prims of a family'
    pc.fams = nc

    verts = []
    for e in used:
        v = fresh[e - ll]
        l3 = (R[0][0] * v[0] + R[1][0] * v[1] + R[2][0] * v[2],
              R[0][1] * v[0] + R[1][1] * v[1] + R[2][1] * v[2],
              R[0][2] * v[0] + R[1][2] * v[1] + R[2][2] * v[2])
        ln = length(l3)
        if ln < 1e-9: return None, 0, 0, 'a bad normal'
        l3 = mul(l3, 4096 / ln)
        verts.append((short(l3[0]), short(l3[1]), short(l3[2]), 0))
    nv_at = N[4] - 4 - 8 * len(N[3])
    nb_out = bytearray(nb[:nv_at]) + struct.pack('<I', len(N[3]) + len(verts)) + nb[nv_at + 4:nv_at + 4 + 8 * len(N[3])]
    for v in verts: nb_out += struct.pack('<4h', *v)
    nb_out += nb[N[4]:]

    wr = Writer(m)
    wr.replace(w[0], bytes(nb_out))
    wr.replace(w[1], b_bytes(nf))
    wr.replace(w[2], pc.bytes())
    return wr.write()[0], len(move), len(verts), None


# --- the file put together again (Ttt1Writer)

def pad4(d): return d if len(d) % 4 == 0 else d + bytes(4 - len(d) % 4)


class Writer:
    def __init__(self, m):
        self.src, self.n = bytes(m), nrows(m)
        self.hdr = 24 + self.n * 56
        self.rows = [row(m, r) for r in range(self.n)]
        offs = offsets(m)
        first = offs[0] if len(offs) > 1 else len(m)
        if first < self.hdr: raise ValueError('the blocks point into the header')
        self.prefix = bytes(m[self.hdr:first])
        self.blocks = [[offs[i], bytes(m[offs[i]:offs[i + 1]])] for i in range(len(offs) - 1)]

    def replace(self, old, data):
        for b in self.blocks:
            if b[0] == old: b[1] = pad4(data); return
        raise ValueError(f'{old}: not a block')

    def write(self):
        new_at, p = {}, self.hdr + len(self.prefix)
        for old, d in self.blocks: new_at[old] = p; p += len(d)
        out = bytearray(p)
        out[0:24] = self.src[0:24]
        out[self.hdr:self.hdr + len(self.prefix)] = self.prefix
        relocs = [16]

        def mp(old):
            if old in new_at: return new_at[old]
            b = [x for x in self.blocks if 0 <= x[0] <= old][-1]
            return new_at[b[0]] + old - b[0]
        tables = set()
        for r in range(self.n):
            w = list(self.rows[r])
            for k in POINTERS:
                if w[k] > 2: w[k] = mp(self.rows[r][k]); relocs.append(24 + r * 56 + 4 * k)
            if self.rows[r][13] > 2: tables.add(self.rows[r][13])
            struct.pack_into('<14i', out, 24 + r * 56, *w)
        for old, d in self.blocks:
            at = new_at[old]
            if old in tables:
                d = bytearray(d)
                for i in range(0, len(d) - 3, 4):
                    struct.pack_into('<i', d, i, mp(struct.unpack_from('<i', d, i)[0]))
                    relocs.append(at + i)
            out[at:at + len(d)] = d
        relocs.sort()
        return bytes(out), b''.join(struct.pack('<I', x) for x in relocs)


# --- the colour buffer replayed

def reads(m, order, skip):
    buf, table, out = [-1] * 128, {}, {}
    for r in order:
        w = row(m, r)
        if w[0] > 2:
            b = block(m, w[0])
            N = parse_a(b)
            lst = []
            for j, g in enumerate(N[1]):
                i = g // 2
                v = buf[i - 1] if 0 < i <= len(buf) else -1
                out[(r, 0, j, 0)] = v
                lst.append(v)
            for j, g in enumerate(N[2]):
                v = table.get(g, -1)
                out[(r, 1, j, 0)] = v
                lst.append(v)
            s0 = len(lst)
            lst += [r * 1000 + s0 + i for i in range(len(N[3]))]
            for i, x in enumerate(lst):
                if i < len(buf): buf[i] = x
                else: buf.append(x)
            dep = stores(b, N[4])
            for j, e in enumerate(dep[0]):
                if s0 + j < len(lst): table[e] = lst[s0 + j]
            for j, e in enumerate(dep[1]):
                k = s0 + len(dep[0]) + j
                if 0 < e // 2 <= 128 and k < len(lst): buf[e // 2 - 1] = lst[k]
        if r == skip or w[1] <= 2: continue
        for k, fam in enumerate(parse_b(block(m, w[1]))):
            for i, rec in enumerate(fam):
                for c, s in enumerate(colour_slots(k, rec)):
                    out[(r, 2 + k, i, c)] = buf[s] if 0 <= s < len(buf) else -1
    return out


def same_reads(before, after, order, r):
    return reads(before, order, r) == reads(after, order, r)


# --- the whole model

def apply(m: bytes, tim: bytes, poses: bytes, crease: float = 70, only=None, reuse=()):
    """The model Gouraud-shaded on the idle pose's first frame: (3dm, relocs, prims converted, normals
    added, rows changed, rows left as they were (why)). only: those rows (default: every row). reuse: rows
    whose list has no room left: their prims take the nearest normal already in it (within 25 degrees; not the
    editor's: King's LEGACY 1 legs)."""
    model = Model(m, tim, first_frame(poses))
    order = game_order(m)
    corner = corner_normals(model, crease)
    skipped, converted, added, rows = [], 0, 0, 0
    for r in order:
        if only is not None and r not in only: continue
        w = row(m, r)
        if w[0] <= 2 or w[1] <= 2 or w[2] <= 2: continue
        fams = parse_b(block(m, w[1]))
        if len(fams[0]) + len(fams[1]) == 0: continue
        ll = list_len(m, r)
        room = min(min(COLOUR_LIMIT, first_needed_cell(m, order, r, ll)), first_store_cell(m, r, ll)) - ll
        try:
            nxt, conv, add_, why = convert_row(model, m, r, corner, room, r in reuse)
        except (ValueError, OverflowError, IndexError, struct.error) as error:
            nxt, conv, add_, why = None, 0, 0, str(error)
        if nxt is not None and not same_reads(m, nxt, order, r):
            nxt, why = None, "it would overwrite other rows' colours"
        if nxt is None:
            if why: skipped.append(f'row {r}: {why}')
            continue
        m = nxt
        converted, added, rows = converted + conv, added + add_, rows + 1
    return m, Writer(m).write()[1], converted, added, rows, skipped


def gouraud(m: bytes, tim: bytes, poses: bytes, passes: int = 8, only=None, reuse=()) -> tuple[bytes, bytes]:
    """apply() again until it changes nothing (a pass finds room a pass before it did not: Michelle's
    second pass converts 12 prims more; the editor's command run until it says there is nothing
    left): (3dm, relocs). only: those rows (default: every row; Nina's LEGACY 1: the legs)."""
    relocs = Writer(m).write()[1]
    for _ in range(passes):
        nxt, relocs, converted = apply(m, tim, poses, only=only, reuse=reuse)[:3]
        if not converted: break
        m = nxt
    return m, relocs
