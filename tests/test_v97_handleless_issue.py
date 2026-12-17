"""v97: a nil handle from IssueBuildFactory is a normal result, not a freeze.

Evidence game_28281447 (v95 in a real match): `event=production_result ok=true
type=nil zero=false` twice, all 25 requested units were built - and the group sat
at `blocked=unknown_result` with `issued={}` from tick 64266 to the end of the
log. The second blueprint of the plan was never ordered because the latch never
cleared, so the squad stayed at 25/35 forever.

The fix has two halves, both checked here: nil (successful call) does not latch,
and the latch cannot outlive the issued ledger.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-97/PlatoonSquadGenerator/lua/runtime.lua'


class HandlelessIssueTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')
        production.ManagerProductionTests.prepare(self)

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_nil_handle_orders_the_rest_of_the_plan(self):
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick()
          assert(table.getn(orders)==1, 'first request missing')
          assert(orders[1].bp=='tank' and orders[1].count==2, 'wrong first request')
          assert(g.production.blocked==nil, 'a nil handle latched production')
          assert(g.production.issued.tank==2, 'reservation must be kept for accounting')
          -- Both tanks appear; the reservations drain and the last blueprint
          -- of the plan must then be ordered.
          a=build(root,101); b=build(root,102)
          assert(g.production.issued.tank==0, 'observed starts must consume reservations')
          now=now+10; rt:Tick()
          assert(table.getn(orders)==2, 'the rest of the plan was never ordered')
          assert(orders[2].bp=='scout' and orders[2].count==1)
          assert(g.production.blocked==nil)
        ''')

    def test_nil_handle_without_any_start_still_latches(self):
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick()
          assert(g.production.blocked==nil)
          -- No build start ever shows up: the shared grace window must latch
          -- instead of issuing the same request again for the whole match.
          -- (The other blueprint of the plan may still be requested; only the
          -- unobserved tank request must never be repeated.)
          for t=10,900,10 do now=t; rt:Tick() end
          assert(g.production.blocked=='unknown_result', 'a silent request must latch')
          local tanks=0
          for _,o in ipairs(orders) do if o.bp=='tank' then tanks=tanks+1 end end
          assert(tanks==1, 'the unobserved tank request was re-ordered '..tanks..' times')
        ''')

    def test_latch_clears_once_the_ledger_drains(self):
        self.runlua('''
          -- A transient native error: the request raised once, later calls are
          -- normal nil-handle issues.
          failed=false
          function IssueBuildFactory(units,bp,n)
            table.insert(orders,{bp=bp,count=n})
            if not failed then failed=true; error('partial native issue') end
            return nil
          end
          rt:Tick()
          assert(g.production.blocked=='unknown_result', 'a raised call must latch')
          -- The units the plan wanted show up anyway, so nothing is unknown any
          -- more: the latch must clear and only the deficit may be ordered.
          a=build(root,101); b=build(root,102)
          rt:Tick()
          assert(g.production.blocked==nil, 'the latch outlived the issued ledger')
          assert(table.getn(orders)==2 and orders[2].bp=='scout' and orders[2].count==1)
          assert(g.production.unknownNativeIssue==nil, 'the stale marker must be cleared')
        ''')


if __name__ == '__main__':
    unittest.main()
