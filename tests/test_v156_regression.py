"""Everything checked up to v155, run again on the v156 code.

v156 makes the formula of 11.5 decide: a squad is marked "for the experimental",
the merge takes the marked one first and the owner's order (anti-air by tier, then
the heavy count, then distance) otherwise. Everything the earlier sets pinned down
about groups, dispatch, trajectory and the experimental field must still hold; the
v154 merge set and the v155 picker set run here against the v156 copy of the model,
which is exactly where `Leads` changed from "the two nearest" to "the preferred
one, then the nearest to it".

The v138 and v140 sets run here too. The v141 runtime asks for
`PSGTrajectory141` and `PSGHeavy141`; the harnesses below do not install them, so
the runtime's test-path stubs answer instead -- which is itself worth running,
because it proves a harness bootstrap still works with the new modules absent.

Two adaptations, both explicit:

* The v127..v136 sets were written for the pre-Control rules, where any foreign
  order released the unit. On v140 that is exactly what Control OFF does, so
  every such case runs with the switch off (`CONTROL_OFF` below). The ON path --
  take the unit back from any situation -- has its own set,
  `tests/test_v138_control.py`, which runs here against the v140 copy together
  with the v138 hover set and the v138 idle-search set.
* `composition.lua` is unchanged, but the runtime publishes and reads the
  versioned global `PSGComposition50`, while the older harnesses read
  `PSGComposition136`..`145`. The alias is installed after the module has loaded, so
  the shipped composition code is still the one under test.

`tests/test_v137_auto_attack.py` is not re-run: it exercises `AutoAttackCandidate`
and `RememberOrderHint`, which v140 does not contain, and its release expectations
belong to the v137 rules.
"""
import contextlib
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v136_idle_search as idle
import test_v138_control as control138
import test_v138_idle_hold as idle138
import test_v138_text as text138
import test_v136_map as map136
import test_v136_regression as regression
import test_v136_route_visibility as route
import test_v136_tiers as tiers
import test_v137_route_source as source
import test_v143_trajectory_ui as trajectory143
import test_v144_trajectory_points as trajectory144
import test_v145_trajectory_drag as trajectory145
import test_v146_trajectory_route as trajectory146
import test_v147_trajectory_passability as trajectory147
import test_v148_trajectory_unfit as trajectory148
import test_v149_trajectory_water_only as trajectory149
import test_v150_experimental_registry as experimental150
import test_v151_experimental_zone as experimental151
import test_v152_experimental_wave as experimental152
import test_v153_experimental_field as experimental153
import test_v154_merge as merge154
import test_v155_pick as pick155

ROOT = Path(__file__).resolve().parents[1]
MOD156 = ROOT / 'experiments/rally-156/PlatoonSquadGenerator'
PATCHED = (regression, tiers, source, control138, text138, idle138, trajectory143, trajectory144, trajectory145, trajectory146, trajectory147, trajectory148, trajectory149, experimental150, experimental151, experimental152, experimental153, merge154, pick155)

CONTROL_OFF = '''
  -- v140: these sets check the v136 rules, which Control OFF preserves.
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


class OnV156(unittest.TestSuite):
    """Keep every module's own version pin pointing at the v140 copy while it runs."""

    def run(self, result, debug=False):
        # The hover set caches the dictionaries it read; on v144 it must read the
        # v141 copy, not whatever the v138 run left in the cache.
        text138._TEXTS.clear()
        with contextlib.ExitStack() as stack:
            for module in PATCHED:
                for name in ('MOD136','MOD137','MOD138','MOD140','MOD141','MOD142','MOD143','MOD144','MOD145','MOD146','MOD147','MOD148','MOD149','MOD150','MOD151','MOD152','MOD153','MOD154','MOD155','MOD'):
                    if hasattr(module, name):
                        stack.enter_context(patch.object(module, name, MOD156))
            return super().run(result, debug)


def off_mode(case):
    """A subclass of `case` that switches Control off right after the fixture boots."""

    def setUp(self, _case=case):
        _case.setUp(self)
        # Some sets (service payload, UI) have no runtime of their own.
        if getattr(self, 'lua', None) is not None:
            self.lua.execute(CONTROL_OFF)

    return type(f'V156Off{case.__name__}', (case,), {'__module__': __name__, 'setUp': setUp})


class InOffMode(unittest.TestSuite):
    """Every case in this suite runs with the Control switch off."""

    def __init__(self, tests):
        super().__init__([off_mode(type(test))(test._testMethodName) for test in unittest.TestSuite(tests)])


class CompositionOnV156(tiers.CompositionTests):
    """composition.lua is the same file; only the injected global carries the version."""

    def setUp(self):
        super().setUp()
        # The composition file is unchanged; only the version in the global moved.
        # Whichever name the harness itself filled (it loads composition.lua from
        # the v141 folder), point every older name at it -- and never clobber it
        # with a nil when the global under the newest name is not the one loaded.
        self.runlua('local c=PSGComposition136 or PSGComposition137 or PSGComposition138'
                    ' or PSGComposition140 or PSGComposition141 or PSGComposition142'
                    ' or PSGComposition143 or PSGComposition144 or PSGComposition145'
                    ' or PSGComposition146 or PSGComposition147 or PSGComposition148'
                    ' or PSGComposition149 or PSGComposition150 or PSGComposition151'
                    ' or PSGComposition152 or PSGComposition153 or PSGComposition154 or PSGComposition155 or PSGComposition156;assert(type(c)=="table");'
                    ' PSGComposition136=c;PSGComposition137=c;PSGComposition138=c;PSGComposition140=c;'
                    ' PSGComposition141=c;PSGComposition142=c;PSGComposition143=c;PSGComposition144=c;'
                    ' PSGComposition145=c;PSGComposition146=c;PSGComposition147=c;PSGComposition148=c;'
                    ' PSGComposition149=c;PSGComposition150=c;PSGComposition151=c;PSGComposition152=c;'
                    ' PSGComposition153=c;PSGComposition154=c;PSGComposition155=c;PSGComposition156=c')


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    suite.addTests(InOffMode(regression.load_tests(loader, tests, pattern)))
    for module in (regression, map136, route, tiers, idle, source,
                   control138, text138, idle138, trajectory143, trajectory144, trajectory145, trajectory146, trajectory147, trajectory148, trajectory149, experimental150, experimental151, experimental152, experimental153, merge154, pick155):
        for name in sorted(vars(module)):
            case = getattr(module, name)
            if not (isinstance(case, type) and issubclass(case, unittest.TestCase)
                    and case.__module__ == module.__name__):
                continue
            if case is tiers.CompositionTests:
                suite.addTests(loader.loadTestsFromTestCase(CompositionOnV156))
                continue
            suite.addTests(loader.loadTestsFromTestCase(case))
    return OnV156(suite)


if __name__ == '__main__':
    unittest.main()
