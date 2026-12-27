"""Всё, что проверялось до v164, прогоняется на коде v165.

v165 добавляет «закрепление» точки за юнитом: четвёртый элемент точки в модели,
шаг маршрута с `target`, приказ по юниту в симе и снятие точки при его гибели.
`trajectory_point_add` без `target` ведёт себя как раньше, `Steps` для обычной точки
отдаёт тот же `move`, поэтому наборы v143…v164 проходят без правок.

Отдельно проверяется, что модель остаётся чистой: `Module.Steps` и `Module.Action`
не трогают движок, все вопросы о живучести — в рантайме.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v164_regression as previous

ROOT = previous.ROOT
MOD165 = ROOT / 'experiments/rally-165/PlatoonSquadGenerator'


class OnV165(unittest.TestSuite):
    """The v164 suite, run against the v165 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD164', MOD165))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV165(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
