"""src/skins: the Skin Selector's rows of a fighter, built alone with the C
compiler at hand (skipped without one) through tests/c/skins_main.c."""
import os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
SQUARE, CROSS, CIRCLE, TRIANGLE, R1, START = '8000', '4000', '2000', '1000', '0800', '0008'


def compiler():
    for name in (os.environ.get('CC'), 'clang', 'gcc', 'cc'):
        if name and shutil.which(name):
            return shutil.which(name)
    return None


@unittest.skipUnless(compiler(), 'no C compiler')
class SkinRowsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        src = ADDON / 'src/skins'
        cls.exe = Path(cls.tmp.name) / 'skins.exe'
        subprocess.run([compiler(), '-O2', '-Wall', '-Werror', '-I', str(src), str(ADDON / 'tests/c/skins_main.c'),
                        str(src / 'tmst_skins_rows.c'), '-o', str(cls.exe)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def rows(self, id, guest=0, third=0, rp=0, variants=0, files=0, busy=0, same='00000', extras='', skins=False, legacy='',
             cards=False):
        out = subprocess.run([str(self.exe), 'rows', *map(str, (id, guest, third, rp, variants, files, busy, same)),
                              *([extras] if extras else []), *(['L:' + legacy] if legacy else [])],
                             check=True, capture_output=True, text=True).stdout.splitlines()
        rows = [tuple(line.rsplit(' ', 5)) for line in out]
        return rows if cards else [r[:5] for r in rows] if skins else [r[:4] for r in rows]

    def test_pack_costume(self):
        # Local #9: Jarkins' copies of the import (mods/jarkins-stock) absent, a costume is a pack's
        # only where the pack's own files are installed; the import's keeps its TTT row.
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            ttt1, pack = base / 'mods/ttt1', base / 'mods/jarkins-guests/joker/data'
            ttt1.mkdir(parents=True); pack.mkdir(parents=True)
            name = 'Kazuya-TTT1-arcade-P2'

            def put(folder, model, tim):
                (folder / (name + '.3dm')).write_bytes(model)
                (folder / (name + '.tim')).write_bytes(tim)

            def packs():
                return subprocess.run([str(self.exe), 'packs', base.as_posix() + '/', 'Kazuya', '2', 'joker'],
                                      check=True, capture_output=True, text=True).stdout.strip()

            put(pack, b'model' * 3000, b'joker' * 3000)
            put(ttt1, b'model' * 3000, b'joker' * 3000)
            self.assertEqual(packs(), '1')
            put(ttt1, b'model' * 3000, b'stock' * 3000)     # the same model, the import's paint
            self.assertEqual(packs(), '0')
            put(ttt1, b'model' * 3000 + b'x', b'joker' * 3000)
            self.assertEqual(packs(), '0')
            (ttt1 / (name + '.3dm')).unlink()
            self.assertEqual(packs(), '0')

    def test_native_without_ttt1(self):
        # Paul without the import: the game's two costumes; the third on Start once unlocked.
        self.assertEqual(self.rows(0), [('P1', SQUARE, '0', '-1'), ('P2', CROSS, '1', '-1')])
        self.assertEqual(self.rows(0, third=1)[-1], ('P3', START, '2', '-1'))
        # Team Battle: Start keeps its job, triangle takes the third.
        self.assertEqual(self.rows(0, third=1, busy=1)[-1], ('P3', TRIANGLE, '2', '-1'))

    def test_native_on_ttt1_models(self):
        # Tekken 3's costumes (RP, RK, Start) first as T3 P1..P3, then TTT1's (LP, LK); each keeps its variant
        rows = self.rows(9, third=1, rp=1, variants=0x1f)
        self.assertEqual(rows, [('T3 P1', TRIANGLE, '0', '2'), ('T3 P2', CIRCLE, '1', '3'), ('T3 P3', R1, '2', '4'),
                                ('TTT P1', SQUARE, '0', '0'), ('TTT P2', CROSS, '1', '1')])
        # The third locked: no T3 P3 (Start would be the punch costume).
        labels = [r[0] for r in self.rows(9, rp=1, variants=0x1f)]
        self.assertEqual(labels, ['T3 P1', 'T3 P2', 'TTT P1', 'TTT P2'])

    def test_anna_and_mokujin(self):
        # their Tekken 3 costumes are LP and LK (Anna's third RP); TTT1's after
        self.assertEqual([(r[0], r[3]) for r in self.rows(18, rp=1, variants=0x0f)],
                         [('T3 P1', '0'), ('T3 P2', '1'), ('T3 P3', '2'), ('TTT P1', '3')])
        self.assertEqual([(r[0], r[3]) for r in self.rows(15, rp=1, variants=0x0f)],
                         [('T3 P1', '0'), ('T3 P2', '1'), ('TTT P1', '2'), ('TTT P2', '3')])

    def test_a_variant_twice_is_one_row(self):
        # Mokujin's RK and Start are his LK and RP again (their files the same): his TTT P1 alone
        self.assertEqual([(r[0], r[3]) for r in self.rows(15, third=1, rp=1, variants=0x1f, same='00023')],
                         [('T3 P1', '0'), ('T3 P2', '1'), ('TTT P1', '2')])
        # without the RP model the Start variant is no repeat of a row shown: it stays
        self.assertEqual([(r[0], r[3]) for r in self.rows(15, third=1, variants=0x1f, same='00023')],
                         [('T3 P1', '0'), ('T3 P2', '1'), ('TTT P1', '4')])

    def test_extras(self):
        # the Expanded's skins after the other rows, on their costume's key (Nina's White Satin: kick)
        rows = self.rows(5, rp=1, variants=0x0f, extras='0:4000', skins=True)
        self.assertEqual(rows[-1], ('EXTRA 1', CROSS, '1', '-1', '0'))
        self.assertEqual([r[0] for r in rows], ['T3 P1', 'T3 P2', 'TTT P1', 'TTT P2', 'EXTRA 1'])
        # without the import too, numbered from 1
        self.assertEqual([r[0] for r in self.rows(7, extras='1:8000,1:4000')], ['P1', 'P2', 'EXTRA 1', 'EXTRA 2'])

    def test_add_on_cards(self):
        # another add-on's cards (Jarkins' packs) after the Expanded's skins, numbered on: Julia's BLUE
        # TURQUOISE, then CHEIF'S CHEIF (punch) and PINK & BLACK (kick), gallery indexes 3 and 4
        rows = self.rows(10, rp=1, variants=0x0f, extras='5:8000,-1:8000:3,-1:4000:4', cards=True)
        self.assertEqual(rows[-3:], [('EXTRA 1', SQUARE, '0', '-1', '5', '-1'), ('EXTRA 2', SQUARE, '0', '-1', '-1', '3'),
                                     ('EXTRA 3', CROSS, '1', '-1', '-1', '4')])
        # a guest's: its own costumes, then the cards (Roger: P1, ROGER GREY on kick)
        self.assertEqual(self.rows(35, guest=1, files=1, extras='-1:4000:0', cards=True),
                         [('TTT P1', SQUARE, '0', '-1', '-1', '-1'), ('EXTRA 1', CROSS, '1', '-1', '-1', '0')])
        # Kazuya: a Start card is his third costume, none where Start keeps its own job
        self.assertEqual([r[0] for r in self.rows(23, guest=1, files=3, extras='-1:4000:0,-1:0008:1')],
                         ['TTT P1', 'TTT P2', 'EXTRA 1', 'EXTRA 2'])
        self.assertEqual([r[0] for r in self.rows(23, guest=1, files=3, busy=1, extras='-1:4000:0,-1:0008:1')],
                         ['TTT P1', 'TTT P2', 'EXTRA 1'])
        # after a guest's LEGACY rows
        self.assertEqual([r[0] for r in self.rows(30, guest=1, files=1, legacy='5', extras='-1:8000:0')],
                         ['TTT P1', 'LEGACY 1', 'EXTRA 1'])

    def test_legacies(self):
        # the Legacy Costume Pack's after the TTT rows, before the EXTRA ones: square, punch costume, variants 5..7
        rows = self.rows(13, rp=1, variants=0x0f, extras='6:4000', legacy='567')
        self.assertEqual([r[0] for r in rows], ['T3 P1', 'T3 P2', 'TTT P1', 'TTT P2', 'LEGACY 1', 'LEGACY 2', 'LEGACY 3',
                                                'EXTRA 1'])
        self.assertEqual(rows[4:7], [('LEGACY 1', SQUARE, '0', '5'), ('LEGACY 2', SQUARE, '0', '6'),
                                     ('LEGACY 3', SQUARE, '0', '7')])
        # Xiaoyu keeps P8 (her random cell's): two, on 5 and 6
        self.assertEqual([r[0] for r in self.rows(7, rp=1, variants=0x1f, legacy='56')][-2:], ['LEGACY 1', 'LEGACY 2'])
        # a guest's after its TTT rows (P.Jack's: P1, P2, then LEGACY 1 on its costume 5's files)
        self.assertEqual(self.rows(30, guest=1, files=3, legacy='5'), [('TTT P1', SQUARE, '0', '-1'), ('TTT P2', CROSS, '1', '-1'),
                                                                      ('LEGACY 1', SQUARE, '0', '5')])
        self.assertEqual([r[0] for r in self.rows(30, guest=1, files=1)], ['TTT P1'])

    def test_gon_and_drb(self):
        self.assertEqual([r[0] for r in self.rows(17)], ['T3 P1', 'T3 P2'])
        self.assertEqual([r[0] for r in self.rows(19, third=1)], ['T3 P1', 'T3 P2', 'T3 P3'])

    def test_guest(self):
        self.assertEqual(self.rows(30, guest=1, files=1), [('TTT P1', SQUARE, '0', '-1')])
        self.assertEqual([r[0] for r in self.rows(30, guest=1, files=7)], ['TTT P1', 'TTT P2', 'TTT P3'])
        # Team Battle, Tekken Ball: the third on triangle
        self.assertEqual(self.rows(30, guest=1, files=7, busy=1)[-1], ('TTT P3', TRIANGLE, '2', '-1'))
        # a guest without its second costume (Tetsujin): its third named TTT P2
        self.assertEqual([(r[0], r[2]) for r in self.rows(30, guest=1, files=5)], [('TTT P1', '0'), ('TTT P2', '2')])

    def test_out_of_roster(self):
        self.assertEqual(self.rows(22), [])

    def test_no_start_model_keeps_the_third(self):
        # L5: Gun Jack (no P5): Tekken 3's third costume (Jack-2) on its PS1 model, T3 P3 on Start
        self.assertEqual(self.rows(16, third=1, rp=1, variants=0x0f),
                         [('T3 P1', TRIANGLE, '0', '2'), ('T3 P2', CIRCLE, '1', '3'), ('T3 P3', START, '2', '-1'),
                          ('TTT P1', SQUARE, '0', '0'), ('TTT P2', CROSS, '1', '1')])
        self.assertEqual(self.rows(16, third=1, rp=1, variants=0x0f, busy=1)[2], ('T3 P3', TRIANGLE, '2', '-1'))
        # locked: none
        self.assertEqual([r[0] for r in self.rows(16, rp=1, variants=0x0f)], ['T3 P1', 'T3 P2', 'TTT P1', 'TTT P2'])

    def test_random_cell_row(self):
        # L5: Xiaoyu's green P8 (the random cell's variant 7): TTT P3 on square, after TTT1's own
        rows = self.rows(7, third=1, rp=1, variants=0x9f)
        self.assertEqual([r[0] for r in rows], ['T3 P1', 'T3 P2', 'T3 P3', 'TTT P1', 'TTT P2', 'TTT P3'])
        self.assertEqual(rows[-1], ('TTT P3', SQUARE, '0', '7'))

    def test_dr_character_labels(self):
        # Devil Jin (a DR character): his costumes T5DR P1.., not TTT P1..
        out = subprocess.run([str(self.exe), 'rows', '41', '1', '0', '0', '0', '3', '0'], check=True, capture_output=True,
                             text=True, env={**os.environ, 'TMST_DR': '1'}).stdout.splitlines()
        self.assertEqual([line.rsplit(' ', 5)[0] for line in out], ['T5DR P1', 'T5DR P2'])

    def test_cpu_random_pool(self):
        # CPU COSTUME = RANDOM: every row once over as many draws (T3, TTT, LEGACY, EXTRA), no add-on card
        args = [str(self.exe), 'rows', '9', '0', '1', '1', str(0x1f), '0', '0', '00000', '0:8000,-1:4000:3', 'L:5']
        out = subprocess.run(args, check=True, capture_output=True, text=True,
                             env={**os.environ, 'TMST_RANDOM': '8'}).stdout.splitlines()
        self.assertEqual(out, ['T3 P1', 'T3 P2', 'T3 P3', 'TTT P1', 'TTT P2', 'LEGACY 1', 'EXTRA 1', 'T3 P1'])
        # with the add-ons' cards (issue #44: not in the Free Tournament)
        out = subprocess.run(args, check=True, capture_output=True, text=True,
                             env={**os.environ, 'TMST_RANDOM': '8', 'TMST_CPU': 'cards'}).stdout.splitlines()
        self.assertEqual(out[6:], ['EXTRA 1', 'EXTRA 2'])
        # a fighter without rows: none
        out = subprocess.run([str(self.exe), 'rows', '22', '0', '0', '0', '0', '0', '0'], check=True, capture_output=True,
                             text=True, env={**os.environ, 'TMST_RANDOM': '1'}).stdout.split()
        self.assertEqual(out, ['-'])

    def test_team_battle_cpu_pool(self):
        # Issue #43: a CPU member draws from CPU COSTUME's pool: TTT P1, P2 or the T3 rows; no LEGACY, no EXTRA
        def pool(pick, *row, costume=0):
            out = subprocess.run([str(self.exe), 'rows', *map(str, row)], check=True, capture_output=True, text=True,
                                 env={**os.environ, 'TMST_RANDOM': '6', 'TMST_CPU': pick, 'TMST_COSTUME': str(costume)}).stdout
            return out.splitlines()
        jin = (9, 0, 1, 1, 0x1f, 0, 0, '00000', '0:8000', 'L:5')
        self.assertEqual(pool('ttt', *jin), ['TTT P1', 'TTT P2'] * 3)
        self.assertEqual(pool('t3', *jin), ['T3 P1', 'T3 P2', 'T3 P3'] * 2)
        # Xiaoyu's random cell (TTT P3) is RANDOM's alone; Gun Jack's T3 P3 on its PS1 model counts
        self.assertEqual(set(pool('ttt', 7, 0, 1, 1, 0x9f, 0, 0)), {'TTT P1', 'TTT P2'})
        self.assertEqual(set(pool('t3', 16, 0, 1, 1, 0x0f, 0, 0)), {'T3 P1', 'T3 P2', 'T3 P3'})
        # a guest: TTT P1, P2; nothing of Tekken 3's. Gon: Tekken 3's alone. No import: the Expanded's
        self.assertEqual(set(pool('ttt', 30, 1, 0, 0, 0, 7, 0)), {'TTT P1', 'TTT P2'})
        self.assertEqual(set(pool('t3', 30, 1, 0, 0, 0, 7, 0)), {'-'})
        self.assertEqual(set(pool('ttt', 17, 0, 0, 0, 0, 0, 0)), {'-'})
        self.assertEqual(set(pool('t3', 17, 0, 0, 0, 0, 0, 0)), {'T3 P1', 'T3 P2'})
        self.assertEqual(set(pool('t3', 0, 0, 0, 0, 0, 0, 0)), {'-'})
        # Kuma stays Kuma, Panda Panda; Eddy Eddy, Tiger Tiger
        self.assertEqual(set(pool('ttt', 11, 0, 0, 1, 0x0f, 0, 0)), {'TTT P1'})
        self.assertEqual(set(pool('ttt', 11, 0, 0, 1, 0x0f, 0, 0, costume=1)), {'TTT P2'})
        self.assertEqual(set(pool('t3', 8, 0, 1, 1, 0x1f, 0, 0)), {'T3 P1', 'T3 P2'})
        self.assertEqual(set(pool('t3', 8, 0, 1, 1, 0x1f, 0, 0, costume=2)), {'T3 P3'})

    def test_random_fill_pool(self):
        # Team Battle's Random fill: every row, whatever CPU COSTUME says; an add-on's cards too (issue #44)
        def pool(*row, costume=0, draws=8):
            out = subprocess.run([str(self.exe), 'rows', *map(str, row)], check=True, capture_output=True, text=True,
                                 env={**os.environ, 'TMST_RANDOM': str(draws), 'TMST_CPU': 'fill', 'TMST_COSTUME': str(costume)}).stdout
            return out.splitlines()
        self.assertEqual(pool(9, 0, 1, 1, 0x1f, 0, 0, '00000', '0:8000,-1:4000:3', 'L:5'),
                         ['T3 P1', 'T3 P2', 'T3 P3', 'TTT P1', 'TTT P2', 'LEGACY 1', 'EXTRA 1', 'EXTRA 2'])
        # a guest's costumes, its LEGACY too
        self.assertEqual(pool(30, 1, 0, 0, 0, 7, 0, 'L:5', draws=4), ['TTT P1', 'TTT P2', 'TTT P3', 'LEGACY 1'])
        # Kuma stays Kuma, Panda Panda; Eddy Eddy, Tiger Tiger
        self.assertEqual(set(pool(11, 0, 0, 1, 0x0f, 0, 0)), {'T3 P1', 'TTT P1'})
        self.assertEqual(set(pool(11, 0, 0, 1, 0x0f, 0, 0, costume=1)), {'T3 P2', 'TTT P2'})
        self.assertEqual(set(pool(8, 0, 1, 1, 0x1f, 0, 0, costume=2)), {'T3 P3'})
        self.assertEqual(set(pool(22, 0, 0, 0, 0, 0, 0)), {'-'})


EXPANDED = ADDON.parents[1]
TTT1 = EXPANDED / 'build-release/mods/ttt1'
EXE = EXPANDED / 'disc/SLUS_004.02'


@unittest.skipUnless(compiler() and EXE.is_file() and (TTT1 / 'Jin-TTT1-idle.poses').is_file(),
                     'no compiler, disc or TTT1 import')
class PreviewTest(unittest.TestCase):
    """The 3D preview (tmst_skins_preview.c) on the player's own data (game data: skipped without it)."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        src = ADDON / 'src/skins'
        cls.exe = Path(cls.tmp.name) / 'preview.exe'
        # the Expanded's skin matching (gpu_hd_texture_match.h) beside the add-on
        subprocess.run([compiler(), '-O2', '-Wall', '-Werror', '-I', str(src), '-I', str(EXPANDED / 'psxrecomp/runtime/include'),
                        str(ADDON / 'tests/c/preview_main.c'),
                        str(src / 'tmst_skins_preview.c'), str(src / 'tmst_mips.c'), '-o', str(cls.exe), '-lm'], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def draw(self, model, tim, start, idle, native):
        out = Path(self.tmp.name) / 'p.raw'
        r = subprocess.run([str(self.exe), 'preview', str(model), str(tim), str(start), str(TTT1 / f'{idle}-TTT1-idle.poses'),
                            '0', str(native), str(EXE), '180', '300', str(out)], check=True, capture_output=True, text=True)
        return tuple(map(int, r.stdout.split()))[:2]

    def test_t3_costume_model(self):
        # a T3 row's preview: the TTT1 model of the Tekken 3 costume (Jin's punch costume: RP, P3)
        tris, opaque = self.draw(TTT1 / 'Jin-Native-TTT1-arcade-P3.3dm', TTT1 / 'Jin-Native-TTT1-arcade-P3.tim', 0, 'Jin', 0)
        self.assertGreater(tris, 700)           # those facing the camera (L22)
        self.assertGreater(opaque, 10000)

    def test_ttt_model(self):
        tris, opaque = self.draw(TTT1 / 'Jin-Native-TTT1-arcade-P1.3dm', TTT1 / 'Jin-Native-TTT1-arcade-P1.tim', 0, 'Jin', 0)
        self.assertEqual(tris, 753)             # of 1242, those facing the camera (L22)
        self.assertGreater(opaque, 12000)

    def test_polygons_turned_away(self):
        # L22: Feng's apron is two sheets in one plane, the cloth and its grey lining: with both drawn
        # they flickered through each other as he breathed. His cloth's gold stays put through the stance.
        model = TTT1 / 'Feng-DR-arcade-P1'
        if not Path(f'{model}.3dm').is_file():
            self.skipTest('no Tekken 5 DR content')
        out, gold = Path(self.tmp.name) / 'p.raw', []
        for frame in range(0, 36, 6):
            subprocess.run([str(self.exe), 'preview', f'{model}.3dm', f'{model}.tim', '0', str(TTT1 / 'Feng-DR-idle.poses'), str(frame),
                            '0', str(EXE), '180', '300', str(out), '-0.9', f'{model}.acc', '33'], check=True, capture_output=True)
            px = out.read_bytes()
            box = [px[(y * 180 + x) * 4:(y * 180 + x) * 4 + 3] for y in range(155, 235) for x in range(65, 95)]     # b, g, r
            gold.append(sum(r > 120 and r - b > 60 for b, g, r in box))
        self.assertGreater(min(gold), max(gold) * 0.8, gold)

    def test_gon_and_drb_tekken3_models(self):
        # their Tekken 3 models from the disc (tools/t3_models.py, the setup) in Paul's and Bryan's idle;
        # Gon's first TIM has an empty picture block, which the reader steps over
        t3 = ADDON / 'workspace/skins/t3-models'
        if not (t3 / 'gon-p1.3dm').is_file():
            self.skipTest('no Tekken 3 models (the setup takes them from the disc)')
        for key, idle in (('gon', 'Paul'), ('drb', 'Bryan')):
            for n in (1, 2):
                tris, opaque = self.draw(t3 / f'{key}-p{n}.3dm', t3 / f'{key}-p{n}.arc', 48, idle, 1)
                self.assertGreater(tris, 700, (key, n))
                self.assertGreater(opaque, 5000, (key, n))

    def test_skin_over_its_costume(self):
        # an EXTRA's preview: the Expanded's skin pack over the PS1 costume it is drawn on, its tiles
        # found as the renderer finds them (the band's pixels and palettes hashed)
        t3, mods = ADDON / 'workspace/skins/t3-models', EXPANDED / 'build-release/mods'
        cases = (('nina-p2', 'Nina', 'nina-white-satin', 'nina', 0), ('anna-p1', 'Anna', 'anna-jessica-rabbit', 'anna', 1))
        for key, idle, pack, name, anna in cases:
            if not (t3 / f'{key}.3dm').is_file() or not (mods / pack / f'{name}.rgba').is_file():
                self.skipTest('no Tekken 3 models or skin packs')
            out = Path(self.tmp.name) / 'p.raw'
            r = subprocess.run([str(self.exe), 'preview', str(t3 / f'{key}.3dm'), str(t3 / f'{key}.arc'), '48',
                                str(TTT1 / f'{idle}-TTT1-idle.poses'), '0', '1', str(EXE), '180', '300', str(out), '-0.9', '-',
                                '33', str(mods / pack / 'mapping.bin'), str(mods / pack / f'{name}.rgba'), str(anna)],
                               check=True, capture_output=True, text=True)
            tris, opaque, frames, springs, skinned = map(int, r.stdout.split())
            self.assertGreater(skinned, tris // 3, key)

    def test_tekken3_own_stance(self):
        # Gon's, Dr. B's and the skins' costumes in their own Tekken 3 stance (.t3m), posed in the sandbox
        t3 = ADDON / 'workspace/skins/t3-models'
        if not (t3 / 'drb-p1.t3m').is_file():
            self.skipTest('no Tekken 3 models (the setup takes them from the disc)')
        out = Path(self.tmp.name) / 'p.raw'
        for key, frames in (('drb-p1', 70), ('gon-p1', 60), ('eddy-p1', 152)):
            r = subprocess.run([str(self.exe), 'preview', str(t3 / f'{key}.3dm'), str(t3 / f'{key}.arc'), '48', str(t3 / f'{key}.t3m'),
                                '10', '1', str(EXE), '160', '260', str(out), '-0.4'], check=True, capture_output=True, text=True)
            tris, opaque, n, springs = map(int, r.stdout.split())
            self.assertEqual(n, frames, key)
            self.assertGreater(opaque, 3000, key)

    def test_stance_chain(self):
        # Eddy's stance as the fight plays it: the combat pack's first move and the two after it
        out = Path(self.tmp.name) / 'p.raw'
        r = subprocess.run([str(self.exe), 'preview', str(TTT1 / 'Eddy-Native-TTT1-arcade-P1.3dm'),
                            str(TTT1 / 'Eddy-Native-TTT1-arcade-P1.tim'), '0', str(TTT1 / 'Eddy-TTT1-combat.jmv'), '60', '0',
                            str(EXE), '150', '250', str(out), '-0.6', str(TTT1 / 'Eddy-Native-TTT1-arcade-P1.acc'), '33'],
                           check=True, capture_output=True, text=True)
        tris, opaque, frames, springs = map(int, r.stdout.split())
        self.assertEqual(frames, 152)         # 38 + 76 + 38
        self.assertEqual(springs, self.swinging(TTT1 / 'Eddy-Native-TTT1-arcade-P1.acc'))   # his dreadlocks
        self.assertGreater(opaque, 8000)

    @staticmethod
    def swinging(acc):
        b = Path(acc).read_bytes()
        return sum(b[8 + i * 28:10 + i * 28] != b'\xff\xff' for i in range(b[4]))

    def test_accessories_on_their_own_bone(self):
        # L17: the import's version 32 (B199) puts the pieces beyond four on bones 22 and 23 (rows 25
        # and 26) and writes six springs and the bones those two hang from. Xiaoyu's P2: her pigtail
        # went through her face to her chest with the file refused.
        model = TTT1 / 'Xiaoyu-Native-TTT1-arcade-P2'
        acc = Path(f'{model}.acc').read_bytes()
        if acc[4] != 6:
            self.skipTest('an import before version 32')
        def picture(data):
            f, out = Path(self.tmp.name) / 'own.acc', Path(self.tmp.name) / 'own.raw'
            f.write_bytes(data)
            r = subprocess.run([str(self.exe), 'preview', f'{model}.3dm', f'{model}.tim', '0', str(TTT1 / 'Xiaoyu-TTT1-idle.poses'),
                                '10', '0', str(EXE), '180', '300', str(out), '-0.9', str(f), '33'],
                               check=True, capture_output=True, text=True)
            return int(r.stdout.split()[3]), out.read_bytes()
        whole = self.swinging(f'{model}.acc')
        springs, right = picture(acc)
        self.assertEqual(springs, whole)
        end = 8 + 6 * 28
        # no parents, or a parent posed after its bone: that bone stays on its host, the others swing
        for data in (acc[:end], acc[:end] + b'\x16\xff\0\0'):
            springs, other = picture(data)
            self.assertEqual(springs, whole - 1)
            self.assertNotEqual(other, right)
        self.assertEqual(picture(acc[:end - 1])[0], 0)       # cut short: refused


@unittest.skipUnless(compiler() and EXE.is_file(), 'no compiler or disc')
class T3PoseTest(unittest.TestCase):
    """Tekken 3's own pose routines in the sandbox (tmst_mips.c), against the game: Jin's neutral
    clip (TEKKEN3.BNS 146 at 0xEEA2, the clip his fight plays standing), frame 95, measured in the
    fight 2026-11-30 (actor +0xF74): the legs' IK bones 12 and 15 bit for bit."""
    def test_jin_neutral_frame_95(self):
        sys.path.insert(0, str(ADDON / 'tools'))
        import t3_portraits as p
        import t3_models
        from disc_image import open_disc
        disc = p.find_disc(EXPANDED)
        if not disc:
            self.skipTest('no Tekken 3 disc')
        with open_disc(disc) as d:
            exe = d.read_file(p.EXE); bns = d.locate(p.BNS); sector, size = p.table(exe)[146]
            bank = b''.join(d.read(bns[0] + sector + k) for k in range(-(-size // 2048)))[:size]
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / 'jin.t3m'
            clip.write_bytes(t3_models.clip_at(bank, 0xEEA2))
            exe_path = Path(tmp) / 't3pose.exe'
            subprocess.run([compiler(), '-O2', '-Wall', '-Werror', '-I', str(ADDON / 'src/skins'), str(ADDON / 'tests/c/t3pose_main.c'),
                            str(ADDON / 'src/skins/tmst_mips.c'), '-o', str(exe_path)], check=True)
            out = subprocess.run([str(exe_path), 't3pose', str(EXE), str(clip), '95'], check=True, capture_output=True,
                                 text=True).stdout.splitlines()
        bones = [tuple(map(int, line.split())) for line in out[1:19]]
        self.assertEqual(bones[12], (3825, 814, 1235, -662, 3997, -587, -1324, 345, 3860))
        self.assertEqual(bones[15], (3101, 2499, -986, -1952, 3119, 1792, 1844, -886, 3547))
        self.assertEqual(bones[13], (2760, -3034, 0, 3034, 2760, 0, 0, 0, 4096))


if __name__ == '__main__':
    unittest.main()
