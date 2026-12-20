"""tools/legacy_costumes.py and tools/legacy/: the converted models' TIMs read and written
back, shared palettes made once, and Heihachi's TEKKEN 2 HAKAMA on the player's own TTT1
import (skipped without one)."""
import struct, sys, tempfile, unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
try:
    import numpy as np
    from PIL import Image
    from legacy import tim as T, paint as P, surface as S, heihachi as H, pjack as PJ, jack2 as J2, michelle as MI, law as LW, king as KG, ganryu as GA, nina as NI, yoshimitsu as YO, armorking as AK, anna as AN, kazuya as KZ, devil as DE, wang as WA
    import legacy_costumes as L
except ImportError:                                  # numpy / Pillow absent
    np = None


def tim(bpp, clut_xy, image_xy, pal, idx):
    """One TIM: palette `pal` (16 or 256 colours) and indices idx (rows of texels)."""
    h, w = len(idx), len(idx[0])
    if bpp == 4:
        raw = bytes((idx[y][x] | idx[y][x + 1] << 4) for y in range(h) for x in range(0, w, 2))
        words = w // 4
    else:
        raw = bytes(i for row in idx for i in row)
        words = w // 2
    clut = struct.pack('<I4H', 12 + 2 * len(pal), *clut_xy, len(pal), 1) + struct.pack(f'<{len(pal)}H', *pal)
    image = struct.pack('<I4H', 12 + len(raw), *image_xy, words, h) + raw
    return struct.pack('<II', 0x10, 8 if bpp == 4 else 9) + clut + image


def user_layers(test, costume: str) -> dict:
    """The costume's touch-up layers by tile ({k: RGBA}), from the developers' plain layers (the paint pack is
    closed in the tests: no disc); the test skipped without them."""
    if not P.DEV_PAINT.is_dir():
        test.skipTest(f'no plain paint layers ({P.DEV_PAINT}: tools/legacy_paint_pack.py extract)')
    return {int(n[4:]): img for n, img in P.layers(costume).items()}


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class TimTest(unittest.TestCase):
    def test_read_and_written_back_alike(self):
        pal = [0, 0x001f, 0x03e0, 0x7c00] + [0] * 12
        data = tim(4, (0, 1), (64, 0), pal, [[0, 1, 2, 3], [3, 2, 1, 0]]) + tim(4, (0, 1), (68, 0), pal, [[1, 1, 1, 1], [2, 2, 2, 2]])
        tiles = T.parse(data)
        self.assertEqual([t.rect for t in tiles], [(64, 0, 1, 2), (68, 0, 1, 2)])
        before = [T.decode(data, t) for t in tiles]
        out = bytearray(data)
        T.encode(out, tiles, {0: before[0]})
        self.assertEqual(len(out), len(data))
        for t, b in zip(T.parse(bytes(out)), before):
            self.assertTrue((T.decode(bytes(out), t) == b).all())

    def test_a_shared_palette_made_once(self):
        pal = [0, 0x001f] + [0] * 14
        data = tim(4, (16, 1), (64, 0), pal, [[1] * 4] * 2) + tim(4, (16, 1), (72, 0), pal, [[1] * 4] * 2)
        tiles = T.parse(data)
        rng = np.random.default_rng(1)
        painted = T.decode(data, tiles[0]).copy()
        painted[..., :3] = rng.integers(0, 256, painted[..., :3].shape)     # 8 colours of their own
        out = bytearray(data)
        T.encode(out, tiles, {0: painted})
        a, b = T.parse(bytes(out))
        self.assertEqual(T.palette(bytes(out), a), T.palette(bytes(out), b))   # the copies agree
        self.assertTrue((T.decode(bytes(out), b)[..., :3] == T.decode(data, tiles[1])[..., :3]).all())

    def test_the_users_full_palette_kept(self):
        """16 colours, none transparent: the user's paint keeps them all (entry 0 a colour); the recipes' own cut to 15."""
        pal = [0x0421 * (k + 1) for k in range(16)]
        data = tim(4, (0, 1), (64, 0), pal, [list(range(16))] * 2)
        tiles = T.parse(data)
        img = T.decode(data, tiles[0]).copy()
        img[:, 0, :3] = T.rgba15(T.to15(200, 40, 40))[:3]              # a colour in place of one: still 16
        out = bytearray(data); T.encode(out, tiles, {0: img}, full=True)
        self.assertTrue((T.decode(bytes(out), T.parse(bytes(out))[0]) == img).all())
        out = bytearray(data); T.encode(out, tiles, {0: img})
        self.assertEqual(T.palette(bytes(out), T.parse(bytes(out))[0])[0], 0)

    def test_too_many_colours_cut_to_the_palette(self):
        data = tim(4, (0, 1), (64, 0), [0, 1] + [0] * 14, [[1] * 8] * 8)
        tiles = T.parse(data)
        img = T.decode(data, tiles[0]).copy()
        img[..., 0] = np.arange(64).reshape(8, 8) * 4
        out = bytearray(data)
        T.encode(out, tiles, {0: img})
        pal = T.palette(bytes(out), T.parse(bytes(out))[0])
        self.assertEqual(pal[0], 0)
        self.assertLessEqual(len(set(pal[1:]) - {0}), 15)

    def test_an_unknown_layout_is_not_painted(self):
        data = tim(4, (0, 1), (64, 0), [0, 1] + [0] * 14, [[1] * 4] * 2)
        with self.assertRaises(ValueError):
            H.tekken2_hakama_tiles(data)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class HeihachiTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1:
            self.skipTest('no TTT1 import beside the add-on')

    def test_tekken2_hakama(self):
        self.addCleanup(setattr, P, 'LAYERS', None)                   # convert() closes the paint pack (no disc)
        with tempfile.TemporaryDirectory() as d:
            names = L.convert(ADDON.parents[1], Path(d), None, self.ttt1, say=lambda s: None)
            self.assertNotIn('King-Legacy-1.tim', names)            # its materials are in the closed pack
            self.assertIn('Heihachi-Legacy-1.tim', names)
            src = (self.ttt1 / f'{H.P3}.tim').read_bytes()
            new = (Path(d) / 'Heihachi-Legacy-1.tim').read_bytes()
            from legacy import smooth as SM                         # P3's model, Gouraud-shaded (the user's, 2026-12-12)
            m3 = (Path(d) / 'Heihachi-Legacy-1.3dm').read_bytes()
            self.assertEqual(m3, SM.gouraud((self.ttt1 / f'{H.P3}.3dm').read_bytes(), new,
                                            (self.ttt1 / 'Heihachi-TTT1-idle.poses').read_bytes())[0])
            self.assertEqual(SM.gouraud(m3, new, (self.ttt1 / 'Heihachi-TTT1-idle.poses').read_bytes())[0], m3)
        self.assertEqual(len(new), len(src))
        tiles = T.parse(new)
        mean = lambda k: T.decode(new, tiles[k])[T.decode(new, tiles[k])[..., 3] > 0][:, :3].mean(0)
        r, g, b = mean(7)
        self.assertGreater(min(r, g, b), 170)                     # the sash white
        r, g, b = mean(19)
        self.assertTrue(r > g * 2 and b > g * 2 and r < 120)       # the hakama dark maroon
        before = T.decode(src, T.parse(src)[2])
        after = T.decode(new, tiles[2])
        teeth = (slice(40, 46), slice(27, 32))                   # the gritted teeth stay
        self.assertLess(np.abs(after[teeth].astype(int) - before[teeth].astype(int)).mean(), 12)
        brows = (slice(8, 12), slice(9, 18))                     # the brows darker
        self.assertLess(P.luma(after[brows]).mean(), P.luma(before[brows]).mean())

    def test_black_dogi(self):
        """Paul's body (his own arms) under Heihachi's head, keeping the PS1 engine's rules (no
        stray triangles); its originals keep them too. Without a Tekken 2 disc: no tiger. The
        gloves off: no black leather left on them."""
        from legacy import graft as GR
        said = []
        f = H.black_dogi(self.ttt1, None, say=said.append)
        self.assertEqual(set(f), {'3dm', 'relocs', 'tim', 'face', 'acc'})
        self.assertEqual(GR.engine_faults(f['3dm']), [])
        for n in (H.P3, H.PAUL_P1):
            self.assertEqual(GR.engine_faults((self.ttt1 / f'{n}.3dm').read_bytes()), [])
        self.assertTrue(any('without the tiger' in s for s in said))
        self.assertTrue(any('the neck on' in s and 'anchors' in s for s in said))
        # every prim (the neck's seam too) on a tile of the new texture
        from legacy import model as G
        import fmt as F
        m, tiles = f['3dm'], T.parse(f['tim'])
        for r in range(1, 22):
            if F.row(m, r)[2] > 2:
                for k, mat, uv in F.parse_c_ps1(G.block(m, F.row(m, r)[2])):
                    GR.find_tile(tiles, mat, uv)
        rd = lambda n, e: (self.ttt1 / f'{n}.{e}').read_bytes()
        body_tim = rd(H.PAUL_P1, 'tim')
        bt = T.parse(body_tim)
        palm = T.decode(body_tim, bt[H.PALM])
        back = H.fingers_on_back(rd(H.PAUL_P1, '3dm'), body_tim, palm, T.decode(body_tim, bt[H.BACK]))
        px = back[P.solid(back)]                                  # the black leather gone: the palm's skin
        self.assertGreater(P.skin_mask(px[None])[0].mean(), .8)
        self.assertGreater(P.luma(px[None]).mean(), .3)
        # YOUNG DOGI: the same model (the user's neck fix on both, when the paint has it), the hair darker
        y = H.young_dogi(self.ttt1, None, say=lambda s: None)
        self.assertEqual(y['3dm'], f['3dm'])
        light = lambda tim: np.mean([P.luma(T.decode(tim, t)).mean() for t in T.parse(tim)])   # the whole texture
        self.assertLess(light(y['tim']), light(f['tim']))
        self.assertEqual([k for k, _, _ in H.COSTUMES], [1, 2, 3])

    def test_dogi_fixed(self):
        """LEGACY 2 and 3 with the pack's model fix (the neck join, 2026-12-18): sound for the engine, its pointers
        its .relocs, its prims on the texture's tiles."""
        from legacy import graft as GR, yoshimitsu
        import legacy_paint_pack
        disc = legacy_paint_pack.known_disc()
        if not disc or not disc.is_file(): self.skipTest('no Tekken 2 disc known to the setup')
        self.addCleanup(setattr, P, 'LAYERS', None)
        P.open_layers(disc, lambda s: None)
        for k, recipe in ((2, H.black_dogi), (3, H.young_dogi)):
            self.assertIn('model', P.layers(f'Heihachi-Legacy-{k}', 'model'))
            f = recipe(self.ttt1, disc, say=lambda s: None)
            m, tiles = f['3dm'], T.parse(f['tim'])
            self.assertEqual(GR.engine_faults(m), [])
            self.assertEqual(yoshimitsu.relocs(m), f['relocs'])
            for r in range(1, 27):
                if GR.F.row(m, r)[2] > 2:
                    for _, mat, uv in GR.F.parse_c_ps1(GR.G.block(m, GR.F.row(m, r)[2])): GR.find_tile(tiles, mat, uv)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class PjackTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{PJ.P1}.tim').is_file():
            self.skipTest('no TTT1 import (P.Jack) beside the add-on')

    def test_tekken2_blue(self):
        """P1's clothes blue (the camouflage, the tank top, the cap), the metal as it was."""
        self.assertEqual([k for k, _, _ in PJ.COSTUMES], [1])
        self.assertIn(PJ, L.FIGHTERS)
        f = PJ.tekken2_blue(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs'})
        self.assertEqual(f['3dm'], (self.ttt1 / f'{PJ.P1}.3dm').read_bytes())
        old = (self.ttt1 / f'{PJ.P1}.tim').read_bytes()
        tiles = T.parse(old)
        self.assertEqual([t.rect for t in T.parse(f['tim'])], PJ.P1_LAYOUT)

        def hue_share(data, k, lo, hi):
            img = T.decode(data, tiles[k])
            lab = P.lab(img[..., :3].astype(float))[P.solid(img)]
            c, h = np.hypot(lab[:, 1], lab[:, 2]), np.degrees(np.arctan2(lab[:, 2], lab[:, 1]))
            return ((c > 6) & (h > lo) & (h < hi)).mean()
        for k in PJ.CAMO + PJ.CAP + (6, 15):
            self.assertLess(hue_share(f['tim'], k, 80, 180), .02, k)          # no green left
            self.assertGreater(hue_share(f['tim'], k, -130, -40), .5, k)      # blue
        for k in (0, 8, 11, 16, 17, 18, 19, 21, 22):                         # the metal, its cables: as they were
            self.assertTrue((T.decode(f['tim'], tiles[k]) == T.decode(old, tiles[k])).all(), k)
        # the metal chest beside the tank top (9, 10, 13, 14): its greenish greys (chroma under 8) not
        # blue (specks on the back, the user's report, 2026-12-01), the tank top's patches all blue
        for k in (9, 10, 13, 14):
            before, after = T.decode(old, tiles[k]), T.decode(f['tim'], tiles[k])
            lab = P.lab(before[..., :3].astype(float))
            grey = P.solid(before) & (np.hypot(lab[..., 1], lab[..., 2]) < 8)
            c, h = np.hypot(lab[..., 1], lab[..., 2]), np.degrees(np.arctan2(lab[..., 2], lab[..., 1]))
            cloth = PJ.regions(P.solid(before) & (c > 8.5) & (h > 80) & (h < 180), 24)
            grey &= ~cloth & PJ.regions(P.solid(before) & ~cloth, 24)   # a fold inside the cloth is cloth
            alab = P.lab(after[..., :3].astype(float))[grey]
            self.assertLess((np.hypot(alab[:, 1], alab[:, 2]) > 12).mean(), .01, k)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class KingTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{KG.P1}.tim').is_file():
            self.skipTest('no TTT1 import (King) beside the add-on')
        if not P.DEV_PAINT.is_dir():                                 # LEGACY 1's materials: the paint pack's
            self.skipTest(f'no plain paint layers ({P.DEV_PAINT})')

    def test_suspenders(self):
        """P2 whole (its mask P1's, texel by texel), the shirt blue denim, the trousers cream, the shoes
        black, the watch on the right wrist only; P1's tail on its springs; the tie on its own."""
        from legacy import graft as GR, surface as S
        self.assertEqual([k for k, _, _ in KG.COSTUMES], [1, 2, 3])
        self.assertIn(KG, L.FIGHTERS)
        f = KG.suspenders(self.ttt1, say=lambda *a: None)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'acc'})
        m, tim = f['3dm'], f['tim']
        self.assertEqual(GR.engine_faults(m, upto=KG.TIE_ROW + 1), [])
        from legacy import smooth as SM                              # Gouraud: a further pass changes nothing
        self.assertEqual(SM.gouraud(m, tim, (self.ttt1 / KG.IDLE).read_bytes(), reuse=KG.FULL_LISTS)[0], m)
        for r in KG.FULL_LISTS:                                      # the legs too (their lists full)
            fams = SM.parse_b(SM.block(m, SM.row(m, r)[1]))
            self.assertEqual(len(fams[0]) + len(fams[1]), 0, r)
        from legacy import tim as TT                                 # the user's final touch-ups, texel for texel
        layers = user_layers(self, 'King-Legacy-1')
        self.assertTrue(layers)
        for k, over in layers.items():
            img = TT.decode(tim, TT.parse(tim)[k])
            on = over[..., 3] > 0
            self.assertTrue((img[on] == over[on]).all(), k)
        acc = (self.ttt1 / f'{KG.P1}.acc').read_bytes()                  # the tail's springs, the tie's on bone 21
        self.assertEqual(f['acc'][:8 + 28 * 3], acc[:8 + 28 * 3])
        self.assertEqual(struct.unpack_from('<HH12h', f['acc'], 8 + 28 * 3), (21, 0, *KG.TIE_SPRING))
        self.assertEqual(GR.F.row(f['3dm'], KG.TIE_ROW)[7:10], KG.TIE_REST)
        head = (self.ttt1 / f'{KG.P1}.3dm').read_bytes()
        verts = lambda x: GR.Q.parse(GR.G.block(x, GR.F.row(x, KG.HEAD_ROW - 1)[12]))[0]['verts']
        body = (self.ttt1 / f'{KG.P2}.3dm').read_bytes()
        self.assertEqual(verts(m), verts(body))                     # P2's own head
        tail = lambda x: [(GR.F.row(x, r)[3:12], GR.Q.parse(GR.G.block(x, GR.F.row(x, r - 1)[12]))[0]['verts'])
                          for r in KG.TAIL_ROWS]
        self.assertEqual(tail(m), tail(head))                       # its tail: bones and shape
        _, cache = GR.cache_before(m, KG.TAIL_ROWS[0])              # its root on the hip points P1 has
        _, c1 = GR.cache_before(head, KG.TAIL_ROWS[0])
        root = lambda x: [b // 2 for b in GR.Q.parse(GR.G.block(x, GR.F.row(x, KG.TAIL_ROWS[0] - 1)[12]))[0]['g2']]
        for e, e1 in zip(root(m), root(head)):
            self.assertLess(max(abs(cache[e][k] - c1[e1][k]) for k in range(3)), 1.01)
        tiles = T.parse(tim)
        rows_of = lambda rows: [t for t in tiles if t.index in GR.prims_tiles(m, rows, tiles)]

        def mean_lab(rows, keep=lambda t: True):
            px = np.concatenate([T.decode(tim, t)[P.solid(T.decode(tim, t))][:, :3] for t in rows_of(rows) if keep(t)])
            return P.lab(px.astype(float)).mean(0)
        head_tim = (self.ttt1 / f'{KG.P1}.tim').read_bytes()           # the mask: P1's, texel by texel off its surface
        taken = KG.p1_mask(head, head_tim, body, tim, KG.HEAD_TILES)
        px = np.concatenate([img[on & P.solid(img)][:, :3] for img, on in taken.values()])
        ht = T.parse(head_tim)
        p1 = np.concatenate([T.decode(head_tim, ht[i])[P.solid(T.decode(head_tim, ht[i]))][:, :3]
                             for i in GR.prims_tiles(head, (KG.HEAD_ROW,), ht)])
        self.assertLess(np.abs(P.lab(px.astype(float)).mean(0) - P.lab(p1.astype(float)).mean(0)).max(), 8)
        for t in KG.HEAD_TILES:                                      # the tim: those texels as taken (colours quantized)
            img, on = taken[t]
            got = T.decode(tim, tiles[t])
            self.assertLess(np.abs(got[on][:, :3].astype(int) - img[on][:, :3]).mean(), 12, t)
        shirt = mean_lab((1, 2, 11, 15))
        self.assertLess(shirt[2], -30)                               # blue (the neck tile: P1's fur too), no orange
        legs = mean_lab((5, 6, 8, 9))
        self.assertGreater(legs[0], 65)                              # cream trousers (the user's map)
        self.assertLess(np.hypot(legs[1], legs[2]), 20)
        self.assertGreater(legs[2], 2)
        shoe = lambda k: P.lab(T.decode(tim, tiles[k])[..., :3].astype(float))[P.solid(T.decode(tim, tiles[k]))][:, 0]
        self.assertLess(np.median(shoe(17)), 25)                     # black shoes (Tekken 1's King's)
        self.assertGreater(np.percentile(shoe(17), 90), 75)          # their white sole round them
        self.assertGreater(shoe(24).mean(), 70)                      # and under them
        right, left = set(t.index for t in rows_of((13,))), set(t.index for t in rows_of((17,)))
        self.assertTrue(right - left and left - right)               # a band of its own each side
        gold = lambda k: P.lab(T.decode(tim, tiles[k])[..., :3].astype(float))[P.solid(T.decode(tim, tiles[k]))][:, 2].mean()
        self.assertGreater(min(gold(k) for k in right - left), 30)   # the watch: gold
        self.assertLess(max(gold(k) for k in left - right), 10)      # the other wrist: the stock band
        tie = rows_of((KG.TIE_ROW,))                                 # the tie: on the chest, red
        self.assertEqual(GR.F.row(m, KG.TIE_ROW)[6] & 0xff, KG.CHEST_PART)
        lists = lambda x, r: GR.Q.parse(GR.G.block(x, GR.F.row(x, r - 1)[12]))[0]    # issue #50: the points under the
        stores = {(v & 0xff) // 2: v & 0x100 for v in lists(m, KG.CHEST_MESH)['tails'][3]}     # straps the chest's alone
        for r, entries in KG.PINNED.items():
            for e in entries:
                self.assertEqual(stores[e], 0)
                self.assertIn(2 * e, lists(m, r)['g2'])
                self.assertNotIn(e, [(v & 0xff) // 2 for v in lists(m, r)['tails'][1]])
        self.assertEqual(lists(m, KG.CHEST_MESH)['verts'], lists(body, KG.CHEST_MESH)['verts'])
        self.assertEqual(len(tie), 1)
        red = P.lab(T.decode(tim, tie[0])[..., :3].astype(float))[P.solid(T.decode(tim, tie[0]))]
        self.assertGreater(np.median(red[:, 1]), 25)


    def test_tekken1_p3(self):
        """LEGACY 2: LEGACY 1 recoloured only (the same model and Gouraud, the same tiles' shapes): the shirt
        white with its creases, the trousers red, the straps brown; the module's colours LEGACY 1's after."""
        from legacy import graft as GR, smooth as SM
        import numpy as np
        one = KG.suspenders(self.ttt1, say=lambda *a: None)
        two = KG.tekken1_p3(self.ttt1, say=lambda *a: None)
        self.assertEqual(KG.STRAP, KG.LOOK_1['STRAP'])
        self.assertEqual(set(two), set(one))
        self.assertEqual(two['acc'], one['acc'])
        self.assertEqual(GR.engine_faults(two['3dm'], upto=KG.TIE_ROW + 1), [])
        self.assertEqual(SM.gouraud(two['3dm'], two['tim'], (self.ttt1 / KG.IDLE).read_bytes(), reuse=KG.FULL_LISTS)[0],
                         two['3dm'])
        tim, tiles = two['tim'], T.parse(two['tim'])
        self.assertEqual([t.rect for t in tiles], [t.rect for t in T.parse(one['tim'])])
        lab = lambda k: P.lab(T.decode(tim, tiles[k])[P.solid(T.decode(tim, tiles[k]))][:, :3].astype(float))
        for k in (9, 10):                                            # white, its creases kept
            L = lab(k)
            self.assertGreater(np.median(L[:, 0]), 75)
            self.assertLess(np.hypot(np.median(L[:, 1]), np.median(L[:, 2])), 12)
            self.assertGreater(L[:, 0].std(), 3)
        for k in KG.TROUSERS:                                        # red
            self.assertGreater(np.median(lab(k)[:, 1]), 35, k)
        brown = P.lab(np.array([KG.BROWN], float))[0]                # the straps: brown texels on the back
        self.assertGreater((np.linalg.norm(lab(11) - brown, axis=1) < 12).mean(), .05)
        layers = user_layers(self, 'King-Legacy-2')                 # the user's touch-ups of LEGACY 2, texel for texel
        self.assertTrue(layers)
        for k, over in layers.items():
            on = over[..., 3] > 0
            self.assertTrue((T.decode(tim, tiles[k])[on] == over[on]).all(), k)
        for k in KG.HEAD_TILES:                                      # the mask as LEGACY 1's
            self.assertEqual(T.decode(tim, tiles[k]).tolist(), T.decode(one['tim'], T.parse(one['tim'])[k]).tolist(), k)

    @staticmethod
    def made_up_t2():
        """King's Tekken 2 TIMs as tekken2.king_tiles gives them, made up (no disc in the tests)."""
        rng = np.random.default_rng(3)
        def tile(h, w, colour, spread=24):
            img = np.zeros((h, w, 4), np.uint8)
            img[..., :3] = np.clip(np.array(colour) + rng.normal(0, spread, (h, w, 1)), 8, 255)
            img[..., 3] = 255
            return img
        tr = tile(64, 64, (40, 40, 200))
        tr[10:50, 20:26, :3] = (240, 210, 40)                       # the lightning
        glove = tile(32, 32, (20, 20, 24), 6)
        for r in (9, 15, 21):                                         # studs: Tekken 2's grid
            for c in (9, 15, 21): glove[r - 1:r + 2, c - 1:c + 2, :3] = 230
        knee = np.concatenate([tile(8, 64, (20, 20, 20), 4), tile(12, 64, (40, 40, 200), 10),
                               tile(4, 64, (236, 236, 236), 4), tile(8, 64, (20, 20, 20), 4)])
        return dict(chest=tile(64, 64, (176, 128, 80)), glove=glove, palm=tile(32, 32, (24, 24, 28), 6),
                    trunks=tile(32, 32, (24, 24, 24), 10), trunks_back=tile(32, 32, (28, 28, 28), 10),
                    trousers=tr, knee=knee, boot=tile(32, 32, (22, 22, 24), 8),
                    boot_top=tile(32, 16, (232, 232, 228), 8))

    def test_tekken2(self):
        """LEGACY 3: P1's model (Gouraud), its tail's springs; the trunks black with a yellow-green belt, the
        thighs blue trousers, the soles white, black elbow pads on both arms (the left's pad, the right's
        elbow), Tekken 2's glove on the right hand and on the left; no disc: left out."""
        from legacy import graft as GR, smooth as SM
        with self.assertRaises(ValueError):
            KG.tekken2(self.ttt1, say=lambda *a: None)
        f = KG.tekken2(self.ttt1, say=lambda *a: None, t2=self.made_up_t2())
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'acc'})
        self.assertEqual(f['acc'], (self.ttt1 / f'{KG.P1}.acc').read_bytes())
        self.assertEqual(GR.engine_faults(f['3dm'], upto=KG.TAIL_ROWS[-1] + 1), [])
        self.assertEqual(SM.gouraud(f['3dm'], f['tim'], (self.ttt1 / KG.IDLE).read_bytes(), reuse=KG.W_FULL_LISTS)[0],
                         f['3dm'])
        tim, tiles = f['tim'], T.parse(f['tim'])
        self.assertEqual([t.rect for t in tiles], KG.P1_LAYOUT)
        px = lambda k: T.decode(tim, tiles[k])[P.solid(T.decode(tim, tiles[k]))][:, :3].astype(float)
        lab = lambda k: P.lab(px(k))
        theirs = {int(n[4:]): img for n, img in P.layers('King-Legacy-3').items()}
        def mine(k):                                                  # not the user's touch-ups (their lightning, 2026-12-12)
            img = T.decode(tim, tiles[k])
            m = P.solid(img)
            if k in theirs: m &= theirs[k][..., 3] == 0
            return P.lab(img[m][:, :3].astype(float))
        for k in KG.W_THIGHS:                                         # blue trousers, plain (no yellow) under the user's paint
            L = mine(k)
            self.assertLess(np.median(L[:, 2]), -30, k)
            self.assertEqual((L[:, 2] > 40).sum(), 0, k)
        for k in KG.W_BOOTS:                                          # the boots black, the laces yellow, at the front
            q, on = KG._points(f['3dm'], tiles, k, (KG.W_SHIN,))
            img = T.decode(tim, tiles[k])
            Lb = P.lab(img[..., :3].astype(float))
            boot = on & P.solid(img) & (q[..., 0] > KG.BOOT_TOP + KG.BOOT_COLLAR)
            self.assertLess(np.median(Lb[boot][:, 0]), 25, k)
            yellow = boot & (Lb[..., 2] > 40)
            self.assertTrue((q[..., 1][yellow] < KG.LACE_Y).all(), k)
        self.assertGreater(sum((P.lab(T.decode(tim, tiles[k])[..., :3].astype(float))[..., 2] > 40).sum()
                               for k in KG.W_BOOTS), 10)
        self.assertLess(np.median(lab(KG.W_TRUNKS[0])[:, 0]), 25)    # black trunks, the belt yellow-green
        belt = P.lab(np.array([KG.BELT], float))[0]
        self.assertGreater((np.linalg.norm(lab(KG.W_TRUNKS[0]) - belt, axis=1) < 20).sum(), 20)
        self.assertGreater(np.median(lab(KG.W_SOLE)[:, 0]), 80)       # white soles
        self.assertLess(np.median(lab(KG.W_PAD_L)[:, 0]), 20)         # the left elbow's pad black
        p, on = KG._points(f['3dm'], tiles, 7, (KG.W_FOREARM,))       # the right elbow black, the forearm skin
        _, left = KG._points(f['3dm'], tiles, 7, (KG.W_FOREARM_L,))
        img = T.decode(tim, tiles[7])
        L = P.lab(img[..., :3].astype(float))[..., 0]
        self.assertLess(np.median(L[on & ~left & (p[..., 0] < KG.ELBOW_X)]), 20)
        self.assertGreater(np.median(L[on & (p[..., 0] > 120)]), 35)
        from legacy import graft as GR                               # the gloves: both hands on the glove's three tiles,
        for row in (KG.W_HAND, KG.W_HAND_L):                         # Tekken 2's glove on the back (its studs seen)
            self.assertEqual(GR.prims_tiles(f['3dm'], [row], tiles) - {KG.W_CUFF}, {KG.W_GLOVE, KG.W_PALM, KG.W_GLOVE_REST}, row)
            _, on = KG._points(f['3dm'], tiles, KG.W_GLOVE, (row,))
            img = T.decode(tim, tiles[KG.W_GLOVE])
            L = P.lab(img[on & P.solid(img)][:, :3].astype(float))[:, 0]
            self.assertGreater((L > 60).sum(), 15, row)
        want = KG.glove_tiles(self.made_up_t2(), tiles)[KG.W_GLOVE]  # the glove's tile: the six studs' art, quantized
        img = T.decode(tim, tiles[KG.W_GLOVE])[..., :3].astype(int)
        self.assertLess(np.abs(img - want[..., :3].astype(int)).mean(), 12)
        self.assertEqual(GR.prims_tiles(f['3dm'], [KG.W_HAND_L], tiles) & {KG.W_CUFF}, {KG.W_CUFF})   # the cuffs: a white rim
        cuff = P.lab(T.decode(tim, tiles[KG.W_CUFF])[..., :3].astype(float))[..., 0]
        self.assertGreater(np.median(cuff[:int(tiles[KG.W_CUFF].h * KG.CUFF_RIM)]), 75)
        self.assertLess(np.median(cuff[-4:]), 25)
        for i in (KG.W_PALM, KG.W_GLOVE_REST):                       # the palm and the fingers: dark leather, grained
            L = P.lab(T.decode(tim, tiles[i])[..., :3].astype(float))[..., 0]
            self.assertLess(np.median(L), 25, i)
            self.assertGreater(len(np.unique(L.round())), 4, i)

@unittest.skipIf(np is None, 'numpy / Pillow absent')
class Jack2Test(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{J2.P1}.tim').is_file():
            self.skipTest('no TTT1 import (Jack-2) beside the add-on')

    def test_tekken1_khaki(self):
        """P1's clothes khaki (the camouflage sand and brown, the tank top light khaki), the
        gloves, the boots, the skin and the hair as they were."""
        self.assertEqual([k for k, _, _ in J2.COSTUMES], [1])
        self.assertIn(J2, L.FIGHTERS)
        f = J2.tekken1_khaki(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs'})
        self.assertEqual(f['3dm'], (self.ttt1 / f'{J2.P1}.3dm').read_bytes())
        old = (self.ttt1 / f'{J2.P1}.tim').read_bytes()
        tiles = T.parse(old)
        self.assertEqual([t.rect for t in T.parse(f['tim'])], J2.P1_LAYOUT)

        def lab(data, k):
            img = T.decode(data, tiles[k])
            return P.lab(img[..., :3].astype(float))[P.solid(img)]

        def share(data, k, lo, hi, least=6):
            x = lab(data, k)
            c, h = np.hypot(x[:, 1], x[:, 2]), np.degrees(np.arctan2(x[:, 2], x[:, 1]))
            return ((c > least) & (h > lo) & (h < hi)).mean()
        self.assertLess(share(f['tim'], 2, 100, 180), .02)                   # no green left
        self.assertGreater(share(f['tim'], 2, 55, 95), .9)                   # sand and brown
        # every texel of the trousers warm, the camouflage's nearly grey dark patches and the olive
        # belt too (dark blue-grey among the brown, the user's report, 2026-12-01), the buckle as it was
        for k in J2.CAMO:
            before, after = T.decode(old, tiles[k]), T.decode(f['tim'], tiles[k])
            keep = J2.buckle(before)
            x = P.lab(after[..., :3].astype(float))[P.solid(after) & ~keep]
            c, h = np.hypot(x[:, 1], x[:, 2]), np.degrees(np.arctan2(x[:, 2], x[:, 1]))
            self.assertLess(((c < 10) | (h < 40) | (h > 100)).mean(), .01, k)
            self.assertTrue((after[keep] == before[keep]).all(), k)
        self.assertGreater(J2.buckle(T.decode(old, tiles[3])).sum(), 40)    # the buckle found
        for k in J2.TOP:                                                     # the tank top khaki, lighter
            self.assertGreater(share(f['tim'], k, 60, 90, 12), share(old, k, 60, 90, 12) + .4, k)
            self.assertGreater(lab(f['tim'], k)[:, 0].mean(), lab(old, k)[:, 0].mean() + 10, k)
        for k in (0, 1, 5, 8, 9, 10, 11, 12, 13):                           # gloves, boots, skin, hair
            self.assertTrue((T.decode(f['tim'], tiles[k]) == T.decode(old, tiles[k])).all(), k)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class MichelleTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{MI.P2}.tim').is_file():
            self.skipTest('no TTT1 import (Michelle) beside the add-on')

    def test_tekken1_sweater(self):
        """P2's zebra outfit as her Tekken 1 look: the thighs and the forearms off the shared
        tiles (tile 2 the arms' only, 14/15 the legs' only), the sweater black, the trousers
        white, no zebra left, the belly, the face and the hair as they were; the PS1 engine's
        rules kept (only UVs moved)."""
        from legacy import graft as GR
        self.assertEqual([k for k, _, _ in MI.COSTUMES], [1])
        self.assertIn(MI, L.FIGHTERS)
        f = MI.tekken1_sweater(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'face', 'acc'})
        old_m = (self.ttt1 / f'{MI.P2}.3dm').read_bytes()
        old = (self.ttt1 / f'{MI.P2}.tim').read_bytes()
        tiles = T.parse(old)
        self.assertEqual([t.rect for t in T.parse(f['tim'])], MI.P2_LAYOUT)
        self.assertEqual(GR.engine_faults(f['3dm']), GR.engine_faults(old_m))
        legs, arms = (5, 6, 7, 8, 9, 10), (11, 12, 13, 15, 16, 17)
        self.assertTrue(MI.drawn(old_m, tiles, 2, legs).any())                 # shared before
        self.assertFalse(MI.drawn(f['3dm'], tiles, 2, legs).any())             # not now
        for k in MI.LEGS:
            self.assertTrue(MI.drawn(old_m, tiles, k, arms).any(), k)
            self.assertFalse(MI.drawn(f['3dm'], tiles, k, arms).any(), k)

        paint = MI.tekken1_sweater_tiles(old)                                  # the recipe's paint (under the user's)

        def lab(k):
            img = paint[k]
            return P.lab(img[..., :3].astype(float))[P.solid(img)]
        for k in MI.TOP + MI.SLEEVE_NECK:                                      # black, nothing teal or skin
            x = lab(k)
            self.assertLess(x[:, 0].max(), 30, k)
            self.assertLess(np.hypot(x[:, 1], x[:, 2]).max(), 8, k)
        for k in MI.LEGS:                                                      # white, the zebra gone
            x = lab(k)
            self.assertGreater(x[:, 0].min(), 80, k)
            self.assertLess(x[:, 0].std(), 3, k)
        user = user_layers(self, f'{MI.NAME}-Legacy-1')
        self.assertEqual(sorted(user), [2, 3, 4, 5, 6, 7, 8, 13, 14, 15, 17])
        for k, over in user.items():                                           # the user's paint, every texel of it
            got = T.decode(f['tim'], T.parse(f['tim'])[k])
            mine = over[..., 3] > 0
            self.assertTrue(mine.any(), k)
            self.assertTrue((got[mine] == over[mine]).all(), k)
        for k in (0, 1, 9, 10, 11, 12, 16, 17, 18, 20, 21):                    # faces, hair, belly, gloves (bar the user's paint)
            keep = ~(user[k][..., 3] > 0) if k in user else np.ones((tiles[k].h, tiles[k].words_w * (4 if tiles[k].bpp == 4 else 2)), bool)
            self.assertTrue((T.decode(f['tim'], tiles[k]) == T.decode(old, tiles[k]))[keep].all(), k)
        belt = T.decode(f['tim'], tiles[MI.BUCKLE_TILE])
        y0, y1, _ = MI.belt_rows(T.decode(old, tiles[MI.BUCKLE_TILE]))
        self.assertGreater(P.lab(belt[y0 + 1:y1 - 1, 5:].reshape(-1, 4)[:, :3].astype(float))[:, 2].mean(), 15)   # brown
        self.assertEqual(MI.tekken1_sweater(self.ttt1), f)                     # the same every time

    def test_gouraud(self):
        """The model Gouraud-shaded (smooth.gouraud, the editor's Smooth shading): most flat prims
        (families 0/1) now shaded (2/3), the same prims a row, their textures moved along; the
        positions untouched; every row's borrows from the colour buffer and the cache as before
        (the engine's colours of the other rows); nothing left to do (a pass more changes nothing);
        the .relocs the writer's."""
        from legacy import smooth as SM
        f = MI.tekken1_sweater(self.ttt1)
        tiles = T.parse(f['tim'])
        flat, _ = MI.unshared((self.ttt1 / f'{MI.P2}.3dm').read_bytes(), tiles)
        m = f['3dm']
        self.assertEqual(f['relocs'], SM.Writer(m).write()[1])
        order, before, after, moved = SM.game_order(flat), [0] * 4, [0] * 4, 0
        for r in range(SM.nrows(flat)):
            w0, w1 = SM.row(flat, r), SM.row(m, r)
            self.assertEqual(w0[3:12], w1[3:12], r)                            # the bones
            if w0[12] > 2: self.assertEqual(SM.block(flat, w0[12]), SM.block(m, w1[12]), r)   # the positions
            if w0[1] <= 2: continue
            a, b = SM.parse_b(SM.block(flat, w0[1])), SM.parse_b(SM.block(m, w1[1]))
            self.assertEqual(sum(map(len, a)), sum(map(len, b)), r)
            ca, cb = SM.PrimsC(SM.block(flat, w0[2])), SM.PrimsC(SM.block(m, w1[2]))
            self.assertEqual(sorted(x for fam in ca.fams for x in fam), sorted(x for fam in cb.fams for x in fam), r)
            for k in range(4): before[k] += len(a[k]); after[k] += len(b[k])
            moved += len(b[2]) + len(b[3]) - len(a[2]) - len(a[3])
        self.assertGreater(moved, .6 * (before[0] + before[1]))
        self.assertEqual(after[0] + after[1], before[0] + before[1] - moved)
        borrows = lambda x: {k: v for k, v in SM.reads(x, order, -1).items() if k[1] < 2}
        self.assertEqual(borrows(flat), borrows(m))                            # every row borrows the same colours
        poses = (self.ttt1 / MI.IDLE).read_bytes()
        self.assertEqual(SM.apply(m, f['tim'], poses)[2], 0)                   # nothing left


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class LawTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{LW.P4}.tim').is_file():
            self.skipTest('no TTT1 import (Law) beside the add-on')

    def test_tekken2_orange(self):
        """P4 (white tank top, purple trousers) as his Tekken 2 second costume, no disc (the made-up
        mottle): the tank top orange, cut as the white one, over a dark shirt (the bare skin round it, the
        sleeves), the trousers orange, the sash and
        its tail black, the shoes black; the sash's tail off the bands' tile (row 21 no longer on tile 10,
        the ankle and wrist bands still red); the head, the hands, the bands as they were; the PS1
        engine's rules kept (only UVs moved)."""
        from legacy import graft as GR, surface as S
        self.assertEqual([k for k, _, _ in LW.COSTUMES], [1, 2])
        self.assertIn(LW, L.FIGHTERS)
        said = []
        f = LW.tekken2_orange(self.ttt1, None, said.append)
        self.assertTrue(any('made-up mottle' in s for s in said))
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'face', 'acc'})
        old_m = (self.ttt1 / f'{LW.P4}.3dm').read_bytes()
        old = (self.ttt1 / f'{LW.P4}.tim').read_bytes()
        tiles = T.parse(old)
        self.assertEqual([t.rect for t in T.parse(f['tim'])], LW.P4_LAYOUT)
        self.assertEqual(GR.engine_faults(f['3dm']), GR.engine_faults(old_m))

        def tiles_of(m, r):
            return {GR.find_tile(tiles, mat, uv).index for _, mat, uv in S.prims(m, r)}
        self.assertEqual(tiles_of(old_m, LW.TAIL_ROW), {LW.BANDS})
        self.assertEqual(tiles_of(f['3dm'], LW.TAIL_ROW), {LW.FRONT})

        def lab(data, k, mask=None):
            img = T.decode(data, tiles[k])
            m = P.solid(img) if mask is None else mask & P.solid(img)
            return P.lab(img[..., :3].astype(float))[m]

        def hue_chroma(x):
            return np.degrees(np.arctan2(x[:, 2], x[:, 1])), np.hypot(x[:, 1], x[:, 2])
        for k in LW.TROUSERS:                                       # orange, the purple and the red gone
            src = T.decode(old, tiles[k])
            x = lab(f['tim'], k, ~LW.grow(LW.red(src)))
            h, c = hue_chroma(x)
            self.assertGreater(np.mean((h > 50) & (h < 80) & (c > 45)), .95, k)
            if LW.red(src).any():                                   # the tail painted on (tile 4)
                self.assertLess(lab(f['tim'], k, LW.grow(LW.red(src)))[:, 0].max(), 32, k)
        for k in (LW.FRONT, LW.BACK):
            src = T.decode(old, tiles[k])
            h, c = hue_chroma(lab(f['tim'], k, LW.white(src)))
            self.assertGreater(np.mean((h > 50) & (h < 80) & (c > 45)), .85, k)         # the tank top: the vest
            x = lab(f['tim'], k)
            h, c = hue_chroma(x)
            self.assertGreater(np.mean((h > 50) & (h < 80) & (c > 45)), .45, k)         # mostly orange (the outline)
            self.assertGreater(np.mean(x[:, 0] < 30), .2, k)                             # the shirt's black
            sash = LW.red(src) & (np.arange(src.shape[0])[:, None] >= LW.SASH_TOP)
            self.assertLess(lab(f['tim'], k, sash)[:, 0].max(), 35, k)                   # the sash black
        for k in LW.UPPER_ARMS:                                     # the sleeve's top black, the arm bare below
            x = lab(f['tim'], k)
            self.assertGreater(np.mean(x[:, 0] < 30), .1, k)
            self.assertGreater(np.mean(x[:, 0] > 40), .4, k)
        self.assertLess(lab(f['tim'], LW.SHOE)[:, 0].max(), 30)
        user = user_layers(self, 'Law-Legacy-1')
        self.assertEqual(sorted(user), [14, 15, 16, 19])
        mine = {}
        for k, over in user.items():                                # the user's touch-ups, every texel of them
            got = T.decode(f['tim'], tiles[k])
            mine[k] = over[..., 3] > 0
            self.assertTrue(mine[k].any(), k)
            self.assertTrue((got[mine[k]] == over[mine[k]]).all(), k)
        for k in (0, 1, 2, 3, 5, 8, 9, LW.BANDS, 11, 12, 15, 16, 17, 20, 21):            # faces, hair, hands, bands, socks
            keep = ~mine.get(k, np.zeros(tiles[k].h * tiles[k].w, bool).reshape(tiles[k].h, tiles[k].w))
            self.assertTrue((T.decode(f['tim'], tiles[k]) == T.decode(old, tiles[k]))[keep].all(), k)
        self.assertEqual(LW.tekken2_orange(self.ttt1, None, said.append), f)          # the same every time

    def test_the_tekken2_chest(self):
        """The T2 vest's front (a made-up one here: no disc in the tests) on the chest: its left half texel for
        texel down to T2_CHEST_ROWS, the painted vest below the fade; its skin in Law's face's tone; the tile's
        transparency kept. The seams: the front's and the back's tops and left borders paired."""
        m = (self.ttt1 / f'{LW.P4}.3dm').read_bytes()
        old = (self.ttt1 / f'{LW.P4}.tim').read_bytes()
        tiles = T.parse(old)
        src = T.decode(old, tiles[LW.FRONT])
        painted = src.copy()
        painted[..., :3] = (200, 120, 20)
        t2 = np.zeros((64, 64, 4), np.uint8)
        t2[..., :3], t2[..., 3] = (40, 40, 200), 255
        t2[:8, 20:] = (190, 150, 120, 255)                                     # pale skin at the neck
        face = (np.array([60.0, 29.0, 52.0]), np.array([12.0, 5.0, 9.0]))
        out = LW.t2_chest(painted, src, t2, face)
        solid = P.solid(src)
        self.assertTrue((out[..., 3] == src[..., 3]).all())
        body = solid.copy(); body[:8] = False; body[LW.T2_CHEST_ROWS:] = False
        self.assertTrue((out[body][:, :3] == (40, 40, 200)).all())
        below = solid.copy(); below[:LW.T2_CHEST_ROWS + LW.T2_FEATHER] = False
        self.assertTrue((out[below][:, :3] == (200, 120, 20)).all())
        sk = solid.copy(); sk[8:] = False; sk[:, :20] = False
        if sk.any():
            L = P.lab(out[sk][:, :3].astype(float))
            self.assertLess(abs(np.median(L[:, 1]) - 29), 4)
            self.assertLess(abs(np.median(L[:, 2]) - 52), 6)
        sm = LW.seams(m, tiles)
        self.assertIn(((0, 0), (0, 3)), sm['top'])
        self.assertIn(((16, 0), (21, 1)), sm['top'])
        self.assertEqual([f for f, _ in sm['side']][:2], [(0, 0), (0, 33)])

    def test_jacket_edges_smooth(self):
        """The jacket's bands on a tilted surface (x rising across the tile): the black lines unbroken (every column
        has its dark texels along each line, never a gap) and the edges mixed (texels between the yellow and the
        line's black, not one or the other), against the hard bands texel by texel (no texel's share known)."""
        h, w = 64, 32
        yy, xx = np.indices((h, w)) + .5
        pts = np.zeros((h, w, 4))
        pts[..., 0] = 200 - 3.1 * yy + 1.3 * xx                   # height on the body: down the rows, up across
        pts[..., 1] = 40.0                                        # in front (th 0)
        pts[..., 3] = 1
        jac = np.zeros((h, w, 3, 2))
        jac[..., 0, 0], jac[..., 0, 1] = 1.3, -3.1
        img = np.full((h, w, 4), 255, np.uint8)
        lt = np.full((h, w), .5)
        smooth, _ = LW.jacket(img, pts, lt, False, jac)
        L = P.lab(smooth[..., :3].astype(float))
        dark = L[..., 0] < (LW.J_LINE + LW.J_NAVY[0] + .5 * LW.J_NAVY[1]) / 2   # nearer the line's black than the navy
        for c in range(w):                                       # three lines, each unbroken down every column
            runs = np.flatnonzero(np.diff(np.r_[0, dark[:, c].astype(int), 0]) == 1)
            self.assertEqual(len(runs), 3, c)
        chroma = np.hypot(L[..., 1], L[..., 2])
        mixed = (L[..., 0] > LW.J_LINE + 10) & (L[..., 0] < LW.J_YELLOW[0] + .5 * LW.J_YELLOW[1] - 5) & (chroma > 15)
        self.assertGreater(mixed.sum(), w)                       # yellow fading into the lines

    def test_black_jacket(self):
        """LEGACY 2 on P3 (the white Chinese jacket), as the user painted it: the yoke and the sleeves navy, the jacket
        yellow below them with navy bands, its tails shortened along the legs (yellow to their bottom), the
        trousers yellow with a navy cuff, the sleeves' cuffs grey, the collar navy (P3's stand collar, its edges black,
        the zipper up it), the zipper on the front tile's last columns, the bare ankle skin, the socks and the soles
        white, the shoes as the user drew them; the head, the hair, the hands as they were; the tails' own vertices
        pulled up their bones (nothing else of the body moved, nothing across it), the engine's rules kept."""
        from legacy import graft as GR, model as G
        if not (self.ttt1 / f'{LW.P3}.tim').is_file():
            self.skipTest('no P3')
        f = LW.black_jacket(self.ttt1, None, lambda s: None)
        self.assertEqual(set(f) - {'acc'}, {'tim', '3dm', 'relocs', 'face'})
        old = (self.ttt1 / f'{LW.P3}.tim').read_bytes()
        old_m = (self.ttt1 / f'{LW.P3}.3dm').read_bytes()
        tiles = T.parse(old)
        self.assertEqual([t.rect for t in T.parse(f['tim'])], LW.P3_LAYOUT)
        self.assertEqual(GR.engine_faults(f['3dm']), GR.engine_faults(old_m))

        def lab(k, mask=None):
            img = T.decode(f['tim'], tiles[k])
            m = P.solid(img) if mask is None else mask & P.solid(img)
            return P.lab(img[..., :3].astype(float))[m]

        def yellow(x):
            h, c = np.degrees(np.arctan2(x[:, 2], x[:, 1])), np.hypot(x[:, 1], x[:, 2])
            return (h > 70) & (h < 100) & (c > 50)
        def navy(x):
            return (x[:, 0] < 30) & (x[:, 2] < -4)
        self.assertGreater(np.mean(yellow(lab(4))), .85)
        trousers = T.decode(f['tim'], tiles[LW.TROUSER_HEM[0]])
        rows = np.arange(trousers.shape[0])[:, None] + np.zeros(trousers.shape[:2], int)
        self.assertGreater(np.mean(yellow(lab(LW.TROUSER_HEM[0], rows < LW.TROUSER_HEM[1]))), .85)
        self.assertGreater(np.mean(navy(lab(LW.TROUSER_HEM[0], rows > LW.TROUSER_HEM[1]))), .85)   # the cuff
        for k in LW.J_TAILS:                                                     # yellow to the bottom
            self.assertGreater(np.mean(yellow(lab(k))), .5, k)
        self.assertGreater(np.mean(navy(lab(LW.J_SLEEVES))), .9)
        collar = lab(LW.J_COLLAR)
        self.assertGreater(np.mean(navy(collar)), .4)
        self.assertGreater(np.mean(collar[:, 0] < 8), .2)                        # its edges
        self.assertTrue(np.any(collar[:, 0] > 80))                               # the zipper's teeth up it
        shoe = T.decode(f['tim'], tiles[LW.J_SHOE])
        sl = P.lab(shoe[..., :3].astype(float))[..., 0]
        eyelets = LW.mask(LW.SHOE_EYELETS, sl.shape) & P.solid(shoe)
        self.assertEqual(eyelets.sum(), 10)                                      # the user's drawing
        self.assertLess(sl[eyelets].max(), 40)
        self.assertLess(np.median(sl[LW.mask(LW.SHOE_LACES, sl.shape)]), 65)
        front = T.decode(f['tim'], tiles[LW.J_FRONT])
        fl = P.lab(front[..., :3].astype(float))
        light = P.solid(front) & (fl[..., 0] > 75) & (np.hypot(fl[..., 1], fl[..., 2]) < 10)   # white
        self.assertTrue(light[:, -3:-1].any())                                   # the zipper's teeth: its middle columns
        self.assertFalse(light[:, :-LW.ZIP_COLS].any())                          # nowhere else
        for k in (LW.J_FRONT, 17, 20):                                           # the yoke and the band navy, the belly yellow
            x = lab(k)
            self.assertGreater(np.mean(yellow(x)), .25, k)
            self.assertGreater(np.mean(navy(x)), .25, k)
            self.assertTrue(np.any(x[:, 0] < 8), k)                              # the black lines
        self.assertTrue(40 < np.median(lab(LW.J_CUFFS)[:, 0]) < 75)
        ankle = T.decode(f['tim'], tiles[LW.J_TROUSER_CUFFS])
        self.assertGreater(np.mean(P.skin_mask(ankle)[P.solid(ankle)]), .8)
        for k in (LW.J_SHOE, LW.J_SOCKS, *LW.J_SOLES):
            self.assertGreater(np.median(lab(k)[:, 0]), 75, k)
        for k in (0, 1, 2, 3, 13, 14, 21, 22, 23, 24, 25):                        # faces, hands, hair
            self.assertTrue((T.decode(f['tim'], tiles[k]) == T.decode(old, tiles[k])).all(), k)

        for r in range(G.RECORDS):                                               # the normals and the prims as they were
            for k in (0, 1, 2):
                self.assertEqual(G.block(old_m, G.records(old_m)[r][k]), G.block(f['3dm'], G.records(f['3dm'])[r][k]), (r, k))
        changed = {r + 1 for r in range(G.RECORDS)
                   if G.block(old_m, G.records(old_m)[r][12]) != G.block(f['3dm'], G.records(f['3dm'])[r][12])}
        self.assertEqual(changed, set(LW.TAIL_ROWS))                             # the positions: the tails' rows only
        A, B = S.slots(old_m, 20), S.slots(f['3dm'], 20)                         # on the rest pose (x down the body)
        up, low, across = 0, [], 0.0
        for r in range(1, 21):
            for vs, mat, uv in S.prims(f['3dm'], r):
                try: k = tiles.index(GR.find_tile(tiles, mat, uv))
                except ValueError: k = -1
                for s_ in vs:
                    if A[r][s_] is None: continue
                    d = np.array(B[r][s_], float) - np.array(A[r][s_], float)
                    if k in LW.J_TAILS:
                        up += d[0] < -20                                         # the tails up their bones
                        across = max(across, abs(d[1]), abs(d[2]))               # and nothing across the body
                        low.append(B[r][s_][0])
                    else: self.assertLess(np.abs(d).max(), 1.5, (r, k, s_))      # nothing else of the body moved
        self.assertGreater(up, 30)
        self.assertLess(across, 1.5)
        self.assertLess(max(low), 175)                                           # the bottom: level, about halfway up
        self.assertGreater(max(low), 145)
        self.assertEqual(LW.black_jacket(self.ttt1, None, lambda s: None), f)    # the same every time


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class GanryuTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{GA.P3}.tim').is_file():
            self.skipTest('no TTT1 import (Ganryu) beside the add-on')

    def test_white_dogi(self):
        """P3's black kimono and striped hakama white (their folds kept: an overlay), the crests
        blue like the obi, the obi (tile 3's top band, the knot) blue; the skin, the face, the hair and the
        sandals as they were; the model Gouraud-shaded, its bones and positions untouched."""
        from legacy import smooth as SM
        self.assertEqual([k for k, _, _ in GA.COSTUMES], [1])
        self.assertIn(GA, L.FIGHTERS)
        f = GA.white_dogi(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'face', 'acc'})
        old = (self.ttt1 / f'{GA.P3}.tim').read_bytes()
        tiles = T.parse(old)
        self.assertEqual([t.rect for t in T.parse(f['tim'])], GA.P3_LAYOUT)
        lab = lambda data, k: P.lab(T.decode(data, tiles[k])[..., :3].astype(float))
        for k in GA.TOP + GA.HAKAMA:
            before, after = T.decode(old, tiles[k]), T.decode(f['tim'], tiles[k])
            m = P.solid(after)
            if k == GA.OBI_TILE: m[:GA.OBI_ROWS] = False
            if k in GA.CRESTS: m &= GA.crest_weight(before) == 0
            L0, L1 = lab(old, k)[..., 0][m], lab(f['tim'], k)[..., 0][m]
            self.assertGreater(np.median(L1), 65, k)                              # white (its folds deep: the user's choice C)
            self.assertGreater(np.corrcoef(L0, L1)[0, 1], .5, k)                   # the folds kept
        for k in GA.CRESTS:
            crest = GA.crest_weight(T.decode(old, tiles[k])) == 1
            self.assertGreater(crest.sum(), 10, k)
            c = lab(f['tim'], k)[crest]
            self.assertTrue(((c[:, 2] < -30) & (c[:, 0] < 50)).all(), k)               # the obi's blue
        for k, rows in ((GA.OBI_TILE, slice(1, GA.OBI_ROWS)), (GA.KNOT[0], slice(None))):
            a = lab(f['tim'], k)[rows]
            self.assertTrue(((a[..., 2] < -30) & (a[..., 0] < 50)).all(), k)       # blue
        for k in (0, 2, 7, 8, 10, 13, 15, 18, 19, 20, 21, 24):                     # face, skin, hair, sandals
            self.assertTrue((T.decode(f['tim'], tiles[k]) == T.decode(old, tiles[k])).all(), k)
        flat, m = (self.ttt1 / f'{GA.P3}.3dm').read_bytes(), f['3dm']
        self.assertEqual(f['relocs'], SM.Writer(m).write()[1])
        shaded = 0
        for r in range(SM.nrows(flat)):
            w0, w1 = SM.row(flat, r), SM.row(m, r)
            self.assertEqual(w0[3:12], w1[3:12], r)                                # the bones
            if w0[12] > 2: self.assertEqual(SM.block(flat, w0[12]), SM.block(m, w1[12]), r)
            if w1[1] > 2: shaded += sum(len(x) for x in SM.parse_b(SM.block(m, w1[1]))[2:])
        self.assertGreater(shaded, 400)
        b3 = SM.parse_b(SM.block(m, SM.row(m, 3)[1]))                            # the hanging skirt (hips) too
        self.assertEqual(len(b3[0]) + len(b3[1]), 0)
        self.assertEqual(SM.apply(m, f['tim'], (self.ttt1 / GA.IDLE).read_bytes(), reuse=GA.GOURAUD_REUSE)[2], 0)   # nothing left


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class NinaTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not all((self.ttt1 / f'{n}.tim').is_file() for n in (NI.P3, NI.ANNA, NI.LAW)):
            self.skipTest('no TTT1 import (Nina, Anna, Law) beside the add-on')
        if not P.DEV_PAINT.is_dir():                                 # the user's dress: the paint pack's
            self.skipTest(f'no plain paint layers ({P.DEV_PAINT})')
        self.addCleanup(setattr, P, 'LAYERS', None)

    def test_navy_dress(self):
        """P3 with the user's dress; the model P3's but the hidden faces, the Gouraud legs and bracelets
        and the breasts on one spring, Law's belt on the freed one (his spring in the .acc); the PS1
        engine's rules kept; the steps' paint where it belongs; nothing without the paint pack."""
        from legacy import graft as GR, smooth as S, texmap as X
        import fmt as F
        self.assertEqual([k for k, _, _ in NI.COSTUMES], [1])
        self.assertIn(NI, L.FIGHTERS)
        P.LAYERS = None
        f = NI.navy_dress(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'face', 'acc'})
        read = lambda n: (self.ttt1 / n).read_bytes()
        m0, t0, poses = read(f'{NI.P3}.3dm'), read(f'{NI.P3}.tim'), read(NI.IDLE)
        m = f['3dm']
        self.assertEqual(f['face'], read(f'{NI.P3}.face'))
        self.assertEqual(GR.engine_faults(m, 25), [])
        # rows the recipe leaves alone: P3's blocks
        touched = set(NI.LEGS) | set(NI.BRACELETS) | {NI.LEFT, NI.BELT}
        for r in range(S.nrows(m)):
            for k in (0, 1, 2):
                w0, w = S.row(m0, r)[k], S.row(m, r)[k]
                if r not in touched and w0 > 2:
                    self.assertEqual(S.block(m, w), S.block(m0, w0), (r, k))
        # the user's hidden faces: on slot 0; the legs and the bracelets all Gouraud (families 2, 3)
        fams = S.parse_b(S.block(m, S.row(m, 5)[1]))
        for r, k, i in NI.HIDDEN:
            self.assertEqual(set(F.prim_verts(k, fams[k][i])), {0}, (r, k, i))
        for r in NI.BRACELETS:
            fr = S.parse_b(S.block(m, S.row(m, r)[1]))
            self.assertEqual(len(fr[0]) + len(fr[1]), 0, r)
        # the breasts on row 23 where they were (rounding: under a unit), the belt alone on row 24
        pose = X.idle(poses)[0]
        def rows(model, rs):
            return sorted(tuple(np.round(p.ravel(), 0)) for p, r, ti, t in X.row_triangles(model, pose) if r in rs)
        before, after = np.array(rows(m0, (23, 24))), np.array(rows(m, (23,)))
        self.assertEqual(before.shape, after.shape)
        self.assertLessEqual(np.abs(before - after).max(), 1.5)
        self.assertEqual(len(rows(m, (24,))), sum(1 for k in range(4) for _ in S.parse_b(S.block(read(f'{NI.LAW}.3dm'), S.row(read(f'{NI.LAW}.3dm'), NI.LAW_ROW)[1]))[k]))
        self.assertEqual(S.row(m, NI.BELT)[6], 2)                                    # on the hips
        # the .acc: PS1 bone 21 Law's bone 18, the others P3's
        acc0, acc, law = read(f'{NI.P3}.acc'), f['acc'], read(f'{NI.LAW}.acc')
        n, size = struct.unpack_from('<HH', acc0, 4)
        import accessories as ACC
        i, j = ACC.BONES.index(21), ACC.BONES.index(18)
        for b in range(n):
            want = law[8 + size * j:8 + size * (j + 1)] if b == i else acc0[8 + size * b:8 + size * (b + 1)]
            self.assertEqual(acc[8 + size * b:8 + size * (b + 1)], want, b)
        # the paint: the layout P3's; the hair tie red, the belt's patch yellow, the buckle gone
        tiles = T.parse(f['tim'])
        self.assertEqual([t.rect for t in tiles], [t.rect for t in T.parse(t0)])
        tie = T.decode(f['tim'], tiles[16])[:9, :9]
        self.assertTrue(((tie[..., 0].astype(int) > 2 * tie[..., 1]) & (tie[..., 0] > 80)).sum() > 20)
        t4 = GR.find_tile(tiles, NI.BELT_MAT, NI.BELT_UV)
        ox, oy = GR.band_of(t4)
        u0, u1, v0, v1 = NI.BELT_PATCH
        patch = T.decode(f['tim'], t4)[v0 - oy:v1 - oy + 1, u0 - ox * 4:u1 - ox * 4 + 1, :3].reshape(-1, 3)
        self.assertTrue({tuple(c) for c in patch} <= {tuple(c) for c in NI.BELT_YEL.astype(int)} | {tuple(T.rgba15(T.to15(*c))[:3]) for c in NI.BELT_YEL.astype(int)})
        buckle = T.decode(f['tim'], tiles[12])[1:12, 14:47]
        gold = (buckle[..., 0].astype(int) - buckle[..., 2] > 60) & (buckle[..., 1].astype(int) - buckle[..., 2] > 30)
        sash = (np.abs(buckle[..., :3].astype(int) - np.array(NI.BASE)).sum(-1) < 120)
        self.assertEqual((gold & ~sash).sum(), 0)
        # without the paint pack (no disc): left out
        P.LAYERS = {}
        with self.assertRaises(ValueError):
            NI.navy_dress(self.ttt1)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class SetupStepTest(unittest.TestCase):
    """The setup's legacy_costumes step: its folder its own, the paint pack in its stamp."""
    def test_tidy_keeps_what_it_made_only(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            made = ['Nina-Legacy-1.tim', 'Nina-Legacy-1.3dm']
            others = ['Nina-Legacy-1.tim.texedit-bak', 'Law-Legacy-2.tim.bak-2026-12-04', 'King-Legacy-1.tim']
            for n in made + others + ['readme.txt']: (out / n).write_bytes(b'x')
            (out / 'Old-Legacy-9.d').mkdir()
            self.assertEqual(L.tidy(out, made), sorted(others))
            self.assertEqual(sorted(p.name for p in out.iterdir()), sorted(made + ['readme.txt', 'Old-Legacy-9.d']))

    def test_the_pack_in_the_stamp(self):
        import hashlib
        from legacy import pack
        self.assertEqual(L.paint_stamp(), hashlib.sha256(pack.PACK.read_bytes()).hexdigest())
        with tempfile.TemporaryDirectory() as d:
            ttt1 = Path(d)
            for n in ('Nina-Native-TTT1-arcade-P3.tim', 'Nina-Native-TTT1-arcade-P3.3dm', 'Nina-TTT1-idle.poses',
                      'Nina-Native-TTT1-arcade-P3.acc', 'Nina-TTT1-sfx.jus'):
                (ttt1 / n).write_bytes(b'x')
            self.assertEqual([p.name for p in L.inputs(ttt1)],
                             ['Nina-Native-TTT1-arcade-P3.3dm', 'Nina-Native-TTT1-arcade-P3.tim', 'Nina-TTT1-idle.poses'])


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class EngineRulesTest(unittest.TestCase):
    """graft.engine_faults on a hand-made two-row model."""
    def model(self, deposit, weld):
        from legacy import model as G, positions as Q
        recs = [[0] * 14 for _ in range(G.RECORDS)]
        a1 = dict(g1=[], g2=[], verts=[(0, 0, 0, 0)] * 3, tails=[[], [], [], [5 * 2 | deposit], [], []])
        a2 = dict(g1=[], g2=[], verts=[(0, 0, 0, 0)] * 2, tails=[[], [5 * 2 | weld], [], [], [], []])
        blocks = [Q.pack(a1), Q.pack(a2)]
        out = bytearray(struct.pack('<6I', 2, 0, 0, 0, 0, 0)) + bytes(G.RECORDS * 56)
        for r, b in enumerate(blocks):
            recs[r][12] = len(out); out += b
        for r in range(G.RECORDS): struct.pack_into('<14i', out, 24 + r * 56, *recs[r])
        return bytes(out)

    def test_a_weld_wants_a_half(self):
        from legacy import graft as GR
        self.assertEqual(GR.engine_faults(self.model(0x100, 0x100), upto=3), [])
        self.assertEqual(GR.engine_faults(self.model(0, 0x100), upto=3), [(2, 'welds to a whole entry', 5)])



@unittest.skipIf(np is None, 'numpy / Pillow absent')
class YoshimitsuTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{YO.P1}.tim').is_file():
            self.skipTest('no TTT1 import (Yoshimitsu) beside the add-on')
        self.addCleanup(setattr, P, 'LAYERS', None)

    def test_left_out_without_the_disc(self):
        self.assertEqual([k for k, _, _ in YO.COSTUMES], [1])
        self.assertIn(YO, L.FIGHTERS)
        with self.assertRaises(ValueError): YO.tekken2(self.ttt1)

    def test_tekken2(self):
        """P1's body with the Tekken 2 head, the user's modelling and paint over it; the PS1 engine's
        rules kept as P1 keeps them; the plates on springs of their own."""
        from legacy import graft as GR
        import legacy_paint_pack
        disc = legacy_paint_pack.known_disc()
        if not disc or not disc.is_file(): self.skipTest('no Tekken 2 disc known to the setup')
        P.open_layers(disc, lambda s: None)                           # the committed pack, as the setup opens it
        f = YO.tekken2(self.ttt1, disc)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'acc'})
        read = lambda n: (self.ttt1 / n).read_bytes()
        m0, m = read(f'{YO.P1}.3dm'), f['3dm']
        self.assertEqual(YO.relocs(m0), read(f'{YO.P1}.relocs'))      # the pointers found as the converter lists them
        self.assertEqual(GR.engine_faults(m, 27), GR.engine_faults(m0, 22))
        for r in range(1, 20):                                        # the body's bones are P1's
            self.assertEqual(GR.F.row(m, r)[3:12], GR.F.row(m0, r)[3:12], r)
        for r in (22, 23, 24, 25): self.assertGreater(GR.F.row(m, r)[1], 2, r)   # the head's halves, the plates
        # the textures: the costume's layout, no two tiles on one place; the user's tiles texel for texel
        tiles = T.parse(f['tim'])
        self.assertEqual([t.rect for t in tiles], YO.LAYOUT)
        used = np.zeros((128, 128), int)
        for x, y, w, h in YO.LAYOUT: used[y:y + h, x:x + w] += 1
        self.assertEqual(used.max(), 1)
        self.assertEqual(used.sum(), sum(w * h for _, _, w, h in YO.LAYOUT))
        painted = P.layers('Yoshimitsu-Legacy-1')
        self.assertEqual({int(n[4:]) for n in painted}, YO.PAINTED)
        for n, img in painted.items():
            self.assertTrue((T.decode(f['tim'], tiles[int(n[4:])]) == img).all(), n)
        t0 = read(f'{YO.P1}.tim')
        for i in (21, 22, 29): self.assertTrue((T.decode(f['tim'], tiles[i]) == T.decode(t0, T.parse(t0)[i])).all(), i)
        # every prim draws inside one tile of its palette
        for r in range(1, 26):
            if GR.F.row(m, r)[2] > 2:
                for _, mat, uv in GR.F.parse_c_ps1(GR.G.block(m, GR.F.row(m, r)[2])): GR.find_tile(tiles, mat, uv)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class ArmorkingTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{AK.P1}.tim').is_file():
            self.skipTest('no TTT1 import (Armor King) beside the add-on')
        self.addCleanup(setattr, P, 'LAYERS', None)

    def test_left_out_without_the_disc(self):
        self.assertEqual([k for k, _, _ in AK.COSTUMES], [1])
        self.assertIn(AK, L.FIGHTERS)
        P.open_layers(None, lambda s: None)
        with self.assertRaises(ValueError): AK.black_band(self.ttt1)

    def test_black_band(self):
        """P1's shape and springs, the user's paint on its painted tiles, every other tile as P1's."""
        from legacy import graft as GR, yoshimitsu
        import legacy_paint_pack
        disc = legacy_paint_pack.known_disc()
        if not disc or not disc.is_file(): self.skipTest('no Tekken 2 disc known to the setup')
        P.open_layers(disc, lambda s: None)
        f = AK.black_band(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'acc'})
        read = lambda ext: (self.ttt1 / f'{AK.P1}.{ext}').read_bytes()
        m0, m, t0 = read('3dm'), f['3dm'], read('tim')
        self.assertEqual(yoshimitsu.relocs(m), f['relocs'])
        self.assertEqual(GR.engine_faults(m, 27), GR.engine_faults(m0, 27))
        # import 32 on: the swinging pieces (rows 24 on) on bones of their own, the user's still on their hosts
        for r in range(24 if len(read('acc')) > 120 else 27):
            self.assertEqual(GR.F.row(m, r), GR.F.row(m0, r), r)
            for k in (0, 12):                                         # the vertices and the normals
                o = GR.F.row(m, r)[k]
                if o > 2: self.assertEqual(GR.G.block(m, o), GR.G.block(m0, o), (r, k))
        tiles, painted = T.parse(f['tim']), P.layers('Armorking-Legacy-1')
        self.assertEqual({int(n[4:]) for n in painted}, AK.PAINTED)
        for t, old in zip(tiles, T.parse(t0)):
            want = T.decode(t0, old).copy()
            if t.index in AK.PAINTED:
                over = painted[f'tile{t.index:02d}']
                want[over[..., 3] > 0] = over[over[..., 3] > 0]
            self.assertTrue((T.decode(f['tim'], t) == want).all(), t.index)
        for r in range(1, 27):
            if GR.F.row(m, r)[2] > 2:
                for _, mat, uv in GR.F.parse_c_ps1(GR.G.block(m, GR.F.row(m, r)[2])): GR.find_tile(tiles, mat, uv)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class KazuyaTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{KZ.P1}.tim').is_file():
            self.skipTest('no TTT1 import (Kazuya) beside the add-on')
        self.addCleanup(setattr, P, 'LAYERS', None)

    def test_left_out_without_the_disc(self):
        self.assertEqual([k for k, _, _ in KZ.COSTUMES], [1])
        self.assertIn(KZ, L.FIGHTERS)
        P.open_layers(None, lambda s: None)
        with self.assertRaises(ValueError): KZ.farmer(self.ttt1)

    def test_farmer(self):
        """The user's model (sound for the engine), P1's springs and faces, the paint on its tiles, the rest P1's."""
        from legacy import graft as GR, yoshimitsu
        import legacy_paint_pack
        disc = legacy_paint_pack.known_disc()
        if not disc or not disc.is_file(): self.skipTest('no Tekken 2 disc known to the setup')
        P.open_layers(disc, lambda s: None)
        f = KZ.farmer(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'face', 'acc'})
        read = lambda ext: (self.ttt1 / f'{KZ.P1}.{ext}').read_bytes()
        m, t0 = f['3dm'], read('tim')
        self.assertEqual(f['acc'], yoshimitsu.four_springs(read('acc'))); self.assertEqual(f['face'], read('face'))
        self.assertEqual(yoshimitsu.relocs(m), f['relocs'])
        self.assertEqual(GR.engine_faults(m, 27), [])
        tiles, painted = T.parse(f['tim']), P.layers('Kazuya-Legacy-1')
        self.assertEqual({int(n[4:]) for n in painted if n.startswith('tile')}, KZ.PAINTED)
        for t, old in zip(tiles, T.parse(t0)):
            want = T.decode(t0, old).copy()
            if t.index in KZ.PAINTED:
                over = painted[f'tile{t.index:02d}']
                want[over[..., 3] > 0] = over[over[..., 3] > 0]
            self.assertTrue((T.decode(f['tim'], t) == want).all(), t.index)
        for r in range(1, 27):
            if GR.F.row(m, r)[2] > 2:
                for _, mat, uv in GR.F.parse_c_ps1(GR.G.block(m, GR.F.row(m, r)[2])): GR.find_tile(tiles, mat, uv)

@unittest.skipIf(np is None, 'numpy / Pillow absent')
class DevilTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not all((self.ttt1 / f'{n}.tim').is_file() for n in DE.SOURCES):
            self.skipTest('no TTT1 import (Devil, Kazuya) beside the add-on')
        self.addCleanup(setattr, P, 'LAYERS', None)

    def test_left_out_without_the_disc(self):
        self.assertEqual([k for k, _, _ in DE.COSTUMES], [1])
        self.assertIn(DE, L.FIGHTERS)
        P.open_layers(None, lambda s: None)
        with self.assertRaises(ValueError): DE.kazuya(self.ttt1)

    def test_kazuya(self):
        """The user's model (sound for the engine, 27 rows), every prim on a tile of its texture, P1's face."""
        from legacy import graft as GR, yoshimitsu
        import legacy_paint_pack
        disc = legacy_paint_pack.known_disc()
        if not disc or not disc.is_file(): self.skipTest('no Tekken 2 disc known to the setup')
        P.open_layers(disc, lambda s: None)
        f = DE.kazuya(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'face', 'acc'})
        m, tiles = f['3dm'], T.parse(f['tim'])
        self.assertEqual(struct.unpack_from('<I', m)[0], 27)
        self.assertEqual(GR.engine_faults(m, 27), [])
        self.assertEqual(yoshimitsu.relocs(m), f['relocs'])
        self.assertEqual(len(f['acc']), len(yoshimitsu.four_springs((self.ttt1 / f'{DE.P1}.acc').read_bytes())))
        # another Devil P1 over the build's (Jarkins'): the cabinet's from jarkins-stock, the same costume
        with tempfile.TemporaryDirectory() as tmp:
            build, stock = Path(tmp) / 'ttt1', Path(tmp) / 'jarkins-stock'
            build.mkdir(); stock.mkdir()
            for n in DE.SOURCES:
                for e in ('3dm', 'tim', 'acc', 'face'):
                    data = (self.ttt1 / f'{n}.{e}').read_bytes()
                    (build / f'{n}.{e}').write_bytes(data + b'x' if n == DE.P1 and e in ('3dm', 'tim') else data)
                    if n == DE.P1: (stock / f'{n}.{e}').write_bytes(data)
            self.assertEqual(DE.kazuya(build), f)
            (stock / f'{DE.P1}.3dm').unlink()
            with self.assertRaises(ValueError): DE.kazuya(build)
        for r in range(1, 27):
            if GR.F.row(m, r)[2] > 2:
                for _, mat, uv in GR.F.parse_c_ps1(GR.G.block(m, GR.F.row(m, r)[2])): GR.find_tile(tiles, mat, uv)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class WangTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not (self.ttt1 / f'{WA.P1}.tim').is_file():
            self.skipTest('no TTT1 import (Wang) beside the add-on')
        self.addCleanup(setattr, P, 'LAYERS', None)

    def test_left_out_without_the_disc(self):
        self.assertEqual([k for k, _, _ in WA.COSTUMES], [1])
        self.assertIn(WA, L.FIGHTERS)
        P.open_layers(None, lambda s: None)
        with self.assertRaises(ValueError): WA.shaolin(self.ttt1)

    def open(self):
        import legacy_paint_pack
        disc = legacy_paint_pack.known_disc()
        if not disc or not disc.is_file(): self.skipTest('no Tekken 2 disc known to the setup')
        P.open_layers(disc, lambda s: None)

    def check(self, f):
        """The user's model (sound for the engine), its pointers its .relocs, every prim on a tile of its texture."""
        from legacy import graft as GR, yoshimitsu
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'face', 'acc'})
        m, tiles = f['3dm'], T.parse(f['tim'])
        self.assertEqual(GR.engine_faults(m), [])
        self.assertEqual(yoshimitsu.relocs(m), f['relocs'])
        for e in ('face', 'acc'): self.assertEqual(f[e], (self.ttt1 / f'{WA.P1}.{e}').read_bytes())
        for r in range(1, 27):
            if GR.F.row(m, r)[2] > 2:
                for _, mat, uv in GR.F.parse_c_ps1(GR.G.block(m, GR.F.row(m, r)[2])): GR.find_tile(tiles, mat, uv)

    def test_stock_dragon_without_the_tekken1_disc(self):
        """P1's dragon: its own texels their very colours, no green cloth left round it; the pack has no other's."""
        from legacy import pack
        self.open()
        said = []
        f = WA.shaolin(self.ttt1, say=said.append)
        self.assertTrue(any('Tekken 1 disc' in s for s in said))
        self.check(f)
        stock = (self.ttt1 / f'{WA.P1}.tim').read_bytes()
        tiles = T.parse(stock)
        at = WA.places((self.ttt1 / f'{WA.P1}.3dm').read_bytes(), (self.ttt1 / 'Wang-TTT1-idle.poses').read_bytes(), tiles)
        packed = pack.patched(stock, pack.from_layer(P.layer('Wang-Legacy-1', 'tim')))
        for i in WA.BACK:
            was, now = T.decode(stock, tiles[i]), T.decode(f['tim'], tiles[i])
            _, kept = WA.stock_back(at[i], was)
            self.assertGreater(kept.sum(), 50)
            self.assertTrue((was[kept] == now[kept]).all())
            self.assertTrue((now[~kept][:, 0] >= now[~kept][:, 1]).all())
            self.assertTrue((T.decode(packed, tiles[i]) == was).all())

    def test_tekken1_dragon(self):
        """With the Tekken 1 disc: the back its dragon's, the rest as without it. A disc without it: P1's."""
        import tekken1_stages
        self.open()
        disc = tekken1_stages.find_disc(ADDON / 'workspace')
        if not disc: self.skipTest('no Tekken 1 disc known to the setup')
        self.assertEqual(WA.disc_art(disc).shape, (64, 64, 4))
        f, plain = WA.shaolin(self.ttt1, say=lambda s: None, t1_disc=disc), WA.shaolin(self.ttt1, say=lambda s: None)
        self.check(f)
        tiles = T.parse(f['tim'])
        self.assertEqual([t.index for t in tiles if (T.decode(f['tim'], t) != T.decode(plain['tim'], t)).any()], list(WA.BACK))
        blue = lambda tim: sum(int((lambda c: c[..., 2] > c[..., 0] + 20)(T.decode(tim, tiles[i]).astype(int)).sum()) for i in WA.BACK)
        self.assertGreater(blue(f['tim']), 200)                  # the Tekken 1 dragon's blue
        self.assertLess(blue(plain['tim']), 20)
        with tempfile.TemporaryDirectory() as d:
            other = Path(d) / 'other.chd'
            other.write_bytes(b'not a disc')
            self.assertEqual(WA.shaolin(self.ttt1, say=lambda s: None, t1_disc=other), plain)

    def test_the_disc_handed_on(self):
        """convert gives the Tekken 1 disc to the recipes that take it, to no other."""
        from types import SimpleNamespace
        from unittest import mock
        seen = []
        def recipe(ttt1, t2, say, **more): seen.append(more); return {}
        fakes = [SimpleNamespace(NAME='A', COSTUMES=[(1, recipe, 'A')], TEKKEN1=True), SimpleNamespace(NAME='B', COSTUMES=[(1, recipe, 'B')])]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(L, 'FIGHTERS', fakes):
            L.convert(ADDON.parents[1], Path(d), None, self.ttt1, say=lambda s: None, t1_disc=Path('t1.chd'))
        self.assertEqual(seen, [{'t1_disc': Path('t1.chd')}, {}])


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class AnnaTest(unittest.TestCase):
    def setUp(self):
        self.ttt1 = L.find_ttt1(ADDON.parents[1])
        if not self.ttt1 or not all((self.ttt1 / f'{n}.tim').is_file() for n in (AN.HEAD, AN.BODY)):
            self.skipTest('no TTT1 import (Anna, Nina) beside the add-on')
        self.addCleanup(setattr, P, 'LAYERS', None)

    def test_left_out_without_the_disc(self):
        self.assertEqual([k for k, _, _ in AN.COSTUMES], [1])
        self.assertIn(AN, L.FIGHTERS)
        P.open_layers(None, lambda s: None)
        with self.assertRaises(ValueError): AN.fmv(self.ttt1)

    def test_fmv(self):
        """The engine's rules kept, the face's expressions found in the textures, the
        tiles taken as they are and the user's texel for texel."""
        from legacy import graft as GR
        import legacy_paint_pack, struct
        disc = legacy_paint_pack.known_disc()
        if not disc or not disc.is_file(): self.skipTest('no Tekken 2 disc known to the setup')
        P.open_layers(disc, lambda s: None)
        f = AN.fmv(self.ttt1)
        self.assertEqual(set(f), {'tim', '3dm', 'relocs', 'acc', 'face'})
        m = f['3dm']
        self.assertEqual(struct.unpack_from('<I', m)[0], 27)          # the records the engine takes
        self.assertEqual(GR.engine_faults(m, 27), [])
        tiles = T.parse(f['tim'])
        self.assertEqual([(t.rect, t.bpp, t.clut_xy) for t in tiles], AN.LAYOUT)
        used = np.zeros((128, 128), int)
        for (x, y, w, h), _, _ in AN.LAYOUT: used[y:y + h, x:x + w] += 1
        self.assertEqual(used.max(), 1)
        painted = P.layers('Anna-Legacy-1')
        self.assertEqual({int(n[4:]) for n in painted}, AN.PAINTED)
        for n, img in painted.items(): self.assertTrue((T.decode(f['tim'], tiles[int(n[4:])]) == img).all(), n)
        for name, took in AN.TAKEN.items():
            src = (self.ttt1 / f'{name}.tim').read_bytes()
            for i, j in took.items():
                self.assertTrue((T.decode(f['tim'], tiles[i]) == T.decode(src, T.parse(src)[j])).all(), i)
        face = struct.unpack_from('<16H', f['face'], 4)
        places = {t.rect for t in tiles}
        for at in (face[:2], *zip(face[6:14:2], face[7:14:2])): self.assertIn((*at, *face[2:4]), places)
        for r in range(1, 27):
            if GR.F.row(m, r)[2] > 2:
                for _, mat, uv in GR.F.parse_c_ps1(GR.G.block(m, GR.F.row(m, r)[2])): GR.find_tile(tiles, mat, uv)


@unittest.skipIf(np is None, 'numpy / Pillow absent')
class PackTest(unittest.TestCase):
    """tools/legacy/pack.py: the user's paint in one file, opened by the Tekken 2 disc's key only."""
    def layers(self):
        rng = np.random.default_rng(3)
        a = rng.integers(0, 256, (64, 32, 4), dtype=np.uint8)
        a[::2, :, 3] = 0                                              # alpha 0: the recipe's paint stays
        return {'Law-Legacy-1/tile14': a, 'King-Legacy-1/cream': rng.integers(0, 256, (125, 62, 4), dtype=np.uint8)}

    def test_opened_by_its_key_only(self):
        from legacy import pack
        key, layers = bytes(range(32)), self.layers()
        data = pack.encode(layers, key)
        got = pack.decode(data, key)
        self.assertEqual(sorted(got), sorted(layers))
        for n in layers: self.assertTrue((got[n] == layers[n]).all(), n)
        with self.assertRaises(ValueError): pack.decode(data, bytes(32))
        self.assertNotIn(b'PNG', data)                                 # no picture to be seen in it
        self.assertNotIn(b'IHDR', data)
        _, lay = pack.header(data)                                     # a damaged layer is not taken
        bad = bytearray(data); bad[data.find(lay[0]['payload']) + 40] ^= 1
        with self.assertRaises(ValueError): pack.decode(bytes(bad), key)

    def test_a_difference_there_and_back(self):
        from legacy import pack
        rng = np.random.default_rng(5)
        a = rng.integers(0, 256, 3000, dtype=np.uint8).tobytes()
        b = a[1000:2500] + b'new' + a[:700] + a[700:701] + b'!' + a[900:]
        d = pack.difference(a, b)
        self.assertEqual(pack.patched(a, d), b)
        self.assertLess(len(d), 300)                                  # what the source has is not in it
        self.assertEqual(pack.patched(a, pack.difference(a, a)), a)
        self.assertEqual(pack.patched(a, pack.difference(a, b'')), b'')
        with self.assertRaises(ValueError): pack.patched(b, d)        # another source
        self.assertEqual(pack.from_layer(pack.as_layer(d)), d)
        other = pack.difference(b, a)                                 # one per TTT1 import: the source's own is used
        self.assertEqual(pack.patched(a, other, d), b)
        self.assertEqual(pack.patched(b, d, other), a)
        with self.assertRaises(ValueError): pack.patched(b'neither', d, other)

    def test_the_layer_of_another_import(self):
        """paint.made: the layer `name`, or `name`-2 made from another import's file; the same result."""
        from legacy import pack
        kept, old, new, target = P.LAYERS, bytes(range(60)), bytes(range(1, 61)), b'the user\'s' * 9
        try:
            P.LAYERS = {'X-Legacy-1/model': pack.as_layer(pack.difference(old, target)),
                        'X-Legacy-1/model-2': pack.as_layer(pack.difference(new, target))}
            self.assertEqual(P.made('X-Legacy-1', 'model', old), target)
            self.assertEqual(P.made('X-Legacy-1', 'model', new), target)
            with self.assertRaises(ValueError): P.made('X-Legacy-1', 'model', b'a third import')
        finally:
            P.LAYERS = kept

    def test_four_springs(self):
        """The .acc of import 32 on (six entries, the hosts of bones 22 and 23) gives the four before it."""
        from legacy import yoshimitsu as Y
        springs = tuple((18 + i, tuple(range(i, i + 12))) for i in range(6))
        self.assertEqual(Y.four_springs(Y.acc(springs) + bytes((19, 255, 0, 0))), Y.acc(springs[:4]))
        self.assertEqual(Y.four_springs(Y.acc(springs[:4])), Y.acc(springs[:4]))

    def test_the_committed_pack(self):
        from legacy import pack
        data = pack.PACK.read_bytes()
        _, layers = pack.header(data)
        names = [p['name'] for p in layers]
        self.assertNotIn(b'IHDR', data)
        for costume in ('King-Legacy-1', 'King-Legacy-2', 'King-Legacy-3', 'Law-Legacy-1', 'Michelle-Legacy-1'):
            self.assertTrue(any(n.startswith(costume + '/tile') for n in names), costume)
        for art in ('cream', 'denim', 'tie', 'watch'):
            self.assertIn(f'King-Legacy-1/{art}', names)
        for costume in ('Yoshimitsu-Legacy-1', 'Armorking-Legacy-1', 'Anna-Legacy-1'): self.assertIn(f'{costume}/model', names)
        from legacy import stock
        for costume, over in stock.STOCK.items():                     # the tiles over the game's: never whole
            for i in over:
                self.assertNotIn(f'{costume}/tile{i:02d}', names)
                self.assertIn(f'{costume}/stock{i:02d}', names)
        if P.DEV_PAINT.is_dir():                                      # the developers' plain layers are what is packed
            from legacy import stock
            ttt1 = L.find_ttt1(ADDON.parents[1])
            if not ttt1: self.skipTest('no TTT1 import beside the add-on')
            plain = stock.split(pack.read_folder(P.DEV_PAINT), ttt1)
            self.assertEqual(sorted(plain), sorted(names))
            for p in layers: self.assertEqual(pack.digest(plain[p['name']]), p['digest'], p['name'])

    def test_the_games_tile_taken_out(self):
        """tools/legacy/stock.py: the user's tile whole again from the game's, and from no other."""
        from legacy import stock
        rng = np.random.default_rng(7)
        game = rng.choice([0, 0x0421, 0x1234, 0x7fff, 0x8421], (16, 32))
        recoloured = stock.picture(np.where(game == 0, 0, game ^ 0x0155))
        data = stock.taken_out(recoloured, game)
        self.assertFalse(any(data[80 + 4 * len(np.unique(game)):]))                      # a recolouring only: no texel of it left
        painted = recoloured.copy(); painted[3:6, 4:20] = stock.picture(np.array([0x001f]))[0]
        free = stock.picture(rng.integers(1, 0x8000, (16, 32)))
        for img in (recoloured, painted, free):
            data = stock.taken_out(img, game)
            self.assertTrue((stock.put_back(data, lambda shape: game) == img).all())
            with self.assertRaises(ValueError): stock.put_back(data, lambda shape: game ^ 1)
        data = stock.ruled(free, game, 12)                            # a redrawn tile: the user's palette, the own rows exactly
        got = stock.put_back(data, lambda shape: game)
        self.assertTrue((got[12:] == free[12:]).all())
        self.assertLessEqual(set(stock.colours(got[:12]).ravel()), set(stock.colours(free[:12]).ravel()))
        with self.assertRaises(ValueError): stock.put_back(data, lambda shape: game ^ 1)

    def test_closed_without_the_disc(self):
        self.addCleanup(setattr, P, 'LAYERS', None)
        said = []
        P.open_layers(None, said.append)
        self.assertEqual(P.layers('Law-Legacy-1'), {})
        with self.assertRaises(ValueError): P.layer('King-Legacy-1', 'denim')
        self.assertTrue(any('no Tekken 2 disc' in s for s in said))
        with tempfile.TemporaryDirectory() as d:                     # not a Tekken 2 disc: closed, said
            fake = Path(d) / 'x.cue'; fake.write_text('nothing', encoding='utf-8')
            said.clear()
            P.open_layers(fake, said.append)
            self.assertEqual(P.LAYERS, {})
            self.assertTrue(any('does not open' in s for s in said))


if __name__ == '__main__':
    unittest.main()
