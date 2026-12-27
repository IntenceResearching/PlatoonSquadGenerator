"""The v172 regression entry point must include and redirect the v171 chain."""

import unittest

import test_v171_regression as v171
import test_v172_regression as v172


TARGET = ('test_v159_regression.V159OffV136GridShapeTests.'
          'test_big_naval_squad_is_sent')


def keep_only_target(suite):
    """Prune tests in place without replacing any version-pinning suite object."""
    kept = []
    for child in suite:
        if isinstance(child, unittest.TestSuite):
            keep_only_target(child)
            if child.countTestCases():
                kept.append(child)
        elif child.id() == TARGET:
            kept.append(child)
    suite._tests = kept


class RecordingResult(unittest.TestResult):
    def __init__(self):
        super().__init__()
        self.overlays = []

    def startTest(self, test):
        self.overlays.append(v171.MOD171)
        super().startTest(test)


class V172RegressionChainTests(unittest.TestCase):
    def test_v171_link_is_redirected_to_the_v172_overlay(self):
        self.assertIs(v172.previous, v171)
        suite = v172.load_tests(unittest.TestLoader(), [], None)
        keep_only_target(suite)
        self.assertEqual(suite.countTestCases(), 1)

        result = RecordingResult()
        suite.run(result)
        self.assertTrue(result.wasSuccessful(), result.failures + result.errors)
        self.assertEqual(result.overlays, [v172.MOD172])


if __name__ == '__main__':
    unittest.main()
