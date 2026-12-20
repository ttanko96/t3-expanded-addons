"""dev/tmst_guest_stock.cmake (local #14): the import's guest costumes kept
for the Jarkins add-on, run alone with cmake (skipped without one)."""
import os, shutil, subprocess, tempfile, unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
P2, P3 = 'Kazuya-TTT1-arcade-P2', 'Kazuya-TTT1-arcade-P3'


def cmake():
    if shutil.which('cmake'): return shutil.which('cmake')
    tools = ADDON.parents[1] / '.setup/tools'   # the Expanded's own (Windows)
    return next((str(p) for n in ('cmake.exe', 'cmake') for p in sorted(tools.glob(f'*/bin/{n}'))), None)


@unittest.skipUnless(cmake(), 'no cmake')
class GuestStockTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / 'a game'
        self.kept = self.game / 'addons/tmst/workspace/guest-stock'
        self.stock = self.game / 'build-release/jarkins-stock'
        self.roster = self.game / 'workspace/ttt1-import/roster'
        self.built = self.game / 'build-release/mods'
        self.stock.mkdir(parents=True)
        for pack, name in (('joker', P2), ('checker', P2), ('devil', P3)):
            self.put(self.game / f'addons/jarkins/mods/guest-mods/{pack}/data', name, pack)

    def put(self, folder, name, paint):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f'{name}.3dm').write_bytes(b'model')     # shared by the packs and the import
        (folder / f'{name}.tim').write_text(paint)

    def run_it(self):
        """A configure: Jarkins empties its folder, then ours."""
        shutil.rmtree(self.stock); self.stock.mkdir()
        return subprocess.run([cmake(), f'-DGAME={self.game.as_posix()}', f'-DKEPT={self.kept.as_posix()}',
                               f'-DSTOCK={self.stock.as_posix()}', '-P', str(ADDON / 'dev/tmst_guest_stock.cmake')],
                              check=True, capture_output=True, text=True)

    def paint(self, folder, name=P2):
        f = folder / f'{name}.tim'
        return f.read_text() if f.is_file() else None

    def test_import_deleted(self):
        self.put(self.roster, P2, 'stock')
        (self.roster / f'{P2}.acc').write_text('acc')
        self.run_it()
        shutil.rmtree(self.game / 'workspace')             # "free up disk space"
        self.put(self.built / 'ttt1', P2, 'joker')
        self.run_it()
        self.assertEqual(self.paint(self.stock), 'stock')
        self.assertEqual((self.stock / f'{P2}.acc').read_text(), 'acc')
        self.assertIsNone(self.paint(self.stock, P3))      # only a pack has it

    def test_first_run_without_import(self):
        for where in ('jarkins-stock', 'ttt1', '../mods.kept/ttt1'):
            with self.subTest(where):
                shutil.rmtree(self.kept, ignore_errors=True); shutil.rmtree(self.built, ignore_errors=True)
                self.built.mkdir()
                self.put(self.built / where, P2, 'stock')
                self.run_it()
                self.assertEqual(self.paint(self.stock), 'stock')
                shutil.rmtree(self.game / 'build-release/mods.kept', ignore_errors=True)

    def test_pack_never_kept(self):
        self.put(self.built / 'ttt1', P2, 'joker')
        self.put(self.built / 'ttt1', P3, 'devil')
        self.run_it()
        self.assertIsNone(self.paint(self.kept)); self.assertIsNone(self.paint(self.stock))
        # The Expanded's update copies mods/ttt1, packs and all, to the roster.
        self.put(self.kept, P2, 'stock')
        self.put(self.roster, P2, 'checker')
        self.run_it()
        self.assertEqual(self.paint(self.kept), 'stock'); self.assertEqual(self.paint(self.stock), 'stock')

    def test_new_import(self):
        self.put(self.kept, P2, 'stock'); self.put(self.roster, P2, 'newer')
        self.run_it()
        self.assertEqual(self.paint(self.stock), 'newer')

    def test_without_jarkins(self):
        shutil.rmtree(self.game / 'addons/jarkins')
        self.put(self.roster, P2, 'stock')
        self.run_it()
        self.assertFalse(self.kept.exists())

    def test_hooked(self):
        self.assertIn('tmst_keep_guest_stock(', (ADDON / 'dev/tmst_hook.cmake').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
