"""Run the inherited regression chain against the v186 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v185 each added one level on top.  v186
adds the next: ``OnV186`` redirects the v185 pin, and the v185 level redirects
the v184 pin in turn (it reads its own ``MOD185`` at run time), so every older
level checks the overlay named here -- v186.

v186 is panel work plus one UI hook (the trajectory column to the right of the
panel; the button, the panel, the marks and the counters hidden while the game
hides its interface; owner, 2026-12-30): the sim is the v185 one byte for byte.
Nothing inherited is replaced on purpose; the v183 ``REPLACED`` list still
applies three levels down.  Every expectation that held on v185 must hold here
-- including the panel geometry cases of ``test_playtest_integration`` (the
panel stays inside the screen with a column on either side), the frame-driver
counts (the button still drives the panel's OnFrame; no new driver), and the
hover scan of ``test_v138_text`` (every control of the new column carries a
hover text).
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v182_regression as v182
import test_v183_regression as v183
import test_v184_regression as v184
import test_v185_regression as previous

ROOT = previous.ROOT
MOD186 = ROOT / 'experiments/rally-186/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v186: none.
REPLACED = {}


class OnV186(unittest.TestSuite):
    """The v185 chain, with its overlay reference redirected to v186."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            # OnV185.run reads MOD185 when it runs, so the v184 pin, the v183
            # pin, the v182 pin, the v181 pin, the v181 composition alias and
            # the v181 audit default all land on v186.
            stack.enter_context(patch.object(previous, 'MOD185', MOD186))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV186(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v185_pin_is_redirected(self):
        self.assertEqual(previous.MOD185, MOD186)
        # Inside the v185, v184, v183 and v182 wrappers the older pins follow.
        self.assertEqual(v184.MOD184, MOD186)
        self.assertEqual(v183.MOD183, MOD186)
        self.assertEqual(v182.MOD182, MOD186)
        self.assertEqual(v181.MOD181, MOD186)
        self.assertIn(v182.composition_name(MOD186), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD186)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD186,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV185([OnV184([OnV183([outer])])])
    # The pin proof must run under OnV182.run (the level that moves the v181
    # pin), so it joins the v182 inner suite:
    # OnV185([OnV184([OnV183([outer([OnV182([inner]), …])])])]).
    v184_level = [child for child in chain if isinstance(child, unittest.TestSuite)][0]
    v183_level = [child for child in v184_level if isinstance(child, unittest.TestSuite)][0]
    outer = [child for child in v183_level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in outer if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV186))
    return OnV186([chain])


if __name__ == '__main__':
    unittest.main()
