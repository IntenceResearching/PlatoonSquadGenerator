"""A broken PSG import must not prevent stock/other SimCallbacks loading."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT=Path(__file__).resolve().parents[1]
HOOK=(ROOT/'experiments/rally-88/PlatoonSquadGenerator/hook/lua/SimCallbacks.lua').read_text()

class HookIsolationTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          __active_mods={{uid='platoon_squad_generator_88',location='/mod'}}
          existing=function() return 42 end
          Callbacks={OnPlayerQuery=existing}; logs={}
          function WARN(s) table.insert(logs,s) end
          function LOG(s) end
          function SecureUnits(u) return u end
          failed=''; requested=0
          function import(path)
            if string.find(path,failed,1,true) and failed~='' then error('broken module: '..path) end
            if path=='/mod/lua/runtime.lua' then return {GetRuntime=function() return {} end} end
            if path=='/mod/lua/service.lua' then return {Request=function() requested=requested+1 end} end
            if path=='/lua/simutils.lua' then return {GetCurrentCommandSourceArmy=function() return 1 end} end
            if path=='/mod/lua/probe.lua' then return {GetProbe=function() return {Run=function() end} end} end
            error('unexpected import')
          end
        ''')

    def test_initialization_failure_preserves_other_callbacks(self):
        for module in ('service.lua','runtime.lua','simutils.lua','probe.lua'):
            with self.subTest(module=module):
                self.setUp(); self.lua.globals().failed=module
                self.lua.execute(HOOK)
                self.lua.execute("assert(Callbacks.OnPlayerQuery==existing and Callbacks.OnPlayerQuery()==42); assert(not Callbacks.SquadAssemblyPlaytest); assert(string.find(logs[1],'hook_initialization_failed',1,true))")

    def test_missing_runtime_accessor_is_caught(self):
        self.lua.execute('''local previous=import
          function import(path) if string.find(path,'runtime.lua',1,true) then return setmetatable({}, {__index=function() error('strict global') end}) end return previous(path) end''')
        self.lua.execute(HOOK)
        self.lua.execute("assert(Callbacks.OnPlayerQuery==existing and not Callbacks.SquadAssemblyPlaytest and #logs==1)")

    def test_success_registers_callback_without_replacing_original(self):
        self.lua.execute(HOOK)
        self.lua.execute("assert(Callbacks.OnPlayerQuery==existing and type(Callbacks.SquadAssemblyPlaytest)=='function'); Callbacks.SquadAssemblyPlaytest({action='focus'},{}); assert(requested==1 and #logs==0)")
