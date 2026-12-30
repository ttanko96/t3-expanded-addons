"""setup/tmst_setup.py without installing anything: the pinned numpy it takes
from the Expanded's requirements, the steps' order."""
import sys, tempfile, unittest
from pathlib import Path
from unittest import mock

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'setup'))
import tmst_setup  # noqa: E402

REQUIREMENTS = '''# Written by tools/update_requirements.py
pillow==12.0.0 ; python_version < "3.15" \\
    --hash=sha256:aaaa
numpy==2.2.6 ; python_version < "3.11" \\
    --hash=sha256:bbbb \\
    --hash=sha256:cccc
numpy==2.3.5 ; python_version >= "3.11" \\
    --hash=sha256:dddd
numpyx==1.0 \\
    --hash=sha256:eeee
'''


class SetupTest(unittest.TestCase):
    def test_stage_workers(self):
        GB = 2**30
        w = tmst_setup.stage_workers
        self.assertEqual(w(16, 16 * GB), 6)          # this machine's kind: the processors' 6
        self.assertEqual(w(16, 8 * GB), 2)           # a laptop of 8 GB: its memory's 2
        self.assertEqual(w(12, 12 * GB), 5)
        self.assertEqual(w(4, 32 * GB), 2)           # half the processors
        self.assertEqual(w(2, 4 * GB), 1)            # never none
        self.assertEqual(w(16, None), 6)             # memory unknown: the processors'
        total = tmst_setup.platform.memory_total()
        self.assertTrue(total is None or total > GB)
        self.assertGreaterEqual(w(), 1)

    def test_pinned_takes_every_version_with_its_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'requirements-import.txt'
            path.write_text(REQUIREMENTS, encoding='utf-8')
            text = tmst_setup.pinned('numpy', path)
        self.assertEqual(text.splitlines(), [
            'numpy==2.2.6 ; python_version < "3.11" \\', '    --hash=sha256:bbbb \\', '    --hash=sha256:cccc',
            'numpy==2.3.5 ; python_version >= "3.11" \\', '    --hash=sha256:dddd'])
        self.assertEqual(tmst_setup.pinned('numpy', Path(tmp) / 'gone.txt'), '')

    def test_the_expanded_pins_numpy(self):
        text = tmst_setup.pinned('numpy', tmst_setup.ROOT / 'tools/requirements-import.txt')
        if not (tmst_setup.ROOT / 'tools/requirements-import.txt').is_file():
            self.skipTest('no Expanded beside the add-on')
        self.assertIn('numpy==', text)
        self.assertIn('--hash=sha256:', text)
        self.assertIn('pillow==', tmst_setup.pinned('pillow', tmst_setup.ROOT / 'tools/requirements-import.txt'))

    def test_modules_first_then_the_disc_then_what_needs_it(self):
        names = [s.__name__ for s in tmst_setup.STEPS]
        self.assertEqual(names[:3], ['python_packages', 'tekken2_disc', 'tekken1_disc'])
        self.assertIn('tekken1_stages', names)
        self.assertLess(names.index('tekken2_music'), names.index('jukebox_titles'))
        self.assertLess(names.index('tekken5dr_music'), names.index('jukebox_titles'))
        self.assertIn('tekken2_stages', names)
        self.assertLess(names.index('tekken2_stages'), names.index('tekken2_remake_pictures'))
        self.assertLess(names.index('tekken2_remake_pictures'), names.index('tekken2_remake_stages'))
        self.assertLess(names.index('tekken2_disc'), names.index('legacy_costumes'))   # its tiger

    def test_bonus_stages_each_on_its_own(self):
        self.assertIn('bonus_stages', [s.__name__ for s in tmst_setup.STEPS])
        sys.path.insert(0, str(ADDON / 'tools'))
        try:
            import takkle_towns, marshall_laws_dojo, mountain_training, ogres_colosseum
        except ImportError as error:
            self.skipTest(str(error))
        tools = (takkle_towns, marshall_laws_dojo, mountain_training, ogres_colosseum)
        built = []

        def builder(name, fails=False):
            def build(out, *game):
                built.append(name)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(b'pack')
                if fails:
                    raise SystemExit('does not fit')
            return build
        with tempfile.TemporaryDirectory() as tmp:
            state, zipped = Path(tmp), Path(tmp) / 'tekken3.zip'
            zipped.write_bytes(b'zip')
            outs = [state / 'bonus-stages' / t.OUTPUT.name for t in tools]
            patches = [mock.patch.multiple(t, OUTPUT=out, build=builder(t.__name__, t is marshall_laws_dojo))
                       for t, out in zip(tools, outs)]
            import bonus_pictures
            patches += [mock.patch.object(bonus_pictures, 'zip_key', lambda path: b'key'),
                        mock.patch.object(tmst_setup, 'STATE', state), mock.patch.object(tmst_setup, 'log'),
                        mock.patch.object(takkle_towns.packs, 'storm_pack', lambda root=None: None)]
            for p in patches:
                p.start()
                self.addCleanup(p.stop)
            with mock.patch.object(takkle_towns.packs, 'tekken3_zip', lambda: zipped):
                tmst_setup.bonus_stages()
                self.assertEqual(built, [t.__name__ for t in tools])        # one fails, the others are made
                self.assertEqual([out.is_file() for out in outs], [True, False, True, True])
                self.assertFalse(list(state.glob('bonus-stages/*.part')))
                built.clear()
                tmst_setup.bonus_stages()
                self.assertEqual(built, ['marshall_laws_dojo'])             # the failed one again
            built.clear()
            with mock.patch.object(takkle_towns.packs, 'tekken3_zip', lambda: None):
                tmst_setup.bonus_stages()
            self.assertEqual(([out.is_file() for out in outs], built), ([False]*4, []))     # their pictures need it
            with mock.patch.object(takkle_towns.packs, 'tekken3_zip', lambda: zipped):
                tmst_setup.bonus_stages()
                self.assertEqual(len(built), 4)

                def another(path):
                    raise ValueError('another version')
                with mock.patch.object(bonus_pictures, 'zip_key', another):
                    tmst_setup.bonus_stages()
            self.assertFalse(any(out.is_file() for out in outs))

    def test_the_expanded_python_the_bundled_one_first(self):
        windows = tmst_setup.os.name == 'nt'
        with tempfile.TemporaryDirectory() as tmp:
            runtime, venv = Path(tmp) / 'runtime/python', Path(tmp) / '.setup/venv'
            bundled = runtime / ('python.exe' if windows else 'bin/python3')
            made = venv / ('Scripts/python.exe' if windows else 'bin/python')
            with mock.patch.multiple(tmst_setup, RUNTIME=runtime, VENV=venv):
                self.assertIsNone(tmst_setup.expanded_python())
                for python in (made, bundled):               # 1.6.0's install, then updated
                    python.parent.mkdir(parents=True)
                    python.touch()
                    self.assertEqual(tmst_setup.expanded_python(), python)
                self.assertFalse(tmst_setup.in_expanded_python())
                for home in (runtime, venv):
                    with mock.patch.object(sys, 'prefix', str(home)):
                        self.assertTrue(tmst_setup.in_expanded_python())


if __name__ == '__main__':
    unittest.main()
