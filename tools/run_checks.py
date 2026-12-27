"""Run the test suite at the level the moment calls for.

The whole suite is ~4.5k cases and takes about six minutes, and most of that is
one deliberate kind of module: `tests/test_v<NNN>_regression.py` re-runs every
older set against a newer copy of the mod. Keeping them all green is what makes a
new version trustworthy, but running all of them after every edit is waste --
the newest one already contains all the older ones.

Four levels:

    focus  ~0.2 s the newest version's own modules plus the layout and doc
                  guards: seconds, for a typo or a text change
    quick  ~35 s  focus plus the newest version's regression re-run -- every
                  older set against the current code. The default, and the loop
                  while writing code: it is what catches a broken runtime.
    broad  ~3 min quick plus every module that is not a historical regression
                  re-run: the older one-off sets (UI, fixtures, integration)
    full   ~6 min the whole suite, historical re-runs included; before a commit
                  that touches more than one version, and before a release

The version is read from the mod folders (`experiments/rally-NNN`), not typed in
here, so the levels follow the repository. Nothing is skipped silently: the
runner prints what it left out and why.

This tool only runs tests. It never edits them, and it does not replace the
in-game check that the rules in docs/ENGINE-RULES.md require.
"""
import argparse
import importlib
import re
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / 'tests'
REGRESSION = re.compile(r'^test_v(\d+)_regression$')


def newest_version():
    versions = []
    for folder in (ROOT / 'experiments').glob('rally-*'):
        match = re.fullmatch(r'rally-(\d+)', folder.name)
        if match and (folder / 'PlatoonSquadGenerator').is_dir():
            versions.append(int(match.group(1)))
    if not versions:
        raise SystemExit('no experiments/rally-NNN folders found')
    return max(versions)


def modules():
    return sorted(path.stem for path in TESTS.glob('test_*.py'))


def classify(level, version=None):
    """Return (run, skipped) module names for a level, with a reason per skip."""
    version = newest_version() if version is None else version
    names = modules()
    if level == 'full':
        return names, []

    guards = ('test_repository_layout', 'test_docs_and_labels', 'test_run_checks')
    current = [name for name in names if name.startswith(f'test_v{version}_')]
    if level == 'quick':
        run = current + [name for name in guards if name in names]
        skipped = [(name, f'older set; v{version} re-runs it under tests/test_v{version}_regression.py')
                   for name in names if name not in run]
        return run, skipped
    if level == 'broad':
        keep, skip = [], []
        for name in names:
            match = REGRESSION.match(name)
            if match and int(match.group(1)) != version:
                skip.append((name, f'historical re-run; v{version} contains it'))
            else:
                keep.append(name)
        return keep, skip
    # focus: the current version's own modules, minus its regression re-run, plus
    # the layout and doc guards.
    keep = [name for name in current if not REGRESSION.match(name)]
    keep += [name for name in guards if name in names]
    dropped = [(name, f'not part of v{version} focus') for name in names if name not in keep]
    return keep, dropped


def build(level, version=None, pattern=None):
    run, skipped = classify(level, version)
    if pattern:
        run = [name for name in run if re.search(pattern, name)]
        skipped = [(name, 'filtered by --match') for name, _ in skipped]
    sys.path.insert(0, str(TESTS))
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for name in run:
        # loadTestsFromModule, not FromName: a module's own load_tests() is what
        # points a historical re-run suite at the newest copy of the mod.
        # addTest, not addTests: addTests flattens the module's suite and loses
        # that wrapper, which is exactly the version pinning it exists for.
        suite.addTest(loader.loadTestsFromModule(importlib.import_module(name)))
    return suite, run, skipped


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('level', nargs='?', default='quick',
                        choices=('focus', 'quick', 'broad', 'full'))
    parser.add_argument('--match', help='only modules whose name matches this regex')
    parser.add_argument('--list', action='store_true', help='show the modules, run nothing')
    parser.add_argument('--failfast', action='store_true')
    args = parser.parse_args(argv)

    version = newest_version()
    suite, run, skipped = build(args.level, version, args.match)
    count = suite.countTestCases()
    print(f'level={args.level} newest=v{version} modules={len(run)} cases={count}')
    for name, reason in skipped:
        print(f'  left out: {name} ({reason})')
    if args.list:
        for name in run:
            print(f'  runs: {name}')
        return 0

    started = time.time()
    result = unittest.TextTestRunner(verbosity=1, failfast=args.failfast).run(suite)
    elapsed = time.time() - started
    broken = len(result.failures) + len(result.errors)
    print(f'level={args.level}: {count - len(result.skipped) - broken} ok, {len(result.skipped)} skipped, '
          f'{len(result.expectedFailures)} expected failures, {broken} broken in {elapsed:.1f}s')
    if args.level not in ('broad', 'full') and not broken:
        print('the whole suite is still due before the commit: python tools/run_checks.py full')
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
