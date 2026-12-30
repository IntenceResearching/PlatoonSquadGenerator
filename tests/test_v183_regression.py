"""Run the inherited regression chain against the v183 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 added one level on top.  v183 adds the
next: ``OnV183`` redirects the v182 pin, and the v182 level redirects the v181
pin in turn (it reads its own ``MOD182`` at run time), so every older level
checks the overlay named here -- v183.

v183 changes one production rule on purpose (owner decision): a production
pass orders EVERY short type of the squad, one IssueBuildFactory call per
type, instead of the first short type only.  Inherited cases that spelled out
the old one-type-per-pass sequence are listed in ``REPLACED`` by name, with the
v183 test that holds the new rule, and are reported as skipped instead of being
hidden.  Every other inherited expectation that held on v182 must hold here.
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v182_regression as previous

ROOT = previous.ROOT
MOD183 = ROOT / 'experiments/rally-183/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v183:
# (module, class, test) -> the test that holds the current rule.
REPLACED = {
    ('test_v136_tiers', 'ProductionTests', 'test_ordered_units_of_a_lost_level_are_waited_for_and_given_up_only_when_the_order_is_gone'):
        'v183: the queue holds the whole squad, not the first type alone (test_v183_audit.TiersCase)',
}


class OnV183(unittest.TestSuite):
    """The v182 chain, with its overlay reference redirected to v183."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            # OnV182.run reads MOD182 when it runs, so the v181 pin, the v181
            # composition alias (derived from the pin) and the v181 audit
            # default all land on v183.
            stack.enter_context(patch.object(previous, 'MOD182', MOD183))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV183(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v182_pin_is_redirected(self):
        self.assertEqual(previous.MOD182, MOD183)
        # Inside the v182 wrapper the v181 pin and the audit default follow.
        self.assertEqual(v181.MOD181, MOD183)
        # Derived from the pin, not a literal: a later level that redirects
        # MOD183 -- v184 does -- moves the alias with it.
        self.assertIn(previous.composition_name(MOD183), v181.COMPOSITION_ALIAS)
        self.assertEqual(previous.audit.MOD181, MOD183)
        self.assertEqual(previous.audit.boot_model.__defaults__, (MOD183,))


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v183]'


def replaced(test):
    name = test._testMethodName
    for cls in type(test).__mro__:
        reason = REPLACED.get((cls.__module__, cls.__name__, name))
        if reason and name in vars(cls):
            return reason
    return None


def without_replaced(suite):
    """The same suite tree (every wrapper class kept), v183-replaced cases swapped out."""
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
        import importlib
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


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV182([inner])
    # The pin proof must run under OnV182.run (the level that moves the v181
    # pin), so it joins the v182 inner suite, not this module's outer one.
    inner = [child for child in chain if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV183))
    chain = without_replaced(chain)
    outer = unittest.TestSuite([chain])
    outer.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV183([outer])


if __name__ == '__main__':
    unittest.main()
