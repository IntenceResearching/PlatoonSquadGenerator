"""Tracked-member rally search: simulation mocks, not engine pathing proof."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84RallyScanExpansion(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={62,0,50}
          -- The direct-scan tests simulate one previously observed arrival.
          g.units[1].phase='held'; g.units[1].staged=true; g.units[1].departed=true
          function scan(t) now=t; rt:UpdateRallyScan(g); return g.rallyScan end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_no_arrival_means_no_expansion_even_when_both_are_built(self):
        self.runlua('''
          g.units[1].phase='exit'; g.units[1].staged=nil
          a.pos={30,0,20}; b.pos={35,0,20}
          local s=scan(30); assert(s.status=='waiting_first_arrival' and s.radius==5)
          s=scan(3000); assert(s.status=='waiting_first_arrival' and s.radius==5 and not s.found)
          assert(table.getn(calls)==0 and table.getn(cleared)==0 and not g.fault)
          -- A nearby passing object is not the observed staged arrival.
          a.pos={50,0,50}; assert(scan(3010).status=='waiting_first_arrival')
          g.units[1].phase='held'; g.units[1].staged=true
          assert(scan(3020).status=='searching' and g.rallyScan.radius==5)
          assert(scan(3030).radius==6)
        ''')

    def test_surplus_of_a_wrong_type_does_not_count_as_first_arrival(self):
        self.runlua('''
          a.pos={30,0,20}; b.pos={35,0,20}
          local extra=make(103,false); extra.bp='scout'; extra.pos={50,0,50}
          table.insert(g.units,{object=extra,blueprint='scout',phase='held',staged=true})
          assert(scan(30).status=='waiting_first_arrival')
          assert(scan(1000).radius==5 and table.getn(calls)==0)
        ''')

    def test_expansion_pauses_if_no_observed_member_remains_at_rally(self):
        self.runlua('''
          assert(scan(30).radius==5 and scan(50).radius==7)
          a.pos={56,0,50}
          assert(scan(60).status=='waiting_first_arrival' and g.rallyScan.radius==7)
          assert(scan(500).radius==7)
          a.pos={55,0,50}; assert(scan(510).status=='searching' and g.rallyScan.radius==7)
          assert(scan(520).radius==8)
        ''')

    def test_grows_once_per_game_second_until_known_members_are_found(self):
        self.runlua('''
          local oldA=a.q; local oldB=b.q
          local s=scan(30); assert(s.radius==5 and s.found==1 and s.total==2 and s.status=='searching')
          s=scan(39); assert(s.radius==5 and s.found==1)
          s=scan(40); assert(s.radius==6 and s.found==1)
          s=scan(40); assert(s.radius==6)
          s=scan(99); assert(s.radius==11 and s.found==1)
          s=scan(100); assert(s.radius==12 and s.found==2 and s.status=='found')
          s=scan(200); assert(s.radius==12 and s.status=='found')
          assert(a.q==oldA and b.q==oldB and table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_delayed_tick_stops_at_current_found_radius_and_resumes_when_missing(self):
        self.runlua('''
          assert(scan(30).radius==5)
          local s=scan(1030); assert(s.radius==12 and s.found==2 and s.status=='found')
          b.pos={65,0,50}; s=scan(1040); assert(s.radius==12 and s.status=='searching')
          s=scan(1050); assert(s.radius==13 and s.found==1)
          s=scan(1070); assert(s.radius==15 and s.found==2 and s.status=='found')
        ''')

    def test_surplus_does_not_block_and_no_outsider_is_adopted(self):
        self.runlua('''
          local extra=build(root,103); extra.pos={50,0,50}
          local s=scan(30); assert(s.status=='found' and s.found==2 and s.radius==5)
          extra.pos={80,0,50}; assert(scan(40).status=='searching')
          assert(scan(50).radius==6)
          assert(a.q[1].x==50 and b.q[1].x==50 and extra.q[1].x==50)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_exact_per_blueprint_counts_are_required(self):
        self.runlua('''
          g.template={{blueprint='tank',count=1},{blueprint='scout',count=1}}
          assert(scan(30).status=='waiting' and scan(100).radius==5)
          g.units[2].blueprint='scout'
          assert(scan(110).status=='searching' and scan(120).radius==6)
        ''')

    def test_does_not_treat_pending_or_unknown_production_as_completed(self):
        self.runlua('''
          g.production={issued={tank=1},active={},waiting=nil}
          assert(scan(30).status=='waiting' and scan(100).radius==5)
          g.production.issued.tank=0; g.production.waiting={}
          assert(scan(110).status=='waiting' and scan(200).radius==5)
          g.production.waiting=nil; g.production.active[a]='tank'
          assert(scan(210).status=='waiting' and scan(300).radius==5)
          g.production.active={}; g.production.unknownNativeIssue=true
          assert(scan(310).status=='waiting' and scan(400).radius==5)
          g.production.unknownNativeIssue=false; assert(scan(410).status=='searching')
          assert(scan(420).radius==6)
        ''')

    def test_partial_loss_expands_only_with_confirmed_completions(self):
        self.runlua('''
          assert(scan(30).radius==5 and scan(50).radius==7)
          table.remove(g.units,2)
          local s=scan(60); assert(s.status=='searching' and s.radius==8 and s.found==1)
          g.searchEvidence.completed.tank=1
          assert(scan(70).status=='waiting' and g.rallyScan.radius==8)
          g.searchEvidence.completed.tank=2
          assert(scan(500).radius==8 and scan(510).radius==9)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_partial_search_waits_for_ledger_and_unknown_evidence(self):
        self.runlua('''
          table.remove(g.units,2)
          g.production={issued={tank=1},active={},waiting=nil}
          assert(scan(30).status=='waiting' and scan(200).radius==5)
          g.production.issued.tank=0; g.production.blocked='unknown_result'
          assert(scan(210).status=='waiting' and scan(400).radius==5)
          g.production.blocked=nil; g.searchEvidence.unknown=true
          assert(scan(410).status=='waiting' and scan(600).radius==5)
          g.searchEvidence.unknown=false; g.searchEvidence.count=1
          assert(scan(610).status=='waiting' and scan(800).radius==5)
          g.searchEvidence.count=0
          assert(scan(810).radius==5 and scan(820).radius==6)
        ''')

    def test_partial_search_can_reach_cap_without_assuming_missing_location(self):
        self.runlua('''
          table.remove(g.units,2); assert(scan(30).radius==5)
          local s=scan(580); assert(s.radius==60 and s.found==1 and s.status=='capped')
          assert(scan(1000).radius==60 and table.getn(calls)==0)
        ''')

    def test_unknown_position_and_pause_do_not_accumulate_time(self):
        self.runlua('''
          assert(scan(30).radius==5)
          local get=b.GetPosition; function b:GetPosition() error('unavailable') end
          assert(scan(40).status=='unknown' and not g.rallyScan.found)
          b.GetPosition=get; assert(scan(140).radius==5 and scan(150).radius==6)
          g.paused=true; assert(scan(160).status=='paused')
          g.paused=false; assert(scan(260).radius==6 and scan(270).radius==7)
        ''')

    def test_integrated_tick_finds_without_reissuing_or_dispatching_far_unit(self):
        self.runlua('''
          b.pos={65,0,50}; now=30; rt:Tick()
          assert(g.sent==0 and b.moveTo and table.getn(calls)==1)
          local saved=b.q; local before=table.getn(calls); local s=rt:Snapshot(1)
          assert(s.rallySearch.radius==5 and s.rallySearch.found==1)
          s.rallySearch.radius=999; assert(g.rallyScan.radius==5)
          now=130; rt:Tick(); s=rt:Snapshot(1)
          assert(s.rallySearch.radius==15 and s.rallySearch.found==2 and s.rallySearch.status=='found')
          assert(g.sent==0 and not g.fault and b.q==saved and table.getn(calls)==before)
          assert(s.ready<2) -- found is not permission or observed arrival
        ''')

    def test_resets_after_successful_dispatch_and_on_full_release(self):
        self.runlua('''
          assert(scan(30).radius==5 and scan(50).radius==7)
          rt:Action(1,'release',{a,b},nil,{groupId=g.id})
          assert(table.getn(g.units)==0 and not g.rallyScan)
          c=build(root,103); d=build(root,104); c.pos={50,0,50}; d.pos={50,0,50}
          now=80; rt:Tick(); assert(g.sent==1 and not g.rallyScan)
        ''')

    def test_resets_when_all_members_die_and_when_rally_changes(self):
        self.runlua('''
          assert(scan(30).radius==5 and scan(50).radius==7)
          a.Dead=true; b.Dead=true; now=51; rt:Tick()
          assert(table.getn(g.units)==0 and not g.rallyScan)
          c=build(root,103); d=build(root,104); c.pos={50,0,50}
          g.units[1].phase='held'; g.units[1].staged=true; g.units[1].departed=true
          assert(scan(60).radius==5 and scan(80).radius==7)
          rt:Action(1,'rally',{}, {80,0,80},{groupId=g.id})
          assert(not g.rallyScan and table.getn(g.units)==0)
        ''')

    def test_losing_entire_helper_buffer_clears_search_immediately(self):
        self.runlua('''
          helper=make(30,true); helper.guard=root; assert(rt:Install(g,helper))
          for _,e in ipairs(g.units) do e.producer=helper end
          assert(scan(30).radius==5 and scan(50).radius==7)
          local rec=rt.bindings[helper]; assert(rec and rec.object==helper)
          rt:RetireHelper(g,rec)
          assert(table.getn(g.units)==0 and not g.rallyScan and g.released==2)
        ''')

    def test_search_does_not_query_world_or_adopt_untracked_idle(self):
        self.runlua('''
          outsider=make(900,false); outsider.idle=true; outsider.pos={51,0,50}
          outsider.q={}; local saved=outsider.q
          function GetUnitsInRect() error('search must not scan world yet') end
          assert(scan(30).status=='searching' and scan(100).status=='found')
          assert(table.getn(g.units)==2 and outsider.q==saved and not outsider.moveTo)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_plan_deletion_and_disable_clear_search_immediately(self):
        self.runlua('''
          assert(scan(30).radius==5 and scan(50).radius==7)
          assert(rt:Action(1,'plans_delete',{},nil,{plans={}}).key=='plans_deleted')
          assert(not g.rallyScan and table.getn(g.units)==0)
        ''')
        self.setUp()
        self.runlua('''
          assert(scan(30).radius==5 and scan(50).radius==7)
          rt:Action(1,'disable',{},nil,{groupId=g.id})
          assert(not g.enabled and not g.rallyScan and table.getn(g.units)==0)
        ''')

    def test_hard_cap_is_reached_at_one_unit_per_second(self):
        self.runlua('''
          b.pos={100,0,100}; assert(scan(30).radius==5)
          local s=scan(570); assert(s.radius==59 and s.status=='searching')
          s=scan(580); assert(s.radius==60 and s.status=='capped' and s.found==1)
          assert(scan(1000).radius==60 and g.sent==0 and table.getn(calls)==0)
        ''')

    def test_smaller_map_bound_takes_precedence(self):
        self.runlua('''
          ScenarioInfo.size={20,20}; g.rally={10,0,10}
          a.pos={10,0,10}; b.pos={20,0,20}
          assert(scan(30).radius==5)
          local s=scan(1000); assert(s.radius==15 and s.status=='found')
        ''')

    def test_radius_capped_at_physical_map_and_two_groups_are_independent(self):
        self.runlua('''
          ScenarioInfo.size={100,100}; b.pos={100,0,100}
          local s=scan(30); s.radius=9999; s=scan(40)
          assert(s.radius==60 and s.status=='capped' and s.found==1)
          assert(scan(10000).radius==60 and g.rallyScan.status=='capped')
          b.pos={100,0,50}; assert(scan(10010).status=='found')
          other=make(20,true); other.rally={50,0,50}; template(other)
          otherRt=Runtime.New(); assert(otherRt:Configure(1,other)); g2=otherRt.current[1]
          c=build(other,201); d=build(other,202); c.pos={50,0,50}; d.pos={65,0,50}
          g2.units[1].phase='held'; g2.units[1].staged=true; g2.units[1].departed=true
          now=40; otherRt:UpdateRallyScan(g2); now=50; otherRt:UpdateRallyScan(g2)
          assert(g2.rallyScan.radius==6 and g.rallyScan.radius==60)
        ''')


if __name__ == '__main__': unittest.main()
