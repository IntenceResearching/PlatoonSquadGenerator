"""v125: engine-dump latch, candidate-block recovery, empty-queue grace, re-gather Move.

game_28302961 (v124, Hanna Oasis) produced three failures:

1. 11 MB game log: 8.6 MB were 1348 engine dumps ("Game object has been
   destroyed") from CanBuild on a destroyed factory that stayed in
   g.factories. The engine writes each dump BEFORE any pcall can catch the
   error, so protection cannot help -- the call must not be made. v125
   caches the per-factory capability probe, latches every object that once
   failed a probe (all later probes short-circuit), and drops the dead rec
   while keeping its produced units in the squad.
2. A 14/15 squad starved for 10+ minutes: one ambiguous candidate release
   (approach_ambiguous_stop -- empty queue mid-approach with the retry
   opt-in off) latched production.blocked='candidate_released' forever,
   so the missing unit was never ordered (canBuild=true the whole time).
   v125 keeps the fail-closed stop but self-clears candidate_* latches
   after CANDIDATE_BLOCK_TIMEOUT of quiet time.
3. The owner's re-gather gesture ("Move to the rally so they fly in
   again") dissolved the squad instead: every unit was released as a
   manual withdrawal. v125 keeps a Move/FormMove whose target lies in the
   unit's own assembly area (its slot or the rally within the arrival
   reach); any other command or any other target still releases.

These exercise the rally-125 overlay in mocked environments; they do not
reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD125 = ROOT / 'experiments/rally-125/PlatoonSquadGenerator'
MOD124 = ROOT / 'experiments/rally-124/PlatoonSquadGenerator'

# Three tanks; one lands at an outer formation slot beyond the arrival
# tolerance with an empty queue -- the game_28302961 trigger mechanism.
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

# One accepted staged unit with the batch still incomplete (the
# game_28302961 shape the owner saw: a created squad standing on the rally,
# waiting for the rest of the template) that then receives a player order.
PRELUDE_STAGED = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]; setup()
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  a=build(root,3001); a.pos={30,0,20}
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
  now=30; rt:Tick()
  tgt=g.units[1].stage.target
  a.pos={tgt[1],0,tgt[3]}; a.q={}
  now=40; rt:Tick()
  assert(logHas('approach_ended attempt=1 unit=3001'))
  assert(g.units[1].staged==true)
  assert(table.getn(g.units)==1)
'''


class CandidateBlockRecoveryV125Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD125
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_candidate_block_clears_after_timeout_not_before(self):
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          -- Probe the recovery exactly as ProductionTick drives it. The
          -- fixture root needs an unambiguous pause/repeat reading first.
          root.paused=false; root.PSGNativeRepeat=false
          p={enabled=true, blocked='candidate_released'}
          now=100
          assert(rt:InfluenceProductionRecovery(g,p)==true)
          assert(p.blocked=='candidate_released')
          now=250
          assert(rt:InfluenceProductionRecovery(g,p)==true,
                 'the fail-closed stop must hold before the timeout')
          assert(p.blocked=='candidate_released')
          assert(not logHas('influence_candidate_settled'))
          now=400
          assert(rt:InfluenceProductionRecovery(g,p)==false,
                 'a quiet candidate latch must self-clear after the timeout')
          assert(p.blocked==nil)
          assert(logHas('influence_candidate_settled cause=candidate_released'))
          -- A later ambiguity starts a fresh bounded cycle.
          p.blocked='candidate_foreign_release'
          now=410
          assert(rt:InfluenceProductionRecovery(g,p)==true)
          now=800
          assert(rt:InfluenceProductionRecovery(g,p)==false and p.blocked==nil)
          assert(logHas('influence_candidate_settled cause=candidate_foreign_release'))
        ''')

    def test_candidate_block_does_not_touch_protective_latches(self):
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          root.paused=false; root.PSGNativeRepeat=false
          p={enabled=true, blocked='guard_changed'}
          now=100
          rt:InfluenceProductionRecovery(g,p)
          now=10000
          rt:InfluenceProductionRecovery(g,p)
          assert(p.blocked=='guard_changed',
                 'protective latches are never timed clearable')
          assert(not logHas('influence_candidate_settled'))
        ''')

    def test_discrimination_rally_124_block_never_clears(self):
        old = fixture.MOD
        fixture.MOD = MOD124
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          root.paused=false; root.PSGNativeRepeat=false
          p={enabled=true, blocked='candidate_released'}
          now=100
          rt:InfluenceProductionRecovery(g,p)
          now=10000
          rt:InfluenceProductionRecovery(g,p)
          assert(p.blocked=='candidate_released',
                 'rally-124 latches candidate blocks forever (the deadlock)')
          assert(not logHas('influence_candidate_settled'))
        ''')


class EmptyQueueGraceV125Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD125
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_empty_queue_holds_through_grace_then_releases(self):
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          -- The retry opt-in is off (the game_28302961 setting): the empty
          -- queue must NOT instantly release the outer-slot unit.
          g.retryIdleMoves=false
          now=40; rt:Tick()
          assert(logHas('event=approach_empty_grace unit=1003'),
                 'the ambiguous empty queue must enter the grace hold')
          assert(not logHas('approach_ambiguous_stop'),
                 'no instant release without the retry opt-in')
          assert(g.released==0)
          assert(logHas('approach_ended attempt=1 unit=1001'))
          -- A real Stop still releases: one grace period later, explicitly.
          now=200; rt:Tick()
          assert(logHas('approach_ambiguous_stop unit=1003 grace=expired'))
          assert(g.released==1)
        ''')

    def test_refilled_queue_cancels_grace(self):
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          g.retryIdleMoves=false
          now=40; rt:Tick()
          assert(logHas('event=approach_empty_grace unit=1003'))
          -- The engine refills the queue toward the slot mid-grace.
          for _,e in ipairs(g.units) do
            if e.object==agents[3] and e.stage then
              agents[3].q={{commandType=2,x=e.stage.target[1],y=0,z=e.stage.target[3]}}
            end
          end
          now=60; rt:Tick()
          -- Even far past the original grace window the refilled unit is
          -- kept: the empty-queue timer was cancelled by the queue.
          now=250; rt:Tick()
          assert(not logHas('approach_ambiguous_stop'),
                 'a refilled queue must cancel the empty-queue grace')
          assert(g.released==0)
        ''')

    def test_discrimination_rally_124_releases_instantly(self):
        old = fixture.MOD
        fixture.MOD = MOD124
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_STRAND)
        self.runlua('''
          g.retryIdleMoves=false
          now=40; rt:Tick()
          assert(logHas('approach_ambiguous_stop'),
                 'rally-124 releases the empty-queue unit instantly')
          assert(g.released==1)
        ''')


class RegatherMoveV125Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD125
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_move_to_own_slot_keeps_staged_unit(self):
        self.runlua(PRELUDE_STAGED)
        self.runlua('''
          -- The owner's re-gather gesture: a Move back onto the unit's own
          -- assembly point must not dissolve the created squad.
          local e=g.units[1]
          a.q={{commandType=2,x=e.lastTarget[1],y=0,z=e.lastTarget[3]}}
          now=50; rt:Tick()
          assert(logHas('event=manual_restage_kept unit=3001'),
                 'a Move into the assembly area is a re-gather, not a withdrawal')
          assert(not logHas('manual_or_foreign_release'))
          assert(g.released==0)
          assert(table.getn(g.units)==1 and g.units[1].staged==true)
        ''')

    def test_move_to_rally_keeps_staged_unit(self):
        self.runlua(PRELUDE_STAGED)
        self.runlua('''
          -- The exact gesture from game_28302961: Move to the RALLY point
          -- (not necessarily the slot) so the units "fly in again".
          a.q={{commandType=2,x=g.rally[1],y=0,z=g.rally[3]}}
          now=50; rt:Tick()
          assert(logHas('event=manual_restage_kept unit=3001'))
          assert(g.released==0 and table.getn(g.units)==1)
        ''')

    def test_move_elsewhere_still_releases(self):
        self.runlua(PRELUDE_STAGED)
        self.runlua('''
          -- A Move out of the assembly area is a real withdrawal and must
          -- release exactly as before.
          a.q={{commandType=2,x=500,y=0,z=500}}
          now=50; rt:Tick()
          assert(logHas('manual_or_foreign_release unit=3001'))
          assert(logHas('event=external_queue_released unit=3001'))
          assert(g.released==1 and table.getn(g.units)==0)
        ''')

    def test_other_command_still_releases(self):
        self.runlua(PRELUDE_STAGED)
        self.runlua('''
          -- An Attack onto the rally area is not a Move: still a release.
          a.q={{commandType=10,x=g.rally[1],y=0,z=g.rally[3]}}
          now=50; rt:Tick()
          assert(logHas('manual_or_foreign_release unit=3001'))
          assert(g.released==1)
        ''')

    def test_discrimination_rally_124_dissolves_on_move(self):
        old = fixture.MOD
        fixture.MOD = MOD124
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_STAGED)
        self.runlua('''
          a.q={{commandType=2,x=g.rally[1],y=0,z=g.rally[3]}}
          now=50; rt:Tick()
          assert(logHas('manual_or_foreign_release unit=3001'),
                 'rally-124 treats the re-gather Move as a withdrawal')
          assert(g.released==1)
        ''')


class EngineDumpLatchV125Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD125
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_canbuild_result_cached_per_blueprint(self):
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          calls=0
          function root:CanBuild(bp) calls=calls+1; return bp=='tank' end
          assert(rt:Buildable(g,'tank')==true)
          assert(rt:Buildable(g,'tank')==true)
          assert(calls==1, 'a factory capability must be cached per blueprint')
          assert(rt:Buildable(g,'scout')==false)
          assert(rt:Buildable(g,'scout')==false)
          assert(calls==2, 'each blueprint probes exactly once')
        ''')

    def test_destroyed_factory_probed_once_then_pruned(self):
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          function logHas(needle)
            for _,s in ipairs(logs) do
              if string.find(tostring(s),needle,1,true) then return true end
            end
            return false
          end
          -- A helper factory whose object has been destroyed: every engine
          -- call on it raises the game's "Game object has been destroyed".
          doomed=make(11,true)
          probes=0
          function doomed:CanBuild(bp) probes=probes+1; error('Game object has been destroyed') end
          function root:CanBuild(bp) return bp=='tank' end
          table.insert(g.factories,{object=doomed,group=g})
          local before=table.getn(g.factories)
          -- The catalogue storm of game_28302961: many probes in a row.
          assert(rt:Buildable(g,'tank')==true, 'the healthy factory still answers')
          assert(rt:Buildable(g,'scout')==false)
          assert(rt:Buildable(g,'engineer')==false)
          assert(probes==1,
                 'a destroyed factory must be probed at most once, not once per blueprint')
          assert(table.getn(g.factories)==before-1,
                 'the dead rec must be pruned from the group')
          assert(logHas('event=factory_probe_dead'))
          -- And the latch keeps holding on any later pass.
          assert(rt:Buildable(g,'tank')==true)
          assert(probes==1)
        ''')

    def test_destroyed_root_probed_once_then_pruned(self):
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          probes=0
          function root:CanBuild(bp) probes=probes+1; error('Game object has been destroyed') end
          assert(rt:Buildable(g,'tank')==false)
          assert(rt:Buildable(g,'tank')==false)
          assert(probes==1, 'the destroyed root factory is probed once as well')
          assert(table.getn(g.factories)==0)
        ''')


if __name__ == '__main__':
    unittest.main()
