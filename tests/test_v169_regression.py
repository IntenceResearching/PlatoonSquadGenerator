"""Всё, что проверялось до v168, прогоняется на коде v169.

v169 правит одну строку раскладки: подпись ячейки отряда больше не читает локальную `w`,
которой нет (`attempt to perform arithmetic on global 'w'` ронял всю страницу
«Траектория» на создании). Логика, модель и сим не менялись, поэтому наборы v143…v168
проходят без правок; панель в сборе держит `test_v169_render`.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v168_regression as previous

ROOT = previous.ROOT
MOD169 = ROOT / 'experiments/rally-169/PlatoonSquadGenerator'


class OnV169(unittest.TestSuite):
    """The v168 suite, run against the v169 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD168', MOD169))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV169(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
