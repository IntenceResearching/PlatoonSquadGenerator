"""Всё, что проверялось до v159, прогоняется на коде v160.

v160 меняет `experimental.lua` (область скана, правило «внутри области — значит
опознан», вердикт в реестре) и `runtime.lua` (якоря областей, строка
`experimental_candidate`, перечитывание очереди перед слиянием и приказом). Всё
остальное — тот же код, что в v159, поэтому достаточно прогнать набор v159 на
новом дереве, подменив путь к оверлею.

Область пишется только в те записи, которые скан сам и создаёт, и старые наборы
про неё не знают; единственная точка, где правило могло бы измениться, — это
`Qualifies`: у записи без вердикта он ведёт себя ровно как раньше.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v159_regression as previous

ROOT = previous.ROOT
MOD160 = ROOT / 'experiments/rally-160/PlatoonSquadGenerator'


class OnV160(unittest.TestSuite):
    """The v159 suite, run against the v160 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD159', MOD160))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV160(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
