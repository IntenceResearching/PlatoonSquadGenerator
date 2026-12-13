"""Mock tests do not prove FAF behavior, safety, completeness, or net determinism."""
import re
import unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT=Path(__file__).resolve().parents[1]
SOURCE=(ROOT/'mods/legacy/FactoryProbeAuto11/lua/sim/auto_probe.lua').read_text()
HOOK=(ROOT/'mods/legacy/FactoryProbeAuto11/hook/lua/simInit.lua').read_text()
PRELUDE=(ROOT/'tests/test_factory_probe.py').read_text().split("PRELUDE = r'''",1)[1].split("'''",1)[0]

class Probe11Tests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(PRELUDE)
        self.lua.execute('''
          tick=0; GetGameTick=function() return tick end
          IsGameOver=function() return tick>=800 end
          WaitTicks=function(n) coroutine.yield(n) end
          function step(co) local ok,n=coroutine.resume(co); if not ok then error(n) end; tick=tick+(n or 0) end
          function brain(units) return {Human=true, GetListOfUnits=function() return units end} end
        ''')
        self.lua.execute(SOURCE)
    def runlua(self,s): return self.lua.execute(s)
    def lines(self): return list(self.lua.globals().logs.values())

    def test_paused_queue_and_current_snapshot(self):
        self.runlua('''root=makeunit('53'); root.paused=true
          function root:IsPaused() return self.paused end
          function root:GetNumBuildOrders(c) assert(c=='ALLUNITS'); return 3 end
          root.queue={{commandType=7,blueprintId='a'},{commandType=7,blueprintId='a'},{commandType=7,blueprintId='b'}}
          root.UnitBeingBuilt=makeunit('77'); ArmyBrains={[1]=brain({root})}; co=coroutine.create(Run); step(co)''')
        line=next(s for s in self.lines() if 'phase=periodic' in s)
        for v in ['factory=53','paused=true','building=true','orders=3','current=77','current_fraction=1', 'queue_n=3','queue=7:a,7:a,7:b']:
            self.assertIn(v,line)

    def test_start_callback_snapshot_linked_by_serial(self):
        self.runlua('''u=makeunit(1); u.queue={{commandType=7,blueprintId='x'}}
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co); fire(u,'start',makeunit(9))''')
        event=next(s for s in self.lines() if 'event=start' in s)
        seq=re.search(r'seq=(\d+)',event).group(1)
        self.assertIn('capture=captured',event)
        self.assertTrue(any('phase=callback seq='+seq+' ' in s and 'queue=7:x' in s for s in self.lines()))

    def test_four_callback_snapshots_per_tick(self):
        self.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          for i=1,5 do fire(u,'start',makeunit(i+10)) end''')
        e=[s for s in self.lines() if 'event=start' in s]
        self.assertEqual(sum('capture=captured' in s for s in e),4)
        self.assertEqual(sum('capture=tick_budget' in s for s in e),1)

    def test_missing_queue_and_long_queue_are_explicit(self):
        self.runlua('''u=makeunit(1); function u:GetCommandQueue() error('bad') end
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          u.GetCommandQueue=function(self) return self.queue end
          for i=1,25 do u.queue[i]={commandType=7,blueprintId='a'} end; fire(u,'built',makeunit(3))''')
        self.assertTrue(any('queue_n=unknown queue=unknown' in s for s in self.lines()))
        self.assertTrue(any('queue_n=25' in s and 'truncated' in s for s in self.lines()))
        self.assertTrue(all('0x' not in s for s in self.lines()))

    def test_unknown_optional_apis_not_false_or_zero(self):
        self.runlua('''u=makeunit(1); u.IsPaused=function() error('unavailable') end
          u.IsUnitState=function() error('unavailable') end; u.GetNumBuildOrders=function() error('unavailable') end
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)''')
        line=next(s for s in self.lines() if 'phase=periodic' in s)
        self.assertIn('paused=unknown building=unknown orders=unknown',line)

    def test_twenty_factories_rotate_no_duplicate_registration(self):
        self.runlua('''units={}; for i=1,20 do units[i]=makeunit(i) end
          ArmyBrains={[1]=brain(units)}; co=coroutine.create(Run); while coroutine.status(co)~='dead' do step(co) end''')
        self.assertEqual(sum('event=registered' in s for s in self.lines()),20)
        ids={re.search(r'factory=(\d+)',s).group(1) for s in self.lines() if 'phase=periodic' in s}
        self.assertEqual(len(ids),20)
        self.assertEqual(self.lua.eval('table.getn(units[1].callbacks.start)'),1)

    def test_one_human_guard_capture_and_end_inactive(self):
        self.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u}),[2]=brain({})}; co=coroutine.create(Run); step(co)''')
        self.assertTrue(any('disabled=expected_one_human' in s for s in self.lines()))
        self.assertTrue(self.lua.eval('u.callbacks.start==nil'))
        t=Probe11Tests(); t.setUp(); t.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          fire(u,'OnCaptured'); u.army=2; fire(u,'start',makeunit(3)); while coroutine.status(co)~='dead' do step(co) end; fire(u,'built',makeunit(3))''')
        self.assertFalse(any('event=start' in s or 'event=built' in s for s in t.lines()))
        self.assertTrue(any('finished reason=' in s for s in t.lines()))

    def test_hook_preserves_prior_and_module_never_issues_orders(self):
        self.runlua('''prior=0; BeginSession=function() prior=prior+1 end
          __active_mods={{uid='platoon_factory_probe_auto_11',location='/test'}}
          import=function() return {Run=Run} end; ForkThread=function(fn) started=fn end''')
        self.runlua(HOOK); self.runlua('BeginSession()')
        self.assertEqual(self.lua.globals().prior,1); self.assertTrue(self.lua.eval('started==Run'))
        for forbidden in ['IssueMove(', 'IssueForm', 'IssueClear', 'GetUnitsAroundPoint']:
            self.assertNotIn(forbidden,SOURCE)

if __name__ == '__main__': unittest.main()
