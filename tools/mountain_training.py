"""Mountain Training Grounds. Sprite dimensions and positions in centimetres."""
import argparse
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import takkle_towns as wh
from takkle_towns import g

OUTPUT = wh.OUTPUT.with_name('mountain-training-grounds.ast')
SOURCES = tuple(wh.DINER.with_name(f'mountain-{name}.t3p')
                for name in ('sky', 'earth', 'props', 'kit', 'granite', 'shrubs'))


def mountains(base, vr):
    with wh.picture(SOURCES[0]) as source:
        strip = wh.wrap_strip(np.array(source.resize((1440,320))), 1280)
    sky = wh.sky_dither(strip)
    own = {}
    for j in range(5):
        row = sky[64*j:64*j+64]
        pair = np.concatenate((row[:,-64:],row[:,:64]),axis=1)
        pal, idx = g.few(pair.reshape(-1,3),16)
        for c, values in zip((19,0),np.split(idx.reshape(64,128),2,axis=1)):
            own[j,c] = pal, values.astype(np.uint16)
    fb = g.far_background(dict(degrees=72, yoff=-6, pitch=130),base,sky,vr,own=own)
    for table in (fb.desc, fb.cluts, fb.cell_xy):
        for row in table:
            row *= 2
    fb.cols *= 2
    assert fb.cols == fb.ring
    return fb


# The dusk, painted on every vertex: 128 leaves a texture as it is. Low sun
# from one side, violet shade from the other, both deeper towards the ground.
SUN = np.array([-.88,-.47])
SHADE_LOW, SHADE_HIGH = np.array([54.,50,84]), np.array([102.,100,134])
SUN_LOW, SUN_HIGH = np.array([112.,82,80]), np.array([184.,136,92])
# The fight floor has no colours of its own: the engine shades its vertices
# by their depth past the fighters, 128 less this much times the ramp (0 to
# 127, about 1 cm a step). With the usual ramp the cells close to the camera
# showed an edge in the game: this one starts 3 m behind the fighters and is
# full before the wall.
FLOOR_DUSK = -58
FLOOR_RAMP = bytes(round(127*t*t*(3-2*t)) for t in np.clip((np.arange(1024)-300)/600,0,1))


def dusk(p, out, height):
    """The colour of vertex p, whose surface looks along out (x, z), height
    0 at its foot to 1 at its top."""
    x,_,z = p
    across = np.dot((x,z),SUN)/2000                     # where in the stage
    facing = np.dot(out,SUN)/max(np.hypot(*out),1e-6)     # which way it looks
    lit = float(np.clip(.44+.30*across+.42*facing,0,1))
    height = float(np.clip(height,0,1))**.7
    low, high = SHADE_LOW+(SUN_LOW-SHADE_LOW)*lit, SHADE_HIGH+(SUN_HIGH-SHADE_HIGH)*lit
    return low+(high-low)*height


LITTERS = 3             # ways the leaves lie on each of the floor's four pictures


def litter(earth, leaves, places, rng):
    """earth with a leaf lying at each place, and where the leaves are."""
    pic = Image.fromarray(earth).convert('RGBA')
    ink = Image.new('RGBA',pic.size)
    for u,v in places:
        n = int(rng.integers(8,12))                 # 2 cm to a texel
        leaf = leaves[int(rng.integers(2))].resize((n,n),Image.Resampling.LANCZOS)
        leaf = leaf.rotate(int(rng.integers(360)),Image.Resampling.BICUBIC,expand=True)
        shade = Image.new('RGBA',leaf.size,(34,22,26,0))
        shade.putalpha(leaf.getchannel('A').point(lambda a: a*.6))
        rgb = np.array(leaf)
        rgb[:,:,:3] = (rgb[:,:,:3]*rng.uniform(.62,.95)).astype(np.uint8)
        # Over the edge a leaf goes on at the other side, as the earth does.
        for x in (u,u-pic.width):
            for y in (v,v-pic.height):
                if x+leaf.width+1 > 0 and y+leaf.height+1 > 0:
                    for what,d in ((shade,1),(Image.fromarray(rgb),0)):
                        layer = Image.new('RGBA',pic.size)
                        layer.paste(what,(x+d,y+d))
                        pic.alpha_composite(layer)
                        if not d:
                            ink.alpha_composite(layer)
    return np.asarray(pic)[:,:,:3], np.asarray(ink)[:,:,3]


def courtyard(fl, vr):
    with wh.picture(SOURCES[1]) as source:
        dirt = np.asarray(source.resize((256,256)),float)
    dirt = (dirt * [.86,.78,.85] + [4,1,7]).clip(0,255).astype('uint8')
    rng = np.random.default_rng(3)
    with wh.picture(SOURCES[3]) as kit:
        leaves = [kit.crop((u,610,u+540,1210)) for u in (60,691)]
    # Some leaves lie across the cells' edges: the same in every litter.
    dirt, shared = litter(dirt,leaves,rng.integers(0,256,(14,2)).tolist(),rng)

    def words(pic, ink):
        # The leaves have five colours of their own beside the earth's eleven.
        pic, leaf = wh.ordered(np.asarray(pic)), np.asarray(ink) > 110
        idx = np.zeros(leaf.shape,np.uint16)
        pal, idx[~leaf] = g.few(pic[~leaf],11)
        own, values = g.few(pic[leaf],5) if leaf.any() else ([0x0421]*5,[])
        idx[leaf] = np.asarray(values,np.uint16)+11
        return g.pack_floor_words(*vr.picture(idx,pal+own))

    tiles = {}
    for r,c,k in np.ndindex(2,2,LITTERS):
        box = np.s_[128*r:128*r+128,128*c:128*c+128]
        pic, ink = litter(dirt[box],leaves,rng.integers(2,110,(8,2)).tolist(),rng)
        pic, ink = Image.fromarray(pic), Image.fromarray(np.maximum(ink,shared[box]))
        tiles[r,c,k] = [words(pic.resize((64,64)),ink.resize((64,64)))] + [
            words(pic.crop(cut),ink.crop(cut)) for cut in ((x,y,x+64,y+64) for y in (0,64) for x in (0,64))]
    lie = rng.integers(0,LITTERS,(10,10))
    cell = lambda r,c: tiles[r%2,c%2,int(lie[r,c])]
    fl.cells = [[cell(r,c)[0] for c in range(10)] for r in range(10)]
    fl.halves = [[cell(r//2,c//2)[1+2*(r%2)+c%2] for c in range(20)] for r in range(20)]
    fl.unique = [[1]*10 for _ in range(10)]
    fl.kind, fl.fog = 0, FLOOR_DUSK


# The stage is layered as Eddy's in the arcade: the fight floor stays bare,
# and from 10 m out a separate ring of ground lies round it. Every sprite
# stands on that ring, each kind in a depth layer of its own. The ring's
# edge is Law's: an upright wall of dark rock with a broken top, but lower.
# As in Law's ending it rises to bluffs in places, one under the statue.
PITCH = 280
# Layer -> (tile ring that carries it, OT slot: 15 is drawn first).
LAYERS = {'ground': (3,15), 'wall': (2,3), 'trees': (7,8), 'landmark': (6,7),
          'rocks': (5,6), 'rail': (4,5), 'props': (2,3)}
BANK = ((1000,26), (1320,27), (1650,29), (2250,32))    # radius, height
# Bearing and half-width in degrees, extra height in cm.
BLUFFS = ((-19,30,42), (62,24,26), (128,30,38), (205,24,24), (272,34,44))
STEPS = 48
# The wall rises this far over the terrace: like the rocks of Tekken 1's
# Acropolis it hides the feet of the railing and the joint behind it.
COVER = 36


def bank_height(x, z):
    """Height of the terrace as drawn: straight between its STEPS bearings."""
    def ridge(k):
        a = 2*np.pi*k/STEPS
        height = np.interp(np.hypot(x,z),*zip(*BANK)) * (1 + .08*np.sin(3*a+.7) + .05*np.sin(5*a))
        for bearing,half,extra in BLUFFS:
            away = abs((360*k/STEPS-bearing+180)%360-180)/half
            height += extra*min(1,max(0,1.6*(1-away)))**1.3
        return height
    step = np.arctan2(x,z)/(2*np.pi)*STEPS
    k = np.floor(step)
    return float(ridge(k) + (ridge(k+1)-ridge(k))*(step-k))


def wall_radius(a):
    return 1040 + 26*np.sin(5*a+.4) + 14*np.sin(9*a+2)


def layer_tile(layer, x, z):
    """The tile of the layer's ring in the direction of (x,z)."""
    ring = LAYERS[layer][0]
    k = (ring+.5)*PITCH / max(abs(x),abs(z))
    c,r = (min(7+ring+1,max(7-ring,int(v*k//PITCH)+8)) for v in (x,z))
    assert max(abs(2*r-15),abs(2*c-15))//2 == ring
    return 16*r + c


def bank_textures(vr):
    """The terrace: the floor's earth, darker, with fallen leaves."""
    with wh.picture(SOURCES[1]) as source:
        earth = np.asarray(source.convert('RGB').resize((320,160)),float)
    earth = wh.wrap_strip(earth[:128],256)*[.70,.62,.68]
    pic = Image.fromarray(earth.clip(0,255).astype('uint8')).convert('RGBA')
    rng = np.random.default_rng(42)
    with wh.picture(SOURCES[3]) as kit:
        leaves = [kit.crop((u,610,u+540,1210)) for u in (60,691)]
    for _ in range(40):
        n = int(rng.integers(5,9))
        leaf = leaves[int(rng.integers(2))].resize((n,max(3,n*2//3)),Image.Resampling.LANCZOS)
        leaf = leaf.rotate(int(rng.integers(360)),expand=True)
        u,v = int(rng.integers(256)), int(rng.integers(2,118))
        for shift in (0,-256):
            if u+shift > -leaf.width:
                layer = Image.new('RGBA',pic.size)
                layer.paste(leaf,(u+shift,v))
                pic.alpha_composite(layer)
    pal, idx = g.sixteen(wh.ordered(np.asarray(pic)[:,:,:3]))
    idx = np.asarray(idx).reshape(128,256).astype(np.uint16)
    return [vr.picture(idx[64*j:64*j+64,64*i:64*i+64],pal) for j in range(2) for i in range(4)]


def wall_textures(vr):
    """Eight pictures round of cleft rock, 1 m high. A low wall shows their top."""
    width,height = 2048,256
    with wh.picture(SOURCES[4]) as granite:
        faces = [np.asarray(granite.convert('RGB').crop(box).resize((width//2+128,height),
                                                                    Image.Resampling.LANCZOS),float)
                 for box in ((45,560,955,785),(110,440,770,605))]
        boulder = granite.crop((1084,75,1705,500))
        boulder = boulder.crop(boulder.getbbox())
    # Two stretches of the crag, blended into each other at both ends, with
    # its broad evening light taken out so that no length stands apart.
    t = np.linspace(0,1,128)[None,:,None]
    rock = np.concatenate([part[:,:-128] for part in faces],axis=1)
    for k in (0,1):
        rock[:,k*width//2:k*width//2+128] = faces[k-1][:,-128:]*(1-t) + faces[k][:,:128]*t
    tiled = Image.fromarray(np.concatenate([rock]*3,axis=1).clip(0,255).astype('uint8'))
    broad = np.asarray(tiled.filter(ImageFilter.GaussianBlur(90)),float)[:,width:2*width]
    rock += .8*(broad.mean((0,1))-broad)
    strip = Image.fromarray(rock.clip(0,255).astype('uint8')).convert('RGBA')
    pixels = np.array(strip)
    y,x = np.indices((height,width))
    top = 18 + sum(a*np.sin(2*np.pi*k*x/width+p) for k,a,p in ((3,5,.4),(8,4,2.),(19,4,1.),(43,2,3.)))
    pixels[y < top,3] = 0
    strip = Image.fromarray(pixels)
    for u,h,flip in ((60,248,0),(1130,226,1)):
        rock = boulder.resize((round(h*1.55),h),Image.Resampling.LANCZOS)
        rock = rock.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else rock
        for shift in (0,width):
            layer = Image.new('RGBA',strip.size)
            layer.paste(rock,(u+shift,height+10-h))
            strip.alpha_composite(layer)
    small = np.asarray(strip.resize((512,64),Image.Resampling.LANCZOS)).astype(float)
    rgb, solid = small[:,:,:3], small[:,:,3] >= 128
    # Law's rock: dark, neutral, with hard lights along its clefts.
    gray = rgb @ [.30,.59,.11]
    gray = np.clip((gray-gray[solid].mean())*1.25+80,18,176)
    rgb = gray[...,None]*[1.01,.98,1.04] + .10*(rgb-rgb.mean(2,keepdims=True))
    pal, idx = g.few(wh.ordered(rgb).reshape(-1,3),15)
    idx = np.where(solid,idx.reshape(64,512)+1,0).astype(np.uint16)
    return [vr.picture(idx[:,64*i:64*i+64],[0]+pal) for i in range(8)]


def bank(faces):
    """The terrace and its wall."""
    def corner(r,a,y=None):
        x,z = r*np.sin(a), r*np.cos(a)
        return round(x), round(-bank_height(x,z) if y is None else y), round(z)

    def ink(colour, k=1):
        return tuple(int(v) for v in np.round(colour*k))

    def ground(p):
        # Flat ground takes the sky; it sinks into the dusk outwards.
        return ink(dusk(p,(0,0),np.interp(np.hypot(p[0],p[2]),(1000,2250),(.75,.12))))

    def rock(a, height, k=1):
        # The wall looks inwards, turned by its own bulges.
        (x0,z0),(x1,z1) = [(wall_radius(b)*np.sin(b),wall_radius(b)*np.cos(b)) for b in (a-.06,a+.06)]
        return ink(dusk(corner(wall_radius(a),a),(z0-z1,x1-x0),height),k)

    spans = ((1,None,1320,(16,63)), (0,1320,1650,(24,63)), (0,1650,2250,(0,24)))
    for i in range(STEPS):
        turn = [2*np.pi*k/STEPS for k in (i,i+1)]
        for row,near,far,rows in spans:
            corners = [corner(r or wall_radius(a),a) for r in (far,near) for a in turn]
            faces.append(dict(tex='bank',var=4*row+i%4,rows=rows,corners=corners,
                              colors=[ground(p) for p in corners],layer='ground'))
        edge = [corner(wall_radius(a),a) for a in turn]
        foot = [corner(wall_radius(a),a,0) for a in turn]
        # Solid earth behind the wall: its broken top must not open a view
        # below the terrace.
        faces.append(dict(tex='bank',var=4+i%4,rows=(40,63),corners=edge+foot,layer='ground',
                          colors=[tuple(v//2 for v in ground(p)) for p in edge+foot]))
        # As on Law's stage, a narrow shadow where the wall meets the floor.
        near = [corner(wall_radius(a)-20,a,-1) for a in turn]
        faces.append(dict(tex='foot',var=0,rows=(0,11),corners=foot+near,layer='ground',
                          colors=[(128,128,128)]*4))
        # The wall. Its lowest hand's breadth falls off into the dark.
        tops = [COVER-p[1] for p in edge]
        crest = [corner(wall_radius(a)+6,a,-top) for a,top in zip(turn,tops)]
        low = [corner(wall_radius(a)+1,a,-15) for a in turn]
        rows = [[min(62,round(v/1.7)) for v in (top-15,top)] for top in tops]    # 1.7 cm to a texel
        for corners,uv,shades in ((crest+low,[(0,1),(63,1),(0,rows[0][0]),(63,rows[1][0])],((.95,1),(.25,.85))),
                                  (low+foot,[(0,rows[0][0]),(63,rows[1][0]),(0,rows[0][1]),(63,rows[1][1])],((.25,.85),(0,.16)))):
            faces.append(dict(tex='wall',var=i%8,rows=(0,63),uv=uv,corners=corners,layer='wall',
                              colors=[rock(turn[n%2],*shades[n//2]) for n in range(4)]))


def layered_tiles(faces, textures):
    """Fill the 16 x 16 grid by layer, instead of by distance alone."""
    slots = dict(LAYERS.values())
    tiles = {}
    for f in faces:
        x,_,z = np.mean(f['corners'],0)
        tiles.setdefault(layer_tile(f['layer'],x,z),[]).append(f)
    geo = g.decode.Geometry(PITCH)
    most = 0
    for i in range(256):
        # One huge grid: every face of the tile falls into the same bucket.
        part,_ = g.tile_faces(tiles.get(i,[]),textures,10**6,slots=[0]*256)
        full = [t for t in part.tiles if t.prims]
        assert len(full) <= 1
        verts,prims = (full[0].verts,full[0].prims) if full else ([],[])
        ring = max(abs(2*(i//16)-15),abs(2*(i%16)-15))//2
        geo.tiles.append(g.decode.Tile(i,verts,prims,slot=slots.get(ring,1)))
        most = max(most,len(verts))
    return geo,dict(faces=len(faces),prims=sum(len(t.prims) for t in geo.tiles),dropped=0,most_vertices=most)


# The sprites the wind moves, and the reach of it in pixels of their source.
WIND = {'red': 7., 'gold': 7., 'jian': 30.}
WIND_FRAMES = 12
WIND_PERIOD = 15        # game frames each: a sway of 3 s


def grey(values, *filters):
    pic = Image.fromarray(np.asarray(values).clip(0,255).astype(np.uint8))
    for f in filters:
        pic = pic.filter(f)
    return np.asarray(pic,float)


def brightest(values, size):
    """The maximum of the size x size square round each pixel (Pillow's
    MaxFilter takes half a second a picture)."""
    half = size//2
    for axis in (0,1):
        pad = [(0,0),(0,0)]
        pad[axis] = half,half
        windows = np.lib.stride_tricks.sliding_window_view(np.pad(values,pad,mode='edge'),size,axis=axis)
        values = windows.max(-1)
    return values


def cutout(name, pic):
    """The sprite off its cream paper, as premultiplied colour and alpha
    (0..1). The sources' own alpha leaves the paper in the small gaps and as
    a pale rim: there the cover is how far a pixel falls below the paper's
    blue, and the paper's share is taken out of its colour."""
    rgba = np.array(pic.convert('RGBA')).astype(float)
    rgb, a = rgba[:,:,:3], rgba[:,:,3]
    h,w = a.shape
    y,x = np.indices((h,w))
    if name == 'leaves':            # already at its size, a few pixels each
        return np.dstack((rgb*a[...,None]/255,a))
    # The rim off: half clear is clear, and one pixel further in.
    cover = grey(((a-128)/.9).clip(0,127)*2,ImageFilter.MinFilter(3))/255
    if name not in ('red','gold','hall','rock'):
        return np.dstack((rgb*cover[...,None],255*cover))
    low = rgb.min(2)
    paper = np.maximum(grey(brightest(grey(low,ImageFilter.MedianFilter(3)),45),ImageFilter.GaussianBlur(14)),150)
    drop = ((paper-low-30)/45).clip(0,1)
    keyed = np.zeros((h,w),bool)
    if name in ('red','gold'):
        keyed[:] = y < (.72 if name == 'red' else .86)*h    # the crown and trunk, not the pale roots
    elif name == 'hall':
        keyed[:] = (y > .435*h) & (y < .80*h)
    elif name == 'rock':
        keyed[:] = (x > 385) & (y < 205)        # the bush against the sky
    cover = np.where(keyed,np.minimum(drop,(a/200).clip(0,1)),cover)
    ink = np.where(keyed[...,None],rgb-(1-cover[...,None])*paper[...,None],rgb*cover[...,None])
    if name == 'hall':
        # The balustrade: dark boards behind the lattice, whose bars are too
        # thin at this size to stand alone.
        board = np.zeros((h,w),bool)
        for x0,x1,y0 in ((49,166,356),(203,302,366),(340,456,356)):
            board |= (x >= x0) & (x < x1) & (y >= y0) & (y < 413)
        board &= (a > 100) | (y >= 400)
        ink += np.where(board,1-cover,0)[...,None]*[58,20,17]
        cover = np.where(board,1,cover)
    return np.dstack((ink.clip(0,255),255*cover))


def shifted(pic, dx, dy):
    """pic, each pixel taken from (dx, dy) away, bilinear."""
    h,w = dx.shape
    y,x = np.indices((h,w))
    sx,sy = (x+dx).clip(0,w-1.001), (y+dy).clip(0,h-1.001)
    x0,y0 = sx.astype(int), sy.astype(int)
    fx,fy = (sx-x0)[...,None], (sy-y0)[...,None]
    return ((pic[y0,x0]*(1-fx)+pic[y0,x0+1]*fx)*(1-fy) + (pic[y0+1,x0]*(1-fx)+pic[y0+1,x0+1]*fx)*fy)


def sway(name, pic):
    """The frames of the wind, a loop. A crown rustles where its leaves are
    dense, its trunk stands; the sword's tassel streams from its knot."""
    h,w = pic.shape[:2]
    y,x = np.indices((h,w))
    r,_,b,a = pic.transpose(2,0,1)
    reach, frames = WIND[name], []
    red = (a > 20) & (r-b > .38*a)
    if name == 'jian':
        tassel = (x > 226) & (y < 285) & ((x > 254) | (red & (y < 100)))
        cloth = pic*tassel[...,None]
        still = pic-cloth
        far = (np.hypot(x-232,y-28)/250).clip(0,1.2)
    else:
        soft = ImageFilter.GaussianBlur(16)
        # Leaves only: the bark is as opaque, but hardly red.
        leaf = grey(255*(red & (y < .80*h)),soft)/np.maximum(grey(a,soft),40)
        weight = leaf.clip(0,1)*(1.15-.6*y/h)
    for k in range(WIND_FRAMES):
        t = 2*np.pi*k/WIND_FRAMES
        if name == 'jian':
            wave = t-3.2*far
            frames.append(still+shifted(cloth,-reach*far**1.4*np.sin(wave)*.55,-reach*far**1.4*np.sin(wave+.5)))
        else:
            dx = np.sin(t-x/90-y/130) + .45*np.sin(2*t+x/37-y/29)
            dy = .5*np.sin(t+1.1-x/70) + .3*np.sin(2*t+y/33+x/51)
            frames.append(shifted(pic,reach*weight*dx,reach*weight*dy))
    return frames


def reduced(pic, width, height):
    """At the size of its cells: averaged premultiplied, so that no clear
    pixel's colour comes in, then sharpened a little."""
    bands = [np.asarray(Image.fromarray(pic[:,:,n].astype(np.float32)).resize((width,height),Image.Resampling.LANCZOS))
             for n in range(4)]
    alpha = bands[3].clip(0,255)
    rgb = np.dstack(bands[:3])/np.maximum(alpha,1)[...,None]*255
    return np.dstack((rgb,alpha)).clip(0,255).astype(np.uint8)


def scenery(vr):
    textures, sizes, trim, faces, records = {}, {}, {}, [], []

    def material(name, pic, cols, rows):
        # Every frame of the wind goes through the same steps; a cell's
        # frames share its palette, so only their pictures are uploaded.
        sizes[name] = cols, rows
        stills = sway(name,cutout(name,pic)) if name in WIND else [cutout(name,pic)]
        frames = [reduced(still,64*cols,64*rows) for still in stills]
        pixels = frames[0]
        if name in ('red','gold'):
            for frame in frames:
                frame[0,:,3] = 0
                frame[:,[0,-1],3] = 0
        if name in ('azalea','broom'):
            # Hold the leaves apart after the reduction: local contrast, and
            # the muted reds and golds of the maples behind.
            rgb = pixels[:,:,:3].astype(float)
            soft = np.asarray(Image.fromarray(pixels).convert('RGBa').filter(ImageFilter.GaussianBlur(2)).convert('RGBA'),float)
            rgb += .75*(rgb-soft[:,:,:3])
            rgb = .88*rgb + .12*(rgb @ [.30,.59,.11])[...,None]
            pixels[:,:,:3] = rgb.clip(4,250)
        textures[name] = []
        trim[name] = []
        for j,i in np.ndindex(rows,cols):
            cells = [frame[j*64:j*64+64,i*64:i*64+64] for frame in frames]
            masks = [cell[:,:,3] >= 128 for cell in cells]
            if not any(mask.any() for mask in masks):
                textures[name].append(None)
                trim[name].append(None)
                continue
            # A clear first or last row must not be sampled past its end:
            # rounding there shows a dotted line of the picture next in VRAM.
            trim[name].append((int(not all(m[0].all() for m in masks)),63-int(not all(m[-1].all() for m in masks))))
            inks = np.concatenate([wh.ordered(c[:,:,:3])[m] for c,m in zip(cells,masks)])
            step = max(1,len(inks)//4096)
            pal, values = g.few(inks[::step],15)
            if step > 1:
                shades, back = np.unique(inks,axis=0,return_inverse=True)
                near = ((shades[:,None].astype(float)-g.rgb_of(np.array(pal))[None])**2).sum(2).argmin(1)
                values = near[back.reshape(-1)]
            pictures = []
            for mask,own in zip(masks,np.split(values,np.cumsum([m.sum() for m in masks])[:-1])):
                idx = np.zeros((64,64),dtype=np.uint16)
                idx[mask] = own+1
                pictures.append(idx)
            x,y,clut = vr.picture(pictures[0],[0]+pal)
            textures[name].append((x,y,clut))
            if any((idx != pictures[0]).any() for idx in pictures):
                n = len(pictures)
                records.append(struct.pack(f'<4s8H{n}H',b'ANIM',x,y,16,64,WIND_PERIOD,n,n,0,*range(n))
                               + b''.join(wh.packed(idx) for idx in pictures))

    with wh.picture(SOURCES[2]) as atlas:
        material('buddha',atlas.crop((20,8,485,500)),3,3)
        material('hall',atlas.crop((516,6,1018,505)),4,4)
        material('red',atlas.crop((1024,5,1536,501)),4,3)
        material('gold',atlas.crop((0,517,508,1013)),3,3)
        material('rock',atlas.crop((508,570,1024,961)),3,2)
        material('rail',atlas.crop((1028,631,1533,917)),3,1)
    with wh.picture(SOURCES[4]) as granite:
        material('crag',granite.crop((0,0,1051,granite.height)),4,4)
        material('boulder',granite.crop((1075,70,1710,518)),3,2)
        material('scree',granite.crop((1056,585,granite.width,830)),3,1)
    with wh.picture(SOURCES[3]) as kit:
        material('jian',kit.crop((105,0,545,604)),1,2)
        material('staff',kit.crop((685,0,1240,604)),2,2)
        leaves = Image.new('RGBA',(64,64))
        for i,x in enumerate((60,691)):
            leaves.paste(kit.crop((x,610,x+540,1210)).resize((32,32)),(32*i,0))
        material('leaves',leaves,1,1)

    with wh.picture(SOURCES[5]) as shrubs:
        material('azalea',shrubs.crop((14,124,1140,676)),4,2)
        material('broom',shrubs.crop((1020,210,2160,676)),4,2)

    textures['bank'] = bank_textures(vr)
    textures['wall'] = wall_textures(vr)
    # The shadow at the wall's foot: solid, then dithered away over 11 rows.
    y,x = np.indices((64,64))
    solid = (y+.5)/11 + wh.BAYER[y%4,x%4]/16*.75 < 1
    textures['foot'] = [vr.picture(solid.astype(np.uint16),[0,int(g.bgr555(np.array([24,18,22])))]+[0]*14)]
    bank(faces)

    def sprite(name, layer, center, depth, width, height, side=0, bottom=0, flip=False, relief=0):
        cols, rows = sizes[name]
        spans = 2 if name in ('buddha','hall') else 1
        count = spans*cols

        def turn(u,v):
            return ((u,v),(v,-u),(-u,-v),(-v,u))[side]

        # A shallow, even bow: the outer strips no longer fold away.
        line = [turn(center+width*t/2,depth+relief*t*t) for t in np.linspace(-1,1,count+1)]
        ground = [bottom + bank_height(*p) - 2 for p in line]
        # Railings and rocks follow the slope. What must stay upright stands
        # on its lowest ground. Nothing hangs in the air.
        if layer in ('landmark','trees'):
            ground = [min(ground)]*(count+1)

        def vertex(i,j):
            x,z = line[i]
            return round(x), -round(ground[i]+height*(1-j/rows)), round(z)

        def light(i, j):
            # A flat picture, lit as the round thing it shows: its sides look
            # away from each other. Its top stands in the last sun.
            t = 2*i/count-1
            out = turn(np.sin(1.1*t),-np.cos(1.1*t))
            up = height*(1-j/rows)
            colour = dusk(vertex(i,j),out,.12+.88*min(1,up/min(520,max(height,170))))
            return tuple(int(v) for v in np.round(colour))

        for j,i in np.ndindex(rows,count):
            col = count-1-i if flip else i
            var = j*cols + col//spans
            if textures[name][var] is None:
                continue
            u = col%spans * (64//spans)
            uv = (u,u+64//spans-1)
            corners = [vertex(i+du,j+dv) for dv,du in np.ndindex(2,2)]
            faces.append(dict(tex=name,var=var,rows=trim[name][var],cols=uv[::-1] if flip else uv,
                              corners=corners,colors=[light(i+du,j+dv) for dv,du in np.ndindex(2,2)],layer=layer))

    # The two landmarks: broad and nearly flat, 16 m from the fight.
    sprite('buddha','landmark',-440,1640,690,600,relief=36)
    sprite('hall','landmark',560,1640,745,620,relief=40)
    sprite('red','trees',-960,2010,1090,900,flip=True)
    sprite('gold','trees',1060,2060,960,840)
    for x in (-790,-120):
        sprite('rock','rocks',x,1510,430,165,relief=40)
    for x in (-970,-686,-402,-118):
        sprite('rail','rail',x,1400,286,128)
    sprite('azalea','props',75,1240,232,114,relief=20)
    sprite('broom','props',285,1215,226,94,relief=20)
    sprite('scree','rocks',250,1500,300,92,relief=30)
    sprite('azalea','props',-890,1200,220,108,1,flip=True,relief=20)
    sprite('broom','props',850,1200,226,94,2,relief=20)
    sprite('staff','props',-455,1230,170,202)
    sprite('jian','props',610,1230,142,208)
    sprite('boulder','props',860,1200,250,147,flip=True,relief=34)
    sprite('scree','props',-690,1200,240,82,relief=28)
    for side in range(4):
        sprite('red','landmark',-1290,1560,1000,800,side,flip=bool(side%2))
        sprite('gold','trees',1400,1810,860,710,side,flip=bool(side%2))
        sprite('rock','rocks',1180,1360,500,244,side,relief=50)
        sprite('rock','rocks',-1180,1330,470,176,side,flip=True,relief=46)
        if side:
            for i in range(-3,3):
                sprite('rail','rail',i*284+142,1400,286,128,side)
            sprite('gold' if side==2 else 'red','trees',650 if side==3 else side*470-1000,1900,900,640,side)
            sprite('rock','rocks',860-side*420,1560,640,303,side,relief=60)
    sprite('crag','landmark',330,1780,1190,900,3,relief=90)
    sprite('scree','props',370,1210,480,136,3,relief=40)
    sprite('boulder','props',700,1200,240,165,3,relief=36)
    sprite('boulder','props',-590,1210,390,257,1,flip=True,relief=48)
    sprite('scree','props',-290,1200,260,81,1,relief=26)
    sprite('scree','props',590,1200,370,106,2,flip=True,relief=34)
    sprite('boulder','props',330,1200,155,103,2,relief=26)
    geo,stats = layered_tiles(faces,textures)
    return geo,stats,textures['leaves'][0],records


def build(out=OUTPUT):
    st, vr = wh.stage_base()
    st.tables.fog = FLOOR_RAMP
    courtyard(st.floor,vr)
    st.farbg = mountains(st.farbg,vr)
    st.geo, stats, (x,y,(cx,cy)), records = scenery(vr)
    wh.save_stage(st,vr,stats,out)
    # No loose leaves on the ground (they are in the floor's pictures), only
    # the falling ones, in Kyoto's breeze. Lengths in mm.
    page = (x >> 6) | (y & 0x100) >> 4 | (y & 0x200) << 2
    effect = struct.pack('<6h4xh2H4B6h',0,300,3800,3600,158,60,8,
                         page,g.pack.Relocation(st).clut(cy << 6 | cx >> 4),(x & 63)*4,y & 255,32,32,
                         32,500,4000,3600,128,150)
    g.add_sections(out,[(b'FTHR',effect),(b'T2AN',struct.pack('<I',len(records))+b''.join(records))])
    print(out,out.stat().st_size,stats)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path,default=OUTPUT)
    build(cli.parse_args().out)
