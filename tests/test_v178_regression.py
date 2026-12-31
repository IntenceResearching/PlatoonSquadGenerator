"""Run the inherited v177 regression chain against the v178 overlay."""

import contextlib
import unittest
from unittest.mock import patch

import test_v177_regression as previous

ROOT = previous.ROOT
MOD178 = ROOT / 'experiments/rally-178/PlatoonSquadGenerator'


class OnV178(unittest.TestSuite):
    """The v177 suite, with its overlay reference redirected to v178."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD177', MOD178))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV178(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
