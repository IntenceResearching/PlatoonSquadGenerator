"""Recursive chain diagnostics: Lua mocks and bytecode checks, not native FAF proof."""
from pathlib import Path
import unittest
from unittest.mock import patch
from lupa.lua51 import LuaRuntime

import test_playtest_runtime as fixture
from lua51_prototypes import prototypes

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-105/PlatoonSquadGenerator'


class ChainDiagnosticsKernelTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          now=0; logs={}
          function GetGameTick() return now end
          function WARN(text) table.insert(logs,text) end
        ''')
        self.lua.globals().D = self.lua.execute(
            (MOD / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        return self.lua.eval(text)

    def test_nested_error_has_one_stable_id_and_full_path(self):
        self.runlua('''
          local inner=D.Wrap('test.inner',function() error('nested_probe',0) end)
          local middle=D.Wrap('test.middle',function()
            local ok,err=D.Pcall(inner)
            if not ok then error(err) end -- default level adds source:line
          end)
          local outer=D.Wrap('test.outer',function() return middle() end)
          local ok,err=pcall(outer)
          assert(not ok)
          parsed=D.Parse(err)
          assert(parsed and parsed.errorId=='PSG-000001')
          assert(parsed.path=='test.outer>test.middle>test.inner')
          assert(string.find(parsed.cause,'nested_probe',1,true))
          assert(D.ErrorCount==1 and D.ActiveDepth()==0)
        ''')

    def test_protected_nested_error_keeps_legitimate_nil_and_return_positions(self):
        self.runlua('''
          local inner=D.Wrap('test.inner',function() error('caught_probe',0) end)
          local middle=D.Wrap('test.middle',function()
            local ok,err=D.Pcall(inner)
            assert(not ok)
            return nil,err,false,{key='ordinary_refusal'},nil,6
          end)
          local packed=(function(...) return arg end)(middle())
          assert(packed.n==6 and packed[1]==nil and packed[3]==false)
          assert(packed[4].key=='ordinary_refusal' and packed[5]==nil and packed[6]==6)
          parsed=D.Parse(packed[2])
          assert(parsed and parsed.path=='test.middle>test.inner')
          assert(D.ErrorCount==1 and D.ActiveDepth()==0)
          local before=D.ErrorCount
          local values=D.Wrap('test.values',function(...)
            return arg.n,arg[1],arg[2],arg[3],arg[4]
          end)
          local args=(function(...) return arg end)(values(1,nil,false,4))
          assert(args.n==5 and args[1]==4 and args[2]==1)
          assert(args[3]==nil and args[4]==false and args[5]==4)
          assert(D.ErrorCount==before,'legitimate nil/false returns became errors')
        ''')

    def test_recursive_cycle_is_bounded_and_unwinds(self):
        self.runlua('''
          local recursive
          recursive=D.Wrap('test.cycle',function() return recursive() end)
          local ok,err=pcall(recursive)
          assert(not ok)
          parsed=D.Parse(err)
          assert(parsed and string.find(parsed.cause,'depth exceeded',1,true))
          assert(string.len(parsed.path)<=1024)
          local count=0; local at=1
          while true do
            local found=string.find(parsed.path,'test.cycle',at,true)
            if not found then break end
            count=count+1; at=found+1
          end
          assert(count<=24 and D.ActiveDepth()==0)
          assert(D.ErrorCount==1,'outer wrappers minted duplicate ids')
        ''')

    def test_error_ring_and_report_logging_are_bounded_and_throttled(self):
        self.runlua('''
          for i=1,10 do D.Report('throttle_probe_'..i) end
          assert(D.ErrorCount==10 and table.getn(D.Errors)==10)
          assert(D.LogCount==4 and table.getn(logs)==4)
          now=1
          for i=11,50 do D.Report('throttle_probe_'..i) end
          assert(D.ErrorCount==50 and table.getn(D.Errors)==32)
          assert(D.LogCount==8 and table.getn(logs)==8)
          assert(D.Parse(D.Errors[1]).errorId=='PSG-000019')
          assert(D.Parse(D.LastError).errorId=='PSG-000050')
        ''')

    def test_error_cause_is_bounded_and_log_safe(self):
        self.runlua('''
          local text=D.Annotate('line one\\n'..string.rep('x',2000))
          local parsed=D.Parse(text)
          assert(parsed and string.len(parsed.cause)<=512)
          assert(not string.find(parsed.cause,'\\n',1,true))
          assert(string.len(text)<=1024+512+64)
          local bad=setmetatable({}, {__tostring=function() error('tostring_probe',0) end})
          local ok,err=pcall(D.Wrap('test.unprintable',function() error(bad,0) end))
          assert(not ok and D.Parse(err).cause=='<unprintable table>')
          assert(D.ActiveDepth()==0)
        ''')

    def make_faf_shape_lua(self):
        """Model FAF Lua 5.0's one-argument unpack and older string library.

        This is a compatibility regression model, not a native LuaPlus run.
        """
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          table.getn=function(t) return #t end
          local rangedUnpack=unpack
          function unpack(t)
            local n=t.n
            if n==nil then n=table.getn(t) end
            return rangedUnpack(t,1,n)
          end
          string.match=nil
          function pack(...) return arg end
        ''')
        lua.globals().D = lua.execute(
            (MOD / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        return lua

    def test_faf_shape_unpack_preserves_arguments_returns_and_empty_results(self):
        lua = self.make_faf_shape_lua()
        lua.execute('''
          calls=0
          function values(a,b,c,d,e,f)
            calls=calls+1
            assert(a==1 and b==nil and c==false and d==4 and e==nil and f==6)
            return a,b,c,d,e,f
          end
          local wrapped=D.Wrap('test.faf_values',values)
          local r=pack(wrapped(1,nil,false,4,nil,6))
          assert(r.n==6,'wrapped return count was '..tostring(r.n))
          assert(r[1]==1 and r[2]==nil and r[3]==false and r[4]==4 and r[5]==nil and r[6]==6)
          assert(calls==1 and D.ActiveDepth()==0)
          calls=0
          local p=pack(D.Pcall(values,1,nil,false,4,nil,6))
          assert(p.n==7 and p[1]==true,'protected return count was '..tostring(p.n))
          assert(p[2]==1 and p[3]==nil and p[4]==false and p[5]==4 and p[6]==nil and p[7]==6)
          assert(calls==1 and D.ActiveDepth()==0)
          local empty=D.Wrap('test.faf_empty',function() calls=calls+1 end)
          local e=pack(empty())
          assert(e.n==0,'empty wrapped result gained a value: '..tostring(e.n))
          assert(calls==2 and D.ActiveDepth()==0)
          local trailing=D.Wrap('test.faf_trailing',function() return 1,nil end)
          local t=pack(trailing())
          assert(t.n==2 and t[1]==1 and t[2]==nil,'trailing nil was lost')
          local tp=pack(D.Pcall(function() return 1,nil end))
          assert(tp.n==3 and tp[1]==true and tp[2]==1 and tp[3]==nil,'protected trailing nil was lost')
          local argCount=D.Wrap('test.faf_argcount',function(a,b,...) return arg.n end)
          local ac=pack(argCount(1,nil,nil))
          assert(ac.n==1 and ac[1]==1,'hidden arg.n lost a trailing nil argument')
        ''')

    def test_faf_shape_error_is_annotated_once_and_unwinds(self):
        lua = self.make_faf_shape_lua()
        lua.execute('''
          calls=0
          local bad=D.Wrap('test.faf_error',function()
            calls=calls+1; error('faf_error_probe',0)
          end)
          local result=pack(pcall(bad))
          assert(result.n==2 and result[1]==false)
          assert(calls==1,'error path invoked the callback more than once')
          assert(D.ErrorCount==1,'error was not annotated exactly once')
          local parsed=D.Parse(result[2])
          assert(parsed and parsed.path=='test.faf_error')
          assert(string.find(parsed.cause,'faf_error_probe',1,true))
          assert(D.ActiveDepth()==0,'diagnostic stack leaked after error')
        ''')

    def test_all_chain_prototypes_fit_faf_32_upvalue_limit(self):
        paths = [
            MOD / 'lua/chain_diagnostics.lua', MOD / 'lua/runtime.lua',
            MOD / 'lua/ui.lua', MOD / 'lua/service.lua',
            MOD / 'hook/lua/SimCallbacks.lua',
        ]
        for path in paths:
            with self.subTest(path=path.name):
                items = prototypes(path)
                self.assertTrue(items)
                self.assertLessEqual(max(item['nups'] for item in items), 32)


class ChainRuntimeTests(unittest.TestCase):
    def setUp(self):
        with patch.object(fixture, 'MOD', MOD):
            fixture.PlaytestRuntimeTests.setUp(self)

    def runlua(self, text):
        return self.lua.execute(text)

    def test_exposed_runtime_references_are_wrapped(self):
        self.runlua('''
          D=PSGChainDiagnostics105
          local rally=setmetatable({},{__index=function() error('rally_read_probe',0) end})
          local ok,err=pcall(Runtime.SelectRallyPoint,rally,{}, {})
          assert(not ok and D.Parse(err).path=='runtime.selectRallyPoint')
          local u={}
          function u:IsDead() error('idle_read_probe',0) end
          function u:IsUnitState() return false end
          function u:GetCommandQueue() return {} end
          assert(Runtime.UnitIdle(u)==true)
          assert(D.Parse(D.LastError).path=='runtime.unitIdle')
          local original=setmetatable
          setmetatable=function(...) error('new_probe',0) end
          local newOK,newErr=pcall(Runtime.New)
          setmetatable=original
          assert(not newOK and D.Parse(newErr).path=='runtime.New')
          assert(D.ActiveDepth()==0)
        ''')

    def test_annotated_native_issue_error_never_duplicates_an_order(self):
        self.runlua('''
          D=PSGChainDiagnostics105
          setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          function root:GetNumBuildOrders()
            local n=0
            for _,c in ipairs(self.q) do if c.commandType==7 then n=n+1 end end
            return n
          end
          assert(rt:SetInfluenceMode('red'))
          orders={}
          function IssueBuildFactory(units,bp,n)
            table.insert(orders,{bp=bp,count=n})
            error('native_issue_probe',0)
          end
          function IsCommandDone(handle) return true end
          local message=rt:Action(1,'production_enable',{},nil,
            {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
          assert(message.key=='production_started')
          rt:Tick()
          assert(g.production.blocked=='unknown_result' and table.getn(orders)==1)
          local parsed=D.Parse(D.LastError)
          assert(parsed and string.find(parsed.cause,'native_issue_probe',1,true))
          assert(string.find(parsed.path,'runtime.Methods.ProductionTick',1,true))
          for i=1,20 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
          assert(D.ActiveDepth()==0)
        ''')


class ChainHookTests(unittest.TestCase):
    def test_hook_callback_has_nested_id_and_one_service_call(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().PSGChainDiagnostics105 = lua.execute(
            (MOD / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        lua.execute('''
          D=PSGChainDiagnostics105
          __active_mods={{uid='platoon_squad_generator_105',location='/mod'}}
          Callbacks={}; logs={}; serviceCalls=0; secureCalls=0
          function WARN(text) table.insert(logs,text) end
          LOG=WARN
          function SecureUnits(units) secureCalls=secureCalls+1; return units end
          local service={}
          service.Request=D.Wrap('service.Request',function(...)
            serviceCalls=serviceCalls+1; error('hook_service_probe',0)
          end)
          function import(path)
            if path=='/mod/lua/chain_diagnostics.lua' then
              return {GetChainDiagnostics=function() return D end}
            end
            if path=='/mod/lua/service.lua' then return service end
            if path=='/mod/lua/runtime.lua' then return {GetRuntime=function() return {} end} end
            if path=='/mod/lua/probe.lua' then
              return {GetProbe=function() return {Run=function() end} end}
            end
            if path=='/lua/simutils.lua' then
              return {GetCurrentCommandSourceArmy=function() return 1 end}
            end
            error(path)
          end
        ''')
        lua.execute((MOD / 'hook/lua/SimCallbacks.lua').read_text(encoding='utf-8'))
        lua.execute('Callbacks.SquadAssemblyPlaytest({action="configure"}, {})')
        self.assertEqual(lua.eval('serviceCalls'), 1)
        self.assertEqual(lua.eval('secureCalls'), 1)
        self.assertEqual(lua.eval('D.ErrorCount'), 1)
        path = lua.eval('D.Parse(D.LastError).path')
        self.assertEqual(path, 'hook.SquadAssemblyPlaytest>service.Request')
        self.assertIn('request_failed', lua.eval('logs[table.getn(logs)]'))
        self.assertEqual(lua.eval('D.ActiveDepth()'), 0)

    def test_ui_loads_diagnostics_through_faf_style_import(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        diagnostic = lua.execute((MOD / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        lua.globals().diagnostic = diagnostic
        lua.execute('''
          __active_mods={{uid='platoon_squad_generator_105',location='/mod'}}
          imports=0
          function import(path)
            assert(path=='/mod/lua/chain_diagnostics.lua')
            imports=imports+1
            return {GetChainDiagnostics=function() return diagnostic end}
          end
        ''')
        lua.execute((MOD / 'lua/ui.lua').read_text(encoding='utf-8'))
        self.assertEqual(lua.eval('imports'), 1)
        self.assertEqual(lua.eval('type(Create)'), 'function')
        self.assertEqual(lua.eval('type(Update)'), 'function')
        self.assertIsNotNone(lua.eval('rawget(_G,"PSGChainDiagnostics105")'))


if __name__ == '__main__':
    unittest.main()
