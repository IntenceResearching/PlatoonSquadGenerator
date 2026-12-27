"""Package (or verify) the v162 overlay: v161 plus the owner decisions.

The archive is composed from the reviewed v82 baseline plus the same twenty files
as v161; no module is added or removed.

v162 records the owner's four answers of 2026-12-27 (`docs/design/TRAJECTORY.md`
sections 3.1, 11.5.2 and 12) and makes the code say them:

* `HEAVY_OVERRIDE` -- "никаких блюпринтов": no hand-pinned weight, the formula
  decides; the empty table stays only as the seam older tests use;
* anti-air is ONE squad for the whole group (`experimental.lua`: `GroupOrder`);
  the wave promotes the best anti-air squad, everything after it is ordered by
  weight, and a second squad with anti-air gains nothing;
* `Precise Group` keeps the factory route "на потом": a trajectory never writes the
  group's own route, so switching it off brings the group back;
* the cheap-amphibious 0.5 correction applies to T2 only, which the code already
  did and a test now pins.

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

VERSION = 162
UID = 'platoon_squad_generator_162'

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
