"""v124: fail-safe staging -- live retry gate, empty-queue timeout, shore acceptance.

game_28302584 (v123) stranded one interceptor forever: it completed its
GrowthFormation move at an outer formation slot (17.8 from the target) that
lies outside the arrival tolerance (stagingRadius+3 ~= 14.05), its queue
emptied, the stall timers (which require a non-empty queue) never ran, and
the recovery retry gate compared the ring-slot target to the rally -- a
comparison no slot approach can pass (spread >= 6), so approach_retry was
dead code (0 uses in the whole log). Net effect: silent infinite
phase='staging', invisible to both ready= and stage_none.

v124 (owner directive: robustness first, orders only slightly adjusted,
never forbidden):

1. The "rally has not moved since planning" guard compares the PLANNED
   centre (e.stage.center), not the slot target: the v90 recovery chain
   (approach_retry -> quickReturns -> approach_stuck_excluded) is alive.
2. An empty-queue straggler is bounded too: a non-idle ('Busy') unit or an
   idle unit whose retry is blocked (rally moved) gets the same bounded
   approach_timeout outcome (stalled=, queue=empty) -> retry from held ->
   approach_abandoned after STAGE_RETRY_LIMIT. No infinite silent states.
3. Shore acceptance (owner's scan design): a pure air unit whose assembly
   point lies across a landscape transition (water point, land rally) is
   accepted at the nearest reachable-landscape point -- found by an
   expanding search from the extreme point, the same radius applied once
   more from it -- bounded by the displacement guard. Orders are never
   moved; water rallies stay allowed.

These exercise the rally-124 overlay in mocked environments; they do not
reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD124 = ROOT / 'experiments/rally-124/PlatoonSquadGenerator'
MOD123 = ROOT / 'experiments/rally-123/PlatoonSquadGenerator'

# Three tanks; one lands at an outer formation slot beyond the arrival
# tolerance with an empty queue -- the game_28302584 mechanism (619).
PRELUDE_STRAND = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]; setup()
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  agents={}
  for i=1,3 do agents[i]=build(root,1000+i); agents[i].pos={30,0,20+i} end
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
  -- First staging tick: one formation move for the whole micro-batch.
  now=30; rt:Tick()
  tgt=g.units[1].stage.target
  -- The engine lands the units at their GrowthFormation slots and empties
  -- the queues. Two slots are inside the tolerance, the outer one is not.
  agents[1].pos={tgt[1],0,tgt[3]}; agents[1].q={}
  agents[2].pos={tgt[1]+7,0,tgt[3]}; agents[2].q={}
  agents[3].pos={tgt[1]+11,0,tgt[3]}; agents[3].q={}
'''

# Same scene, but the pure-air unit can only land on the shore: the assembly
# point is over water (terrain below surface for x>102), the rally is on
# land, and the engine drops the unit on land beyond the plain tolerance.
PRELUDE_SHORE = '''
  function GetTerrainHeight(x,z) if x>102 then return -2 end return 0 end
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]
  action('rally',{}, {100,0,100}); action('move',{}, {120,0,120})
  action('patrol',{}, {130,0,130})
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  a=build(root,2001); a.pos={30,0,20}
  a.air=true; a.land=false
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
  now=30; rt:Tick()
  tgt=g.units[1].stage.target
  -- The ring slot is over water (x>102): the unit lands on the nearest
  -- shore (land), beyond the plain arrival tolerance of the water point.
  a.pos={95,0,tgt[3]}; a.q={}
'''


class RetryGateV124Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD124
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_stranded_slot_recovers_via_retry(self):
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          -- The outer-slot unit is beyond the arrival tolerance: v123 left
          -- it silently stranded forever. v124 retries it (the gate compares
          -- the planned centre, not the slot) and the retry completes.
          now=40; rt:Tick()
          assert(logHas('approach_retry unit=1003'),
                 'stranded unit must be retried, not silently parked')
          assert(not logHas('approach_timeout'),
                 'the retry must fire before any timeout')
          -- The engine completes the retried move: the unit reaches the slot.
          tgt=g.units[1].stage and g.units[1].stage.target or nil
          agents[3].pos={65.24,0,54.24}; agents[3].q={}
          for _,e in ipairs(g.units) do
            if e.object==agents[3] and e.stage then
              agents[3].pos={e.stage.target[1],0,e.stage.target[3]}
            end
          end
          now=50; rt:Tick()
          assert(logHas('approach_ended attempt=1 unit=1003'),
                 'the retried unit must be counted as arrived')
        ''')

    def test_rally_moved_blocks_retry_then_bounded_timeout(self):
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          -- The player moves the rally (tracking continues: the effective
          -- assembly point and its source move together). The "not moved
          -- since planning" guard must block the retry (its real intent),
          -- and the empty-queue straggler must still be bounded by the
          -- same timeout outcome.
          g.rally={80,0,80}; g.assemblyRally={80,0,80}; g.assemblySource={80,0,80}
          now=40; rt:Tick()
          assert(not logHas('approach_retry'),
                 'retry must not fire after the rally moved')
          now=340; rt:Tick()
          assert(logHas('approach_timeout unit=1003'),
                 'blocked straggler must hit the bounded timeout')
          assert(logHas('queue=empty'),
                 'the timeout must be visible as the empty-queue variant')
        ''')

    def test_busy_empty_queue_bounded_by_timeout(self):
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          -- A non-idle ('Busy') unit with an empty queue is outside every
          -- pre-v124 branch: no arrival, no recovery, no stall timer.
          agents[3].IsUnitState=function(self,s)
            if s=='Busy' then return true end
            return s=='Attached' and self.attached or s=='Idle' and self.idle or nil
          end
          now=40; rt:Tick()
          assert(not logHas('approach_retry'),
                 'a Busy unit is not retried')
          now=340; rt:Tick()
          assert(logHas('approach_timeout unit=1003'),
                 'a Busy empty-queue straggler must hit the bounded timeout')
          assert(logHas('queue=empty'))
        ''')

    def test_discrimination_rally_123_is_silent(self):
        old = fixture.MOD
        fixture.MOD = MOD123
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          now=40; rt:Tick()
          assert(not logHas('approach_retry'),
                 'rally-123 has the dead retry gate: no retry')
          assert(not logHas('approach_ended attempt=1 unit=1003'),
                 'rally-123 strands the outer-slot unit forever')
          now=340; rt:Tick()
          assert(not logHas('queue=empty'),
                 'rally-123 has no empty-queue timeout')
        ''')


class ShoreAcceptanceV124Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD124
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_air_unit_on_shore_counts_arrived(self):
        self.runlua(PRELUDE_SHORE)
        self.runlua('''
          assert(tgt[1]>102, 'the ring slot must be over water')
          now=40; rt:Tick()
          assert(logHas('approach_ended attempt=1 unit=2001'),
                 'a pure air unit landed on the shore must count as arrived')
          assert(logHas('shore=true'),
                 'the shore acceptance must be visible in the log')
          assert(not logHas('approach_retry'),
                 'an accepted shore unit needs no retry')
        ''')

    def test_discrimination_rally_123_strands_shore_unit(self):
        old = fixture.MOD
        fixture.MOD = MOD123
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_SHORE)
        self.runlua('''
          now=40; rt:Tick()
          assert(not logHas('approach_ended attempt=1 unit=2001'),
                 'rally-123 cannot accept a shore landing')
          assert(not logHas('shore=true'))
        ''')


if __name__ == '__main__':
    unittest.main()
