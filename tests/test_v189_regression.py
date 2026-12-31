"""Run the inherited regression chain against the v189 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v188 each added one level on top.  v189
adds the next: ``OnV189`` redirects the v188 pin, and the v188 level redirects
the v187 pin in turn (it reads its own ``MOD188`` at run time), so every older
level checks the overlay named here -- v189.

v189 is the desync review (REPORT.md §4.1, §4.5): the mod is looked up in
``__active_mods`` by the newest copy instead of the first match, and the sim
no longer lets the engine's list order choose units (``AdoptPresentUnits``,
``pickupTarget``).  Nothing inherited is replaced: every world of the chain
runs with one copy of the mod, and every expectation that held on v188 must
hold here.
"""

import contextlib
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
import test_v188_regression as previous

ROOT = previous.ROOT
MOD189 = ROOT / 'experiments/rally-189/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v189: none.
REPLACED = {}


class OnV189(unittest.TestSuite):
    """The v188 chain, with its overlay reference redirected to v189."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD188', MOD189))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV189(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v188_pin_is_redirected(self):
        self.assertEqual(previous.MOD188, MOD189)
        self.assertEqual(v187.MOD187, MOD189)
        self.assertEqual(v186.MOD186, MOD189)
        self.assertEqual(v185.MOD185, MOD189)
        self.assertEqual(v184.MOD184, MOD189)
        self.assertEqual(v183.MOD183, MOD189)
        self.assertEqual(v182.MOD182, MOD189)
        self.assertEqual(v181.MOD181, MOD189)
        self.assertIn(v182.composition_name(MOD189), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD189)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD189,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV188([OnV187([OnV186([OnV185([OnV184([OnV183([outer])])])])])])
    level = chain
    for _ in range(6):                                         # v187, v186, v185, v184, v183 levels, then `outer`
        level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV189))
    return OnV189([chain])


if __name__ == '__main__':
    unittest.main()
