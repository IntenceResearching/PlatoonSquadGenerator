"""Package (or verify) the v160 overlay: v159 plus the area sweep.

The archive is composed from the reviewed v82 baseline plus an explicit overlay of
the same twenty files as v159; no module is added or removed.

v160 closes the rest of TRAJECTORY.md 11.3 -- the area the sweep walks:

* the area is ours: a circle around the first point of each managed squad's own
  trajectory route, or around its rally while it has no route, with the radius a
  parameter of the model (`experimentalScanRadius`, `experimental.lua`);
* a player-placed zone still wins, and it is the only shape the player chose;
* an experimental standing inside the area is identified without being idle, and
  the word that identified it (`trajectory`, `rally`, `zone`, `idle`) travels with
  the registry entry;
* the queue is read again immediately before the merge and before the wave order:
  a machine the player ordered since the scan is his;
* `experimental_candidate` is logged before the registry or the order acts on it
  (E-19), with `in_area`, `source`, `d` and `areas`.

`build` never overwrites an archive; `verify` re-composes the payload and compares
it with the existing `releases/PlatoonSquadGenerator-159.zip` byte for byte. This
tool does not build a release, merge or publish anything.
"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_v84_overlay import tree_files
from package_squad_playtest import FILES as BASE_FILES, MOD_FOLDER, ROOT, SOURCE_ROOT, read_release
from package_rally136_experiment import ADDITIVE as ADDITIVE136, compose

# v142 ships everything v136 added plus the v141 and v142 modules.
ADDITIVE = ADDITIVE136 + ['lua/experimental.lua', 'lua/heavy.lua', 'lua/sacu.lua', 'lua/trajectory.lua']

VERSION = 160
UID = 'platoon_squad_generator_160'

OVERLAY_FILES = {
    'README.md',
    'mod_info.lua',
    'hook/lua/SimCallbacks.lua',
    'hook/lua/SimSync.lua',
    'hook/lua/sim/Unit.lua',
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
                info = ZipInfo(name, date_time=(2026, 12, 27, 0, 0, 0))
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
    """The published archive must equal the composed payload; never rewrite it."""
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
