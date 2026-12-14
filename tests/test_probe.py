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


if __name__ == '__main__':
    unittest.main()
