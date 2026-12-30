"""Run the inherited regression chain against the v187 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``); v182 … v186 each added one level on top.  v187
adds the next: ``OnV187`` redirects the v186 pin, and the v186 level redirects
the v185 pin in turn (it reads its own ``MOD186`` at run time), so every older
level checks the overlay named here -- v187.

v187 is panel work plus one sim constant (the templates page takes any number
of marks: many FAF templates in, many squads out; a group holds up to 256
squads; owner, 2026-12-30).  Nothing inherited is replaced on purpose: the
v131 template cases of the chain still hold -- a row click still takes the
template, the add button still adds it, a broken template still names its
reason, a factory that builds nothing still shows the empty list -- and the
v183 ``REPLACED`` list still applies four levels down.  Every expectation that
held on v186 must hold here.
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
import test_v186_regression as previous

ROOT = previous.ROOT
MOD187 = ROOT / 'experiments/rally-187/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v187: none.
REPLACED = {}


class OnV187(unittest.TestSuite):
    """The v186 chain, with its overlay reference redirected to v187."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            # OnV186.run reads MOD186 when it runs, so the v185 pin, the v184
            # pin, the v183 pin, the v182 pin, the v181 pin, the v181
            # composition alias and the v181 audit default all land on v187.
            stack.enter_context(patch.object(previous, 'MOD186', MOD187))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV187(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v186_pin_is_redirected(self):
        self.assertEqual(previous.MOD186, MOD187)
        # Inside the v186 … v182 wrappers the older pins follow.
        self.assertEqual(v185.MOD185, MOD187)
        self.assertEqual(v184.MOD184, MOD187)
        self.assertEqual(v183.MOD183, MOD187)
        self.assertEqual(v182.MOD182, MOD187)
        self.assertEqual(v181.MOD181, MOD187)
        self.assertIn(v182.composition_name(MOD187), v181.COMPOSITION_ALIAS)
        self.assertEqual(v182.audit.MOD181, MOD187)
        self.assertEqual(v182.audit.boot_model.__defaults__, (MOD187,))


def load_tests(loader, tests, pattern):
    chain = previous.load_tests(loader, tests, pattern)      # OnV186([OnV185([OnV184([OnV183([outer])])])])
    # The pin proof must run under OnV182.run (the level that moves the v181
    # pin), so it joins the v182 inner suite:
    # OnV186([OnV185([OnV184([OnV183([outer([OnV182([inner]), …])])])])]).
    v185_level = [child for child in chain if isinstance(child, unittest.TestSuite)][0]
    v184_level = [child for child in v185_level if isinstance(child, unittest.TestSuite)][0]
    v183_level = [child for child in v184_level if isinstance(child, unittest.TestSuite)][0]
    outer = [child for child in v183_level if isinstance(child, unittest.TestSuite)][0]
    v182_level = [child for child in outer if isinstance(child, unittest.TestSuite)][0]
    inner = [child for child in v182_level if isinstance(child, unittest.TestSuite)][0]
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV187))
    return OnV187([chain])


if __name__ == '__main__':
    unittest.main()
