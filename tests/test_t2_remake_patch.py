"""tools/t2_remake_patch.py
without a disc or the user's pictures: made-up pictures and keys."""
import hashlib, io, sys, tempfile, unittest, zlib
from pathlib import Path
from unittest import mock

ADDON = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ADDON / 'tools'))
try:
    import numpy as np
    from PIL import Image
    import t2_remake_patch as tp
    import t2_remake_stages as rs
except ImportError as error:                     # numpy, Pillow: the setup's python_packages
    raise unittest.SkipTest(str(error))

KEY_A, KEY_B = hashlib.sha256(b'a').digest(), hashlib.sha256(b'b').digest()


def picture(w=96, h=40, mode='RGB', seed=1):
    rng = np.random.default_rng(seed)
    shape = (h, w, 3) if mode == 'RGB' else (h, w)
    return Image.fromarray(rng.integers(0, 256, shape, dtype=np.uint8), mode)


class Patch(unittest.TestCase):
    def test_round_trip_to_the_pixel(self):
        for mode in ('RGB', 'L'):
            img = picture(mode=mode)
            data = tp.encode(img, 17, 'beach.png', [KEY_A])
            back = tp.decode(data, KEY_A)
            self.assertEqual((back.mode, back.size, back.tobytes()), (img.mode, img.size, img.tobytes()))

    def test_another_key_does_not_open_it(self):
        data = tp.encode(picture(), 17, 'beach.png', [KEY_A])
        with self.assertRaisesRegex(ValueError, 'does not open'):
            tp.decode(data, KEY_B)

    def test_each_disc_version_opens_it(self):
        img = picture()
        data = tp.encode(img, 17, 'beach.png', [KEY_A, KEY_B])
        self.assertEqual(tp.decode(data, KEY_A).tobytes(), img.tobytes())
        self.assertEqual(tp.decode(data, KEY_B).tobytes(), img.tobytes())

    def test_damage_is_found(self):
        data = bytearray(tp.encode(picture(), 17, 'beach.png', [KEY_A]))
        data[-10] ^= 1
        with self.assertRaises(ValueError):
            tp.decode(bytes(data), KEY_A)

    def test_payload_is_no_picture(self):
        data = tp.encode(picture(400, 200), 17, 'beach.png', [KEY_A])
        p = tp.header(data)
        self.assertNotIn(b'RIFF', p['payload'][:64])
        self.assertNotIn(b'WEBP', p['payload'][:64])
        self.assertGreaterEqual(len(zlib.compress(p['payload'], 9)), len(p['payload']) * 0.995)
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / 'beach.t2p'
            good.write_bytes(data)
            self.assertEqual(tp.check([good]), [])
            # the same picture unmixed: its payload a WebP as it is
            buf = io.BytesIO()
            picture(400, 200).save(buf, 'WEBP', lossless=True)
            plain = data[:len(data) - len(p['payload'])]
            bad = Path(tmp) / 'bad.t2p'
            bad.write_bytes(plain[:8] + plain[8:].replace(len(p['payload']).to_bytes(4, 'little'),
                                                           len(buf.getvalue()).to_bytes(4, 'little'), 1)
                            + buf.getvalue())
            self.assertTrue(any('picture as it is' in e for e in tp.check([bad])))

    def test_unknown_picture_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'x.t2p'
            f.write_bytes(tp.encode(picture(), 3, 'beach.png', [KEY_A]))     # Beach is stage 17
            self.assertTrue(tp.check([f]))

    def test_the_list(self):
        want = tp.wanted()
        self.assertEqual(len(want), 23)                 # 22 backgrounds and the Grand Canyon's pines
        self.assertEqual(want['eternal-darkness.png'], 21)
        self.assertEqual(want['grand-canyon-pines.png'], 0)
        self.assertNotIn(22, want.values())             # Mirror Darkness: no background

    def test_cut_as_the_game_uses_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'source.png'
            picture(6144, 1024, seed=4).save(src)
            self.assertEqual(tp.texel(src, 8).size, (1536, 512))
            faded = tp.texel(src, 5, fade=32)
            self.assertEqual((faded.size, faded.mode), ((1536, 320), 'RGB'))
            self.assertEqual(tp.crop(src, [1290, 1426, 305, 470], [4, 2]).size, (544, 330))

    def test_a_missing_patch_is_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'beach.t2p'
            f.write_bytes(tp.encode(picture(), 17, 'beach.png', [KEY_A]))
            self.assertEqual(tp.check([f]), [])
            self.assertTrue(any('akihabara.png: no patch' in e for e in tp.check([f], complete=True)))

    def test_an_unlisted_patch_is_not_opened(self):
        # local #7: an older add-on's patch left behind is not the setup's
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, stage in (('beach.png', 17), ('akihabara-panorama.png', 0)):
                (folder / (Path(name).stem + '.t2p')).write_bytes(tp.encode(picture(), stage, name, [KEY_A]))
            with mock.patch.object(tp, 'PATCHES', folder):
                self.assertEqual([f.name for f in tp.patch_files()], ['akihabara-panorama.t2p', 'beach.t2p'])
                self.assertEqual([f.name for f in tp.listed_patches()], ['beach.t2p'])

    def test_the_patches_in_git(self):
        files = tp.patch_files()
        if not files:
            self.skipTest('no patches')
        self.assertEqual({tp.header(f.read_bytes())['name'] for f in files}, set(tp.wanted()))
        self.assertEqual(tp.check(), [])



if __name__ == '__main__':
    unittest.main()
