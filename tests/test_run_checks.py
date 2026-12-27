"""The check runner: the levels must nest, and nothing may vanish silently.

A split is only honest if it is a subset, not a different suite: `focus` must be
inside `quick`, `quick` inside `broad`, `broad` inside `full`, `full` inside
`audit`, and `audit` must still be every module in `tests/`.

`full` deliberately leaves out the historical `test_v<NNN>_regression` re-runs:
each of them re-runs every older set against the tree of its own version, the
newest re-run already covers old sets against the current code, and running all
28 was 960 of the suite's 960 s. The tests here prove the exclusion is exactly
that narrow -- only regression modules older than the newest version -- and that
`audit` brings every one of them back.

The tests here are about that bookkeeping; they never run the suite, so they stay
instant.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import run_checks

LEVELS = ('focus', 'quick', 'broad', 'full', 'audit')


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
        self.assertLessEqual(run['full'], run['audit'])

    def test_the_audit_level_is_every_module(self):
        self.assertEqual(set(run_checks.classify('audit')[0]), set(run_checks.modules()))

    def test_full_leaves_out_only_older_regression_re_runs(self):
        # The whole point of the split: `full` drops repetition, never coverage.
        version = run_checks.newest_version()
        run, skipped = run_checks.classify('full')
        self.assertEqual(skipped, [(name, reason) for name, reason in skipped])
        for name, reason in skipped:
            match = run_checks.REGRESSION.match(name)
            self.assertIsNotNone(match, name)
            self.assertLess(int(match.group(1)), version, name)
            self.assertIn('audit', reason)
        expected = {name for name in run_checks.modules()
                    if not (run_checks.REGRESSION.match(name)
                            and int(run_checks.REGRESSION.match(name).group(1)) != version)}
        self.assertEqual(set(run), expected)
        self.assertIn(f'test_v{version}_regression', run)

    def test_a_shard_is_disjoint_and_the_shards_cover_the_level(self):
        names = run_checks.classify('full')[0]
        shards = [run_checks.shard(names, f'{index}/4') for index in range(1, 5)]
        self.assertEqual(sum(len(part) for part in shards), len(names))
        self.assertEqual(sorted(name for part in shards for name in part), sorted(names))
        self.assertEqual(sum(map(len, shards)), len(set().union(*map(set, shards))))

    def test_a_bad_shard_spec_is_refused(self):
        for spec in ('', '0/4', '5/4', 'a/b', '2'):
            with self.assertRaises(SystemExit, msg=spec):
                run_checks.shard(['test_a'], spec)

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
                self.assertNotIn(older, run_checks.classify('full')[0])
                self.assertIn(older, run_checks.classify('audit')[0])

    def test_a_module_suite_keeps_its_own_wrapper(self):
        # test_v<NNN>_regression is a TestSuite subclass whose run() pins the mod
        # folder for every module it contains. Adding its tests one by one would
        # flatten that wrapper and the pinning would silently disappear.
        version = run_checks.newest_version()
        suite, run, _ = run_checks.build('quick', pattern=f'^test_v{version}_regression$')
        self.assertEqual(run, [f'test_v{version}_regression'])
        self.assertEqual([type(child).__name__ for child in suite], [f'OnV{version}'])

    def test_the_parallel_parent_reads_a_child_summary(self):
        # `--jobs` runs one child per module and sums their tails; a summary it
        # cannot read must count as broken, never as a pass.
        ok = 'Ran 42 tests in 0.2s\n\nOK (skipped=14, expected failures=2)\n'
        self.assertEqual(run_checks._counts(ok), (42, 14, 2, 0))
        failed = 'Ran 3 tests in 0.1s\n\nFAILED (failures=1, errors=2, skipped=1)\n'
        self.assertEqual(run_checks._counts(failed), (3, 1, 0, 3))
        self.assertIsNone(run_checks._counts('Traceback (most recent call last):\n'))

    def test_a_missing_engine_binary_is_named_not_swallowed(self):
        # A `%` operator shipped in ui.lua from v143 to v157 because the Lua 5.0
        # checks are skipped without LUA50 and nothing said so.
        import os
        from unittest.mock import patch
        with patch.dict(os.environ, {'LUA50': ''}):
            note = run_checks.lua50_note()
            self.assertIsNotNone(note)
            self.assertIn('Lua 5.0', note)
        with patch.dict(os.environ, {'LUA50': '/bin/true'}):
            self.assertIsNone(run_checks.lua50_note())

    def test_the_match_filter_narrows_the_run_and_says_so(self):
        suite, run, skipped = run_checks.build('full', pattern='^test_v141_trajectory$')
        self.assertEqual(run, ['test_v141_trajectory'])
        self.assertGreater(suite.countTestCases(), 20)
        self.assertTrue(all(reason == 'filtered by --match' for _, reason in skipped))


if __name__ == '__main__':
    unittest.main()
