"""v181 panel render checks, kept on v183.

v183 changes nothing the panel draws: the whole-squad order is sim work
(`ProductionTick`), and `ui.lua` of the v183 overlay is byte-identical to the
v182 one (`test_v183_audit.SourceTests.test_only_runtime_manual_and_identity_differ_from_v182`).
The v182 render module is re-run here with its overlay pin moved to v183, so the
pages the packer ships are proven clean on the overlay they are shipped from.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_v182_render as previous  # noqa: E402

NEWEST = ROOT / 'experiments/rally-183/PlatoonSquadGenerator'


class OnV183(unittest.TestSuite):
    """The v182 render cases, booted from the v183 overlay."""

    def run(self, result, debug=False):
        with patch.object(previous, 'NEWEST', NEWEST):
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v183_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())


def load_tests(loader, tests, pattern):
    inner = unittest.TestSuite([loader.loadTestsFromModule(previous)])
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    return OnV183([inner])


if __name__ == '__main__':
    unittest.main()
