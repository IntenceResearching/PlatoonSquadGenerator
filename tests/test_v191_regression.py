"""Run the inherited regression chain against the v191 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v190 each added one level on top.  v191
adds the next: ``OnV191`` redirects the v190 pin, and the v190 level redirects
the v189 pin in turn (it reads its own ``MOD190`` at run time), so every older
level checks the overlay named here -- v191.

v191 makes the lone SACU a leader of the wave and bars a wave's squads by
tier.  Every world of the chain runs without ``PSGSacu172`` -- the fixtures
never installed the module, the stub names nobody a SACU and bars no tier --
so the wave of v177 is what those worlds see, and every expectation that held
on v190 must hold here.  The rule itself runs in ``test_v191_sacu``.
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
import test_v190_regression as previous

ROOT = previous.ROOT
MOD191 = ROOT / 'experiments/rally-191/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v191: none.
REPLACED = {}


class OnV191(unittest.TestSuite):
    """The v190 chain, with its overlay reference redirected to v191."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD190', MOD191))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV191(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v190_pin_is_redirected(self):
        self.assertEqual(previous.MOD190, MOD191)
        self.assertEqual(v189.MOD189, MOD191)
        self.assertEqual(v188.MOD188, MOD191)
        self.assertEqual(v187.MOD187, MOD191)
        self.assertEqual(v186.MOD186, MOD191)
        self.assertEqual(v185.MOD185, MOD191)
        self.assertEqual(v184.MOD184, MOD191)
        self.assertEqual(v183.MOD183, MOD191)
        self.assertEqual(v182.MOD182, MOD191)
        self.assertEqual(v181.MOD181, MOD191)
        self.assertIn(v182.composition_name(MOD191), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD191)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD191,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV190([OnV189([OnV188([...([outer])])])])
    level = chain
    for _ in range(8):                                         # v189 … v183 levels, then `outer`
        level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in level if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV191))
    return OnV191([chain])


if __name__ == '__main__':
    unittest.main()
