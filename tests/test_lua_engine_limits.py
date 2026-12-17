"""Regression guard for FAF's 32-upvalue limit and shared callback isolation.

Lua 5.1 in Lupa allows 60 upvalues, so normal mock execution alone cannot
identify this FAF load failure. The ZIP selected here is the latest committed
numbered build; no historical artifact is rewritten or treated as passing.
"""
import importlib.util
from pathlib import Path
import re
import unittest
from zipfile import ZipFile
from lupa.lua51 import LuaRuntime

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('engine_limits', ROOT/'tools/check_lua51_upvalues.py')
limits=importlib.util.module_from_spec(spec)
# dataclasses resolves its module by name while the class is created
import sys
sys.modules[spec.name]=limits
spec.loader.exec_module(limits)

class EngineLimitsTests(unittest.TestCase):
    def test_nested_upvalue_count_detects_33_not_32(self):
        for n in (32,33):
            names=[f'v{i}' for i in range(n)]
            src=('local '+','.join(names)+'\nreturn function() return '+ '+'.join(names)+' end').encode()
            prototypes=limits.inspect_source(src)
            self.assertEqual(max(p.upvalues for p in prototypes),n)
            self.assertEqual(any(p.upvalues>32 for p in prototypes), n==33)

    def test_v87_is_a_real_counterexample(self):
        with ZipFile(ROOT/'releases/PlatoonSquadGenerator-87.zip') as archive:
            source=archive.read('PlatoonSquadGenerator/lua/runtime.lua')
        offenders=[p for p in limits.inspect_source(source) if p.upvalues>32]
        self.assertTrue(offenders)
        self.assertTrue(any(p.line<=2356<=p.last_line for p in offenders))

    def test_latest_archive_all_lua_prototypes_within_engine_limit(self):
        archives=[]
        for path in (ROOT/'releases').glob('PlatoonSquadGenerator-*.zip'):
            match=re.fullmatch(r'PlatoonSquadGenerator-(\d+)\.zip',path.name)
            if match: archives.append((int(match.group(1)),path))
        version,path=max(archives)
        self.assertGreaterEqual(version,88)
        with ZipFile(path) as archive:
            files=[name for name in archive.namelist() if name.endswith('.lua')]
            self.assertTrue(files)
            for name in files:
                with self.subTest(file=name):
                    offenders=[p for p in limits.inspect_source(archive.read(name)) if p.upvalues>32]
                    self.assertEqual(offenders,[],f'{name}: {offenders}')

    def test_latest_hook_does_not_break_other_callbacks_on_runtime_import_failure(self):
        archives=[]
        for path in (ROOT/'releases').glob('PlatoonSquadGenerator-*.zip'):
            m=re.fullmatch(r'PlatoonSquadGenerator-(\d+)\.zip',path.name)
            if m: archives.append((int(m.group(1)),path))
        _,path=max(archives)
        with ZipFile(path) as archive:
            hook=archive.read('PlatoonSquadGenerator/hook/lua/SimCallbacks.lua').decode()
        lua=LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          __active_mods={{uid='platoon_squad_generator_88',location='/mod'}}
          old=function() return 42 end; Callbacks={OnPlayerQuery=old}; logs={}
          function WARN(s) table.insert(logs,s) end
          function import(path)
            if string.find(path,'runtime.lua',1,true) then error('compile failed') end
            return {}
          end
        ''')
        lua.execute(hook)
        lua.execute("assert(Callbacks.OnPlayerQuery==old and Callbacks.OnPlayerQuery()==42 and not Callbacks.SquadAssemblyPlaytest); assert(#logs==1 and string.find(logs[1],'hook_initialization_failed',1,true))")
