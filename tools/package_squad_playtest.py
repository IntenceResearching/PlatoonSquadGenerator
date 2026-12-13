"""Build one permanent mod folder; release version comes from mod_info.lua."""
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
MOD_FOLDER = 'PlatoonSquadGenerator'
MOD_DIR = ROOT / MOD_FOLDER


def read_release(metadata_path=MOD_DIR / 'mod_info.lua'):
    """Read literal release fields without executing Lua during packaging."""
    source = metadata_path.read_text(encoding='utf-8')
    version = re.search(r'^version\s*=\s*([1-9][0-9]*)\s*$', source, re.MULTILINE)
    uid = re.search(r'^uid\s*=\s*"([^"\n]+)"\s*$', source, re.MULTILINE)
    if not version or not uid:
        raise ValueError('mod_info.lua must define a positive integer version and a literal uid')
    version = int(version.group(1))
    if uid.group(1) != f'platoon_squad_generator_{version:02d}':
        raise ValueError('uid must match the version: platoon_squad_generator_NN')
    return version, uid.group(1)


VERSION, UID = read_release()
ARCHIVE = ROOT / f'{MOD_FOLDER}-{VERSION:02d}.zip'
FILES = [f'{MOD_FOLDER}/{name}' for name in (
    'mod_info.lua',
    'LICENSE',
    'README.md',
    'lua/runtime.lua',
    'lua/service.lua',
    'lua/ui.lua',
    'lua/localization.lua',
    'lua/map_markers.lua',
    'lua/factory_counters.lua',
    'hook/lua/SimCallbacks.lua',
    'hook/lua/UserSync.lua',
    'hook/lua/ui/game/gamemain.lua',
)]


def main():
    # Same standard MIT terms, distinct display identities for repo and mod.
    marker = 'Permission is hereby granted'
    repo_license = (ROOT / 'LICENSE').read_text(encoding='utf-8')
    mod_license = (MOD_DIR / 'LICENSE').read_text(encoding='utf-8')
    if marker not in repo_license or marker not in mod_license or (
        repo_license.split(marker, 1)[1] != mod_license.split(marker, 1)[1]
    ):
        raise ValueError('Repository and mod LICENSE must use the same standard MIT terms')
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
