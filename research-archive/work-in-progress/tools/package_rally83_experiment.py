"""Package the isolated rally-83 experiment on the v82 asset baseline.

This does not run the normal release-pruning step or modify the current mod.
"""
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from package_squad_playtest import ROOT, SOURCE_ROOT, FILES, read_release

OVERRIDE = ROOT / 'experiments/rally-83'
VERSION, UID = read_release(OVERRIDE / 'PlatoonSquadGenerator/mod_info.lua')
assert VERSION == 83
ARCHIVE = ROOT / 'releases' / f'PlatoonSquadGenerator-{VERSION:02d}.zip'


def main():
    with ZipFile(ARCHIVE, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(FILES):
            source = OVERRIDE / name
            if not source.is_file():
                source = SOURCE_ROOT / name
            info = ZipInfo(name, date_time=(2026, 12, 13, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    print(ARCHIVE.relative_to(ROOT))


if __name__ == '__main__':
    main()
