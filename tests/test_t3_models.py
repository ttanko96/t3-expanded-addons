"""tools/t3_models.py: its checks on made-up data; with the Expanded's Tekken 3 disc
beside the add-on, Gon's and Dr. B's models from it."""
import struct, sys, tempfile, unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
sys.path.insert(0, str(ADDON / 'setup'))
import t3_models as t3  # noqa: E402


class T3ModelsTest(unittest.TestCase):
    def test_checks(self):
        model = struct.pack('<2I', 27, 45) + b'3DMK' + bytes(12 + 27 * 56)
        t3.check_model(model)
        with self.assertRaises(ValueError):
            t3.check_model(b'\0' * 8 + b'XXXX' + bytes(2000))
        arc = struct.pack('<2I', 5, 48) + bytes(40) + struct.pack('<2I', 16, 8)
        t3.check_arc(arc)
        with self.assertRaises(ValueError):
            t3.check_arc(struct.pack('<2I', 5, 40) + bytes(56))

    def test_stance(self):
        # a clip's size from its channels' kinds
        clip = bytes([30, 1]) + bytes([0] * 47) + bytes([2]) + bytes(2 * 3)
        bank = bytes(10) + clip + bytes(8)
        self.assertEqual(t3.clip_at(bank, 10), clip)
        with self.assertRaises(ValueError):
            t3.clip_at(bank[:40], 10)
        self.assertEqual(set(t3.STANCES), {k for k, _ in t3.MODELS})

    def test_setup_runs_it(self):
        import tmst_setup
        names = [s.__name__ for s in tmst_setup.STEPS]
        self.assertIn('tekken3_models', names)
        import tmst_gui
        self.assertIn('tekken3_models', tmst_gui.STEP_TEXT)

    def test_the_expanded_disc(self):
        disc = t3.find_disc(ADDON.parents[1])
        if not disc:
            self.skipTest('no Tekken 3 disc beside the add-on')
        with tempfile.TemporaryDirectory() as tmp:
            names = t3.convert(disc, Path(tmp), say=lambda _: None)
            self.assertEqual(names, [f'{k}-p{n}.{e}' for (k, n) in t3.MODELS for e in ('3dm', 'arc', 't3m')])
            self.assertEqual((Path(tmp) / 'eddy-p1.t3m').read_bytes()[0], 38)     # his ginga's first part
            self.assertEqual((Path(tmp) / 'drb-p1.t3m').read_bytes()[0], 70)      # his crouch, from bank 279


if __name__ == '__main__':
    unittest.main()
