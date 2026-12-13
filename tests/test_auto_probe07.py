"""Tests with mocks; native engine userdata behavior remains unverified."""
import unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'mods/legacy/FactoryProbeAuto07/lua/sim/auto_probe.lua').read_text()
HOOK = (ROOT / 'mods/legacy/FactoryProbeAuto07/hook/lua/simInit.lua').read_text()
PRELUDE = (ROOT / 'tests/test_factory_probe.py').read_text().split("PRELUDE = r'''", 1)[1].split("'''", 1)[0]

class TrackingTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(PRELUDE)
        self.lua.execute('''tick=0; GetGameTick=function() return tick end
          IsGameOver=function() return tick>=650 end
          WaitTicks=function(n) coroutine.yield(n) end
          function step(co) local ok,n=coroutine.resume(co); if not ok then error(n) end; tick=tick+(n or 0) end
          function brain(units) return {Human=true, GetListOfUnits=function() return units end} end
        ''')
        self.lua.execute(SOURCE)
        self.lua.globals().a, self.lua.globals().b, self.lua.globals().c = object(), object(), object()

    def lines(self):
        return list(self.lua.globals().logs.values())

    def test_movement_disappearance_and_reappearance(self):
        self.lua.execute('''u=makeunit(1); u.queue={{commandType=7,blueprintId='a',_c_object=a},
          {commandType=7,blueprintId='a',_c_object=b},{commandType=7,blueprintId='b',_c_object=c}}
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          u.queue={u.queue[2],u.queue[3],u.queue[1]}; step(co)
          u.queue={u.queue[1],u.queue[2]}; step(co)
          u.queue[3]={commandType=7,blueprintId='a',_c_object=a}; step(co)''')
        samples = [x for x in self.lines() if 'sample tick=' in x]
        self.assertEqual(len(samples), 4)
        self.assertIn('7:a:ud:1,7:a:ud:2,7:b:ud:3', samples[0])
        self.assertIn('7:a:ud:2,7:b:ud:3,7:a:ud:1', samples[1])
        self.assertIn('7:a:ud:2,7:b:ud:3', samples[2])
        self.assertIn('7:a:ud:2,7:b:ud:3,7:a:ud:4', samples[3])
        self.assertTrue(all('0x' not in x for x in samples))

    def test_equal_values_are_marked_ambiguous(self):
        self.lua.execute('''u=makeunit(1); u.queue={{commandType=7,_c_object=a},{commandType=7,_c_object=a}}
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)''')
        sample = next(x for x in self.lines() if 'sample tick=' in x)
        self.assertEqual(sample.count(':ud:amb'), 2)

    def test_truncated_reset_does_not_keep_previous_identity(self):
        self.lua.execute('''u=makeunit(1); u.queue={{commandType=7,_c_object=a}}
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          for i=2,25 do u.queue[i]={commandType=7,_c_object=b} end; step(co)
          u.queue={{commandType=7,_c_object=a}}; step(co)''')
        lines = self.lines()
        self.assertTrue(any('truncated_reset' in x for x in lines))
        self.assertTrue(any('tick=20 ' in x and ':ud:3' in x for x in lines))

    def test_window_expiration_changes_scope_and_twenty_discovered(self):
        self.lua.execute('''us={}; for i=1,20 do us[i]=makeunit(i); us[i].queue={{commandType=7,_c_object=a}} end
          ArmyBrains={[1]=brain(us)}; co=coroutine.create(Run)
          while coroutine.status(co)~='dead' do step(co) end''')
        lines = self.lines()
        self.assertEqual(sum('event=registered' in x for x in lines), 20)
        factories = {line.split('factory=')[1].split()[0] for line in lines if 'sample tick=' in line}
        self.assertEqual(len(factories), 20)
        self.assertTrue(any('window=1 ' in x for x in lines))
        self.assertTrue(any('window=17 ' in x for x in lines))

    def test_new_factories_and_one_human_guard(self):
        self.lua.execute('''u=makeunit(1); us={}; ArmyBrains={[1]=brain(us)}; co=coroutine.create(Run); step(co)
          us[1]=u; for i=1,25 do step(co) end''')
        self.assertTrue(any('event=registered' in x for x in self.lines()))
        self.assertTrue(any('sample tick=' in x for x in self.lines()))
        other = TrackingTests(); other.setUp()
        other.lua.execute('''u=makeunit(1); ArmyBrains={[1]=brain({u}),[2]=brain({})}; co=coroutine.create(Run); step(co)''')
        self.assertIn('disabled=expected_one_human', other.lines()[0])
        self.assertTrue(other.lua.eval('u.callbacks.start==nil'))

    def test_equality_error_resets_and_is_reported(self):
        self.lua.execute("""u=makeunit(1); p=newproxy(true); getmetatable(p).__eq=function() error('bad eq') end;
          q=newproxy(p); u.queue={{commandType=7,_c_object=p}};
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          u.queue={{commandType=7,_c_object=q}}; step(co); step(co)""")
        lines = self.lines()
        self.assertTrue(any('reason=equality_reset' in x for x in lines))
        self.assertTrue(any('tick=20 ' in x and ':ud:2' in x for x in lines))

    def test_hook_and_capture(self):
        self.lua.execute('''prior=0; BeginSession=function() prior=prior+1 end
          __active_mods={{uid='platoon_factory_probe_auto_07',location='/test'}}
          import=function(path) return {Run=Run} end; ForkThread=function(fn) started=fn end''')
        self.lua.execute(HOOK); self.lua.execute('BeginSession()')
        self.assertEqual(self.lua.globals().prior, 1)
        self.assertTrue(self.lua.eval('started==Run'))
        self.lua.execute('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          fire(u,'OnCaptured'); u.army=2; fire(u,'start',makeunit(3)); step(co)''')
        self.assertFalse(any('event=start' in x for x in self.lines()))

if __name__ == '__main__':
    unittest.main()
