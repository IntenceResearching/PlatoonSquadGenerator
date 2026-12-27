"""Всё, что проверялось до v160, прогоняется на коде v161.

v161 меняет `trajectory.lua` (счётчик чередования в модели: `Phase`, `Advance`,
`Turn`, `Assigned`, поле `phases` в снапшоте) и `runtime.lua` (`RecordDispatch`
двигает счётчик и зеркалит его в бит группы, `trajectory_route` цитирует фазу).
Всё остальное — тот же код, что в v160, поэтому достаточно прогнать набор v160 на
новом дереве.

Единственное место, где могло измениться поведение, — `Module.Route` без явного
бита: он теперь читает фазу модели. Набор v146 проверяет именно явный бит и
строку `g.trajectoryTurn=not (...)` — она осталась как запасной путь для группы
без траектории.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v160_regression as previous

ROOT = previous.ROOT
MOD161 = ROOT / 'experiments/rally-161/PlatoonSquadGenerator'


class OnV161(unittest.TestSuite):
    """The v160 suite, run against the v161 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD160', MOD161))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV161(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
