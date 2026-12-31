"""Run the inherited regression chain against the v185 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182, v183 and v184 each added one level on
top.  v185 adds the next: ``OnV185`` redirects the v184 pin, and the v184 level
redirects the v183 pin in turn (it reads its own ``MOD184`` at run time), so
every older level checks the overlay named here -- v185.

v185 is panel work only (names instead of numbers, the «Назначены» list with
every group of the army and the assign button bound to its chosen row, the
trajectory badge after a group's name; owner, 2026-12-28): the sim is the v184
one byte for byte.  Nothing inherited is replaced on purpose; the v183
``REPLACED`` list still applies two levels down.  Every expectation that held on
v184 must hold here -- including the panel geometry cases of
``test_playtest_integration`` and the hover scan of ``test_v138_text``.
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v182_regression as v182
import test_v183_regression as v183
import test_v184_regression as previous

ROOT = previous.ROOT
MOD185 = ROOT / 'experiments/rally-185/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v185: none.
REPLACED = {}


class OnV185(unittest.TestSuite):
    """The v184 chain, with its overlay reference redirected to v185."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            # OnV184.run reads MOD184 when it runs, so the v183 pin, the v182
            # pin, the v181 pin, the v181 composition alias and the v181 audit
            # default all land on v185.
            stack.enter_context(patch.object(previous, 'MOD184', MOD185))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV185(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v184_pin_is_redirected(self):
        self.assertEqual(previous.MOD184, MOD185)
        # Inside the v184, v183 and v182 wrappers the older pins follow.
        self.assertEqual(v183.MOD183, MOD185)
        self.assertEqual(v182.MOD182, MOD185)
        self.assertEqual(v181.MOD181, MOD185)
        self.assertIn(v182.composition_name(MOD185), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD185)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD185,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV184([OnV183([outer])])
    # The pin proof must run under OnV182.run (the level that moves the v181
    # pin), so it joins the v182 inner suite:
    # OnV184([OnV183([outer([OnV182([inner]), …])])]).
    v183_level = [child for child in chain if isinstance(child, unittest.TestSuite)][0]
    outer = [child for child in v183_level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in outer if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV185))
    return OnV185([chain])


if __name__ == '__main__':
    unittest.main()
