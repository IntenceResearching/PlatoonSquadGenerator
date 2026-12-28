"""Run the inherited v172 regression chain against the v173 overlay."""

import contextlib
import unittest
from unittest.mock import patch

import test_v172_regression as previous

ROOT = previous.ROOT
MOD173 = ROOT / 'experiments/rally-173/PlatoonSquadGenerator'


class OnV173(unittest.TestSuite):
    """The v172 suite, with its overlay reference redirected to v173."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD172', MOD173))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV173(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
