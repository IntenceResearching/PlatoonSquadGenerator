"""Package the separately named SquadManager build; preserve all prior archives."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from check_v84_overlay import composition, EXPECTED_OVERLAY
from package_squad_playtest import FILES, MOD_FOLDER, ROOT, SOURCE_ROOT, UID, VERSION

OVERLAY = ROOT / 'experiments/squadmanager-0.9.105/SquadManager'
ARCHIVE = ROOT / 'releases/SquadManager-0.9.105.zip'
EXTRA = {'hook/lua/SimCallbacks.lua', 'hook/lua/UserSync.lua', 'hook/lua/ui/game/gamemain.lua'}


def build(destination: Path = ARCHIVE):
    if (VERSION, UID) != (82, 'platoon_squad_generator_82'):
        raise ValueError('unexpected baseline')
    metadata = (OVERLAY / 'mod_info.lua').read_text(encoding='utf-8')
    for field in ('name = "SquadManager"', 'uid = "SquadManager"', 'version = "0.9.105"'):
        if field not in metadata.splitlines():
            raise ValueError(f'unexpected metadata: {field}')
    files = composition(SOURCE_ROOT / MOD_FOLDER, OVERLAY, FILES, EXPECTED_OVERLAY | EXTRA)
    content = {f'SquadManager/{name}': source.read_bytes() for name, source, _ in files}
    destination.parent.mkdir(parents=True, exist_ok=True)
    created = False
    try:
        with ZipFile(destination, 'x', compression=ZIP_DEFLATED, compresslevel=9) as archive:
            created = True
            for name in sorted(content):
                info = ZipInfo(name, date_time=(2026, 12, 17, 0, 0, 0))
                info.compress_type = ZIP_DEFLATED
                info.external_attr = 0o102644 << 16
                archive.writestr(info, content[name], compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(destination) as archive:
            if archive.testzip() is not None or sorted(archive.namelist()) != sorted(content):
                raise ValueError('invalid archive')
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
