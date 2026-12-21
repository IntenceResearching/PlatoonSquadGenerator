"""The v124 ZIP must contain the reviewed baseline+overlay, never a silent v82 build.

Structure follows test_v123_package.py: compose from the packager itself,
compare byte for byte, and pin the v124 fail-safe staging markers (live
retry gate, empty-queue timeout, shore acceptance) plus the v123
rally-unreachable/bind-recount markers and every v114-v122 milestone that
must survive in the composed archive.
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
import package_rally124_experiment as package


class V124ArchiveTests(unittest.TestCase):
    def setUp(self):
        baseline = os.environ.get('PSG_TEST_V82_SOURCE_ROOT')
        if baseline:
            for name, value in (('SOURCE_ROOT', Path(baseline)), ('VERSION', 82),
                                ('UID', 'platoon_squad_generator_82')):
                p = patch.object(package, name, value)
                p.start(); self.addCleanup(p.stop)

    def test_exact_composition(self):
        # Thirteen overlay files (v122's set, runtime changed) feed the
        # twenty-three entry manifest.
        self.assertEqual(len(package.OVERLAY_FILES), 13)
        sources = package.compose(package.SOURCE_ROOT / package.MOD_FOLDER, package.OVERLAY,
                                  package.FILES, package.OVERLAY_FILES, package.ADDITIVE)
        with ZipFile(package.ARCHIVE) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(package.FILES))
            self.assertIsNone(archive.testzip())
            for name, source, _ in sources:
                self.assertEqual(archive.read(f'{package.MOD_FOLDER}/{name}'), source.read_bytes(), name)
            metadata = archive.read('PlatoonSquadGenerator/mod_info.lua')
            self.assertIn(b'platoon_squad_generator_124', metadata)
            self.assertIn(b'version = 124', metadata)
            # Owner's mod_info standard (2026-12-21): brief expected
            # functionality, credits, AI disclosure, authorship and license
            # (the v82 baseline wording). No feature list in the name, no
            # 'experimental' stage label -- the version shows the stage.
            self.assertIn(b'name = "Platoon Squad Generator v124"', metadata)
            self.assertNotIn(b'v124 (', metadata)
            self.assertNotIn(b'experimental', metadata.lower())
            self.assertIn(b'collects newly built units', metadata)
            self.assertIn(b'License: MIT', metadata)
            self.assertIn(b'Attribution: original mod author MacJoystick', metadata)
            self.assertIn(b'AI disclosure', metadata)

            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua')
            # v124: the retry gate compares the PLANNED centre, not the
            # ring-slot target (game_28302584: approach_retry=0 in the whole
            # log because distance(slot,rally)<1 can never hold with spread>=6).
            self.assertIn(b'distance(stage.center or stage.target,effectiveRally(g))<1', runtime)
            self.assertIn(b'center=center,shore=shore,delta=delta', runtime)
            self.assertIn(b'stage.progressAt=tick; stage.progressPos=position(u)', runtime)
            # v124: empty-queue stragglers are bounded by the same timeout.
            self.assertIn(b"stalled='..tostring(tick-stage.progressAt)..' queue=empty'", runtime)
            self.assertIn(b"retries='..tostring(e.stageRetries)..' queue_ours=true", runtime)
            # v124: the owner's shore acceptance (landscape transition scan).
            self.assertIn(b'local function landscapeIsWater(p)', runtime)
            self.assertIn(b'local function shoreAnchorFor(target,center,arrivalRadius)', runtime)
            self.assertIn(b'shore=shoreAnchorFor(target,center,radius+3)', runtime)
            self.assertIn(b"' shore='..tostring(viaShore)", runtime)
            # v123: pathProbe names the culprit and escalates after
            # PATH_UNREACHABLE_LIMIT consecutive failures (game_28301389 g3:
            # 625 silent path_unreachable waits, 46 tanks AFK).
            self.assertIn(b'PATH_UNREACHABLE_LIMIT=10', runtime)
            self.assertIn(b'g.pathUnreachable', runtime)
            self.assertIn(b'rally_unreachable', runtime)
            self.assertIn(b"fails='..tostring(count)", runtime)
            # The wait event now carries the culprit unit and coordinates.
            self.assertIn(b"detail=detail..' unit='..tostring(pu.id)", runtime)
            # v123: bind-time recount adopts already-produced units at the
            # factory (game_28301389 g1 stuck at 13/15).
            self.assertIn(b'function Methods:AdoptPresentUnits(g, f)', runtime)
            self.assertIn(b'self:AdoptPresentUnits(g, f)', runtime)
            self.assertIn(b'bind_adopted', runtime)
            self.assertIn(b'BIND_ADOPT_RADIUS=20', runtime)
            # v122 markers must survive in the composed archive.
            self.assertIn(b'STAGE_TIMEOUT=300', runtime)
            self.assertNotIn(b'STAGE_TIMEOUT=600', runtime)
            self.assertIn(b"stalled='..tostring(tick-stage.progressAt)", runtime)
            # The retry bound and the hard timeout are deliberately intact.
            self.assertIn(b'STAGE_RETRY_LIMIT=4', runtime)
            self.assertIn(b'STAGE_HARD_TIMEOUT=6000', runtime)

            # v121 markers must survive in the composed archive.
            diag = archive.read('PlatoonSquadGenerator/lua/route_diagnostics.lua')
            self.assertIn(b'local captureWarnTick', diag)
            self.assertIn(b'failCheck', diag)
            self.assertIn(b'capture_invalid check=', diag)
            self.assertIn(b'dense_overflow', diag)
            self.assertIn(b"failCheck=malformedRoute>0 and 'route_entry'", diag)
            self.assertNotIn(b"entries>32 or type(k)~='number'", diag)
            self.assertIn(b'function Methods:PlantExitRoute(g,e,u)', runtime)
            self.assertIn(b'event=baseline_route', runtime)
            self.assertIn(b'event=exit_route_kept', runtime)
            self.assertIn(b'g.exitRouteKey==rallyKey(g)', runtime)
            self.assertIn(b'g.exitRoute=nil; g.exitRouteTick=nil; g.exitRouteKey=nil', runtime)

            # v120 audit fixes must survive in the composed archive.
            callbacks = archive.read('PlatoonSquadGenerator/hook/lua/SimCallbacks.lua')
            self.assertIn(
                b"D.Pcall(function() return import(location .. '/lua/probe.lua') end)",
                callbacks)
            self.assertIn(b'import_err=', callbacks)
            self.assertIn(b'probe_import_failed', callbacks)
            ui = archive.read('PlatoonSquadGenerator/lua/ui.lua')
            guard = (b'if not f or not f.normal '
                     b'or not callable(button.SetNewTextures) then return end')
            claim = b'button.psgLit=lit'
            self.assertIn(guard, ui)
            self.assertIn(claim, ui)
            self.assertLess(ui.index(guard), ui.index(claim))
            self.assertIn(b"OrderHintClock('GetSystemTimeSeconds')", ui)
            self.assertIn(b'psgOrderHintPending', ui)
            counters = archive.read('PlatoonSquadGenerator/lua/factory_counters.lua')
            self.assertIn(b'e.retryIn=(e.retryIn or 30)-1', counters)
            self.assertIn(b'e.failed=true; e.retryIn=30;', counters)
            markers = archive.read('PlatoonSquadGenerator/lua/map_markers.lua')
            self.assertIn(b'label.psgRetry=(label.psgRetry or 30)-1', markers)
            self.assertIn(b'label.psgFailed=true; label.psgRetry=30;', markers)
            unit = archive.read('PlatoonSquadGenerator/hook/lua/sim/Unit.lua')
            self.assertIn(b'local function clearUpgradeTarget(self,built)', unit)
            self.assertIn(b'rawequal(self.PSGNativeUpgradeTarget,built)', unit)
            self.assertIn(b'Unit.OnStopBuild=function(self,built)', unit)
            self.assertIn(b'Unit.OnFailedToBuild=function(self,built)', unit)
            self.assertIn(b"self.PSGNativeUpgradeTarget=order=='Upgrade' and built or nil", unit)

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
