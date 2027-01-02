"""Run the inherited regression chain against the v194 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v193 each added one level on top.  v194
adds the next: ``OnV194`` redirects the v193 pin, and the v193 level redirects
the v192 pin in turn (it reads its own ``MOD193`` at run time), so every older
level checks the overlay named here -- v194.

v194 changes one reading of the sim: the terrain the trajectory model is handed
is the terrain *relative to the water surface* (``GetTerrainHeight -
GetSurfaceHeight`` under water) instead of the terrain alone, which in FA is
never negative -- so no trajectory point had ever been wet (game_28361825, two
naval squads waiting with ``point_dry:1``).  The model's contract (negative =
under water) is unchanged, and every harness of the chain mocks
``GetSurfaceHeight`` at 0 or not at all, so the inherited expectations hold.
Two source-text cases are replaced on purpose, both listed in ``REPLACED``
with the v194 case that holds the rule now:

* the v147 proof that the routing pass reads the terrain through
  ``D.Pcall(GetTerrainHeight,x,z)`` *inside* the routing block -- the read moved
  to the shared ``trajectoryTerrain`` (still through ``D.Pcall``);
* nothing else: the v149 template rule keeps its literals (``kind=='amphibious'``,
  ``count=item.count*2``), the v164 snapshot still reads
  ``rawget(_G, 'GetTerrainHeight')``.

The new behaviour itself runs in ``test_v194_water_surface``.
"""

import contextlib
import importlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v182_regression as v182
import test_v183_regression as v183
import test_v184_regression as v184
import test_v185_regression as v185
import test_v186_regression as v186
import test_v187_regression as v187
import test_v188_regression as v188
import test_v189_regression as v189
import test_v190_regression as v190
import test_v191_regression as v191
import test_v192_regression as v192
import test_v193_regression as previous

ROOT = previous.ROOT
MOD194 = ROOT / 'experiments/rally-194/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v194:
# (module, class, test) -> the test that holds the current rule.
REPLACED = {
    ('test_v147_trajectory_passability', 'RuntimeHookTests', 'test_terrain_is_read_through_the_diagnostics_wrapper'):
        'v194: the routing pass reads the terrain through the shared trajectoryTerrain '
        '(test_v194_water_surface.RuntimeSourceTests.test_every_terrain_source_is_the_shared_one)',
}


class OnV194(unittest.TestSuite):
    """The v193 chain, with its overlay reference redirected to v194."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD193', MOD194))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV194(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v193_pin_is_redirected(self):
        self.assertEqual(previous.MOD193, MOD194)
        self.assertEqual(v192.MOD192, MOD194)
        self.assertEqual(v191.MOD191, MOD194)
        self.assertEqual(v190.MOD190, MOD194)
        self.assertEqual(v189.MOD189, MOD194)
        self.assertEqual(v188.MOD188, MOD194)
        self.assertEqual(v187.MOD187, MOD194)
        self.assertEqual(v186.MOD186, MOD194)
        self.assertEqual(v185.MOD185, MOD194)
        self.assertEqual(v184.MOD184, MOD194)
        self.assertEqual(v183.MOD183, MOD194)
        self.assertEqual(v182.MOD182, MOD194)
        self.assertEqual(v181.MOD181, MOD194)
        self.assertIn(v182.composition_name(MOD194), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD194)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD194,))


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v194]'


def replaced(test):
    name = test._testMethodName
    for cls in type(test).__mro__:
        reason = REPLACED.get((cls.__module__, cls.__name__, name))
        if reason and name in vars(cls):
            return reason
    return None


def without_replaced(suite):
    """The same suite tree (every wrapper class kept), v194-replaced cases swapped out."""
    children = []
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            children.append(without_replaced(test))
        else:
            reason = replaced(test)
            children.append(Replaced(test, reason) if reason else test)
    return type(suite)([*children])


class ReplacedCasesStillExist(unittest.TestCase):
    """The replaced names still exist upstream: a renamed case must not vanish silently."""

    def test_every_replaced_case_is_found_in_its_module(self):
        for module_name, case_name, test_name in REPLACED:
            module = importlib.import_module(module_name)
            case = getattr(module, case_name)
            self.assertIn(test_name, vars(case), f'{module_name}.{case_name}.{test_name} is gone')

    def test_every_replaced_case_is_in_the_chain(self):
        loader = unittest.TestLoader()
        found = set()

        def walk(suite):
            for test in suite:
                if isinstance(test, unittest.TestSuite):
                    walk(test)
                elif isinstance(test, Replaced):
                    found.add(test.reason)
        walk(without_replaced(previous.load_tests(loader, None, None)))
        self.assertEqual(found, set(REPLACED.values()))

    def test_the_replacing_cases_exist(self):
        module = importlib.import_module('test_v194_water_surface')
        self.assertIn('test_every_terrain_source_is_the_shared_one', vars(module.RuntimeSourceTests))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV193([OnV192([OnV191([...([outer])])])])
    level = chain
    for _ in range(11):                                        # v192 … v183 levels, then `outer`
        level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV194))
    chain = without_replaced(chain)
    outer = unittest.TestSuite([chain])
    outer.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV194([outer])


if __name__ == '__main__':
    unittest.main()
