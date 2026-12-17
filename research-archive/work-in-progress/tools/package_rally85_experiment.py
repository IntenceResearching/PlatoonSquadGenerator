"""Package the v85 playtest overlay, without touching v82 or prior archives.

Explicit manifest and metadata are validated before creating an archive. Existing
archives are never overwritten and no release pruning is performed.
"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_v84_overlay import composition
from package_squad_playtest import FILES, MOD_FOLDER, ROOT, SOURCE_ROOT, UID, VERSION, read_release

OVERLAY = ROOT / 'experiments/rally-85' / MOD_FOLDER
ARCHIVE = ROOT / 'releases/PlatoonSquadGenerator-85.zip'


def build(destination: Path = ARCHIVE):
    if (VERSION, UID) != (82, 'platoon_squad_generator_82'):
        raise ValueError('v85 experiment requires the v82 baseline')
    if read_release(OVERLAY / 'mod_info.lua') != (85, 'platoon_squad_generator_85'):
        raise ValueError('unexpected v85 version or UID')
    files = composition(SOURCE_ROOT / MOD_FOLDER, OVERLAY, FILES)
    # Read everything before opening the destination, so failed preflight never
    # leaves a partial archive. The 'x' mode protects existing archives.
    content = {f'{MOD_FOLDER}/{name}': source.read_bytes() for name, source, _ in files}
    destination.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with ZipFile(destination, 'x', compression=ZIP_DEFLATED, compresslevel=9) as archive:
            created = True
            for name in sorted(content):
                info = ZipInfo(name, date_time=(2026, 12, 13, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, content[name], compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(destination) as archive:
            if archive.testzip() is not None or sorted(archive.namelist()) != sorted(content):
                raise ValueError('invalid v85 archive')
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
