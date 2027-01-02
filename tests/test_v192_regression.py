"""Run the inherited regression chain against the v192 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v191 each added one level on top.  v192
adds the next: ``OnV192`` redirects the v191 pin, and the v191 level redirects
the v190 pin in turn (it reads its own ``MOD191`` at run time), so every older
level checks the overlay named here -- v192.

v192 changes nothing in the sim (``lua/runtime.lua`` differs from v191 in its
version line alone) and nothing in what the panel shows: it counts its own
work and writes one ``ui_summary`` line per five minutes of game time.  Every
expectation that held on v191 must hold here.  The ledger itself runs in
``test_v192_ui_summary``.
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
import test_v189_regression as v189
import test_v190_regression as v190
import test_v191_regression as previous

ROOT = previous.ROOT
MOD192 = ROOT / 'experiments/rally-192/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v192: none.
REPLACED = {}


class OnV192(unittest.TestSuite):
    """The v191 chain, with its overlay reference redirected to v192."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD191', MOD192))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV192(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v191_pin_is_redirected(self):
        self.assertEqual(previous.MOD191, MOD192)
        self.assertEqual(v190.MOD190, MOD192)
        self.assertEqual(v189.MOD189, MOD192)
        self.assertEqual(v188.MOD188, MOD192)
        self.assertEqual(v187.MOD187, MOD192)
        self.assertEqual(v186.MOD186, MOD192)
        self.assertEqual(v185.MOD185, MOD192)
        self.assertEqual(v184.MOD184, MOD192)
        self.assertEqual(v183.MOD183, MOD192)
        self.assertEqual(v182.MOD182, MOD192)
        self.assertEqual(v181.MOD181, MOD192)
        self.assertIn(v182.composition_name(MOD192), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD192)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD192,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV191([OnV190([OnV189([...([outer])])])])
    level = chain
    for _ in range(9):                                         # v190 … v183 levels, then `outer`
        level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV192))
    return OnV192([chain])


if __name__ == '__main__':
    unittest.main()
