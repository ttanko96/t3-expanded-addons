"""tools/jukebox_titles.py, on a temporary Expanded folder (no disc)."""
import importlib.util, re, tempfile, unittest
from pathlib import Path

ADDON = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jukebox_titles', ADDON / 'tools/jukebox_titles.py')
jukebox_titles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(jukebox_titles)


class JukeboxTitlesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        music = self.root / 'addons/tmst/workspace/t2-music/arcade'
        music.mkdir(parents=True)
        for name in ('t2-paul.bgm', 't2-new.bgm'):
            (music / name).write_bytes(b'T3BGM001')
        self.defaults = jukebox_titles.DEFAULTS
        jukebox_titles.DEFAULTS = self.root / 'defaults'
        jukebox_titles.DEFAULTS.mkdir()
        (jukebox_titles.DEFAULTS / 'tekken2-arcade.txt').write_text('t2-paul.bgm = Paul (T2 Arcade)\n', encoding='utf-8')

    def tearDown(self) -> None:
        jukebox_titles.DEFAULTS = self.defaults
        self.tmp.cleanup()

    def lines(self, name: str) -> list[str]:
        text = (self.root / 'addons/tmst/workspace/jukebox' / name).read_text(encoding='utf-8')
        return [line for line in text.splitlines() if line and not line.startswith('#')]

    def test_only_what_the_defaults_name(self) -> None:
        jukebox_titles.update(self.root)
        self.assertEqual(self.lines('tekken2-arcade.txt'), ['t2-paul.bgm = Paul (T2 Arcade)'])

    def test_user_lines_stay(self) -> None:
        lists = self.root / 'addons/tmst/workspace/jukebox'
        lists.mkdir(parents=True)
        (lists / 'tekken2-arcade.txt').write_text('# mine\nt2-paul = Mine --disable\ngone.bgm = Gone\n', encoding='utf-8')
        jukebox_titles.update(self.root)
        self.assertEqual(self.lines('tekken2-arcade.txt'), ['t2-paul = Mine --disable', 'gone.bgm = Gone'])
        (jukebox_titles.DEFAULTS / 'tekken2-arcade.txt').write_text('t2-paul.bgm = Paul\nt2-new.bgm = New\n', encoding='utf-8')
        jukebox_titles.update(self.root)                    # a line the add-on's list has
        self.assertEqual(self.lines('tekken2-arcade.txt'), ['t2-paul = Mine --disable', 'gone.bgm = Gone', 't2-new.bgm = New'])

    def test_made_again_while_nobody_changed_it(self) -> None:
        jukebox_titles.update(self.root)
        (jukebox_titles.DEFAULTS / 'tekken2-arcade.txt').write_text(
            't2-paul.bgm = Paul, new title\nt2-new.bgm = New\n', encoding='utf-8')
        jukebox_titles.update(self.root)
        self.assertEqual(self.lines('tekken2-arcade.txt'), ['t2-paul.bgm = Paul, new title', 't2-new.bgm = New'])
        path = self.root / 'addons/tmst/workspace/jukebox/tekken2-arcade.txt'
        path.write_text(path.read_text(encoding='utf-8') + 'mine.bgm = Mine\n', encoding='utf-8')
        (jukebox_titles.DEFAULTS / 'tekken2-arcade.txt').write_text('t2-paul.bgm = Paul again\n', encoding='utf-8')
        jukebox_titles.update(self.root)                    # written by hand: it stays
        self.assertEqual(self.lines('tekken2-arcade.txt'), ['t2-paul.bgm = Paul, new title', 't2-new.bgm = New', 'mine.bgm = Mine'])

    def test_pieces_not_named_not_made(self) -> None:
        (jukebox_titles.DEFAULTS / 'tekken2-arcade.txt').write_text(
            't2-paul.bgm = Paul --disable\nt2-music-15.bgm = Ten\n', encoding='utf-8')
        (jukebox_titles.DEFAULTS / 'tekken1-arcade.txt').write_text('t2-new.bgm = New (T1)\n', encoding='utf-8')
        (jukebox_titles.DEFAULTS / 'tekken2-console.txt').write_text('t2-music-15.bgm = Ten --disable\n', encoding='utf-8')
        pieces = ['t2-paul.bgm', 't2-new.bgm', 't2-music-15.bgm', 't2-music-18.bgm']
        # t2-paul: the Tournament's (KEEP); t2-new: Tekken 1's list names it; t2-music-18: no list.
        self.assertEqual(jukebox_titles.skipped('t2-music/arcade', pieces), ['t2-music-18.bgm'])
        self.assertEqual(jukebox_titles.skipped('t2-music/console', ['t2-music-15.bgm', 't2-paul.bgm']),
                         ['t2-music-15.bgm'])
        (jukebox_titles.DEFAULTS / 'tekken1-arcade.txt').unlink()
        self.assertEqual(jukebox_titles.skipped('t2-music/arcade', pieces), ['t2-music-18.bgm', 't2-new.bgm'])

    def test_keep_is_what_the_addon_plays(self) -> None:
        played = set()
        for path in (ADDON / 'src').rglob('*.c'):
            if 'jukebox' not in path.parts:
                played |= set(re.findall(r'"([a-z0-9-]+\.bgm)"', path.read_text(encoding='utf-8')))
        kept = set().union(*jukebox_titles.KEEP.values())
        self.assertTrue(played)
        self.assertEqual(played - kept, set())
        jukebox_titles.DEFAULTS = self.defaults             # the add-on's own lists
        for folder in jukebox_titles.MADE:
            mine = played & jukebox_titles.KEEP.get(folder, set())
            self.assertEqual(jukebox_titles.skipped(folder, mine), [], folder)

    def test_tekken1_only_what_it_names(self) -> None:
        jukebox_titles.update(self.root)
        self.assertEqual(self.lines('tekken1-arcade.txt'), [])

    def music(self, folder: str, *names: str) -> None:
        d = self.root / 'addons/tmst/workspace' / folder
        d.mkdir(parents=True, exist_ok=True)
        for name in names:
            (d / name).write_bytes(b'T3BGM001')

    def test_tekken1_hand_written_gets_missing_lines(self) -> None:
        # issue #28: a Tekken 1 list written by hand gets the lines of the pieces
        # both folders (the Tekken 1 disc's, the Tekken 2 disc's) have.
        self.music('t1-music/console', 't1-music-11.bgm', 't1-music-12.bgm')
        self.music('t2-music/console', 't2-kuma.bgm')
        (jukebox_titles.DEFAULTS / 'tekken1-console.txt').write_text(
            't2-kuma.bgm = Acropolis\nt1-music-11.bgm = Fighter Select\n', encoding='utf-8')
        lists = self.root / 'addons/tmst/workspace/jukebox'
        lists.mkdir(parents=True)
        (lists / 'tekken1-console.txt').write_text('# mine\nt2-kuma.bgm = Mine\n', encoding='utf-8')
        jukebox_titles.update(self.root)
        self.assertEqual(self.lines('tekken1-console.txt'), ['t2-kuma.bgm = Mine', 't1-music-11.bgm = Fighter Select'])

    def test_former_default_made_again(self) -> None:
        # issue #28: a list of 0.x (no jukebox-titles.json yet) still the add-on's
        # list of then is the setup's: made again from today's.
        self.assertIn(jukebox_titles.digest(T1_CONSOLE_0_3_0), jukebox_titles.FORMER)
        self.music('t1-music/console', 't1-music-11.bgm')
        self.music('t2-music/console', 't2-anna.bgm')
        now = 't2-anna.bgm = King George Island, Antarctica (T1 Console)\nt1-music-11.bgm = Fighter Select (T1 Console)\n'
        (jukebox_titles.DEFAULTS / 'tekken1-console.txt').write_text(now, encoding='utf-8')
        lists = self.root / 'addons/tmst/workspace/jukebox'
        lists.mkdir(parents=True)
        (lists / 'tekken1-console.txt').write_text(T1_CONSOLE_0_3_0, encoding='utf-8')
        jukebox_titles.update(self.root)
        self.assertEqual(self.lines('tekken1-console.txt'), now.splitlines())
        # the same text after the setup wrote it once (its digest kept) and a hand changed it: it stays
        path = lists / 'tekken1-console.txt'
        path.write_text(T1_CONSOLE_0_3_0, encoding='utf-8')
        jukebox_titles.update(self.root)
        old = [line for line in T1_CONSOLE_0_3_0.splitlines() if not line.startswith('#')]
        self.assertEqual(self.lines('tekken1-console.txt'), old + ['t1-music-11.bgm = Fighter Select (T1 Console)'])


# data/jukebox/tekken1-console.txt of TMST 0.2.0 .. 1.0.0
T1_CONSOLE_0_3_0 = '''# Jukebox titles, t1-console: one line per music file, "file = title".
# Write the title you want after the "="; the setup only adds lines for new files.
# "--disable" after the "=" (with or without a title) leaves that music out of the list.
t2-anna.bgm = King George Island, Antarcticca (T1 Console)
t2-armor-king.bgm = Monument Valley, USA (T1 Console)
bruce.bgm = Marine Stadium, Japan (T1 Console)
t2-ganryu.bgm = Kyoto, Japan (T1 Console)
t2-kunimitsu.bgm = Angkor Wat, Cambodia (T1 Console)
lee.bgm = Chicago, USA (T1 Console)
pjack.bgm = Windermere, UK (T1 Console)
t2-roger.bgm = Fiji (T1 Console)
t2-wang.bgm = Sichuan, China (T1 Console)
t2-kuma.bgm = Acropolis, Greece (T1 Console)
'''


if __name__ == '__main__':
    unittest.main()
