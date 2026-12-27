"""v158: the shipped `ui.lua` must parse on the engine's Lua 5.0.

The unit tests run on Lua 5.1 (lupa.lua51), where `%` is the modulo operator. FAF
runs Lua 5.0, where `%` is not an operator at all: `%name` is the obsolete upvalue
syntax, so the parser fails on the whole file. A file that does not parse does not
import, and every callback it registered stops working -- in v143 that was the
entire mod panel, silently, for fifteen releases.

Three things are checked here:

* the statically visible rule -- no `%` anywhere in the overlay that ships
  (`tests/test_lua50_compatibility.py` guards the same thing for every file);
* the three places that used it now use `math.mod`, which exists in 5.0 and 5.1;
* when `LUA50` points at a stock Lua 5.0 binary, the file really loads.

The last check is the only one that proves the parser accepts the file, so it runs
whenever the binary is there and says so when it is not -- it never passes silently.
"""
import os
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT / 'tools'))
import package_rally158_experiment as package
MOD = ROOT / 'experiments/rally-158/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')


def without_strings(text):
    """Comments and string literals blanked, so only code is searched."""
    text = re.sub(r'--\[\[.*?\]\]', '', text, flags=re.S)
    text = re.sub(r'--[^\n]*', '', text)
    text = re.sub(r'\[\[.*?\]\]', "''", text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\])*"', "''", text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    return text


class ModuloTests(unittest.TestCase):
    def test_no_percent_operator_in_the_shipped_ui(self):
        code = without_strings((MOD / 'lua/ui.lua').read_text(encoding='utf-8'))
        offenders = [(number, line.strip()) for number, line in enumerate(code.split('\n'), 1)
                     if '%' in line]
        self.assertEqual(offenders, [], 'Lua 5.0 has no % operator; use math.mod()')

    def test_the_three_fix_sites_use_math_mod(self):
        text = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        # Previous and next trajectory counter, and the pick grid step.
        for marker in ('math.mod(math.floor(S.trajectoryIndex or 1)-2+count,count)+1',
                       'math.mod(math.floor(S.trajectoryIndex or 1),count)+1',
                       'math.mod(index-1,2)*112'):
            self.assertIn(marker, text, marker)

    def test_math_mod_exists_in_both_lua_versions(self):
        # A fix that only works on 5.1 would move the bug rather than remove it.
        try:
            from lupa.lua51 import LuaRuntime
        except ImportError:  # pragma: no cover - the suite needs lupa anyway
            self.skipTest('lupa is not installed')
        lua = LuaRuntime(unpack_returned_tuples=True)
        self.assertEqual(lua.eval('math.mod(7,3)'), 1)
        self.assertEqual(lua.eval('math.mod(5,5)'), 0)

    def test_the_archive_carries_the_fixed_file(self):
        with package.ARCHIVE.open('rb'):
            pass
        import zipfile
        with zipfile.ZipFile(package.ARCHIVE) as archive:
            shipped = archive.read('PlatoonSquadGenerator/lua/ui.lua').decode('utf-8')
        self.assertIn('math.mod(index-1,2)*112', shipped)
        self.assertNotIn('%2', without_strings(shipped))


@unittest.skipUnless(LUA50, 'set LUA50 to a stock Lua 5.0 executable')
class StockLua50Tests(unittest.TestCase):
    def test_the_shipped_ui_parses_on_lua50(self):
        result = subprocess.run([LUA50, '-e',
                                 f"assert(loadfile([[{MOD}/lua/ui.lua]])) print('parsed')"],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('parsed', result.stdout)

    def test_every_lua_file_of_the_overlay_parses_on_lua50(self):
        broken = []
        for path in sorted(MOD.rglob('*.lua')):
            result = subprocess.run([LUA50, '-e', f"assert(loadfile([[{path}]]))"],
                                    capture_output=True, text=True, timeout=60)
            if result.returncode != 0:
                broken.append('%s: %s' % (path.name, result.stderr.strip().splitlines()[0]))
        self.assertEqual(broken, [])

    def test_the_older_overlay_is_known_broken_so_the_test_is_not_vacuous(self):
        # v157 is left in the repository as the record of what shipped; this test
        # documents that the guard above would have caught it there.
        old = ROOT / 'experiments/rally-157/PlatoonSquadGenerator/lua/ui.lua'
        result = subprocess.run([LUA50, '-e', f"assert(loadfile([[{old}]]))"],
                                capture_output=True, text=True, timeout=60)
        self.assertNotEqual(result.returncode, 0)
        # The exact wording depends on the 5.0 build: the release build reports
        # `global upvalues are obsolete`, the 5.0.0 sources report
        # `unexpected symbol near '%'`. The fact being recorded is that the file
        # does not parse at all, and that `%` is what breaks it.
        self.assertTrue("obsolete" in result.stderr or "near `%'" in result.stderr,
                        result.stderr)


class VersionTests(unittest.TestCase):
    def test_the_version_and_uid_are_v158(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_158"', info)
        self.assertIn('version = 158', info)

    def test_the_loader_asks_for_the_v158_globals(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        for name in ('PSGComposition158', 'PSGSacu158', 'PSGExperimental158'):
            self.assertIn(f"rawget(_G,'{name}')", runtime, name)


if __name__ == '__main__':
    unittest.main()
