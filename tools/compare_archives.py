"""Compare two release archives by contents, not by compressed bytes.

The committed build and a fresh rebuild must contain the same files with the
same bytes. Their archive bytes can still differ: deflate output depends on the
zlib version of the machine that runs the packager, while the mod itself does
not. Comparing decompressed contents keeps the check meaningful on any runner.

Usage: python tools/compare_archives.py COMMITTED REBUILT
"""
from pathlib import Path
import sys
from zipfile import ZipFile


def contents(path):
    with ZipFile(path) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def differences(committed, rebuilt):
    """Return human-readable differences between two archives."""
    problems = []
    for name in sorted(set(committed) - set(rebuilt)):
        problems.append(f'only in committed archive: {name}')
    for name in sorted(set(rebuilt) - set(committed)):
        problems.append(f'only in rebuilt archive: {name}')
    for name in sorted(set(committed) & set(rebuilt)):
        if committed[name] != rebuilt[name]:
            problems.append(f'different contents: {name}')
    return problems


def main(argv):
    if len(argv) != 3:
        raise SystemExit('usage: compare_archives.py COMMITTED REBUILT')
    committed_path, rebuilt_path = (Path(arg) for arg in argv[1:])
    committed, rebuilt = contents(committed_path), contents(rebuilt_path)
    problems = differences(committed, rebuilt)
    if not problems:
        print(f'{committed_path} and {rebuilt_path}: {len(committed)} files, identical contents')
        return 0
    print(f'Archive contents differ ({committed_path} vs {rebuilt_path}):')
    for problem in problems:
        print('  ' + problem)
    return 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
