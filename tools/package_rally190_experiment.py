"""Compose or verify the v190 overlay without changing an existing archive.

The payload is the reviewed v82 baseline plus the explicit rally-190 overlay.
v190 keeps the v189 manifest and changes three files of it, ``lua/runtime.lua``,
``mod_info.lua`` and the manual ``README.md``: the lone-SACU rule of v157 (``lua/sacu.lua``,
TRAJECTORY.md 10) runs for the first time.  Until v189 ``TickSacu`` returned
on its first line for every group, because it read the batch counter
``g.sent`` (0 from creation, and a number is true in Lua) as a flag; the
target's ``sent`` flag had the same reading.  The pass now starts the walk
from the cell or on the way to it, treats a squad of one unit by plan as the
lone one, never sends a SACU to another lone gate, and the place a SACU brings
into a squad's composition lives exactly as long as the unit is tracked.
Tests build a temporary candidate with ``build(destination)``; the default
``ARCHIVE`` is only the eventual release destination and is not touched by those
tests. No archive is overwritten.
"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from package_squad_playtest import FILES as BASE_FILES, MOD_FOLDER, ROOT, SOURCE_ROOT, read_release
from package_rally136_experiment import ADDITIVE as ADDITIVE136, compose

ADDITIVE = ADDITIVE136 + ['lua/experimental.lua', 'lua/heavy.lua', 'lua/sacu.lua', 'lua/trajectory.lua']
VERSION = 190
UID = 'platoon_squad_generator_190'

OVERLAY_FILES = {
    'README.md',
    'mod_info.lua',
    'hook/lua/SimCallbacks.lua',
    'hook/lua/SimSync.lua',
    'hook/lua/UserSync.lua',
    'hook/lua/sim/Unit.lua',
    'hook/lua/ui/game/gamemain.lua',
    'lua/chain_diagnostics.lua',
    'lua/composition.lua',
    'lua/factory_counters.lua',
    'lua/experimental.lua',
    'lua/heavy.lua',
    'lua/trajectory.lua',
    'lua/sacu.lua',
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
OVERLAY = ROOT / f'experiments/rally-{VERSION}' / MOD_FOLDER
ARCHIVE = ROOT / 'releases' / f'PlatoonSquadGenerator-{VERSION}.zip'


def payload():
    if read_release(SOURCE_ROOT / MOD_FOLDER / 'mod_info.lua') != (82, 'platoon_squad_generator_82'):
        raise ValueError(f'the v{VERSION} experiment requires the v82 baseline')
    if read_release(OVERLAY / 'mod_info.lua') != (VERSION, UID):
        raise ValueError(f'unexpected v{VERSION} version or UID')
    files = compose(SOURCE_ROOT / MOD_FOLDER, OVERLAY, FILES, OVERLAY_FILES, ADDITIVE)
    return {f'{MOD_FOLDER}/{name}': source.read_bytes() for name, source, _ in files}


def build(destination: Path = ARCHIVE):
    content = payload()
    destination.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with ZipFile(destination, 'x', compression=ZIP_DEFLATED, compresslevel=9) as archive:
            created = True
            for name in sorted(content):
                info = ZipInfo(name, date_time=(2026, 12, 31, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                info.external_attr = 0o102644 << 16
                archive.writestr(info, content[name], compress_type=ZIP_DEFLATED, compresslevel=9)
        verify(destination)
    except BaseException:
        if created:
            destination.unlink(missing_ok=True)
        raise
    return destination


def verify(archive: Path = ARCHIVE):
    """Compare an archive with the current composed payload; never rewrite it."""
    if not archive.exists():
        raise FileNotFoundError(f'no archive to verify: {archive}')
    content = payload()
    with ZipFile(archive) as existing:
        if existing.testzip() is not None:
            raise ValueError(f'corrupt archive: {archive}')
        if sorted(existing.namelist()) != sorted(content):
            raise ValueError(f'entry list mismatch: {sorted(set(existing.namelist()) ^ set(content))}')
        for name, data in content.items():
            if existing.read(name) != data:
                raise ValueError(f'archive mismatch: {name}')
    return archive


if __name__ == '__main__':
    print(verify() if ARCHIVE.exists() else build())
