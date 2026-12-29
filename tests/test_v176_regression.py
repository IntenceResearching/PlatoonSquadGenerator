"""Run the inherited v175 regression chain against the v176 overlay."""

import contextlib
import unittest
from unittest.mock import patch

import test_v175_regression as previous

ROOT = previous.ROOT
MOD176 = ROOT / 'experiments/rally-176/PlatoonSquadGenerator'


class OnV176(unittest.TestSuite):
    """The v175 suite, with its overlay reference redirected to v176."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD175', MOD176))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV176(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
