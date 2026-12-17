"""v98: 'Idle' is not a FAF unit state, and probing it must never fault a group.

game_28281570 (v97 in a real match):
`warning: [PSG_PLAYTEST] group=2 fault=Invalid enum value Idle` — both groups
faulted at 7/20 and 6/20 and stopped producing. The runtime used
`IsUnitState('Idle')` in five places; the mock fixture silently answered that
query, so no test ever saw the engine error.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-98/PlatoonSquadGenerator/lua/runtime.lua'


class IdleProbe(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_the_invalid_state_is_never_queried(self):
        source = RUNTIME.read_text(encoding='utf-8')
        self.assertNotIn("IsUnitState('Idle')", source.split('local function unitIdle', 1)[1].split('local function queue', 1)[1],
                         'the runtime must not query the invalid Idle state')
        self.assertIn("IsUnitState('Busy')", source)

    def test_idle_means_empty_queue_and_not_busy(self):
        self.runlua('''
          -- The engine raises for the invalid enum; the probe must swallow that
          -- and answer "not idle" instead of faulting the caller.
          function makeUnit(queue, busy)
            local u=make(10,true)
            u.q=queue or {}
            u.busy=busy==true
            function u:IsUnitState(s)
              if s=='Idle' then error('Invalid enum value Idle') end
              return s=='Busy' and self.busy or nil
            end
            return u
          end
          idleUnit=makeUnit({}, false)
          movedUnit=makeUnit({{commandType=10,x=100,z=100}}, false)
          busyUnit=makeUnit({}, true)
          -- A probe that raises for EVERY state must answer 'not idle', not throw.
          brokenUnit=make(10,true)
          function brokenUnit:IsUnitState() error('boom') end
        ''')
        self.assertTrue(self.ev('Runtime.UnitIdle(idleUnit)'))
        self.assertFalse(self.ev('Runtime.UnitIdle(movedUnit)'), 'a unit with work is not idle')
        self.assertFalse(self.ev('Runtime.UnitIdle(busyUnit)'), 'a busy unit is not idle')
        self.assertFalse(self.ev('Runtime.UnitIdle(brokenUnit)'), 'a failing probe is not evidence of idleness')

    def test_move_retry_does_not_fault_the_group(self):
        """The switch is on by default, so this path runs in every match."""
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          assert(g.retryIdleMoves==true, 'the Move switch must stay on by default')
          root.q={}; root.paused=false; root.PSGNativeRepeat=false
          function root:GetNumBuildOrders() return table.getn(self.q) end
          function IssueBuildFactory(units,bp,n) return nil end
          function IsCommandDone(h) return true end
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          for t=10,600,10 do now=t; rt:Tick() end
          assert(g.fault==nil, 'group faulted: '..tostring(g.fault))
        ''')


if __name__ == '__main__':
    unittest.main()
