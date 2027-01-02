"""v190: the panel did not change -- the v189 render cases run on the v190 overlay.

v190 touches ``lua/runtime.lua``, ``mod_info.lua`` and the manual ``README.md``
only (the lone-SACU rule of v157 runs for the first time); ``ui.lua`` and ``localization.lua`` are byte
for byte v189.  ``test_v189_render`` pins ``NEWEST`` to rally-189 and its
``OnV189`` level reads that pin at run time, so one redirect here runs the v189
cases and, through them, the v188/v187/v186/v185/v184/v182 ones against
rally-190.
"""

import contextlib
import filecmp
import unittest
from unittest.mock import patch

import fa_lua
import test_v189_render as previous

ROOT = previous.ROOT
NEWEST = ROOT / 'experiments/rally-190/PlatoonSquadGenerator'
BEFORE = ROOT / 'experiments/rally-189/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v190: none -- the
# v189 pin proof compares ui.lua with v187/v188 by its lookup block, which v190
# keeps, and ThePinIsMoved below pins the files themselves to v189.
REPLACED = {}


class OnV190(unittest.TestSuite):
    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'NEWEST', NEWEST))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v190_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())
        for name in ('lua/ui.lua', 'lua/localization.lua'):
            self.assertTrue(filecmp.cmp(NEWEST / name, BEFORE / name, shallow=False), name)


def load_tests(loader, tests, pattern):
    inner = previous.load_tests(loader, tests, pattern)
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    return OnV190([inner])


if __name__ == '__main__':
    unittest.main()
