"""Isolated test-target probe for the v126 audit report.

Extracts the existing numbered v126 ZIP into a TemporaryDirectory and points
selected test modules at that full composition. It never builds or edits a ZIP,
source file, or test file. All execution still uses Lupa Lua 5.1 mocks.
Run from repository root: python docs/reports/verify-v126-targets.py
"""
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tools"))

import test_v123_lua50 as v123
import test_v124_lua50 as v124
import test_v125_lua50 as v125
import test_v126_queue_forensics as v126
import test_v97_handleless_issue as v97
import test_manager_production as manager_production
import test_v84_unknown_issue as v84_unknown
import test_v99_per_factory_rally as v99_per_factory
import test_v114_lua50 as v114_clock
import test_v115_lua50 as v115_runtime
import test_v116_lua50 as v116_runtime
import test_v117_lua50 as v117_dense_rally
import test_v118_lua50 as v118_approach
import test_v119_lua50 as v119_ring
import test_v120_lua50 as v120_ui_hook
import test_v121_lua50 as v121_route_capture
import test_v122_lua50 as v122_staging_timeout
import test_manual_order_safety as manual
import test_template_import as templates
import test_playtest_integration as ui_fixture
import test_playtest_runtime as runtime_fixture


class CapturingResult(unittest.TextTestResult):
    """Retain normal unittest accounting while reporting expected mismatches."""


def run_module(module, label):
    result = unittest.TextTestRunner(verbosity=0, resultclass=CapturingResult).run(
        unittest.defaultTestLoader.loadTestsFromModule(module)
    )
    print(f"{label}: run={result.testsRun} failures={len(result.failures)} "
          f"errors={len(result.errors)} skipped={len(result.skipped)}")
    for test, trace in result.failures + result.errors:
        last = trace.strip().splitlines()[-1] if trace.strip() else "unknown failure"
        print(f"  {test.id()}: {last}")
    return result


def run_one(test_case):
    result = unittest.TestResult()
    test_case.run(result)
    print(f"{test_case.id()}: run={result.testsRun} failures={len(result.failures)} "
          f"errors={len(result.errors)} skipped={len(result.skipped)}")
    for test, trace in result.failures + result.errors:
        last = trace.strip().splitlines()[-1] if trace.strip() else "unknown failure"
        print(f"  {test.id()}: {last}")
    return result


def main():
    archive = ROOT / "releases/PlatoonSquadGenerator-126.zip"
    with tempfile.TemporaryDirectory(prefix="psg-v126-target-audit-") as temp:
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(temp)
        full = Path(temp) / "PlatoonSquadGenerator"

        # The non-discrimination methods in each prior suite point to the
        # extracted release. Their explicit discrimination tests still load
        # their declared older overlays, by design.
        v123.MOD123 = full
        v124.MOD124 = full
        v125.MOD125 = full
        v126.MOD126 = full
        run_module(v123, "v123 tests (release-target override + historic controls)")
        run_module(v124, "v124 tests (release-target override + historic controls)")
        run_module(v125, "v125 tests (release-target override + historic controls)")
        run_module(v126, "v126 queue tests (full ZIP extraction)")

        runtime_fixture.MOD = full
        v97.RUNTIME = full / "lua/runtime.lua"
        v84_unknown.RUNTIME = full / "lua/runtime.lua"
        run_module(v97, "v97 handleless production tests (full ZIP runtime)")
        run_module(manager_production, "manager production tests (full ZIP runtime)")
        run_module(v84_unknown, "v84 unknown-result tests (full ZIP runtime; historical assumptions retained)")
        v99_per_factory.RUNTIME = full / "lua/runtime.lua"
        run_module(v99_per_factory, "v99 per-factory rally tests (full ZIP runtime; historical geometry)")
        v114_clock.MOD = full
        run_module(v114_clock, "v114 clock/UI tests (full ZIP paths; historical assertions)")
        v115_runtime.MOD = full
        v116_runtime.MOD = full
        v117_dense_rally.MOD = full
        v118_approach.MOD118 = full
        v119_ring.MOD119 = full
        v120_ui_hook.V120 = full
        v120_ui_hook.BASELINE = full
        v121_route_capture.MOD121 = full
        v122_staging_timeout.MOD122 = full
        runtime_fixture.MOD = full
        run_module(v115_runtime, "v115 runtime/localization tests (full ZIP paths; historical assertions)")
        run_module(v116_runtime, "v116 handleless tests (full ZIP runtime; historical fixture)")
        run_module(v117_dense_rally, "v117 dense-rally tests (full ZIP paths; v116 discriminator retained)")
        run_module(v118_approach, "v118 parallel-approach tests (full ZIP paths; historic discriminators retained)")
        run_module(v119_ring, "v119 ring-slot tests (full ZIP paths; historic discriminators retained)")
        run_module(v120_ui_hook, "v120 UI/hook tests (combined v82 base + overlay paths mapped to full ZIP)")
        run_module(v121_route_capture, "v121 route-capture tests (full ZIP paths)")
        run_module(v122_staging_timeout, "v122 staging-timeout tests (full ZIP paths; v121 discriminator retained)")

        runtime_path = full / "lua/runtime.lua"
        pristine = runtime_path.read_text(encoding="utf-8")
        case_name = "test_vanished_move_is_forensically_recorded"

        # False-positive probe: this should (incorrectly) still pass because
        # the test searches for an event-name substring.
        renamed = pristine.replace(
            "assemblyLog(g,'approach_queue_watch'",
            "assemblyLog(g,'disabled_approach_queue_watch'",
            1,
        )
        if renamed == pristine:
            raise AssertionError("queue-watch mutation anchor not found")
        try:
            runtime_path.write_text(renamed, encoding="utf-8")
            run_one(v126.QueueForensicsV126Tests(case_name))
        finally:
            runtime_path.write_text(pristine, encoding="utf-8")

        # Negative control: suppress the complete log emission while keeping
        # valid Lua syntax; the same scenario should now reject the mutation.
        old_block = """                    if not arrived then
                        assemblyLog(g,'approach_queue_watch','unit='..tostring(u:GetEntityId())
                            ..' attempt='..tostring(stage.attempt or 0)
                            ..' state='..qstate
                            ..' distance='..string.format('%.1f',math.sqrt(distance(pos,stage.target))))
                    end"""
        new_block = """                    if not arrived then
                        -- negative control: suppress queue-watch emission
                    end"""
        suppressed = pristine.replace(old_block, new_block, 1)
        if suppressed == pristine:
            raise AssertionError("queue-watch block mutation anchor not found")
        try:
            runtime_path.write_text(suppressed, encoding="utf-8")
            run_one(v126.QueueForensicsV126Tests(case_name))
        finally:
            runtime_path.write_text(pristine, encoding="utf-8")

        manual.MOD = full
        runtime_fixture.MOD = full
        run_module(manual, "manual-order tests (full ZIP extraction; v82 assumptions retained)")
        run_module(runtime_fixture, "shared playtest runtime tests (full ZIP extraction; legacy assertions)")

        templates.MOD = full
        ui_fixture.MOD = full
        runtime_fixture.MOD = full
        run_module(ui_fixture, "playtest integration/UI tests (full ZIP extraction; original assertions)")
        run_module(templates, "template/UI tests (full ZIP extraction; original assertions)")

        # Probe the broad assertion only in memory: allow route observation,
        # while still forbidding production/save actions during export.
        original_runlua = templates.TemplateEditorTests.runlua

        def narrowed_side_effect_assertion(self, script):
            needle = "and table.getn(sent)==0)"
            if "exported[1][1].id=='scout'" in script:
                if needle not in script:
                    raise AssertionError("expected template assertion anchor not found")
                script = script.replace(
                    needle,
                    "and not (function() for _,s in ipairs(sent) do "
                    "if s.Args.action=='plans_save' or s.Args.action=='production' "
                    "then return true end end return false end)())",
                    1,
                )
            return original_runlua(self, script)

        templates.TemplateEditorTests.runlua = narrowed_side_effect_assertion
        run_one(templates.TemplateEditorTests(
            "test_explicit_selection_export_not_current_editor_squad_and_shows_icon"
        ))


if __name__ == "__main__":
    main()
