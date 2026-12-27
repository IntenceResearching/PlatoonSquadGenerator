"""Всё, что проверялось до v166, прогоняется на коде v167.

v167 меняет раскладку «Выбора» на странице «Траектория» и число запасных отрядов в
подсказке сима (2 → 3, чтобы у третьего ряда была третья ячейка). Логика приказов,
пина, слияния и модели не тронута, поэтому наборы v143…v166 проходят без правок;
раскладку держит `test_v167_layout`.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v166_regression as previous

ROOT = previous.ROOT
MOD167 = ROOT / 'experiments/rally-167/PlatoonSquadGenerator'


class OnV167(unittest.TestSuite):
    """The v166 suite, run against the v167 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD166', MOD167))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV167(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
