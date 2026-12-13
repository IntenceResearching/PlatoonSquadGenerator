"""Repository organization and bounded release retention, not gameplay tests."""
from pathlib import Path
import importlib.util
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('layout', ROOT / 'tools/check_repository_layout.py')
layout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layout)


class RepositoryLayoutTests(unittest.TestCase):
    def test_repository_layout(self):
        layout.main()

    def test_retention_is_numeric_and_keeps_ten_latest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for version in range(95, 107):
                (path / f'PlatoonSquadGenerator-{version:02d}.zip').write_bytes(b'fixture')
            other = path / 'not-a-release.zip'
            other.write_bytes(b'keep')
            nested = path / 'nested'
            nested.mkdir()
            (nested / 'PlatoonSquadGenerator-01.zip').write_bytes(b'keep')
            self.assertEqual(layout.prune_releases(path),
                             ['PlatoonSquadGenerator-96.zip', 'PlatoonSquadGenerator-95.zip'])
            self.assertEqual([v for v, _ in layout.releases(path)], list(range(106, 96, -1)))
            self.assertTrue(other.exists())
            self.assertTrue((nested / 'PlatoonSquadGenerator-01.zip').exists())
            self.assertEqual(layout.prune_releases(path), [])

    def test_invalid_keep_never_deletes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            archive = path / 'PlatoonSquadGenerator-01.zip'
            archive.touch()
            with self.assertRaises(ValueError):
                layout.prune_releases(path, 0)
            self.assertTrue(archive.exists())

    def test_no_gameplay_changes_from_relocation(self):
        # Permanent install folder is independent of repository source path.
        import zipfile
        archives=layout.releases(ROOT / 'releases')
        self.assertTrue(archives)
        with zipfile.ZipFile(archives[0][1]) as archive:
            self.assertTrue(all(n.startswith('PlatoonSquadGenerator/') for n in archive.namelist()))


if __name__ == '__main__':
    unittest.main()
