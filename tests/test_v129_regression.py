"""Every v127 and v128 behaviour test, run again on the v129 code."""
import unittest

import test_v127_grid as grid
import test_v127_production as production
import test_v128_landing as landing
import v127_fixture as v127
from test_v129_surplus import MOD129


def on_v129(case):
    class Again(case):
        def run(self, result=None):
            old = v127.MOD127, landing.MOD, landing.MOD128
            v127.MOD127 = landing.MOD = landing.MOD128 = MOD129
            try:
                return super().run(result)
            finally:
                v127.MOD127, landing.MOD, landing.MOD128 = old
    Again.__name__ = Again.__qualname__ = 'V129' + case.__name__
    Again.__module__ = __name__
    return Again


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for module in (grid, production, landing):
        for name in sorted(vars(module)):
            case = getattr(module, name)
            if isinstance(case, type) and issubclass(case, unittest.TestCase) and case.__module__ == module.__name__:
                suite.addTests(loader.loadTestsFromTestCase(on_v129(case)))
    return suite


if __name__ == '__main__':
    unittest.main()
