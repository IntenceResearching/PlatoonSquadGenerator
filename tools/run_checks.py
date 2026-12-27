"""Run the test suite at the level the moment calls for.

The suite is 11.7k cases and, run module by module, takes about 15 minutes. Almost
all of that is repetition: `tests/test_v<NNN>_regression.py` re-runs every older set
against a newer copy of the mod, and there are 28 of them, each ~20 s. Every new
version adds one more copy of everything, so the whole suite grows quadratically
(~1.3x per release) while the newest re-run already contains every older one.

Five levels, none of them silent about what it leaves out:

    focus  ~1 s    the newest version's own modules plus the layout and doc
                   guards: for a typo or a text change
    quick  ~40 s   focus plus the newest version's regression re-run -- every
                   older set against the current code. The default, and the loop
                   while writing code: it is what catches a broken runtime.
    broad  ~2.5 min quick plus every module that is not a historical regression
                   re-run: the older one-off sets (UI, fixtures, integration)
    full   ~2.5 min every module in `tests/` exactly once against the current
                   code: `broad`, which already includes the newest re-run, plus
                   nothing else. This is the "before the commit" run.
    audit  ~16 min  full plus every historical regression re-run, each against the
                   tree of its own version. Only needed when the regression chain
                   itself or an old overlay changes: it answers "does v143 still
                   pass v143's checks", which no current-code run can answer.
                   ~7 min with `--jobs 2`, and each module counts once.

The version is read from the mod folders (`experiments/rally-NNN`), not typed in
here, so the levels follow the repository. `--jobs N` (or `--shard I/N`) splits the
module list across processes or CI machines; `tests/test_run_checks.py` proves the
shards are disjoint and together cover the level.

This tool only runs tests. It never edits them, and it does not replace the
in-game check that the rules in docs/ENGINE-RULES.md require.
"""
import argparse
import importlib
import os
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
    if level == 'audit':
        return names, []

    guards = ('test_repository_layout', 'test_docs_and_labels', 'test_run_checks')
    current = [name for name in names if name.startswith(f'test_v{version}_')]

    def older_regression(name):
        match = REGRESSION.match(name)
        return match is not None and int(match.group(1)) != version

    if level == 'quick':
        run = current + [name for name in guards if name in names]
        skipped = [(name, f'older set; v{version} re-runs it under tests/test_v{version}_regression.py')
                   for name in names if name not in run]
        return run, skipped
    if level in ('broad', 'full'):
        # `broad` and `full` are the same run: every module once against the
        # current code. A historical re-run is the only kind of module that
        # would add repetition instead of coverage, and the newest re-run
        # already contains it. Kept as two names because the level names are
        # quoted in the docs and in the commit rule.
        keep, skip = [], []
        for name in names:
            if older_regression(name):
                skip.append((name, f'historical re-run; v{version} contains it (level=audit runs it)'))
            else:
                keep.append(name)
        return keep, skip
    # focus: the current version's own modules, minus its regression re-run, plus
    # the layout and doc guards.
    keep = [name for name in current if not REGRESSION.match(name)]
    keep += [name for name in guards if name in names]
    dropped = [(name, f'not part of v{version} focus') for name in names if name not in keep]
    return keep, dropped


def lua50_note():
    """One line when the engine-version checks are about to be skipped.

    `Lua50Tests` and the stock-Lua modules run only when `LUA50` names a Lua 5.0
    binary. Without it the suite is green while the one thing the game must do --
    parse the files -- is unchecked: that is how a `%` operator shipped in
    `ui.lua` from v143 to v157 and nobody saw a red run.
    """
    if os.environ.get('LUA50'):
        return None
    return ('note: LUA50 is not set -- the Lua 5.0 (engine) checks are skipped. '
            'A green run here does not mean the game will load the files.')


def shard(names, spec):
    """Split the module list into `I/N` (1-based), round-robin so shards balance.

    Round-robin over the alphabetical list mixes heavy and light modules; a
    contiguous split would put every `test_v1xx_*` in one shard. Order is restored
    inside a shard, so the output still reads top to bottom.
    """
    match = re.fullmatch(r'(\d+)/(\d+)', spec or '')
    if not match:
        raise SystemExit(f'--shard wants I/N, got {spec!r}')
    index, total = int(match.group(1)), int(match.group(2))
    if not 1 <= index <= total:
        raise SystemExit(f'--shard {spec}: I must be between 1 and N')
    picked = set(names[index - 1::total])
    return [name for name in names if name in picked]


def build(level, version=None, pattern=None, shard_spec=None):
    run, skipped = classify(level, version)
    if pattern:
        run = [name for name in run if re.search(pattern, name)]
        skipped = [(name, 'filtered by --match') for name, _ in skipped]
    if shard_spec:
        kept = shard(run, shard_spec)
        skipped = [(name, 'another --shard') for name in run if name not in kept] + skipped
        run = kept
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
                        choices=('focus', 'quick', 'broad', 'full', 'audit'))
    parser.add_argument('--match', help='only modules whose name matches this regex')
    parser.add_argument('--shard', help='run only shard I/N of the chosen level, e.g. 2/4')
    parser.add_argument('--jobs', type=int, help='run the modules in this many parallel '
                                                 'processes, one module at a time')
    parser.add_argument('--slowest', type=int, default=0,
                        help='with --jobs, also print the N slowest modules')
    parser.add_argument('--list', action='store_true', help='show the modules, run nothing')
    parser.add_argument('--failfast', action='store_true')
    args = parser.parse_args(argv)

    version = newest_version()
    if args.jobs and args.shard:
        parser.error('--jobs and --shard are two ways to split the same run; pick one')
    if args.jobs:
        return run_parallel(args, version)
    suite, run, skipped = build(args.level, version, args.match, args.shard)
    count = suite.countTestCases()
    print(f'level={args.level} newest=v{version} modules={len(run)} cases={count}')
    for name, reason in skipped:
        print(f'  left out: {name} ({reason})')
    if args.list:
        for name in run:
            print(f'  runs: {name}')
        return 0

    started = time.time()
    note = lua50_note()
    if note:
        print(note)
    result = unittest.TextTestRunner(verbosity=1, failfast=args.failfast).run(suite)
    elapsed = time.time() - started
    broken = len(result.failures) + len(result.errors)
    print(f'level={args.level}: {count - len(result.skipped) - broken} ok, {len(result.skipped)} skipped, '
          f'{len(result.expectedFailures)} expected failures, {broken} broken in {elapsed:.1f}s')
    if args.level not in ('broad', 'full', 'audit') and not broken:
        print('the whole suite is still due before the commit: python tools/run_checks.py full')
    return 0 if result.wasSuccessful() else 1


COUNT = re.compile(r'^Ran (\d+) tests? in ', re.MULTILINE)
STATUS = re.compile(r'^(OK|FAILED)\s*(?:\((.*)\))?$', re.MULTILINE)


def _counts(output):
    """Read one module's tail: (ran, skipped, expected, broken) or None.

    A child that dies on import prints no summary, and the caller then treats the
    module as broken rather than guessing zeros.
    """
    ran = COUNT.search(output)
    status = STATUS.search(output)
    if not ran or not status:
        return None
    detail = status.group(2) or ''
    skipped = expected = broken = 0
    for part in detail.split(','):
        if '=' not in part:  # unittest prints "expected failures=2" with a space
            continue
        name, value = part.split('=', 1)
        name, value = name.strip(), value.strip()
        if not value.isdigit():
            continue
        value = int(value)
        if name == 'skipped':
            skipped = value
        elif 'expected' in name:
            expected = value
        elif name in ('failures', 'errors'):
            broken += value
    return int(ran.group(1)), skipped, expected, broken


def run_parallel(args, version):
    """`--jobs N`: one child process per module, N at a time, a queue in between.

    A static shard split cannot balance this suite: a module takes 0.01 s or 20 s
    depending on how much Lua it loads, and the alphabetical order mixes them, so
    four equal shards came out 21 s to 85 s. A queue hands the next module to the
    first free process, and every process keeps working until the list is empty.

    Each child is `run_checks.py <level> --match '^<module>$'`, so it carries the
    module's own loader, its version pinning and its setup. The parent sums the
    children's summaries and prints a child's output in full only when it broke;
    an unreadable summary counts as broken, never as a pass.
    """
    import subprocess
    from concurrent.futures import ThreadPoolExecutor

    names, _ = classify(args.level, version)
    if args.match:
        names = [name for name in names if re.search(args.match, name)]
    jobs = max(1, int(args.jobs))
    started = time.time()
    print(f'level={args.level} newest=v{version} modules={len(names)} jobs={jobs}')
    note = lua50_note()
    if note:
        print(note)

    def one(name):
        command = [sys.executable, str(Path(__file__).resolve()), args.level,
                   '--match', f'^{name}$']
        if args.failfast:
            command.append('--failfast')
        began = time.time()
        child = subprocess.run(command, cwd=str(ROOT), stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        return name, child.returncode, child.stdout, time.time() - began

    totals = {'ran': 0, 'skipped': 0, 'expected': 0, 'broken': 0}
    broken_modules = []
    spent = []
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for name, code, output, seconds in pool.map(one, names):
            spent.append((seconds, name))
            counted = _counts(output)
            if counted is None or code:
                broken_modules.append((name, code, output))
                if counted:
                    totals['ran'] += counted[0]
                    totals['skipped'] += counted[1]
                    totals['expected'] += counted[2]
                    totals['broken'] += counted[3]
                continue
            ran, skipped, expected, broken = counted
            totals['ran'] += ran
            totals['skipped'] += skipped
            totals['expected'] += expected
            totals['broken'] += broken
    for name, code, output in broken_modules:
        print(f'--- {name} (exit {code}) ---')
        print(output.rstrip())
    if args.slowest:
        for seconds, name in sorted(spent, reverse=True)[:args.slowest]:
            print(f'  slow: {seconds:7.1f}s {name}')
    print(f'level={args.level}: {totals["ran"] - totals["skipped"] - totals["broken"]} ok, '
          f'{totals["skipped"]} skipped, {totals["expected"]} expected failures, '
          f'{totals["broken"]} broken in {time.time() - started:.1f}s '
          f'({len(names)} modules, {jobs} jobs)')
    return 0 if not broken_modules and not totals['broken'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
