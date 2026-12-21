"""v123: rally unreachable escalation + bind-time recount.

game_28301389 (v122, Hanna Oasis) exposed two defects the v122 checklist
did not cover:

1. g3, 48 tanks AFK: 625x approach_wait reason=path_unreachable (ticks
   12003->30858, all group=3). pathProbe calls u:CanPathTo(rally); if any
   batch member cannot path, the whole batch is never issued, the cache is
   dropped and the attempt repeats ~every 30 ticks -- with no escalation,
   no fault, no UI message, no skipped "poisoned" unit and no culprit name
   in the log (approach_wait for this path carried neither unit= nor
   coordinates, unlike the safetyWait branch). Only 2 approaches of 2 units
   landed all game; the other 46+ tanks never received orders. The owner
   reproduced it deterministically ("new order -- same error"). v123 names
   the culprit (unit=/x=/z=/fails= on approach_wait) and escalates to a
   distinct rally_unreachable event after PATH_UNREACHABLE_LIMIT=10
   consecutive failures. Logging only: no fault, no skip, no safety move.

2. g1, "13/15??": 15 units physically in the rally zone (1:1 with the
   template) but the manager wrote 13/15. The mod never counted
   already-produced interceptors (H2 confirmed by the owner, H1 rejected):
   tracked went 5->8->14->13, never 15, production hit the fail-closed
   candidate_released guard (tick 21579) and deadlocked until the owner
   manually ordered the missing two. Units built before/at template bind
   never entered tracked -- the OnUnitBuilt path even notes "an unseen
   pre-enrollment build remains unclaimable". v123 adds a bind-time recount
   (Methods:AdoptPresentUnits): at first factory bind, already-present
   units at the factory passing the idle-claim eligibility checks are
   adopted into g.units (event=bind_adopted), before production starts, so
   they are not blocked by a non-quiet ledger.

These exercise the rally-123 overlay in mocked environments; they do not
reproduce FAF/LuaPlus or prove the game behaviour.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD123 = ROOT / 'experiments/rally-123/PlatoonSquadGenerator'
MOD122 = ROOT / 'experiments/rally-122/PlatoonSquadGenerator'

PRELUDE_UNREACHABLE = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  assert(rt:Configure(1,root)); g=rt.current[1]; setup()
  assert(rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true))
  function GetUnitsInRect() return nil end
  agents={}
  for i=1,20 do agents[i]=build(root,1000+i); agents[i].pos={30,0,20+i} end
  -- One batch member deterministically cannot path to the rally
  -- (game_28301389 g3: CanPathTo(rally) stably false for this point).
  agents[1].CanPathTo=function(self,point) return false end
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
'''

# Bind-time recount: units already produced BEFORE Configure (make, not
# build -- no OnStartBuild/OnUnitBuilt fires), sitting at the factory pad.
# GetUnitsInRect must return them before Configure runs Install.
PRELUDE_ADOPT = '''
  rt=Runtime.New(); root=make(10,true); template(root)
  prebuilt={}
  for i=1,2 do prebuilt[i]=make(2000+i,false); prebuilt[i].pos={20,0,20} end
  function GetUnitsInRect(x1,z1,x2,z2) return prebuilt end
  assert(rt:Configure(1,root)); g=rt.current[1]
  function logHas(needle)
    for _,s in ipairs(logs) do
      if string.find(tostring(s),needle,1,true) then return true end
    end
    return false
  end
  function trackedCount() return #g.units end
'''


class RallyUnreachableV123Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD123
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_UNREACHABLE)

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_unreachable_names_culprit_and_escalates(self):
        self.runlua('''
          now=30; rt:Tick()
          -- The wait event now names the culprit unit and its coordinates
          -- (game_28301389 logged 625 such waits naming nobody).
          assert(logHas('approach_wait reason=path_unreachable unit=1001'),
                 'approach_wait must carry the culprit unit')
          assert(logHas(' x=30'), 'approach_wait must carry the culprit x')
          assert(logHas(' z=21'), 'approach_wait must carry the culprit z')
          assert(logHas('fails=1'), 'first failure must report fails=1')
          assert(not logHas('rally_unreachable'),
                 'no escalation before the limit')
          -- Ten consecutive failures escalate to a distinct event.
          for t=40,200,10 do now=t; rt:Tick() end
          assert(logHas('rally_unreachable'),
                 'episode must escalate after PATH_UNREACHABLE_LIMIT failures')
          assert(logHas('unit=1001'), 'escalation must name the culprit')
          -- The batch was never issued: nobody got a move order.
          assert(table.getn(calls)==0, 'unreachable batch must never be issued')
        ''')

    def test_discrimination_rally_122_is_silent(self):
        # Same script on the previous overlay: approach_wait carries no
        # unit/coords and there is no escalation event at all.
        old = fixture.MOD
        fixture.MOD = MOD122
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_UNREACHABLE)
        self.runlua('''
          now=30; rt:Tick()
          assert(logHas('approach_wait reason=path_unreachable'),
                 'rally-122 does log the wait')
          assert(not logHas('approach_wait reason=path_unreachable unit=1001'),
                 'rally-122 names no culprit')
          for t=40,200,10 do now=t; rt:Tick() end
          assert(not logHas('rally_unreachable'),
                 'rally-122 has no escalation event')
        ''')


class BindAdoptV123Tests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD123
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_ADOPT)

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_bind_adopts_already_produced_units(self):
        self.runlua('''
          -- Two tanks already stood at the factory before Configure; the
          -- bind-time recount adopts them without any production event.
          assert(trackedCount()==2,
                 'pre-built units must be adopted at bind, got '..trackedCount())
          assert(logHas('bind_adopted'), 'adoption must be logged')
          assert(logHas('unit=2001'), 'first adopted unit must be named')
          assert(logHas('unit=2002'), 'second adopted unit must be named')
          assert(logHas('bp=tank'), 'adopted blueprint must be logged')
        ''')

    def test_discrimination_rally_122_does_not_adopt(self):
        # Same scene on the previous overlay: pre-enrollment builds remain
        # unclaimable, so nothing is adopted at bind.
        old = fixture.MOD
        fixture.MOD = MOD122
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua(PRELUDE_ADOPT)
        self.runlua('''
          assert(trackedCount()==0,
                 'rally-122 must not adopt pre-enrollment builds')
          assert(not logHas('bind_adopted'),
                 'rally-122 has no bind adoption')
        ''')


if __name__ == '__main__':
    unittest.main()
