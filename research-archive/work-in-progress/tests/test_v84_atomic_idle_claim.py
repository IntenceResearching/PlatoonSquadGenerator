"""Experimental idle claim primitive; mocks do not prove native atomicity."""
from pathlib import Path
import unittest
import test_v84_idle_inspection as inspection


class AtomicIdleClaimTests(unittest.TestCase):
    def setUp(self):
        inspection.IdleInspectionTests.setUp(self)
        self.lua.execute('''
          local built=build(root,102); built.pos={65,0,50}
          table.remove(g.units,2) -- observed completed, currently not tracked
          g.production={enabled=true,army=1,issued={},active={},activeProducer={},
              nativeRepeat=false,status='ready',issuedCalls=1}
          rt.productionLocks[root]=g.production
          rt:UpdateRallyScan(g); assert(g.rallyScan.status=='searching')
          function claim() return rt:ClaimIdleCandidates(g) end
        ''')

    runlua = inspection.IdleInspectionTests.runlua

    def test_lifecycle_marker_invalidation_blocks_claim(self):
        self.runlua('''
          ScenarioInfo.PSGV84IdleSession.valid=false
          assert(claim().status=='registry_unavailable' and table.getn(g.units)==1)
          assert(queries==0 and table.getn(calls)==0)
        ''')

    def test_changed_scenario_or_marker_fails_closed(self):
        self.runlua('''
          ScenarioInfo={size={512,512}}
          assert(claim().status=='registry_unavailable' and table.getn(g.units)==1)
        ''')
        self.setUp()
        self.runlua('''
          ScenarioInfo.PSGV84IdleSession={valid=true}
          assert(claim().status=='registry_unavailable' and table.getn(g.units)==1)
        ''')

    def test_second_module_instance_invalidates_both_registries(self):
        source = (Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua').read_text()
        self.lua.globals().SecondRuntime = self.lua.execute(source)
        self.runlua('''
          local second=SecondRuntime.New()
          assert(ScenarioInfo.PSGV84IdleSession.valid==false)
          assert(claim().status=='registry_unavailable' and table.getn(g.units)==1)
          assert(second:ClaimIdleCandidates(g).status=='registry_unavailable')
        ''')

    def test_invalidation_during_query_prevents_insertion(self):
        self.runlua('''
          function GetUnitsInRect()
            ScenarioInfo.PSGV84IdleSession.valid=false
            return {candidate}
          end
          assert(claim().claimed==0 and table.getn(g.units)==1)
          assert(table.getn(calls)==0)
        ''')

    def test_claim_is_atomic_and_counts_toward_the_production_deficit(self):
        self.runlua('''
          local r=claim(); assert(r.status=='claimed' and r.claimed==1)
          assert(table.getn(g.units)==2 and g.units[2].object==candidate)
          assert(g.units[2].idleClaim and g.units[2].commanded and g.units[2].staged)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
          assert(claim().claimed==0)
          root.q={}; function root:GetNumBuildOrders() return 0 end
          buildCalls=0; function IssueBuildFactory() buildCalls=buildCalls+1; return 5 end
          rt:ProductionTick(g); assert(buildCalls==0 and not g.production.waiting)
        ''')

    def test_rechecks_between_queries_and_never_overwrites_changed_queue(self):
        self.runlua('''
          local queries=0
          function GetUnitsInRect()
            queries=queries+1
            if queries==2 then candidate.q={{commandType=2,x=2,z=2}} end
            return {candidate}
          end
          local r=claim(); assert(r.claimed==0 and table.getn(g.units)==1)
          assert(candidate.q[1].x==2 and table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_last_recheck_rejects_new_membership_and_ledger_change(self):
        self.runlua('''
          local other=Runtime.New(); local f=make(300,true); template(f); other:Configure(1,f)
          local h=other.current[1]; h.rally={100,0,100}; h.rallyScan={x=100,z=100,radius=5}
          local callsToQueue=0
          function candidate:GetCommandQueue()
            callsToQueue=callsToQueue+1
            if callsToQueue==3 then h.units={{object=self,blueprint='tank'}} end
            return self.q
          end
          local r=claim(); assert(r.status=='recheck_failed' and r.claimed==0)
          assert(table.getn(g.units)==1 and h.units[1].object==candidate)
        ''')
        self.setUp()
        self.runlua('''
          local callsToQueue=0
          function candidate:GetCommandQueue()
            callsToQueue=callsToQueue+1
            if callsToQueue==3 then g.production.issued.tank=1 end
            return self.q
          end
          local r=claim(); assert(r.status=='recheck_failed' and r.claimed==0)
          assert(g.production.issued.tank==1 and table.getn(g.units)==1)
        ''')

    def test_stable_entity_id_order_determines_selection(self):
        self.runlua('''
          local low=make(150,false); low.idle=true; low.pos={54,0,50}
          objects={candidate,low}; local r=claim()
          assert(r.status=='claimed' and r.claimed==1 and g.units[2].object==low)
          assert(table.getn(candidate.q)==0 and table.getn(calls)==0)
        ''')

    def test_ambiguous_ledger_or_evidence_fails_closed(self):
        self.runlua('''
          g.production.waiting=77; assert(claim().status=='ledger_unresolved')
          g.production.waiting=nil; g.production.issued.tank=1; assert(claim().status=='ledger_unresolved')
          g.production.issued.tank=0; g.production.unknownNativeIssue=true; assert(claim().status=='ledger_unresolved')
          g.production.unknownNativeIssue=nil; g.searchEvidence.completed.tank=1
          assert(claim().status=='production_unconfirmed')
          assert(table.getn(g.units)==1 and table.getn(calls)==0)
        ''')

    def test_other_runtime_retired_ledger_blocks_until_resolved(self):
        self.runlua('''
          local other=Runtime.New(); local f=make(300,true)
          other.productionLocks[f]={army=1,issued={tank=1},active={}}
          assert(claim().status=='ledger_unresolved')
          other.productionLocks[f].issued.tank=0
          assert(claim().status=='claimed')
        ''')

    def test_release_does_not_allow_ambiguous_unit_to_be_reclaimed(self):
        self.runlua('''
          assert(claim().claimed==1)
          rt:Action(1,'release',{candidate},nil,{groupId=g.id})
          assert(table.getn(g.units)==1 and candidate.idle and table.getn(candidate.q)==0)
          now=now+10
          local r=claim(); assert(r.status=='no_candidates' and r.claimed==0)
        ''')

    def test_global_query_budget_and_backwards_tick_fail_closed(self):
        self.runlua('''
          objects={}; local first=claim(); assert(first.status=='no_candidates' and queries==1)
          local second=claim(); assert(second.status=='query_budget' and queries==1)
          now=now+10; assert(claim().status=='no_candidates' and queries==2)
          now=now-1; assert(claim().status=='registry_unavailable' and queries==2)
          now=now+20; assert(claim().status=='registry_unavailable' and queries==2)
        ''')

    def test_two_runtimes_cannot_claim_same_candidate(self):
        self.runlua('''
          assert(claim().claimed==1)
          local other=Runtime.New(); local f=make(300,true); template(f); other:Configure(1,f)
          local h=other.current[1]; h.rally={80,0,80}; h.rallyScan={x=80,z=80,radius=5}
          local x=make(301,false); x.pos={80,0,80}; h.units={{object=x,blueprint='tank'}}
          h.production={enabled=true,army=1,issued={},active={},activeProducer={}}
          other.productionLocks[f]=h.production
          h.searchEvidence.completed.tank=2
          h.rally={53,0,50}; h.rallyScan={x=53,z=50,radius=5,status='searching'}
          now=now+10; function GetUnitsInRect() return objects end
          local r=other:ClaimIdleCandidates(h)
          assert(r.status=='no_candidates' and r.claimed==0 and table.getn(h.units)==1 and g.units[2].object==candidate)
        ''')


if __name__ == '__main__': unittest.main()
