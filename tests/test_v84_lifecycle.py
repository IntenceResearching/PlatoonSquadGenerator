"""Run existing Guard, upgrade and production mock invariants against v84.

The mock cannot verify engine event ordering, native queue ownership or multiplayer.
"""
from pathlib import Path
import test_manager_guards as guard_tests
import test_manager_production as production_tests
import test_playtest_runtime as fixture


def setup_v84(self):
    fixture.PlaytestRuntimeTests.setUp(self)
    source = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'
    self.lua.globals().Runtime = self.lua.execute(source.read_text(encoding='utf-8'))
    self.lua.execute("rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]")


class V84GuardLifecycleTests(guard_tests.ManagerGuardTests):
    setUp = setup_v84


class V84ProductionLifecycleTests(production_tests.ManagerProductionTests):
    setUp = setup_v84
