"""Всё, что проверялось до v165, прогоняется на коде v166.

v166 меняет только раскладку панели: полосы строк по под-вкладкам, высота страницы
350 вместо 384, подгонка подписи под кнопку. Логика приказов, пина и модели не
тронута, поэтому наборы v143…v165 проходят без правок; отдельный набор v166
(`test_v166_layout`) держит раскладку под замером.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v165_regression as previous

ROOT = previous.ROOT
MOD166 = ROOT / 'experiments/rally-166/PlatoonSquadGenerator'


class OnV166(unittest.TestSuite):
    """The v165 suite, run against the v166 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD165', MOD166))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV166(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
