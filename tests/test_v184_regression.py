"""Run the inherited regression chain against the v184 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 and v183 each added one level on top.
v184 adds the next: ``OnV184`` redirects the v183 pin, and the v183 level
redirects the v182 pin in turn (it reads its own ``MOD183`` at run time), so
every older level checks the overlay named here -- v184.

v184 is panel work only (the factory column to the left of the panel,
``TODO.md`` «Группы заводов в траектории», owner's sketch 04): the sim is the
v183 one byte for byte.  Nothing inherited is replaced on purpose; the v183
``REPLACED`` list still applies one level down.  Every expectation that held on
v183 must hold here -- including the panel geometry cases of
``test_playtest_integration`` (the panel stays inside the screen with the
column beside it) and the hover scan of ``test_v138_text`` (every new control
of the column carries a hover text).
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v182_regression as v182
import test_v183_regression as previous

ROOT = previous.ROOT
MOD184 = ROOT / 'experiments/rally-184/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v184: none.
REPLACED = {}


class OnV184(unittest.TestSuite):
    """The v183 chain, with its overlay reference redirected to v184."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            # OnV183.run reads MOD183 when it runs, so the v182 pin, the v181
            # pin, the v181 composition alias and the v181 audit default all
            # land on v184.
            stack.enter_context(patch.object(previous, 'MOD183', MOD184))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV184(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v183_pin_is_redirected(self):
        self.assertEqual(previous.MOD183, MOD184)
        # Inside the v183 and v182 wrappers the older pins follow.
        self.assertEqual(v182.MOD182, MOD184)
        self.assertEqual(v181.MOD181, MOD184)
        self.assertIn(v182.composition_name(MOD184), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD184)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD184,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV183([outer])
    # The pin proof must run under OnV182.run (the level that moves the v181
    # pin), so it joins the v182 inner suite: OnV183([outer([OnV182([inner]), …])]).
    outer = [child for child in chain if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in outer if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV184))
    return OnV184([chain])


if __name__ == '__main__':
    unittest.main()
