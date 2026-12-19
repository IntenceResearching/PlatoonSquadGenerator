"""Inspect the v84 overlay composition; this tool does not create an archive.

The checked file set is the current v82 packager's explicit manifest. Any new
or missing file requires review instead of being silently included or omitted.
"""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
FOLDER = 'PlatoonSquadGenerator'
EXPECTED_OVERLAY = frozenset({
    'README.md', 'mod_info.lua', 'lua/runtime.lua', 'lua/ui.lua', 'lua/localization.lua',
})


def tree_files(directory):
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError(f'not a real directory: {directory}')
    result = set()
    for path in directory.rglob('*'):
        if path.is_symlink():
            raise ValueError(f'symlinks are not allowed: {path}')
        if path.is_file():
            result.add(path.relative_to(directory).as_posix())
        elif not path.is_dir():
            raise ValueError(f'unsupported filesystem entry: {path}')
    return result


def composition(base, overlay, names, expected_overlay=EXPECTED_OVERLAY, additive_overlay=frozenset()):
    """Return (relative name, selected path, origin) after exact set checks.

    additive_overlay is an explicit versioned exception for new files which
    have no v82 baseline counterpart.  Existing callers retain the strict
    baseline == manifest check by default.
    """
    expected = set()
    for name in names:
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or len(path.parts) < 2 or path.parts[0] != FOLDER:
            raise ValueError(f'invalid package path: {name}')
        relative = PurePosixPath(*path.parts[1:]).as_posix()
        if name != f'{FOLDER}/{relative}' or relative in expected:
            raise ValueError(f'noncanonical or duplicate package path: {name}')
        expected.add(relative)
    baseline = tree_files(base)
    changed = tree_files(overlay)
    additive = set(additive_overlay)
    if not additive <= expected or not additive <= set(expected_overlay):
        raise ValueError(f'invalid additive overlay: {sorted(additive)}')
    baseline_expected = expected - additive
    if baseline != baseline_expected:
        raise ValueError(f'baseline/manifest mismatch: missing={sorted(baseline_expected-baseline)}, extra={sorted(baseline-baseline_expected)}')
    if changed != set(expected_overlay) or not changed <= expected or not additive <= changed:
        raise ValueError(f'overlay mismatch: expected={sorted(expected_overlay)}, actual={sorted(changed)}')
    return [(name, (overlay if name in changed else base) / name,
             'overlay' if name in changed else 'base') for name in sorted(expected)]


def main():
    spec = importlib.util.spec_from_file_location('v82_packager', ROOT / 'tools/package_squad_playtest.py')
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    if (pack.VERSION, pack.UID) != (82, 'platoon_squad_generator_82'):
        raise ValueError('unexpected base version/UID; review compatibility before using v84 overlay')
    overlay = ROOT / 'experiments/rally-84' / FOLDER
    version, uid = pack.read_release(overlay / 'mod_info.lua')
    if (version, uid) != (84, 'platoon_squad_generator_84'):
        raise ValueError('unexpected overlay version/UID')
    files = composition(ROOT / 'mods/current' / FOLDER, overlay, pack.FILES)
    print('EXPERIMENTAL PREFLIGHT ONLY: no archive was produced; gameplay is not validated.')
    for name, path, origin in files:
        print(f'{sha256(path.read_bytes()).hexdigest()}  {origin:7}  {FOLDER}/{name}')
    print(f'{len(files)} files; {sum(origin == "overlay" for _, _, origin in files)} overlay, '
          f'{sum(origin == "base" for _, _, origin in files)} base')


if __name__ == '__main__':
    main()
