"""Всё, что проверялось до v162, прогоняется на коде v163.

v163 меняет `trajectory.lua` (отметка сессии в таблице сценария, `AttachSession`,
`Sync`, `Confirm`) и ничего не меняет в рантайме. Всё остальное — тот же код, что в
v162, поэтому достаточно прогнать набор v162 на новом дереве.

Единственное место, где поведение могло измениться, — создание модели траекторий:
теперь оно смотрит в `ScenarioInfo`. Наборы v143…v162 работают без сценария или с
пустым, поэтому потери состояния там не бывает; маркер просто не пишется.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v162_regression as previous

ROOT = previous.ROOT
MOD163 = ROOT / 'experiments/rally-163/PlatoonSquadGenerator'


class OnV163(unittest.TestSuite):
    """The v162 suite, run against the v163 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD162', MOD163))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV163(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
