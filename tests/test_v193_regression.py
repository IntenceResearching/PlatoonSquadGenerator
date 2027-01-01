"""Run the inherited regression chain against the v193 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v192 each added one level on top.  v193
adds the next: ``OnV193`` redirects the v192 pin, and the v192 level redirects
the v191 pin in turn (it reads its own ``MOD192`` at run time), so every older
level checks the overlay named here -- v193.

v193 changes no rule of the sim (``lua/runtime.lua`` differs from v192 in its
version line alone).  It lets the mod work for the army the player switched to
through the cheat menu: the panel names the army it looks at in every request,
the hook takes it when the engine allows (``OkayToMessWithArmy``) and the
service admits a non-Human army on that answer.  In every world of the chain
the engine function is absent or the named army is the command source, so the
command source is used as before and every expectation that held on v192 must
hold here.  The switch itself runs in ``test_v193_cheat_army``.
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
import test_v191_regression as v191
import test_v192_regression as previous

ROOT = previous.ROOT
MOD193 = ROOT / 'experiments/rally-193/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v193: none.
REPLACED = {}


class OnV193(unittest.TestSuite):
    """The v192 chain, with its overlay reference redirected to v193."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD192', MOD193))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV193(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v192_pin_is_redirected(self):
        self.assertEqual(previous.MOD192, MOD193)
        self.assertEqual(v191.MOD191, MOD193)
        self.assertEqual(v190.MOD190, MOD193)
        self.assertEqual(v189.MOD189, MOD193)
        self.assertEqual(v188.MOD188, MOD193)
        self.assertEqual(v187.MOD187, MOD193)
        self.assertEqual(v186.MOD186, MOD193)
        self.assertEqual(v185.MOD185, MOD193)
        self.assertEqual(v184.MOD184, MOD193)
        self.assertEqual(v183.MOD183, MOD193)
        self.assertEqual(v182.MOD182, MOD193)
        self.assertEqual(v181.MOD181, MOD193)
        self.assertIn(v182.composition_name(MOD193), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD193)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD193,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV192([OnV191([OnV190([...([outer])])])])
    level = chain
    for _ in range(10):                                        # v191 … v183 levels, then `outer`
        level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV193))
    return OnV193([chain])


if __name__ == '__main__':
    unittest.main()
