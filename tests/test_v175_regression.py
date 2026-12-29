"""Run the inherited v173 regression chain against the v175 overlay.

v174 shipped the v173 overlay under a new UID, so the chain continues from v173.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v173_regression as previous

ROOT = previous.ROOT
MOD175 = ROOT / 'experiments/rally-175/PlatoonSquadGenerator'


class OnV175(unittest.TestSuite):
    """The v173 suite, with its overlay reference redirected to v175."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD173', MOD175))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV175(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
