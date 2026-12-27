"""The check runner: the levels must nest, and nothing may vanish silently.

A split is only honest if it is a subset, not a different suite: `focus` must be
inside `quick`, `quick` inside `broad`, `broad` inside `full`, and `full` must
still be every module in `tests/`. The tests here are about that bookkeeping --
they never run the suite, so they stay instant.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import run_checks

LEVELS = ('focus', 'quick', 'broad', 'full')


class LevelTests(unittest.TestCase):
    def test_the_newest_version_comes_from_the_folders(self):
        folders = sorted(int(path.name.split('-')[1]) for path in (ROOT / 'experiments').glob('rally-*')
                         if (path / 'PlatoonSquadGenerator').is_dir())
        self.assertEqual(run_checks.newest_version(), max(folders))

    def test_the_levels_nest(self):
        run = {level: set(run_checks.classify(level)[0]) for level in LEVELS}
        self.assertLessEqual(run['focus'], run['quick'])
        self.assertLessEqual(run['quick'], run['broad'])
        self.assertLessEqual(run['broad'], run['full'])

    def test_the_full_level_is_every_module(self):
        self.assertEqual(set(run_checks.classify('full')[0]), set(run_checks.modules()))

    def test_a_skipped_module_is_always_named_with_a_reason(self):
        for level in LEVELS:
            run, skipped = run_checks.classify(level)
            self.assertEqual(set(run) & {name for name, _ in skipped}, set(), level)
            for name, reason in skipped:
                self.assertTrue(reason, name)

    def test_each_level_covers_what_it_promises(self):
        version = run_checks.newest_version()
        focus = set(run_checks.classify('focus')[0])
        quick = set(run_checks.classify('quick')[0])
        broad = set(run_checks.classify('broad')[0])
        self.assertIn(f'test_v{version}_package', focus)
        self.assertIn('test_repository_layout', focus)
        # Every module of the current version belongs to focus, except the
        # regression re-run, which is the slow half of `quick`.
        for name in run_checks.modules():
            if name.startswith(f'test_v{version}_') and 'regression' not in name:
                self.assertIn(name, focus, name)
        self.assertIn(f'test_v{version}_regression', quick)
        self.assertNotIn(f'test_v{version}_regression', focus)
        # Every older re-run set is what the newest regression replaces, and it
        # comes back only in the full run.
        for older in ('test_v136_regression', 'test_v138_regression', 'test_v140_regression'):
            if older in run_checks.modules():
                self.assertNotIn(older, quick)
                self.assertNotIn(older, broad)
                self.assertIn(older, run_checks.classify('full')[0])

    def test_a_module_suite_keeps_its_own_wrapper(self):
        # test_v<NNN>_regression is a TestSuite subclass whose run() pins the mod
        # folder for every module it contains. Adding its tests one by one would
        # flatten that wrapper and the pinning would silently disappear.
        version = run_checks.newest_version()
        suite, run, _ = run_checks.build('quick', pattern=f'^test_v{version}_regression$')
        self.assertEqual(run, [f'test_v{version}_regression'])
        self.assertEqual([type(child).__name__ for child in suite], [f'OnV{version}'])

    def test_the_match_filter_narrows_the_run_and_says_so(self):
        suite, run, skipped = run_checks.build('full', pattern='^test_v141_trajectory$')
        self.assertEqual(run, ['test_v141_trajectory'])
        self.assertGreater(suite.countTestCases(), 20)
        self.assertTrue(all(reason == 'filtered by --match' for _, reason in skipped))


if __name__ == '__main__':
    unittest.main()
