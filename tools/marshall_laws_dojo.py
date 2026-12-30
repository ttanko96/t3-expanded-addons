"""Marshall Law's Dojo. Distances in cm, angles in 4096ths of a turn."""
import argparse
import struct
from pathlib import Path

import numpy as np
from PIL import Image

import takkle_towns as wh
from takkle_towns import g, packs

OUTPUT = wh.OUTPUT.with_name('marshall-laws-dojo.ast')
SOURCE = wh.DINER.with_name('dojo.t3p')
RACK = SOURCE.with_name('dojo-rack-long.t3p')
HANGER = SOURCE.with_name('dojo-rack-hanger.t3p')
SUNSET = SOURCE.with_name('dojo-sunset.t3p')
SPRITES = {name: SOURCE.with_name(f'dojo-{name}.t3p')
           for name in ('bars','bench','press-kit','weights','fallen')}
SOURCES = (SOURCE,RACK,HANGER,SUNSET,*SPRITES.values())

# Ceiling hook x, period in frames, initial phase, roll amplitude (4096/turn).
BAGS = [(-625,354,0,20), (-275,388,75,16), (75,370,186,22),
        (425,404,290,18), (775,360,122,19)]
RACK_BOX = (28,34,2145,704)
# The coat rack's cells the tracksuit hangs over (8 x 3, row by row).
SUIT_CELLS = [r*8+c for r in range(3) for c in (3,4)]
MIRROR_X = -1000
PITCH = 225
CEILING = 550


# The window's panes in its picture (window_frame), across and down.
WINDOW = (382,479)
PANES = [(x0,y0,x1,y1) for x0,x1 in ((37,105),(112,177),(205,269),(276,347))
         for y0,y1 in ((40,127),(135,220),(232,324),(332,433))]
WINDOWS = (-600,-200,200,600)
WINDOW_BOX = (-105,310,105,78)          # left, top, right, bottom
# The low sun shines straight in: a pane h cm up lights the floor SUN*h cm
# from the window wall.
SUN = 4.5
SUN_RGB = (122,96,38)


def sun_section():
    """T2SL: each pane's light on the parquet, drawn at runtime in the room's
    frame, so it stays in line with its window when the walls move."""
    left,top,right,bottom = WINDOW_BOX
    data = b''
    for middle in WINDOWS:
        for x0,y0,x1,y1 in PANES:
            # The bars are 4 cm: their shadows a little wider, or they break
            # up into dots across the room.
            across = [middle+left+(right-left)*x/WINDOW[0]+d for x,d in ((x0,1.5),(x1,-1.5))]
            height = [top+(bottom-top)*y/WINDOW[1] for y in (y1,y0)]
            near,far = [1000-SUN*h for h in height]
            # Softer and paler the farther it falls.
            level = [256*(1-.3*(1000-z)/1400) for z in (near,far)]
            soft = 2.5+(1000-far)/700
            data += struct.pack('<8h',*map(round,(*across,near,far,soft,4*soft,*level)))
    return b'T2SL',struct.pack('<I4B',len(data)//16,*SUN_RGB,0)+data


def parquet(fl, vr, atlas):
    # Plain boards: the floor repeats without end, the windows' light is
    # the room's (sun_section).
    wood = np.asarray(atlas.crop((3,516,509,1020)).resize((256,256)), float)
    # The photo has a window's gleam of its own: level it. Mirrored at its
    # borders first, so that each edge is levelled by its own side alone and
    # both come out alike where the picture meets itself.
    def smooth(pic, sigma):
        big = np.pad(pic,((128,128),(128,128),(0,0)),mode='symmetric')
        freq = np.hypot(*np.meshgrid(np.fft.fftfreq(512),np.fft.fftfreq(512)))
        low = np.exp(-2*(np.pi*sigma*freq)**2)[...,None]
        return np.fft.ifft2(np.fft.fft2(big,axes=(0,1))*low,axes=(0,1)).real[128:384,128:384]

    mean = wood.mean((0,1))
    for sigma in (14,7):
        wood = np.clip(wood/smooth(wood,sigma)*mean,0,255)
    # The boards' grain fades into the next picture's across the end joints.
    ramp = np.clip((np.arange(256)-240)/16,0,1)[None,:,None]*.5
    left,right = wood.copy(),wood[:,::-1].copy()
    wood = left*(1-ramp)+right*ramp
    wood = wood*(1-ramp[:,::-1])+left[:,::-1]*ramp[:,::-1]
    rgb = wood * [.73,.65,.68] + [5,3,12]
    tiles = {}
    far = []

    def words(pic):
        pal, idx = g.sixteen(wh.ordered(np.asarray(pic)))
        picture = vr.picture(idx, pal)
        far.append(picture)
        return g.pack_floor_words(*picture)

    for r,c in np.ndindex(2,2):
        pic = Image.fromarray(rgb[r*128:r*128+128,c*128:c*128+128].clip(0,255).astype('uint8'))
        tiles[r,c] = words(pic.resize((64,64))), [words(pic.crop((i,j,i+64,j+64)))
                                                   for j in (0,64) for i in (0,64)]
    fl.cells = [[tiles[r%2,c%2][0] for c in range(10)] for r in range(10)]
    fl.halves = [[tiles[r//2%2,c//2%2][1][2*(r%2)+c%2] for c in range(20)] for r in range(20)]
    fl.unique = [[1]*10 for _ in range(10)]
    fl.kind = fl.fog = 0
    return far[::5]


def sample_grid(xs, zs, y):
    return np.array([(x,y,z) for x in xs for z in zs],float)


# What lights the room's corners: the sun's patches on the parquet, thrown
# back up, and the nine lamps in the ceiling.
BOUNCE = np.concatenate([sample_grid((w-52,w+52),range(600,-400,-125),0) for w in WINDOWS])
LAMPS = sample_grid((-500,100,700),(-500,100,700),-CEILING)
UNLIT = {'light'} | {f'window{i}' for i in range(len(WINDOWS))}


def light_at(point, normal):
    """The room's light at a corner of a face, a factor of its tint per colour."""
    x,y,z = point
    def from_all(sources, up, soft):
        d = sources-(x,y,z)
        r2 = (d*d).sum(1)
        cos = d@normal/np.sqrt(r2+1)
        # The sources shine up (the floor) or down (the ceiling). Wrapped a
        # little, so that no face turned away goes flat.
        out = up*d[:,1]/np.sqrt(r2+1)
        return float((np.clip((cos+.25)/1.25,0,1)*np.clip(out,0,1)/(1+r2/soft**2)).sum())

    # Darker where walls, floor and ceiling meet.
    deep = -1232 if abs(x) < 799 else -1000
    walls = (x-MIRROR_X if x < -900 else 1e4, 1400-x, z-deep, 1000-z)
    open_air = 1.
    for gap,reach,depth in (*((w,260,.26) for w in walls),(-y,130,.2),(CEILING+y,170,.24)):
        open_air *= 1-depth*(1-min(max(gap,0)/reach,1))**1.5
    cool = np.array([1.03,1.01,1.08])*open_air
    sun = np.array([1.,.72,.42])*from_all(BOUNCE,1,260)*.24
    lamps = np.array([1.,.93,.80])*from_all(LAMPS,-1,330)*.27
    return np.clip(cool+sun+lamps,.45,1.6)


def shade_corners(faces, move=(0,0,0)):
    """Vertex colours: each corner's tint times the light there."""
    known = {}
    for face in faces:
        if face['tex'] in UNLIT:
            continue
        a,b,c = (np.array(p,float) for p in face['corners'][:3])
        normal = -np.cross(b-a,c-a)
        normal /= np.linalg.norm(normal)
        colors = []
        for point,tint in zip(face['corners'],face['colors']):
            key = (*point,*normal.round(3))
            if key not in known:
                known[key] = light_at(np.add(point,move),normal)
            colors.append(tuple(int(v) for v in (known[key]*tint).round().clip(0,255)))
        face['colors'] = colors


def gym_sprites(material, panel, slab, faces):
    """Wall sprites and a textured press in local coordinates."""
    def cutout(name):
        with wh.picture(SPRITES[name]) as sprite:
            bounds = sprite.getchannel('A').point(lambda a: 255 if a >= 128 else 0).getbbox()
            return sprite.crop(bounds)

    def region(pic, left, top, right, bottom):
        w,h = pic.size
        return pic.crop((round(left*w),round(top*h),round(right*w),round(bottom*h)))

    # No vertical UV seam through the rungs. Each complete ladder fits one
    # column. Keep the last midpoint inside the 225 cm tile boundary so
    # the door surround cannot draw over the final upright.
    material('bars',cutout('bars'),1,4)
    for left in (-725,-625,-525,-370,-270):
        panel('bars',2,left,left+100,0,273,1110,1,4,(114,108,124))
    material('bench',cutout('bench'),8,1)
    panel('bench',1,-290,290,0,62,1220,8,1,(132,119,124))

    # A detached bag lies diagonally between the last hook and the coat rail.
    material('fallen',cutout('fallen'),4,1)
    first = len(faces)
    panel('fallen',0,0,240,0,82,0,4,1,(118,111,132))
    for face in faces[first:]:
        face['corners'] = [(1060+x,y,882-x*2//3) for x,y,z in face['corners']]

    lit, shade = (139,131,144),(104,100,119)
    weights = cutout('weights')
    material('weights',weights,6,2)
    material('post',region(weights,.008,.23,.033,1),1,2)
    # Continue along the bench wall past the post at z=-400.
    panel('weights',1,480,898,0,142,1220,6,2,lit)
    for offset in (619,759):
        panel('post',1,offset-5,offset+5,0,116,1214,1,2,lit)

    first = len(faces)
    with wh.picture(SPRITES['press-kit']) as kit:
        # Keep the entire stand in one projection. The lower half of the
        # atlas supplies the upholstery and steel for the solid bench.
        material('bar',kit.crop((56,28,1183,688)),4,3)
        material('steel',kit.crop((265,955,332,1170)))
        material('leather',kit.crop((112,865,380,916)))
        material('pad',kit.crop((500,788,772,812)))
        material('piping',kit.transform((192,64),Image.Transform.QUAD,
                 (435,849,435,935,1108,833,1108,770),Image.Resampling.BICUBIC),3)
    centre,head_z,foot_z = -873,931,743
    half_bar,half_pad = 132,41
    panel('bar',2,-centre-half_bar,-centre+half_bar,0,160,head_z,4,3,lit)

    def box(width,near,far,lo,hi,end='steel',side='steel',top='steel',cols=1):
        a,b = centre-width,centre+width
        panel(end,2,-b,-a,lo,hi,near,tint=lit)
        panel(end,0,a,b,lo,hi,-far,tint=shade)
        panel(side,1,near,far,lo,hi,a,cols,1,shade)
        panel(side,3,-far,-near,lo,hi,-b,cols,1,lit)
        for j in range(cols):
            z0,z1 = [round(near+(far-near)*i/cols) for i in (j,j+1)]
            slab(top,a,b,-z1,-z0,hi,lit,up=True)
            slab(end,a,b,-z1,-z0,lo,shade)

    box(half_pad,foot_z,head_z,54,72,'leather','piping','pad',3)
    for z in (foot_z+20,head_z-20):
        box(42,z-8,z+8,0,9)
        box(9,z-7,z+7,9,54)
    box(4,foot_z+27,head_z-27,19,26)

    # Turn every shared corner together, including the end views. Keep
    # the whole bar clear of the mirror wall's drawing cells.
    # From the ring the foot projects diagonally left, the bar to the right.
    angle = np.deg2rad(84)
    cs,sn = np.cos(angle),np.sin(angle)
    def toward_ring(x,y,z):
        u,v = x-centre,z+head_z
        return round(-829+cs*u+sn*v),y,round(-818-sn*u+cs*v)
    for face in faces[first:]:
        face['corners'] = [toward_ring(*point) for point in face['corners']]


def room(vr, atlas, rack, hanger):
    faces, textures = [], {}

    def material(name, pic, cols=1, rows=1):
        block = np.array(pic.convert('RGBA').resize((64*cols,64*rows)))
        textures[name] = []
        for j,i in np.ndindex(rows,cols):
            cell = block[j*64:j*64+64,i*64:i*64+64]
            mask = cell[:,:,3] >= 128
            idx = np.zeros((64,64), dtype=np.uint16)
            pal = [0]*15
            if mask.any():
                pal, values = g.few(wh.ordered(cell[:,:,:3])[mask], 15)
                idx[mask] = values+1
            textures[name].append(vr.picture(idx,[0]+pal))

    material('plaster',atlas.crop((12,35,498,465)))
    material('trim',atlas.crop((15,488,493,511)))
    material('door',atlas.crop((1156,12,1413,511)),2,3)
    material('rack',rack.crop(RACK_BOX),8,3)
    width = (RACK_BOX[2]-RACK_BOX[0])/8
    material('hanger',hanger.crop((round(RACK_BOX[0]+3*width),RACK_BOX[1],
                                   round(RACK_BOX[0]+5*width),RACK_BOX[3])),2,3)
    material('bag',wh.keyed(atlas.crop((695,514,838,1020))),1,3)
    material('chain',wh.keyed(atlas.crop((754,514,780,548))))
    # Cut the glass out of the same wooden frame four times. Each window
    # sees a different part of a single skyline at the same horizon.
    with wh.picture(SUNSET) as sky:
        for i,left in enumerate((0,540,1140,1722)):
            window = atlas.crop((578,10,960,489))
            view = sky.crop((left,65,left+450,724)).resize((310,393))
            for x0,y0,x1,y1 in PANES:
                window.paste(view.crop((x0-37,y0-40,x1-37,y1-40)),(x0,y0))
            material(f'window{i}',window,2,3)
    ceiling = np.asarray(atlas.crop((20,30,480,470)).resize((64,64)),float)*.72
    ceiling[[0,-1]] *= .65
    ceiling[:,[0,-1]] *= .65
    material('ceiling',Image.fromarray(ceiling.astype('uint8')))
    ceiling[20:44,9:55] *= .46
    ceiling[22:42,11:53] += [167,133,78]
    material('light',Image.fromarray(ceiling.clip(0,255).astype('uint8')))

    def quad(key, corners, tint, var=0):
        faces.append(dict(tex=key, var=var, corners=corners, rows=(0,63), colors=[tint]*4))

    def panel(key, side, left, right, bottom, top, depth=1000, cols=1, rows=1,
              tint=(106,99,140)):
        def point(i,j):
            x = round(left+(right-left)*i/cols)
            u,v = [(x,depth),(depth,-x),(-x,-depth),(-depth,x)][side]
            return u,round((bottom-top)*j/rows-bottom),v
        for j,i in np.ndindex(rows,cols):
            quad(key,[point(i,j+1),point(i+1,j+1),point(i,j),point(i+1,j)],
                 tint,(rows-j-1)*cols+i)

    # The mirror closes the left aisle at the inner line of posts.
    timber = (112,86,91)
    shadow = (78,64,76)

    def slab(key,x0,x1,z0,z1,h,tint,up=False):
        if up:
            z0,z1 = z1,z0
        quad(key,[(x0,-h,z0),(x1,-h,z0),(x0,-h,z1),(x1,-h,z1)],tint)

    def timber_box(x0,x1,z0,z1,lo,hi):
        # Skip the internal end caps of adjacent beam segments.
        if lo == 0 or x1-x0 > z1-z0:
            panel('trim',0,x0,x1,lo,hi,z0,tint=timber)
            panel('trim',2,-x1,-x0,lo,hi,-z1,tint=timber)
        if lo == 0 or z1-z0 > x1-x0:
            panel('trim',1,-z1,-z0,lo,hi,x0,tint=shadow)
            panel('trim',3,z0,z1,lo,hi,-x1,tint=shadow)
        if lo >= 399:
            slab('trim',x0,x1,z0,z1,lo,shadow)

    def plaster(side,left,right,depth,heights=(25,135,244,376)):
        # The same corners all along the wall, for the light on them, and
        # one picture from the skirting to the beam.
        for lo,hi in zip(heights,heights[1:]):
            panel('plaster',side,left,right,lo,hi,depth)
            faces[-1]['rows'] = tuple(round(63*(376-h)/351) for h in (hi,lo))

    for side in range(4):
        start,end = [(MIRROR_X,1400),(-1000,1000),(-1400,-MIRROR_X),(-1000,1000)][side]
        for x in range(start,end,200):
            depth = 1400 if side == 1 else 1000
            # Recess the entrance behind the posts on the rear wall.
            if side == 2 and -800 <= x < 800:
                depth = 1232
                slab('ceiling',-x-200,-x,-depth,-1000,399,(104,92,99))
            panel('trim',side,x,x+200,376,399,depth,tint=timber)
            # Continue the timber behind the projecting beam faces. The
            # infill stops at the beam edges even across tile boundaries.
            # None over the aisle's low ceiling: it would show through it.
            if side != 1:
                panel('trim',side,x,x+200,399,437,1000,tint=timber)
                panel('plaster',side,x,x+200,437,512,1000)
                panel('trim',side,x,x+200,512,CEILING,1000,tint=timber)
            if side == 2 and x == 0:
                plaster(side,x,x+200,depth,(244,376))
                panel('door',side,x+38,x+162,0,244,depth,2,3,(115,110,128))
                for start in (x,x+162):
                    panel('trim',side,start,start+38,0,25,depth,tint=timber)
                    plaster(side,start,start+38,depth,(25,135,244))
                continue
            panel('trim',side,x,x+200,0,25,depth,tint=timber)
            # The window replaces the plaster. No wall tile can paint
            # over either half of the frame at oblique camera angles.
            if side == 0 and -800 <= x < 800:
                left,right = (x,x+95) if x%400 == 0 else (x+105,x+200)
                plaster(side,left,right,depth,(25,78,310,376))
                left,right = (right,x+200) if x%400 == 0 else (x,left)
                panel('plaster',side,left,right,25,78,depth)
                panel('plaster',side,left,right,310,376,depth)
            elif side == 3 and -600 <= x < 600:
                panel('trim',side,x,x+200,310,318,depth,tint=shadow)
                panel('plaster',side,x,x+200,318,376,depth)
            else:
                plaster(side,x,x+200,depth)
    for side,left,right in ((1,1000,1232),(3,-1232,-1000)):
        panel('trim',side,left,right,0,25,800,tint=timber)
        plaster(side,left,right,800)
        panel('trim',side,left,right,376,399,800,tint=timber)
    for x in range(-600,601,200):
        panel('trim',3,x-3,x+3,25,310,-MIRROR_X-22,tint=shadow)
    for i,x in enumerate(WINDOWS):
        panel(f'window{i}',0,x+WINDOW_BOX[0],x+WINDOW_BOX[2],WINDOW_BOX[3],WINDOW_BOX[1],1000,2,3,(144,130,123))
    panel('rack',1,-290,290,99,283,1340,8,3,(120,110,138))

    gym_sprites(material,panel,slab,faces)
    for sign in (-1,1):
        for z in (-400,400):
            timber_box(max(MIRROR_X,sign*1000-18),sign*1000+18,z-18,z+18,0,399)
        for x in (-1000,-800,-400,400,800,1000):
            a,b = sorted((sign*982,sign*1000))
            timber_box(max(MIRROR_X,x-18),x+18,a,b,0,399)

    # Lower girders, recessed panels and the high lintel below the ceiling.
    for sign in (-1,1):
        for lo,hi in ((399,437),(512,550)):
            for x in range(MIRROR_X,1400,200):
                a,b = sorted((sign*982,sign*1000))
                timber_box(x,x+200,a,b,lo,hi)
            for z in range(-1000,1000,200):
                for x in ((1000,1400) if sign>0 else (1000,)):
                    a,b = sorted((sign*(x-18),sign*(x+18 if x==1000 and sign>0 else x)))
                    timber_box(a,b,z,z+200,lo,hi)
        if sign>0:
            for z in range(-1000,1000,200):
                panel('plaster',1,z,z+200,437,512,982,tint=(91,74,89))
    walls = faces
    faces = []
    # One model in local coordinates for all five instances.
    x = 0
    for h in range(298,CEILING,18):
        panel('chain',0,x-7,x+7,h,h+18,810,tint=(112,107,117))
    # Bend the leather around shared vertical seams. Taper the top
    # row into the single suspension point at the end of the chain.
    profile = [(-40,31,0),(-29,9,10),(0,0,32),(29,9,54),(40,31,63)]
    for j in range(3):
        def vertex(edge, row):
            dx,dz,_ = edge
            return x+dx, -298+90*row, 810+(dz if row else 0)

        for k,(a,b) in enumerate(zip(profile,profile[1:])):
            shade = (79,106,119,92)[k]
            quad('bag',[vertex(a,j),vertex(b,j),vertex(a,j+1),vertex(b,j+1)],
                 (shade,shade-7,shade+10),j)
            faces[-1]['cols'] = (a[2],b[2])
    bag = faces
    faces = walls
    # Close the side aisle at the underside of the lower girder. High
    # ceiling tiles behind the infill can otherwise sort over the lintel.
    for z in range(-1000,1000,200):
        for left,right in ((1018,1200),(1200,1382)):
            slab('ceiling',left,right,max(z,-982),min(z+200,982),399,(104,92,99))
    for j,i in np.ndindex(10,10):
        x,z = MIRROR_X+i*200,-1000+j*200
        key = 'light' if i in (2,5,8) and j in (2,5,8) else 'ceiling'
        slab(key,max(x,-982),min(x+200,982),max(z,-982),min(z+200,982),
             CEILING,(120,112,131))
    shade_corners(faces)
    shade_corners(bag,(100,0,0))        # one model for all five: the middle hook's light
    return faces, textures, bag


def bag_sections(st, bag, textures):
    # Put all GT4s in a single temporary tile, then move its origin to
    # the hook. The runtime rotates the entire mesh about that point.
    for face in bag:
        face['corners'] = [(x+50,y+CEILING,z-810) for x,y,z in face['corners']]
    geo,stats = g.tile_faces(bag,textures,140,slots=[0]*256)
    tile, = [t for t in geo.tiles if t.prims]
    assert not stats['dropped']
    reloc = g.pack.Relocation(st)
    model = struct.pack('<I2H',1,len(tile.verts),len(tile.prims))
    model += b''.join(struct.pack('<4h',x-50,y,z,0) for x,y,z in tile.verts)
    model += b''.join(g.pack.prim_bytes(reloc.prim(p)) for p in tile.prims)
    model += struct.pack('<I',len(BAGS)) + struct.pack('<2B3H',0,0,980,128,0)*len(BAGS)
    motion = struct.pack('<2H',204,0)
    motion += b''.join(struct.pack('<6h',x,-CEILING,810,period,phase,amp)
                       for x,period,phase,amp in BAGS)
    trig = np.frombuffer(packs.classic.trig(),dtype='<i2',count=8192)
    return [(b'T2OB',model),(b'T2OA',motion),(b'T2RT',trig.reshape(2,4096).T.tobytes())]


def suit_section(st, textures):
    """The rack's cells with the tracksuit and with the bare hanger, which the
    runtime shows while Law wears his LEGACY 2. The mirror uses the same cells."""
    def block(x, y, clut):
        cx,cy = clut
        return st.vram[y:y+64,x:x+16].astype('<u2').tobytes()+st.vram[cy,cx:cx+16].astype('<u2').tobytes()

    # Saving the pack moves the palettes to the high half.
    reloc = g.pack.Relocation(st)
    def place(x, y, clut):
        word = reloc.clut(clut[1] << 6 | clut[0] >> 4)
        return struct.pack('<4H',x,y,(word & 63)*16,word >> 6)

    suit = [textures['rack'][i] for i in SUIT_CELLS]
    data = struct.pack('<2H',len(suit),0)
    data += b''.join(place(*cell) for cell in suit)
    data += b''.join(block(*cell) for cell in suit+textures['hanger'])
    return b'T2SU',data


def mirror_sections(st, faces, textures):
    """Reflect the room in the left wall. Its opening and frame mask the view."""
    reflected,floor = [],[]
    for r,c in np.ndindex(9,10):
        x,z = -1000+c*250,-1250+r*250
        floor.append(dict(tex='floor',var=2*(r%2)+c%2,rows=(0,63),colors=[(86,88,103)]*4,
                              corners=[(x,0,z+250),(min(x+250,1400),0,z+250),(x,0,z),(min(x+250,1400),0,z)]))
    for f in faces:
        if all(x <= MIRROR_X+22 for x,y,z in f['corners']):
            continue
        colors = [tuple(round(a*b) for a,b in zip(rgb,(.68,.74,.83))) for rgb in f['colors']]
        reflected.append(dict(f,colors=colors))
    # Reverse winding and UVs together. Bucket before reflection, then move the
    # actual vertices outside the ordinary 16x16 tile grid for T2TL.
    geo,stats = g.tile_faces(reflected,textures,PITCH,flip=True,slots=[7]*256)
    ground,lost = g.tile_faces(floor,textures,PITCH,flip=True,slots=[7]*256)
    assert not stats['dropped'] and not lost['dropped']
    reloc = g.pack.Relocation(st)
    for t in geo.tiles:
        # The virtual eye is left of the mirror. Sort near to far (OT prepends)
        # so a far wall sharing a tile with a sprite cannot hide its neighbours.
        t.slot = max(1,t.index % 16)
        t.prims.sort(key=lambda p: sum(t.verts[i][0] for i in p.idx))
        t.verts = [(2*MIRROR_X-x,y,z) for x,y,z in t.verts]
        t.prims = [reloc.prim(p) for p in t.prims]
        t.layer_b = False
    # The reflected floor goes into tiles left empty, in the layer below:
    # the runtime lays the windows' light between the two.
    spare = [i for i,t in enumerate(geo.tiles) if not t.prims]
    for t in ground.tiles:
        if t.prims:
            i = spare.pop()
            t.index,t.slot,t.layer_b = geo.tiles[i].index,1,True
            t.verts = [(2*MIRROR_X-x,y,z) for x,y,z in t.verts]
            t.prims = [reloc.prim(p) for p in t.prims]
            geo.tiles[i] = t
    return [(b'T2TL',g.pack.tile_section(geo)),(b'T2PL',struct.pack('<h',MIRROR_X))]


def shell_sections(st, faces, textures, slots):
    """T2SH: the walls and the ceiling again, for the runtime to lay under the
    engine's tiles, which leaves out the ones near the camera.
    T2SR: the whole room, for Photo Mode's camera, which can turn so far that
    the engine draws none of its tiles."""
    def inwards(face):
        pts = np.array(face['corners'],float)
        x,y,z = pts.T
        plane = ((y == -CEILING).all() or (y == -399).all() or any((x == v).all() for v in (MIRROR_X,1400))
                 or any((z == v).all() for v in (1000,-1000,-1232))
                 or (any((x == v).all() for v in (-800,800)) and z.max() <= -1000))
        normal = -np.cross(pts[1]-pts[0],pts[2]-pts[0])
        return plane and normal@((100,-200,0)-pts.mean(0)) > 0

    def section(some):
        geo,stats = g.tile_faces(some,textures,PITCH,slots=slots)
        assert not stats['dropped']
        reloc = g.pack.Relocation(st)
        for tile in geo.tiles:
            tile.layer_b = False
            tile.prims = [reloc.prim(p) for p in tile.prims]
        return g.pack.tile_section(geo)

    return [(b'T2SH',section([f for f in faces if inwards(f)])),(b'T2SR',section(faces))]


def build(out=OUTPUT):
    st,vr = wh.stage_base()
    with wh.picture(SOURCE) as atlas, wh.picture(RACK) as rack, wh.picture(HANGER) as hanger:
        wood = parquet(st.floor,vr,atlas)
        faces,textures,bag = room(vr,atlas,rack,hanger)
        backdrop = np.array(atlas.crop((15,40,490,470)).resize((640,256)))
    st.farbg = g.far_background(dict(degrees=72), st.farbg, backdrop, vr)
    for table in (st.farbg.desc,st.farbg.cluts,st.farbg.cell_xy):
        for row in table:
            row *= 4
    st.farbg.cols = st.farbg.ring
    # Jin uses Manhattan distance from the central four tiles, in OT A.
    slots = [abs(2*r-15)//2 + abs(2*c-15)//2 for r,c in np.ndindex(16,16)]
    st.geo,stats = g.tile_faces(faces,textures,PITCH,slots=slots)
    # A closed room meets the floor at y=0. Draw even the outer walls over it.
    for tile in st.geo.tiles:
        tile.layer_b = False
    wh.save_stage(st,vr,stats,out)
    textures['floor'] = wood
    g.add_sections(out,[*mirror_sections(st, faces, textures), *bag_sections(st,bag,textures),
                       suit_section(st,textures), sun_section(),
                       *shell_sections(st,faces,textures,slots)])
    data = out.read_bytes()
    assert not packs.on_wolf(data) and packs.font_place(data)
    print(out,len(data),stats)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out',type=Path,default=OUTPUT)
    build(cli.parse_args().out)
