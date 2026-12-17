"""Independent mock probes of commit 8a627cc. See accompanying audit report.

PSG_AUDIT_TREE must point to an unmodified git-archive of that revision.  This
file never changes the tree, game runtime, or user data. Assertions marked
"observed" record a defect, not an endorsement of the behaviour.
"""
import hashlib
import os
import sys
import unittest
from pathlib import Path

TREE = Path(os.environ['PSG_AUDIT_TREE']).resolve()
EXPECTED = {
    'tests/test_playtest_runtime.py': '58f7ecb54c6413386f3ba19e73c678d9d7bd4194dc83205b72391fd0a70777df',
    'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua': 'bd6a227d647729ec110f63aa7efe7be957dfadeaf341c819ddf1a03202e5a5f1',
}
for relative, expected in EXPECTED.items():
    actual = hashlib.sha256((TREE / relative).read_bytes()).hexdigest()
    if actual != expected:
        raise RuntimeError(f'Wrong audit tree: {relative} sha256={actual}, expected={expected}')
sys.path.insert(0, str(TREE / 'tests'))
import test_playtest_runtime as fixture

RUNTIME = TREE / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84Followup(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')

    def lua_run(self, code):
        self.lua.execute(code)

    def value(self, expression):
        return self.lua.eval(expression)

    def start_native(self, route):
        self.lua_run("setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end; " + route + "; a=build(root,101); b=build(root,102); now=30; rt:Tick()")
        # Positive precondition: a genuine native approach was submitted.
        self.lua_run("assert(g.sent==0 and a.moveTo and b.moveTo and g.units[1].stage and g.units[2].stage); assert(table.getn(calls)==1 and calls[1][3][1]==50)")

    def finish_native(self):
        self.lua_run('drive(a); drive(b); now=34; rt:Tick()')

    def test_route_types_positions_and_order_after_actual_approach(self):
        for setup, expected in [
            ("factoryRoute({{50,0,50},{100,0,100},{200,0,200}})", [('patrol',50),('patrol',100),('patrol',200)]),
            ("factoryAttack({{100,0,100},{200,0,200}})", [('attack',100),('attack',200)]),
            ("factoryAggro({{100,0,100}})", [('aggressiveMove',100)]),
            ("factoryRoute({{100,0,100},{200,0,200},{300,0,300},{400,0,400}})", [('patrol',100),('patrol',200),('patrol',300),('patrol',400)]),
            ("factoryRoute({{50,0,50},{238,0,110},{234,0,181}})", [('patrol',50),('patrol',238),('patrol',234)]),
            ("root.q={{commandType=1},{commandType=16,x=100,y=0,z=100},{commandType=15,target={id=888}},{commandType=16,x=200,y=0,z=200}}", [('patrol',100),('patrol',200)]),
            ("root.q={{commandType=16,x=100,y=0,z=100},{commandType=10,x=200,y=0,z=200},{commandType=35,x=300,y=0,z=300}}", [('patrol',100),('attack',200),('aggressiveMove',300)]),
            ("root.q={{commandType=16,x=100,y=0,z=100},{commandType=10,x=200,y=0,z=200,target={id=999}},{commandType=16,x=300,y=0,z=300}}", [('patrol',100),('patrol',300)]),
            ("root.q={{commandType=16,x=100,y=0,z=100},{commandType=99,x=200,y=0,z=200},{commandType=16,x=300,y=0,z=300}}", [('patrol',100),('patrol',300)]),
        ]:
            with self.subTest(setup=setup):
                self.setUp()
                self.start_native(setup)
                self.finish_native()
                self.assertEqual(self.value('g.sent'), 1)
                self.assertEqual(self.value('table.getn(calls)'), 1+len(expected))
                for i,(kind,x) in enumerate(expected,2):
                    self.assertEqual(self.value(f'calls[{i}][1]'),kind)
                    self.assertEqual(self.value(f'calls[{i}][3][1]'),x)
                    self.assertEqual(self.value(f'table.getn(calls[{i}][2])'),2)

    def test_change_or_remove_waypoint_during_approach(self):
        for route, expected in [("factoryRoute({{100,0,100},{200,0,200}})",[100,200]),
                                ("factoryRoute({{100,0,100}})",[100])]:
            with self.subTest(route=route):
                self.setUp()
                self.start_native('factoryRoute({{100,0,100},{300,0,300}})')
                self.lua_run(route)
                self.finish_native()
                self.assertEqual(self.value('g.sent'),1)
                self.assertEqual(self.value('table.getn(calls)'),1+len(expected))
                self.assertEqual([self.value(f'calls[{i+2}][3][1]') for i in range(len(expected))], expected)

    def test_full_route_deletion_before_arrival(self):
        self.start_native('factoryRoute({{100,0,100}})')
        self.lua_run('factoryRouteClear()')
        self.finish_native()
        self.lua_run("assert(g.sent==0 and table.getn(calls)==1 and rt:Snapshot(1).reason=='no_route')")

    def test_next_batch_uses_current_route_and_never_redirects_previous(self):
        self.start_native('factoryRoute({{100,0,100},{110,0,110}})')
        self.finish_native()
        self.lua_run("assert(g.sent==1 and table.getn(calls)==3); a.q={{commandType=10,x=333,y=0,z=333}}; factoryRoute({{200,0,200},{210,0,210}}); c=build(root,103); d=build(root,104); now=60; rt:Tick(); assert(c.moveTo and d.moveTo); drive(c); drive(d); now=64; rt:Tick(); assert(g.sent==2 and table.getn(calls)==6); assert(calls[5][3][1]==200 and calls[6][3][1]==210); assert(a.q[1].x==333 and a.q[1].commandType==10)")

    def test_cache_cannot_override_deleted_route(self):
        self.start_native('factoryRoute({{100,0,100}})')
        self.finish_native()
        self.lua_run("assert(g.sent==1); factoryRouteClear(); c=build(root,103); d=build(root,104); now=60; rt:Tick(); assert(g.sent==1 and rt:Snapshot(1).reason=='no_route'); assert(table.getn(calls)==2)")

    def test_group_composition_and_partial_manual_intervention(self):
        self.lua_run("setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); assert(a.moveTo and b.moveTo and g.sent==0); a.q={{commandType=10,x=333,y=0,z=333}}; drive(b); now=34; rt:Tick(); assert(g.released==1 and g.sent==0 and a.q[1].x==333); c=build(root,103); now=60; rt:Tick(); assert(c.moveTo); drive(c); now=64; rt:Tick(); assert(g.sent==1); assert(table.getn(calls[3][2])==2 and calls[3][2][1]==b and calls[3][2][2]==c); assert(a.q[1].x==333)")

    def test_incomplete_then_complete_no_reissue(self):
        self.lua_run("setup(); a=build(root,101); now=30; rt:Tick(); assert(a.moveTo and g.sent==0 and table.getn(calls)==1); now=34; rt:Tick(); assert(table.getn(calls)==1); drive(a); now=35; rt:Tick(); assert(g.sent==0 and g.units[1].staged); b=build(root,102); now=60; rt:Tick(); assert(b.moveTo and g.sent==0); drive(b); now=64; rt:Tick(); assert(g.sent==1 and table.getn(calls)==4)")

    def test_occupied_blocker_waits_then_nil_empty_allows_progress(self):
        self.lua_run("setup(); blocker=make(900,false); blocker.bp='engineer'; blocker.engineer=true; blocker.q={{commandType=25}}; reads=0; function GetUnitsInRect() reads=reads+1; return {blocker} end; a=build(root,101); b=build(root,102); now=30; rt:Tick(); assert(reads==1 and g.sent==0 and table.getn(calls)==0 and blocker.q[1].commandType==25); function GetUnitsInRect() reads=reads+1; return nil end; now=60; rt:Tick(); assert(reads==2 and a.moveTo and b.moveTo); drive(a); drive(b); now=64; rt:Tick(); assert(g.sent==1 and blocker.q[1].commandType==25)")

    def test_error_wrong_type_and_nil_have_distinct_observed_behaviour(self):
        for body, expected in [("error('read error')",False),("return 'invalid'",False),("return nil",True),("return {}",True)]:
            with self.subTest(body=body):
                self.setUp()
                self.lua_run("setup(); reads=0; function GetUnitsInRect() reads=reads+1; "+body+" end; a=build(root,101); now=30; rt:Tick(); assert(reads==1 and not g.fault)")
                self.assertEqual(bool(self.value('a.moveTo~=nil')),expected)
                if expected:
                    self.lua_run('drive(a); now=34; rt:Tick(); assert(g.units[1].staged and g.sent==0)')

    def test_known_unsafe_preassembled_dispatch_bypasses_occupancy(self):
        # Observed defect: both units are already on rally before service tick.
        self.lua_run("setup(); blocker=make(900,false); blocker.bp='engineer'; blocker.engineer=true; blocker.pos={50,0,50}; blocker.q={{commandType=25}}; reads=0; function GetUnitsInRect() reads=reads+1; return {blocker} end; a=build(root,101); b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}; now=30; rt:Tick(); assert(g.sent==1 and reads==0 and table.getn(calls)==2 and blocker.q[1].commandType==25)")

    def test_air_ground_structure_separation(self):
        for is_structure, expected in [(False,True),(True,False)]:
            with self.subTest(structure=is_structure):
                self.setUp()
                self.lua_run("setup(); a=build(root,101); a.air=true; a.land=false; obs=make(900,"+str(is_structure).lower()+"); function GetUnitsInRect() return {obs} end; now=30; rt:Tick(); assert(not g.fault)")
                self.assertEqual(bool(self.value('a.moveTo~=nil')), expected)
                if expected:
                    self.lua_run('drive(a); now=34; rt:Tick(); assert(g.units[1].staged)')

    def test_path_unavailable_and_recovery(self):
        for result in ["return nil", "error('path error')", "return false"]:
            with self.subTest(result=result):
                self.setUp()
                self.lua_run("setup(); a=build(root,101); checks=0; function a:CanPathTo(p) checks=checks+1; "+result+" end; now=30; rt:Tick(); assert(checks==1 and not a.moveTo and not g.fault and g.sent==0); function a:CanPathTo(p) checks=checks+1; return true end; now=60; rt:Tick(); assert(checks==2 and a.moveTo); drive(a); now=64; rt:Tick(); assert(g.units[1].staged and g.sent==0)")

    def test_mutating_path_argument_does_not_move_saved_rally(self):
        self.lua_run("setup(); a=build(root,101); function a:CanPathTo(p) p[1]=999; p[3]=999; return true end; now=30; rt:Tick(); assert(a.moveTo[1]==50 and a.moveTo[3]==50 and g.rally[1]==50 and g.rally[3]==50); drive(a); now=34; rt:Tick(); assert(g.units[1].staged)")

    def test_100_members_progress_batches_and_dispatch(self):
        self.lua_run("setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=100}},repeats=1}},true); members={}; checks=0; for i=1,100 do local u=build(root,1000+i); function u:CanPathTo(p) checks=checks+1; return true end; members[i]=u end; for t=30,300 do now=t; before=checks; rt:Tick(); assert(checks-before<=8); for _,u in ipairs(members) do drive(u) end end; assert(g.sent==1 and checks==100 and not g.fault); n=0; for _,c in ipairs(calls) do if c[1]=='move' and c[3][1]==50 then assert(table.getn(c[2])<=8); n=n+1 end end; assert(n==13)")

    def test_nil_success_cannot_distinguish_empty_from_missing_grid(self):
        # Both native cases are represented by the same API result; pcall and
        # type tests cannot tell them apart. No claim about the closed engine.
        self.lua_run("setup(); reads=0; grid='empty'; function GetUnitsInRect() reads=reads+1; if grid=='empty' then return nil else return nil end end; a=build(root,101); now=30; rt:Tick(); assert(reads==1 and a.moveTo); drive(a); now=34; rt:Tick(); assert(g.units[1].staged)")


    def test_unreadable_factory_and_stale_ui_fall_back_to_unit_baseline(self):
        for stale in (False, True):
            with self.subTest(stale=stale):
                self.setUp()
                self.lua_run("""setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
                  a=build(root,101); b=build(root,102)
                  for _,u in ipairs({a,b}) do u.q={{commandType=2,x=50,y=0,z=50},
                    {commandType=16,x=50,y=0,z=50},{commandType=16,x=238,y=0,z=110}} end
                  root.GetCommandQueue=function() return nil end
                """)
                if stale:
                    self.lua_run("g.nativeObservation={status='ok',observedTick=0,receivedTick=0,route={{action='patrol',position={499,0,499}}}}; now=200")
                else:
                    self.lua_run('now=30')
                self.lua_run("rt:Tick(); assert(a.moveTo and b.moveTo and g.sent==0); drive(a); drive(b); now=now+4; rt:Tick(); assert(g.sent==1 and table.getn(calls)==3 and calls[2][3][1]==50 and calls[3][3][1]==238)")

    def test_fresh_ui_route_used_when_sim_queue_has_no_route(self):
        self.lua_run("setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end; factoryRouteClear(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); assert(g.sent==0 and not a.moveTo and rt:Snapshot(1).reason=='no_route'); g.nativeObservation={status='ok',observedTick=now,receivedTick=now,route={{action='patrol',position={100,0,100}},{action='patrol',position={200,0,200}}}}; now=33; rt:Tick(); assert(a.moveTo and b.moveTo and g.sent==0); drive(a); drive(b); now=37; rt:Tick(); assert(g.sent==1 and calls[2][3][1]==100 and calls[3][3][1]==200)")

    def test_observed_stale_baseline_may_reintroduce_deleted_route(self):
        # An empty sim queue is not proof of deletion; the counterexample shows
        # an ambiguity, not that falling back is always the wrong policy.
        self.lua_run("""setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          factoryRoute({{100,0,100}}); a=build(root,101); b=build(root,102)
          for _,u in ipairs({a,b}) do u.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}} end
          now=30; rt:Tick(); assert(a.moveTo and b.moveTo and g.sent==0)
          factoryRouteClear(); drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and calls[2][1]=='patrol' and calls[2][3][1]==100)
        """)

    def test_rally_change_does_not_reissue_old_units(self):
        self.lua_run("setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); assert(a.moveTo and b.moveTo and table.getn(calls)==1); action('rally',{}, {80,0,80}); assert(table.getn(g.units)==0 and a.q[1].x==50 and b.q[1].x==50); for t=31,100 do now=t; rt:Tick() end; assert(table.getn(calls)==1 and a.q[1].x==50 and b.q[1].x==50)")

    def test_partial_errors_approach_clear_route_not_retried(self):
        for phase in ('approach','clear','route'):
            with self.subTest(phase=phase):
                self.setUp()
                self.lua_run("setup(); a=build(root,101); b=build(root,102); attempts=0")
                if phase == 'approach':
                    self.lua_run("function IssueFormMove(units,p,f,angle) attempts=attempts+1; units[1].q={{commandType=2,x=p[1],y=0,z=p[3]}}; error('partial approach') end; now=30; rt:Tick()")
                else:
                    self.lua_run("now=30; rt:Tick(); assert(a.moveTo and b.moveTo); drive(a); drive(b)")
                    if phase == 'clear':
                        self.lua_run("function IssueClearCommands(units) attempts=attempts+1; units[1].q={}; error('partial clear') end")
                    else:
                        self.lua_run("function IssueFormPatrol(units,p,f,angle) attempts=attempts+1; error('partial patrol') end")
                    self.lua_run('now=34; rt:Tick()')
                self.lua_run("assert(g.fault and attempts==1); for t=35,120 do now=t; rt:Tick() end; assert(attempts==1)")

    def test_corner_only_checks_centre_not_formation_extent(self):
        self.lua_run("setup(); ScenarioInfo.MapData={PlayableRect={10,10,100,100}}; root.rally={10,0,10}; g.rally={10,0,10}; g.nativeRally={10,0,10}; a=build(root,101); b=build(root,102); now=30; rt:Tick(); assert(a.moveTo and a.moveTo[1]==10 and a.moveTo[3]==10); drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1)")

    def test_current_playable_area_precedence_then_recovery(self):
        self.lua_run("setup(); ScenarioInfo.size={50,50}; ScenarioInfo.PlayableArea={0,0,50,50}; ScenarioInfo.MapData={PlayableRect={0,0,5,5}}; a=build(root,101); b=build(root,102); now=30; rt:Tick(); assert(not a.moveTo and g.sent==0); ScenarioInfo.MapData.PlayableRect={-100,-100,100,100}; root.rally={48,0,48}; g.rally={48,0,48}; g.nativeRally={48,0,48}; now=60; rt:Tick(); assert(a.moveTo and a.moveTo[1]==48); drive(a); drive(b); now=64; rt:Tick(); assert(g.sent==1)")

    def test_plan_specific_route_after_approach(self):
        self.lua_run("setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1,route={{action='patrol',position={180,0,180}}}}},true); a=build(root,101); now=30; rt:Tick(); assert(a.moveTo and g.sent==0); drive(a); now=34; rt:Tick(); assert(g.sent==1 and table.getn(calls)==2 and calls[2][1]=='patrol' and calls[2][3][1]==180)")

    def test_observed_arrival_latch_accepts_far_displacement(self):
        self.lua_run("setup(); a=build(root,101); now=30; rt:Tick(); assert(a.moveTo); drive(a); now=34; rt:Tick(); assert(g.units[1].staged); a.pos={400,0,400}; b=build(root,102); now=60; rt:Tick(); assert(b.moveTo); drive(b); now=64; rt:Tick(); assert(g.sent==1 and calls[3][2][1]==a and a.pos[1]==400)")


    def test_departed_members_path_checked_each_once_in_batches(self):
        self.lua_run("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          checks={}; members={}; for i=1,20 do local u=build(root,1000+i); members[i]=u
            function u:CanPathTo(p) checks[self.id]=(checks[self.id] or 0)+1; return true end end
          for t=30,100 do now=t; rt:Tick(); for _,u in ipairs(members) do drive(u) end end
          assert(g.sent==1); for _,u in ipairs(members) do assert(checks[u.id]==1) end
        """)

    def test_stage_checked_member_moves_after_issued(self):
        self.lua_run("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          members={}; checks={}; for i=1,20 do local u=build(root,1000+i); members[i]=u
            function u:CanPathTo(p) checks[self.id]=(checks[self.id] or 0)+1; return true end end
          now=30; rt:Tick(); assert(checks[1001]==1 and members[1].moveTo)
          members[1].pos={34,0,20}; now=31; rt:Tick(); assert(checks[1001]==1)
          for t=32,120 do now=t; rt:Tick(); for _,u in ipairs(members) do drive(u) end end
          assert(g.sent==1); for _,u in ipairs(members) do assert(checks[u.id]==1) end
        """)

    def test_factory_fault_does_not_block_independent_group(self):
        self.lua_run("""setup(); other=make(40,true); other.rally={100,0,50}; template(other)
          rt:Configure(1,other); h=rt.current[1]; h.route={{action='patrol',position={200,0,100}}}
          a=build(root,101); b=build(root,102); c=build(other,201); d=build(other,202)
          root.Dead=true; now=30; rt:Tick(); assert(g.fault and not h.fault)
          for t=31,40 do now=t; rt:Tick(); drive(c); drive(d) end
          assert(h.sent==1 and not h.fault)
        """)

    def test_power_running_factory_after_real_approach(self):
        self.lua_run("""other=make(20,true); other.paused=false; other.rally={50,0,50}; template(other)
          rt:Action(1,'power',{other}); action('move',{}, {100,0,100}); h=rt.current[1]
          a=build(other,201); b=build(other,202); now=30; rt:Tick(); assert(a.moveTo and b.moveTo and h.sent==0)
          drive(a); drive(b); now=34; rt:Tick(); assert(h.sent==1 and not other.paused and table.getn(other.q)==2)
        """)

    def test_ready_latch_with_one_held_member(self):
        self.lua_run("""setup(); a=build(root,101); now=30; rt:Tick(); assert(a.moveTo); drive(a)
          now=34; rt:Tick(); m=rt:Metrics(g); assert(g.sent==0 and g.units[1].staged and m.arrived==1)
        """)

    def test_multiple_batch_route_cache_reports_latest(self):
        self.start_native('factoryRoute({{100,0,100},{200,0,200}})')
        self.finish_native()
        self.lua_run("assert(g.sent==1 and table.getn(g.units)==0 and table.getn(rt:Route(g))==2); factoryRouteClear(); assert(table.getn(rt:Route(g))==2 and rt:Route(g)[1].position[1]==100 and rt:Snapshot(1).reason~='no_route')")


    def test_diagnostics_wait_reason_throttled_and_no_foreign_commands(self):
        self.lua_run("""setup(); obstacle=make(900,false); obstacle.bp='engineer'; obstacle.engineer=true; obstacle.q={{commandType=25}}; reads=0
          function GetUnitsInRect() reads=reads+1; return {obstacle} end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(reads==1 and table.getn(calls)==0 and obstacle.q[1].commandType==25)
          first=0; for _,s in ipairs(logs) do if string.find(s,'event=approach_wait reason=friendly_at_rally',1,true) then first=first+1 end end
          assert(first==1); now=60; rt:Tick(); second=0
          for _,s in ipairs(logs) do if string.find(s,'event=approach_wait reason=friendly_at_rally',1,true) then second=second+1 end end
          assert(second==1 and reads==2); now=130; rt:Tick(); third=0
          for _,s in ipairs(logs) do if string.find(s,'event=approach_wait reason=friendly_at_rally',1,true) then third=third+1 end end
          assert(third==2 and obstacle.q[1].commandType==25 and table.getn(calls)==0)
        """)

    def test_two_batches_preserve_factory_queue_and_never_recollect_sent(self):
        self.lua_run("""setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); assert(a.moveTo and b.moveTo)
          drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1); a.q={{commandType=10,x=333,y=0,z=333}}
          c=build(root,103); d=build(root,104); now=60; rt:Tick(); assert(c.moveTo and d.moveTo)
          drive(c); drive(d); now=64; rt:Tick(); assert(g.sent==2 and table.getn(g.units)==0)
          assert(table.getn(root.q)==2 and root.paused and a.q[1].x==333)
          assert(calls[5][2][1]==c and calls[5][2][2]==d)
        """)


    def test_explicit_release_replacement_keeps_factory_state(self):
        self.lua_run("""setup(); a=build(root,101); now=30; rt:Tick(); assert(a.moveTo)
          action('release',{a}); assert(g.released==1 and a.q[1].x==50)
          b=build(root,102); now=60; rt:Tick(); assert(b.moveTo); drive(b); now=64; rt:Tick()
          c=build(root,103); now=90; rt:Tick(); assert(c.moveTo); drive(c); now=94; rt:Tick()
          assert(g.sent==1 and calls[4][2][1]==b and calls[4][2][2]==c)
          assert(a.q[1].x==50 and root.paused and table.getn(root.q)==2)
        """)


    def test_deleted_route_stale_ui_after_first_dispatch(self):
        self.start_native('factoryRoute({{100,0,100},{200,0,200}})')
        self.finish_native()
        self.lua_run("""assert(g.sent==1); factoryRouteClear()
          g.nativeObservation={status='ok',observedTick=0,receivedTick=0,
            route={{action='patrol',position={499,0,499}}}}
          c=build(root,103); d=build(root,104); now=200; rt:Tick()
          assert(g.sent==1 and rt:Snapshot(1).reason=='no_route' and table.getn(calls)==3)
        """)

    def test_route_added_with_second_member_in_transit(self):
        self.lua_run("""setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          factoryRoute({{100,0,100}}); a=build(root,101); now=30; rt:Tick(); assert(a.moveTo and g.sent==0)
          b=build(root,102); factoryRoute({{100,0,100},{200,0,200}}); now=60; rt:Tick(); assert(b.moveTo and g.sent==0)
          drive(a); drive(b); now=64; rt:Tick(); assert(g.sent==1)
          assert(calls[3][1]=='patrol' and calls[3][3][1]==100 and calls[4][1]=='patrol' and calls[4][3][1]==200)
        """)


if __name__ == '__main__':
    unittest.main(verbosity=2)
