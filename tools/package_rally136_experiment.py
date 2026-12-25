"""Package the v136 overlay (squads of the available levels) without touching other ZIPs.

The archive is built from the reviewed v82 baseline plus an explicit overlay:
sixteen changed files, five of them additive lua modules (chain diagnostics,
composition, perf, succession, and the SimSync focus hook). The composition is
validated before the destination is opened, and an existing archive is never
overwritten. This tool does not build, merge or publish a release; it only
produces `releases/PlatoonSquadGenerator-136.zip`.
"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_v84_overlay import tree_files
from package_squad_playtest import FILES as BASE_FILES, MOD_FOLDER, ROOT, SOURCE_ROOT, read_release

VERSION = 136
UID = 'platoon_squad_generator_136'

ADDITIVE = ['lua/chain_diagnostics.lua', 'lua/composition.lua', 'lua/perf.lua', 'lua/succession.lua',
            'hook/lua/SimSync.lua']
OVERLAY_FILES = {
    'README.md',
    'mod_info.lua',
    'hook/lua/SimCallbacks.lua',
    'hook/lua/SimSync.lua',
    'hook/lua/sim/Unit.lua',
    'lua/chain_diagnostics.lua',
    'lua/composition.lua',
    'lua/factory_counters.lua',
    'lua/localization.lua',
    'lua/map_markers.lua',
    'lua/perf.lua',
    'lua/route_diagnostics.lua',
    'lua/runtime.lua',
    'lua/service.lua',
    'lua/succession.lua',
    'lua/ui.lua',
}
FILES = BASE_FILES + [f'{MOD_FOLDER}/{name}' for name in ADDITIVE]
OVERLAY = ROOT / 'experiments/rally-136' / MOD_FOLDER
ARCHIVE = ROOT / 'releases' / f'PlatoonSquadGenerator-{VERSION}.zip'


def compose(base, overlay, names, overlay_files, additive):
    """Return (name, path, origin) for the exact reviewed composition."""
    expected = set()
    for name in names:
        if not name.startswith(MOD_FOLDER + '/') or name in expected:
            raise ValueError(f'noncanonical or duplicate package path: {name}')
        expected.add(name[len(MOD_FOLDER) + 1:])
    baseline = tree_files(base)
    changed = tree_files(overlay)
    missing_additive = expected - baseline - set(additive)
    if missing_additive:
        raise ValueError(f'additive file is not in the manifest: {sorted(missing_additive)}')
    if baseline | set(additive) != expected:
        raise ValueError(f'baseline/manifest mismatch: missing={sorted(expected - baseline - set(additive))}, '
                         f'extra={sorted(baseline | set(additive) - expected)}')
    if changed != overlay_files:
        raise ValueError(f'overlay mismatch: expected={sorted(overlay_files)}, actual={sorted(changed)}')
    if not changed <= expected:
        raise ValueError(f'overlay file outside the manifest: {sorted(changed - expected)}')
    return [(name, (overlay if name in changed else base) / name,
             'overlay' if name in changed else 'base') for name in sorted(expected)]


def build(destination: Path = ARCHIVE):
    if read_release(SOURCE_ROOT / MOD_FOLDER / 'mod_info.lua') != (82, 'platoon_squad_generator_82'):
        raise ValueError('the v136 experiment requires the v82 baseline')
    if read_release(OVERLAY / 'mod_info.lua') != (VERSION, UID):
        raise ValueError('unexpected v136 version or UID')
    files = compose(SOURCE_ROOT / MOD_FOLDER, OVERLAY, FILES, OVERLAY_FILES, ADDITIVE)
    # Read every payload before opening the destination: a failed preflight must
    # never leave a partial archive, and 'x' mode protects existing archives.
    content = {f'{MOD_FOLDER}/{name}': source.read_bytes() for name, source, _ in files}
    destination.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with ZipFile(destination, 'x', compression=ZIP_DEFLATED, compresslevel=9) as archive:
            created = True
            for name in sorted(content):
                info = ZipInfo(name, date_time=(2026, 12, 24, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                info.external_attr = 0o102644 << 16
                archive.writestr(info, content[name], compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(destination) as archive:
            if archive.testzip() is not None or sorted(archive.namelist()) != sorted(content):
                raise ValueError('invalid v136 archive')
            for name, data in content.items():
                if archive.read(name) != data:
                    raise ValueError(f'archive mismatch: {name}')
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return destination


if __name__ == '__main__':
    print(build())
