"""v136 wait -> expanding idle search -> claim baseline.

The world is a mock.  It checks the mod's decisions, not native FAF pathing,
command provenance, or the safety of recruiting an arbitrary idle unit.
"""
from pathlib import Path
import unittest

import test_playtest_runtime as fixture
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD136 = ROOT / 'experiments/rally-136/PlatoonSquadGenerator'


class IdleSearchTests(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        old = v127.MOD127
        v127.MOD127 = MOD136
        try:
            v127.boot(self)
        finally:
            v127.MOD127 = old
        self.runlua(r'''
          root.paused=false; root.q={}; root.PSGNativeRepeat=false
          native=0; orders={}
          function root:GetNumBuildOrders() return native end
          function root:IsPaused() return false end
          function IssueBuildFactory(units,bp,n)
            table.insert(orders,{bp=bp,count=n}); native=native+n; return 1
          end
          function IsCommandDone() return true end

          -- Two completed planes provide the current-cycle completion evidence.
          -- The second is then observed as completed but not tracked in g.units;
          -- this is the mock state for the idle-claim experiment, not a native
          -- explanation of how that state arose.
          plan('plane',2)
          a=produce(root,'plane',50,50); a.pos={50,0,50}; a.idle=true
          candidate=produce(root,'plane',65,50); candidate.pos={65,0,50}; candidate.idle=true
          table.remove(g.units,2)
          g.production={enabled=true,army=1,issued={},active={},activeProducer={},
            nativeRepeat=false,status='ready',issuedCalls=1,blocked=nil}
          rt.productionLocks[root]=g.production

          -- One tracked plane has already reached its grid cell.  The other
          -- plane is 15 units from the rally, outside the initial radius 5.
          rt:RefreshGrid(g)
          local e=g.units[1]
          e.phase='held'; e.staged=true; e.departed=true; e.commanded=true; e.baseline={}
          e.slot=g.grid.slots[1]; e.object.pos={e.slot.x,0,e.slot.z}; e.object.q={}
          candidate.q={}
          queries=0
          function GetUnitsInRect(x1,z1,x2,z2)
            queries=queries+1
            if candidate.pos[1]>=x1 and candidate.pos[1]<=x2
              and candidate.pos[3]>=z1 and candidate.pos[3]<=z2 then
              return {candidate}
            end
            return {}
          end
        ''')

    def test_waiting_first_arrival_does_not_query_or_claim(self):
        self.runlua(r'''
          g.units[1].phase='exit'; g.units[1].staged=nil
          candidate.pos={50,0,50}
          now=30
          rt:UpdateRallyScan(g)
          assert(g.rallyScan.status=='waiting_first_arrival')
          assert(g.rallyScan.radius==5 and queries==0)
          local r=rt:ClaimIdleCandidates(g)
          assert(r.status=='unavailable' and r.claimed==0)
          assert(queries==0 and table.getn(g.units)==1)
        ''')

    def test_expanding_search_claims_candidate_before_replacement(self):
        # The production service calls automaticIdleSearch before considering a
        # replacement order.  Until the radius reaches the candidate, the group
        # waits; at radius 15 the same production path claims it.
        for expected_tick in range(10, 101, 10):
            self.runlua('step(10)')
            self.assertEqual(self.ev('now'), expected_tick)
            self.assertEqual(self.ev('g.rallyScan.status'), 'searching')
            self.assertEqual(self.ev('g.production.status'), 'idle_search_no_candidates')
            self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev('g.rallyScan.radius'), 14)

        self.runlua('step(10)')
        self.assertEqual(self.ev('now'), 110)
        self.assertEqual(self.ev('g.rallyScan.radius'), 15)
        self.assertEqual(self.ev('g.production.status'), 'idle_search_claimed')
        self.assertEqual(self.ev('table.getn(g.units)'), 2)
        self.assertTrue(self.ev('g.units[2].object==candidate and g.units[2].idleClaim'))
        self.assertEqual(self.ev('table.getn(orders)'), 0)
        self.assertEqual(self.ev('table.getn(candidate.q)'), 0)

        # The next scan observes the claimed member; this is still only a mock
        # observation, not proof of native arrival or dispatch behavior.
        self.runlua('step(10)')
        self.assertEqual(self.ev('g.rallyScan.status'), 'found')
        self.assertEqual(self.ev('g.rallyScan.found'), 2)
        self.assertEqual(self.ev('table.getn(g.units)'), 2)


if __name__ == '__main__':
    unittest.main()
