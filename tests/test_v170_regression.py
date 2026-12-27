"""Всё, что проверялось до v169, прогоняется на коде v170.

v170 добавляет шесть ячеек «Выбора» в `S.trajectorySubControls.pick`; логика,
модель и сим не менялись. Панель в сборе держат `test_v169_render` (вкладки
открываются) и `test_v170_render` (на каждой под-вкладке видимые контролы не
накладываются друг на друга).
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v169_regression as previous

ROOT = previous.ROOT
MOD170 = ROOT / 'experiments/rally-170/PlatoonSquadGenerator'


class OnV170(unittest.TestSuite):
    """The v169 suite, run against the v170 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD169', MOD170))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV170(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
