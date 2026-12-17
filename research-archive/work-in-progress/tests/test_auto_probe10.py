"""Mock-only tests. Do not establish native lifecycle, game timing or net safety."""
import re
import unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'mods/legacy/FactoryProbeAuto10/lua/sim/auto_probe.lua').read_text()
HOOK = (ROOT / 'mods/legacy/FactoryProbeAuto10/hook/lua/simInit.lua').read_text()
PRELUDE = (ROOT / 'tests/test_factory_probe.py').read_text().split("PRELUDE = r'''", 1)[1].split("'''", 1)[0]

class Probe10Tests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(PRELUDE)
        self.lua.execute('''tick=0; GetGameTick=function() return tick end
          IsGameOver=function() return tick>=800 end
          WaitTicks=function(n) coroutine.yield(n) end
          function step(co) local ok,n=coroutine.resume(co); if not ok then error(n) end; tick=tick+(n or 0) end
          function brain(units) return {Human=true, GetListOfUnits=function() return units end} end
          function position(u,x,z) u.GetPosition=function() return {x,0,z} end end
        ''')
        self.lua.execute(SOURCE)

    def lines(self): return list(self.lua.globals().logs.values())
    def runlua(self, text): return self.lua.execute(text)

    def test_callback_pair_and_sample_follow(self):
        self.runlua('''root=makeunit(1); assist=makeunit(2); assist.guard=root
          ArmyBrains={[1]=brain({root,assist})}; co=coroutine.create(Run); step(co)
          unit=makeunit(3); position(unit,3,4); position(assist,0,0)
          fire(assist,'start',unit); unit.queue={{commandType=4}}; fire(assist,'built',unit)
          unit.queue={{commandType=10}}; step(co); step(co)''')
        lines=self.lines(); event=next(x for x in lines if 'event=built' in x)
        self.assertIn('start_guard=1',event); self.assertIn('guard=1',event)
        self.assertIn('same_object=true',event); self.assertIn('same_builder=true',event)
        seq=re.search(r'watch_seq=(\d+)',event).group(1)
        self.assertTrue(any('sample seq='+seq+' ' in x and 'phase=callback' in x and 'queue=4' in x and 'distance=5' in x for x in lines))
        self.assertTrue(any('sample seq='+seq+' ' in x and 'phase=follow' in x and 'queue=10' in x for x in lines))
        self.assertTrue(all('0x' not in x for x in lines))

    def test_decimal_string_ids_from_faf_are_correlated(self):
        self.runlua('''root=makeunit('42'); assistant=makeunit('43'); assistant.guard=root
          ArmyBrains={[1]=brain({root,assistant})}; co=coroutine.create(Run); step(co)
          u=makeunit('100'); fire(assistant,'start',u); fire(assistant,'built',u)''')
        event=next(x for x in self.lines() if 'event=built' in x)
        self.assertIn('factory=43',event); self.assertIn('guard=42',event)
        self.assertIn('unit=100',event); self.assertIn('same_object=true',event)
        self.assertIn('same_builder=true',event); self.assertIn('start_guard=42',event)
        self.assertTrue(any('event=start' in x and 'id_status=decimal_string' in x for x in self.lines()))
        self.assertTrue(any('event=registered' in x and 'id_status=decimal_string' in x for x in self.lines()))

    def test_mixed_id_types_and_invalid_strings(self):
        self.runlua('''u=makeunit('001'); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          a=makeunit('00023'); fire(u,'start',a); a.EntityId=23; fire(u,'built',a)
          b=makeunit('not-an-id'); fire(u,'start',b)''')
        lines=self.lines(); built=next(x for x in lines if 'event=built' in x)
        self.assertIn('unit=23',built); self.assertIn('same_object=true',built)
        self.assertTrue(any('event=start' in x and 'unit=unknown' in x and 'status=unavailable' in x for x in lines))

    def test_id_getter_failure_is_distinguishable_from_string(self):
        self.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          a=makeunit(5); a.GetEntityId=function() error('missing') end; fire(u,'start',a)''')
        self.assertTrue(any('event=start' in x and 'status=unavailable' in x and 'id_status=read_error' in x for x in self.lines()))

    def test_different_object_and_builder_reported(self):
        self.runlua('''a=makeunit(1); b=makeunit(2); ArmyBrains={[1]=brain({a,b})}; co=coroutine.create(Run); step(co)
          fire(a,'start',makeunit(3)); fire(b,'built',makeunit(3))''')
        line=next(x for x in self.lines() if 'event=built' in x)
        self.assertIn('same_object=false',line); self.assertIn('same_builder=false',line)

    def test_unobserved_start_and_guard_error(self):
        self.runlua('''u=makeunit(1); u.GetGuardedUnit=function() error('bad') end
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co); fire(u,'built',makeunit(2))''')
        line=next(x for x in self.lines() if 'event=built' in x)
        self.assertIn('start_tick=unknown',line); self.assertIn('same_object=unknown',line); self.assertIn('guard=unknown',line)

    def test_queue_failure_and_truncation(self):
        self.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          a=makeunit(2); a.GetCommandQueue=function() error('x') end; fire(u,'built',a)
          b=makeunit(3); for i=1,9 do b.queue[i]={commandType=i} end; fire(u,'built',b)''')
        samples=[x for x in self.lines() if 'sample ' in x]
        self.assertIn('queue=unknown',samples[0]); self.assertIn('queue=1,2,3,4,5,6,7,8,truncated',samples[1])

    def test_watch_budget_and_expiration(self):
        self.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          for i=1,50 do fire(u,'built',makeunit(i+10)) end
          while tick<90 do step(co) end; fire(u,'built',makeunit(100))''')
        lines=[x for x in self.lines() if 'event=built' in x]
        self.assertEqual(sum('watch=budget' in x for x in lines),2)
        self.assertIn('watch=started',lines[-1])

    def test_start_budget_and_duplicate(self):
        self.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          for i=1,257 do fire(u,'start',makeunit(i+10)) end; fire(u,'start',makeunit(11))''')
        self.assertTrue(any('event=start' in x and 'status=budget' in x for x in self.lines()))
        self.assertTrue(any('event=start' in x and 'status=duplicate' in x for x in self.lines()))

    def test_twenty_factory_and_no_multihuman(self):
        self.runlua('''units={}; for i=1,20 do units[i]=makeunit(i) end
          ArmyBrains={[1]=brain(units)}; co=coroutine.create(Run); for i=1,40 do step(co) end''')
        self.assertEqual(sum('event=registered' in x for x in self.lines()),20)
        self.assertEqual(self.lua.eval('table.getn(units[1].callbacks.start)'),1)
        other=Probe10Tests(); other.setUp(); other.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u}),[2]=brain({})}; co=coroutine.create(Run); step(co)''')
        self.assertTrue(any('disabled=expected_one_human' in x for x in other.lines()))
        self.assertTrue(other.lua.eval('u.callbacks.start==nil'))

    def test_captured_factory_inactive_and_no_restart_after_end(self):
        self.runlua('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          fire(u,'OnCaptured'); u.army=2; fire(u,'start',makeunit(3));
          while coroutine.status(co)~='dead' do step(co) end; fire(u,'built',makeunit(3))''')
        self.assertFalse(any('event=start' in x or 'event=built' in x for x in self.lines()))
        self.assertTrue(any('finished reason=' in x for x in self.lines()))

    def test_hook_and_no_commands(self):
        self.runlua('''prior=0; BeginSession=function() prior=prior+1 end;
          __active_mods={{uid='platoon_factory_probe_auto_10',location='/test'}};
          import=function() return {Run=Run} end; ForkThread=function(fn) started=fn end''')
        self.runlua(HOOK); self.runlua('BeginSession()')
        self.assertEqual(self.lua.globals().prior,1); self.assertTrue(self.lua.eval('started==Run'))
        for forbidden in ['IssueMove(', 'IssueForm', 'IssueClear', 'GetUnitsAroundPoint']:
            self.assertNotIn(forbidden,SOURCE)

if __name__ == '__main__': unittest.main()
