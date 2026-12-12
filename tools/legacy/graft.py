"""One native's head on another's body, both on their converted TTT1 models (the Legacy
costumes' BLACK DOGI: Paul's gi under Heihachi's head; the sample's tools/heihachi_dogi.py
did it on the PS1 models).

The model: the body's file, the head's bone words for every row (its skeleton, so its moves
and proportions stay), the head's rows (head, face and neck, hair) in place of the body's.
The head and the hair borrow only from each other; the face and neck row welds its neck's
foot to the chest and shoulders of its own model, through cache entries: anchors on the
body's chest and a stitched seam (neck_on_chest). The forearms sit on the body's upper arms
the same way, through its scratch slots (seat).

The PS1 engine's rules the simulator (tools/ttt1/model/simulate.py) does not replay, which
every original model keeps (measured in the game, TEKKEN3_NATIVE_PROBE): a marked deposit
(group 3) or copy (group 4) leaves half its vertex (screen coordinates) in the cache, its
copy's slot and its own slot; a marked weld adds half its own vertex to what it reads; so a
borrow (g1, g2) wants a whole value, a marked weld a half one. A row writes its whole list
into the scratch before its welds: a weld reads a slot past the list, a borrow k a slot >= k.
Broken, a vertex lands at half or one and a half times its screen place: long stray triangles.

The textures: the head's tiles in their places (its face expressions name them, .face), the
body's tiles the body's rows draw moved to the room left (each with a palette slot of its
own), their prims' UVs and materials moved with them.
"""
from __future__ import annotations
import math, struct, sys
import numpy as np
from pathlib import Path

from . import model as G, positions as Q, tim as T

sys.path[:0] = [str(Path(__file__).resolve().parents[4] / d) for d in ('tools/ttt1/model', 'tools/ttt1')]
import fmt as F, simulate as SM                                  # noqa: E402

HEAD_ROWS = (19, 20, 21)
ARMS = (13, 14, 17, 18)              # forearms and hands (17 poses each), taken with the head: the user's
                                     # choice (his hands for the gloves), and the body's forearm skin is its
                                     # hand row's (Paul's), the head's its forearm row's
SEATED = (13, 17)                    # where they meet the body's rows (the elbows)
HANDS = (14, 18)
WHOLE_ARMS = (12, 13, 14, 16, 17, 18)   # the upper arms too (graft_model arms=): seated on the shoulders
SHOULDERS_SEATED = (12, 16)
NECK = 20
CACHE = 111                          # the game's cache entries (0..110)
ANCHOR_ROW = 2                       # the chest's second row: drawn right after it, in its frame
ANCHOR_ROWS = (ANCHOR_ROW, 11, 15)   # the rows the neck's anchors go to (the chest's, the shoulders')
LIST_TOP = 110                       # a positions list's slots (0..109): past it the depths are overwritten
I3 = [[4096, 0, 0], [0, 4096, 0], [0, 0, 4096]]
BAND_W, BAND_H = 64, 256


def rest(m):
    """Each row's rest transform: bones translated along their parents, not turned."""
    bone_row = lambda b: {1: 3, 2: 4}.get(b, b + 2)

    def t(r):
        w = F.row(m, r)
        if r <= 4 or w[6] < 0: return [0, 0, 0]
        p = t(bone_row(w[6])) if w[6] > 0 else [0, 0, 0]
        return [p[k] + w[3 + k] for k in range(3)]
    return lambda r: (I3, t(r), 0, 0, 1)


def cache_before(m, row):
    rows = [r for r in range(1, row) if F.row(m, r - 1)[12] > 2]
    out = SM.assemble([(r, None) for r in rows], m, xform=rest(m))
    return out, dict(SM.LAST_CACHE)


def touched(m, rows, scratch_welds=True) -> set:
    """Cache entries the rows' lists read or write. scratch_welds: also the slots their
    scratch welds (tail 2) read, which are not cache entries (kept so for the costumes made
    with it: their anchors stay where they were)."""
    s = set()
    for r in rows:
        for a in Q.parse(G.block(m, F.row(m, r - 1)[12])) if F.row(m, r - 1)[12] > 2 else []:
            s |= {b // 2 for b in a['g2']}
            for gi, g in enumerate(a['tails'][:4]):
                if gi != 2 or scratch_welds: s |= {(f & 0xff) // 2 for f in g}
    return s


def graft_model(head: bytes, body: bytes, say=print, head_tim: bytes | None = None,
                arms=ARMS, seated=SEATED) -> G.Graft:
    """arms: the head model's arm rows taken with its head (default its forearms and hands,
    seated on the body's upper arms; WHOLE_ARMS with SHOULDERS_SEATED: from the shoulders
    down, their colours made their own as the head's are)."""
    g = G.Graft(body)
    g.arms, g.seated = tuple(arms), tuple(seated)
    for r in range(HEAD_ROWS[-1] + 1):
        g.recs[r][3:12] = list(F.row(head, r)[3:12])
    struct.pack_into('<I', g.header, 4, struct.unpack_from('<I', head, 4)[0])
    for r in HEAD_ROWS:
        for k in (0, 1, 2): g.take(r, k, head)
        g.take(r - 1, 12, head)
    for r in g.arms:                                        # the arms' rows, the hands' pose tables
        for k in (0, 1, 2): g.take(r, k, head)
        g.take(r - 1, 12, head)
        if r in HANDS: g.take(r - 1, 13, head)
    g.put(HEAD_ROWS[-1], 12, None); g.put(HEAD_ROWS[-1], 13, None)
    for r in range(HEAD_ROWS[-1] + 1, G.RECORDS):           # no rows past the hair (the hakama's flaps)
        g.recs[r] = [0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 0, 0, 0]
        for k in G.POINTERS: g.src.pop((r, k), None)
    first, _ = g.build()
    g.first = first                                          # the body before the seams (check_body)
    seat(g, head, first, say)

    neck_on_chest(g, head, body, first, say, head_tim)
    own_colours(g, head, say)
    return g


def neck_on_chest(g: G.Graft, head: bytes, body: bytes, first: bytes, say=print, head_tim: bytes | None = None):
    """The neck on the body's chest (the sample's tools/heihachi_dogi.py way, on the TTT1 rows).

    Anchors: the head's own chest points the neck reads (borrowed whole, welded as halves)
    become vertices of the body's row that wrote them on the head's model (the shoulders',
    the chest's second for the chest's own: drawn right after it, in its frame), deposited to
    cache entries no body row reads or writes after it, each as whole or half as the neck
    reads it. The neck keeps its own shape and follows the chest.
    The seam: the body's chest opens round its neck on the ring of points its own neck read
    whole; the head's neck stops on its own foot. The neck also borrows the ring and stitches
    the two loops with triangles of its own skin (walked together by their angle round the
    neck), drawn from both sides. Its prims that read the head row's slots past its list
    borrow them first (the longer list would cover them).
    The head's channel (the head row writes, the face and the hair read) moves off the ring and
    the anchors."""
    channel = head_channel(head)
    _, hc = cache_before(head, NECK)
    hout, _ = cache_before(head, NECK + 1)
    _, bc = cache_before(first, HEAD_ROWS[0])
    neck = Q.parse(G.block(head, F.row(head, NECK - 1)[12]))
    if len(neck) != 1: raise ValueError('the neck row: poses')
    a = neck[0]
    if a['tails'][0] or any(a['tails'][2:]): raise ValueError('the neck row: tails not handled')
    reads = [b // 2 for b in a['g2'] if b // 2 not in channel]
    welds = [(f & 0xff) // 2 for f in a['tails'][1] if (f & 0xff) // 2 not in channel]
    if not all(f & 0x100 for f in a['tails'][1]): raise ValueError('the neck row: an unmarked weld')
    if set(reads) & set(welds): raise ValueError('the neck row reads one chest point whole and welded')
    points = sorted(set(reads) | set(welds))
    # the body's ring: the entries its own neck borrowed (whole values)
    ring = [b // 2 for b in Q.parse(G.block(body, F.row(body, NECK - 1)[12]))[0]['g2']]
    # each anchor in the row that wrote the point on the head's model (the chest's points in
    # its second row: the chest's own deposits fill the scratch): entries no body row after
    # that row reads or writes, nor the ring, the scarcest row first
    writer = {}
    for r in range(1, HEAD_ROWS[0]):
        if F.row(head, r - 1)[12] <= 2: continue
        x = Q.parse(G.block(head, F.row(head, r - 1)[12]))[0]
        for gi in (0, 3):
            for f in x['tails'][gi]: writer[(f & 0xff) // 2] = r
    home = {}
    for p in points:
        w = {1: ANCHOR_ROW}.get(writer.get(p), writer.get(p))
        if w not in ANCHOR_ROWS: raise ValueError(f'the neck reads entry {p} of row {writer.get(p)}: not a chest row')
        home.setdefault(w, []).append(p)
    anchor = {}
    for w in ANCHOR_ROWS:
        if w not in home: continue
        after = touched(first, range(w + 1, HEAD_ROWS[0]))
        free = [e for e in range(1, CACHE) if e not in after and e not in ring and e not in anchor.values()]
        # then the entries only scratch welds named (Paul's own hands: BLACK DOGI)
        only = touched(first, range(w + 1, HEAD_ROWS[0]), scratch_welds=False)
        free += [e for e in range(1, CACHE) if e in after and e not in only and e not in ring and e not in anchor.values()]
        if len(free) < len(home[w]): raise ValueError(f'row {w}: {len(free)} free cache entries for {len(home[w])} anchors')
        anchor.update({p: free[k] for k, p in enumerate(home[w])})
        t = rest(first)(w)[1]
        add_deposits(g, w, [tuple(int(round(hc[p][k] - t[k])) for k in range(3)) for p in home[w]],
                     [anchor[p] * 2 | (0x100 if p in welds else 0) for p in home[w]])
    spare = [e for e in range(1, CACHE) if e not in ring and e not in anchor.values()]
    move = dict(anchor)
    for k, e in enumerate(sorted(channel)): move[e] = spare[k]

    # the neck's new list: its borrowed slots, the head row's slots its prims read past the
    # list, its chest points (anchors), the ring, its own vertices
    n_old = len(a['g1']) + len(a['g2']) + len(a['verts'])
    fams = F.parse_b(G.block(head, F.row(head, NECK)[1]))
    past = sorted({s for k, fl in enumerate(fams) for p in fl for s in F.prim_verts(k, p) if s >= n_old})
    g1 = list(a['g1']) + [(s + 1) * 2 for s in past]
    g2 = [move.get(b // 2, b // 2) * 2 for b in a['g2']] + [e * 2 for e in ring]
    perm = {k: k for k in range(len(a['g1']))}
    perm.update({s: len(a['g1']) + j for j, s in enumerate(past)})
    base2 = len(g1)
    perm.update({len(a['g1']) + j: base2 + j for j in range(len(a['g2']))})
    ring_at = base2 + len(a['g2'])
    own0 = ring_at + len(ring)
    perm.update({len(a['g1']) + len(a['g2']) + j: own0 + j for j in range(len(a['verts']))})
    if own0 + len(a['verts']) > LIST_TOP: raise ValueError(f'the neck row: a list of {own0 + len(a["verts"])} slots')
    t1 = [move.get((f & 0xff) // 2, (f & 0xff) // 2) * 2 | (f & 0x100) for f in a['tails'][1]]
    new_tails = [list(t) for t in a['tails']]
    new_tails[1] = t1
    g.put(NECK - 1, 12, Q.pack(dict(a, g1=g1, g2=g2, tails=new_tails)))

    # the seam: the foot (the neck's open edges on its chest points and welded vertices) and the ring
    s0 = len(a['g1']) + len(a['g2'])
    chest_slots = {len(a['g1']) + j for j, b in enumerate(a['g2']) if b // 2 not in channel} | \
        {s0 + j for j in range(len(a['tails'][1]))}
    foot = sorted({s for e in open_edges(fams) for s in e} & chest_slots)
    if len(foot) < 3: raise ValueError('the neck row: no foot')
    loop_a = [(ring_at + j, bc[e]) for j, e in enumerate(ring)]
    loop_b = [(perm[s], hout[NECK][s]) for s in foot]
    tris = stitch(loop_a, loop_b)
    tris += [(p, r, q) for p, q, r in tris]                 # both faces: the engine culls the back one
    # each triangle lit and textured as the neck's front prim on its foot
    # each triangle lit and textured as the neck's own flat triangle on its foot vertex (the
    # nearest round the neck when none has it): one for all showed as a band of its own
    flat = [i for i, p in enumerate(fams[0]) if set(F.prim_verts(0, p)) & set(foot)]
    cprims = [p for p in F.parse_c_ps1(G.block(head, F.row(head, NECK)[2])) if p[0] == 0]
    if head_tim:                        # skin ones only (the foot's prims may show a collar)
        from . import paint as PT
        tiles = T.parse(head_tim)
        def skin(i):
            _, mat, uv = cprims[i]
            t = find_tile(tiles, mat, uv)
            ox, oy = band_of(t)
            n = 2 if t.bpp == 8 else 4
            img = T.decode(head_tim, t)
            px = [img[min(int(v - oy), t.h - 1), min(int(u - ox * n), t.w - 1)] for u, v in uv]
            px.append(img[min(int(sum(v for _, v in uv) / 3 - oy), t.h - 1), min(int(sum(u for u, _ in uv) / 3 - ox * n), t.w - 1)])
            return PT.skin_mask(np.array([px], np.uint8))[0].all()
        flat = [i for i in flat if skin(i)]
    if not flat: raise ValueError("the neck row: no flat skin triangle on its foot")
    back_to = {perm[s]: s for s in foot}
    cy = sum(hout[NECK][s][1] for s in foot) / len(foot)
    cz = sum(hout[NECK][s][2] for s in foot) / len(foot)
    ang = lambda s: math.atan2(hout[NECK][s][2] - cz, hout[NECK][s][1] - cy)
    gap = lambda a, b: abs((a - b + math.pi) % (2 * math.pi) - math.pi)
    centre = lambda i: math.atan2(*[sum(hout[NECK][s][k] for s in F.prim_verts(0, fams[0][i])) / 3 - c
                                    for k, c in ((2, cz), (1, cy))])
    def template(t):
        mine = [back_to[s] for s in t if s in back_to]
        hit = [i for i in flat if set(F.prim_verts(0, fams[0][i])) & set(mine)]
        if hit: return hit[0]
        return min(flat, key=lambda i: gap(centre(i), ang(mine[0])))
    which = [template(t) for t in tris]
    out = b''
    for k, fl in enumerate(fams):
        recs = [remap_prim(p, k, perm) for p in fl]
        if k == 0:
            recs += [struct.pack('<2I', t[0] * 4 | t[1] * 4 << 7 | t[2] * 4 << 14, struct.unpack_from('<I', fams[0][i], 4)[0])
                     for t, i in zip(tris, which)]
        out += struct.pack('<I', len(recs)) + b''.join(recs)
    g.put(NECK, 1, out)
    g.c_extra = {NECK: [cprims[i] for i in which]}

    # the face and the hair: their borrows of the neck's slots, the channel's entries
    for r in HEAD_ROWS:
        if r == NECK: continue
        lists = Q.parse(G.block(head, F.row(head, r - 1)[12]))
        new = []
        for x in lists:
            nx = dict(x, g2=[move.get(b // 2, b // 2) * 2 for b in x['g2']],
                      tails=[[(move.get((f & 0xff) // 2, (f & 0xff) // 2) * 2) | (f & 0x100) for f in t] if gi in (0, 1, 3)
                             else list(t) for gi, t in enumerate(x['tails'])])
            if r == NECK + 1:
                nx['g1'] = [(perm.get(b // 2 - 1, b // 2 - 1) + 1) * 2 for b in x['g1']]
                nx['tails'][2] = [(perm.get((f & 0xff) // 2 - 1, (f & 0xff) // 2 - 1) + 1) * 2 | (f & 0x100) for f in x['tails'][2]]
            new.append(nx)
        g.put(r - 1, 12, Q.pack_all(new))
    far = max(math.dist(p, q) for _, p in loop_a for _, q in [min(loop_b, key=lambda b: math.dist(p, b[1]))])
    say(f'graft: the neck on {len(points)} anchors (rows {sorted(home)}), {len(tris)} triangles stitch the body\'s neck '
        f'ring ({len(ring)}) to its foot ({len(foot)}, at most {far:.0f} apart); the head channel moved')


def add_deposits(g: G.Graft, r: int, verts, fields):
    """Vertices (row r's frame) depositing to the cache (fields: group 3's), at the end of row
    r's group 3: the vertices after it, its prims' slots and the next row's borrows and welds
    of them move up."""
    src = g.src[(r - 1, 12)]
    lists = Q.parse(src if isinstance(src, bytes) else G.block(*src))
    if len(lists) != 1: raise ValueError(f'row {r}: poses')
    a = lists[0]
    s0 = len(a['g1']) + len(a['g2'])
    at = sum(len(t) for t in a['tails'][:4])               # in its vertices
    if any(a['tails'][4:]): raise ValueError(f'row {r}: groups past 3')
    n, k = s0 + len(a['verts']), len(verts)
    if n + k > LIST_TOP: raise ValueError(f'row {r}: a list of {n + k} slots')
    perm = {s: s + k for s in range(s0 + at, n)}
    tails = [list(t) for t in a['tails']]
    tails[3] += list(fields)
    g.put(r - 1, 12, Q.pack(dict(a, verts=list(a['verts'][:at]) + [tuple(v) + (0,) for v in verts] + list(a['verts'][at:]),
                                 tails=tails)))
    if not perm: return
    if (r, 1) in g.src:
        s_ = g.src[(r, 1)]
        fams = F.parse_b(s_ if isinstance(s_, bytes) else G.block(*s_))
        g.put(r, 1, b''.join(struct.pack('<I', len(fl)) + b''.join(remap_prim(p, kk, perm) for p in fl)
                             for kk, fl in enumerate(fams)))
    s_ = g.src.get((r, 12))
    if s_ is None: return
    nxt = Q.parse(s_ if isinstance(s_, bytes) else G.block(*s_))
    fix = lambda b: (perm.get(b // 2 - 1, b // 2 - 1) + 1) * 2
    new = [dict(x, g1=[fix(b) for b in x['g1']],
                tails=[t if gi != 2 else [fix(f & 0xff) | (f & 0x100) for f in t] for gi, t in enumerate(x['tails'])])
           for x in nxt]
    like = s_ if isinstance(s_, tuple) and (r, 13) in g.src else None
    g.put(r, 12, Q.pack_all(new), like=like)


def own_colours(g: G.Graft, head: bytes, say=print):
    """The head rows' colours (their normals' lit values) the head's own body rows left them
    (the chest's global table, the shoulders' copies) made the rows' own, with the head
    model's normals: the body's rows write others there (the throat drew black). The sample's
    tools/heihachi_dogi.py neck_normals. Each list keeps its length: the converted ones go
    after the borrowed ones and the deposited own ones, every prim's colour fields (the seam
    too) and the next row's borrows of them renumbered."""
    import convert as C
    pre, _, gpre, _, _ = C.colour_flow(head)
    arms = getattr(g, 'arms', ARMS)
    foreign = lambda t: t[0] != 'K' or (t[1] < HEAD_ROWS[0] and t[1] not in arms)
    def normal(t):
        if t[0] != 'K': raise ValueError(f'a head colour of the initial state ({t})')
        N, _ = C.colour_list(head, t[1])
        return tuple(N['verts'][t[2] - len(N['g1']) - len(N['g2'])][:3]) + (0,)
    chains = [list(HEAD_ROWS)]
    if getattr(g, 'seated', SEATED) == SHOULDERS_SEATED:
        chains[:0] = [[r for r in arms if a <= r < a + 3] for a in SHOULDERS_SEATED]
    total = 0
    for r in (r for chain in chains for r in [None] + chain):
        if r is None:
            prev = None                     # the row before's slot renumbering (a chain's own)
            continue
        N, dep = C.colour_list(head, r)
        g1t = [pre[r][b // 2 - 1] for b in N['g1']]
        g2t = [gpre[r].get(e, ('PG', e)) for e in N['g2']]
        keep1 = [k for k, t in enumerate(g1t) if not foreign(t)]
        keep2 = [k for k, t in enumerate(g2t) if not foreign(t)]
        conv = [('g1', k) for k, t in enumerate(g1t) if foreign(t)] + [('g2', k) for k, t in enumerate(g2t) if foreign(t)]
        fix1 = (lambda b: (prev.get(b // 2 - 1, b // 2 - 1) + 1) * 2) if prev else (lambda b: b)
        n1, n2, d = len(N['g1']), len(N['g2']), len(dep[0]) + len(dep[1])
        perm = {}
        for i, k in enumerate(keep1): perm[k] = i
        for i, k in enumerate(keep2): perm[n1 + k] = len(keep1) + i
        s0 = len(keep1) + len(keep2)
        for j in range(d): perm[n1 + n2 + j] = s0 + j
        for i, (grp, k) in enumerate(conv): perm[k if grp == 'g1' else n1 + k] = s0 + d + i
        for j in range(d, len(N['verts'])): perm[n1 + n2 + j] = s0 + len(conv) + j
        if conv:
            verts = list(N['verts'][:d]) + [normal(g1t[k] if grp == 'g1' else g2t[k]) for grp, k in conv] + list(N['verts'][d:])
            new = dict(N, g1=[fix1(N['g1'][k]) for k in keep1], g2=[N['g2'][k] for k in keep2], verts=verts)
        else:
            new = dict(N, g1=[fix1(b) for b in N['g1']])
        if conv or prev: g.put(r, 0, C.colour_bytes(new, dep))
        if conv:
            src = g.src[(r, 1)]
            fams = F.parse_b(src if isinstance(src, bytes) else G.block(*src))
            g.put(r, 1, b''.join(struct.pack('<I', len(fl)) + b''.join(remap_colours(k, p, perm) for p in fl)
                                 for k, fl in enumerate(fams)))
        total += len(conv)
        prev = perm if conv else None
    say(f'graft: {total} colours of the head rows made their own')


def remap_colours(fam: int, rec: bytes, perm: dict) -> bytes:
    """A prim record with its colour fields (tools/ttt1/model/convert.py colour_fields) through perm."""
    ws = list(struct.unpack_from(f'<{len(rec) // 4}I', rec))
    f = lambda x: 4 * (perm.get(x // 4 - 1, x // 4 - 1) + 1)
    three = lambda x: (x & ~(0x1fc | 0x1fc << 7 | 0xffff0000)) | f(x & 0x1fc) | f((x >> 7) & 0x1fc) << 7 | f(x >> 16) << 16
    if fam == 0: ws[1] = f(ws[1])
    elif fam == 1: ws[1] = (ws[1] & ~0x1fc) | f(ws[1] & 0x1fc)
    elif fam == 2: ws[1] = three(ws[1])
    else: ws[1] = (ws[1] & ~0x1fc) | f(ws[1] & 0x1fc); ws[2] = three(ws[2])
    return struct.pack(f'<{len(ws)}I', *[x & 0xffffffff for x in ws])


def open_edges(fams) -> list:
    """The edges only one prim has (slot pairs)."""
    from collections import Counter
    n = Counter()
    for k, fl in enumerate(fams):
        for p in fl:
            v = F.prim_verts(k, p)
            cyc = v[:3] if len(v) == 3 else [v[0], v[1], v[3], v[2]]
            for i in range(len(cyc)): n[frozenset((cyc[i], cyc[(i + 1) % len(cyc)]))] += 1
    return [tuple(e) for e, c in n.items() if c == 1 and len(e) == 2]


def stitch(loop_a, loop_b) -> list:
    """Triangles between two loops round the neck (x up the spine), [(slot, point)] each,
    walked together by their angle round the axis through the first loop's middle."""
    cy = sum(p[1] for _, p in loop_a) / len(loop_a)
    cz = sum(p[2] for _, p in loop_a) / len(loop_a)
    ang = lambda p: math.atan2(p[2] - cz, p[1] - cy) % (2 * math.pi)
    A = sorted(loop_a, key=lambda q: ang(q[1]))
    B = sorted(loop_b, key=lambda q: ang(q[1]))
    a0 = ang(A[0][1])
    ua = [(ang(p) - a0) % (2 * math.pi) for _, p in A] + [2 * math.pi]
    j0 = min(range(len(B)), key=lambda j: min(abs(ang(B[j][1]) - a0), 2 * math.pi - abs(ang(B[j][1]) - a0)))
    B = B[j0:] + B[:j0]
    ub = [(ang(p) - a0) % (2 * math.pi) for _, p in B]
    if ub[0] > math.pi: ub[0] -= 2 * math.pi
    ub += [ub[0] + 2 * math.pi]
    i = j = 0
    tris = []
    while i < len(A) or j < len(B):
        if j >= len(B) or (i < len(A) and ua[i + 1] <= ub[j + 1]):
            tris.append((A[i][0], A[(i + 1) % len(A)][0], B[j % len(B)][0])); i += 1
        else:
            tris.append((A[i % len(A)][0], B[j][0], B[(j + 1) % len(B)][0])); j += 1
    return tris


def remap_prim(p: bytes, k: int, perm: dict) -> bytes:
    """A prim record with the slots of its first word through perm."""
    w = struct.unpack_from('<I', p)[0]
    for sh in ((0, 7, 14) if k in (0, 2) else (0, 7, 14, 23)):
        s = ((w >> sh) & 0x1fc) // 4
        w = (w & ~(0x1fc << sh)) | (perm.get(s, s) * 4) << sh
    return struct.pack('<I', w & 0xffffffff) + p[4:]


def check_body(before: bytes, after: bytes, rows=range(1, 19)):
    """Every prim the body's rows draw with its corners where they were (the simulator, at
    rest; prims in their order, slots maybe renumbered): the anchors and the longer lists
    overwrite nothing a body row reads."""
    a, _ = cache_before(before, HEAD_ROWS[0])
    b, _ = cache_before(after, HEAD_ROWS[0])
    for r in rows:
        if F.row(before, r)[1] <= 2 or r not in a: continue
        fa = F.parse_b(G.block(before, F.row(before, r)[1]))
        fb = F.parse_b(G.block(after, F.row(after, r)[1]))
        for k in range(4):
            for i, (pa, pb) in enumerate(zip(fa[k], fb[k])):
                for sa, sb in zip(F.prim_verts(k, pa), F.prim_verts(k, pb)):
                    p, q = a[r][sa], b[r][sb]
                    if (p is None) != (q is None) or (p is not None and max(abs(p[n] - q[n]) for n in range(3)) > 1e-6):
                        raise ValueError(f'row {r}: prim {k}/{i} moved by the graft')


def engine_faults(m: bytes, upto: int = 22) -> list:
    """Where a model breaks the PS1 engine's rules (the module's doc): (row, what, slot or
    entry). The original models keep them (but a handful of seams in Anna's hair and
    Yoshimitsu's): a graft must too."""
    ca, sc, bad = {}, [None] * 128, []
    for r in range(1, upto):
        n, post = 0, None
        if F.row(m, r - 1)[12] > 2:
            vs = Q.parse(G.block(m, F.row(m, r - 1)[12]))
            for a in vs:
                na = len(a['g1']) + len(a['g2']) + len(a['verts'])
                for k, b in enumerate(a['g1']):
                    if sc[b // 2 - 1]: bad.append((r, 'borrows a half slot', b // 2 - 1))
                    if b // 2 - 1 < k: bad.append((r, 'borrows a slot its list wrote', b // 2 - 1))
                for b in a['g2']:
                    if ca.get(b // 2): bad.append((r, 'borrows a half entry', b // 2))
                for gi in (0, 1):
                    for f in a['tails'][gi]:
                        if f & 0x100 and ca.get((f & 0xff) // 2) is False: bad.append((r, 'welds to a whole entry', (f & 0xff) // 2))
                for f in a['tails'][2]:
                    s = (f & 0xff) // 2 - 1
                    if f & 0x100 and sc[s] is False: bad.append((r, 'welds to a whole slot', s))
                    if s < na: bad.append((r, 'welds inside its own list', s))
            a = vs[0]
            n = min(len(x['g1']) + len(x['g2']) + len(x['verts']) for x in vs)
            post = list(sc)
            nmax = max(len(x['g1']) + len(x['g2']) + len(x['verts']) for x in vs)
            post[:nmax] = [False] * nmax
            base = len(a['g1']) + len(a['g2'])
            for gi in range(5):
                for j, f in enumerate(a['tails'][gi]):
                    e, half = (f & 0xff) // 2, bool(f & 0x100)
                    if gi == 0: ca[e] = False
                    if gi == 3: ca[e] = half
                    if gi in (3, 4) and half: post[base + j] = True
                    if gi == 4: post[e - 1] = half
                base += len(a['tails'][gi])
        if F.row(m, r)[1] > 2:
            for k, fl in enumerate(F.parse_b(G.block(m, F.row(m, r)[1]))):
                for p in fl:
                    for s in F.prim_verts(k, p):
                        if s >= n and sc[s]: bad.append((r, 'draws a half slot past its list', s))
        if post: sc = post
    return bad


def scratch_writers(m: bytes, upto: int) -> list:
    """The row that last wrote each scratch slot once rows 1..upto are drawn (its list, the
    first slots; its copies, tail 4)."""
    w = [0] * 128
    for r in range(1, upto + 1):
        if F.row(m, r - 1)[12] <= 2: continue
        a = Q.parse(G.block(m, F.row(m, r - 1)[12]))[0]
        n = len(a['g1']) + len(a['g2']) + len(a['verts'])
        w[:n] = [r] * n
        for f in a['tails'][4]:
            t = (f & 0xff) // 2 - 1
            if 0 <= t < 128: w[t] = r
    return w


WELD_REACH = 60                      # a seated weld farther from a half slot than this lets go
CACHE_REACH = 60                     # and a seated cache weld from a half entry
BORROW_REACH = math.inf              # a seated borrow farther from the body's slot than this: the row's own
SHOULDER_BORROW_REACH = 30           # the whole arms' (the shoulders differ: P3's bare, Paul's gi)
SHOULDER_CACHE_REACH = 0             # and their cache welds let go (a far one pulls the gi into a lump)


def seat(g: G.Graft, head: bytes, first: bytes, say=print):
    """Each taken row that borrows from the body's row before it (the elbows): its borrowed
    scratch slots (g1) and the slots its welds average with (tail 2) to the body row's
    slots nearest its own at rest, closest pairs first, each borrowed slot once. On the PS1
    engine a marked deposit or copy leaves half its vertex in its slot, and a marked weld adds
    half its own vertex to what it reads: a borrow takes a whole slot, a marked weld a half one
    (the other way round, the vertex lands at half or one and a half times its screen place: the
    spikes). A weld with no half slot of the body row within WELD_REACH is unmarked (its
    vertex stays the forearm's own). Its cache welds (tails 0, 1: a shoulder's on the chest)
    alike: to the body's half entries before the row nearest theirs at rest, each once, the
    rest unmarked."""
    seated = getattr(g, 'seated', SEATED)
    if not seated: return
    hl = cache_before(head, max(seated) + 1)[0]
    bl = cache_before(first, max(seated) + 1)[0]
    for r in seated:
        lists = Q.parse(G.block(head, F.row(head, r - 1)[12]))
        if len(lists) != 1: raise ValueError(f'row {r}: poses')
        a = lists[0]
        g1 = [b // 2 - 1 for b in a['g1']]
        t2 = [(f & 0xff) // 2 - 1 for f in a['tails'][2]]
        before, prev = hl[r - 1], bl[r - 1]
        half = slot_kinds(first, r)
        n = len(a['g1']) + len(a['g2']) + len(a['verts'])
        # each borrowed slot from what the same row wrote in the body (its list, its copies):
        # a slot another row left may sit near the elbow at rest (the rest frames overlap)
        # and at a foot in a pose. The engine writes the list into the scratch in order, then
        # runs the welds: a borrow k reads a slot the list has not written yet (>= k), a weld
        # one past the list.
        hw, bw = scratch_writers(head, r - 1), scratch_writers(first, r - 1)
        same = lambda w, h: [s for s in range(len(prev)) if prev[s] is not None and bw[s] == hw[w] and half[s] == h]
        pairs = sorted(((round(math.dist(prev[s], before[w]), 3), s != w, k, s) for k, w in enumerate(g1)
                        for s in same(w, False) if s >= k))
        to, taken = {}, set()
        for d, _, k, s in pairs:
            if k not in to and s not in taken: to[k] = s; taken.add(s)
        if len(to) != len(g1): raise ValueError(f'row {r}: no body slot for a borrowed one')
        reach = SHOULDER_BORROW_REACH if seated == SHOULDERS_SEATED else BORROW_REACH
        own = [k for k, w in enumerate(g1) if math.dist(prev[to[k]], before[w]) > reach]
        far = max(math.dist(prev[to[k]], before[w]) for k, w in enumerate(g1) if k not in own) if len(own) < len(g1) else 0
        welds, loose = [], []
        for j, (f, w) in enumerate(zip(a['tails'][2], t2)):
            near = sorted((s for s in same(w, True) if s >= n), key=lambda s: (round(math.dist(prev[s], before[w]), 3), s))
            if near and math.dist(prev[near[0]], before[w]) <= WELD_REACH: welds.append((near[0] + 1) * 2 | 0x100)
            else: loose.append(j)
        tails = [list(t) for t in a['tails']]
        tails[2] = welds
        # the cache welds: the head's entries at rest, the body's half ones before the row
        cache_loose, cached, used = {}, 0, set()
        if any(f & 0x100 for gi in (0, 1) for f in a['tails'][gi]):
            hc, bc = cache_before(head, r)[1], cache_before(first, r)[1]
            halves = [e for e, h in cache_kinds(first, r).items() if h and bc.get(e) is not None]
            for gi in (0, 1):
                kept = []
                for j, f in enumerate(a['tails'][gi]):
                    e = (f & 0xff) // 2
                    if not f & 0x100:
                        kept.append(f)
                        continue
                    near = sorted((x for x in halves if x not in used and hc.get(e) is not None),
                                  key=lambda x: (round(math.dist(bc[x][:3], hc[e][:3]), 3), x))
                    if near and math.dist(bc[near[0]][:3], hc[e][:3]) <= (SHOULDER_CACHE_REACH if seated == SHOULDERS_SEATED else CACHE_REACH):
                        used.add(near[0])
                        kept.append(near[0] * 2 | 0x100)
                        cached += 1
                    else:
                        cache_loose.setdefault(gi, []).append(j)
                tails[gi] = kept
        new = dict(a, g1=[(to[k] + 1) * 2 for k in range(len(g1))], tails=tails)
        groups = {gi: js for gi, js in cache_loose.items()}
        if loose: groups[2] = loose
        at = rest(head)(r)[1]
        if groups:
            # a loosed field vertex: where the head's row put it (welded), in the row's frame
            here = hl[r]
            s0, places, off = len(a['g1']) + len(a['g2']), {}, 0
            for gi in range(5):
                for j in groups.get(gi, []):
                    p = here[s0 + off + j]
                    if p is not None: places[(gi, j)] = [round(p[i] - at[i]) for i in range(3)]
                off += len(a['tails'][gi])
            unweld(g, r, new, groups, places if seated == SHOULDERS_SEATED else None)
        else: g.put(r - 1, 12, Q.pack(new))
        if own:
            lend(g, r, own, [before[g1[k]] for k in own], rest(head)(r - 1)[1])
        n_cache = sum(1 for gi in (0, 1) for f in a['tails'][gi] if f & 0x100)
        say(f'graft: row {r} seated on body row {r - 1} ({len(g1) - len(own)} of {len(g1)} slots, at most {far:.0f} apart; '
            f'{len(t2) - len(loose)} of {len(t2)} welds kept' +
            (f'; {cached} of {n_cache} cache welds' if n_cache else '') + ')')


def cache_kinds(m: bytes, row: int) -> dict:
    """Each cache entry before `row`: True when it holds a half (a marked deposit, tail 3),
    False a whole value (tail 0, an unmarked deposit)."""
    ca = {}
    for r in range(1, row):
        if F.row(m, r - 1)[12] <= 2: continue
        a = Q.parse(G.block(m, F.row(m, r - 1)[12]))[0]
        for gi in (0, 3):
            for f in a['tails'][gi]:
                ca[(f & 0xff) // 2] = gi == 3 and bool(f & 0x100)
    return ca


def lend(g: G.Graft, r: int, ks: list, places: list, at):
    """Row r's borrows ks (their places in g1) from slots the body row before writes now: plain
    vertices added to that row's list (every pose of it) at `places` (rest, world; at: that
    row's rest translation), each borrow pointed at its own."""
    src = g.src[(r - 2, 12)]
    lists = Q.parse(src if isinstance(src, bytes) else G.block(*src))
    n = max(len(x['g1']) + len(x['g2']) + len(x['verts']) for x in lists)
    if n + len(ks) > LIST_TOP: raise ValueError(f'row {r - 1}: no room to lend {len(ks)} slots')
    add = [tuple(round(p[i] - at[i]) for i in range(3)) + (0,) for p in places]
    lists = [dict(x, verts=list(x['verts']) + add) if len(x['g1']) + len(x['g2']) + len(x['verts']) == n
             else None for x in lists]
    if None in lists: raise ValueError(f'row {r - 1}: poses of other lengths')
    like = src if isinstance(src, tuple) and (r - 2, 13) in g.src else None
    g.put(r - 2, 12, Q.pack_all(lists) if len(lists) > 1 else Q.pack(lists[0]), like=like)
    cur_src = g.src[(r - 1, 12)]
    cur = Q.parse(cur_src if isinstance(cur_src, bytes) else G.block(*cur_src))[0]
    g1 = list(cur['g1'])
    for i, k in enumerate(ks): g1[k] = (n + i + 1) * 2
    g.put(r - 1, 12, Q.pack(dict(cur, g1=g1)))


def renumber(g: G.Graft, r: int, perm: dict):
    """Row r's slots renumbered (old -> new) in its prims and the next row's borrows and welds."""
    src = g.src[(r, 1)]
    fams = F.parse_b(src if isinstance(src, bytes) else G.block(*src))
    out = b''
    for k, fl in enumerate(fams):
        out += struct.pack('<I', len(fl))
        for p in fl:
            w = struct.unpack_from('<I', p)[0]
            for sh in ((0, 7, 14) if k in (0, 2) else (0, 7, 14, 23)):
                s = ((w >> sh) & 0x1fc) // 4
                w = (w & ~(0x1fc << sh)) | (perm.get(s, s) * 4) << sh
            out += struct.pack('<I', w & 0xffffffff) + p[4:]
    g.put(r, 1, out)
    src = g.src.get((r, 12))
    if src is None: return
    lists = Q.parse(src if isinstance(src, bytes) else G.block(*src))
    fix = lambda b: (perm.get(b // 2 - 1, b // 2 - 1) + 1) * 2
    new = [dict(x, g1=[fix(b) for b in x['g1']],
                tails=[t if gi != 2 else [fix(f & 0xff) | (f & 0x100) for f in t] for gi, t in enumerate(x['tails'])])
           for x in lists]
    like = src if isinstance(src, tuple) and (r, 13) in g.src else None
    g.put(r, 12, Q.pack_all(new), like=like)


def unweld(g: G.Graft, r: int, a: dict, loose, places: dict | None = None):
    """Row r's field vertices `loose` (group -> their places in the group as it was, a list:
    group 2's; a: the list, those groups' fields already without them) made plain vertices:
    moved after every field group, their slots renumbered in the row's prims and in the next
    row's lists (its borrows and welds, every pose)."""
    if not isinstance(loose, dict): loose = {2: loose}
    s0 = len(a['g1']) + len(a['g2'])
    order = list(range(len(a['verts'])))
    moved, at, verts = [], s0, list(a['verts'])
    for gi in range(5):                  # each group's place as it was (its loose ones still in it)
        for j in loose.get(gi, []):
            moved.append(at - s0 + j)
            if places and (gi, j) in places:          # places: (group, j) -> the vertex's own words
                verts[at - s0 + j] = tuple(places[(gi, j)]) + tuple(verts[at - s0 + j][3:])
        at += len(a['tails'][gi]) + len(loose.get(gi, []))
    a = dict(a, verts=verts)
    order = [i for i in order if i not in moved] + moved
    perm = {s0 + old: s0 + new for new, old in enumerate(order)}      # old slot -> new slot
    g.put(r - 1, 12, Q.pack(dict(a, verts=[a['verts'][i] for i in order])))
    # the row's prims: the vertex fields of each record's first word
    src = g.src[(r, 1)]
    fams = F.parse_b(src if isinstance(src, bytes) else G.block(*src))
    out = b''
    for k, fl in enumerate(fams):
        out += struct.pack('<I', len(fl))
        for p in fl:
            w = struct.unpack_from('<I', p)[0]
            for sh in ((0, 7, 14) if k in (0, 2) else (0, 7, 14, 23)):
                s = ((w >> sh) & 0x1fc) // 4
                w = (w & ~(0x1fc << sh)) | (perm.get(s, s) * 4) << sh
            out += struct.pack('<I', w & 0xffffffff) + p[4:]
    g.put(r, 1, out)
    # the next row: its borrows and welds into this row's slots
    src = g.src.get((r, 12))
    if src is None: return
    lists = Q.parse(src if isinstance(src, bytes) else G.block(*src))
    fix = lambda b: (perm.get(b // 2 - 1, b // 2 - 1) + 1) * 2
    new = [dict(x, g1=[fix(b) for b in x['g1']],
                tails=[t if gi != 2 else [fix(f & 0xff) | (f & 0x100) for f in t] for gi, t in enumerate(x['tails'])])
           for x in lists]
    like = src if isinstance(src, tuple) and (r, 13) in g.src else None
    g.put(r, 12, Q.pack_all(new), like=like)


def slot_kinds(m: bytes, row: int) -> list:
    """Each scratch slot before `row`: True when it holds a half (a marked deposit's or copy's
    own slot, a marked copy's target), False a whole value, None never written."""
    sc = [None] * 128
    for r in range(1, row):
        if F.row(m, r - 1)[12] <= 2: continue
        vs = Q.parse(G.block(m, F.row(m, r - 1)[12]))
        a = vs[0]
        nmax = max(len(x['g1']) + len(x['g2']) + len(x['verts']) for x in vs)
        sc[:nmax] = [False] * nmax
        base = len(a['g1']) + len(a['g2'])
        for gi in range(5):
            for j, f in enumerate(a['tails'][gi]):
                marked = bool(f & 0x100)
                if gi in (3, 4) and marked: sc[base + j] = True
                if gi == 4: sc[(f & 0xff) // 2 - 1] = marked
            base += len(a['tails'][gi])
    return sc


def head_channel(head: bytes) -> set:
    """The cache entries the head row writes (which the face and the hair read)."""
    a = Q.parse(G.block(head, F.row(head, HEAD_ROWS[0] - 1)[12]))[0]
    return {(f & 0xff) // 2 for gi in (0, 3) for f in a['tails'][gi]}


# --- textures
class Band:
    def __init__(self): self.busy = [[False] * BAND_W for _ in range(BAND_H)]

    def free(self, x, y, w, h):
        return x + w <= BAND_W and y + h <= BAND_H and (y >= 128 or y + h <= 128) and \
            not any(self.busy[y + j][x + i] for j in range(h) for i in range(w))

    def take(self, x, y, w, h):
        for j in range(h):
            for i in range(w): self.busy[y + j][x + i] = True

    def place(self, w, h):
        for y in range(0, BAND_H - h + 1):
            for x in range(0, BAND_W - w + 1):
                if self.free(x, y, w, h): self.take(x, y, w, h); return x, y
        raise ValueError(f'no room in the band for a {w} x {h} tile')


def pack(sizes) -> list[tuple]:
    """Places for tiles (words, rows) in the band: first fit in one order after another (the
    tallest first, the largest, the widest, then fixed shuffles) until all fit."""
    import random
    n = len(sizes)
    orders = [sorted(range(n), key=lambda k: (-sizes[k][1], -sizes[k][0])),
              sorted(range(n), key=lambda k: -sizes[k][0] * sizes[k][1]),
              sorted(range(n), key=lambda k: (-sizes[k][0], -sizes[k][1]))]
    rng = random.Random(1)
    for _ in range(400):
        o = orders[0][:]
        rng.shuffle(o)
        orders.append(sorted(o, key=lambda k: -sizes[k][1] // 16))   # by height class, shuffled within
    for order in orders:
        band, spots = Band(), [None] * n
        try:
            for k in order: spots[k] = band.place(*sizes[k])
            return spots
        except ValueError:
            continue
    raise ValueError(f'no room in the band for {n} tiles ({sum(w * h for w, h in sizes)} of {BAND_W * BAND_H} halfwords)')


def band_of(t) -> tuple:
    x, y = t.image_xy
    return x % 64, y + (128 if x >= 64 else 0)


def tile_bytes(data: bytes, t) -> tuple[bytes, bytes]:
    clut = data[t.clut_at:t.clut_at + 2 * t.clut_w]
    image = data[t.image_at:t.image_at + t.words_w * 2 * t.h]
    return clut, image


def make_tim(entries) -> bytes:
    """TIMs from (bpp, clut xy, palette bytes, image xy, words, rows, pixel bytes)."""
    out = b''
    for bpp, (cx, cy), pal, (ix, iy), words, h, px in entries:
        out += struct.pack('<II', 0x10, 8 if bpp == 4 else 9)
        out += struct.pack('<I4H', 12 + len(pal), cx, cy, len(pal) // 2, 1) + pal
        out += struct.pack('<I4H', 12 + len(px), ix, iy, words, h) + px
    return out


def row_texels(m: bytes, tim: bytes, rows) -> np.ndarray:
    """The RGBA texels the rows' prims draw (each once), seen-through ones left out."""
    from PIL import Image, ImageDraw
    tiles = T.parse(tim)
    masks = {}
    for r in rows:
        c = F.row(m, r)[2]
        if c <= 2: continue
        for k, mat, uv in F.parse_c_ps1(G.block(m, c)):
            t = find_tile(tiles, mat, uv)
            ox, oy = band_of(t)
            n = 2 if t.bpp == 8 else 4
            im = masks.setdefault(t.index, Image.new('L', (t.words_w * n, t.h)))
            ImageDraw.Draw(im).polygon([(u - ox * n, v - oy) for u, v in uv], fill=255)
    px = [T.decode(tim, tiles[i])[np.array(im) > 0] for i, im in masks.items()]
    px = np.concatenate(px) if px else np.zeros((0, 4), np.uint8)
    return px[px[:, 3] > 0]


def prims_tiles(m: bytes, rows, tiles) -> set:
    use = set()
    for r in rows:
        c = F.row(m, r)[2]
        if c <= 2: continue
        for k, mat, uv in F.parse_c_ps1(G.block(m, c)):
            use.add(find_tile(tiles, mat, uv).index)
    return use


def find_tile(tiles, mat, uv):
    eight = bool(mat & 0x8000)
    clut = mat & 0x7fff
    sh = 1 if eight else 2
    xs, ys = [u >> sh for u, v in uv], [v for u, v in uv]
    hit = [t for t in tiles if (t.bpp == 8) == eight and (eight or ((t.clut_xy[1] << 6) | (t.clut_xy[0] >> 4)) == clut)
           and band_of(t)[0] <= min(xs) and max(xs) < band_of(t)[0] + t.words_w
           and band_of(t)[1] <= min(ys) and max(ys) < band_of(t)[1] + t.h]
    if len(hit) != 1: raise ValueError(f'material {mat:#x} UVs {uv}: {len(hit)} tiles')
    return hit[0]


def c_rebuild(b: bytes, fn, extra=()) -> bytes:
    """A prims c block with every prim's (material, UVs) through fn, `extra` prims (family,
    material, UVs) after each family's own."""
    prims = [(k,) + tuple(fn(mat, uv)) for k, mat, uv in F.parse_c_ps1(b)]
    prims = [p for k in range(4) for p in prims + list(extra) if p[0] == k]
    return c_build(prims)


def c_build(prims) -> bytes:
    mats, uvs, fams = [], [], [[], [], [], []]
    for k, m, nuv in prims:
        if m not in mats: mats.append(m)
        idx = []
        for u, v in nuv:
            if not (0 <= u < 256 and 0 <= v < 256): raise ValueError(f'UV {u},{v} off the band')
            w = u | v << 8
            if w not in uvs: uvs.append(w)
            idx.append(uvs.index(w))
        fams[k].append([mats.index(m)] + idx)
    if len(uvs) > 256 or len(mats) > 256: raise ValueError('more than 256 UVs or materials')
    out = struct.pack('<H', 2 + 2 * len(mats)) + b''.join(struct.pack('<H', m) for m in mats)
    out += struct.pack('<H', 2 + 2 * len(uvs)) + b''.join(struct.pack('<H', u) for u in uvs)
    for recs in fams: out += bytes([len(recs)]) + b''.join(bytes(r) for r in recs)
    return out + bytes(-len(out) % 4)


def graft_textures(g: G.Graft, head: bytes, head_tim: bytes, body: bytes, body_tim: bytes, keep_head,
                   face: bytes | None, paint_body=None, paint_head=None, weights=None,
                   share8=False, body_extra=()) -> tuple[bytes, bytes | None]:
    """The new .tim and .face: the head rows' tiles (keep_head: and the face expressions
    the .face names) and the body rows' tiles, every one placed again in the band (the
    tallest first), their prims' UVs and materials moved with them (into g). The head's
    tiles keep their palette slots (its 8-bit faces share one), the body's get free ones.
    paint_body / paint_head(tile index, RGBA) -> RGBA repaint a tile first (weights: tile index ->
    each texel's weight in its palette). share8: the body's 8-bit tiles take the head's 8-bit
    palette slot, and every 8-bit tile is put on one palette made again from them all (King:
    P2's trainers on P1's jaguar head's palette); without it an 8-bit body tile is refused.
    body_extra: body rows past the head's drawn with the body's tiles (King's tie on row 24)."""
    ht, bt = T.parse(head_tim), T.parse(body_tim)
    arms = getattr(g, 'arms', ARMS)
    body_rows = [r for r in range(1, HEAD_ROWS[0]) if r not in arms] + list(body_extra)
    head_rows = list(arms) + list(HEAD_ROWS)
    need_b = sorted(prims_tiles(body, body_rows, bt))
    need_h = sorted(set(keep_head) | prims_tiles(head, head_rows, ht))
    body8 = [i for i in need_b if bt[i].bpp != 4]
    head8 = sorted({ht[i].clut_xy for i in need_h if ht[i].bpp == 8})
    if body8 and not share8: raise ValueError("an 8-bit body tile (the 8-bit palette is the head's)")
    if body8 and len(head8) > 1: raise ValueError('the head has more than one 8-bit palette')
    if any(bt[i].clut_xy not in head8 for i in body8): raise ValueError("an 8-bit body tile on another palette slot than the head's")
    used_cluts = {ht[i].clut_xy for i in need_h}
    free_cluts = [(x, y) for y in (1, 2, 3) for x in range(0, 256, 16) if (x, y) not in used_cluts]
    groups = {}
    place = {}
    tiles = [('h', i, ht[i]) for i in need_h] + [('b', i, bt[i]) for i in need_b]
    spots = pack([(t.words_w, t.h) for _, _, t in tiles])
    for (side, i, t), (bx, by) in zip(tiles, spots):
        if side == 'b' and t.bpp == 8: groups.setdefault(('8', t.clut_xy), head8[0] if head8 else free_cluts.pop(0))
        elif side == 'b' and t.clut_xy not in groups: groups[t.clut_xy] = free_cluts.pop(0)
        clut = t.clut_xy if side == 'h' else groups[('8', t.clut_xy) if t.bpp == 8 else t.clut_xy]
        place[(side, i)] = (bx, by, clut)
    hbuf, bbuf = bytearray(head_tim), bytearray(body_tim)
    if paint_head: T.encode(hbuf, ht, {i: paint_head(i, T.decode(head_tim, ht[i])) for i in need_h})
    if paint_body: T.encode(bbuf, bt, {i: paint_body(i, T.decode(body_tim, bt[i])) for i in need_b}, weights)
    entries, image_at = [], {}
    for side, i, t in tiles:
        bx, by, clut = place[(side, i)]
        pal, px = tile_bytes(bytes(hbuf if side == 'h' else bbuf), t)
        xy = (bx + (64 if by >= 128 else 0), by % 128)
        image_at[(side, i)] = xy
        entries.append((t.bpp, clut, pal, xy, t.words_w, t.h, px))

    def mover(side, src_tiles):
        def fn(mat, uv):
            t = find_tile(src_tiles, mat, uv)
            ox, oy = band_of(t)
            bx, by, (cx, cy) = place[(side, t.index)]
            m = mat if t.bpp == 8 else (cy << 6) | (cx >> 4)
            k = 2 if t.bpp == 8 else 4
            return m, [(u + (bx - ox) * k, v + (by - oy)) for u, v in uv]
        return fn
    for side, model, rows, src in (('b', body, body_rows, bt), ('h', head, head_rows, ht)):
        for r in rows:
            c = F.row(model, r)[2]
            if c <= 2: continue
            # the head rows' own extra prims (the neck's seam: in the head's band) moved like the rest
            own = getattr(g, 'c_extra', {}).get(r, []) if side == 'h' else []
            extra = [(k,) + tuple(mover(side, src)(mat, uv)) for k, mat, uv in own]
            g.put(r, 2, c_rebuild(G.block(model, c), mover(side, src), extra))
    new_face = None
    if face:
        f = bytearray(face)
        if f[:4] != b'FACE': raise ValueError('not a .face')
        by_xy = {t.image_xy: t.index for t in ht}
        def moved(o):
            x, y = struct.unpack_from('<2H', f, o)
            i = by_xy.get((x, y))
            if i is None or ('h', i) not in image_at: raise ValueError(f'.face: no tile at {x},{y}')
            struct.pack_into('<2H', f, o, *image_at[('h', i)])
        moved(4)
        count = struct.unpack_from('<H', f, 14)[0]
        for e in range(count): moved(16 + 4 * e)
        new_face = bytes(f)
    out = make_tim(entries)
    if body8:                           # one 256-colour palette for the head's and the body's 8-bit tiles
        nt = T.parse(out)
        src = {k: (bytes(hbuf if side == 'h' else bbuf), t) for k, (side, i, t) in enumerate(tiles)}
        new = {k: T.decode(*src[k]) for k, t in enumerate(nt) if t.bpp == 8}
        buf = bytearray(out)
        T.encode(buf, nt, new)
        out = bytes(buf)
    return out, new_face
