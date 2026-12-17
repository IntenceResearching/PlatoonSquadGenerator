"""The archive comparison must judge contents, not compressed bytes."""
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import compare_archives


def write(path, files, compression=ZIP_DEFLATED):
    with ZipFile(path, 'w', compression=compression) as archive:
        for name, data in files.items():
            archive.writestr(name, data)


class CompareArchivesTests(unittest.TestCase):
    def test_same_contents_at_different_compression_match(self):
        files = {'PlatoonSquadGenerator/mod_info.lua': b'version = 88\n',
                 'PlatoonSquadGenerator/lua/runtime.lua': b'return {}\n'}
        with tempfile.TemporaryDirectory() as directory:
            committed = Path(directory) / 'committed.zip'
            rebuilt = Path(directory) / 'rebuilt.zip'
            write(committed, files, ZIP_STORED)
            write(rebuilt, files, ZIP_DEFLATED)
            self.assertNotEqual(committed.read_bytes(), rebuilt.read_bytes())
            self.assertEqual(compare_archives.differences(
                compare_archives.contents(committed), compare_archives.contents(rebuilt)), [])
            self.assertEqual(compare_archives.main(['compare', str(committed), str(rebuilt)]), 0)

    def test_changed_missing_and_extra_files_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            committed = Path(directory) / 'committed.zip'
            rebuilt = Path(directory) / 'rebuilt.zip'
            write(committed, {'a.lua': b'old\n', 'gone.lua': b'x\n'})
            write(rebuilt, {'a.lua': b'new\n', 'new.lua': b'y\n'})
            problems = compare_archives.differences(
                compare_archives.contents(committed), compare_archives.contents(rebuilt))
            self.assertEqual(problems, ['only in committed archive: gone.lua',
                                        'only in rebuilt archive: new.lua',
                                        'different contents: a.lua'])
            self.assertEqual(compare_archives.main(['compare', str(committed), str(rebuilt)]), 1)


if __name__ == '__main__':
    unittest.main()
