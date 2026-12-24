"""Every v127..v130 behaviour test, run again on the v131 code."""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v127_grid as grid
import test_v127_production as production
import test_v128_landing as landing
import test_v129_surplus as surplus
import test_v130_ring as ring
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD131 = ROOT / 'experiments/rally-131/PlatoonSquadGenerator'


def on_v131(case):
    class Again(case):
        def run(self, result=None):
            # `boot(case, mod=MOD129)` keeps its default from the moment it was defined.
            with patch.object(v127, 'MOD127', MOD131), patch.object(landing, 'MOD', MOD131), \
                    patch.object(landing, 'MOD128', MOD131), \
                    patch.object(surplus.boot, '__defaults__', (MOD131,)), \
                    patch.object(ring.boot, '__defaults__', (MOD131,)):
                return super().run(result)
    Again.__name__ = Again.__qualname__ = 'V131' + case.__name__
    Again.__module__ = __name__
    return Again


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for module in (grid, production, landing, surplus, ring):
        for name in sorted(vars(module)):
            case = getattr(module, name)
            if isinstance(case, type) and issubclass(case, unittest.TestCase) and case.__module__ == module.__name__:
                suite.addTests(loader.loadTestsFromTestCase(on_v131(case)))
    return suite


if __name__ == '__main__':
    unittest.main()
