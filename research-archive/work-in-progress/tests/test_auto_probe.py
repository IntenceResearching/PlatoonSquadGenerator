"""Mocked Lua tests; no claim to emulate native userdata or FAF multiplayer."""
import unittest
from pathlib import Path
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / 'mods/legacy/FactoryProbeAuto/lua/sim/auto_probe.lua').read_text()
HOOK = (ROOT / 'mods/legacy/FactoryProbeAuto/hook/lua/simInit.lua').read_text()
PRELUDE = (ROOT / 'tests/test_factory_probe.py').read_text().split("PRELUDE = r'''", 1)[1].split("'''", 1)[0]

class AutoTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(PRELUDE)
        self.lua.execute('''tick=0; GetGameTick=function() return tick end
          IsGameOver=function() return tick>=200 end
          WaitTicks=function(n) coroutine.yield(n) end
          function step(co) local ok,n=coroutine.resume(co); if not ok then error(n) end; tick=tick+(n or 0) end
          function brain(units) return {Human=true, GetListOfUnits=function() return units end} end
        ''')
        self.lua.execute(SOURCE)

    def test_discovers_twenty_and_follows_callbacks(self):
        self.lua.execute('''units={}; for i=1,20 do units[i]=makeunit(i); units[i].queue={{commandType=7,blueprintId='a'}} end
          ArmyBrains={[1]=brain(units)}; co=coroutine.create(Run); step(co);
          fire(units[20], 'start', makeunit(99)); while coroutine.status(co)~='dead' do step(co) end
          fire(units[20], 'start', makeunit(98))''')
        lines = list(self.lua.globals().logs.values())
        self.assertEqual(sum('event=registered' in x for x in lines), 20)
        self.assertEqual(sum('event=start' in x for x in lines), 1)
        self.assertTrue(any('sample tick1=' in x and 'cross=-' in x for x in lines))
        self.assertTrue(any('finished reason=' in x for x in lines))
        self.assertLessEqual(sum('sample tick1=' in x for x in lines), 20)

    def test_no_multihuman_registration(self):
        self.lua.execute('''u=makeunit(1); ArmyBrains={[1]=brain({u}),[2]=brain({})}; co=coroutine.create(Run); step(co)''')
        self.assertIn('disabled=expected_one_human', self.lua.globals().logs[1])
        self.assertTrue(self.lua.eval('u.callbacks.start==nil'))

    def test_distinct_userdata_comparison_and_no_raw_addresses(self):
        a, b = object(), object()
        self.lua.globals().a = a
        self.lua.globals().b = b
        self.lua.execute('''u=makeunit(1); u.queue={{commandType=7,blueprintId='a',_c_object=a},
          {commandType=7,blueprintId='a',_c_object=b}}; ArmyBrains={[1]=brain({u})};
          co=coroutine.create(Run); step(co); step(co)''')
        line = next(x for x in self.lua.globals().logs.values() if 'sample tick1=' in x)
        self.assertIn('same1=10/01', line)
        self.assertIn('cross=10/01', line)
        self.assertNotIn('0x', line)

    def test_missing_and_failing_queue_are_isolated(self):
        self.lua.execute('''u=makeunit(1); u.GetCommandQueue=function() error('bad') end
          ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run); while coroutine.status(co)~='dead' do step(co) end''')
        self.assertTrue(any('errors=' in x and not x.endswith('errors=0') for x in self.lua.globals().logs.values() if 'finished' in x))

    def test_repeated_registration_and_captured_factory(self):
        self.lua.execute('''u=makeunit(1); ArmyBrains={[1]=brain({u})}; co=coroutine.create(Run)
          for i=1,12 do step(co) end; fire(u, 'OnCaptured'); u.army=2; fire(u, 'start', makeunit(3))''')
        self.assertEqual(self.lua.eval('table.getn(u.callbacks.start)'), 1)
        self.assertFalse(any('event=start' in x for x in self.lua.globals().logs.values()))

    def test_hook_calls_prior_and_starts_once(self):
        self.lua.execute('''prior=0; BeginSession=function() prior=prior+1 end
          __active_mods={{uid='platoon_factory_probe_auto_06',location='/test'}}
          import=function(path) return {Run=Run} end
          ForkThread=function(fn) started=fn end''')
        self.lua.execute(HOOK)
        self.lua.execute('BeginSession()')
        self.assertEqual(self.lua.globals().prior, 1)
        self.assertTrue(self.lua.eval('started == Run'))

if __name__ == '__main__':
    unittest.main()
