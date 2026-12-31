"""v188: the panel did not change -- the v187 render cases run on the v188 overlay.

v188 is a sim rule (an explicit Stop on a helper factory is the player's order
at the first press); ``ui.lua`` and ``localization.lua`` are byte for byte
v187.  ``test_v187_render`` pins ``NEWEST`` to rally-187 and its ``OnV187``
level reads that pin at run time, so one redirect here runs the v187 cases
and, through them, the v186/v185/v184/v182 ones against rally-188.
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v187_render as previous

ROOT = previous.ROOT
NEWEST = ROOT / 'experiments/rally-188/PlatoonSquadGenerator'


class OnV188(unittest.TestSuite):
    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'NEWEST', NEWEST))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v188_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())
        import filecmp
        for name in ('lua/ui.lua', 'lua/localization.lua'):
            self.assertTrue(filecmp.cmp(NEWEST / name, ROOT / 'experiments/rally-187/PlatoonSquadGenerator' / name,
                                        shallow=False), name)


def load_tests(loader, tests, pattern):
    inner = previous.load_tests(loader, tests, pattern)
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    return OnV188([inner])


if __name__ == '__main__':
    unittest.main()
