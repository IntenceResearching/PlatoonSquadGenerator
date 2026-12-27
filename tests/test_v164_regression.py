"""Всё, что проверялось до v163, прогоняется на коде v164.

v164 меняет `trajectory.lua` (тэги движка в `Module.Tags`, размер юнита при
проверке берега, мокрые/сухие точки в снимке) и `runtime.lua` (лог `unit_skipped`,
имена снятых юнитов, бюджет обхода групп, тэги в строке отказа). `ui.lua` и
`localization.lua` получают предупреждение о воде.

Единственное место, где модель могла измениться по существу, — проверка берега:
`Radius=0` больше не означает «только сама точка». Наборы v143…v163 передают
`Radius=0` и блюпринты без `Footprint`, поэтому для них действует пол в одну
клетку — поведение прежнее, а прибрежная точка проверяется строже.
"""

import contextlib
import unittest
from unittest.mock import patch

import test_v163_regression as previous

ROOT = previous.ROOT
MOD164 = ROOT / 'experiments/rally-164/PlatoonSquadGenerator'


class OnV164(unittest.TestSuite):
    """The v163 suite, run against the v164 overlay."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD163', MOD164))
            return super().run(result, debug)


def load_tests(loader, tests, pattern):
    return OnV164(previous.load_tests(loader, tests, pattern))


if __name__ == '__main__':
    unittest.main()
