"""Compatibility guards for the complete numbered archive, not just its overlay.

Stock Lua 5.0 is a useful conservative baseline, not an emulation of FAF.
Set LUA50 to its executable to compile every packaged Lua source.
"""
import os
import importlib
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'releases/PlatoonSquadGenerator-112.zip'
PREFIX = 'PlatoonSquadGenerator/'


def code_only(source):
    # Strip comments and literals before searching for direct API references.
    # This is not a full parser and does not detect dynamically constructed keys.
    pattern = r'--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\''
    return re.sub(pattern, lambda m: ' ' * len(m.group()), source, flags=re.S)


class CompatibilityTests(unittest.TestCase):
    archive = ARCHIVE
    version = 112

    def lua_files(self):
        with ZipFile(self.archive) as archive:
            return {n: archive.read(n).decode('utf-8') for n in archive.namelist() if n.endswith('.lua')}

    def test_no_direct_newer_library_apis(self):
        # Explicit high-risk APIs; not a proof of the whole environment.
        forbidden = re.compile(r'\b(?:string\s*\.\s*(?:match|gmatch)\b|'
                               r'table\s*\.\s*(?:pack|unpack|move)\b|'
                               r'math\s*\.\s*(?:huge|fmod)\b|'
                               r'(?<![.\w])select\s*\()')
        for name, source in self.lua_files().items():
            with self.subTest(file=name):
                self.assertIsNone(forbidden.search(code_only(source)))

    def test_scanner_detects_v111_and_ignores_comments_and_strings(self):
        with ZipFile(ROOT / 'releases/PlatoonSquadGenerator-111.zip') as archive:
            for name in ('lua/runtime.lua', 'lua/ui.lua'):
                source = archive.read(PREFIX + name).decode('utf-8')
                self.assertRegex(code_only(source), r'\bstring\s*\.\s*match\b')
        self.assertNotRegex(code_only("-- string.match\nlocal x='math.huge'"),
                            r'string\s*\.\s*match|math\s*\.\s*huge')

    def test_entity_id_validators_without_string_match(self):
        files = self.lua_files()
        for filename, function in [('lua/runtime.lua', 'entityNumber'), ('lua/ui.lua', 'EntityNumber')]:
            source = files[PREFIX + filename]
            match = re.search(r'local function ' + function + r'\(id\).*?\nend', source, re.S)
            self.assertIsNotNone(match)
            lua = LuaRuntime(unpack_returned_tuples=True)
            fn = lua.execute('string.match=nil; ' + match.group() + '\nreturn ' + function)
            for value, expected in [('1', 1), ('0001', 1), ('0', 0), ('4294967295', 4294967295),
                                    (1, 1), ('', None), ('-1', None), ('1.0', None),
                                    ('1a', None), (' 1', None), ('4294967296', None),
                                    ('00000000001', None), (-1, None), (1.5, None)]:
                with self.subTest(file=filename, value=value):
                    self.assertEqual(fn(value), expected)

    def test_archive_matches_composed_overlay(self):
        import sys
        sys.path.insert(0, str(ROOT / 'tools'))
        try:
            pack = importlib.import_module(f'package_rally{self.version}_experiment')
            files = pack.compose(pack.SOURCE_ROOT / pack.MOD_FOLDER, pack.OVERLAY,
                                 pack.FILES, pack.OVERLAY_FILES, pack.ADDITIVE)
            with ZipFile(self.archive) as archive:
                self.assertEqual(set(archive.namelist()), {PREFIX + name for name, _, _ in files})
                for name, path, _ in files:
                    self.assertEqual(archive.read(PREFIX + name), path.read_bytes(), name)
        finally:
            sys.path.pop(0)

    def test_stock_lua50_compiles_all_packaged_sources(self):
        executable = os.environ.get('LUA50')
        if not executable:
            self.skipTest('set LUA50 to a stock Lua 5.0 executable')
        probe = subprocess.run([executable, '-e', "assert(_VERSION=='Lua 5.0' and string.match==nil and math.huge==nil)"], text=True, capture_output=True)
        self.assertEqual(probe.returncode, 0, 'LUA50 is not stock Lua 5.0: ' + probe.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            for index, (name, source) in enumerate(self.lua_files().items()):
                path = Path(tmp) / (str(index) + '.lua')
                path.write_text(source, encoding='utf-8')
                script = 'local f,e=loadfile(' + repr(str(path)) + '); if not f then error(e) end'
                result = subprocess.run([executable, '-e', script], text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, name + ': ' + result.stderr)


    def test_entity_id_validators_on_stock_lua50(self):
        executable = os.environ.get('LUA50')
        if not executable:
            self.skipTest('set LUA50 to a stock Lua 5.0 executable')
        files = self.lua_files()
        for filename, function in [('lua/runtime.lua', 'entityNumber'), ('lua/ui.lua', 'EntityNumber')]:
            match = re.search(r'local function ' + function + r'\(id\).*?\nend', files[PREFIX + filename], re.S)
            self.assertIsNotNone(match)
            script = match.group() + '\n' + ("assert(%s('0001')==1 and %s('4294967295')==4294967295 and %s('1a')==nil and %s('4294967296')==nil)" % ((function,) * 4))
            result = subprocess.run([executable, '-e', script], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, filename + ': ' + result.stderr)


class V113CompatibilityTests(CompatibilityTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-113.zip'
    version = 113


class V114CompatibilityTests(CompatibilityTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-114.zip'
    version = 114


class V115CompatibilityTests(CompatibilityTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-115.zip'
    version = 115


class V116CompatibilityTests(CompatibilityTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-116.zip'
    version = 116

class V117CompatibilityTests(CompatibilityTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-117.zip'
    version = 117


class V118CompatibilityTests(CompatibilityTests):
    archive = ROOT / 'releases/PlatoonSquadGenerator-118.zip'
    version = 118


if __name__ == '__main__':
    unittest.main()
