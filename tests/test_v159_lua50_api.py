"""v159: the two Lua 5.1 calls that only failed at call time.

v158 removed the parse error (`%` in `ui.lua`). This set covers the other kind:
names that exist in Lua 5.1, parse fine on Lua 5.0, and are `nil` when the code
path finally runs.

* `string.match` in `runtime.lua` (from v148): the wait for a walkable trajectory
  read the point number out of the reason string.
* `math.fmod` in `route_diagnostics.lua` (from v121): the capture-invalid counter.

Both are now `string.find` (captures are the same match) and `math.mod`.
"""

import re
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import package_rally159_experiment as package
MOD = ROOT / 'experiments/rally-159/PlatoonSquadGenerator'


def stripped(text):
    text = re.sub(r'\[\[.*?\]\]', "''", text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\])*"', "''", text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    text = re.sub(r'--[^\n]*', '', text)
    return text


class RuntimeCallTests(unittest.TestCase):
    def test_the_unfit_wait_reads_the_point_with_string_find(self):
        raw = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn("string.find(reason,':(%d+)$')", raw)
        self.assertNotIn('string.match(', stripped(raw))

    def test_the_diagnostics_counter_uses_math_mod(self):
        raw = (MOD / 'lua/route_diagnostics.lua').read_text(encoding='utf-8')
        self.assertIn('math.mod(captureWarnCount,100)', raw)
        self.assertNotIn('math.fmod(', stripped(raw))

    def test_the_whole_overlay_is_free_of_lua51_library_calls(self):
        offenders = []
        for path in sorted(MOD.rglob('*.lua')):
            code = stripped(path.read_text(encoding='utf-8'))
            for name in ('string.match', 'string.gmatch', 'table.unpack', 'table.pack',
                         'table.maxn', 'math.fmod', 'math.type', 'rawlen', 'utf8.'):
                if name in code and not re.search(r'\blocal\s+' + name.split('.')[0], code):
                    offenders.append(f'{path.name}: {name}')
        self.assertEqual(offenders, [], 'Lua 5.0 does not have these')

    def test_the_archive_carries_the_fixed_files(self):
        with zipfile.ZipFile(package.ARCHIVE) as archive:
            runtime = archive.read('PlatoonSquadGenerator/lua/runtime.lua').decode('utf-8')
            diagnostics = archive.read('PlatoonSquadGenerator/lua/route_diagnostics.lua').decode('utf-8')
        self.assertIn("string.find(reason,':(%d+)$')", runtime)
        self.assertNotIn('string.match(', stripped(runtime))
        self.assertNotIn('math.fmod(', stripped(diagnostics))


class VersionTests(unittest.TestCase):
    def test_the_version_and_uid_are_v159(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_159"', info)
        self.assertIn('version = 159', info)
        # The owner's rule: the card never claims a version we did not play.
        self.assertIn('v139 to v159 were not run in game', info)

    def test_the_loader_asks_for_the_v159_globals(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        for name in ('PSGComposition159', 'PSGSacu159', 'PSGExperimental159'):
            self.assertIn(f"rawget(_G,'{name}')", runtime, name)

    def test_the_fix_is_two_lines_not_a_rewrite(self):
        # v159 is v158 plus two call sites; anything else moving is a mistake.
        previous = ROOT / 'experiments/rally-158/PlatoonSquadGenerator'
        changed = []
        for path in sorted((MOD / 'lua').glob('*.lua')):
            old = (previous / 'lua' / path.name).read_text(encoding='utf-8')
            new = path.read_text(encoding='utf-8')
            if old != new:
                changed.append(path.name)
        self.assertEqual(sorted(changed), ['route_diagnostics.lua', 'runtime.lua'])


if __name__ == '__main__':
    unittest.main()
