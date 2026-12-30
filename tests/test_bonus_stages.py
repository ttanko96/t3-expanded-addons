"""The BONUS pack is self-contained and leaves the other stage systems' VRAM free."""
import io
import struct
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
try:
    import numpy as np
    import bonus_pictures as pictures
    import takkle_towns as wh
    import mountain_training as mountain
    import marshall_laws_dojo as dojo
    import ogres_colosseum as colosseum
except ImportError as error:
    raise unittest.SkipTest(str(error))


if wh.packs.tekken3_zip() is None:
    raise unittest.SkipTest('no tekken3.zip: it opens the pictures')


class Pictures(unittest.TestCase):
    def test_every_picture_is_packed_and_used(self):
        used = {p.name for p in (*wh.PHOTO_SOURCES, *dojo.SOURCES, *mountain.SOURCES, colosseum.SKY)}
        files = sorted(pictures.FOLDER.iterdir())
        self.assertEqual({p.name for p in files}, used)
        self.assertEqual(pictures.check(files), [])
        for path in files:
            pictures.picture(path)

    def test_only_the_key_opens_it(self):
        image = wh.Image.new('RGBA', (5,3), (200,100,50,0))     # the colour under alpha 0 is kept too
        image.putpixel((2,1), (1,2,3,255))
        plain = io.BytesIO()
        image.save(plain, 'PNG')
        key = bytes(32)
        data = pictures.encode('a', plain.getvalue(), key)
        self.assertEqual(pictures.decode('a', data, key).tobytes(), image.tobytes())
        self.assertNotIn(b'WEBP', data)
        for name, bad, k in (('a', data, b'x'*32), ('b', data, key), ('a', data[:pictures.HEAD]+b'x'+data[pictures.HEAD+1:], key),
                             ('a', data[:-1], key), ('a', plain.getvalue(), key)):
            with self.assertRaises(ValueError):
                pictures.decode(name, bad, k)


class BonusStage(unittest.TestCase):
    def test_every_stage_comes_with_challenge_mode(self):
        import re, tomllib
        addon = Path(__file__).resolve().parents[1]
        source = (addon / 'src/tekken2/tmst_tekken2_stages.c').read_text(encoding='utf-8')
        files = re.findall(r'"([\w-]+)"', re.search(r'bonus_files\[[^]]*\] = \{(.*?)\}', source).group(1))
        self.assertEqual(set(files), {t.OUTPUT.stem for t in (wh, mountain, dojo, colosseum)})
        manifest = tomllib.loads((addon / 'mods/tmst.challenge/1.0.0/manifest.toml').read_text(encoding='utf-8'))
        self.assertEqual([f['id'] for f in manifest['feature']], ['challenge'])
        self.assertEqual([(p['feature'], p['id']) for p in manifest['plugin']],
                         [('challenge', 'tmst.challenge'), ('challenge', 'tmst.challenge.stages')])

    def test_after_the_remake_in_the_same_process(self):
        wh.g.RESERVED[:] = wh.packs.RESERVED        # as the setup's Mirror Darkness leaves it
        self.addCleanup(wh.g.RESERVED.clear)
        wh.stage_base()
        self.assertEqual(wh.g.RESERVED, [])

    def test_bridge_headlights_lead_in_both_lanes(self):
        sky = wh.np.zeros((256,256,3), dtype=wh.np.uint8)
        own = {}
        lanes = wh.np.concatenate(wh.traffic(sky, own), axis=2)
        for row, start, step in ((4,0,2), (6,104,-2)):
            for frame in (0,2,64,126):
                x = (start + frame*step) % 256
                rear, front = (x, (x+14)%256) if step > 0 else ((x+14)%256, x)
                def colour(pos):
                    return own[3,pos//64][0][lanes[frame,row,pos]]
                self.assertEqual(colour(front), 0x3e97)
                self.assertEqual(colour(rear), 0x14b3)

    def test_compact_lot(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / wh.OUTPUT.name
            wh.build(out)
            stage = wh.g.pack.load(out)
            data = out.read_bytes()
        self.assertLess(len(data), 2 * 1024**2)
        self.assertEqual(wh.packs.on_wolf(data), 0)
        self.assertIsNotNone(wh.packs.font_place(data))
        self.assertFalse({'FIXW', 'COLL'} & wh.packs.classic.sections(data).keys())
        self.assertEqual(len(stage.floor.quads), 100)
        # Only plain asphalt wraps. All painted bays stay on the outer
        # scenery, behind the vehicles and clear of the central 15 m.
        self.assertEqual(len({tuple(cell) for row in stage.floor.cells for cell in row}), 4)
        # A single seamless 5 m repeat, including the near quarters.
        palettes = set()
        for grid, period in ((stage.floor.cells, 2), (stage.floor.halves, 4)):
            for r, row in enumerate(grid):
                for c, cell in enumerate(row):
                    self.assertEqual(cell, grid[r % period][c % period])
                    clut = cell[1] >> 16
                    x, y = (clut & 63)*16, clut >> 6
                    palettes.add(tuple(stage.vram[y,x:x+16]))
        self.assertEqual(len(palettes), 1)
        self.assertEqual(max(abs(v) for point in stage.floor.verts for v in point), 12500)
        bays = [t for t in stage.geo.tiles if t.slot == 9 and t.prims]
        self.assertEqual(len(bays), 16)
        for tile in bays:
            self.assertFalse(tile.layer_b)
            self.assertEqual(len(tile.prims), 1)
            self.assertEqual({y for x,y,z in tile.verts}, {0})
            self.assertEqual({max(abs(x),abs(z)) for x,y,z in tile.verts}, {750,1380})
            self.assertTrue(any(min(sign*p[k] for p in tile.verts) >= 750
                                for k in (0,2) for sign in (-1,1)))
        self.assertEqual(stage.farbg.rows, 7)
        fb = stage.farbg
        # Both banks of the wrap use the same colours, including the
        # five traffic inks. Palette addresses may differ after packing.
        for row in fb.cluts[:4]:
            def palette(c):
                x, y = (c & 63)*16, c >> 6
                return stage.vram[y,x:x+16].tolist()
            self.assertEqual(palette(row[0]),palette(row[fb.cols//2-1]))
        for row in stage.farbg.desc[4:]:
            self.assertEqual(len(set(row)), 4)
        prims = [p for t in stage.geo.tiles for p in t.prims]
        self.assertLessEqual(len(prims) + len(stage.floor.quads), 600)
        self.assertTrue(any(len(set(p.colors)) > 1 for p in prims))
        sign = [tuple(tile.verts[i] for i in prim.idx)
                for tile in stage.geo.tiles for prim in tile.prims
                if min(tile.verts[i][1] for i in prim.idx) == -568]
        self.assertEqual(len(sign), 4)
        self.assertTrue(all(face[1][2]-face[0][2] > 45 for face in sign))
        posts = [(tile.slot, min(tile.verts[i][2] for i in prim.idx))
                 for tile in stage.geo.tiles for prim in tile.prims
                 if {tile.verts[i][1] for i in prim.idx} == {-422,0}]
        self.assertEqual(len(posts), 2)
        self.assertTrue(all(slot == 7 and depth >= 1170 for slot,depth in posts))
        arms = []
        apron = []
        lamp_slots = []
        heads, pools = Counter(), Counter()
        car_slots = []
        for tile in stage.geo.tiles:
            for prim in tile.prims:
                corners = [tile.verts[i] for i in prim.idx]
                heights = {y for x,y,z in corners}
                if heights in ({-260,0},{-405,-330},{-330,-255}):
                    lamp_slots.append(tile.slot)
                if heights == {-405,-330}:
                    heads[prim.clut] += 1
                if prim.tpage & 0x60 == 0x20:
                    self.assertEqual((tile.slot, tile.layer_b, heights), (8, False, {0}))
                    self.assertTrue(any(min(sign*p[k] for p in corners) >= 750
                                        for k in (0,2) for sign in (-1,1)))
                    pools[prim.clut] += 1
                # All vehicle panels are at most 156 cm high. Exclude
                # the lower brick course and the horizontal gate apron.
                if min(heights) >= -156 and max(heights) <= 0 and heights not in ({-142,0},{-1},{0}):
                    car_slots.append(tile.slot)
                if corners[2][1] - corners[0][1] == 13:
                    arms.append(corners)
                if all(y == -1 and x in (1180,1500) for x,y,z in corners):
                    apron.append(corners)
                self.assertFalse(all(x == 1340 for x,y,z in corners))
        self.assertEqual(lamp_slots, [7]*24)
        for group in (heads, pools):
            self.assertCountEqual(group.values(), [6,1,1])
        self.assertLess(max(car_slots), min(lamp_slots))
        self.assertEqual(len(apron), 2)
        self.assertEqual(len(arms), 3)
        self.assertTrue(all(x == 1085 and 343 <= z <= 793 for arm in arms for x,_,z in arm))
        occupied = set()
        inks = set()
        for _, x, y, w, h, _ in stage.rects:
            if h == 1:
                inks.update(stage.vram[y,x:x+w])
            self.assertTrue(0 <= x < x+w <= 1024 and 512 <= y < y+h <= 1024)
            for line in range(y, y+h):
                for col in range(x, x+w, 16):
                    self.assertNotIn((col, line), occupied)
                    occupied.add((col, line))
        anim = wh.packs.classic.sections(data)['T2AN']
        light_lengths = []
        cycles = {}
        pos = 4
        for i in range(struct.unpack_from('<I', anim)[0]):
            tag, x, y, w, h, period, entries, frames, mode = struct.unpack_from('<4s8H', anim, pos)
            if i < fb.cols//2 + 2:
                self.assertEqual((tag, h, period, frames), (b'ANIM',20,12,32))
                order = struct.unpack_from(f'<{entries}H',anim,pos+20)
                self.assertTrue(all(abs(a-b)==1 for a,b in zip(order,order[1:]+order[:1])))
            pos += 20 + ((2*entries + 3) & ~3)
            if tag == b'ANI2':
                light_lengths.append(entries)
                cycles[y*64+x//16] = (period, anim[pos-2*entries:pos])
                self.assertEqual(len({anim[pos+i*32:pos+i*32+32] for i in range(frames)}), 3)
                inks.update(struct.unpack_from(f'<{w*h*frames}H', anim, pos))
            pos += w*h*frames*2
        self.assertEqual(pos, len(anim))
        # Six steady heads. Each flickering head and pool share one sequence.
        self.assertCountEqual(light_lengths, [42]*2 + [32]*8 + [28,36]*2)
        for group in (heads, pools):
            self.assertEqual(set(group) & cycles.keys(), {c for c,n in group.items() if n == 1})
        self.assertCountEqual([cycles[c] for c in heads if c in cycles],
                              [cycles[c] for c in pools if c in cycles])
        self.assertIn(0, inks)
        self.assertLessEqual(len(inks), 256)
        self.assertGreater(len(inks), 128)

    def test_photo_body_seams(self):
        for name in wh.BODY:
            for side in range(4):
                faces = wh.vehicle_faces(name,-200,980,400,140,side,-13,120)
                # The only free boundary of the upper shell is the sill.
                edges = Counter()
                for face in faces[:17]:
                    a,b,c,d = face['corners']
                    for edge in ((a,b),(b,d),(d,c),(c,a)):
                        edges[tuple(sorted(edge))] += 1
                sill = -round(140*wh.SILL/100)
                for (a,b),count in edges.items():
                    self.assertEqual(count, 1 if a[1] == b[1] == sill else 2)

    def test_colosseum(self):
        tekken3 = wh.packs.tekken3_zip()
        if tekken3 is None:
            self.skipTest('no tekken3.zip')
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / colosseum.OUTPUT.name
            colosseum.build(out, tekken3)
            stage = wh.g.pack.load(out)
            data = out.read_bytes()
        self.assertEqual(wh.packs.on_wolf(data), 0)
        self.assertIsNotNone(wh.packs.font_place(data))
        sections = wh.packs.classic.sections(data)
        self.assertFalse({'FIXW', 'COLL', 'RAIN'} & sections.keys())
        self.assertEqual(wh.packs.storm_pack() is not None, {'FARV', 'LGHT'} <= sections.keys())
        self.assertEqual(struct.unpack_from('<I', sections['T2AN'])[0], 2)
        # The archive's own 512 polygons, its 112 paving slabs in quarters, as
        # the 16 under the fight's floor, the parapet's 6 backs, and 13 faces
        # for each of the eight fire bowls.
        self.assertEqual(sum(len(t.prims) for t in stage.geo.tiles), 512 + 3*112 + 4*16 + 6 + 8*13)
        # No hole in the paving: the slabs under the fight, behind its floor.
        below = [t for t in stage.geo.tiles if t.layer_b]
        self.assertEqual(sum(len(t.prims) for t in below), 4*16)
        self.assertEqual({max(abs(v[k]) for t in below for v in t.verts) for k in (0, 2)}, {1000})
        # The flames are light added (blending mode 1), and the sky's turn is
        # as wide as the walls': 60 cells of 64 pixels, 600 a radian.
        added = [p for t in stage.geo.tiles for p in t.prims if p.tpage & 0x60 == 0x20]
        self.assertEqual(len(added), 2*8)
        self.assertEqual((stage.farbg.ring, stage.farbg.cols), (60, 20))
        self.assertLessEqual(max(len(t.verts) for t in stage.geo.tiles), 256)
        for tile in stage.geo.tiles:
            for prim in tile.prims:         # no panel reaches into the next texture
                self.assertEqual(len({u // 64 for u, _ in prim.uv}), 1)
        # The two polygons the arcade's data maps to the wrong picture.
        for corner, texture in (((-1170, -441, 1765), (192, 128)), ((4688, -2008, 35), (63, 128))):
            self.assertIn(texture, [p.uv[p.idx.index(k)] for t in stage.geo.tiles for p in t.prims
                                    for k in p.idx if t.verts[k] == corner])
        # The sky goes on below the hills; the floor darkens with the distance.
        self.assertEqual(stage.farbg.rows, 7)
        self.assertLess(stage.floor.fog, 0)
        owned = {}
        for i, (_, x, y, w, h, _) in enumerate(stage.rects):
            for line in range(y, y+h):
                for col in range(x, x+w, 16):
                    self.assertEqual(owned.setdefault((col, line), i), i)

    def test_open_mesh(self):
        indices, pal = wh.chain_link()
        self.assertEqual(pal[0], 0)
        self.assertGreater((indices == 0).mean(), .6)
        self.assertTrue(indices[0].all() and indices[:, 0].all())

    def test_mountain_training(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / mountain.OUTPUT.name
            mountain.build(out)
            stage = wh.g.pack.load(out)
            data = out.read_bytes()
        sections = wh.packs.classic.sections(data)
        self.assertFalse({'FIXW','COLL'} & sections.keys())
        self.assertEqual(wh.packs.on_wolf(data), 0)
        self.assertIsNotNone(wh.packs.font_place(data))
        self.assertEqual(len(stage.floor.quads), 100)
        fb = stage.farbg
        self.assertEqual(fb.ring, fb.cols)
        for row in fb.cluts:
            def palette(c):
                x, y = (c & 63)*16, c >> 6
                return stage.vram[y,x:x+16].tolist()
            self.assertEqual(palette(row[0]),palette(row[-1]))
        # The runtime reads the relocated palette, including transparent ink 0.
        ground, *_, shape, page, clut, u, v, w, h, falling = struct.unpack_from(
            '<6h4xh2H4Bh', sections['FTHR'])
        self.assertEqual((ground,shape,w,h,falling),(0,8,32,32,32))
        # The leaves on the ground are in the floor's pictures.
        cells = {word for row in stage.floor.cells for word in row}
        self.assertTrue(9 <= len(cells) <= 4*mountain.LITTERS)
        self.assertGreaterEqual(clut >> 6,512)
        inks = palette(clut)
        self.assertEqual(inks[0],0)
        self.assertTrue(all(inks[1:]))
        x = (page & 15)*64 + u//4
        y = ((page & 16)<<4) + ((page & 2048)>>2) + v
        for offset in (0,8):
            words = stage.vram[y:y+h,x+offset:x+offset+8]
            self.assertTrue(words.any())
            self.assertFalse(words[0,0])
        colors = set()
        layers = {}
        for tile in stage.geo.tiles:
            self.assertLessEqual(len(tile.verts),256)
            # The rolling floor cannot draw over the scenery.
            self.assertFalse(tile.layer_b)
            for prim in tile.prims:
                pts = [tile.verts[i] for i in prim.idx]
                self.assertEqual(len(set(pts)),4)
                colors.update(prim.colors)
                layers.setdefault(tile.slot,[]).append(pts)
        # The dusk on the vertices: warm lights, violet shades, none burnt out.
        self.assertGreater(len(colors),200)
        inks = np.array([c[:3] for c in colors])
        self.assertLess(inks.max(),200)
        self.assertTrue((inks[:,0] > inks[:,2]+50).any() and (inks[:,2] > inks[:,0]+20).any())
        self.assertEqual((stage.floor.kind,stage.floor.fog),(0,mountain.FLOOR_DUSK))
        self.assertEqual(set(layers),{slot for _,slot in mountain.LAYERS.values()})
        # As on Eddy's stage the fight floor is bare. From 10 m out lies a
        # terrace, drawn before all else and closed all the way round.
        def radius(p):
            return np.hypot(p[0],p[2])

        def sides(quads):
            return Counter(frozenset((q[i],q[j])) for q in quads for i,j in ((0,1),(2,3),(0,2),(1,3)))
        shadow = [q for q in layers[15] if all(y >= -1 for _,y,_ in q)]
        backing = [q for q in layers[15] if q not in shadow and q[2][1] == q[3][1] == 0]
        ground = [q for q in layers[15] if q not in shadow and q not in backing]
        self.assertEqual((len(shadow),len(backing),len(ground)),(48,48,144))
        rims = {frozenset(q[:2]) for q in backing}
        for edge,n in sides(ground).items():
            outside = all(radius(p) > 2249 for p in edge)
            self.assertEqual(n,1 if outside or edge in rims else 2)
        # Law's wall: upright and closed all the way round, in two courses.
        props = layers[mountain.LAYERS['wall'][1]]
        base = [q for q in props if q[2][1] == q[3][1] == 0]
        lows = {frozenset(q[:2]) for q in base}
        crest = [q for q in props if frozenset(q[2:]) in lows]
        wall = base+crest
        self.assertEqual((len(base),len(crest)),(48,48))
        feet = {frozenset(q[2:]) for q in base}
        self.assertEqual(feet,{frozenset(q[2:]) for q in backing})
        self.assertEqual(feet,{frozenset(q[:2]) for q in shadow})
        self.assertEqual(set(Counter(p for q in base for p in q[2:]).values()),{2})
        self.assertGreaterEqual(min(radius(p) for q in base for p in q),999)
        self.assertLess(max(radius(p) for q in crest for p in q),1100)
        # Its picture is solid from the 19th row, 1.7 cm each, so it covers
        # the joint behind it and the feet of the railing. Low for the most
        # part, with a few bluffs, one of them under the statue.
        heights = {}
        def bearing(p):
            return round(np.degrees(np.arctan2(p[0],p[2]))/7.5) % 48
        edges = {bearing(p): p for q in backing for p in q[:2]}
        self.assertEqual(len(edges),48)
        for q in crest:
            for top in q[:2]:
                edge = edges[bearing(top)]
                self.assertAlmostEqual(edge[1]-top[1],mountain.COVER,delta=1)
                heights[round(np.degrees(np.arctan2(edge[0],edge[2])))] = -top[1]
        self.assertGreater(mountain.COVER-19*1.7,0)
        self.assertLess(max(heights.values()),112)
        self.assertLess(sorted(heights.values())[len(heights)//4],75)
        self.assertGreater(min(h for a,h in heights.items() if -28 < a < -10),88)
        # Every sprite stands behind the wall; the railing follows the slope.
        for slot, quads in layers.items():
            for q in quads:
                if slot != 15 and q not in wall:
                    for x,y,z in q:
                        self.assertGreater(np.hypot(x,z),1080)
                        self.assertLess(y,-15)
        rail = layers[mountain.LAYERS['rail'][1]]
        for q in rail:
            for x,y,z in q[2:]:
                self.assertAlmostEqual(-y,mountain.bank_height(x,z)-2,delta=1.5)
        # The wind: the crowns' and the sword's cells, their frames all in
        # step, on picture cells of the pack, their first the pack's own.
        anim = sections['T2AN']
        count, = struct.unpack_from('<I',anim)
        self.assertTrue(12 <= count <= 24,count)
        at, places = 4, set()
        for _ in range(count):
            kind,x,y,w,h,period,entries,frames,_ = struct.unpack_from('<4s8H',anim,at)
            self.assertEqual((kind,w,h,period,entries,frames),
                             (b'ANIM',16,64,mountain.WIND_PERIOD,mountain.WIND_FRAMES,mountain.WIND_FRAMES))
            self.assertEqual(struct.unpack_from(f'<{entries}H',anim,at+20),tuple(range(frames)))
            pixels = np.frombuffer(anim,'<u2',w*h*frames,at+20+2*entries).reshape(frames,h,w)
            np.testing.assert_array_equal(pixels[0],stage.vram[y:y+h,x:x+w])
            self.assertTrue((pixels[1:] != pixels[0]).any())
            places.add((x,y))
            at += 20+2*entries+2*w*h*frames
        self.assertEqual((at,len(places)),(len(anim),count))
        # The statue and the pavilion are broad and hardly bowed.
        for lo,hi in ((-785,-95),(187,933)):
            spot = [p for q in layers[mountain.LAYERS['landmark'][1]] for p in q
                    if lo <= p[0] <= hi and 1640 <= p[2] <= 1680]
            self.assertGreaterEqual(max(p[0] for p in spot)-min(p[0] for p in spot),680)
            self.assertLessEqual(max(p[2] for p in spot)-min(p[2] for p in spot),40)

    def test_dojo(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / dojo.OUTPUT.name
            dojo.build(out)
            stage = wh.g.pack.load(out)
            data = out.read_bytes()
        sections = wh.packs.classic.sections(data)
        self.assertFalse({'MIRR','T2MR'} & sections.keys())
        plane, = struct.unpack_from('<h',sections['T2PL'])
        self.assertEqual(plane,-1000)
        # Match the actual rack with its reflected GT4s, including its palette
        # and UV at each vertex. Reflection reverses face winding.
        tiles = sections['T2TL']
        pitch,count = struct.unpack_from('<2I',tiles)
        self.assertEqual((pitch,count),(225,256))
        pos = 8
        reflected = set()
        for _ in range(count):
            nv,nq = struct.unpack_from('<2H',tiles,pos+4)
            pos += 8
            verts = [struct.unpack_from('<3h',tiles,pos+8*i) for i in range(nv)]
            self.assertTrue(all(x <= plane for x,y,z in verts))
            pos += nv*8
            for _ in range(nq):
                pr = wh.g.pack.prim_from(tiles,pos)
                pos += 40
                for i,uv in zip(pr.idx,pr.uv):
                    reflected.add((verts[i],uv,pr.clut))
        self.assertEqual(pos,len(tiles))
        self.assertFalse({'FIXW','COLL'} & sections.keys())
        self.assertEqual(len(stage.floor.quads), 100)
        self.assertEqual(stage.farbg.ring, stage.farbg.cols)
        self.assertEqual(wh.packs.on_wolf(data), 0)
        self.assertIsNotNone(wh.packs.font_place(data))
        inks = set()
        for _,x,y,w,h,_ in stage.rects:
            self.assertTrue(0 <= x < x+w <= 1024 and 512 <= y < y+h <= 1024)
            if h == 1:
                inks.update(stage.vram[y,x:x+w])
        self.assertIn(0, inks)
        self.assertLessEqual(len(inks), 256)
        # Keep the left wall open for the live mirror and all five bags on their chains.
        windows = {}
        rack = 0
        structure = set()
        self.assertEqual(stage.geo.tile_size,225)
        for index,tile in enumerate(stage.geo.tiles):
            r,c = divmod(index,16)
            self.assertEqual(tile.slot,1+min(abs(r-7),abs(r-8))+min(abs(c-7),abs(c-8)))
            self.assertFalse(tile.layer_b)
            structure.update(tile.verts)
            self.assertLessEqual(len(tile.verts), 256)
            for prim in tile.prims:
                pts = [tile.verts[i] for i in prim.idx]
                self.assertEqual(len(set(pts)),4)
                if all(x == plane for x,y,z in pts):
                    ys = [y for x,y,z in pts]
                    zs = [z for x,y,z in pts]
                    self.assertTrue(max(zs) <= -600 or min(zs) >= 600 or
                                    max(ys) <= -310 or min(ys) >= -25 or
                                    (max(zs)-min(zs)==36 and abs(sum(zs))==1600))
                if all(x == 1340 for x,y,z in pts):
                    rack += 1
                    for (x,y,z),uv in zip(pts,prim.uv):
                        self.assertIn(((2*plane-x,y,z),uv,prim.clut),reflected)
                xs,ys,zs = zip(*pts)
                if set(ys) == {-550}:
                    self.assertTrue(-982 <= min(zs) < max(zs) <= 982)
                    self.assertTrue(-982 <= min(xs) < max(xs) <= 982)
                if set(zs) == {1000} and min(ys) < -78 and max(ys) > -310:
                    for center in (-600,-200,200,600):
                        if min(xs) < center+105 and max(xs) > center-105:
                            self.assertIn((min(xs),max(xs)),((center-105,center),(center,center+105)))
                            self.assertTrue(-310 <= min(ys) < max(ys) <= -78)
                            windows.setdefault(center,set()).add(prim.clut)
        # Detached bag rests on the parquet, clear of the last hanging bag.
        for i in range(5):
            for y in (0,-82):
                self.assertIn((1060+60*i,y,882-40*i),structure)
        # Full-height walls meet the parquet, with no side platforms.
        self.assertEqual(min(y for x,y,z in structure),-550)
        self.assertEqual(min(x for x,y,z in structure),plane)
        self.assertFalse(any(y == -50 and abs(x) >= 1000 for x,y,z in structure))
        for side in (-1,1):
            for z in (-1000,1000):
                edge = plane if side<0 else 1400
                self.assertIn((edge,-550,z),structure)
                self.assertIn((edge,0,z),structure)
            for z in (-400,400):
                for height in (0,399,437,512,550):
                    self.assertIn((side*982,-height,z if height>399 else z-18),structure)
            self.assertIn((side*800,0,-1232),structure)
        # Skirting, wall and cornice meet at both entrance returns.
        for x in (-800,800):
            for z in (-1000,-1232):
                for y in (0,-25,-376,-399):
                    self.assertIn((x,y,z),structure)
        # The weights face into the room along the same wall as the bench.
        for z in (-619,-759):
            for y in (0,-116):
                self.assertIn((1214,y,z-5),structure)
                self.assertIn((1214,y,z+5),structure)
        for z in (-290,290):
            self.assertIn((1340,-283,z),structure)
            self.assertIn((1220,0,z),structure)
        for x,z in ((-815,-949),(-843,-687)):
            self.assertIn((x,-160,z),structure)
        # Each pad corner joins three faces. Interior seams join two
        # adjacent sections on each of the two meeting surfaces.
        uses = Counter(tile.verts[i] for tile in stage.geo.tiles
                       for pr in tile.prims for i in pr.idx)
        for y in (-72,-54):
            for x,z in ((-646,-758),(-638,-839),(-833,-777),(-825,-859)):
                self.assertEqual(uses[x,y,z],3)
            for x,z in ((-771,-771),(-709,-764),(-762,-852),(-700,-846)):
                self.assertEqual(uses[x,y,z],4)
        for axis,depth,count in ((2,-1110,20),(0,1220,20),(0,1214,4),(2,-870,0)):
            panels = [(tile,pr) for tile in stage.geo.tiles for pr in tile.prims
                      if all(tile.verts[i][axis] == depth for i in pr.idx)]
            self.assertEqual(len(panels),count)
            for tile,pr in panels:
                if depth == -1110:
                    xs = [tile.verts[i][0] for i in pr.idx]
                    self.assertEqual(max(xs)-min(xs),100)
                    self.assertTrue(170 <= min(xs) and max(xs) <= 725)
                    if min(xs) == 170:
                        self.assertLess(tile.slot,6)
                    self.assertTrue(max(xs) <= 375 or min(xs) >= 425)
                for i,uv in zip(pr.idx,pr.uv):
                    x,y,z = tile.verts[i]
                    self.assertIn(((2*plane-x,y,z),uv,pr.clut),reflected)
        self.assertEqual(rack,24)
        self.assertEqual(len(windows), 4)
        self.assertEqual(len({frozenset(c) for c in windows.values()}), 4)

        # The windows' light: four windows of 4 x 4 panes, each in line with its
        # window, on the parquet between the window wall and the back wall.
        sun = sections['T2SL']
        panes = list(struct.iter_unpack('<8h',sun[8:]))
        self.assertEqual((struct.unpack_from('<I',sun)[0],len(panes)),(64,64))
        for i,(x0,x1,z0,z1,fx,fz,l0,l1) in enumerate(panes):
            middle = (-600,-200,200,600)[i//16]
            self.assertTrue(middle-105 < x0 < x1 < middle+105)
            self.assertTrue(1000 > z0+fz > z0 > z1 > z1-fz > -1000)
            self.assertTrue(x1-x0 > 2*fx > 0 and z0-z1 > 2*fz > 0 and 256 >= l0 >= l1 > 0)
        # Vertex colours: the walls' corners differ, two faces meeting on a wall agree.
        light = {}
        for tile in stage.geo.tiles:
            for pr in tile.prims:
                pts = [tile.verts[i] for i in pr.idx]
                if all(x == 1400 and -376 <= y <= -25 for x,y,z in pts):
                    for pt,rgb in zip(pts,pr.colors):
                        light.setdefault(pt,set()).add(tuple(rgb))
        self.assertTrue(light and all(len(c) == 1 for c in light.values()))
        self.assertGreater(len(set.union(*light.values())),10)

        # The room's shell, drawn under the engine's tiles: the whole ceiling, all
        # of it faces of the room.
        def spots(shell):
            pos,mine = 8,set()
            for _ in range(struct.unpack_from('<2I',shell)[1]):
                nv,nq = struct.unpack_from('<2H',shell,pos+4)
                verts = [struct.unpack_from('<3h',shell,pos+8+8*i) for i in range(nv)]
                pos += 8+8*nv
                for _ in range(nq):
                    mine.add(frozenset(verts[i] for i in wh.g.pack.prim_from(shell,pos).idx))
                    pos += 40
            self.assertEqual(pos,len(shell))
            return mine

        drawn = {frozenset(tile.verts[i] for i in pr.idx) for tile in stage.geo.tiles for pr in tile.prims}
        mine = spots(sections['T2SH'])
        self.assertLess(mine,drawn)
        self.assertEqual(spots(sections['T2SR']),drawn)     # Photo Mode's: the whole room
        self.assertEqual(sum(all(y == -550 for x,y,z in f) for f in mine),100)

        # The tracksuit's six cells of the rack, and the same ones with the bare hanger.
        suit = sections['T2SU']
        cells, = struct.unpack_from('<2H',suit)[:1]
        self.assertEqual((cells,len(suit)),(6,4+6*8+2*6*2080))
        drawn = {pr.clut for tile in stage.geo.tiles for pr in tile.prims
                 if all(tile.verts[i][0] == 1340 for i in pr.idx)}
        for k in range(cells):
            x,y,cx,cy = struct.unpack_from('<4H',suit,4+8*k)
            self.assertIn(cy<<6|cx>>4,drawn)
            own,bare = (suit[4+48+2080*(k+six):][:2080] for six in (0,6))
            self.assertEqual(own,stage.vram[y:y+64,x:x+16].astype('<u2').tobytes()
                             +stage.vram[cy,cx:cx+16].astype('<u2').tobytes())
            self.assertNotEqual(own,bare)

        # One shared object with the chain and the curved bag, five independent hooks.
        model = sections['T2OB']
        models,nv,np = struct.unpack_from('<I2H', model)
        self.assertEqual((models,np), (1,26))
        vertices = list(struct.iter_unpack('<4h', model[8:8+nv*8]))
        self.assertEqual({x for x,y,z,_ in vertices if y == 0}, {-7,7})
        self.assertIn((0,252,0,0), vertices)
        self.assertEqual(struct.unpack_from('<I',model,8+nv*8+np*40)[0],5)
        motion = sections['T2OA']
        self.assertEqual(struct.unpack_from('<H',motion)[0],204)
        hooks = list(struct.iter_unpack('<6h',motion[4:]))
        self.assertEqual(len({x for x,*_ in hooks}),5)
        self.assertEqual(len(sections['T2RT']),4096*4)
        for x,y,z,period,phase,amplitude in hooks:
            self.assertEqual((y,z),(-550,810))
            self.assertTrue(330 <= period <= 420 and 0 <= phase < period)
            self.assertTrue(0 < amplitude <= 24)
