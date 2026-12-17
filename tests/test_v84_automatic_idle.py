"""Automatic search integration; Lua mocks are not an engine/save-load test."""
import unittest
import test_v84_atomic_idle_claim as atomic


class AutomaticIdleTests(unittest.TestCase):
    runlua = atomic.AtomicIdleClaimTests.runlua

    def setUp(self):
        atomic.AtomicIdleClaimTests.setUp(self)
        self.runlua('''
          root.paused=false; root.q={}
          function root:GetNumBuildOrders() return 0 end
          buildCalls=0
          function IssueBuildFactory() buildCalls=buildCalls+1; return 42 end
          function IsCommandDone() return true end
        ''')

    def test_tick_claims_before_replacement_and_counts_it(self):
        self.runlua('''
          function GetUnitsInRect() return {candidate} end
          now=20; rt:Tick()
          assert(table.getn(g.units)==2 and g.units[2].object==candidate)
          assert(g.production.status=='idle_search_claimed' and buildCalls==0)
          assert(table.getn(calls)==0)
        ''')

    def test_search_waits_for_cap_and_only_empty_observed_query_allows_build(self):
        self.runlua('''
          function GetUnitsInRect() return {} end
          rt:ProductionTick(g)
          assert(g.production.status=='idle_search_no_candidates' and buildCalls==0)
          g.rallyScan.status='capped'; g.rallyScan.radius=60
          now=now+10; rt:ProductionTick(g)
          assert(buildCalls==1 and g.production.waiting==42)
        ''')

    def test_unknown_query_and_invalid_registry_never_authorize_replacement(self):
        self.runlua('''
          g.rallyScan.status='capped'; g.rallyScan.radius=60
          function GetUnitsInRect() return nil end
          rt:ProductionTick(g)
          assert(g.production.status=='idle_search_unknown' and buildCalls==0)
          ScenarioInfo.PSGV84IdleSession.valid=false; now=now+10; rt:ProductionTick(g)
          assert(g.production.status=='idle_search_registry_unavailable' and buildCalls==0)
        ''')

    def test_waiter_survives_full_256_group_production_rotation(self):
        self.runlua('''
          local other=Runtime.New(); local f=make(300,true); template(f); f.paused=false
          other:Configure(1,f); f.q={}; local h=other.current[1]
          h.rally={100,0,100}; local a=build(f,301); a.pos={100,0,100}
          h.units[1].phase='held'; h.units[1].staged=true; h.units[1].departed=true
          build(f,302); table.remove(h.units,2)
          h.production={enabled=true,army=1,issued={},active={},activeProducer={},
            nativeRepeat=false,status='ready',issuedCalls=1}
          other.productionLocks[f]=h.production
          function f:GetNumBuildOrders() return 0 end
          other:UpdateRallyScan(h)
          function GetUnitsInRect() queries=queries+1; return {} end
          queries=0; rt:ProductionTick(g); other:ProductionTick(h)
          assert(h.production.status=='idle_search_query_budget' and queries==1)
          -- Service ticks every 10 ticks, with up to 256 groups per runtime.
          -- g is called first, but h must retain its place until its turn.
          now=now+2560; rt:ProductionTick(g)
          assert(g.production.status=='idle_search_waiting_turn' and queries==1)
          other:ProductionTick(h)
          assert(h.production.status=='idle_search_no_candidates' and queries==2 and buildCalls==0)
        ''')

    def test_abandoned_waiter_expires_without_authorizing_its_production(self):
        self.runlua('''
          local other=Runtime.New(); local f=make(300,true); template(f); f.paused=false
          other:Configure(1,f); f.q={}; local h=other.current[1]
          h.rally={100,0,100}; local a=build(f,301); a.pos={100,0,100}
          h.units[1].phase='held'; h.units[1].staged=true; h.units[1].departed=true
          build(f,302); table.remove(h.units,2)
          h.production={enabled=true,army=1,issued={},active={},activeProducer={},
            nativeRepeat=false,status='ready',issuedCalls=1}
          other.productionLocks[f]=h.production
          function f:GetNumBuildOrders() return 0 end
          other:UpdateRallyScan(h)
          function GetUnitsInRect() queries=queries+1; return {} end
          queries=0; rt:ProductionTick(g); other:ProductionTick(h)
          assert(h.production.status=='idle_search_query_budget')
          now=now+5121; rt:ProductionTick(g)
          assert(g.production.status=='idle_search_no_candidates' and queries==2)
          assert(h.production.status=='idle_search_query_budget' and buildCalls==0)
        ''')

    def test_fair_queue_serves_other_runtime_despite_first_runtime_order(self):
        self.runlua('''
          local other=Runtime.New(); local f=make(300,true); template(f); f.paused=false
          other:Configure(1,f); f.q={}; local h=other.current[1]
          h.rally={100,0,100}; local a=build(f,301); a.pos={100,0,100}
          h.units[1].phase='held'; h.units[1].staged=true; h.units[1].departed=true
          local b=build(f,302); table.remove(h.units,2)
          h.production={enabled=true,army=1,issued={},active={},activeProducer={},
            nativeRepeat=false,status='ready',issuedCalls=1}
          other.productionLocks[f]=h.production
          function f:GetNumBuildOrders() return 0 end
          other:UpdateRallyScan(h); assert(h.rallyScan.status=='searching')
          function GetUnitsInRect() queries=queries+1; return {} end
          queries=0; rt:ProductionTick(g); other:ProductionTick(h)
          assert(queries==1 and h.production.status=='idle_search_query_budget')
          now=now+10; rt:ProductionTick(g)
          assert(g.production.status=='idle_search_waiting_turn' and queries==1)
          other:ProductionTick(h)
          assert(h.production.status=='idle_search_no_candidates' and queries==2 and buildCalls==0)
        ''')


if __name__ == '__main__': unittest.main()
