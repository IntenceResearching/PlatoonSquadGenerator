"""Reproducible standalone Platoon Squad Generator archive; no preview dependency."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'PlatoonSquadGenerator-03.zip'
FILES = [
    'SquadAssemblyPlaytest/mod_info.lua',
    'SquadAssemblyPlaytest/README.md',
    'SquadAssemblyPlaytest/lua/runtime.lua',
    'SquadAssemblyPlaytest/lua/service.lua',
    'SquadAssemblyPlaytest/lua/ui.lua',
    'SquadAssemblyPlaytest/hook/lua/SimCallbacks.lua',
    'SquadAssemblyPlaytest/hook/lua/UserSync.lua',
    'SquadAssemblyPlaytest/hook/lua/ui/game/gamemain.lua',
]


def main():
    with ZipFile(ARCHIVE, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(FILES):
            info = ZipInfo(name, date_time=(2026, 12, 13, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (ROOT / name).read_bytes(),
                             compress_type=ZIP_DEFLATED, compresslevel=9)
    print(ARCHIVE.relative_to(ROOT))


if __name__ == '__main__':
    main()
