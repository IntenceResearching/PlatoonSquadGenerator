"""Build the reproducible, explicitly preview-only FAF mod archive."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = ROOT / 'mods/legacy'
# Historical preview: generated locally, not retained as a release.
ARCHIVE = ROOT / '.cache' / 'SquadAssemblyPreview-01.zip'
FILES = [
    'SquadAssembly/mod_info.lua',
    'SquadAssembly/README.md',
    'SquadAssembly/TESTING.md',
    'SquadAssembly/lua/squad_core.lua',
    'SquadAssembly/lua/sim/preview.lua',
    'SquadAssembly/lua/ui/preview.lua',
    'SquadAssembly/hook/lua/SimCallbacks.lua',
    'SquadAssembly/hook/lua/UserSync.lua',
    'SquadAssembly/hook/lua/ui/game/gamemain.lua',
]

def main():
    ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(ARCHIVE, 'w', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(FILES):
            info = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, (SOURCE_ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    print(ARCHIVE.relative_to(ROOT))

if __name__ == '__main__':
    main()
