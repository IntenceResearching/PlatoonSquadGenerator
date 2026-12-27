"""Всё, что проверялось до v161, прогоняется на коде v162.

v162 меняет `experimental.lua` (новый `GroupOrder` — один сквад с ПВО на всю
волну) и `runtime.lua` (`WaveSquads` применяет этот порядок и пишет
`experimental_aa`). Всё остальное — тот же код, что в v161, поэтому достаточно
прогнать набор v161 на новом дереве.

Единственное место, где могло измениться поведение, — порядок сквадов в волне: он
теперь не по номеру группы, а по весу с одним продвинутым сквадом ПВО. Наборы
v152/v154 проверяют состав волны (сколько сквадов и кто лидер) и от порядка не
зависят.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v161_regression as previous

ROOT = previous.ROOT
MOD162 = ROOT / 'experiments/rally-162/PlatoonSquadGenerator'


class OnV162(unittest.TestSuite):
    """The v161 suite, run against the v162 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD161', MOD162))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV162(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
