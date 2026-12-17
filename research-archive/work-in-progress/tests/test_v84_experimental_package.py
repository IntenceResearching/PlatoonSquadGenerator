"""Archive safety and exact experimental composition, not gameplay validation."""
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally84_experiment as package


class ExperimentalArchiveTests(unittest.TestCase):
    def setUp(self):
        # The substitution harness preserves an independent v82 source tree;
        # mods/current in its temporary checkout may instead contain v84.
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)),
                                ('VERSION', 82), ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start()
                self.addCleanup(p.stop)

    def test_package_contents_and_existing_file_are_protected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.zip'
            package.build(path)
            before = path.read_bytes()
            with ZipFile(path) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(sorted(z.namelist()), sorted(package.FILES))
                self.assertIn(b'EXPERIMENTAL v84', z.read('PlatoonSquadGenerator/mod_info.lua'))
                self.assertEqual(z.read('PlatoonSquadGenerator/lua/runtime.lua'),
                                 (package.OVERLAY / 'lua/runtime.lua').read_bytes())
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), before)

    def test_preexisting_archive_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.zip'
            path.write_bytes(b'keep')
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), b'keep')


if __name__ == '__main__': unittest.main()
