"""Experimental v85 packaging and parity with tested diagnostic sources."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally85_experiment as package


class V85ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)),
                                ('VERSION', 82), ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition_and_diagnostic_runtime(self):
        from check_v84_overlay import composition
        sources = composition(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY, package.FILES)
        with ZipFile(package.ARCHIVE) as z:
            self.assertEqual(sorted(z.namelist()), sorted(package.FILES))
            self.assertIsNone(z.testzip())
            for name, source, _ in sources:
                self.assertEqual(z.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)
            self.assertIn(b'platoon_squad_generator_85', z.read('PlatoonSquadGenerator/mod_info.lua'))
            self.assertIn(b'PSG_ROOT_DIAG', z.read('PlatoonSquadGenerator/lua/runtime.lua'))
        tested = ROOT / 'experiments/rally-84/PlatoonSquadGenerator/lua'
        for file in ('runtime.lua', 'ui.lua', 'localization.lua'):
            self.assertEqual((package.OVERLAY / 'lua' / file).read_bytes(), (tested / file).read_bytes(), file)

    def test_refuses_existing_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'keep.zip'
            path.write_bytes(b'original')
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__': unittest.main()
