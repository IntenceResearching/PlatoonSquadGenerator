"""The v120 ZIP must contain the reviewed baseline+overlay, never a silent v82 build.

Structure follows test_v119_package.py: compose from the packager itself,
compare byte for byte, and pin the v120 audit-hardening markers plus every
v114-v119 milestone that must survive in the composed archive.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally120_experiment as package


class V120ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition(self):
        # Twelve overlay files (v119's nine plus factory_counters, map_markers
        # and the Unit.lua hook) feed the twenty-three entry manifest.
        self.assertEqual(len(package.OVERLAY_FILES), 12)
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
            self.assertIn(b'platoon_squad_generator_120', metadata)
            self.assertIn(b'version = 120', metadata)
            self.assertIn(b'[PSG_PERF]', metadata)

            # v120 audit fix 1: the optional probe import is individually
            # pcall guarded and reports import_err= instead of being able to
            # abort registration of the main callback.
            callbacks = archive.read('PlatoonSquadGenerator/hook/lua/SimCallbacks.lua')
            self.assertIn(
                b"D.Pcall(function() return import(location .. '/lua/probe.lua') end)",
                callbacks)
            self.assertIn(b'import_err=', callbacks)
            self.assertIn(b'probe_import_failed', callbacks)

            # v120 audit fix 2: SetLit records the state only after the faces
            # can be applied -- the guard precedes the claim.
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            guard = (b'if not f or not f.normal '
                     b'or not callable(button.SetNewTextures) then return end')
            claim = b'button.psgLit=lit'
            self.assertIn(guard, ui)
            self.assertIn(claim, ui)
            self.assertLess(ui.index(guard), ui.index(claim))
            # v114 clock + v115 order-hint state must survive in ui.lua.
            self.assertIn(b"OrderHintClock('GetSystemTimeSeconds')", ui)
            self.assertIn(b'psgOrderHintPending', ui)

            # v120 audit fixes 3: failed counters/markers retry after ~1 s.
            counters = archive.read('PlatoonSquadGenerator/lua/factory_counters.lua')
            self.assertIn(b'e.retryIn=(e.retryIn or 30)-1', counters)
            self.assertIn(b'e.failed=true; e.retryIn=30;', counters)
            markers = archive.read('PlatoonSquadGenerator/lua/map_markers.lua')
            self.assertIn(b'label.psgRetry=(label.psgRetry or 30)-1', markers)
            self.assertIn(b'label.psgFailed=true; label.psgRetry=30;', markers)

            # v120 audit fix 4: the native upgrade target is cleared by
            # OnStopBuild/OnFailedToBuild for the matching target only.
            unit = archive.read('PlatoonSquadGenerator/hook/lua/sim/Unit.lua')
            self.assertIn(b'local function clearUpgradeTarget(self,built)', unit)
            self.assertIn(b'rawequal(self.PSGNativeUpgradeTarget,built)', unit)
            self.assertIn(b'Unit.OnStopBuild=function(self,built)', unit)
            self.assertIn(b'Unit.OnFailedToBuild=function(self,built)', unit)
            self.assertIn(b"self.PSGNativeUpgradeTarget=order=='Upgrade' and built or nil", unit)

            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            # v119: sign-safe ring slot distance and the phase-3 reuse.
            self.assertIn(b'local function slotClear(cand,minDist,occupied)', runtime)
            self.assertIn(b'occupiedFlights', runtime)
            self.assertIn(b'if d<0 then d=d+8 end', runtime)
            self.assertIn(b"slots='..occList", runtime)
            self.assertIn(b"slot='..tostring(slot)..' phase='..tostring(slotPhase)", runtime)
            # v118: parallel approach flights with separated ring slots.
            self.assertIn(b'APPROACH_MAX_FLIGHTS=2', runtime)
            self.assertIn(b'flightCount>=TUNING.APPROACH_MAX_FLIGHTS', runtime)
            self.assertIn(b'reason=ring_center_busy', runtime)
            self.assertIn(b'reason=ring_slots_busy', runtime)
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
            self.assertIn(b'function Methods:MarkProtectiveLatch(g,cause)', runtime)
            self.assertIn(b"return nil,'patrol_rotated'", runtime)
            self.assertIn(b'function M.ApiTypes()', archive.read('PlatoonSquadGenerator/lua/perf.lua'))
            loc = archive.read('PlatoonSquadGenerator/lua/localization.lua')
            for key in (b'dispatch_wait_unknown', b'dispatch_wait_crowded',
                        b'prod_issued_no_handle'):
                self.assertIn(key, loc)
            service = archive.read('PlatoonSquadGenerator/lua/service.lua')
            self.assertIn(b'sim_init status=ok', service)
            self.assertIn(b'PUBLISH_HEARTBEAT=30', service)
            self.assertIn(b'signatureOf', service)
            self.assertIn(b'Authorized', service)

    def test_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'keep.zip'
            path.write_bytes(b'original')
            with self.assertRaises(FileExistsError):
                package.build(path)
            self.assertEqual(path.read_bytes(), b'original')


if __name__ == '__main__':
    unittest.main()
