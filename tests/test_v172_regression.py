"""Run the inherited v171 regression chain against the v172 overlay.

The v172 work moves the experimental controls to their own page and hardens
rectangle input, army snapshots and command acknowledgements. The nested v171
suite resolves its overlay settings at run time, so patching that one reference
redirects the whole chain without copying or rewriting historical tests.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v171_regression as previous

ROOT = previous.ROOT
MOD172 = ROOT / 'experiments/rally-172/PlatoonSquadGenerator'


class OnV172(unittest.TestSuite):
    """The v171 suite, with its overlay reference redirected to v172."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD171', MOD172))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV172(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
