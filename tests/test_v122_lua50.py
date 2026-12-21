"""v122: staging timeout (step 2 of the owner's speed-up plan).

game_28298023 batch7 lost ~1700 ticks to the recovery cycle after
approach_timeout (16 events; issued 15391, first timeout 16156, recovered
17983): the no-progress detector waited a full 600 ticks on units that
carried the mod's approach move and never moved. v122 halves the window to
300 (STAGE_TIMEOUT) and logs stalled= on the event for the before/after
measurement. game_28300726 (v120) had zero timeouts after the v118/v119
ring-slot work -- this bounds the detector for when congestion recurs.

These exercise the rally-122 overlay in mocked environments; they do not
reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD122 = ROOT / 'experiments/rally-122/PlatoonSquadGenerator'
MOD121 = ROOT / 'experiments/rally-121/PlatoonSquadGenerator'

PRELUDE = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]; setup()
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  agents={}
  for i=1,20 do agents[i]=build(root,1000+i); agents[i].pos={30,0,20+i} end
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
  function stagedCount()
    local n=0
    for _,e in ipairs(g.units) do if e.stage~=nil then n=n+1 end end
    return n
  end
'''


class StagingTimeoutV122Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD122
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE)

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_timeout_fires_at_301_stalled_ticks_and_requeues(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1 and stagedCount()==8, 'first batch must stage')
          -- 270 ticks without movement: still inside the 300-tick window.
          -- (The flight system uses the free slot for the next held batch --
          -- that is v118 behaviour, unrelated to the timeout window.)
          now=300; rt:Tick()
          assert(not logHas('approach_timeout'), 'must not fire before the window')
          assert(table.getn(calls)==2, 'second flight takes the free slot')
          -- 301 ticks: the v122 window fires, with the stall duration logged.
          now=331; rt:Tick()
          assert(logHas('approach_timeout'), 'timeout must fire at 301')
          assert(logHas('stalled=301'), 'stalled= must report the stall duration')
          assert(logHas('retry=1 limit=4'), 'retry bound is unchanged')
          assert(logHas('stage_retry_queued'), 'unit must be queued for retry')
          assert(g.released==0, 'a timed out member must not be released')
          -- The flight dies with its members, so the retry batch of the
          -- same units is issued in the same tick (v90 contract, kept).
          assert(table.getn(calls)==3, 'retry batch must be issued')
          assert(logHas('event=approach_issued attempt=3'), 'same units re-issued')
          assert(stagedCount()==16, 'both flights are on their way again')
        ''')

    def test_moving_unit_never_times_out(self):
        # The progress rule must stay intact: any real movement keeps
        # resetting progressAt, so the tighter window cannot fire on a
        # unit that is actually travelling.
        self.runlua('''
          now=30; rt:Tick()
          assert(stagedCount()==8, 'first batch must stage')
          for t=130,1000,100 do
            for _,a in ipairs(agents) do a.pos[1]=a.pos[1]+10 end
            now=t; rt:Tick()
          end
          assert(not logHas('approach_timeout'),
                 'a moving unit must never hit the no-progress window')
          assert(not logHas('approach_ended'),
                 'units move sideways forever; nobody arrives in this scene')
          assert(g.released==0, 'no release from the progress detector')
          -- The flight system may stage a second batch from the free slot;
          -- at least the first flight must still be on its way.
          assert(stagedCount()>=8, 'the first flight must stay staged')
        ''')

    def test_discrimination_rally_121_keeps_the_600_window(self):
        # Same script on the previous overlay: no fire at 301 stalled
        # ticks, fire only past 600 -- the behaviour delta is exactly the
        # constant this build changes.
        old = fixture.MOD
        fixture.MOD = MOD121
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE)
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1 and stagedCount()==8)
          now=331; rt:Tick()
          assert(not logHas('approach_timeout'),
                 'rally-121 must not fire at 301 stalled ticks')
          now=631; rt:Tick()
          assert(logHas('approach_timeout'),
                 'rally-121 must fire past its 600-tick window')
        ''')


if __name__ == '__main__':
    unittest.main()
