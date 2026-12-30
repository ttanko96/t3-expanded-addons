"""The packages as the launcher's Mods tab shows them: one row each under TMST, the parts as settings."""
import tomllib
import unittest
from pathlib import Path

MODS = Path(__file__).resolve().parents[1] / 'mods'


def manifest(package):
    return tomllib.loads((MODS / package / '1.0.0/manifest.toml').read_text(encoding='utf-8'))


class Manifests(unittest.TestCase):
    def parts(self, package, feature, always, parts):
        data = manifest(package)
        self.assertEqual([(f['id'], f['group']) for f in data['feature']], [(feature, 'TMST')])
        self.assertEqual({o['id']: (o['feature'], o['type'], o['default']) for o in data.get('option', [])},
                         {part: (feature, 'boolean', 'true') for part in parts})
        self.assertEqual({p['id']: (p['feature'], p.get('when_option'), p.get('when_value')) for p in data['plugin']},
                         {always: (feature, None, None), **{p: (feature, part, 'true') for part, p in parts.items()}})
        for o in data.get('option', []):
            self.assertLessEqual(max(map(len, o['description'].splitlines())), 70)     # the tooltip is not wrapped
        for d in data['feature'] + data.get('option', []):
            self.assertLess(len(d['description'].encode()), 512, d['id'])              # the launcher's buffer

    def test_tekken2_content(self):
        self.parts('tmst.tekken2', 'tekken2', 'tmst.tekken2',
                   {p: f'tmst.tekken2.{p}' for p in ('music', 'stages', 'wireframe', 'bighead')})

    def test_skin_selector(self):
        self.parts('tmst.ui.skin-selector', 'skin-selector', 'tmst.ui.skin-selector', {'legacy-costumes': 'tmst.costumes.legacy'})

    def test_tekken1_stages(self):
        self.parts('tmst.tekken1', 'stages', 'tmst.tekken1.stages', {})

    def test_challenge_mode(self):
        data = manifest('tmst.challenge')
        self.assertEqual([(f['id'], f['group']) for f in data['feature']], [('challenge', 'TMST')])
        self.assertLess(len(data['feature'][0]['description'].encode()), 512)

    def test_descriptions(self):
        """Laid out in lines, whole in the launcher's 512 byte buffer (its font has no letters past Latin-1)."""
        for path in sorted(MODS.glob('*/*/manifest.toml')):
            data = manifest(path.parent.parent.name)
            for d in [data] + data['feature'] + data.get('option', []):
                with self.subTest(package=data['id'], part=d['id']):
                    self.assertTrue(d['description'].isascii())
                    self.assertLess(len(d['description']), 512)
            for d in data['feature'] + data.get('option', []):
                self.assertIn('\n- ', d['description'], d['id'])

    def test_jukebox_names_the_mods_its_music_needs(self):
        text = manifest('tmst.jukebox')['feature'][0]['description']
        for name in (manifest('tmst.tekken2')['name'], 'Tekken 5 DR Content'):
            self.assertIn(name, text)


if __name__ == '__main__':
    unittest.main()
