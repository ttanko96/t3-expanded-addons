"""tools/t2_performance_stages.py (issue #13; 2026-12: the Remake's background
and floor only): made-up packs, the recipe, and the made packs against the
Remake's when the setup has made both."""
import hashlib, struct, sys, tempfile, unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
import t2_performance_stages as tp  # noqa: E402

KNOWN = {b'FFLY', b'FTHR', b'RAIN', b'DUST', b'T2AN', b'ANI2', b'ANI3', b'ANI4', *tp.DROP}

PRIM = 40                                   # T2OB's primitive, bytes


def pack(parts):
    return tp.packed(b'ASTG' + struct.pack('<2H', 3, 215), parts)


def objs(models, layouts):
    """T2OB: models as (vertices, primitives), then layouts drawing calls."""
    b = struct.pack('<I', len(models))
    for nv, np_ in models:
        b += struct.pack('<2H', nv, np_) + bytes(8 * nv + PRIM * np_)
    b += struct.pack('<I', layouts)
    for i in range(layouts):
        b += struct.pack('<BBHHH', i, 0, 1009, 64, 0)
    return b




class Transform(unittest.TestCase):
    def setUp(self):
        self.parts = [(b'VRAM', b'\x01' * 32), (b'TILE', struct.pack('<2I', 512, 3) + b't' * 40),
                      (b'T2OB', objs([(3, 2), (4, 1)], 6)), (b'T2RT', b'r' * 8),
                      (b'T2OA', struct.pack('<H', 203) + b'\0\0'), (b'GULL', struct.pack('<16h', *range(16))),
                      (b'GRAS', struct.pack('<hh', 4500, 0)), (b'FTHR', struct.pack('<h', 90) + b'x' * 30),
                      (b'FFLY', struct.pack('<h', 28) + b'y' * 22), (b'T2AN', b'a' * 12), (b'DIYA', b'd' * 8),
                      (b'COLL', b'c' * 16), (b'FIXW', b'f' * 4), (b'DUST', b'u' * 8)]
        self.pack = pack(self.parts)

    def test_background_and_floor_only(self):
        out = dict(tp.sections(tp.performance(self.pack)))
        for sid in tp.DROP:
            self.assertNotIn(sid, out)
        self.assertEqual(out[b'TILE'], struct.pack('<2I', 512, 0))           # its tile size, no tiles
        for sid in (b'VRAM', b'T2AN', b'FTHR', b'FFLY', b'DUST'):              # the background, the 2D particles
            self.assertEqual(out[sid], dict(self.parts)[sid])

    def test_drop_and_counts(self):
        out = dict(tp.sections(tp.performance(self.pack, {'drop': ['FFLY'], 'counts': {'FTHR': 30}})))
        self.assertNotIn(b'FFLY', out)
        self.assertEqual(struct.unpack_from('<h', out[b'FTHR'])[0], 30)
        self.assertEqual(out[b'FTHR'][2:32], b'x' * 30)
        # a count only lowers
        out = dict(tp.sections(tp.performance(self.pack, {'counts': {'FTHR': 200}})))
        self.assertEqual(struct.unpack_from('<h', out[b'FTHR'])[0], 90)

    def test_pack_readable(self):
        out = tp.performance(self.pack)
        n, size = struct.unpack_from('<2I', out, 8)
        self.assertEqual(size, len(out))
        self.assertEqual(n, len([p for p in self.parts if p[0] not in tp.DROP]))
        self.assertEqual(out[:8], self.pack[:8])

    def test_convert(self):
        classic_copy = pack([(b'VRAM', b'\x02' * 8), (b'TILE', b't' * 8)])
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            (out / 'remake').mkdir()
            (out / 'performance').mkdir()
            (out / 'remake/stage02.ast').write_bytes(self.pack)
            (out / 'remake/stage03.ast').write_bytes(classic_copy)
            (out / 'performance/stage09.ast').write_bytes(b'old')
            before = hashlib.sha256(self.pack).digest()
            names = tp.convert(out, say=lambda *_: None, rules={2: {'drop': ['FFLY']}})
            self.assertEqual(names, ['performance/stage02.ast', 'performance/stage03.ast'])
            self.assertFalse((out / 'performance/stage09.ast').exists())
            self.assertNotIn(b'FFLY', dict(tp.sections((out / 'performance/stage02.ast').read_bytes())))
            self.assertEqual((out / 'performance/stage03.ast').read_bytes(), classic_copy)    # the Classic's as it is
            self.assertEqual(hashlib.sha256((out / 'remake/stage02.ast').read_bytes()).digest(), before)


class Recipe(unittest.TestCase):
    def test_recipe(self):
        rules = tp.recipe()
        # the user's, 2026-12-08: Taj Mahal's fireflies off, petals 90 -> 30; Serene Forest's leaves 80 -> 30
        self.assertEqual(rules[16]['drop'], ['FFLY'])
        self.assertEqual(rules[16]['counts'], {'FTHR': 30})
        self.assertEqual(rules[7]['counts'], {'FTHR': 30})
        for stage, rule in rules.items():
            self.assertTrue(rule.get('why'), stage)
            self.assertLessEqual(set(rule) - {'why', 'drop', 'counts'}, set(), stage)
            self.assertLessEqual({s.encode() for s in rule.get('drop', [])}, KNOWN, stage)
            self.assertLessEqual({s.encode() for s in rule.get('counts', {})}, set(tp.COUNTED), stage)

    def test_staging_and_setup(self):
        self.assertIn('"workspace/t2-stages/performance|mods/t2-stages/performance"',
                      (ADDON / 'addon.cmake').read_text(encoding='utf-8'))
        setup = (ADDON / 'setup/tmst_setup.py').read_text(encoding='utf-8')
        self.assertIn('tekken2_remake_stages, tekken2_performance_stages', setup)

    def test_runtime(self):
        """The runtime's third version: its folder the staged one, its row's label, TEKKEN 1 STAGES' two."""
        c = (ADDON / 'src/tekken2/tmst_tekken2_stages.c').read_text(encoding='utf-8')
        self.assertIn('{ "classic", "remake", "performance" }', c)
        self.assertIn('{ "CLASSIC", "REMAKE", "PERFORMANCE" }', c)
        self.assertIn(f'"{tp.PERFORMANCE}"', c)
        self.assertIn('T1_VERSIONS = PERFORMANCE', c)
        self.assertIn('"TEKKEN 1 STAGES", version_labels, T1_VERSIONS', c)


class Made(unittest.TestCase):
    """The setup's packs (skipped before it made them)."""
    def setUp(self):
        self.remake = ADDON / 'workspace/t2-stages/remake'
        self.perf = ADDON / 'workspace/t2-stages/performance'
        if not any(self.perf.glob('stage*.ast')):
            self.skipTest('no Performance packs (run the setup)')
        newest = max(p.stat().st_mtime for p in self.remake.glob('stage*.ast'))
        if min(p.stat().st_mtime for p in self.perf.glob('stage*.ast')) < newest:
            self.skipTest('the Performance packs older than the Remake packs (run the setup)')

    def test_made_as_the_recipe_says(self):
        rules = tp.recipe()
        for path in sorted(self.remake.glob('stage*.ast')):
            mine = self.perf / path.name
            self.assertTrue(mine.is_file(), path.name)
            pack = path.read_bytes()
            want = tp.performance(pack, rules.get(tp.stage_of(path.name))) if tp.remade(pack) else pack
            self.assertEqual(mine.read_bytes(), want, path.name)


if __name__ == '__main__':
    unittest.main()
