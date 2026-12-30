"""Build the BONUS stage from its PS1 concept textures, without game discs.

Run with the Expanded setup Python. The atlas contains 64px cells in row
order, left to right, with transparent pixels reserved for colour zero.
"""
from types import SimpleNamespace
import argparse
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import t2_remake_stage as g
import t2_remake_stages as packs
from bonus_pictures import path_of, picture


def night_palette(vr):
    """Choose up to 255 shared colours from the actual local CLUTs, reserving zero.

    Weighted farthest-point sampling keeps rare lights as well as many
    closely spaced values in the asphalt, sky and shadow ranges.
    """
    samples = np.concatenate([vr.v[y,x:x+w] for kind,x,y,w,h,_ in vr.rects if kind == 'clut'])
    words, counts = np.unique(samples[samples != 0], return_counts=True)
    # Additive ground lights need the PS1 blend bit, even on dim frames.
    # Reserve their ramp separately so opaque objects never acquire it.
    opaque = (words & 0x8000) == 0
    limit = 255 - int((~opaque).sum())
    words, counts = words[opaque], counts[opaque]
    colors = g.rgb_of(words)
    distance = np.full(len(words), np.inf)
    selected = []
    i = counts.argmax()
    for _ in range(min(limit,len(words))):
        selected.append(words[i])
        distance = np.minimum(distance, ((colors-colors[i])**2).sum(1))
        i = (distance*np.sqrt(counts)).argmax()
    return np.array(selected, dtype='<u2')


def night_inks(words, inks):
    words = np.asarray(words)
    rgb = g.rgb_of(words)
    error = ((rgb[...,None,:] - g.rgb_of(inks))**2).sum(-1)
    return np.where((words == 0) | (words & 0x8000 != 0), words, inks[error.argmin(-1)]).astype('<u2')


def ordered(rgb):
    """PS1 4x4 threshold pattern in texture space, before local quantisation."""
    matrix = np.array([[-4,0,-3,1], [2,-2,3,-1], [-3,1,-4,0], [3,-1,2,-2]])
    y,x = np.indices(rgb.shape[:2])
    # A single 5-bit intensity step across the threshold matrix. Preserve
    # tungsten highlights while cooling the black point of the film.
    gray = rgb @ np.array([.30,.59,.11])
    toned = .80*rgb + .20*gray[...,None] + [1,3,6]
    return np.clip(toned + matrix[y%4,x%4,None]+.5, 5, 248).astype(np.uint8)


def asphalt(fl, vr):
    """Unmarked wet asphalt at both resolutions of the wrapping fight floor."""
    rng = np.random.default_rng(42)
    # Remove the large lamp hotspots baked into the parking photo before
    # wrapping. Keep the aggregate, with a much fainter wash of reflected light.
    with picture(PARKING) as source:
        photo = source.crop((0,514,768,1024)).convert('RGB').resize((320,320))
    light = np.asarray(photo.filter(ImageFilter.GaussianBlur(10)), dtype=float)
    detail = np.asarray(photo, dtype=float) - light
    rgb = [39,38,44] + .55*detail.clip(-32,32) + .12*(light - light.mean((0,1)))
    rgb += rng.normal(0, 3, (320,320,1))
    for axis in (0,1):
        rgb = wrap_strip(rgb.swapaxes(1,axis), 256).swapaxes(1,axis)

    # Filter the complete 5 m repeat, then quantise both resolutions together.
    # A separate palette per quarter made even continuous reflections jump.
    near = rgb.clip(6,255).astype('uint8')
    far = near.reshape(128,2,128,2,3).mean((1,3))
    palette, indices = g.sixteen(np.vstack((ordered(near),ordered(far).reshape(64,256,3))))

    def pages(image):
        return [[g.pack_floor_words(*vr.picture(image[y:y+64,x:x+64], palette))
                 for x in range(0,len(image),64)] for y in range(0,len(image),64)]
    broad = pages(indices[256:].reshape(128,128))
    fine = pages(indices[:256])
    # The engine decrements the map row along +Z, but visits the two
    # subrows within a cell in increasing order.
    fl.cells = [[broad[-r%2][c%2] for c in range(10)] for r in range(10)]
    fl.halves = [[fine[(-2*(r//2)+r%2)%4][c%4] for c in range(20)] for r in range(20)]
    # This byte is the floor ordering offset from 1021. Values above 10
    # would draw asphalt over OT A (1010), cutting into wheels and posts.
    # Rank 1020 puts the floor over the buried hedge base (OT B, 1021).
    fl.unique = [[1]*10 for _ in range(10)]
    fl.kind, fl.fog = 0, 0


def flight(fb, vr, own, stride=2):
    """One jet circles the ring. Upload only the 12 scanlines it crosses.

    Each cell reuses its clear frame while the jet is elsewhere. The phase
    table includes the tail crossing the last-to-first cell boundary.
    """
    half = fb.cols // 2
    steps = fb.cols * 64 // stride
    jet = np.array([[int(k) for k in row] for row in (
        '0000000200000000000',
        '0000000220000000000',
        '0200000022000000000',
        '0220000002200000000',
        '0122222222222222200',
        '0011111111111111130',
        '0000000012100000000',
        '0000000121000000000',
        '0000001210000000000',
        '0000041000000000000',
   )], dtype=np.uint16)
    records = []
    for col in range(fb.cols):
        pal, idx = own[0, col % half]
        if col < half:
            x, y = fb.cell_xy[0][col]
        else:
            x, y, (cx, cy) = vr.picture(idx, pal)
            fb.desc[0][col] = g.cell_desc(x, y)
            fb.cluts[0][col] = cy << 6 | cx >> 4
            fb.cell_xy[0][col] = x, y
        band = idx[48:60]
        frames = [packed(band)]
        order = np.zeros(steps, dtype='<u2')
        for dx in range(-18, 64 + 80, stride):
            phase = ((col*64 + dx - 120)//stride) % steps
            row = band.copy()
            # Two trails from the engines. Distance is relative to the jet
            # even when the tail occupies the preceding texture page.
            for u in range(max(0, dx-79), min(64, dx+7)):
                age = dx + 6 - u
                level = 11 - age//22
                if age > 67 and (u*7 % 19) < age-67:
                    continue
                spread = 1 if age < 45 else 2
                row[6-spread, u] = row[6+spread, u] = level
            if dx < 64:
                span = row[1:11, max(dx,0):min(64,dx+19)]
                part = jet[:, max(0,-dx):min(19,64-dx)]
                show = (part > 0) & ((part != 4) | (phase*stride % 40 < 10))
                span[show] = part[show]+11
            order[phase] = len(frames)
            frames.append(packed(row))
        records.append(struct.pack('<4s8H', b'ANIM', x, y+48, 16, 12, 2*stride, steps, len(frames), 0)
                       + order.tobytes() + b''.join(frames))
    return records


def packed(idx):
    return sum(idx[..., i::4] << (4*i) for i in range(4)).astype('<u2').tobytes()


def traffic(sky, own):
    """Loop two lanes over the bridge. Only the eight rows above the rail move."""
    width = sky.shape[1]
    # Remove the painted cars from the road, keeping the guardrail and lamps.
    sprites = (
        ('0000000000000000','0000111111000000','0001222222100000',
         '0111111111111100','3111111111111140','0022000000022000'),
        ('0000000000000000','0000000000000000','0000111111000000',
         '0011222222111000','4111111111111130','0022000000022000'))
    lanes = np.zeros((128, 8, width), dtype=np.uint16)
    for lane, sprite in enumerate(sprites):
        rows = np.array([[int(v) for v in line] for line in sprite])
        yy, xx = np.nonzero(rows)
        # Sprite mark 3 trails in both lanes, mark 4 leads.
        inks = np.array([0, 11+lane, 13, 15, 14])
        for frame in range(128):
            for start in range(0, width, 256):
                offset = 2*frame if not lane else 104-2*frame
                lanes[frame, yy+2*lane, (start+offset+xx) % width] = inks[rows[yy, xx]]
    result = []
    for col in range(width//64):
        block = slice(col*64, (col+1)*64)
        palette, indices = g.few(sky[192:256, block].reshape(-1, 3), 11)
        palette += ([0x18ca,0x296b,0x0c63,0x3e97,0x14b3])
        base = indices.reshape(64,64).astype(np.uint16)
        cars = lanes[:, :, block]
        strip = np.where(cars, cars, base[6:14])
        base[6:14] = strip[0]
        own[3, col] = palette, base
        result.append(strip)
    return result


def wrap_strip(rgb, width):
    """Overlap the last and first lamp bays before cutting the texture pages."""
    extra = rgb.shape[1] - width
    t = np.linspace(0, 1, extra)[None,:,None]
    mix = t*t*(3-2*t)
    result = rgb[:,:width].copy()
    result[:,:extra] = rgb[:,width:]*(1-mix) + rgb[:,:extra]*mix
    return result


BAYER = np.array([[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]])


def highway_lights(band, own):
    """Dither in palette space so the bright halos survive 4-bit packing."""
    # Sodium lamps on the bridge, excluding cool office windows above.
    y,x = np.indices(band.shape[:2])
    hot = (y >= 46) & (band[:,:,0] > 232) & (band[:,:,1] > 148)
    halo = np.zeros_like(hot)
    for v,u in zip(*np.nonzero(hot)):
        dx = abs(x-u)
        halo |= np.minimum(dx,band.shape[1]-dx)**2 + (y-v)**2 < 15**2
    for col in range(band.shape[1]//64):
        block = slice(col*64,(col+1)*64)
        rgb = band[:,block]
        if (2,col) not in own:
            own[2,col] = g.sixteen(rgb)
        pal,indices = own[2,col]
        v,u = np.nonzero(halo[:,block])
        if not len(v):
            continue
        colors = g.rgb_of(np.asarray(pal))
        target = rgb[v,u].astype(float)
        # Interpolate between the closest swatch and the neighbour that
        # minimises residual colour error, with a penalty for speckling.
        near = ((colors-target[:,None])**2).sum(2).argmin(1)
        delta = colors-colors[near,None]
        residual = target[:,None]-colors[near,None]
        norm = (delta**2).sum(2)
        amount = np.clip((residual*delta).sum(2)/np.maximum(norm,1),0,1)
        cost = ((residual-amount[:,:,None]*delta)**2).sum(2)+.018*norm
        far = cost.argmin(1)
        threshold = (BAYER[v%4,u%4]+.5)/16
        indices[v,u] = np.where(amount[np.arange(len(v)),far] > threshold,far,near)


def sky_dither(rgb):
    # Centre the 4x4 Bayer thresholds on zero. Use panorama coordinates,
    # independent of the scrolling cloud UV and of individual 64px cells.
    y,x = np.indices(rgb.shape[:2])
    return np.clip(.80*rgb + .20*(rgb @ [.30,.59,.11])[...,None] + [1,3,6]
                   + (BAYER[y%4,x%4,None]-7.5)*.5, 5,248).astype(np.uint8)


def skyline(base, vr):
    """Reuse the city textures across the ring, with one moon in the full turn."""
    width = 1280
    with picture(HORIZON) as image:
        # Keep the skyline below the moving sky. Extend the treeline behind
        # the fence for high cameras looking past the edge of the floor.
        sky = np.empty((448, width, 3), dtype=np.uint8)
        for start,end,top,bottom in ((0,64,0,162),(64,128,162,362),
                                     (128,192,362,545),(192,256,545,724)):
            # First and last streetlights lie about 1830 source pixels apart.
            band = image.crop((0,top,image.width,bottom)).resize((1520,end-start))
            sky[start:end] = wrap_strip(np.asarray(band),width)
        sky[256:] = np.asarray(image.crop((0, 681, image.width, image.height)).resize((width, 192)))[::-1]
        clouds = wrap_strip(np.asarray(image.crop((700,76,2100,236)).resize((760,64)),float),640)
    sky[256:] = sky[256:] * np.linspace(1, .40, 192)[:, None, None]
    with picture(PARKING) as source:
        gravel = np.asarray(source.crop((0,514,768,1024)).resize((320,192)),float)
    gravel = wrap_strip(gravel,256)*.54 + [5,6,9]
    blend = np.clip(np.arange(192)/26,0,1)[:,None,None]
    sky[256:,:256] = sky[255:256,:256]*(1-blend)+gravel*blend
    # Darken the upper cloud deck, fading to the city haze at the horizon.
    sky[:136] = sky[:136] * np.linspace([.48,.57,.72], [1,1,1],136)[:,None,:]
    sky = sky_dither(sky)
    # The upper strip contains only cloud banks. Match its edges and
    # translate it horizontally, with no vertical motion or deformation.
    clouds -= np.median(clouds, axis=1, keepdims=True)
    y, x = np.indices((64, width))
    fade = np.sin(np.pi*np.clip((y-22)/19,0,1))**2
    distance = np.hypot(x-255, (y-31)*.82)
    moon = distance < 11
    glow = np.exp(-distance/18)*np.sin(np.pi*y/63)**2 * np.clip((63-abs(x-255))/16,0,1)
    crater = np.random.default_rng(42).normal(0, 10, x.shape)
    frames, lunar = [], []
    for frame in range(32):
        a = frame*np.pi/31
        u = (x[0]-14*np.cos(a)) % 640
        left = np.floor(u).astype(int)
        cloud = clouds[:,left] + (clouds[:,(left+1)%640]-clouds[:,left])*(u-left)[None,:,None]
        rgb = sky[64:128] + cloud * (fade * 2.25)[..., None]
        frames.append(rgb.clip(0, 255).astype('uint8'))
        lit = rgb + glow[...,None]*(1+.10*np.cos(3*a)*fade[...,None])*[71,78,94]
        lit[moon] = np.array([195,202,210]) + crater[moon,None]*1.3 + 9*np.cos(4*a)*fade[moon,None]
        lit -= cloud * (glow*fade)[...,None] * 1.8
        lunar.append(lit[:, 192:320].clip(0, 255).astype('uint8'))

    def encode(strip, palette=None):
        if palette is None:
            palette = g.sixteen(strip[::8, ::2, ::2].reshape(64, 64, 3))[0]
        colours = g.rgb_of(np.array(palette)).astype('f')
        idx = ((strip[..., None, :].astype('f') - colours)**2).sum(-1).argmin(-1).astype('<u2')
        return palette, idx

    frames = np.asarray(frames)
    common = g.few(frames[::8,::3,::5].reshape(-1,3),16)[0]
    strips = [encode(frames[:, :, i:i+64],common) for i in range(0, width, 64)]
    own = {(1, c): (pal, idx[0]) for c, (pal, idx) in enumerate(strips)}
    for col in range(width//64):
        cell = sky[:64, col*64:col*64+64]
        pal, values = g.few(cell.reshape(-1, 3), 8)
        trail = [0x28c5,0x3107,0x3949,0x418b]
        aircraft = [0x1862,0x41ac,0x675a,0x14d6]
        own[0, col] = pal + trail + aircraft, values.reshape(64,64).astype(np.uint16)
    lanes = traffic(sky, own)
    for row, count in ((0,8),(2,16),(3,11)):
        band = sky[row*64:row*64+64]
        pair = np.concatenate((band[:,-64:],band[:,:64]),axis=1)
        pal,indices = g.few(pair.reshape(-1,3),count)
        for i,c in enumerate((width//64-1,0)):
            values = indices.reshape(64,128)[:,64*i:64*i+64].astype(np.uint16)
            suffix = own[row,c][0][count:] if row != 2 else []
            if row == 3:
                lanes[c] = np.where(lanes[c]>=11,lanes[c],values[6:14])
                values[6:14] = lanes[c][0]
            own[row,c] = pal + suffix, values
    highway_lights(sky[128:192], own)
    cfg = dict(degrees=72, yoff=-6, pitch=130)
    fb = g.far_background(cfg, base, sky[:256], vr, own=own)
    trees = g.far_background(cfg, base, sky[256:,:256], vr)
    for field in ('desc','cluts','cell_xy'):
        getattr(fb,field).extend(row * (fb.cols//trees.cols) for row in getattr(trees,field))
    fb.kinds.extend(trees.kinds)
    fb.rows += trees.rows
    fb.bottom_rgb = trees.bottom_rgb
    targets = [(fb.cell_xy[1][c], idx) for c, (_, idx) in enumerate(strips)]
    for table in (fb.desc, fb.cluts, fb.cell_xy):
        for row in table:
            row.extend(row)
    fb.cols *= 2
    assert fb.cols == fb.ring
    for i in range(2):
        pal, idx = encode(np.asarray(lunar)[:, :, i*64:i*64+64])
        u, v, (cx, cy) = vr.picture(idx[0], pal)
        fb.desc[1][3+i] = g.cell_desc(u, v)
        fb.cluts[1][3+i] = cy << 6 | cx >> 4
        fb.cell_xy[1][3+i] = u, v
        targets.append(((u, v), idx))
    # Sample fewer distinct frames while keeping each loop's duration.
    def cycle(x, y, frames, period, stride):
        frames = frames[::stride]
        n, height, _ = frames.shape
        return (struct.pack(f'<4s8H{n}H', b'ANIM', x, y, 16, height, period*stride,
                            n, n, 0, *range(n)) + packed(frames))

    order = [*range(1,32),*range(30,-1,-1)]
    records = [struct.pack('<4s8H62H',b'ANIM',u,v+22,16,20,12,len(order),32,0,*order)
               + packed(idx[:,22:42]) for (u,v),idx in targets]
    records.extend(flight(fb, vr, own, 4))
    for col, strip in enumerate(lanes):
        u, v = fb.cell_xy[3][col]
        records.append(cycle(u, v+6, strip, 4, 2))
    return fb, records


def chain_link():
    """Tileable diamond mesh. PS1 colour zero leaves the skyline visible."""
    y, x = np.indices((64, 64))
    idx = np.zeros((64, 64), dtype=np.uint16)
    idx[(x+y) % 8 == 0] = 1
    idx[(x-y) % 8 == 0] = 2
    idx[:, :3] = [3, 4, 1]
    idx[:3, :] = np.array([5, 2, 1])[:, None]
    idx[-1, :] = 3
    return idx, [0, 0x18a4, 0x2948, 0x1062, 0x398b, 0x4a0f] + [0]*10


def light_records(st, lights, inks=None):
    """Only update 16-colour palettes. Each circuit has its own irregular dips."""
    reloc = g.pack.Relocation(st)
    cycles = {
        'open': [0]*14 + [1, 2, 0, 1, 0, 2] + [0]*19 + [1, 0, 1],
        'sign': [0]*9 + [1, 2, 1] + [0]*16 + [2, 0, 1, 0],
        'west': [0]*8 + [1, 2, 1, 0, 1] + [0]*12 + [1, 1, 0],
        'east': [0]*18 + [2, 1, 0, 2, 1] + [0]*10 + [1, 0, 0],
    }
    for circuit, pictures in lights.items():
        order = cycles[circuit]
        for _, _, (cx, cy) in pictures:
            pal = st.vram[cy, cx:cx+16]
            rgb = g.rgb_of(pal).astype(float)
            r, green, b = rgb.T
            pool = bool((pal & 0x8000).any())
            if pool:
                lit = pal != 0
            elif circuit == 'open':
                lit = ((b > 130) & (b > green*1.25)) | ((r > 170) & (r > green*1.7) & (b > 45))
                if inks is not None:
                    lit = ((b >= 112) & (b > r*1.12)) | ((r >= 128) & (r > green*1.6) & (b >= 36))
            elif circuit == 'sign':
                lit = (r >= 130) & (green >= 85) & (green > b*1.7)
            else:
                lit = (r >= 125) & (green >= 50)
            if not lit.any():
                continue
            frames = [pal.astype('<u2').tobytes()]
            for factor in (.73, .31):
                dim = pal.copy()
                if pool:
                    dim = pal[np.rint(np.arange(16)*factor).astype(int)]
                else:
                    dim[lit] = g.bgr555(rgb[lit]*factor)
                    if inks is not None:
                        dim = night_inks(dim, inks)
                frames.append(dim.astype('<u2').tobytes())
            clut = reloc.clut(cy << 6 | cx >> 4)
            yield (struct.pack('<4s8H', b'ANI2', (clut & 63)*16, clut >> 6,
                               16, 1, 5, len(order), 3, 0)
                   + struct.pack(f'<{len(order)}H', *order) + b''.join(frames))


# Percentages measured on the keyed side photographs. One station for
# each bumper, windscreen edge and roof corner. The third value is the
# inset in cm at the top edge (glass leans in, lower doors stay wide).
BODY = {
    'pickup': ((0,59,5),(26,72,0),(39,98,11),(52,99,11),(54,71,0),(100,71,5)),
    'sedan':  ((0,62,7),(18,73,0),(35,97,13),(56,97,13),(73,69,0),(100,51,7)),
    'wagon':  ((0,49,6),(28,67,0),(44,92,12),(87,94,12),(96,66,2),(100,56,6)),
}
AXLES = {'pickup':(16,78), 'sedan':(26,82), 'wagon':(19,75)}
SILL = 19


def body_textures(name, source, texture):
    """Five opaque panels, plus two keyed strips below the rocker panels."""
    pixels = np.array(source)
    # Extend the last painted texel into transparent margins before
    # bilinear filtering. Never interpolate chroma green into the seams.
    for row in pixels:
        valid = np.flatnonzero(row[:,3] >= 128)
        if valid.size:
            row[:valid[0]] = row[valid[0]]
            row[valid[-1]+1:] = row[valid[-1]]
    for col in pixels.transpose(1,0,2):
        valid = np.flatnonzero(col[:,3] >= 128)
        if valid.size:
            col[:valid[0]] = col[valid[0]]
            col[valid[-1]+1:] = col[valid[-1]]
    pixels[:,:,3] = 255
    filled = Image.fromarray(pixels)
    def xy(u,h):
        return source.width*u/100, source.height*(1-h/100)
    panels = []
    for (a,ha,_),(b,hb,_) in zip(BODY[name],BODY[name][1:]):
        # Keep the sheet rectangular. GT4's two affine triangles sample
        # the same straight door line even where the roof is sloping.
        tile = filled.crop((*xy(a,max(ha,hb)),*xy(b,SILL))).resize((64,64))
        panels.append(texture(np.asarray(tile)))
    for u in AXLES[name]:
        tile = source.crop((*xy(u-9,SILL),*xy(u+9,0))).resize((64,64))
        panels.append(texture(np.asarray(tile)))
    return panels


def body_faces(name, point, half, panel, faces):
    """Use exactly the same world vertices for all adjoining panels."""
    stations = BODY[name]
    def edge(i, side, top):
        u,h,inset = stations[i]
        depth = half - (inset if top else (5 if i in (0,5) else 0))
        return point(u,h if top else SILL,side*depth)

    ends = name+'-ends'
    front = int(name == 'sedan')
    for i in range(5):
        for side in (-1,1):
            order = (i,i+1) if side < 0 else (i+1,i)
            panel([edge(j,side,top) for top in (True,False) for j in order],
                  name,i,(0,63),cols=(0,63) if side < 0 else (63,0))
            top = max(stations[i][1],stations[i+1][1])
            uv = [(63*(j-i),round(63*(top-stations[j][1])/(top-SILL))) for j in order]
            faces[-1]['uv'] = uv + [(u,63) for u,v in uv]
        roof = [edge(j,side,True) for side in (1,-1) for j in (i,i+1)]
        if i in (1,3):
            panel(roof,ends,front ^ (i==3),(0,21))
            faces[-1]['uv'] = ([(0,21),(0,0),(63,21),(63,0)] if i==1 else
                               [(63,0),(63,21),(0,0),(0,21)])
        else:
            row = 48 if name == 'pickup' and i == 4 else 16*list(BODY).index(name)
            panel(roof,'paint',0,(row,row+15),.88)
    for k,i in enumerate((0,5)):
        order = (1,-1) if k == 0 else (-1,1)
        panel([edge(i,side,top) for top in (True,False) for side in order],
              ends,front ^ k,(26,52),.98)

    for i,u in enumerate(AXLES[name]):
        for side in (-1,1):
            order = (u-9,u+9) if side < 0 else (u+9,u-9)
            panel([point(v,h,side*half) for h in (SILL,0) for v in order],
                  name,5+i,(0,63),cols=(0,63) if side < 0 else (63,0))
        for direction in (-1,1):
            panel([point(u+direction*5,h,-half+11+direction*v)
                   for h in (SILL,2) for v in (-10,10)],'paint',0,(48,63),.45)
    # Inset chassis visible between the tyres. Set it back from both
    # wheel faces, and keep the soft contact shadow under the axles.
    panel([point(u,h,half-22) for h in (SILL+2,5) for u in (10,90)],
          'contact',0,(25,38),.66,cols=(10,53))
    panel([point(u,1,d) for d in (half-3,3-half) for u in (4,96)],
          'contact',0,(0,63),.72)
    faces[-1]['under'] = True
    return faces


def vehicle_faces(name, left, radius, length, height, side, yaw, light):
    """Fixed world-space quads. NCLIP rejects the far side and the hidden end."""
    angle = np.deg2rad(yaw)
    sn, cs = np.sin(angle), np.cos(angle)
    half = 86 if name == 'pickup' else 79

    def point(u, h, depth):
        along = length * (u/100 - .5)
        x = round(left + length/2 + cs*along - sn*depth)
        z = round(radius + sn*along + cs*depth)
        a, b = [(x,z), (z,-x), (-x,-z), (-z,x)][side]
        return a, -round(height*h/100), b

    faces = []

    def panel(corners, tex, var, rows, shade=1., cols=(0,63)):
        faces.append(dict(corners=corners, tex=tex, var=var, rows=rows, cols=cols,
                          colors=[(round(light*shade),)*3]*4))

    return body_faces(name,point,half,panel,faces)


def vehicle_textures(vr, textures, texture, fleet):
    """Two 64px end views per car and one shared sheet of paint and bed liner."""
    # Sample glass and body independently so that neither includes the studio backdrop.
    boxes = {name: [(x,y,x+300,end,glass,body) for x in (896,1224)]
             for name,y,end,glass,body in [('pickup',74,340,143,156),
                                           ('sedan',419,650,479,494),
                                           ('wagon',722,976,797,808)]}
    with fleet.copy() as source:
        for name, pair in boxes.items():
            items = []
            for x0,y0,x1,y1,glass,body in pair:
                tile = Image.new('RGBA', (64,64))
                tile.paste(source.crop((x0+43,y0,x1-43,glass)).resize((64,22)), (0,0))
                tile.paste(source.crop((x0,body,x1,y1)).resize((64,38)), (0,26))
                pixels = np.array(tile)
                for line in pixels[:22]:
                    opaque = np.flatnonzero(line[:,3] >= 128)
                    if opaque.size:
                        line[:opaque[0]] = line[opaque[0]]
                        line[opaque[-1]+1:] = line[opaque[-1]]
                pixels[:22,:,3] = 255
                # Fill the keyed corners with the nearest bumper texel
                # so the front panel meets the side without a dark cut.
                for line in pixels[26:55]:
                    opaque = np.flatnonzero(line[:,3] >= 128)
                    if opaque.size:
                        line[:opaque[0]] = line[opaque[0]]
                        line[opaque[-1]+1:] = line[opaque[-1]]
                pixels[26:51,:,3] = 255
                items.append(texture(pixels))
            textures[name+'-ends'] = items

    y, x = np.indices((16,64))
    sheen = np.exp(-((y-3)/1.8)**2) + .4*np.exp(-((y-14)/1.7)**2)
    bands = [np.array(rgb) + sheen[...,None]*[36,34,32]
             for rgb in ((18,27,42),(57,21,26),(94,96,98))]
    bands.append(np.where((x%6 < 2)[...,None], [32,38,53], [12,16,24]))
    pal, idx = g.sixteen(np.vstack(bands))
    textures['paint'] = [vr.picture(idx, pal)]


def keyed(source):
    """Import a chroma-backed sheet before filtering the individual views."""
    pixels = np.array(source.convert('RGBA'))
    r,gc,b = pixels[:,:,:3].astype(float).transpose(2,0,1)
    pixels[gc > np.maximum(r,b)*1.3+18,3] = 0
    pixels[:,:,1] = np.minimum(gc, np.maximum(r,b)+7)
    return Image.fromarray(pixels)


SIGN = (256,128)                        # the pole sign's picture, 4 x 2 cells
SIGN_BOX = 40                           # each letter's box


def diner_signs(diner):
    """Keep the original lit metal and use only the glyphs as paint masks."""
    panels = np.array(diner.convert('RGBA'))
    surface = Image.fromarray(panels)
    front = surface.crop((15,110,1515,597)).resize((512,256))
    # Both words have six characters. The original's six backlit panels are
    # not equally wide: each is brought to SIGN_BOX here, its band between
    # the rails plain.
    band = np.linspace(panels[739:743,42:481,:3].mean(0),panels[810:814,42:481,:3].mean(0),67)
    # The tubes behind the middle of the band.
    band *= 1+.2*np.sin(np.linspace(0,np.pi,67))[:,None,None]
    panels[743:810,42:481,:3] = band.clip(0,255)
    clean = Image.fromarray(panels).crop((25,725,501,826))
    joints = [10,92,167,242,318,393,467]
    row = Image.new('RGBA',(SIGN[0],64))
    edge = (SIGN[0]-6*SIGN_BOX)//2
    pieces = [(0,joints[0],0,edge),(joints[6],476,SIGN[0]-edge,edge)]
    pieces += [(a,b,edge+i*SIGN_BOX,SIGN_BOX) for i,(a,b) in enumerate(zip(joints,joints[1:]))]
    for a,b,x,w in pieces:
        row.paste(clean.crop((a,0,b,101)).resize((w,64),Image.Resampling.LANCZOS),(x,0))
    # The lower rail faces down on the second row.
    sign = Image.new('RGBA',SIGN)
    sign.paste(row,(0,0))
    sign.paste(row.transpose(Image.Transpose.FLIP_TOP_BOTTOM),(0,64))

    def ink(pic):
        return pic.getchannel('R').point(lambda r: max(0,min(255,(150-r)*2)))

    with picture(WORDMARK) as logo:
        # Keep the waffle inside the fascia, with room for both rails.
        waffle = logo.crop((45,216,455,506)).resize((57,39), Image.Resampling.LANCZOS)
        front.alpha_composite(waffle,(55,15))
        # Letter extents exclude the black keylines of the supplied artwork.
        spans = [(483,584),(614,734),(761,872),(901,1011),(1049,1138),(1179,1268),
                 (1342,1442),(1470,1589),(1605,1735),(1754,1857),(1914,1955),(2014,2116)]
        for i,(l,r) in enumerate(spans):
            mask = ink(logo.crop((l,284,r,436)))
            line, col = divmod(i,6)
            for dst,cx,cy,h in ((front,132+col*28+line*181,34,32),
                                (sign,edge+col*SIGN_BOX+SIGN_BOX//2,32+64*line,40)):
                glyph = mask
                if dst is sign and i == 7:
                    glyph = ink(diner.crop((161,839,219,903))).point(lambda a: min(255,a*3//2))
                width = round((r-l)*h/152)
                shape = glyph.resize((width,h),Image.Resampling.LANCZOS)
                dst.paste((19,14,12,255),(cx-width//2,cy-h//2),shape)
    return front, sign


def photo_sheet(diner, hardware):
    sheet = Image.new('RGBA',(512,384))
    front, sign = diner_signs(diner)
    sheet.paste(front,(0,0))
    # A galvanised stem with a slim highlight and a weathered base.
    y,x = np.indices((64,64))
    metal = 20 + 40*np.exp(-((x-23)/12)**2) + 10*(y>56)
    pole = np.stack((metal*.90,metal,metal*1.04),axis=-1).astype('uint8')
    sheet.paste(Image.fromarray(pole),(384,256))
    shade = np.array(diner.crop((532,714,773,898)).transpose(Image.Transpose.FLIP_LEFT_RIGHT))
    shade[shade[:,:,:3].max(2)<16,3] = 0
    sheet.paste(Image.fromarray(shade).resize((64,64)),(448,256))
    # Continue the shaft into the mounting plate in the upper cell.
    sheet.paste(Image.fromarray(pole).resize((10,34)),(454,286))
    sheet.paste(Image.fromarray(pole).resize((10,64)),(7,320))
    sheet.paste(hardware.crop((1471,666,1515,919)).resize((64,64)),(448,320))
    return np.asarray(sheet), sign


# Two posts per side at the quarter points. The eastern driveway's
# first post stands beside the hinge, clear of the moving barrier.
LAMPS = [(side, -835 if side == 1 and u < 0 else u,
          {(0,590): 'east', (2,-590): 'west'}.get((side,u), 'steady'))
         for side in range(4) for u in (-590,590)]


def lot_point(side, u, v):
    return ((u,v), (v,-u), (-u,-v), (-v,u))[side]


def lamp_pools(vr, textures, lights):
    """Add amber light above the pavement but below the tyres and shadows."""
    y,x = np.indices((64,64))
    # Peak on the visible pavement just in front of the wheels. Fade
    # toward the fence more gradually than toward the fighting area.
    depth = (y-47) / np.where(y < 47, 47, 16)
    radius = ((x-31.5)/31.5)**2 + depth**2
    strength = 15*np.maximum(0,1-radius)**2
    idx = np.floor(strength + (BAYER[y%4,x%4]+.5)/16).astype(np.uint16)
    ramp = g.bgr555(np.arange(1,16)[:,None]*[6,4,1.8])
    textures['pool'] = []
    circuits = ('steady','east','west')
    for circuit in circuits:
        pic = vr.picture(idx, [0]+[int(c)|0x8000 for c in ramp])
        textures['pool'].append(pic)
        if circuit != 'steady':
            lights[circuit].append(pic)
    faces = []
    for side,u,circuit in LAMPS:
        # The lamp projects forward into the bay. Even the nearest texel
        # stays outside the 750 cm boundary of the fight.
        corners = []
        for v in (1200,752):
            for a in (u+35-234,u+35+234):
                x,z = lot_point(side,a,v)
                corners.append((x,0,z))
        faces.append(dict(tex='pool',var=circuits.index(circuit),added=True,
                          rows=(0,63),colors=[(128,)*3]*4,corners=corners))
    return faces


def parking_ring(paving, texture, textures):
    """Four strips around a clear 15 m square, all in scenery coordinates."""
    faces = []
    rng = np.random.default_rng(42)
    y, x = np.indices((64,64))
    road = np.asarray(paving.convert('RGB').resize((256,64)), dtype=float)
    textures['bays'] = []
    for side in range(4):
        def point(u, v):
            a, b = lot_point(side,u,v)
            return a, 0, b
        for i in range(4):
            # Two parallel dividers between the three long parked cars.
            # Leave the diner frontage and the eastern driveway open.
            marked = i in ((0,3) if side == 0 else (2,3) if side == 1 else range(4))
            paint = (y >= 59) & (y <= 60)
            if i in (0,3):
                paint &= x >= 9 if i == 0 else x <= 54
            else:
                paint |= (y >= 23) & (y < 60) & (x < 3 if i == 1 else x >= 61)
            rgb = .62*road[:,64*i:64*i+64] + [16,16,25]
            if marked:
                worn = paint & (rng.random(x.shape) > .09)
                rgb[worn] = .21*rgb[worn] + [131,99,44]
            image = Image.fromarray(rgb.clip(6,255).astype('uint8')).convert('RGBA')
            textures['bays'].append(texture(np.asarray(image)))
            corners = [point(u, v) for v in (1380,750)
                       for u in (-v,-285,0,285,v)[i:i+2]]
            faces.append(dict(tex='bays', var=len(faces), rows=(0,63),
                              colors=[(93,94,105)]*2+[(148,148,142)]*2, corners=corners))
    shade_lot(faces)
    return faces


def lot(vr, slots):
    faces, textures = [], {}

    def texture(block):
        mask = block[:, :, 3] >= 128
        rgb = ordered(block[:,:,:3])
        palette, values = g.few(rgb[mask], 15)
        idx = np.zeros((64, 64), dtype=np.uint16)
        idx[mask] = values + 1
        return vr.picture(idx, [0]+palette)

    def atlas(start, cols, rows, key=None):
        key = start if key is None else key
        textures[key] = []
        for n in range(start, start+cols*rows):
            i, j = 64*(n%8), 64*(n//8)
            tile = sheet[j:j+64, i:i+64]
            textures[key].append(texture(tile))
        return key, cols, rows

    def plane(asset, x, z, width, height, side=0, bottom=0, light=128):
        name, cols, rows = asset
        def point(i, j):
            u, v = round(x+width*i/cols), round(z)
            a, b = lot_point(side,u,v)
            return a, round(-bottom-height*(1-j/rows)), b
        for j in range(rows):
            for i in range(cols):
                faces.append(dict(tex=name, var=j*cols+i, rows=(0,63), colors=[(light,)*3]*4,
                                  corners=[point(i+u,j+v) for u,v in ((0,0),(1,0),(0,1),(1,1))]))

    with picture(DINER) as photo, picture(PARKING) as parking:
        frontage = photo.convert('RGBA')
        hardware = keyed(parking)
        sheet, sign_picture = photo_sheet(frontage,hardware)
        wall = frontage.crop((802,682,1512,972)).resize((192,192))
        paving = parking.convert('RGBA').crop((0,514,768,1024))
        shrub = np.array(parking.convert('RGBA').crop((0,68,766,508)))
        shrub[:166,:,3] = np.where(shrub[:166,:,:3].max(2)>10,255,0)
    diner = atlas(0, 8, 4)
    textures['sign'] = [texture(np.asarray(sign_picture.crop((i,j,i+64,j+64))))
                        for j in range(0,SIGN[1],64) for i in range(0,SIGN[0],64)]
    sign = ('sign', SIGN[0]//64, SIGN[1]//64)
    post = atlas(38, 1, 1)
    heads = {key: atlas(39, 1, 2, key) for key in ('west','east','steady')}
    neon = (14,22)
    lights = {'open': [textures[0][i] for i in neon], 'sign': textures['sign'],
              'west': textures['west'][:1], 'east': textures['east'][:1]}

    def strip(name, image, cols):
        sprite = np.asarray(image.resize((64*cols, 64)))
        textures[name] = [texture(sprite[:, i:i+64]) for i in range(0, 64*cols, 64)]
        return name, cols, 1

    hedge = strip('hedge',Image.fromarray(shrub),4)
    with picture(FLEET) as source:
        fleet = keyed(source)
    for name,top,bottom in [('pickup',70,371),('sedan',405,662),('wagon',717,990)]:
        textures[name] = body_textures(name,fleet.crop((14,top,877,bottom)),texture)
    vehicle_textures(vr,textures,texture,fleet)
    y,x = np.indices((64,64))
    radius = ((x-31.5)/32)**6 + ((y-31.5)/32)**6
    shadow = np.full((64,64,4),255,dtype=np.uint8)
    shadow[:,:,:3] = 9+np.minimum(radius[...,None]*24,26)
    shadow[radius>1,3] = 0
    textures['contact'] = [texture(shadow)]

    bollard = atlas(47, 1, 1)
    mesh, wire = chain_link()
    wire[1:6] = g.bgr555(np.array([[36,40,44],[52,55,57],[24,27,28],
                                   [79,83,84],[100,99,94]])).tolist()
    textures['mesh'] = [vr.picture(mesh,wire)]
    fence = ('mesh', 1, 1)
    pixels = np.asarray(wall)
    textures['brick'] = [texture(pixels[j:j+64,i:i+64])
                         for j in range(0,192,64) for i in range(0,192,64)]
    strip('apron',paving,2)
    for i in range(2):
        faces.append(dict(tex='apron',var=i,rows=(0,63),
                          colors=[(78,81,91)]*2+[(116,118,124)]*2,
                          corners=[(depth,-1,center+half*(1-i-j))
                                   for depth,center,half in ((1500,575,180),(1180,580,228))
                                   for j in (0,1)]))

    left, right, height = -408, 528, 426
    plane(diner, left, 1130, right-left, height)
    # Opposite winding on the two returns lets the renderer hide the far
    # side. Match the roof slope and the inset left edge of the facade.
    for start, end in [(right,right+165), (left,left-24)]:
        def corner(i,j):
            t = i/3 if start > 0 else 1-i/3
            return round(start+(end-start)*t), round(-height*(1-j/3)), round(1130+260*t)
        for j in range(3):
            for i in range(3):
                faces.append(dict(tex='brick', var=j*3+i, rows=(0,63), colors=[(120,)*3]*4,
                                  corners=[corner(i+u,j+v) for u,v in ((0,0),(1,0),(0,1),(1,1))]))

    # Retroreflective boom and a lit actuator, in front of the access road.
    strip('boom', hardware.crop((919,698,1177,722)),1)
    strip('motor', hardware.crop((773,612,910,937)),1)
    # The entrance faces east. Keep its drive, hinge, arm and stop
    # in the same local coordinates so they rotate together.
    gate, offset = (1,-1370)
    plane(('motor',1,1), 557+offset, 1095, 48, 132, gate)
    pieces = 3
    for i in range(pieces):
        plane(('boom',1,1), 577+offset+i*450//pieces, 1085, 450//pieces, 13, gate, bottom=91)
    plane(bollard, 1010+offset, 1100, 17, 96, gate)
    # Ring 7 is behind every car and just inside the fence.
    for side,u,circuit in LAMPS:
        plane(post, u, 1180, 13, 260, side)
        plane(heads[circuit], u-11, 1180, 81, 150, side, 255)

    faces += vehicle_faces('wagon', 655, 990, 369, 119, 0, 11, 112)
    sign_start = len(faces)
    sign_height = 422
    for u in (-37,19):
        plane(post, u, 4, 13, sign_height)
    plane(sign, -146, 0, 292, 146, bottom=sign_height)
    angle = np.deg2rad(39)
    cs,sn = np.cos(angle),np.sin(angle)
    def rotate_sign(u,y,v):
        # Keep both posts in ring 7, behind the pickup (rings 5/6).
        return round(-725+cs*u-sn*v),y,round(1200+sn*u+cs*v)
    for face in faces[sign_start:]:
        face['corners'] = [rotate_sign(*pt) for pt in face['corners']]
    for u in (-347, -132, 145, 389):
        plane(bollard, u, 1005, 11, 64)
    for side in range(4):
        # Continuous skirt behind the mesh, descending below the ground
        # plane to hide the ends of the moving floor even at the corners.
        for u in range(-1380, 1380, 690):
            if side == 1 and u < 0:
                # Leave a gap with foliage on both shoulders; the low
                # strip still covers the edge when the floor wraps.
                if u == -1380:
                    plane(hedge,-1380,1380,614,235,side,bottom=-110)
                    plane(hedge,-766,1380,374,119,side,bottom=-110)
                else:
                    plane(hedge,-392,1380,392,235,side,bottom=-110)
            else:
                plane(hedge, u, 1380, 690, 235, side, bottom=-110)
        for u in range(-1200, 1200, 200):
            if not side and -400 <= u < 600:
                continue
            if side == 1 and -800 <= u < -200:
                continue
            plane(fence, u, 1200, 200, 160, side, light=80)
        if side:
            if side != 1:
                faces += vehicle_faces('sedan', -809, 973, 402, 129, side, -13, 116)
            faces += vehicle_faces('pickup', -273+side*39, 978, 445, 156, side, 12, 128)
            faces += vehicle_faces('wagon', 455, 980, 411, 132, side, -10, 96)
    faces += vehicle_faces('pickup', -854, 974, 406, 143, 0, -12, 128)
    plane(fence, right+44, 1200, 600-right-44, 160, light=80)
    plane(fence, -360, 1200, 160, 160, 1, light=80)
    shade_lot(faces)
    geo, stats = g.tile_faces(faces, textures, 195, slots=slots)
    # Bin the apron by its inner edge in the vacant fourth ring. Each
    # bucket has one OT slot, so keep asphalt separate from car panels.
    # Slot 9 is behind the wheels and contact shadows but above FLOR.
    bays = parking_ring(paving, texture, textures)
    ground, counts = g.tile_faces(bays, textures, 300, slots=[8]*256)
    for tile, road in zip(geo.tiles, ground.tiles):
        if road.prims:
            assert not tile.prims and len(road.prims) == 1
            tile.verts, tile.prims, tile.slot = road.verts, road.prims, road.slot
    for key in ('faces','prims','dropped','thinned'):
        stats[key] += counts[key]
    for tile in geo.tiles:
        tile.layer_b = tile.slot == 8  # hedge behind FLOR
    # The vacant third ring gives the light its own ordering slot (A8).
    pools = lamp_pools(vr, textures, lights)
    glow, counts = g.tile_faces(pools, textures, 365, slots=[7]*256)
    for tile, light in zip(geo.tiles, glow.tiles):
        if light.prims:
            assert not tile.prims
            tile.verts, tile.prims, tile.slot = light.verts, light.prims, light.slot
    for key in ('faces','prims','dropped','thinned'):
        stats[key] += counts[key]
    return geo, stats, lights


def shade_lot(faces):
    """Bake amber pools and cool shadow into GT4 vertex colours, in cm."""
    lamps = [lot_point(side,u+35,1180) for side,u,_ in LAMPS]
    for face in faces:
        corners = np.asarray(face['corners'], dtype=np.int64)
        # GT4 is a strip. Check all four turns in perimeter order.
        ring = corners[[0,1,3,2]]
        edges = np.roll(ring,-1,axis=0) - ring
        normals = np.cross(edges, np.roll(edges,-1,axis=0))
        if (normals @ normals[0] <= 0).any() or np.abs(ring).max() > 32767:
            raise ValueError(f"Invalid quad: {face}")
        uv = face.get('uv', [face.get('cols',(0,63)), face['rows']])
        if not all(0 <= v < 64 for pair in uv for v in pair):
            raise ValueError(f"Invalid atlas coordinates: {face}")
        if face['tex'] in (32,'west','east','steady','motor','boom') or face.get('under'):
            continue
        for i,(x,y,z) in enumerate(face['corners']):
            distance2 = min((x-a)**2+(z-b)**2 for a,b in lamps)
            warm = 0 if face['tex'] == 'bays' else np.exp(-distance2/42000)
            sky = np.clip(-y/180,0,1)
            factors = np.array([.78,.81,.94]) + sky*np.array([.17,.14,.12]) + warm*np.array([.43,.25,.07])
            if face['tex'] == 'brick':
                factors *= .84
            face['colors'][i] = tuple(np.rint(factors * face['colors'][i]).clip(0,255).astype(int).tolist())


OUTPUT = g.ADDON/'workspace/bonus-stages/takkle-towns.ast'


DINER, FLEET, HORIZON, PARKING = tuple(
    path_of(name) for name in ('diner','fleet','horizon','parking'))
WORDMARK = path_of('takkle-towns')
PHOTO_SOURCES = (DINER, FLEET, HORIZON, PARKING, WORDMARK)


def grid():
    """A plain wrapping arcade floor. Each square has one quad and four near quarters."""
    verts, quads = {}, {}
    for r in range(10):
        for c in range(10):
            x, z = -12500 + 2500*c, -10000 + 2500*r
            corners = [(x,z), (x+2500,z), (x,z-2500), (x+2500,z-2500)]
            quads[r,c] = [sum(verts.setdefault(v,len(verts)) << (8*i) for i,v in enumerate(corners))]
    uv = {1: [[turn] for turn in packs.classic.TURNS]}
    for n in (2,4):
        uv[n] = [[(0,0,0,0)]*n for _ in range(4)]
    # Extend the shared border vertices without extra scenery quads.
    # The centre eight cells keep their normal pitch as the floor wraps.
    def border(v):
        return 17500 if v == 12500 else -17500 if v == -12500 else v
    points = [(border(x), border(z)) for x,z in verts]
    return g.scene.Floor(234, 0, 0, [], [], [], points, quads, -700, uv)


def stage_base():
    # The generator's settings are its module's: the setup's Mirror Darkness, built before in this
    # process (t2_remake_stages.fitted()), leaves its own here, and the packs came out different.
    g.RESERVED.clear()
    trig = packs.classic.trig()
    tables = g.scene.Tables(*[struct.unpack_from('<4096h', trig, i) for i in (0,8192)],
                            struct.unpack_from('<192h', trig, 16384), trig[16768:17792],
                            struct.unpack_from('<192h', trig, 17792))
    st = SimpleNamespace(stage=234, tables=tables, floor=grid(),
                         farbg=SimpleNamespace(yoff=0, pitch=130))
    vr = g.Vram()
    vr.clut_run = 16
    for rect in [*packs.RESERVED, packs.WOLF, packs.FONT_ROOM]:
        vr.block(*rect)
    return st, vr


def save_stage(st, vr, stats, out):
    assert not stats['dropped']
    st.stage = st.farbg.stage = st.floor.stage = 234
    st.vram, st.rects, st.patches = vr.v, vr.rects, []
    inks = night_palette(vr)
    for kind,x,y,w,h,_ in st.rects:
        if kind == 'clut':
            st.vram[y,x:x+w] = night_inks(st.vram[y,x:x+w], inks)
    st.farbg.top_rgb, st.farbg.bottom_rgb = [
        tuple(map(int,g.rgb_of(night_inks(g.bgr555(np.array(rgb)), inks))))
        for rgb in (st.farbg.top_rgb, st.farbg.bottom_rgb)]
    st.farbg.cell_rgb = st.farbg.top_rgb
    st.objects, st.rot_table = [], None
    out.parent.mkdir(parents=True, exist_ok=True)
    g.pack.save(st, out)
    return inks


def build(out=OUTPUT):
    st, vr = stage_base()
    st.farbg, anim = skyline(st.farbg, vr)
    asphalt(st.floor, vr)
    # No stretched border here. The outer asphalt covers the wrap.
    st.floor.verts = [(max(-12500,min(12500,x)), max(-12500,min(12500,z)))
                      for x,z in st.floor.verts]
    # Square rings match the lot. Cars 5/6, fence 7, hedge 8.
    # A Manhattan sort can put a fence through a neighbouring car panel.
    slots = [max(abs(2*r-15), abs(2*c-15))//2 for r in range(16) for c in range(16)]
    st.geo, stats, lights = lot(vr, slots)
    inks = save_stage(st, vr, stats, out)
    anim.extend(light_records(st, lights, inks))
    g.add_sections(out, [(b'T2AN', struct.pack('<I', len(anim)) + b''.join(anim))])
    data = out.read_bytes()
    assert not packs.on_wolf(data) and packs.font_place(data)
    print(out, len(data), stats, 'textures', sum(r[0]=='image' for r in st.rects))


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path)
    build(cli.parse_args().out or OUTPUT)
