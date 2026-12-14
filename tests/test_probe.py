"""Probe module: diagnostic only, must not move units on its own."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'mods/current/PlatoonSquadGenerator'


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          now=100; logs={}; threads={}; formationCalls={}
          function GetGameTick() return now end
          function WARN(s) table.insert(logs,s) end
          LOG=WARN
          function ForkThread(fn) table.insert(threads,fn) end
          function WaitTicks(n) coroutine.yield(n) end
          function IssueFormMove(units,pos,formation,degrees)
            table.insert(formationCalls,{n=#units,pos=pos,formation=formation})
            return {tag='cmd'}
          end
          function IsCommandDone(cmd) return doneValue end
          doneValue=false
          function makeUnit(id,pos)
            local u={id=id,Dead=false,pos=pos,q={},moving=false}
            function u:GetPosition() return self.pos end
            function u:GetCommandQueue() return self.q end
            function u:IsMoving() return self.moving end
            return u
          end
          function makeGroup(n)
            local out={}
            for i=1,n do out[i]=makeUnit(i,{i,0,0}) end
            return out
          end
          -- Engine vectors are Lua tables. A Python list would index 0-based.
          function pt(x,y,z) return {x,y,z} end
        ''')
        self.probe = self.lua.execute((MOD / 'lua/probe.lua').read_text())

    def logtext(self):
        return '\n'.join(self.lua.globals().logs.values())

    def emptyTable(self):
        return self.lua.eval('function() return {} end')()

    def test_unknown_case_is_rejected_without_issuing_anything(self):
        ran = self.probe.Run('nonsense', self.lua.globals().makeGroup(1), self.lua.globals().pt(10, 0, 0), 50)
        self.assertFalse(ran)
        self.assertEqual(len(self.lua.globals().formationCalls), 0)
        self.assertIn('unknown_case=nonsense', self.logtext())

    def test_no_units_is_rejected_without_issuing_anything(self):
        ran = self.probe.Run('flat', self.emptyTable(), self.lua.globals().pt(10, 0, 0), 50)
        self.assertFalse(ran)
        self.assertEqual(len(self.lua.globals().formationCalls), 0)

    def test_order_is_issued_once_for_the_whole_group(self):
        g = self.lua.globals()
        self.probe.Run('flat', g.makeGroup(3), g.pt(20, 0, 0), 50)
        calls = g.formationCalls
        self.assertEqual(len(calls), 1, 'one group order, not one per unit')
        self.assertEqual(calls[1]['n'], 3, 'the whole group goes in one call')

    def test_explicit_formation_because_noformation_is_a_no_op(self):
        g = self.lua.globals()
        self.probe.Run('flat', g.makeGroup(1), g.pt(20, 0, 0), 50)
        self.assertEqual(g.formationCalls[1]['formation'], 'GrowthFormation')

    def test_all_five_cases_are_known(self):
        for name in ('flat', 'blocked', 'stop', 'kill', 'unreachable'):
            self.assertTrue(self.probe.isKnownCase(name), name)

    def test_probe_does_not_clear_queues_it_did_not_own(self):
        source = (MOD / 'lua/probe.lua').read_text()
        self.assertNotIn('IssueClearCommands', source,
                         'the inherited patrol tail must stay - that is the point')

    def test_report_labels_every_sample_with_its_case(self):
        g = self.lua.globals()
        self.probe.Run('flat', g.makeGroup(1), g.pt(20, 0, 0), 10)
        thread = g.threads[1]
        try:
            thread(5)
        except Exception:
            pass
        self.assertIn('case=flat', self.logtext())
        self.assertIn('[PSG_PROBE]', self.logtext())


class FafImportContractTests(unittest.TestCase):
    """Reproduce FAF's import() contract: the module runs inside an isolated
    environment (setfenv) and import() returns THAT ENVIRONMENT, not the return
    value. FAF also enables strict globals: accessing a nil key on _G throws.

    A 'local' table in the file is invisible to the importer. The module must
    expose a global accessor (GetProbe) so import(path).GetProbe() works.
    """

    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        source = (MOD / 'lua/probe.lua').read_text()
        self.lua.globals().probeSource = source
        self.lua.execute('''
          __strictG={__index=function(t,k)
            error("access to nonexistent global variable " .. tostring(k), 2)
          end}
          function fafImport(source)
            local env={import=function() return {} end}
            setmetatable(env, {__index=_G})
            local fn=assert(loadstring(source))
            setfenv(fn, env)
            fn()
            return env
          end
          function fafImportStrict(source)
            local prevMt=getmetatable(_G)
            setmetatable(_G, __strictG)
            local ok, result=pcall(fafImport, source)
            if prevMt then setmetatable(_G, prevMt) else setmetatable(_G, nil) end
            if not ok then error(result) end
            return result
          end
        ''')

    def test_getprobe_accessor_exists_in_module_environment(self):
        self.lua.execute('testEnv=fafImport(probeSource)')
        self.assertEqual(self.lua.eval('type(testEnv.GetProbe)'), 'function')

    def test_import_returns_probe_table_with_run(self):
        self.lua.execute('env=fafImport(probeSource)')
        self.assertEqual(self.lua.eval('type(env.GetProbe().Run)'), 'function')
        self.assertEqual(self.lua.eval('type(env.GetProbe().isKnownCase)'), 'function')

    def test_strict_globals_do_not_throw_on_import(self):
        self.lua.execute('testEnv=fafImportStrict(probeSource)')
        self.assertEqual(self.lua.eval('type(testEnv.GetProbe)'), 'function')

    def test_rawget_getprobe_avoids_strict_fallthrough(self):
        self.lua.execute('''
          env=fafImportStrict(probeSource)
          local getProbe=rawget(env, 'GetProbe')
          assert(type(getProbe)=='function', 'rawget must find GetProbe')
          local Probe=getProbe()
          assert(type(Probe)=='table' and type(Probe.Run)=='function')
          local missing=rawget(env, 'NoSuchFunction')
          assert(missing==nil)
        ''')

    def test_full_callback_path_issues_one_group_formmove(self):
        self.lua.execute('''
          now=100; formationCalls={}; threads={}
          function GetGameTick() return now end
          function LOG(s) end
          function WARN(s) end
          function ForkThread(fn) table.insert(threads, fn) end
          function WaitTicks(n) end
          function IssueFormMove(units, pos, formation, degrees)
            table.insert(formationCalls, {n=table.getn(units), pos=pos, formation=formation})
            return {tag='cmd'}
          end
          function IsCommandDone(cmd) return false end
          function GetTerrainHeight(x,z) return 0 end
          function GetSurfaceHeight(x,z) return 0 end
          function makeUnit(id)
            local u={id=id, Dead=false}
            function u:GetPosition() return {id,0,0} end
            function u:GetCommandQueue() return {} end
            function u:IsMoving() return false end
            return u
          end
          units={makeUnit(1), makeUnit(2), makeUnit(3)}
          env=fafImportStrict(probeSource)
          Probe=env.GetProbe()
          Probe.Run('flat', units, nil, 10)
        ''')
        self.assertEqual(self.lua.eval('table.getn(formationCalls)'), 1)
        self.assertEqual(self.lua.eval('formationCalls[1].n'), 3)
        self.assertEqual(self.lua.eval('formationCalls[1].formation'), 'GrowthFormation')


if __name__ == '__main__':
    unittest.main()
