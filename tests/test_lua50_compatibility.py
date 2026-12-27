"""Guard the mod against syntax that FAF's Lua 5.0 cannot even parse.

The unit tests run on Lua 5.1 (lupa.lua51), which accepts the modulo operator
and several other niceties. FAF runs Lua 5.0, where some of those are parse-time
errors. A parse error is the worst failure mode: the whole file fails to import,
every callback registered from it stops working, and the symptom shows up
somewhere unrelated.

That is exactly what shipped in v28: a single math.floor(id) % 11 made the
shared SimCallbacks import fail, and the visible symptom was 18 failed
CheatSpawnUnit calls.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'mods/current/PlatoonSquadGenerator'


def shipping_source():
    """The overlay the published archive is built from: the newest experiment.

    This guard used to look only at `mods/current`, which is frozen at v82, so
    every shipped overlay from v143 on escaped it -- and that is how a `%` made
    it into `ui.lua` in v143 and stayed there through v157.
    """
    folders = [path for path in (ROOT / 'experiments').glob('rally-*')
               if (path / 'PlatoonSquadGenerator' / 'lua').is_dir()]
    return max(folders, key=lambda path: int(path.name.split('-')[1])) / 'PlatoonSquadGenerator'


def lua_sources():
    return sorted(MOD.rglob('*.lua')) + sorted(shipping_source().rglob('*.lua'))


def label(path):
    return str(path.relative_to(ROOT))


def code_only(path):
    """Lua source with comments and string literals blanked out.

    Deliberately conservative: we would rather miss an exotic case than report
    a false positive on a percent sign inside a format string.
    """
    text = path.read_text(encoding='utf-8')
    text = re.sub(r'--\[\[.*?\]\]', '', text, flags=re.S)
    text = re.sub(r'--[^\n]*', '', text)
    text = re.sub(r'\[\[.*?\]\]', "''", text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\])*"', "''", text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    return text


class Lua50CompatibilityTests(unittest.TestCase):
    def test_no_modulo_operator(self):
        # Lua 5.0 has math.mod() but no '%' operator: '%' does not parse.
        offenders = []
        for path in lua_sources():
            for number, line in enumerate(code_only(path).split('\n'), 1):
                if '%' in line:
                    offenders.append('%s:%d: %s' % (label(path), number, line.strip()))
        self.assertEqual(offenders, [], 'Lua 5.0 has no modulo operator; use math.mod()')

    def test_no_lua51_only_statements(self):
        # 'goto', 'continue' and compound assignment are not Lua 5.0 syntax.
        patterns = {
            'goto': r'\bgoto\s+[A-Za-z_]',
            'continue': r'\bcontinue\b',
            'compound assignment': r'[A-Za-z_)\]]\s*[-+*/]=',
        }
        offenders = []
        for path in lua_sources():
            code = code_only(path)
            for label, pattern in patterns.items():
                for match in re.finditer(pattern, code):
                    line = code.count('\n', 0, match.start()) + 1
                    offenders.append('%s:%d: %s' % (label(path), line, label))
        self.assertEqual(offenders, [])

    def test_no_length_operator(self):
        # Lua 5.0 has no '#' length operator; use table.getn(). '#' does not
        # parse, which makes the whole file fail to import (v39 probe.lua).
        offenders = []
        for path in lua_sources():
            for number, line in enumerate(code_only(path).split('\n'), 1):
                for match in re.finditer(r'(?<![\w.])#[A-Za-z_]', line):
                    offenders.append('%s:%d: %s' % (label(path), number, line.strip()))
        self.assertEqual(offenders, [], 'Lua 5.0 has no # length operator; use table.getn()')


if __name__ == '__main__':
    unittest.main()
