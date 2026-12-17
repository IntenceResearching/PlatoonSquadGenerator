"""Run tests with v88 substituted in a temporary copy, never a release build.

Default: only the runtime is replaced; UI and metadata remain from v82.
--full-overlay: replace all five checked overlay files on the v82 base.
Some tests explicitly load other versions instead of mods/current in both modes.
Install tests/requirements.txt, pytest, and pytest-subtests before running.
"""
from pathlib import Path
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    args = sys.argv[1:]
    full_overlay = '--full-overlay' in args
    args = [arg for arg in args if arg != '--full-overlay']
    with tempfile.TemporaryDirectory(prefix='psg-v88-substitution-') as temp:
        work = Path(temp) / 'repo'
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(
            '.git', '.cache', '.venv', '__pycache__', '.pytest_cache',
            'game_28263638.log', '*.pyc'))
        # Historical v82/v83 archive tests must compare with the original v82
        # sources, not the copy about to be overwritten by this diagnostic.
        # Keep a separate temporary snapshot; it is not a v88 release or ZIP.
        spec = importlib.util.spec_from_file_location('v82_packager', work / 'tools/package_squad_playtest.py')
        pack = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pack)
        if (pack.VERSION, pack.UID) != (82, 'platoon_squad_generator_82'):
            raise ValueError('substitution diagnostic requires the verified v82 metadata baseline')
        baseline = Path(temp) / 'v82-release-baseline'
        shutil.copytree(work / 'mods/current', baseline)
        if pack.read_release(baseline / 'PlatoonSquadGenerator/mod_info.lua') != (82, 'platoon_squad_generator_82'):
            raise ValueError('v82 historical test baseline has unexpected metadata')
        if full_overlay:
            from check_v84_overlay import composition, EXPECTED_OVERLAY
            base = work / 'mods/current/PlatoonSquadGenerator'
            overlay = work / 'experiments/rally-88/PlatoonSquadGenerator'
            if (pack.VERSION, pack.UID) != (82, 'platoon_squad_generator_82'):
                raise ValueError('full-overlay diagnostic requires the verified v82 metadata baseline')
            if pack.read_release(overlay / 'mod_info.lua') != (88, 'platoon_squad_generator_88'):
                raise ValueError('full-overlay diagnostic requires v88 metadata')
            for name, selected, origin in composition(base, overlay, pack.FILES, EXPECTED_OVERLAY | {'hook/lua/SimCallbacks.lua'}):
                if origin == 'overlay':
                    shutil.copyfile(selected, base / name)
        else:
            mod = Path('PlatoonSquadGenerator/lua/runtime.lua')
            shutil.copyfile(work / 'experiments/rally-88' / mod,
                            work / 'mods/current' / mod)
        env = os.environ.copy()
        env['PSG_TEST_V82_SOURCE_ROOT'] = str(baseline)
        if full_overlay:
            env['PSG_TEST_FULL_OVERLAY'] = '1'
            env['PSG_TEST_SUBSTITUTED_VERSION'] = '88'
        else:
            env.pop('PSG_TEST_FULL_OVERLAY', None)
        # Resolve relative entries before changing cwd to the isolated checkout.
        pythonpath = [str((ROOT / entry).resolve()) if not Path(entry).is_absolute()
                      else entry for entry in env.get('PYTHONPATH', '').split(os.pathsep) if entry]
        env['PYTHONPATH'] = os.pathsep.join([str(work / 'tests'), *pythonpath])
        return subprocess.call([sys.executable, '-m', 'pytest', '-q', '--tb=short',
                                *args], cwd=work, env=env)


if __name__ == '__main__':
    sys.exit(main())
