"""Everything checked through v170 is run again on the v171 overlay.

v171 changes only the scope of three helpers in `runtime.lua` and
`experimental.lua`; the previous suites are the regression gate for that change.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v170_regression as previous

ROOT = previous.ROOT
MOD171 = ROOT / 'experiments/rally-171/PlatoonSquadGenerator'


class OnV171(unittest.TestSuite):
    """The v170 suite, run against the v171 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD170', MOD171))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV171(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
