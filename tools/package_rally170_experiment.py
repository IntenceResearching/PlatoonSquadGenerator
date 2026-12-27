"""Package (or verify) the v170 overlay: the picker hides with its sub-tab.

The archive is composed from the reviewed v82 baseline plus the same twenty files
as v164; no module is added or removed.

v170 fixes the crash the player hit on the Trajectory tab.v170 hides the six cells of the picker together with the rest of the picker.
v167 gave the picker its own cells (three experimentals, five squads, the selector
strip) and registered only the strip under the pick sub-tab, so the cells stayed
visible on every sub-tab: on "Точки" they drew themselves over the add/remove row,
on "Зона" over the sweep and the merge rows. That is the owner's second screenshot,
with empty cells and "Точка" on one another.

`S.trajectorySubControls.pick` now lists the strip and all six cells, so `SubVisible`
hides them together. `tests/test_v170_render.py` boots the shipped panel and requires
no two visible controls to overlap on any of the four sub-tabs; on v169 the same test
finds two overlaps on "Точки" and seventeen on "Зона".


Old description follows: tags, honest skips, a budgeted pass.

The archive is composed from the reviewed v82 baseline plus the same twenty files
as v163; no module is added or removed.

v164 finishes everything on the TODO list that could be written as code before the
next playtest:

* passability stays tag-only (owner: "никаких блюпринтов, в игре есть тэги под
  конкретные возможности проходимости") -- `Module.Tags` hands `Categories` and
  `Physics.MotionType` to the log, and the shoreline is sampled at the unit's own
  `Footprint` instead of `Radius=0`;
* a finished unit the ledger does not claim, and `collect=false`, now write
  `unit_skipped`; `member_dropped reason=keep_pass` names the units it drops;
* the group pass is budgeted (`GROUP_SCAN_BUDGET`) and reports `groups_budget`;
* the panel says "вода, «Море» выкл" when a trajectory crosses water with the sea
  filter off (TRAJECTORY.md 12.2): the refusal itself is unchanged.

`build` never overwrites an archive; `verify` re-composes the payload and compares
it with the existing `releases/PlatoonSquadGenerator-170.zip` byte for byte. This
tool does not build a release, merge or publish anything.
"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_v84_overlay import tree_files
from package_squad_playtest import FILES as BASE_FILES, MOD_FOLDER, ROOT, SOURCE_ROOT, read_release
from package_rally136_experiment import ADDITIVE as ADDITIVE136, compose

# v142 ships everything v136 added plus the v141 and v142 modules.
ADDITIVE = ADDITIVE136 + ['lua/experimental.lua', 'lua/heavy.lua', 'lua/sacu.lua', 'lua/trajectory.lua']

VERSION = 170
UID = 'platoon_squad_generator_170'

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
