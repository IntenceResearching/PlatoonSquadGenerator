"""The v115 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally115_experiment as package


class V115ArchiveTests(unittest.TestCase):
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
            self.assertIn(b'platoon_squad_generator_115', metadata)
            self.assertIn(b'version = 115', metadata)
            self.assertIn(b'[PSG_PERF]', metadata)
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            # v115: the repeat state is recorded from a UI observation that can
            # never overwrite a hook transition, and the unreadable case (nil)
            # still refuses to issue.
            self.assertIn(b'PSGRepeatObserved', runtime)
            self.assertIn(b"function Methods:ObserveRepeat(g,data)", runtime)
            self.assertIn(b"return f.PSGRepeatObserved,'ui_observed'", runtime)
            self.assertNotIn(b'PSGRepeatObserved=false', runtime)
            self.assertIn(b'sample.repeatQueue=repeatQueue', ui)
            self.assertIn(b'u:IsRepeatQueue()', ui)
            # v115: protective latches are re-checked, never timed-clearable.
            self.assertIn(b"function Methods:MarkProtectiveLatch(g,cause)", runtime)
            self.assertIn(b"function Methods:RecheckProtectiveLatch(g)", runtime)
            self.assertIn(b'production_latch_cleared', runtime)
            self.assertIn(b'PROTECTIVE_LATCH_SETTLE_TICKS = 100', runtime)
            # v115: a rotated patrol queue is not a foreign order.
            self.assertIn(b"return nil,'patrol_rotated'", runtime)
            self.assertIn(b"assemblyLog(g,'dispatch_rotated'", runtime)
            self.assertIn(b'function foreignDetail', runtime)
            self.assertIn(b"return ' unit='..id..' first='..first", runtime)
            # v115: hold() keeps the blocked latch visible in status.
            self.assertIn(b'p.status=p.blocked or cause', runtime)
            # v115: the three previously raw status keys are localized.
            loc = archive.read('PlatoonSquadGenerator/lua/localization.lua')
            for key in (b'prod_influence_recovering', b'prod_issued_no_handle', b'prod_pause_unknown'):
                self.assertIn(key, loc)
            # Earlier fixes must survive in the composed archive.
            self.assertIn(b'PSGChainDiagnostics108', ui)
            self.assertIn(b"OrderHintClock('GetSystemTimeSeconds')", ui)
            self.assertIn(b'psgOrderHintPending', ui)
            self.assertIn(b'function M.ApiTypes()', archive.read('PlatoonSquadGenerator/lua/perf.lua'))
            self.assertIn(b'influenceMode', runtime)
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
