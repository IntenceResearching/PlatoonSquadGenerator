"""The v110 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally110_experiment as package


class V110ArchiveTests(unittest.TestCase):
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
            self.assertIn(b'platoon_squad_generator_110', metadata)
            self.assertIn(b'version = 110', metadata)
            self.assertIn(b'order-hint installation recovery', metadata)
            self.assertIn(b'army-wide Influence', metadata)
            self.assertIn(b'readable deficit over a preserved manual queue', metadata)
            self.assertIn(b'[PSG_PERF]', metadata)
            self.assertIn(b'influenceMode', archive.read('PlatoonSquadGenerator/lua/runtime.lua'))
            self.assertIn(b'order_hint', archive.read('PlatoonSquadGenerator/hook/lua/SimCallbacks.lua'))
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            self.assertIn(b'cfunction API fix', metadata)
            self.assertIn(b'reports native functions as cfunction', metadata)
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            self.assertIn(b'cfunction', ui)
            self.assertIn(b'function callable(', ui)
            self.assertIn(b'observe_skip', ui)
            perf = archive.read('PlatoonSquadGenerator/lua/perf.lua')
            self.assertIn(b'function M.ApiTypes()', perf)
            self.assertIn(b'function callable(', perf)
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            self.assertIn(b'event=observe_received', runtime)
            self.assertIn(b'not callable(getN)', runtime)
            self.assertIn(b"args.groupId=S.draftGroup", ui)
            self.assertIn(b'selection_ignored', ui)
            self.assertIn(b"not arrivingHasGroup and S.draftGroup", ui)
            self.assertIn(b'psgOrderHintPending', ui)
            self.assertIn(b'PSGChainDiagnostics108', ui)
            self.assertNotIn(b'PSGChainDiagnostics106', ui)
            self.assertIn(b'unpackValues', archive.read('PlatoonSquadGenerator/lua/chain_diagnostics.lua'))
            service = archive.read('PlatoonSquadGenerator/lua/service.lua')
            self.assertIn(b"Perf.Since", service)
            self.assertIn(b'publish_skip', service)
            self.assertIn(b'sim_init status=ok', service)
            self.assertIn(b'order_hint', service)
            perf = archive.read('PlatoonSquadGenerator/lua/perf.lua')
            self.assertIn(b'MAX_REPORTS', perf)
            self.assertIn(b'GetPerf', perf)
            self.assertIn(b'function GetPerf()', perf)

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'keep.zip'
            path.write_bytes(b'original')
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
