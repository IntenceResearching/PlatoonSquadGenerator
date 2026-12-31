"""Run the inherited v178 regression chain against the v179 overlay."""

import contextlib
import unittest
from unittest.mock import patch

import test_v178_regression as previous

ROOT = previous.ROOT
MOD179 = ROOT / 'experiments/rally-179/PlatoonSquadGenerator'


class OnV179(unittest.TestSuite):
    """The v178 suite, with its overlay reference redirected to v179."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD178', MOD179))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV179(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
