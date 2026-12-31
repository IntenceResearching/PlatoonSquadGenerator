"""Run the inherited regression chain against the v190 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v189 each added one level on top.  v190
adds the next: ``OnV190`` redirects the v189 pin, and the v189 level redirects
the v188 pin in turn (it reads its own ``MOD189`` at run time), so every older
level checks the overlay named here -- v190.

v190 lets the lone-SACU rule of v157 run (``TickSacu`` read the batch counter
``g.sent`` as a flag and returned on its first line for every group until
v189).  Every world of the chain runs without ``PSGSacu172`` -- the fixtures
never installed the module, the stub's ``IsSac`` answers false -- so the rule
stands aside there as it did, and every expectation that held on v189 must
hold here.  The rule itself runs in ``test_v190_sacu``.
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
import test_v188_regression as v188
import test_v189_regression as previous

ROOT = previous.ROOT
MOD190 = ROOT / 'experiments/rally-190/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v190: none.
REPLACED = {}


class OnV190(unittest.TestSuite):
    """The v189 chain, with its overlay reference redirected to v190."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD189', MOD190))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV190(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v189_pin_is_redirected(self):
        self.assertEqual(previous.MOD189, MOD190)
        self.assertEqual(v188.MOD188, MOD190)
        self.assertEqual(v187.MOD187, MOD190)
        self.assertEqual(v186.MOD186, MOD190)
        self.assertEqual(v185.MOD185, MOD190)
        self.assertEqual(v184.MOD184, MOD190)
        self.assertEqual(v183.MOD183, MOD190)
        self.assertEqual(v182.MOD182, MOD190)
        self.assertEqual(v181.MOD181, MOD190)
        self.assertIn(v182.composition_name(MOD190), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD190)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD190,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV189([OnV188([OnV187([...([outer])])])])
    level = chain
    for _ in range(7):                                         # v188 … v183 levels, then `outer`
        level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV190))
    return OnV190([chain])


if __name__ == '__main__':
    unittest.main()
