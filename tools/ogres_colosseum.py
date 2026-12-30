"""Ogre's Colosseum: Tekken 3 arcade's unused arena, from the player's tekken3.zip.

Archive 30 of the board holds a whole stage no table points to (the stage
list's place 7 reads archive 36): 512 polygons and their textures. What it
lacks is made here: the floor under the fight (from its own flagstones), the
sky (data/bonus-stages/colosseum-sky.t3p), eight fire bowls and their light,
and the lightning of the Tekken 2 stages. Nothing of the ROM goes into git.
Distances in cm, y down, as in the pack's tiles.
"""
import argparse
import dataclasses
import struct
from pathlib import Path

import numpy as np
from PIL import Image

import takkle_towns as wh
from takkle_towns import g, packs

decode = g.decode
OUTPUT = wh.OUTPUT.with_name('ogres-colosseum.ast')
SKY = wh.HORIZON.with_name('colosseum-sky.t3p')
ARCHIVE = 30
# Textured Gouraud triangle with normals, only in this archive. The normals
# are not used, as the game does with those of its other TMD kinds.
LIT_GT3 = 0x34000609
GT3, GT4 = 0x35010809, g.GT4
# Baked light, 1 the texture's own colour: the stormy sky from above (dimmed
# where walls close it off), the pale breach in the clouds, the fires.
SKYLIGHT = np.array([.50, .53, .70])
BREACH = np.array([.38, .34, .29])
TO_BREACH = np.array([.22, -.72, -.66])
WARM = np.array([1.45, .74, .20])
FIRE_REACH = 640
# The paving darkens away from the fight (the arcade floor's own depth shade,
# FLOR's fog) and most at the walls' feet; only the fires light it there.
EDGE_FOG, EDGE = -66, .55
CENTRE = (110, -870)                    # the arena's middle; the fight is at the origin
BOWL_RING, NEAR_RING = 2560, 2030        # the near one before the rubble on the ruined side
FLAME_FRAMES = 32


def source(tekken3):
    """The archive's geometry and its TIMs."""
    arcade = decode.Arcade(tekken3, cache=False)
    raw = arcade.archive_files(ARCHIVE)
    before = dict(decode.KINDS), dict(decode.CULL_LAST)
    decode.KINDS[LIT_GT3] = ('GT3', 3, True, (), (4, 8, 0xC), (0x12, 0x16, 0x1A), 0x28)
    decode.CULL_LAST[LIT_GT3] = 2
    try:
        return decode.parse_geometry(raw[0]), decode.load_tims(raw[1:])
    finally:
        for table, old in zip((decode.KINDS, decode.CULL_LAST), before):
            table.clear()
            table.update(old)


def bowls():
    """(x, z) of the fire bowls: a ring before the arcades, two in each view."""
    out = []
    for k in range(8):
        a = np.pi/8 + k*np.pi/4
        ring = NEAR_RING if k > 4 else BOWL_RING
        out.append((round(CENTRE[0]+ring*np.cos(a)), round(CENTRE[1]+ring*np.sin(a))))
    return out


def facing(points):
    """The polygon's normal, on the side seen from the fight."""
    p = np.array(points, float)
    n = np.cross(p[1]-p[0], p[2]-p[0])
    n /= max(np.linalg.norm(n), 1e-6)
    return n if n @ (np.array([0,-150,0])-p.mean(0)) > 0 else -n


def light(point, normal, open_sky=1., sun=1.):
    """Vertex colour of a face there: open_sky its share of the sky, sun of the breach."""
    p, n = np.array(point,float), np.array(normal,float)
    total = SKYLIGHT*(1.40+.60*n[1])*open_sky + BREACH*max(0, n @ TO_BREACH)*sun
    reach, glow = FIRE_REACH, 1.
    if n[1] < -.99 and p[1] > -5:
        # Their glow ends where the floor under the fight begins.
        reach *= 1.4
        glow = np.interp(max(abs(p[0]),abs(p[2])), [1200,1750], [0,1])
        wall = 2900-np.hypot(p[0]-CENTRE[0], p[2]-CENTRE[1])
        total = total*EDGE*np.interp(wall, [0,450], [.4,1])
    for x,z in bowls():
        to = np.array([x,-215,z])-p
        d = max(np.linalg.norm(to), 1)
        total = total + glow*WARM*np.exp(-(d/reach)**2)*(.55+.45*max(0, n @ to/d))*(.45+.55*open_sky)
    return tuple(int(v) for v in np.rint(128*total).clip(6,255))


def blocked(origins, rays, triangles, reach):
    """How near (0 at reach, 1 touching) the first triangle is, per ray."""
    a, e1, e2 = (t.astype(np.float32) for t in triangles)
    out = np.zeros(len(origins), np.float32)
    for k in range(0, len(origins), 1500):
        o, d = origins[k:k+1500,None].astype(np.float32), rays[k:k+1500,None].astype(np.float32)
        h = np.cross(d, e2[None])
        det = (h*e1).sum(-1)
        det = np.where(np.abs(det) < 1e-3, np.inf, det)
        s = o-a
        u = (s*h).sum(-1)/det
        q = np.cross(s, e1[None])
        v = (d*q).sum(-1)/det
        t = (q*e2).sum(-1)/det
        t = np.where((u >= 0) & (v >= 0) & (u+v <= 1) & (t > 4), t, np.inf).min(1)
        out[k:k+1500] = np.clip(1-t/reach, 0, 1)
    return out


def shade(faces):
    """Vertex colours of (points, normal) faces, their shadows on each other."""
    tris = np.array([[f[a],f[b],f[c]] for f,_ in faces for a,b,c in ((0,1,2),(1,3,2))[:len(f)-2]], float)
    tris = tris[:,0], tris[:,1]-tris[:,0], tris[:,2]-tris[:,0]
    where = [(np.array(p,float), n, np.mean(f,0)) for f,n in faces for p in f]
    normals = np.array([n for _,n,_ in where])
    # Just off the face and inside its corner.
    starts = np.array([p+.04*(m-p)+6*n for p,n,m in where])
    count = 28
    k = np.arange(count)+.5
    up, turn = 1-2*k/count, k*np.pi*(1+5**.5)
    ball = np.stack([np.sqrt(1-up**2)*np.cos(turn), up, np.sqrt(1-up**2)*np.sin(turn)],1)
    rays = normals[:,None]+.98*ball[None]           # cosine-weighted about the normal
    rays /= np.linalg.norm(rays,axis=-1,keepdims=True)
    hit = blocked(np.repeat(starts,count,0), rays.reshape(-1,3), tris, 700).reshape(-1,count)
    open_sky = np.clip(1-1.25*hit.mean(1), .24, 1)**1.35
    suns = TO_BREACH+np.array([[0,0,0],[.12,0,0],[-.12,0,0],[0,.1,.08],[0,-.1,-.08]])
    suns = suns/np.linalg.norm(suns,axis=1,keepdims=True)
    dark = blocked(np.repeat(starts,5,0), np.tile(suns,(len(starts),1)), tris, 1e5).reshape(-1,5)
    sun = 1-(dark > 0).mean(1)
    colours = iter([light(p,n,o,b) for (p,n,_),o,b in zip(where,open_sky,sun)])
    return [tuple(next(colours) for _ in f) for f,_ in faces]


def mend(prim):
    """Two of the archive's polygons miss their texture, and show a piece of
    the next ones in the wrong colours: an arch of the first storey (the floor
    in its place) and a ruined window on top. Their palettes tell which
    picture each should have."""
    us = [u for u,_ in prim.uv]
    if min(us)//64 == max(us)//64:
        return prim
    if prim.clut == 98 << 6 | 624 >> 4:         # the arch at 48, 640
        first, last, top = 192, 255, 128
    elif prim.clut == 99 << 6 | 672 >> 4:       # the window at 64, 896
        first, last, top = 63, 0, 128
    else:
        raise ValueError(f'unknown stray texture, palette {prim.clut}')
    return dataclasses.replace(prim, uv=((first,top),(first,top+63),(last,top),(last,top+63)))


def underlay(geo):
    """The archive's paving has a hole of 20 x 20 m, where the floor of the
    fight goes. That one moves with the fighters in steps, and shows the edge
    of the hole when it is off its middle: the same slabs fill it, below it."""
    corner = lambda v: tuple(round(c/500)*500 for c in (v[0],v[2]))
    slabs = {}
    for prim, verts in [(p,t.verts) for t in geo.tiles for p in t.prims]:
        points = [verts[i] for i in prim.idx]
        if len(points) == 4 and not any(p[1] for p in points):
            x, z = np.min([corner(p) for p in points],0)
            slabs.setdefault((x % 1000, z % 1000), (prim, [(a-x,b-z) for a,b in map(corner,points)]))
    size = geo.tile_size
    for x in range(-1000,1000,500):
        for z in range(-1000,1000,500):
            prim, shape = slabs[x % 1000, z % 1000]
            tile = geo.tiles[16*((z+250+8*size)//size)+(x+250+8*size)//size]
            assert tile.layer_b or not tile.prims
            tile.layer_b = True         # OT B 1021, behind the fight's floor
            tile.verts += [(x+a,0,z+b) for a,b in shape]
            n = len(tile.verts)
            tile.prims.append(dataclasses.replace(prim, idx=(n-4,n-3,n-2,n-1)))


def arena(geo):
    """Gouraud polygons with baked light and shadow; the paving in quarters
    for it. Returns the colour of the paving around the fight."""
    made, backs = [], []
    for tile in geo.tiles:
        for prim in map(mend, tile.prims):
            points = np.array([tile.verts[i] for i in prim.idx])
            uv = np.array(prim.uv)
            if prim.clut == 98 << 6 | 640 >> 4:
                # The overgrown parapet: the sky came through the clear rows
                # over its grass, no stand reaches below them. Its own stone behind.
                backs.append((tile, prim, list(points), list(np.maximum(uv,[0,208]))))
            if len(points) == 4 and not points[:,1].any():
                # corners a b / c d of the quad, halved both ways
                def at(table, i, j):
                    a,b,c,d = table.astype(float)
                    return np.rint((a*(2-i)*(2-j)+b*i*(2-j)+c*(2-i)*j+d*i*j)/4)
                for j,i in np.ndindex(2,2):
                    turn = [(i,j),(i+1,j),(i,j+1),(i+1,j+1)]
                    made.append((tile, prim, [at(points,*t) for t in turn], [at(uv,*t) for t in turn]))
            else:
                made.append((tile, prim, list(points), list(uv)))
    made += backs                       # last in their tiles: drawn first
    colours = shade([(points,facing(points)) for _,_,points,_ in made])
    verts, around = {}, []
    for tile in geo.tiles:
        tile.prims = []
    for (tile,prim,points,uv),colour in zip(made,colours):
        known = verts.setdefault(id(tile), {})
        idx = tuple(known.setdefault(tuple(int(v) for v in p), len(known)) for p in points)
        n = len(idx)
        tile.prims.append(decode.Prim(GT4 if n == 4 else GT3, 'GT4' if n == 4 else 'GT3', idx,
                                      tuple(tuple(int(v) for v in t) for t in uv), prim.clut, prim.tpage, colour))
        around += [c for p,c in zip(points,colour) if abs(p[1]) < 3 and max(abs(p[0]),abs(p[2])) < 1300]
    for tile in geo.tiles:
        tile.verts = list(verts.get(id(tile), {}))
    assert around
    return np.median(np.array(around),0)/128/EDGE


def original_textures(vr, tims, geo):
    """The archive's textures and palettes at their arcade place, those drawn."""
    used = np.zeros((1024,1024), bool)
    for prim in (p for t in geo.tiles for p in t.prims):
        x, y = (prim.tpage & 15)*64, (prim.tpage >> 4 & 1)*256 + (prim.tpage >> 11 & 1)*512
        shift = 1 if prim.tpage >> 7 & 3 else 2
        us, vs = zip(*prim.uv)
        used[y+min(vs):y+max(vs)+1, x+(min(us) >> shift):x+(max(us) >> shift)+1] = True
    pictures, palettes = {}, set()
    for tim in tims:
        x, y, w, h, raw = tim['image']
        cx, cy, cw, ch, colours = tim['clut']
        picture = np.frombuffer(raw[:2*w*h], '<u2').reshape(h,w)
        palette = np.frombuffer(colours[:2*cw*ch], '<u2').reshape(ch,cw)
        shown = used[y:y+h,x:x+w].any()
        pictures[x,y] = (picture, palette)
        # The floor's pictures are all wanted for the paving under the fight.
        if not shown and tim['bpp'] == 4:
            continue
        vr.v[y:y+h,x:x+w] = picture
        vr.rects.append(('image',x,y,w,h,tim['bpp']))
        vr.block(x,y,w,h)
        if (cx,cy) not in palettes:
            palettes.add((cx,cy))
            vr.v[cy:cy+ch,cx:cx+cw] = palette
            vr.rects.append(('clut',cx,cy,cw,ch,tim['bpp']))
    return pictures


def rgb(pictures, x, y):
    """One of the archive's textures in colour."""
    words, palette = pictures[x,y]
    bits = 8 if palette.size == 256 else 4
    idx = np.stack([words >> bits*k & (1 << bits)-1 for k in range(16//bits)],-1).reshape(words.shape[0],-1)
    return g.rgb_of(palette.reshape(-1)[idx])


def paving(fl, vr, pictures, tint):
    """The four flagstone pictures (5 m each) again under the fight, finer.

    The arcade's near floor has twice the texels of its paving, four times
    near the camera: the slabs' edges get broken and the moss its grain."""
    rng = np.random.default_rng(30)
    y, x = np.mgrid[0:256,0:256]

    def noise(size):
        cells = np.pad(rng.normal(0,1,(size,size)), 2, mode='wrap')
        big = Image.fromarray(cells.astype('f')).resize([(size+4)*256//size]*2, Image.Resampling.BICUBIC)
        edge = 2*256//size
        return np.asarray(big)[edge:edge+256,edge:edge+256]

    cells = {}
    for k in range(4):
        stone = rgb(pictures, 0, 576+64*k)
        u = np.clip((x+.5)/4-.5 + .55*noise(64)+.35*noise(32), 0, 63)
        v = np.clip((y+.5)/4-.5 + .55*noise(64)+.35*noise(32), 0, 63)
        i, j = np.floor(u).astype(int), np.floor(v).astype(int)
        i1, j1 = np.minimum(i+1,63), np.minimum(j+1,63)
        a, b = (u-i)[...,None], (v-j)[...,None]
        soft = lambda t: t*t*(3-2*t)
        a, b = soft(soft(a)), soft(soft(b))
        big = (stone[j,i]*(1-a)+stone[j,i1]*a)*(1-b)+(stone[j1,i]*(1-a)+stone[j1,i1]*a)*b
        grain = 1+.10*noise(128)+.07*noise(64)+.05*rng.normal(0,1,(256,256))
        big = big*grain[...,None]*tint
        matrix = np.array([[-4,0,-3,1],[2,-2,3,-1],[-3,1,-4,0],[3,-1,2,-2]])
        big = np.clip(big+matrix[y%4,x%4,None]+.5, 5, 248).astype(np.uint8)
        for r,c in np.ndindex(2,2):
            part = Image.fromarray(big[128*r:128*r+128,128*c:128*c+128])

            def words(pic):
                pal, idx = g.sixteen(np.asarray(pic))
                return g.pack_floor_words(*vr.picture(idx, pal))
            cells[k,r,c] = (words(part.resize((64,64), Image.Resampling.BOX)),
                            [words(part.crop((i,j,i+64,j+64))) for j in (0,64) for i in (0,64)])
    # Five pictures a side make the 25 m the floor wraps at. No equal neighbours.
    keys = [[(c+2*r) % 5 % 4 if (c+2*r) % 5 < 4 else (r+1) % 4 for c in range(5)] for r in range(5)]
    cell = lambda r,c: cells[keys[r//2][c//2],r%2,c%2]
    fl.cells = [[cell(r,c)[0] for c in range(10)] for r in range(10)]
    fl.halves = [[cell(r//2,c//2)[1][2*(r%2)+c%2] for c in range(20)] for r in range(20)]
    fl.unique = [[1]*10 for _ in range(10)]
    fl.kind, fl.fog = 0, EDGE_FOG
    # The arcade's own reach, 12.5 m: past it the paving shows the fires' light.
    fl.verts = [(max(-12500,min(12500,x)), max(-12500,min(12500,z))) for x,z in fl.verts]


# Turned so that the temple's hill stands in the breach beside the gate.
SKY_WIDTH, SKY_ROWS, SKY_JOIN, SKY_TURN = 1280, 6, 160, 0         # and a row of hills below


def even_cells(pic):
    """The sky in 16 colours a cell without its cells showing: each one's
    colours are steps of brightness over the cell and a margin round it, so
    that neighbours can both show what crosses their border, dithered between
    the steps the console really has (5 bits a channel)."""
    pic = np.clip(.80*pic+.20*(pic @ [.30,.59,.11])[...,None]+[1,3,6], 5, 248)
    margin = 24
    wide = np.pad(np.pad(pic,((0,0),(margin,margin),(0,0)),mode='wrap'),((margin,margin),(0,0),(0,0)),mode='edge')
    y, x = np.mgrid[0:64,0:64]
    threshold = (wh.BAYER[y%4,x%4]+.5)/16
    grey = np.array([.30,.59,.11])
    out = np.empty_like(pic)
    for r in range(0,pic.shape[0],64):
        for c in range(0,pic.shape[1],64):
            around = wide[r:r+64+2*margin,c:c+64+2*margin].reshape(-1,3)
            bright = around @ grey
            steps = np.linspace(*np.percentile(bright,[.2,99.8]),16)
            near = np.abs(bright[:,None]-steps[None])
            weight = np.exp(-(near/max(steps[1]-steps[0],1.5))**2)+1e-9
            colours = (weight.T @ around)/weight.sum(0)[:,None]
            colours = np.unique(g.rgb_of(g.bgr555(colours)),axis=0).astype(float)
            colours = colours[np.argsort(colours @ grey,kind='stable')]
            level = colours @ grey
            cell = pic[r:r+64,c:c+64] @ grey
            above = np.clip(np.searchsorted(level,cell),1,len(level)-1) if len(level) > 1 else np.zeros_like(cell,int)
            below = np.maximum(above-1,0)
            part = (cell-level[below])/np.maximum(level[above]-level[below],1e-6)
            out[r:r+64,c:c+64] = colours[np.where(part > threshold,above,below)]
    return out.astype(np.uint8)


def storm_sky(base, vr):
    """The panorama, its ends joined, and its lit skies. Three times round:
    60 cells a turn move with the walls (600 pixels a radian, as the far
    background's screen is), where the arcade's usual 40 lag behind them."""
    with wh.picture(SKY) as image:
        strip = np.asarray(image.convert('RGB').resize((SKY_WIDTH+SKY_JOIN,SKY_ROWS*64), Image.Resampling.LANCZOS))
    pic = np.roll(wh.wrap_strip(strip,SKY_WIDTH), SKY_TURN, axis=1)
    # The picture ends in the hills: on they go, mirrored and darker, a row
    # more, so that no camera sees past it over the low walls.
    fade = np.linspace(1,.55,64)[:,None,None]
    pic = np.concatenate([pic, pic[:-65:-1]*fade])
    pic = even_cells(pic.astype(float))
    fb = g.far_background(dict(degrees=48,yoff=-106,pitch=88), base, pic, vr)
    assert fb.ring == 3*fb.cols
    skies = g.bolt_skies(dict(lightning=dict(bolts=[[1010,300],[230,290],[560,305]], variants=[0,1,2,1,0,2], smooth=True,
                                             lit=[1.6,1.6], horizon=9999, tint=[12,14,22], seed=30)), pic, fb, vr)
    return fb, skies


def lightning(st, skies, storm):
    """FARV, LGHT and THND as the Tekken 2 stages have them. The flashes and
    thunder are the player's TTT stage 4's; without it the sky stays calm."""
    if storm is None:
        return []
    reloc = g.pack.Relocation(st)
    farv = struct.pack('<2H',len(skies),0)
    for desc,cluts in skies:
        farv += b''.join(struct.pack(f'<{len(r)}H',*r) for r in desc)
        farv += b''.join(struct.pack(f'<{len(r)}H',*[reloc.clut(c) for c in r]) for r in cluts)
    return [(b'FARV',farv), *packs.storm_like(storm.read_bytes()).items()]


def flames():
    """A looping fire: hot gas simulated on the picture's own grid (carried by
    its flow, rising, cooling), its last frames over into the first. The
    colours are light added on what is behind, 0 none, so no outline."""
    ramp = np.array([(10,2,0),(22,5,1),(38,9,2),(56,15,3),(78,23,5),(102,33,7),(126,45,10),(150,59,14),
                     (174,75,20),(194,93,28),(212,113,38),(226,134,52),(238,156,70),(246,178,94),(252,202,126)],float)
    h, w = 80, 64
    rng = np.random.default_rng(5)
    y, x = np.mgrid[0:h,0:w].astype(float)
    kx, ky = np.meshgrid(2*np.pi*np.fft.fftfreq(w),2*np.pi*np.fft.fftfreq(h))
    k2 = kx**2+ky**2
    k2[0,0] = 1
    heat, vx, vy = np.zeros((h,w)), np.zeros((h,w)), np.zeros((h,w))

    def carried(field, bx, by):
        bx, by = np.clip(bx,0,w-1.001), np.clip(by,0,h-1.001)
        i, j = bx.astype(int), by.astype(int)
        a, b = bx-i, by-j
        return (field[j,i]*(1-a)+field[j,i+1]*a)*(1-b)+(field[j+1,i]*(1-a)+field[j+1,i+1]*a)*b

    phase = rng.uniform(0,2*np.pi,(7,2))
    warm_up, over, each, dt = 160, 10, 5, .42
    pictures = []
    for step in range(warm_up+each*(FLAME_FRAMES+over)):
        # Embers along the bowl, each breathing in its own time.
        bed, now = np.zeros((h,w)), step*dt
        for n,(p,q) in enumerate(phase):
            place = 13.5+6*n+2.5*np.sin(.13*now+p)
            level = (.62+.5*np.sin((.23+.06*n)*now+q))*np.exp(-((place-31.5)/19)**2)
            bed += max(level,0)*1.25*np.exp(-((x-place)/4.5)**2-((y-(h-6))/4.5)**2)
        heat = np.maximum(heat, np.clip(bed,0,1.1))
        vy -= dt*.30*heat
        vx += dt*.0105*(31.5-x)*np.clip(heat*2,0,1)     # drawn in as it rises
        curl = np.gradient(vy,axis=1)-np.gradient(vx,axis=0)
        gy, gx = np.gradient(np.abs(curl))
        size = np.hypot(gx,gy)+1e-3
        vx += dt*.55*gy/size*curl
        vy -= dt*.55*gx/size*curl
        fx, fy = np.fft.fft2(vx), np.fft.fft2(vy)
        div = (kx*fx+ky*fy)/k2
        vx, vy = np.fft.ifft2(fx-kx*div).real, np.fft.ifft2(fy-ky*div).real
        calm = 1-dt*(.05+.25*np.clip((10-y)/10,0,1))    # the grid wraps: still at the top
        vx, vy = vx*calm, vy*calm
        back = x-dt*vx, y-dt*vy
        heat, vx, vy = carried(heat,*back), carried(vx,*back), carried(vy,*back)
        heat = np.clip(heat-dt*(.012+.030*heat*heat+.018*(h-y)/h),0,None)
        if step >= warm_up and (step-warm_up) % each == 0:
            pictures.append(heat[h-67:h-3].copy())
    frames = []
    margin = np.clip(np.minimum(x,63-x)[:64]/6,0,1)*np.clip(y[:64]/8,0,1)
    for f in range(FLAME_FRAMES):
        t = min(f/over,1)
        now = pictures[f]*t+pictures[f+FLAME_FRAMES]*(1-t) if f < over else pictures[f]
        level = np.clip(now*margin*1.22,0,1)**1.15*15
        level = np.floor(level+(wh.BAYER[(y[:64]%4).astype(int),(x[:64]%4).astype(int)]+.5)/16)
        frames.append(np.clip(level,0,15).astype(np.uint16))
    return [0]+[0x8000 | int(c) for c in g.bgr555(ramp)], frames


def fires(vr, pictures):
    """The bowls' textures, and the two flames' animation records."""
    arch = rgb(pictures,32,960)
    block = np.asarray(Image.fromarray(arch[2:18,4:36].astype(np.uint8)).resize((64,64),Image.Resampling.BICUBIC),float)
    block = 74*block.mean((0,1))/block.mean()+.45*(block-block.mean((0,1)))
    block[[21,22,43,44]] *= .62         # three courses, their joints staggered
    for top,left in ((0,31),(23,15),(23,47),(45,31)):
        block[top:top+20,left:left+2] *= .66
    block[[0,1,62,63]] *= .6
    block[:,[0,1,62,63]] *= .6
    pal, idx = g.sixteen(wh.ordered(block.clip(0,255)))
    textures = {'block': [vr.picture(idx,pal)]}
    y, x = np.mgrid[0:64,0:64]
    iron = (46+24*np.sin(x*np.pi/63)+7*np.random.default_rng(8).normal(0,1,(64,64)))[...,None]*[1.0,.86,.78]
    iron[:9] = iron[:9]*1.5+[42,18,2]
    pal, idx = g.sixteen(wh.ordered(iron.clip(0,255)))
    textures['iron'] = [vr.picture(idx,pal)]
    colours, frames = flames()
    textures['fire'], records = [], []
    clut = None
    for start in (0,13):
        order = [(k+start) % FLAME_FRAMES for k in range(FLAME_FRAMES)]
        at = vr.reserve(1)
        px, py, clut = vr.picture(frames[order[0]], colours if clut is None else None, at=at, clut=clut)
        textures['fire'].append((px,py,clut))
        records.append(struct.pack(f'<4s8H{FLAME_FRAMES}H',b'ANIM',px,py,16,64,3,FLAME_FRAMES,FLAME_FRAMES,0,*order)
                       + b''.join(wh.packed(frame) for frame in frames))
    return textures, records


def fire_bowl(x, z, var):
    """Pedestal, iron bowl and flame, turned to the fight. Nearest part first."""
    out = -np.array([x,z])/np.hypot(x,z)            # towards the fight
    side = np.array([out[1],-out[0]])

    def point(s, y, t):
        p = np.array([x,z])+s*side+t*out
        return round(p[0]), round(y), round(p[1])

    faces = []

    def quad(tex, corners, tint=None, v=0):
        ring = np.array(corners)[[0,1,3,2]]
        mid = ring.mean(0)
        normal = np.cross(ring[1]-ring[0],ring[3]-ring[0])
        n = facing(corners)
        return faces.append(dict(tex=tex,var=v,rows=(0,63),corners=corners,normal=normal,mid=mid,
                                 colors=[tint or light(p, n, .35 if p[1] > -10 else .8) for p in corners]))

    sides = 6
    rim = [(78*np.cos(a),78*np.sin(a)) for a in np.arange(sides+1)*2*np.pi/sides]
    for (s0,t0),(s1,t1) in zip(rim,rim[1:]):
        quad('iron',[point(s0,-172,t0),point(s1,-172,t1),point(.42*s0,-128,.42*t0),point(.42*s1,-128,.42*t1)])
    for turn in (1,-1):                 # one side of each, the other is culled
        quad('fire',[point(-100*turn,-440,0),point(100*turn,-440,0),point(-100*turn,-158,0),point(100*turn,-158,0)],(128,)*3,var)
    corner = [(-62,62),(62,62),(62,-62),(-62,-62),(-62,62)]
    for (s0,t0),(s1,t1) in zip(corner,corner[1:]):
        quad('block',[point(s0,-128,t0),point(s1,-128,t1),point(s0,0,t0),point(s1,0,t1)])
    quad('block',[point(-62,-128,-62),point(62,-128,-62),point(-62,-128,62),point(62,-128,62)])
    middle = np.array([x,0,z])
    for i,f in enumerate(faces):
        # Outward faces in the engine's winding (as the walls: 0, 1, 2 clockwise seen from the front).
        away = (f['mid']-middle)*[1,0,1]
        if i == len(faces)-1:
            away = np.array([0,-1,0])
        if f['tex'] != 'fire' and f['normal'] @ away > 0:
            f['corners'] = [f['corners'][k] for k in (1,0,3,2)]
            f['colors'] = [f['colors'][k] for k in (1,0,3,2)]
    return faces


def add_fires(geo, textures):
    size = geo.tile_size
    for i,(x,z) in enumerate(bowls()):
        tile = geo.tiles[16*((z+8*size)//size)+(x+8*size)//size]
        verts = {v:k for k,v in enumerate(tile.verts)}
        front = []
        for f in fire_bowl(x,z,i%2):
            idx = tuple(verts.setdefault(c,len(verts)) for c in f['corners'])
            px, py, (cx,cy) = textures[f['tex']][f['var']]
            u, v = (px & 63)*4, py & 255
            # The flame's own edge: a pixel in, or the next picture shows.
            a, b = (1,62) if f['tex'] == 'fire' else (0,63)
            made = g.AddedPrim if f['tex'] == 'fire' else decode.Prim
            front.append(made(GT4,'GT4',idx,((u+a,v+a),(u+b,v+a),(u+a,v+b),(u+b,v+b)),cy << 6 | cx >> 4,
                                     px >> 6 | (py & 0x100) >> 4 | (py & 0x200) << 2 | (0x20 if f['tex'] == 'fire' else 0),
                              tuple(f['colors'])))
        tile.verts, tile.prims = list(verts), front+tile.prims


def build(out=OUTPUT, tekken3=None, storm=None):
    tekken3 = tekken3 or packs.tekken3_zip()
    if tekken3 is None:
        raise SystemExit("Ogre's Colosseum: no tekken3.zip")
    geo, tims = source(tekken3)
    underlay(geo)
    tint = arena(geo)
    st, vr = wh.stage_base()
    vr.block(640, 896, 384, 128)        # whole pages for the palettes, off Unknown's wolf
    pictures = original_textures(vr, tims, geo)
    textures, records = fires(vr, pictures)
    paving(st.floor, vr, pictures, tint)
    st.farbg, skies = storm_sky(st.farbg, vr)
    add_fires(geo, textures)
    assert max(len(t.verts) for t in geo.tiles) <= 256
    st.geo = geo
    st.stage = st.farbg.stage = st.floor.stage = 234
    # The arcade's own palettes stay as they are, so no 256-colour pass here.
    st.vram, st.rects, st.patches, st.objects, st.rot_table = vr.v, vr.rects, [], [], None
    out.parent.mkdir(parents=True, exist_ok=True)
    g.pack.save(st, out)
    g.add_sections(out, [(b'T2AN',struct.pack('<I',len(records))+b''.join(records)), *lightning(st,skies,storm or packs.storm_pack())])
    data = out.read_bytes()
    assert not packs.on_wolf(data) and packs.font_place(data)
    print(out, len(data), 'quads', sum(len(t.prims) for t in geo.tiles), 'textures', sum(r[0] == 'image' for r in st.rects))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path, default=OUTPUT)
    cli.add_argument('--tekken3', type=Path)
    args = cli.parse_args()
    build(args.out, args.tekken3)
