"""Run the inherited regression chain against the v182 overlay.

v181 rebuilt the chain as nested suites so that every ``OnVNNN.run`` is active
(see ``test_v181_regression``).  v182 adds one level: ``OnV182`` redirects the
v181 pin, and the v181 module's own proof (``WrappersAreNested``) then checks
every older level against the overlay the v181 pin names -- v182 here.

v182 changes no gameplay rule: the diagnostic wrapper allocates less, dead
units leave the idle-departure registry, and the perf lines carry the heap.
Every inherited expectation that held on v181 must hold here unchanged.
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_audit as audit
import test_v181_regression as previous

ROOT = previous.ROOT
MOD182 = ROOT / 'experiments/rally-182/PlatoonSquadGenerator'


def composition_name(mod):
    """The global composition.lua registers under for an overlay path.

    ``experiments/rally-182/PlatoonSquadGenerator`` -> ``PSGComposition182``.
    Derived from the pin (not a literal) so that a later level that redirects
    ``MOD182`` -- v183 does -- moves the alias with it.
    """
    return 'PSGComposition' + mod.parent.name.split('-')[-1]


class OnV182(unittest.TestSuite):
    """The v181 chain, with its overlay reference redirected to v182."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD181', MOD182))
            stack.enter_context(patch.object(previous, 'COMPOSITION_ALIAS',
                                             previous.COMPOSITION_ALIAS.replace('PSGComposition181', composition_name(MOD182))))
            # The owner's rules of v181 (test_v181_audit) are re-run on v182 as well;
            # its model boots through a default argument, so the default is re-pointed too.
            stack.enter_context(patch.object(audit, 'MOD181', MOD182))
            stack.enter_context(patch.object(audit.boot_model, '__defaults__', (MOD182,)))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainPointsAtV182(unittest.TestCase):
    """The redirect is in place while the chain runs (the guard is not vacuous)."""

    def test_the_v181_pin_is_redirected(self):
        self.assertEqual(previous.MOD181, MOD182)
        self.assertIn(composition_name(MOD182), previous.COMPOSITION_ALIAS)
        self.assertEqual(audit.MOD181, MOD182)
        self.assertEqual(audit.boot_model.__defaults__, (MOD182,))


def load_tests(loader, tests, pattern):
    suite = previous.load_tests(loader, tests, pattern)
    inner = unittest.TestSuite([suite])
    inner.addTests(loader.loadTestsFromModule(audit))
    inner.addTests(loader.loadTestsFromTestCase(ChainPointsAtV182))
    return OnV182([inner])


if __name__ == '__main__':
    unittest.main()
