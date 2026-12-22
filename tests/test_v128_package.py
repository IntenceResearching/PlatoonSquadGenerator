"""The v128 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally128_experiment as package


class V128ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition(self):
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
            self.assertIn(b'uid = "platoon_squad_generator_128"', metadata)
            self.assertIn(b'version = 128', metadata)
            self.assertIn(b'name = "Platoon Squad Generator v128"', metadata)
            self.assertNotIn(b'experimental', metadata.lower())
            for text in (b'License: MIT', b'Attribution: original mod author MacJoystick', b'AI disclosure'):
                self.assertIn(text, metadata)
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            for marker in (b"assemblyLog(g,'grid_layout'", b"assemblyLog(g,'carrier_deploy'",
                           b"assemblyLog(g,'production_settled'", b'event=object_skipped',
                           b"assemblyLog(g,'landed_aside'"):
                self.assertIn(marker, runtime)
            # The replaced placement must not come back next to the new one.
            for gone in (b'APPROACH_MAX_FLIGHTS', b'resolveAssemblyRally', b'stagingRadius', b'rallyClaims'):
                self.assertNotIn(gone, runtime)

    def test_archive_is_not_rebuilt_silently(self):
        with self.assertRaises(FileExistsError):
            package.build()


if __name__ == '__main__':
    unittest.main()
