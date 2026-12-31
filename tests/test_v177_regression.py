"""Run the inherited v176 regression chain against the v177 overlay."""

import contextlib
import unittest
from unittest.mock import patch

import test_v176_regression as previous

ROOT = previous.ROOT
MOD177 = ROOT / 'experiments/rally-177/PlatoonSquadGenerator'


class OnV177(unittest.TestSuite):
    """The v176 suite, with its overlay reference redirected to v177."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD176', MOD177))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV177(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
