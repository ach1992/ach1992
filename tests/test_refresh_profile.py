import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import refresh_profile as profile


def fake_api(path, *, missing_ok=False):
    _, owner, name, *suffix = path.split('/')
    repo = f'{owner}/{name}'
    if suffix:
        return {'tag_name': 'v1.2.3', 'draft': False, 'prerelease': False}
    return {'full_name': repo, 'private': False, 'stargazers_count': 2}


class ProfileTests(unittest.TestCase):
    def test_project_table(self):
        table = profile.build_table(fake_api)
        self.assertEqual(len(table.splitlines()), 8)
        for _, repo, _ in profile.PROJECTS:
            self.assertIn(f'https://github.com/{repo}/releases/tag/v1.2.3', table)
        self.assertEqual(table.count('★ 2'), 6)

    def test_markers_and_idempotence(self):
        original = f'Before\n{profile.BEGIN}\nold\n{profile.END}\nAfter\n'
        updated = profile.replace_table(original, 'new')
        self.assertEqual(updated, f'Before\n{profile.BEGIN}\n\nnew\n\n{profile.END}\nAfter\n')
        self.assertEqual(profile.replace_table(updated, 'new'), updated)
        with self.assertRaises(ValueError):
            profile.replace_table('No markers', 'new')

    def test_unavailable_release(self):
        def fetch(path, *, missing_ok=False):
            return None if missing_ok else fake_api(path)
        self.assertEqual(profile.build_table(fetch).count('No full release'), 6)

    def test_untrusted_tag(self):
        def fetch(path, *, missing_ok=False):
            if missing_ok:
                return {'tag_name': 'v1|[test]<x>', 'draft': False, 'prerelease': False}
            return fake_api(path)
        table = profile.build_table(fetch)
        self.assertIn('v1%7C%5Btest%5D%3Cx%3E', table)
        self.assertNotIn('v1|[test]<x>', table)

    def test_failure_preserves_readme(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'README.md'
            original = f'Before\n{profile.BEGIN}\nold\n{profile.END}\nAfter\n'
            path.write_text(original, encoding='utf-8')
            with patch.object(profile, 'ROOT', Path(directory)), patch.object(profile, 'build_table', side_effect=ValueError('simulated failure')):
                self.assertEqual(profile.main(), 1)
            self.assertEqual(path.read_text(encoding='utf-8'), original)


if __name__ == '__main__':
    unittest.main()
