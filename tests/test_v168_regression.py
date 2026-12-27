"""Всё, что проверялось до v167, прогоняется на коде v168.

v168 не меняет ни панель, ни сим: правятся только карточка мода (`mod_info.lua`) и
`README.md` в папке мода — по правилу владельца «только функционал, без исправлений».
Поэтому наборы v143…v167 проходят без правок, а тексты держит `test_v168_package`.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v167_regression as previous

ROOT = previous.ROOT
MOD168 = ROOT / 'experiments/rally-168/PlatoonSquadGenerator'


class OnV168(unittest.TestSuite):
    """The v167 suite, run against the v168 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD167', MOD168))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV168(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
