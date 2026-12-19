"""The v106 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally106_experiment as package
from check_v84_overlay import composition, EXPECTED_OVERLAY

OVERLAY_FILES = EXPECTED_OVERLAY | {'hook/lua/SimCallbacks.lua', 'lua/service.lua', 'lua/chain_diagnostics.lua'}


class V106ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition(self):
        sources = composition(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                              package.FILES, OVERLAY_FILES,
                              additive_overlay={'lua/chain_diagnostics.lua'})
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
            self.assertIn(b'platoon_squad_generator_106', metadata)
            self.assertIn(b'version = 106', metadata)
            self.assertIn(b'order-hint installation recovery', metadata)
            self.assertIn(b'army-wide Influence', metadata)
            self.assertIn(b'readable deficit over a preserved manual queue', metadata)
            self.assertIn(b'influenceMode', archive.read('PlatoonSquadGenerator/lua/runtime.lua'))
            self.assertIn(b'order_hint', archive.read('PlatoonSquadGenerator/hook/lua/SimCallbacks.lua'))
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            self.assertIn(b'psgOrderHintPending', ui)
            self.assertIn(b'PSGChainDiagnostics106', ui)
            self.assertNotIn(b'PSGChainDiagnostics105', ui)
            self.assertIn(b'unpackValues', archive.read('PlatoonSquadGenerator/lua/chain_diagnostics.lua'))

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'keep.zip'
            path.write_bytes(b'original')
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
