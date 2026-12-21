"""v126: approach queue forensics -- who removed the Move?

game_28302961 answered "why 14/15" but left the owner's sharper question
open: WHO removed the approach Move from unit 345 -- the engine losing the
command, or something intercepting it? The log held no evidence: an empty
queue is invisible in retrospect. v126 records the live queue of every
approach-stage unit and logs TRANSITIONS only (bounded, no per-tick spam):

* state=ours      -- our own approach Move is still queued
* state=empty     -- the order is gone, with the distance to the staging
                     point at that moment (far = it did not just arrive)
* state=foreign:  -- a foreign command was observed (commandType, head
                     x,z or :target, queue depth)

The ambiguous-stop release then carries last_state=/foreign_seen= plus a
compact per-flight history, so the next log answers the question factually:
foreign_seen=1 means a player/widget command was observed; last_state=empty
with foreign_seen=0 means the Move vanished between two ticks without ever
being replaced (engine drop or an instant Stop -- the log will say exactly
what is observable and nothing more).

These exercise the rally-126 overlay in mocked environments; they do not
reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD126 = ROOT / 'experiments/rally-126/PlatoonSquadGenerator'

# One tank, one approach Move, then the forensics under test.
PRELUDE = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]; setup()
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  agents={}; a=build(root,1001); a.pos={30,0,20}
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
  function logCount(needle)
    local n=0
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then n=n+1 end
    end
    return n
  end
  now=30; rt:Tick()
  tgt=g.units[1].stage.target
'''


class QueueForensicsV126Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD126
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_vanished_move_is_forensically_recorded(self):
        """Empty mid-flight: the log names the state, tick and distance.

        The game_28302961 unit-345 shape: the approach Move disappears far
        from the staging point and nothing in the old log explains it. The
        watch logs the ours->empty transition with distance, the release
        carries last_state/foreign_seen, and the history preserves the
        sequence -- while the v125 behaviour (grace, then bounded release)
        is unchanged.
        """
        self.runlua(PRELUDE)
        self.runlua('''
          -- The game_28302961 setting: the "Повтор Move" opt-in is OFF.
          g.retryIdleMoves=false
          -- Mid-flight: our approach Move is still queued.
          now=40; rt:Tick()
          assert(not logHas('approach_queue_watch'))
          -- The order vanishes far from the staging point (pos stays at 30,20).
          a.q={}; now=50; rt:Tick()
          assert(logHas('approach_queue_watch unit=1001 attempt=1 state=empty'),
                 'the vanishing must be recorded as a state transition')
          assert(logHas('approach_empty_grace'))
          -- The v125 grace still holds production fail-closed for 150 ticks.
          now=120; rt:Tick()
          assert(not logHas('approach_ambiguous_stop'))
          now=200; rt:Tick()
          assert(logHas('approach_ambiguous_stop'))
          assert(logHas('grace=expired last_state=empty foreign_seen=0'))
          assert(logHas('approach_queue_history unit=1001 attempt=1'))
          assert(logHas('ours'),
                 'the history must show the Move was ours before it vanished')
          assert(logHas('empty'))
          -- Bloat guard: exactly one transition line for one vanished Move.
          assert(logCount('approach_queue_watch')==1,
                 'transition-only logging, no per-tick spam')
        ''')

    def test_foreign_interception_logs_the_command(self):
        """A non-Move command mid-approach is an interception, and the log
        already names it (external_queue_released carries type/x/z). The
        release stays fail-closed exactly as in v125."""
        self.runlua(PRELUDE)
        self.runlua('''
          now=40; rt:Tick()
          a.q={{commandType=3,x=500,z=500}}; now=50; rt:Tick()
          assert(logHas('external_queue_released'))
          assert(logHas('queue=type=3 count=1 x=500 z=500'),
                 'the intercepting command must be named in the log')
          assert(table.getn(g.units)==0)
        ''')

    def test_regather_move_then_vanish_marks_foreign_seen(self):
        """The owner's re-gather gesture (a Move to the rally) is kept, and
        the watch records it as a foreign command -- honestly, because it is
        one relative to the approach contract. A later vanishing then
        releases with foreign_seen=1 and the history shows the foreign Move.
        """
        self.runlua(PRELUDE)
        self.runlua('''
          now=40; rt:Tick()
          -- The player drags a Move onto the rally point (the re-gather
          -- gesture of v125): it is kept, not treated as a withdrawal.
          a.q={{commandType=2,x=50,y=0,z=50}}; now=50; rt:Tick()
          assert(logHas('manual_restage_kept'))
          assert(logHas('approach_queue_watch'),
                 'the foreign Move must appear as a state transition')
          assert(logHas('state=foreign:2:50,50'))
          -- Then the queue vanishes far from the staging point, with the
          -- v125 grace semantics (retry opt-in off).
          g.retryIdleMoves=false
          a.q={}; now=60; rt:Tick()
          assert(logHas('state=empty'))
          now=210; rt:Tick()
          assert(logHas('grace=expired last_state=empty foreign_seen=1'))
          assert(logHas('foreign:2:50,50'),
                 'the history must preserve the foreign Move observation')
        ''')

    def test_normal_arrival_is_unchanged_and_silent(self):
        """A Move that simply completes at the staging point stays exactly
        the v125 flow (approach_ended, staged) and the forensics add no
        lines: the empty-after-arrival transition is not a mystery."""
        self.runlua(PRELUDE)
        self.runlua('''
          now=40; rt:Tick()
          a.pos={tgt[1],0,tgt[3]}; a.q={}
          now=50; rt:Tick()
          assert(logHas('approach_ended attempt=1 unit=1001'))
          -- (Quota 1 completes the squad, so the unit is dispatched; the
          -- v125 staged semantics are covered by test_v125_lua50.py.)
          assert(logCount('approach_queue_watch')==0,
                 'a normal arrival is no forensic event')
          assert(not logHas('approach_queue_history'))
        ''')


if __name__ == '__main__':
    unittest.main()
