"""Everything checked on v136, run again on the v137 code.

v137 changes only the aircraft auto-attack path (runtime.lua, ui.lua) and the
module names it looks up, so every v127..v136 decision must stay the same.
"""
import contextlib
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v136_idle_search as idle
import test_v136_map as map136
import test_v136_regression as regression
import test_v136_route_visibility as route
import test_v136_tiers as tiers

ROOT = Path(__file__).resolve().parents[1]
MOD137 = ROOT / 'experiments/rally-137/PlatoonSquadGenerator'
PATCHED = (regression, map136, route, tiers, idle)


class OnV137(unittest.TestSuite):
    """Keep every module's own v136 pin pointing at the v137 copy while it runs."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            for module in PATCHED:
                stack.enter_context(patch.object(module, 'MOD136', MOD137))
            return super().run(result, debug)


class CompositionOnV137(tiers.CompositionTests):
    """composition.lua is the same file; only the injected global carries the version.

    v137 publishes `PSGComposition137`, the v136 test harness reads
    `PSGComposition136`. The alias is set after the runtime has loaded the
    module, so these tests still exercise the shipped composition code.
    """

    def setUp(self):
        super().setUp()
        self.runlua('PSGComposition136=PSGComposition137; assert(type(PSGComposition136)=="table")')


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    suite.addTests(regression.load_tests(loader, tests, pattern))
    for module in (map136, route, tiers, idle):
        for name in sorted(vars(module)):
            case = getattr(module, name)
            if not (isinstance(case, type) and issubclass(case, unittest.TestCase) and case.__module__ == module.__name__):
                continue
            if case is tiers.CompositionTests:
                suite.addTests(loader.loadTestsFromTestCase(CompositionOnV137))
                continue
            suite.addTests(loader.loadTestsFromTestCase(case))
    return OnV137(suite)


if __name__ == '__main__':
    unittest.main()
