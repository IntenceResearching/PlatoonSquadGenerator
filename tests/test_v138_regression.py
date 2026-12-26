"""Everything checked on v136, run again on the v138 code with Control OFF.

v138 is a copy of v136 with the Control switch added (runtime.lua, service.lua,
ui.lua, localization.lua). v137 auto-attack work is deliberately not part of it.

Two adaptations, both explicit:

* The v127..v136 sets were written for the pre-Control rules, where any foreign
  order released the unit. On v138 that is exactly what Control OFF does, so
  every such case runs with the switch off (`CONTROL_OFF` below). The ON path --
  take the unit back from any situation -- has its own set,
  `tests/test_v138_control.py`.
* `composition.lua` is unchanged, but the runtime publishes and reads the
  versioned global `PSGComposition138`, while the v136 harness reads
  `PSGComposition136`. The alias is installed after the module has loaded, so the
  shipped composition code is still the one under test.

`tests/test_v137_auto_attack.py` is not re-run: it exercises `AutoAttackCandidate`
and `RememberOrderHint`, which v138 does not contain, and its release expectations
belong to the v137 rules.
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
import test_v137_route_source as source

ROOT = Path(__file__).resolve().parents[1]
MOD138 = ROOT / 'experiments/rally-138/PlatoonSquadGenerator'
PATCHED = (regression, tiers, source)

CONTROL_OFF = '''
  -- v138: these sets check the v136 rules, which Control OFF preserves.
  if rt and rt.SetControl then rt:SetControl(false) end
  if type(Runtime)=='table' and Runtime.New then
    local psgNewRuntime=Runtime.New
    function Runtime.New(...)
      local made=psgNewRuntime(...)
      if made and made.SetControl then made:SetControl(false) end
      return made
    end
  end
'''


class OnV138(unittest.TestSuite):
    """Keep every module's own version pin pointing at the v138 copy while it runs."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            for module in PATCHED:
                for name in ('MOD136', 'MOD137'):
                    if hasattr(module, name):
                        stack.enter_context(patch.object(module, name, MOD138))
            return super().run(result, debug)


def off_mode(case):
    """A subclass of `case` that switches Control off right after the fixture boots."""

    def setUp(self, _case=case):
        _case.setUp(self)
        # Some sets (service payload, UI) have no runtime of their own.
        if getattr(self, 'lua', None) is not None:
            self.lua.execute(CONTROL_OFF)

    return type(f'V138Off{case.__name__}', (case,), {'__module__': __name__, 'setUp': setUp})


class InOffMode(unittest.TestSuite):
    """Every case in this suite runs with the Control switch off."""

    def __init__(self, tests):
        super().__init__([off_mode(type(test))(test._testMethodName) for test in unittest.TestSuite(tests)])


class CompositionOnV138(tiers.CompositionTests):
    """composition.lua is the same file; only the injected global carries the version."""

    def setUp(self):
        super().setUp()
        self.runlua('PSGComposition136=PSGComposition138; assert(type(PSGComposition136)=="table")')


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    suite.addTests(InOffMode(regression.load_tests(loader, tests, pattern)))
    for module in (regression, map136, route, tiers, idle, source):
        for name in sorted(vars(module)):
            case = getattr(module, name)
            if not (isinstance(case, type) and issubclass(case, unittest.TestCase)
                    and case.__module__ == module.__name__):
                continue
            if case is tiers.CompositionTests:
                suite.addTests(loader.loadTestsFromTestCase(CompositionOnV138))
                continue
            suite.addTests(loader.loadTestsFromTestCase(case))
    return OnV138(suite)


if __name__ == '__main__':
    unittest.main()
