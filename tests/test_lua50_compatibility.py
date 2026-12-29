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
import os
import re
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'mods/current/PlatoonSquadGenerator'


def shipping_archive():
    """The newest released archive: the artefact the player actually installs."""
    releases = ROOT / 'releases'
    # Playtest candidates are not numbered releases and must not replace the
    # artefact that the player actually installs.
    numbered = [path for path in releases.glob('PlatoonSquadGenerator-*.zip')
                if re.fullmatch(r'PlatoonSquadGenerator-(\d+)\.zip', path.name)]
    newest = max(numbered,
                 key=lambda path: int(re.search(r'-(\d+)\.zip$', path.name).group(1)))
    return newest


LUA50 = os.environ.get('LUA50')

# Calls that exist in Lua 5.1 and are absent in Lua 5.0. A parse check cannot see
# them: the file loads, and the failure waits for the code path (a nil call).
LUA51_LIBRARY_CALLS = {
    'string.match': 'string.find with captures',
    'string.gmatch': 'string.gfind',
    'table.unpack': 'unpack',
    'table.pack': 'a literal or an explicit table.getn',
    'table.maxn': 'a counted loop',
    'math.fmod': 'math.mod',
    'math.type': 'a comparison with math.floor',
    'math.tointeger': 'a comparison with math.floor',
    'rawlen': 'table.getn',
    'utf8': 'byte work, there is no utf8 library',
}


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


def archive_members():
    """(name, raw text) for every .lua file inside the newest archive."""
    with zipfile.ZipFile(shipping_archive()) as archive:
        for name in archive.namelist():
            if name.endswith('.lua'):
                yield name, archive.read(name).decode('utf-8', 'replace')


def stripped(text):
    """Strings first, then comments: `--` and `%` inside a description are data.

    Order matters. Blanking comments first broke `mod_info.lua`, whose description
    contains `--`; blanking strings first is what both scanners want.
    """
    text = re.sub(r'\[\[.*?\]\]', "''", text, flags=re.S)
    text = re.sub(r'"(?:\\.|[^"\\])*"', "''", text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    text = re.sub(r'--[^\n]*', '', text)
    return text


def shadows(code, library):
    """A file that declares its own `local string`/`local os` is not calling a library."""
    return re.search(r'\blocal\s+' + library + r'\b', code) is not None


def library_calls(code):
    for match in re.finditer(r'\b(table|string|math|os|io|coroutine|debug|package)\.([A-Za-z_]\w*)', code):
        yield match.group(1), match.group(2)


def code_only(path):
    """Lua source with strings and comments blanked out (see `stripped`)."""
    return stripped(path.read_text(encoding='utf-8'))


def label(path):
    """The offender's path, relative to the repository when it is inside it."""
    try:
        return str(Path(path).resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


class ShippedArchiveTests(unittest.TestCase):
    """The archive is what ships: base v82 plus the newest overlay, composed.

    Two failures lived here that no source scan could see: `%` in `ui.lua` (parse
    error, v143..v157) and `string.match`/`math.fmod` (parse fine, nil at call
    time, v148 and v121). The archive is the artefact to check, so these tests read
    it, not the folders around it.
    """

    def test_the_archive_carries_only_files_that_parse_on_lua50(self):
        if not LUA50:
            self.skipTest('set LUA50 to a stock Lua 5.0 executable')
        broken = []
        with tempfile.TemporaryDirectory() as folder:
            for name, payload in archive_members():
                path = Path(folder) / 'case.lua'
                path.write_text(payload, encoding='utf-8')
                result = subprocess.run([LUA50, '-e', f'assert(loadfile([[{path}]]))'],
                                        capture_output=True, text=True, timeout=60)
                if result.returncode != 0:
                    broken.append('%s: %s' % (name, result.stderr.strip().splitlines()[0]))
        self.assertEqual(broken, [], 'a file in the shipped archive does not parse on Lua 5.0')

    def test_no_lua51_only_library_call_in_the_archive(self):
        # Static half: runs without a Lua 5.0 binary, so a `string.match` cannot
        # wait for CI to notice it.
        offenders = []
        for name, payload in archive_members():
            code = stripped(payload)
            for library, function in library_calls(code):
                if shadows(code, library):
                    continue
                full = f'{library}.{function}'
                if full in LUA51_LIBRARY_CALLS:
                    line = code[:code.find(full)].count('\n') + 1
                    offenders.append(f'{name}:{line}: {full} -> use {LUA51_LIBRARY_CALLS[full]}')
        self.assertEqual(offenders, [], 'Lua 5.1-only library calls in the shipped archive')

    def test_every_library_call_in_the_archive_exists_on_lua50(self):
        # Dynamic half: asks the real 5.0 binary about every library function the
        # archive calls, so a name nobody put on the deny-list is still caught.
        if not LUA50:
            self.skipTest('set LUA50 to a stock Lua 5.0 executable')
        wanted = set()
        for name, payload in archive_members():
            code = stripped(payload)
            for library, function in library_calls(code):
                if not shadows(code, library):
                    wanted.add(f'{library}.{function}')
        script = ('local names={' + ','.join('"%s"' % name for name in sorted(wanted)) + '}\n'
                  'for _,n in ipairs(names) do\n'
                  '  local dot=string.find(n,".",1,true)\n'
                  '  local lib=_G[string.sub(n,1,dot-1)]\n'
                  '  local fn=string.sub(n,dot+1)\n'
                  '  io.write(n,"=",tostring(lib~=nil and lib[fn]~=nil),"\\n")\n'
                  'end\n')
        result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        missing = [line.split('=')[0] for line in result.stdout.splitlines()
                   if line.endswith('=false')]
        self.assertEqual(missing, [], 'the shipped archive calls functions Lua 5.0 does not have')

    def test_math_huge_is_known_missing_so_the_probe_is_not_vacuous(self):
        # v110 was lost to `math.huge`; the probe above must be able to say so.
        if not LUA50:
            self.skipTest('set LUA50 to a stock Lua 5.0 executable')
        result = subprocess.run([LUA50, '-e', 'print(tostring(math.huge))'],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.stdout.strip(), 'nil')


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
            for name, pattern in patterns.items():
                for match in re.finditer(pattern, code):
                    line = code.count('\n', 0, match.start()) + 1
                    offenders.append('%s:%d: %s' % (label(path), line, name))
        self.assertEqual(offenders, [])

    def test_no_luaplus_only_syntax(self):
        # The engine is not stock 5.0: it accepts `continue`, `!=`, bitwise
        # operators and `0x` literals, and it reads `#` as a comment and `^` as
        # XOR. Code that uses them cannot be checked by this suite, and `^` is
        # the worst kind -- `x^2` silently means XOR, not square.
        patterns = {
            'xor/pow ^': r'[\w)\]]\s*\^\s*[\w(]',
            'bitwise &': r'[\w)\]]\s*&\s*[\w(]',
            'bitwise |': r'[\w)\]]\s*\|\s*[\w(]',
            'shift <<': r'<<',
            'shift >>': r'>>',
            'inequality !=': r'!=',
            'continue': r'\bcontinue\b',
            'hex literal': r'\b0x[0-9A-Fa-f]',
            'table preallocation {&': r'\{&',
        }
        offenders = []
        for path in lua_sources():
            code = code_only(path)
            for name, pattern in patterns.items():
                for match in re.finditer(pattern, code):
                    line = code.count('\n', 0, match.start()) + 1
                    offenders.append('%s:%d: %s' % (label(path), line, name))
        self.assertEqual(offenders, [], 'LuaPlus-only syntax; the mod stays portable to stock Lua 5.0')

    def test_no_length_operator(self):
        # Lua 5.0 has no '#' length operator; use table.getn(). '#' does not
        # parse, which makes the whole file fail to import (v39 probe.lua).
        offenders = []
        for path in lua_sources():
            for number, line in enumerate(code_only(path).split('\n'), 1):
                for match in re.finditer(r'(?<![\w.])#[A-Za-z_]', line):
                    offenders.append('%s:%d: %s' % (label(path), number, line.strip()))
        self.assertEqual(offenders, [], 'Lua 5.0 has no # length operator; use table.getn()')

    def test_no_deferred_closure_reads_a_for_loop_variable(self):
        # ENGINE-RULES E-43: the game's Lua keeps one loop variable for the
        # whole `for`; a handler made in the body and run after the loop reads
        # nil (generic for) or the last value (numeric for). Lua 5.1 in the
        # harness gives every iteration its own variable, so only a static
        # scan can see it. v174 shipped two such handlers (game_28338422).
        scanner = closure_scanner()
        findings = scanner.scan_path(shipping_source() / 'lua')
        offenders = ['%s:%d: closure reads loop variable `%s` of the for at line %d'
                     % (label(Path(file)), line, name, for_line)
                     for file, line, name, for_line in findings]
        self.assertEqual(offenders, [], 'copy the loop variable to a local inside the loop (E-43)')

    def test_the_closure_scanner_sees_the_v174_handlers_so_the_guard_is_not_vacuous(self):
        scanner = closure_scanner()
        shipped_v174 = ROOT / 'experiments/rally-173/PlatoonSquadGenerator/lua/ui.lua'
        findings = scanner.scan_path(shipped_v174)
        self.assertEqual(sorted((name, for_line) for _, _, name, for_line in findings),
                         [('definition', 2732), ('index', 2635)])

    def test_no_ipairs_receives_a_call_that_may_return_several_values(self):
        # ENGINE-RULES E-45: the game's `ipairs` is one C function for the start
        # and for every step of the loop, and any second argument turns the
        # call into a step. `ipairs(f())` with a two-valued `f` therefore hands
        # the `for` a number or nil instead of an iterator: "loop over expected
        # but got nil". Lua 5.1 in the harness ignores the extra value, so only
        # a static scan sees it. v175 shipped five such calls (game_28340317).
        scanner = ipairs_scanner()
        findings = scanner.scan_path(shipping_source() / 'lua')
        offenders = ['%s:%d: %s' % (label(Path(file)), line, detail)
                     for file, line, detail in findings]
        self.assertEqual(offenders, [], 'give ipairs exactly one value: a local or `ipairs((f()))` (E-45)')

    def test_the_ipairs_scanner_sees_the_v175_calls_so_the_guard_is_not_vacuous(self):
        scanner = ipairs_scanner()
        self.assertEqual(scanner.self_test(), [])
        shipped_v175 = ROOT / 'experiments/rally-175/PlatoonSquadGenerator/lua'
        findings = scanner.scan_path(shipped_v175)
        self.assertEqual(sorted((Path(file).name, line) for file, line, _ in findings),
                         [('runtime.lua', 3109), ('runtime.lua', 3241), ('runtime.lua', 3335),
                          ('runtime.lua', 7934), ('ui.lua', 2679)])

    def test_no_array_mixes_table_remove_with_growth_by_index(self):
        # ENGINE-RULES E-47: the game's `table.getn` is Lua 5.0's `luaL_getn`.
        # Once `table.insert`/`table.remove`/`table.setn` recorded a length in
        # the weak sizes table, a direct `t[table.getn(t)+1]=v` no longer moves
        # it -- the new slot is invisible to every `getn` reader. Lua 5.1 in the
        # harness counts the border, so only a static scan (or the shim in
        # tests/fa_lua.py) sees it. v141..v179 deleted a trajectory with
        # table.remove and created the next one by index: after one deletion
        # the list stayed empty (game_28342505).
        scanner = table_length_scanner()
        findings = scanner.scan_path(shipping_source() / 'lua')
        offenders = ['%s:%d: %s' % (label(Path(file)), line, detail)
                     for file, line, detail in findings]
        self.assertEqual(offenders, [], 'one array, one mechanism: rebuild instead of table.remove, or table.insert everywhere (E-47)')

    def test_the_table_length_scanner_sees_the_v179_arrays_so_the_guard_is_not_vacuous(self):
        scanner = table_length_scanner()
        self.assertEqual(scanner.self_test(), [])
        shipped_v179 = ROOT / 'experiments/rally-179/PlatoonSquadGenerator/lua'
        findings = scanner.scan_path(shipped_v179)
        self.assertEqual(sorted((Path(file).name, line) for file, line, _ in findings),
                         [('runtime.lua', 5131), ('runtime.lua', 7526),
                          ('trajectory.lua', 187), ('trajectory.lua', 719)])


def closure_scanner():
    import sys
    tools = str(ROOT / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import check_lua50_for_closures as scanner
    # `read` is succession.lua's pcall shell: it runs its argument at once.
    scanner.IMMEDIATE_CALLEES.add('read')
    return scanner


def ipairs_scanner():
    import sys
    tools = str(ROOT / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import check_fa_ipairs_arguments as scanner
    return scanner


def table_length_scanner():
    import sys
    tools = str(ROOT / 'tools')
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import check_fa_table_length as scanner
    return scanner


if __name__ == '__main__':
    unittest.main()
