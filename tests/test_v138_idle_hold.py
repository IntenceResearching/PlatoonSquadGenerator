"""v138: a squad must not wait forever for an idle-unit search.

The mod prefers to fill a squad with units that already exist and stand idle
near the rally; only a finished search may fall back to ordering new ones. That
search needs a quiet production ledger for the whole army, and in a real game
with several groups building the ledger is never quiet.

`game_238023_28325773` (coop `faf_coop_u01`, 11 groups, mission completed):

* group 2 (army 8) stood at count=10/20 from tick 37207 to the end (45037) --
  7830 ticks, 13 minutes -- with `production status=idle_search_ledger_unresolved`
  and `issued={}`: it neither searched nor ordered;
* group 6 lost 2583 ticks the same way, group 3 1611, group 1 540;
* 24 such spans in the log, 13 of them longer than 300 ticks.

The fix holds the squad for at most `IDLE_SEARCH_HOLD_TICKS` (300 ticks, 30 s)
and then orders the real deficit; the search keeps its turn for the next cycle.

Maui is not involved here; the world is the runtime mock, so this checks the
decision, not the engine.
"""
import unittest
from pathlib import Path

import test_playtest_runtime as fixture
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD138 = ROOT / 'experiments/rally-138/PlatoonSquadGenerator'

# A squad of ten; the factory only records what it was asked to build.
FACTORY = '''
  root.q={}; root.paused=false; root.PSGNativeRepeat=false; root.naval=false
  native=0; orders={}; built={}
  function root:GetNumBuildOrders() return native end
  function IsCommandDone() return true end
  function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); native=native+n end
  function patrol() return {{commandType=16,x=100,y=0,z=100},{commandType=16,x=120,y=0,z=120}} end
  function step10() step(10); arriveOrders() end
  function run(n) for i=1,n do step10() end end
  plan('tank',10)
  assert(rt:Action(1,'production_enable',{},nil,{groupId=g.id,expectedRevision=g.revision,nativeRepeat=false}).key
    =='production_started')
  g.retryIdleMoves=true
  -- Another group of the same army has work in its own ledger: the army-wide
  -- gate that guards the search stays shut, exactly as in the game log.
  local other={}
  function block_army() rt.productionLocks[other]={army=1,issued={},active={},blocked='unattributed_build'} end
  function unblock_army() rt.productionLocks[other]=nil end
  -- The rally scan is a state machine of its own; this test owns its state so
  -- the search gate is reached on the first tick instead of after a warm-up.
  function search_at_rally()
    rt.UpdateRallyScan=function() end
    g.rallyScan={x=g.rally[1],z=g.rally[3],radius=60,status='searching'}
  end
'''


def boot(case):
    old, v127.MOD127 = v127.MOD127, MOD138
    try:
        v127.boot(case)
    finally:
        v127.MOD127 = old
    case.runlua(FACTORY)


class Base(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        boot(self)


class IdleSearchHoldTests(Base):
    def test_a_blocked_search_holds_the_squad_without_ordering(self):
        self.runlua('''
          search_at_rally(); block_army(); run(8)
          assert(g.production.status=='idle_search_ledger_unresolved',
            'status='..tostring(g.production.status))
          assert(native==0 and table.getn(orders)==0,'nothing may be ordered while the search is held')
          assert(logCount('event=idle_search_released')==0,'not released yet')
        ''')

    def test_the_hold_expires_and_the_deficit_is_ordered(self):
        self.runlua('''
          search_at_rally(); block_army(); run(40)
          assert(native==10,'the deficit is ordered, native='..tostring(native))
          assert(table.getn(orders)==1 and orders[1].bp=='tank' and orders[1].count==10,
            'orders='..tostring(table.getn(orders)))
          assert(logCount('event=idle_search_released')==1,'one release line, not one per tick')
        ''')

    def test_the_hold_is_measured_from_the_first_refusal(self):
        self.runlua('''
          search_at_rally(); block_army(); run(25)
          assert(native==0 and table.getn(orders)==0,'ordered too early')
          run(8)
          assert(native==10,'not ordered after the hold, native='..tostring(native))
        ''')

    def test_the_release_line_is_bounded(self):
        self.runlua('''
          search_at_rally(); block_army(); run(120)
          assert(logCount('event=idle_search_released')<=8,'the release line is capped')
        ''')


if __name__ == '__main__':
    unittest.main()
