"""Mock tests only: not evidence about native queue timing or multiplayer."""
import re
import unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'mods/legacy/FactoryProbeAuto08/lua/sim/auto_probe.lua').read_text()
HOOK = (ROOT / 'mods/legacy/FactoryProbeAuto08/hook/lua/simInit.lua').read_text()
PRELUDE = (ROOT / 'tests/test_factory_probe.py').read_text().split("PRELUDE = r'''", 1)[1].split("'''", 1)[0]

class EventProbeTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(PRELUDE)
        self.lua.execute('''tick=0; GetGameTick=function() return tick end
          IsGameOver=function() return tick>=800 end
          WaitTicks=function(n) coroutine.yield(n) end
          function step(co) local ok,n=coroutine.resume(co); if not ok then error(n) end; tick=tick+(n or 0) end
          function brain(units) return {Human=true, GetListOfUnits=function() return units end} end
        ''')
        self.lua.execute(SOURCE)
        self.lua.globals().a, self.lua.globals().b = object(), object()

    def lines(self): return list(self.lua.globals().logs.values())

    def test_assist_callback_and_follow_linked_to_main(self):
        self.lua.execute('''main=makeunit(1); assist=makeunit(2); assist.guard=main
          main.queue={{commandType=7,blueprintId='a',_c_object=a}, {commandType=7,blueprintId='b',_c_object=b}}
          ArmyBrains={[1]=brain({main,assist})}; co=coroutine.create(Run); step(co)
          main.queue={main.queue[2],main.queue[1]}; fire(assist,'start',makeunit(3))
          main.queue={main.queue[2],main.queue[1]}; step(co); step(co)''')
        lines = self.lines()
        event = next(x for x in lines if 'event=start' in x)
        seq = re.search(r'seq=(\d+)', event).group(1)
        self.assertIn('factory=2', event); self.assertIn('guard=1', event); self.assertIn('capture=captured', event)
        callback = next(x for x in lines if 'phase=callback seq='+seq+' ' in x)
        follow = next(x for x in lines if 'phase=follow seq='+seq+' ' in x)
        self.assertIn('factory=1', callback); self.assertIn('prior_tick=0', callback)
        self.assertIn('prior_queue=7:a:ud:1,7:b:ud:2', callback)
        self.assertIn('queue=7:b:ud:2,7:a:ud:1', callback)
        self.assertIn('queue=7:a:ud:1,7:b:ud:2', follow)
        self.assertTrue(all('0x' not in x for x in lines))

    def test_multiple_callbacks_coalesce_follow_and_budget_drops(self):
        self.lua.execute('''u=makeunit(1); u.queue={{commandType=7,_c_object=a}}; ArmyBrains={[1]=brain({u})}
          co=coroutine.create(Run); step(co); for i=1,5 do fire(u,'start',makeunit(i+2)) end; step(co); step(co)''')
        events = [x for x in self.lines() if 'event=start' in x]
        self.assertEqual(sum('capture=captured' in x for x in events), 4)
        self.assertEqual(sum('capture=tick_budget' in x for x in events), 1)
        follows = [x for x in self.lines() if 'phase=follow' in x]
        self.assertEqual(len(follows), 1)
        self.assertEqual(len(re.search(r'seq=([0-9,]+)', follows[0]).group(1).split(',')), 4)

    def test_untracked_root_and_cycles_are_reported(self):
        self.lua.execute('''u=makeunit(1); v=makeunit(2); u.guard=v; ArmyBrains={[1]=brain({u})};
          co=coroutine.create(Run); step(co); fire(u,'start',makeunit(4))''')
        self.assertTrue(any('capture=guard_untracked' in x for x in self.lines()))
        t=EventProbeTests();t.setUp()
        t.lua.execute('''u=makeunit(1); v=makeunit(2); u.guard=v; v.guard=u;
          ArmyBrains={[1]=brain({u,v})}; co=coroutine.create(Run); step(co); fire(u,'start',makeunit(4))''')
        self.assertTrue(any('capture=guard_cycle' in x for x in t.lines()))

    def test_queue_error_and_equality_error_are_not_captured(self):
        self.lua.execute('''u=makeunit(1); u.queue={}; ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          u.GetCommandQueue=function() error('bad') end; fire(u,'start',makeunit(2))''')
        self.assertTrue(any('capture=read_error' in x for x in self.lines()))
        self.assertTrue(any('reason=read_reset' in x for x in self.lines()))
        t=EventProbeTests();t.setUp()
        t.lua.execute("""u=makeunit(1); p=newproxy(true); getmetatable(p).__eq=function() error('bad') end; q=newproxy(p)
          u.queue={{_c_object=p}}; ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); step(co)
          u.queue={{_c_object=q}}; fire(u,'start',makeunit(2))""")
        self.assertTrue(any('capture=read_error' in x for x in t.lines()))
        self.assertTrue(any('reason=equality_reset' in x for x in t.lines()))

    def test_twenty_factories_rotation_and_one_human_guard(self):
        self.lua.execute('''us={}; for i=1,20 do us[i]=makeunit(i); us[i].queue={{_c_object=a}} end
          ArmyBrains={[1]=brain(us)}; co=coroutine.create(Run); while coroutine.status(co)~='dead' do step(co) end''')
        self.assertEqual(sum('event=registered' in x for x in self.lines()), 20)
        ids = {re.search(r'factory=(\d+)',x).group(1) for x in self.lines() if 'sample phase=periodic' in x}
        self.assertEqual(len(ids),20)
        t=EventProbeTests();t.setUp();t.lua.execute('''u=makeunit(1); ArmyBrains={[1]=brain({u}),[2]=brain({})}; co=coroutine.create(Run); step(co)''')
        self.assertTrue(any('disabled=expected_one_human' in x for x in t.lines()))
        self.assertTrue(t.lua.eval('u.callbacks.start==nil'))

    def test_long_queue_and_capture_without_window(self):
        self.lua.execute('''us={}; for i=1,9 do us[i]=makeunit(i) end
          for i=1,25 do us[1].queue[i]={_c_object=a} end
          ArmyBrains={[1]=brain(us)}; co=coroutine.create(Run); step(co)
          fire(us[1],'start',makeunit(20)); fire(us[9],'start',makeunit(21))''')
        self.assertTrue(any('phase=callback' in x and 'state=truncated_reset' in x for x in self.lines()))
        self.assertTrue(any('capture=truncated' in x for x in self.lines()))
        self.assertTrue(any('capture=root_unwindowed' in x for x in self.lines()))

    def test_hook_calls_original(self):
        self.lua.execute('''prior=0; BeginSession=function() prior=prior+1 end;
          __active_mods={{uid='platoon_factory_probe_auto_08',location='/test'}};
          import=function() return {Run=Run} end; ForkThread=function(fn) started=fn end''')
        self.lua.execute(HOOK); self.lua.execute('BeginSession()')
        self.assertEqual(self.lua.globals().prior, 1); self.assertTrue(self.lua.eval('started==Run'))

if __name__ == '__main__': unittest.main()
