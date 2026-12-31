"""Run the inherited regression chain against the v188 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v187 each added one level on top.  v188
adds the next: ``OnV188`` redirects the v187 pin, and the v187 level redirects
the v186 pin in turn (it reads its own ``MOD187`` at run time), so every older
level checks the overlay named here -- v188.

v188 is one sim rule (an explicit Stop on a helper factory is the player's
order at the first press; owner, 2026-12-30).  Nothing inherited is replaced:
the v181 helper cases still hold -- a bare Guard loss is answered with a new
Assist, the fourth loss within the window is the order, a helper sent to assist
someone else leaves -- the v183 ``REPLACED`` list still applies five levels
down.  Every expectation that held on v187 must hold here.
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
import test_v187_regression as previous

ROOT = previous.ROOT
MOD188 = ROOT / 'experiments/rally-188/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v188: none.
REPLACED = {}


class OnV188(unittest.TestSuite):
    """The v187 chain, with its overlay reference redirected to v188."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD187', MOD188))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV188(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v187_pin_is_redirected(self):
        self.assertEqual(previous.MOD187, MOD188)
        self.assertEqual(v186.MOD186, MOD188)
        self.assertEqual(v185.MOD185, MOD188)
        self.assertEqual(v184.MOD184, MOD188)
        self.assertEqual(v183.MOD183, MOD188)
        self.assertEqual(v182.MOD182, MOD188)
        self.assertEqual(v181.MOD181, MOD188)
        self.assertIn(v182.composition_name(MOD188), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD188)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD188,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV187([OnV186([OnV185([OnV184([OnV183([outer])])])])])
    level = chain
    for _ in range(5):                                         # v186, v185, v184, v183 levels, then `outer`
        level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV188))
    return OnV188([chain])


if __name__ == '__main__':
    unittest.main()
