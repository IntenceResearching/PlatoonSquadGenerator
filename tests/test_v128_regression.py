"""Every v127 behaviour test, run again on the v128 code."""
import unittest

import test_v127_grid as grid
import test_v127_production as production
import v127_fixture as v127
from test_v128_landing import MOD128


def on_v128(case):
    class Again(case):
        def run(self, result=None):
            old, v127.MOD127 = v127.MOD127, MOD128
            try:
                return super().run(result)
            finally:
                v127.MOD127 = old
    Again.__name__ = Again.__qualname__ = 'V128' + case.__name__
    Again.__module__ = __name__
    return Again


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for module in (grid, production):
        for name in sorted(vars(module)):
            case = getattr(module, name)
            if isinstance(case, type) and issubclass(case, unittest.TestCase) and case.__module__ == module.__name__:
                suite.addTests(loader.loadTestsFromTestCase(on_v128(case)))
    return suite


if __name__ == '__main__':
    unittest.main()
