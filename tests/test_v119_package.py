"""The v119 ZIP must contain the reviewed baseline+overlay, never a silent v82 build."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally119_experiment as package


class V119ArchiveTests(unittest.TestCase):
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
            self.assertIn(b'platoon_squad_generator_119', metadata)
            self.assertIn(b'version = 119', metadata)
            self.assertIn(b'[PSG_PERF]', metadata)
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            # v119: sign-safe ring slot distance and the phase-3 reuse.
            self.assertIn(b'local function slotClear(cand,minDist,occupied)', runtime)
            self.assertIn(b'occupiedFlights', runtime)
            self.assertIn(b"if d<0 then d=d+8 end", runtime)
            self.assertIn(b"slots='..occList", runtime)
            self.assertIn(b"slot='..tostring(slot)..' phase='..tostring(slotPhase)", runtime)
            # v118: parallel approach flights with separated ring slots.
            self.assertIn(b'APPROACH_MAX_FLIGHTS=2', runtime)
            self.assertIn(b'flightCount>=TUNING.APPROACH_MAX_FLIGHTS', runtime)
            self.assertIn(b"reason=ring_center_busy", runtime)
            self.assertIn(b"reason=ring_slots_busy", runtime)
            self.assertIn(b"flights='..tostring(flightCount)", runtime)
            # v117 dense-base query split must survive in the composed archive.
            self.assertIn(b"if not ok then return nil,'query_rect' end", runtime)
            self.assertIn(b"return nil,'query_keys'", runtime)
            self.assertIn(b"return nil,'query_category'", runtime)
            self.assertIn(b"return nil,'height_unknown'", runtime)
            self.assertIn(b"return nil,'select_too_many'", runtime)
            self.assertIn(b"return nil,'select_invalid'", runtime)
            self.assertIn(b"if count>4096 then return nil,'too_many' end", runtime)
            self.assertIn(b'halfX+26', runtime)
            self.assertIn(b"select_too_many='dispatch_wait_crowded'", runtime)
            # v116/v115/v114 fixes must survive in the composed archive.
            self.assertIn(b'event=production_handleless_reconciled', runtime)
            self.assertIn(b'handlelessPending={}', runtime)
            self.assertIn(b'PSGRepeatObserved', runtime)
            self.assertIn(b"function Methods:MarkProtectiveLatch(g,cause)", runtime)
            self.assertIn(b"return nil,'patrol_rotated'", runtime)
            self.assertIn(b"OrderHintClock('GetSystemTimeSeconds')", ui)
            self.assertIn(b'psgOrderHintPending', ui)
            self.assertIn(b'function M.ApiTypes()', archive.read('PlatoonSquadGenerator/lua/perf.lua'))
            loc = archive.read('PlatoonSquadGenerator/lua/localization.lua')
            for key in (b'dispatch_wait_unknown', b'dispatch_wait_crowded',
                        b'prod_issued_no_handle'):
                self.assertIn(key, loc)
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
