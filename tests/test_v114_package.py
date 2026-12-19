"""The v114 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally114_experiment as package


class V114ArchiveTests(unittest.TestCase):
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
            self.assertIn(b'platoon_squad_generator_114', metadata)
            self.assertIn(b'version = 114', metadata)
            self.assertIn(b'[PSG_PERF]', metadata)
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            # v114: the order-hint throttle reads a numeric clock, not the
            # formatted GetGameTime() string that left it dead in the field.
            self.assertIn(b"OrderHintClock('GetSystemTimeSeconds')", ui)
            self.assertIn(b'order_hint_wrapper status=invoked', ui)
            self.assertNotIn(b"okClock,value=D.Pcall(function() return GetGameTime() end)", ui)
            # v114: the icon button guards its texture path like S.SetIcon.
            self.assertIn(b"textures/' .. texture .. '.dds'", ui)
            self.assertIn(b"callable(image.SetTexture)", ui)
            perf = archive.read('PlatoonSquadGenerator/lua/perf.lua')
            self.assertIn(b'function M.ApiTypes()', perf)
            self.assertIn(b'GetSystemTimeSecondsOnlyForProfileUse', perf)
            self.assertIn(b'clockName', perf)
            self.assertIn(b"',source='", perf)
            # Earlier fixes must survive in the composed archive.
            self.assertIn(b'PSGChainDiagnostics108', ui)
            self.assertIn(b'psgOrderHintPending', ui)
            self.assertIn(b'not callable(pending.previous)', ui)
            self.assertIn(b'influenceMode', archive.read('PlatoonSquadGenerator/lua/runtime.lua'))
            service = archive.read('PlatoonSquadGenerator/lua/service.lua')
            self.assertIn(b'sim_init status=ok', service)

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'keep.zip'
            path.write_bytes(b'original')
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
