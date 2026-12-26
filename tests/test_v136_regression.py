"""Every v127..v131 behaviour test, run again on the v136 code."""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v127_grid as grid
import test_v127_production as production
import test_v128_landing as landing
import test_v129_surplus as surplus
import test_v130_ring as ring
import test_v131_map as map131
import test_v131_responsiveness as responsiveness
import test_v131_succession as succession
import test_v131_ui as ui
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD136 = ROOT / 'experiments/rally-136/PlatoonSquadGenerator'

# The owner changed these rules on 2026-12-24; test_v136_tiers.py checks the new ones.
REPLACED = {
    'CatalogueTests.test_production_waits_for_the_hq_and_names_the_unit',  # no blueprint_unavailable any more
    'ProductionTextTests.test_the_unit_the_factory_cannot_build_is_named',
    'TemplateListTests.test_a_squad_the_factory_cannot_build_is_not_exported',
    'MapTests.test_from_far_away_only_the_icons_stay',  # v136 intentionally keeps route lines at far zoom
}


def on_v136(case):
    class Again(case):
        def run(self, result=None):
            # `boot(case, mod=MOD129)` keeps its default from the moment it was defined.
            with patch.object(v127, 'MOD127', MOD136), patch.object(landing, 'MOD', MOD136), \
                    patch.object(landing, 'MOD128', MOD136), \
                    patch.object(surplus.boot, '__defaults__', (MOD136,)), \
                    patch.object(ring.boot, '__defaults__', (MOD136,)), \
                    patch.object(succession.boot, '__defaults__', (MOD136,)), \
                    patch.object(map131, 'MOD131', MOD136), patch.object(responsiveness, 'MOD131', MOD136), \
                    patch.object(succession, 'MOD131', MOD136), patch.object(ui, 'MOD131', MOD136):
                return super().run(result)
    Again.__name__ = Again.__qualname__ = 'V136' + case.__name__
    Again.__module__ = __name__
    return Again


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for module in (grid, production, landing, surplus, ring, map131, responsiveness, succession, ui):
        for name in sorted(vars(module)):
            case = getattr(module, name)
            if isinstance(case, type) and issubclass(case, unittest.TestCase) and case.__module__ == module.__name__:
                again = on_v136(case)
                for test in loader.getTestCaseNames(again):
                    if f'{name}.{test}' not in REPLACED:
                        suite.addTest(again(test))
    return suite


if __name__ == '__main__':
    unittest.main()
