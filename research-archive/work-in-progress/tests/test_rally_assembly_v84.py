"""Mock regressions only: native pathing and formation require an in-game test."""
import unittest
from pathlib import Path
from zipfile import ZipFile
import test_playtest_runtime as fixture

class RallyAssemblyTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        path=Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'
        self.lua.globals().Runtime=self.lua.execute(path.read_text(encoding='utf-8'))
        self.lua.execute("rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]")
    runlua=fixture.PlaytestRuntimeTests.runlua
    ev=fixture.PlaytestRuntimeTests.ev

    def test_remote_guard_moves_to_player_rally_before_direct_route(self):
        self.runlua('''setup(); helper=make(40,true); helper.pos={200,0,200}; helper.guard=root
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={210,0,200}
          now=30; rt:Tick(); now=33; rt:Tick();
          assert(a.moveTo and b.moveTo and a.moveTo[1]==50 and b.moveTo[1]==50)
          assert(g.sent==0 and not g.fault)
          drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1)
          assert(calls[3][1]=='move' and calls[3][3][1]==100 and calls[3][3][3]==100)
          assert(calls[4][1]=='patrol' and calls[4][3][1]==120)
          assert(table.getn(calls)==4)
        ''')

    def test_manual_order_in_transit_preserved_no_reissue(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          assert(a.moveTo and a.moveTo[1]==50); n=table.getn(calls)
          a.q={{commandType=10,x=333,z=333}}; now=34; rt:Tick()
          assert(g.released==1 and a.q[1].commandType==10)
          for i=1,50 do now=now+3; rt:Tick() end
          assert(table.getn(calls)==n and a.q[1].x==333)
        ''')

    def test_stop_away_releases_and_does_not_reissue(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          assert(a.moveTo); a.q={}; now=34; rt:Tick()
          assert(g.released==1 and table.getn(calls)==1)
          for i=1,20 do now=now+3; rt:Tick() end
          assert(table.getn(calls)==1)
        ''')

    def test_unreachable_rally_keeps_unit_without_clearing_strangers(self):
        self.runlua('''setup(); a=build(root,101); outsider=make(900,false); outsider.q={{commandType=25}}
          function a:CanPathTo(p) return false end
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0)
          assert(outsider.q[1].commandType==25 and not g.fault)
        ''')

    def test_full_squad_at_rally_dispatches_without_side_destination(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; now=30; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==2)
          assert(calls[1][1]=='move' and calls[1][3][1]==100)
          assert(calls[2][1]=='patrol' and calls[2][3][1]==120)
        ''')

    def test_sent_batch_is_never_redirected_after_route_change(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; now=30; rt:Tick()
          assert(g.sent==1); n=table.getn(calls); a.q={{commandType=2,x=123,z=321}}
          action('move',{}, {250,0,250}); for i=1,20 do now=now+10; rt:Tick() end
          assert(table.getn(calls)==n and a.q[1].x==123)
        ''')

    def test_path_probe_work_is_bounded_per_tick(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=10}},repeats=1}},true)
          pathCalls=0; for i=1,8 do local u=build(root,100+i)
            function u:CanPathTo(p) pathCalls=pathCalls+1; return true end end
          now=30; rt:Tick(); assert(pathCalls>0 and pathCalls<=8 and not g.fault)
        ''')

    def test_single_group_remains_tracked_while_approaching(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          assert(g.sent==0 and table.getn(g.units)==1 and g.units[1].stage)
          drive(a); now=34; rt:Tick()
          assert(g.sent==0 and table.getn(g.units)==1 and g.units[1].staged)
        ''')

    def test_remote_unit_in_motion_does_not_timeout_at_old_deadline(self):
        self.runlua('''setup(); a=build(root,101); a.pos={200,0,200}
          now=30; rt:Tick(); assert(g.units[1].stage)
          for i=1,8 do a.pos={200-i*3,0,200}; now=30+i*100; rt:Tick() end
          assert(g.released==0 and table.getn(g.units)==1 and g.units[1].stage)
          now=1500; rt:Tick(); assert(g.released==1 and table.getn(g.units)==0)
        ''')

    def test_route_changed_while_approaching_is_used(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(g.sent==0); action('clear'); action('move',{}, {250,0,250})
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and calls[2][3][1]==250)
        ''')

    def test_unit_from_another_group_is_not_commanded(self):
        self.runlua('''setup(); outsider=make(900,false); outsider.q={{commandType=25}}
          a=build(root,101); now=30; rt:Tick()
          assert(outsider.q[1].commandType==25)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=outsider) end end
        ''')

    def test_multiple_batches_use_group_orders_and_complete(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          agents={}; for i=1,20 do agents[i]=build(root,100+i) end
          for t=30,70 do now=t; rt:Tick(); for _,u in ipairs(agents) do drive(u) end end
          assert(g.sent==1 and table.getn(g.units)==0 and not g.fault)
          local staged=0
          for _,c in ipairs(calls) do
            if c[1]=='move' and c[3][1]==50 then
              assert(table.getn(c[2])<=8); staged=staged+1
            end
          end
          assert(staged>=3)
        ''')

    def test_same_order_is_not_issued_repeatedly_while_moving(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick(); n=table.getn(calls)
          for t=31,300 do now=t; rt:Tick() end
          assert(table.getn(calls)==n and g.released==0)
        ''')

    def test_path_query_failure_is_not_a_success(self):
        self.runlua('''setup(); a=build(root,101)
          function a:CanPathTo(p) error('engine unavailable') end
          now=30; rt:Tick(); assert(table.getn(calls)==0 and g.sent==0 and not g.fault)
        ''')

    def test_published_archive_is_unchanged(self):
        from hashlib import sha256
        root=Path(__file__).resolve().parents[1]
        path=root/'releases/PlatoonSquadGenerator-84.zip'
        self.assertEqual(sha256(path.read_bytes()).hexdigest(),
                         '3d3db3e931f3d516171b1b00931f69f85af9012c9f825571780fc23e4e7d7fdd')
        with ZipFile(path) as z:
            self.assertIsNone(z.testzip())
            self.assertIn(b'EXPERIMENTAL v84',z.read('PlatoonSquadGenerator/mod_info.lua'))

    def test_archive_contains_exact_v84_manifest(self):
        import importlib.util
        root=Path(__file__).resolve().parents[1]
        spec=importlib.util.spec_from_file_location('pack82',root/'tools/package_squad_playtest.py')
        pack=importlib.util.module_from_spec(spec); spec.loader.exec_module(pack)
        with ZipFile(root/'releases/PlatoonSquadGenerator-84.zip') as z:
            self.assertEqual(sorted(z.namelist()),sorted(pack.FILES))
            self.assertIsNone(z.testzip())

    def test_structure_near_rally_waits_bounded_and_is_not_commanded(self):
        self.runlua('''setup(); a=build(root,101); outsider=make(900,true); outsider.q={{commandType=25}}
          reads=0; function GetUnitsInRect() reads=reads+1; return {outsider} end
          for t=30,90 do now=t; rt:Tick() end
          assert(g.sent==0 and table.getn(calls)==0 and reads>0 and reads<=3)
          assert(outsider.q[1].commandType==25 and not g.fault)
          function GetUnitsInRect() return nil end
          now=121; rt:Tick(); assert(table.getn(calls)==1 and calls[1][2][1]==a)
        ''')

    def test_failed_occupancy_read_does_not_issue_or_fault(self):
        self.runlua('''setup(); a=build(root,101)
          function GetUnitsInRect() error('query unavailable') end
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
        ''')

    def test_competing_runtimes_do_not_approach_simultaneously(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          first=g; other=Runtime.New(); f2=make(40,true); template(f2); f2.rally={50,0,50}
          assert(other:Configure(1,f2)); second=other.current[1]
          other:SavePlans(second,{{items={{blueprint='tank',count=3}},repeats=1}},true); second.route=first.route
          a=build(root,101); b=build(f2,201); now=30; rt:Tick(); other:Tick()
          assert(table.getn(calls)==1 and first.units[1].stage and not second.units[1].stage)
          drive(a); now=31; rt:Tick()
          now=60; other:Tick(); assert(table.getn(calls)==2 and second.units[1].stage)
        ''')

    def test_disable_removes_stale_approach_claim_for_other_group(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          first=g; other=Runtime.New(); f2=make(40,true); template(f2); f2.rally={50,0,50}
          assert(other:Configure(1,f2)); second=other.current[1]
          other:SavePlans(second,{{items={{blueprint='tank',count=3}},repeats=1}},true); second.route=first.route
          a=build(root,101); b=build(f2,201); now=30; rt:Tick(); other:Tick(); assert(table.getn(calls)==1)
          first.enabled=false; now=60; other:Tick(); assert(table.getn(calls)==2 and second.units[1].stage)
        ''')

    def test_timed_log_includes_arrival_and_route_submission(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1)
          local issued,ended,ready,sent=false,false,false,false
          for _,s in ipairs(logs) do
            if string.find(s,'[PSG_ASSEMBLY]',1,true) then
              if string.find(s,'tick=30',1,true) and string.find(s,'event=approach_issued',1,true) then issued=true end
              if string.find(s,'tick=34',1,true) and string.find(s,'event=approach_ended',1,true) then ended=true end
              if string.find(s,'tick=34',1,true) and string.find(s,'event=composition_ready',1,true) then ready=true end
              if string.find(s,'tick=34',1,true) and string.find(s,'event=route_submitted',1,true) then sent=true end
            end
          end
          assert(issued and ended and ready and sent)
        ''')

    def test_air_approach_does_not_block_on_mobile_ground(self):
        self.runlua('''setup(); a=build(root,101); a.air=true; a.land=false
          ground=make(900,false); ground.q={{commandType=25}}
          function GetUnitsInRect() return {ground} end
          now=30; rt:Tick(); assert(table.getn(calls)==1 and ground.q[1].commandType==25)
        ''')

    def test_air_still_waits_when_structure_on_rally(self):
        self.runlua('''setup(); a=build(root,101); a.air=true; a.land=false
          building=make(900,true); function GetUnitsInRect() return {building} end
          now=30; rt:Tick(); assert(table.getn(calls)==0 and not g.fault)
        ''')

    def test_factory_exit_has_tick_and_producer_in_diagnostic(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick()
          local found=false; for _,s in ipairs(logs) do
            if string.find(s,'[PSG_ASSEMBLY]',1,true) and string.find(s,'tick=30',1,true)
                and string.find(s,'event=factory_exit',1,true) and string.find(s,'producer=10',1,true) then found=true end
          end; assert(found)
        ''')

    def test_outside_playable_waits_then_recovers_on_expansion(self):
        self.runlua('''setup(); ScenarioInfo.MapData={PlayableRect={0,0,40,40}}
          a=build(root,101); now=30; rt:Tick()
          assert(table.getn(calls)==0 and not g.fault)
          ScenarioInfo.MapData.PlayableRect={0,0,100,100}
          now=60; rt:Tick(); assert(table.getn(calls)==1 and calls[1][3][1]==50)
        ''')

    def test_100_members_approach_in_bounded_native_groups(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=100}},repeats=1}},true)
          members={}; for i=1,100 do members[i]=build(root,1000+i) end
          for t=30,300 do now=t; rt:Tick(); for _,u in ipairs(members) do drive(u) end end
          assert(g.sent==1 and table.getn(g.units)==0 and not g.fault)
          local n=0; for _,c in ipairs(calls) do
            if c[1]=='move' and c[3][1]==50 then assert(table.getn(c[2])<=8); n=n+1 end
          end; assert(n==13)
        ''')

    def test_nearby_friendly_groups_do_not_receive_commands(self):
        self.runlua('''setup(); enemyGroup=make(901,false); enemyGroup.q={{commandType=25}}
          function GetUnitsInRect() return {enemyGroup} end
          a=build(root,101); now=30; rt:Tick()
          assert(table.getn(calls)==1 and a.moveTo and enemyGroup.q[1].commandType==25)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=enemyGroup) end end
          for _,u in ipairs(cleared) do assert(u~=enemyGroup) end
          assert(g.sent==0 and not g.fault)
        ''')

    def test_shared_world_query_budget_is_eight_per_sim_tick(self):
        self.runlua('''
          reads=0; function GetUnitsInRect() reads=reads+1; return nil end
          rs={}; for i=1,12 do
            local r=Runtime.New(); local f=make(100+i,true); template(f); f.rally={i*40,0,40}
            assert(r:Configure(1,f)); local q=r.current[1]
            r:SavePlans(q,{{items={{blueprint='tank',count=2}},repeats=1}},true)
            q.rally={i*40,0,40}; q.nativeRally={i*40,0,40}
            q.route={{action='move',position={400,0,400}}}
            local u=make(200+i,false); u.pos={f.pos[1]+10,0,f.pos[3]}; f:Event('start',u); f:Event('built',u)
            table.insert(rs,r)
          end
          now=30; for _,r in ipairs(rs) do r:Tick() end; assert(reads>0 and reads<=8)
        ''')

    def test_other_army_claim_does_not_leak_through_waiting(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          first=g; other=Runtime.New(); f2=make(40,true,2); template(f2); f2.rally={50,0,50}
          assert(other:Configure(2,f2)); second=other.current[2]
          other:SavePlans(second,{{items={{blueprint='tank',count=3}},repeats=1}},true); second.route=first.route
          a=build(root,101); b=make(201,false,2); b.pos={30,0,20}; f2:Event('start',b); f2:Event('built',b)
          now=30; rt:Tick(); other:Tick()
          assert(table.getn(calls)==2 and first.units[1].stage and second.units[1].stage)
        ''')

    def test_attack_and_patrol_are_sent_directly_in_route_order(self):
        self.runlua('''setup(); g.route={{action='attack',position={100,0,101}},
            {action='patrol',position={120,0,121}}}
          a=build(root,101); b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}
          now=30; rt:Tick(); assert(g.sent==1 and table.getn(calls)==2)
          assert(calls[1][1]=='attack' and calls[1][3][1]==100)
          assert(calls[2][1]=='patrol' and calls[2][3][1]==120)
        ''')

    def test_factory_route_change_during_approach_uses_new_route(self):
        self.runlua('''setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          factoryRoute({{100,0,100}}); a=build(root,101); b=build(root,102)
          now=30; rt:Tick(); assert(g.sent==0 and a.moveTo and b.moveTo)
          factoryRoute({{220,0,220}}); drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and calls[2][1]=='patrol' and calls[2][3][1]==220)
        ''')

    def test_removed_native_route_is_not_used_after_approach(self):
        self.runlua('''setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          factoryRoute({{100,0,100}}); a=build(root,101); b=build(root,102)
          now=30; rt:Tick(); assert(g.sent==0 and a.moveTo)
          factoryRouteClear(); drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1)
        ''')

    def test_foreign_order_before_dispatch_is_not_cleared(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          a.q={{commandType=10,x=333,z=333}}; drive(b); now=34; rt:Tick()
          assert(g.sent==0 and g.released==1 and a.q[1].commandType==10 and a.q[1].x==333)
        ''')

    def test_native_route_error_never_reissues_partial_batch(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; attempts=0
          function IssueFormMove(units,p,f,angle) attempts=attempts+1; error('native partial error') end
          now=30; rt:Tick(); assert(attempts==1 and g.fault and table.getn(g.units)==0)
          for i=1,100 do now=now+1; rt:Tick() end; assert(attempts==1)
        ''')

    def test_preassembled_dispatch_waits_for_obstacle_and_recovers(self):
        self.runlua('''setup(); blocker=make(900,true); blocker.q={{commandType=25}}
          reads=0; function GetUnitsInRect() reads=reads+1; return {blocker} end
          a=build(root,101); b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}
          now=30; rt:Tick(); assert(g.sent==0 and reads==1 and table.getn(calls)==0)
          assert(blocker.q[1].commandType==25 and not g.fault)
          for t=31,59 do now=t; rt:Tick() end; assert(reads==1)
          function GetUnitsInRect() reads=reads+1; return nil end
          now=60; rt:Tick(); assert(g.sent==1 and reads==2 and table.getn(calls)==2)
        ''')

    def test_occupancy_screen_reaches_beyond_old_four_by_four(self):
        self.runlua('''setup(); outsider=make(900,true); outsider.pos={55,0,50}; outsider.q={{commandType=25}}
          reads=0; function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; if x1<=55 and x2>=55 and z1<=50 and z2>=50 then return {outsider} end
          end
          a=build(root,101); b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}
          now=30; rt:Tick(); assert(reads==1 and g.sent==0 and table.getn(calls)==0)
          assert(outsider.q[1].commandType==25)
        ''')

    def test_seen_live_route_is_not_replaced_with_old_unit_baseline(self):
        self.runlua('''setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          factoryRoute({{100,0,100}}); a=build(root,101); b=build(root,102)
          for _,u in ipairs({a,b}) do u.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}} end
          now=30; rt:Tick(); assert(a.moveTo and b.moveTo and g.sent==0)
          factoryRouteClear(); drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and not g.fault)
          factoryRoute({{200,0,200}}); now=35; rt:Tick()
          assert(g.sent==1 and calls[2][1]=='patrol' and calls[2][3][1]==200)
        ''')

    def test_severely_displaced_arrived_member_is_released_not_redirected(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick(); drive(a)
          now=34; rt:Tick(); assert(g.units[1].staged); a.pos={400,0,400}; a.q={}
          b=build(root,102); now=60; rt:Tick(); assert(g.released==1 and g.sent==0)
          assert(a.q[1]==nil and b.moveTo); drive(b); now=64; rt:Tick()
          assert(g.sent==0 and not g.fault)
          for _,c in ipairs(calls) do if c[3][1]~=50 then for _,u in ipairs(c[2]) do assert(u~=a) end end end
        ''')

    def test_fresh_empty_ui_observation_blocks_inherited_old_route(self):
        self.runlua('''setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          a=build(root,101); b=build(root,102)
          for _,u in ipairs({a,b}) do u.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}} end
          g.nativeObservation={status='empty',route={},observedTick=30}; now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
        ''')

    def test_other_group_arrived_member_does_not_block_and_is_not_commanded(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          first=g; other=Runtime.New(); f2=make(40,true); template(f2); f2.rally={50,0,50}
          assert(other:Configure(1,f2)); second=other.current[1]
          other:SavePlans(second,{{items={{blueprint='tank',count=3}},repeats=1}},true); second.route=first.route
          a=build(root,101); b=build(f2,201); a.pos={40,0,40}; b.pos={30,0,20}
          function GetUnitsInRect(x1,z1,x2,z2)
            local found={}; for _,u in ipairs({a,b}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(found,u) end
            end; return found
          end
          now=30; rt:Tick(); other:Tick(); assert(table.getn(calls)==1)
          drive(a); now=31; rt:Tick(); assert(first.units[1].staged)
          local prior=a.q
          now=60; other:Tick()
          assert(table.getn(calls)==2 and second.units[1].stage and not second.fault)
          assert(a.q==prior and calls[2][2][1]==b)
          for _,u in ipairs(calls[2][2]) do assert(u~=a) end
        ''')

    def test_small_air_drift_does_not_release_arrived_member(self):
        self.runlua('''setup(); a=build(root,101); a.air=true; a.land=false
          now=30; rt:Tick(); drive(a); now=34; rt:Tick(); assert(g.units[1].staged)
          a.pos={60,0,50}; now=35; rt:Tick(); assert(g.released==0 and g.units[1].staged)
        ''')

    def test_query_budget_saturates_and_twelve_runtimes_make_progress(self):
        self.runlua('''reads={}; seen={}; blocker=make(9999,false)
          function GetUnitsInRect(x1,z1,x2,z2)
            reads[now]=(reads[now] or 0)+1
            local i=math.floor(((x1+x2)/2)/38+0.5); seen[i]=(seen[i] or 0)+1
            return {blocker}
          end
          groups={}; runtimes={}; units={}
          for i=1,12 do
            local r=Runtime.New(); local f=make(100+i,true); template(f)
            f.rally={i*38,0,50}; assert(r:Configure(1,f)); local q=r.current[1]
            r:SavePlans(q,{{items={{blueprint='tank',count=2}},repeats=1}},true)
            q.route={{action='move',position={400,0,400}}}
            local u=build(f,200+i); table.insert(runtimes,r); table.insert(groups,q); table.insert(units,u)
          end
          for t=30,70 do now=t; for _,r in ipairs(runtimes) do r:Tick() end end
          assert(reads[30]==8)
          for _,n in pairs(reads) do assert(n<=8) end
          for i,q in ipairs(groups) do assert((seen[i] or 0)>0 and not q.fault) end
        ''')

    def test_metrics_do_not_report_departed_but_waiting_member_as_arrived(self):
        self.runlua('''setup(); g.paused=true; a=build(root,101)
          now=30; rt:Tick(); assert(g.units[1].phase=='held' and not g.units[1].staged)
          local m=rt:Metrics(g); assert(m.tracked==1 and m.arrived==0 and m.ready==0)
          g.paused=false; now=31; rt:Tick(); assert(g.units[1].stage)
          drive(a); now=32; rt:Tick(); m=rt:Metrics(g)
          assert(m.tracked==1 and m.arrived==1 and m.ready==1)
        ''')

    def test_guard_disconnect_in_transit_keeps_orders_and_faults_group(self):
        self.runlua('''setup(); helper=make(40,true); helper.guard=root; helper.pos={200,0,200}
          assert(rt:Install(g,helper)); u=build(helper,101); u.pos={210,0,200}
          now=30; rt:Tick(); now=33; rt:Tick(); assert(u.moveTo and g.units[1].stage)
          local old=u.q[1].x; helper.guard=nil; now=34; rt:Tick()
          assert(g.fault=='factory_or_guard_changed' and u.q[1].x==old)
          local n=table.getn(calls); for t=35,100 do now=t; rt:Tick() end
          assert(table.getn(calls)==n and u.q[1].x==old)
        ''')

    def test_disable_reconfigure_does_not_reclaim_old_transit_unit(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick(); assert(a.moveTo)
          local q=a.q[1].x; action('disable'); assert(a.q[1].x==q)
          template(root); assert(rt:Configure(1,root)); nextGroup=rt.current[1]
          b=build(root,102); assert(table.getn(nextGroup.units)==1 and nextGroup.units[1].object==b)
          assert(a.q[1].x==q and table.getn(root.callbacks.start)==1 and table.getn(root.callbacks.built)==1)
        ''')

    def test_root_upgrade_during_approach_preserves_candidate_order(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick(); assert(g.units[1].stage)
          old=root; successor=make(44,true); successor.rally={50,0,50}
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor); old.Dead=true
          now=31; rt:Tick(); assert(g.root==successor and g.units[1].producer==successor)
          assert(g.units[1].stage and a.q[1].x==50 and not g.fault)
          drive(a); now=32; rt:Tick(); assert(g.units[1].staged and not g.fault)
        ''')

    def test_reconfiguration_reuses_watch_without_reusing_group_ids(self):
        self.runlua('''setup(); first=g.id
          for i=1,300 do
            local old=rt.current[1]; local oldid=old.id; action('disable')
            assert(table.getn(rt.groups)==0 and not old.enabled)
            template(root); local result=rt:Configure(1,root)
            assert(result.key=='m05' and rt.current[1].id>oldid and table.getn(rt.groups)==1)
            assert(rt:Action(1,'disable',{},nil,{groupId=oldid}).key=='group_unavailable')
            assert(rt.current[1].enabled)
          end
          assert(rt.current[1].id>256 and table.getn(root.callbacks.start)==1 and table.getn(root.callbacks.built)==1)
          u=build(root,9999); assert(table.getn(rt.current[1].units)==1 and rt.current[1].units[1].object==u)
        ''')

    def test_retired_helper_callbacks_do_not_keep_or_modify_old_group(self):
        self.runlua('''setup(); helper=make(40,true); helper.guard=root; assert(rt:Install(g,helper))
          local prior=g; action('disable'); assert(table.getn(prior.factories)==0)
          assert(rt.bindings[helper].group==rt.retiredGroup and rt.bindings[helper].retired)
          u=build(helper,101); assert(table.getn(prior.units)==0 and not prior.fault)
          template(root); rt:Configure(1,root); local replacement=rt.current[1]
          assert(rt:Install(replacement,helper)); v=build(helper,102)
          assert(table.getn(replacement.units)==1 and replacement.units[1].object==v)
          assert(table.getn(helper.callbacks.start)==1 and table.getn(helper.callbacks.built)==1)
        ''')

    def test_active_group_limit_recovers_when_a_group_is_disabled(self):
        self.runlua('''setup(); first=g.id
          for i=2,256 do local f=make(1000+i,true); template(f)
            assert(rt:Configure(1,f).key=='m05') end
          local extra=make(2000,true); template(extra)
          assert(rt:Configure(1,extra).key=='m04' and table.getn(rt.groups)==256)
          assert(rt:Action(1,'disable',{},nil,{groupId=first}).key=='m09')
          assert(rt:Configure(1,extra).key=='m05' and table.getn(rt.groups)==256)
          assert(rt.current[1].id>256 and not rt:FindGroup(1,first))
        ''')

    def test_killed_inactive_factory_releases_binding_without_reissuing_orders(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick(); local n=table.getn(calls)
          action('disable'); assert(rt.bindings[root] and rt.bindings[root].retired)
          root.Dead=true; root:Event('OnKilled')
          assert(not rt.bindings[root] and table.getn(calls)==n and not g.fault)
        ''')

    def test_query_budget_with_ten_tick_service_cadence(self):
        self.runlua('''reads={}; seen={}; blocker=make(9999,false)
          function GetUnitsInRect(x1,z1,x2,z2)
            reads[now]=(reads[now] or 0)+1
            local i=math.floor(((x1+x2)/2)/38+0.5); seen[i]=(seen[i] or 0)+1
            return {blocker}
          end
          local runtimes={}; local groups={}
          for i=1,12 do local r=Runtime.New(); local f=make(100+i,true); template(f)
            f.rally={i*38,0,50}; assert(r:Configure(1,f)); local q=r.current[1]
            r:SavePlans(q,{{items={{blueprint='tank',count=2}},repeats=1}},true)
            q.route={{action='move',position={400,0,400}}}; build(f,200+i)
            table.insert(runtimes,r); table.insert(groups,q)
          end
          for t=30,130,10 do now=t; for _,r in ipairs(runtimes) do r:Tick() end end
          assert(reads[30]==8); for _,n in pairs(reads) do assert(n<=8) end
          for i,q in ipairs(groups) do assert((seen[i] or 0)>0 and not q.fault) end
        ''')

    def test_footprint_size_max_expands_obstacle_query(self):
        self.runlua('''setup(); a=build(root,101)
          function a:GetBlueprint() return {BlueprintId='tank',Footprint={SizeMax=12}} end
          local margin=0; function GetUnitsInRect(x1,z1,x2,z2) margin=x2-50; return nil end
          now=30; rt:Tick(); assert(a.moveTo and margin>19 and not g.fault)
        ''')

    def test_invalid_or_over_limit_known_dimensions_wait_without_orders(self):
        for value in ("'broken'", 'false', '-1', '0/0', '1001', '100'):
            with self.subTest(value=value):
                self.setUp()
                self.runlua("""setup(); a=build(root,101)
                  function a:GetBlueprint() return {BlueprintId='tank',SizeX=""" + value + """} end
                  now=30; rt:Tick(); assert(not g.fault and table.getn(calls)==0 and g.sent==0)
                  local found=false; for _,s in ipairs(logs) do
                    if string.find(s,'reason=unknown_size',1,true) then found=true end
                  end; assert(found)
                """)

    def test_estimated_radius_must_fit_bounds_for_approach_and_dispatch(self):
        self.runlua('''setup(); ScenarioInfo.MapData={PlayableRect={10,10,100,100}}
          root.rally={10,0,10}; g.rally={10,0,10}; g.nativeRally={10,0,10}
          a=build(root,101); now=30; rt:Tick(); assert(table.getn(calls)==0 and not g.fault)
          ScenarioInfo.MapData.PlayableRect={0,0,100,100}
          now=60; rt:Tick(); assert(a.moveTo and a.moveTo[1]==10)
        ''')
        self.setUp()
        self.runlua('''setup(); ScenarioInfo.MapData={PlayableRect={10,10,100,100}}
          root.rally={10,0,10}; g.rally={10,0,10}; g.nativeRally={10,0,10}
          a=build(root,101); b=build(root,102); a.pos={10,0,10}; b.pos={10,0,10}
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
          ScenarioInfo.MapData.PlayableRect={0,0,100,100}
          now=60; rt:Tick(); assert(g.sent==1 and table.getn(calls)==2)
        ''')

    def test_unknown_playable_bounds_wait_without_fault(self):
        self.runlua('''setup(); ScenarioInfo.MapData={PlayableRect={0,'bad',100,100}}
          a=build(root,101); now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
        ''')

    def test_disabled_groups_are_not_retained_by_live_factory_watches(self):
        self.runlua('''setup(); weak=setmetatable({}, {__mode='v'}); g=nil
          for i=1,40 do
            local previous=rt.current[1]; weak[i]=previous
            assert(rt:Action(1,'disable',{},nil,{groupId=previous.id}).key=='m09')
            local f=make(3000+i,true); template(f); assert(rt:Configure(1,f).key=='m05')
          end
          collectgarbage('collect'); collectgarbage('collect')
          for i=1,40 do assert(weak[i]==nil) end
          assert(table.getn(rt.groups)==1 and rt.current[1].enabled)
        ''')

    def test_localized_active_group_limit_is_not_lifetime_limit(self):
        path=Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/localization.lua'
        language=self.lua.execute(path.read_text(encoding='utf-8'))
        self.assertIn('одновременно', language['ru']['m04'].lower())
        self.assertIn('at once', language['en']['m04'].lower())

    def test_assembly_diagnostics_correlate_runtime_and_attempt(self):
        self.runlua('''setup(); a=build(root,101); now=30; rt:Tick(); drive(a); now=34; rt:Tick()
          local submitting,returned,issued,ended=0,0,0,0
          local prefix='runtime='..tostring(rt.runtimeId)..' group='..tostring(g.id)
          for i,s in ipairs(logs) do
            if string.find(s,'[PSG_ASSEMBLY]',1,true) and string.find(s,prefix,1,true)
              and string.find(s,'attempt=1',1,true) then
              if string.find(s,'event=approach_submitting',1,true) then submitting=i end
              if string.find(s,'event=approach_command_returned',1,true) then returned=i end
              if string.find(s,'event=approach_issued',1,true) then issued=i end
              if string.find(s,'event=approach_ended',1,true) then ended=i end
            end
          end
          assert(submitting>0 and submitting<returned and returned<issued and issued<ended)
          local other=Runtime.New(); assert(other.runtimeId~=rt.runtimeId)
        ''')

    def test_partial_native_errors_log_unknown_without_retry(self):
        for phase in ('approach', 'clear', 'route'):
            with self.subTest(phase=phase):
                self.setUp()
                self.runlua("setup(); attempts=0; a=build(root,101)")
                if phase == 'approach':
                    self.runlua("function IssueFormMove() attempts=attempts+1; error('partial approach') end; now=30; rt:Tick()")
                    event, detail = 'approach_failed', 'result=unknown_partial'
                else:
                    self.runlua("b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}; g.paused=true; now=30; rt:Tick(); g.paused=false")
                    if phase == 'clear':
                        self.runlua("function IssueClearCommands() attempts=attempts+1; error('partial clear') end")
                        detail = 'phase=clear'
                    else:
                        self.runlua("function IssueFormPatrol() attempts=attempts+1; error('partial route') end")
                        detail = 'phase=step step=2'
                    self.runlua('now=31; rt:Tick()')
                    event = 'route_failed'
                self.lua.globals().wanted_event = event
                self.lua.globals().wanted_detail = detail
                self.runlua("""assert(attempts==1 and g.fault)
                  for t=31,100 do now=t; rt:Tick() end; assert(attempts==1)
                  local found=false; for _,s in ipairs(logs) do
                    if string.find(s,'[PSG_ASSEMBLY]',1,true) and string.find(s,'event='..wanted_event,1,true)
                      and string.find(s,wanted_detail,1,true) and string.find(s,'attempt=1',1,true) then found=true end
                  end; assert(found)
                """)

    def test_inherited_route_fallback_expires_and_fresh_observation_recovers(self):
        self.runlua('''setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
          a=build(root,101); a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}}
          now=30; rt:Tick(); assert(a.moveTo); drive(a); now=34; rt:Tick()
          assert(g.units[1].staged and g.sent==0)
          now=160; b=build(root,102); rt:Tick(); assert(g.sent==0 and not b.moveTo)
          g.nativeObservation={status='ok',observedTick=160,route={{action='patrol',position={200,0,200}}}}
          now=180; rt:Tick(); assert(b.moveTo); drive(b); now=190; rt:Tick()
          assert(g.sent==1 and calls[3][1]=='patrol' and calls[3][3][1]==200)
        ''')

    def test_unselected_member_does_not_block_or_receive_commands(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); extra=build(root,103)
          a.pos={50,0,50}; b.pos={50,0,50}; extra.pos={50,0,50}
          reads=0; function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; local nearby={}
            for _,u in ipairs({a,b,extra}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(nearby,u) end
            end; return nearby
          end
          local inherited=extra.q
          now=30; rt:Tick(); assert(reads==1 and g.sent==1 and table.getn(calls)==2 and not g.fault)
          assert(rt:Snapshot(1).reason~='dispatch_wait_member' and extra.q==inherited)
          assert(calls[1][2][1]==a and calls[1][2][2]==b)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=extra) end end
          for _,u in ipairs(cleared) do assert(u~=extra) end
          assert(table.getn(g.units)==1 and g.units[1].object==extra)
        ''')

    def test_known_same_group_root_and_remote_guard_approach_concurrently(self):
        # Characterization: this reduces waiting at the Guard factory but can
        # result in independent native formations converging on the same rally.
        self.runlua('''setup(); helper=make(40,true); helper.pos={200,0,200}; helper.guard=root
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={210,0,200}
          now=30; rt:Tick(); now=33; rt:Tick()
          assert(g.sent==0 and a.moveTo and b.moveTo and table.getn(calls)==2)
          assert(a.moveTo[1]==50 and a.moveTo[3]==50 and b.moveTo[1]==50 and b.moveTo[3]==50)
          assert(g.units[1].stage and g.units[2].stage)
        ''')

    def test_simultaneous_extra_waits_for_next_squad_without_overfill_approach(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); extra=build(root,103)
          now=30; rt:Tick(); assert(table.getn(calls)==1 and table.getn(calls[1][2])==2)
          assert(calls[1][2][1]==a and calls[1][2][2]==b and not extra.moveTo)
          assert(g.units[1].stage and g.units[2].stage and not g.units[3].stage)
          drive(a); drive(b); now=40; rt:Tick(); assert(g.sent==1 and not extra.moveTo)
          now=50; rt:Tick(); assert(extra.moveTo and extra.moveTo[1]==50 and table.getn(g.units)==1)
          assert(not g.fault)
        ''')

    def test_approach_reserves_requirements_across_root_and_guard(self):
        self.runlua('''setup(); helper=make(40,true); helper.guard=root; helper.pos={200,0,200}
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={210,0,200}
          extra=build(helper,103); extra.pos={210,0,200}
          now=30; rt:Tick(); now=33; rt:Tick()
          assert(a.moveTo and b.moveTo and not extra.moveTo and table.getn(calls)==2)
          assert(table.getn(calls[1][2])==1 and table.getn(calls[2][2])==1)
          drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1 and not extra.moveTo)
          now=40; rt:Tick(); now=43; rt:Tick(); assert(extra.moveTo and not g.fault)
        ''')

    def test_approach_reserves_exact_blueprint_deficits(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=1},{blueprint='scout',count=1}},repeats=1}},true)
          a=build(root,101,'tank'); extra=build(root,102,'tank'); scout=build(root,103,'scout')
          now=30; rt:Tick(); assert(table.getn(calls)==1 and table.getn(calls[1][2])==2)
          assert(calls[1][2][1]==a and calls[1][2][2]==scout and not extra.moveTo)
          drive(a); drive(scout); now=40; rt:Tick(); assert(g.sent==1 and not g.fault)
        ''')

    def test_dead_inflight_member_frees_approach_deficit_without_reissue(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); replacement=build(root,103)
          now=30; rt:Tick(); assert(table.getn(calls)==1 and table.getn(calls[1][2])==2)
          a.Dead=true; now=40; rt:Tick()
          assert(replacement.moveTo and table.getn(calls)==2 and table.getn(calls[2][2])==1)
          assert(calls[2][2][1]==replacement and not g.fault)
          drive(b); drive(replacement); now=50; rt:Tick(); assert(g.sent==1)
        ''')

    def test_all_dispatch_wait_reasons_have_localized_text(self):
        path=Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/localization.lua'
        language=self.lua.execute(path.read_text(encoding='utf-8'))
        keys=('member','friendly','departure','assembly','budget','unknown','crowded','bounds','size')
        for lang in ('ru','en'):
            for key in keys:
                text=language[lang]['dispatch_wait_'+key]
                self.assertTrue(isinstance(text,str) and len(text)>5,(lang,key))

    def test_crowded_rally_waits_without_unbounded_lua_object_reads(self):
        self.runlua('''setup(); obstacle=make(900,false); inspected=0
          function obstacle:GetArmy() inspected=inspected+1; return 1 end
          function GetUnitsInRect() local result={}; for i=1,257 do result[i]=obstacle end; return result end
          a=build(root,101); b=build(root,102); a.pos={50,0,50}; b.pos={50,0,50}
          now=30; rt:Tick(); assert(g.sent==0 and not g.fault and inspected==0)
          assert(rt:Snapshot(1).reason=='dispatch_wait_crowded')
          assert(table.getn(calls)==0)
        ''')

    def test_dispatch_wait_reason_is_independent_of_query_result_order(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); extra=build(root,103)
          a.pos={50,0,50}; b.pos={50,0,50}; extra.pos={50,0,50}
          outsider=make(900,true); reversed=false
          function GetUnitsInRect()
            if reversed then return {outsider,extra,a,b} else return {a,b,extra,outsider} end
          end
          now=30; rt:Tick(); assert(g.sent==0 and g.dispatchWaitReason=='friendly_at_rally')
          reversed=true; now=60; rt:Tick()
          assert(g.sent==0 and g.dispatchWaitReason=='friendly_at_rally' and not g.fault)
          for _,u in ipairs(cleared) do assert(u~=extra and u~=outsider) end
        ''')

    def test_parallel_approach_diagnostic_is_timed_bounded_and_does_not_reorder(self):
        self.runlua('''setup(); helper=make(40,true); helper.pos={200,0,200}; helper.guard=root
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={210,0,200}
          now=30; rt:Tick(); now=33; rt:Tick(); assert(table.getn(calls)==2)
          local function samples()
            local count=0
            for _,s in ipairs(logs) do
              if string.find(s,'event=parallel_approaches',1,true) then count=count+1 end
            end
            return count
          end
          assert(samples()==1); local found=false
          for _,s in ipairs(logs) do
            if string.find(s,'event=parallel_approaches',1,true) and string.find(s,'tick=33',1,true)
              and string.find(s,'attempts=1:1:',1,true) and string.find(s,',2:1:',1,true)
              and string.find(s,'total=2',1,true) then found=true end
          end; assert(found)
          for t=40,250,10 do now=t; rt:Tick() end
          assert(samples()==3 and table.getn(calls)==2 and not g.fault)
        ''')

    def test_parallel_diagnostic_stops_when_only_one_approach_remains(self):
        self.runlua('''setup(); helper=make(40,true); helper.pos={200,0,200}; helper.guard=root
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={210,0,200}
          now=30; rt:Tick(); now=33; rt:Tick(); drive(a); now=40; rt:Tick()
          for t=50,250,10 do now=t; rt:Tick() end
          local count=0; for _,s in ipairs(logs) do
            if string.find(s,'event=parallel_approaches',1,true) then count=count+1 end
          end; assert(count==1 and table.getn(calls)==2 and not g.fault)
        ''')

    def test_mixed_approach_claims_do_not_overwrite_ground_reservation(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=2},{blueprint='scout',count=1}},repeats=1}},true)
          helper=make(40,true); helper.guard=root; assert(rt:Install(g,helper))
          ground=build(root,101); air=build(helper,102,'scout'); air.air=true; air.land=false
          other=Runtime.New(); f2=make(70,true); template(f2); f2.rally={50,0,50}
          assert(other:Configure(1,f2)); h=other.current[1]; h.route=g.route
          c=build(f2,201)
          now=30; rt:Tick(); now=33; rt:Tick()
          assert(ground.moveTo and air.moveTo and table.getn(calls)==2)
          now=40; other:Tick(); assert(not c.moveTo and table.getn(calls)==2, 'unexpected early move: '..tostring(c.moveTo)..' calls='..table.getn(calls))
          drive(ground); now=41; rt:Tick()
          now=70; other:Tick(); assert(c.moveTo and table.getn(calls)==3, 'no later move calls='..table.getn(calls)..' logs='..table.concat(logs,'|'))
        ''')

    def test_departed_batch_does_not_block_or_receive_new_commands(self):
        self.runlua('''setup(); first=g
          other=Runtime.New(); f2=make(40,true); f2.pos={200,0,200}; f2.rally={50,0,50}; template(f2)
          assert(other:Configure(1,f2)); second=other.current[1]; second.route=first.route
          a=build(root,101); b=build(root,102); c=build(f2,201); c.pos={210,0,200}
          a.pos={50,0,50}; b.pos={50,0,50}; reads=0
          function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; local result={}
            for _,u in ipairs({a,b,c}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(result,u) end
            end; return result
          end
          now=30; rt:Tick(); assert(first.sent==1 and table.getn(calls)==2)
          local beforeA=a.q; local beforeB=b.q
          other:Tick(); assert(c.moveTo and reads==2 and table.getn(calls)==3)
          assert(calls[3][2][1]==c and a.q==beforeA and b.q==beforeB and not second.fault)
          now=36; other:Tick()
          assert(table.getn(calls)==3 and a.q==beforeA and b.q==beforeB)
        ''')

    def test_stationary_friendly_mixed_with_departures_keeps_slow_retry(self):
        self.runlua('''setup(); first=g
          other=Runtime.New(); f2=make(40,true); f2.pos={200,0,200}; f2.rally={50,0,50}; template(f2)
          assert(other:Configure(1,f2)); second=other.current[1]; second.route=first.route
          a=build(root,101); b=build(root,102); c=build(f2,201); c.pos={210,0,200}
          a.pos={50,0,50}; b.pos={50,0,50}; obstacle=make(900,false); obstacle.pos={50,0,50}
          obstacle.structure=true; obstacle.mobile=false
          obstacle.q={{commandType=25}}; includeObstacle=false; reads=0
          function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; local result={}
            for _,u in ipairs({a,b,c}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(result,u) end
            end
            if includeObstacle then table.insert(result,obstacle) end
            return result
          end
          now=30; rt:Tick(); assert(first.sent==1); includeObstacle=true; other:Tick()
          assert(not c.moveTo and second.stageRetryAt==60 and obstacle.q[1].commandType==25)
          for t=31,59 do now=t; other:Tick() end
          assert(reads==2 and table.getn(calls)==2 and obstacle.q[1].commandType==25)
        ''')

    def test_stopped_departed_unit_never_receives_new_commands(self):
        self.runlua('''setup(); first=g
          other=Runtime.New(); f2=make(40,true); f2.pos={200,0,200}; f2.rally={50,0,50}; template(f2)
          assert(other:Configure(1,f2)); second=other.current[1]; second.route=first.route
          a=build(root,101); b=build(root,102); c=build(f2,201); c.pos={210,0,200}
          a.pos={50,0,50}; b.pos={50,0,50}; reads=0
          function GetUnitsInRect(x1,z1,x2,z2) reads=reads+1; return {a,b} end
          now=30; rt:Tick(); assert(first.sent==1); a.q={}; b.q={{commandType=10,x=500,z=500}}
          other:Tick(); assert(c.moveTo and table.getn(calls)==3)
          now=126; other:Tick(); now=132; other:Tick()
          assert(table.getn(calls)==3 and table.getn(a.q)==0 and b.q[1].x==500)
          for i=3,table.getn(calls) do for _,u in ipairs(calls[i][2]) do assert(u~=a and u~=b) end end
        ''')

    def test_preassembled_squad_dispatches_without_recommanding_departures(self):
        self.runlua('''setup(); first=g
          other=Runtime.New(); f2=make(40,true); f2.rally={50,0,50}; template(f2)
          assert(other:Configure(1,f2)); second=other.current[1]; second.route=first.route
          a=build(root,101); b=build(root,102); c=build(f2,201); d=build(f2,202)
          a.pos={50,0,50}; b.pos={50,0,50}; c.pos={50,0,50}; d.pos={50,0,50}
          local after=false; reads=0
          function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; local result={}
            for _,u in ipairs(after and {a,b,c,d} or {a,b}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(result,u) end
            end; return result
          end
          now=30; rt:Tick(); assert(first.sent==1); local qa=a.q; local qb=b.q
          after=true; other:Tick()
          assert(second.sent==1 and table.getn(calls)==4 and not second.fault)
          assert(a.q==qa and b.q==qb)
          for i=3,4 do for _,u in ipairs(calls[i][2]) do assert(u~=a and u~=b) end end
        ''')

    def test_many_groups_rechecking_departures_still_make_bounded_progress(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; contenders={}; reads={}
          for i=1,12 do
            local r=Runtime.New(); local f=make(200+i,true); f.pos={200+i*3,0,200}; f.rally={50,0,50}
            template(f); assert(r:Configure(1,f)); local h=r.current[1]; h.route=g.route
            local u=build(f,1000+i); u.pos={f.pos[1]+10,0,f.pos[3]}
            contenders[i]={runtime=r,unit=u}
          end
          function GetUnitsInRect(x1,z1,x2,z2)
            reads[now]=(reads[now] or 0)+1
            if now<50 then return {a,b} end
            return nil
          end
          now=30; rt:Tick(); assert(g.sent==1)
          for t=30,400 do
            now=t
            for _,entry in ipairs(contenders) do
              entry.runtime:Tick()
              if entry.unit.moveTo then drive(entry.unit) end
            end
          end
          local total=0; for _,n in pairs(reads) do assert(n<=8); total=total+n end
          assert(total>=13)
          for _,entry in ipairs(contenders) do assert(entry.unit.moveTo and not entry.runtime.current[1].fault) end
          assert(table.getn(calls)==14)
        ''')

    def test_old_and_new_departures_are_not_recommanded_after_many_batches(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=100}},repeats=1}},true)
          local oldest,newest
          -- Exercise capacity deterministically in one mock tick, rather than
          -- relying on Lua GC or on a real engine producing 600 units at once.
          for batch=1,6 do
            now=0 -- mock-only: make each batch old enough at the same dispatch tick
            local group={}
            for i=1,100 do
              local u=build(root,1000+(batch-1)*100+i); u.pos={50,0,50}; group[i]=u
            end
            if batch==1 then oldest=group[1] end
            if batch==6 then newest=group[100] end
            now=30; rt:Tick(); assert(g.sent==batch)
          end
          local other1=Runtime.New(); local f1=make(41,true); f1.rally={50,0,50}; template(f1)
          assert(other1:Configure(1,f1)); local h1=other1.current[1]; h1.route=g.route; local u1=build(f1,2001)
          local other2=Runtime.New(); local f2=make(42,true); f2.rally={50,0,50}; template(f2)
          assert(other2:Configure(1,f2)); local h2=other2.current[1]; h2.route=g.route; local u2=build(f2,2002)
          local oldQueue=oldest.q; local newQueue=newest.q
          now=50; function GetUnitsInRect() return {oldest} end; other1:Tick()
          assert(u1.moveTo and oldest.q==oldQueue)
          drive(u1); now=54; other1:Tick()
          function GetUnitsInRect() return {newest} end; now=80; other2:Tick()
          assert(u2.moveTo and newest.q==newQueue and oldest.q==oldQueue)
          for _,u in ipairs(calls[table.getn(calls)][2]) do assert(u~=oldest and u~=newest) end
        ''')

    def test_nearby_root_and_guard_members_leave_as_one_native_batch(self):
        self.runlua('''setup(); helper=make(40,true); helper.guard=root; helper.pos={27,0,20}
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={37,0,20}
          outsider=make(900,false); outsider.pos={36,0,20}; outsider.q={{commandType=25}}
          now=30; rt:Tick()
          assert(table.getn(calls)==1 and calls[1][1]=='move' and table.getn(calls[1][2])==2)
          assert(calls[1][2][1]==a and calls[1][2][2]==b)
          assert(calls[1][3][1]==50 and calls[1][3][3]==50 and g.sent==0)
          assert(outsider.q[1].commandType==25 and g.units[1].stage.attempt==g.units[2].stage.attempt)
          drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1 and table.getn(calls)==3)
        ''')

    def test_nearby_guard_manual_order_is_not_included_in_batch(self):
        self.runlua('''setup(); helper=make(40,true); helper.guard=root; helper.pos={27,0,20}
          assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102); b.pos={37,0,20}
          now=1; rt:Tick(); b.q={{commandType=10,x=333,z=333}}
          now=30; rt:Tick(); now=33; rt:Tick()
          assert(table.getn(calls)==1 and table.getn(calls[1][2])==1 and calls[1][2][1]==a)
          assert(b.q[1].commandType==10 and b.q[1].x==333 and g.released==1)
        ''')

    def test_cross_factory_merge_is_local_and_never_waits_for_distant_guard(self):
        for x, expected in ((42, 1), (42.1, 2)):
            with self.subTest(helper_unit_x=x):
                self.setUp()
                self.runlua('''setup(); helper=make(40,true); helper.guard=root; helper.pos={32,0,20}
                  assert(rt:Install(g,helper)); a=build(root,101); b=build(helper,102)
                ''')
                self.runlua('b.pos={%s,0,20}; now=30; rt:Tick(); assert(a.moveTo); now=33; rt:Tick()' % x)
                self.assertEqual(self.ev('table.getn(calls)'), expected)
                self.assertTrue(self.ev('b.moveTo~=nil and not g.fault'))
                self.assertEqual(self.ev('calls[1][3][1]'), 50)

    def test_nearby_producers_still_respect_batch_limit_and_composition(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=9}},repeats=1}},true)
          helper=make(40,true); helper.guard=root; helper.pos={27,0,20}; assert(rt:Install(g,helper))
          for i=1,4 do build(root,100+i) end
          members={}; for i=1,6 do local u=build(helper,200+i); u.pos={37,0,20}; members[i]=u end
          now=30; rt:Tick(); assert(table.getn(calls)==1 and table.getn(calls[1][2])==8)
          assert(not members[5].moveTo and not members[6].moveTo)
          now=33; rt:Tick(); assert(table.getn(calls)==2 and table.getn(calls[2][2])==1)
          assert(members[5].moveTo and not members[6].moveTo and not g.fault)
        ''')

    def test_dispatch_ignores_unselected_and_preserves_outsider_queues(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); extra=build(root,103)
          a.pos={50,0,50}; b.pos={50,0,50}; extra.pos={50,0,50}
          outsider=make(900,false); outsider.q={{commandType=25}}
          function GetUnitsInRect() return {outsider,extra,b,a,extra} end
          local original=extra.q; local outside=outsider.q
          now=30; rt:Tick(); local s=rt:Snapshot(1)
          assert(s.reason~='dispatch_wait_member' and not s.rallyBlockers)
          assert(g.sent==1 and table.getn(calls)==2 and calls[1][2][1]==a and calls[1][2][2]==b)
          assert(extra.q==original and outsider.q==outside and outsider.q[1].commandType==25)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=extra and u~=outsider) end end
          for _,u in ipairs(cleared) do assert(u~=extra and u~=outsider) end
        ''')

    def test_manual_extra_move_is_preserved_after_dispatch(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); extra=build(root,103)
          a.pos={50,0,50}; b.pos={50,0,50}; extra.pos={50,0,50}
          function GetUnitsInRect(x1,z1,x2,z2)
            local result={}; for _,u in ipairs({a,b,extra}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(result,u) end
            end; return result
          end
          now=30; rt:Tick(); assert(g.sent==1 and not rt:Snapshot(1).rallyBlockers)
          -- Simulate an explicit player order, not a PSG-issued movement.
          extra.q={{commandType=2,x=90,y=0,z=90}}; extra.pos={90,0,90}
          now=31; rt:Tick(); assert(g.released==1 and extra.q[1].x==90 and g.sent==1)
          assert(not rt:Snapshot(1).rallyBlockers)
          now=60; rt:Tick(); assert(g.sent==1 and extra.q[1].x==90 and table.getn(calls)==2)
          for _,call in ipairs(calls) do for _,u in ipairs(call[2]) do assert(u~=extra) end end
        ''')

    def test_extra_selection_is_independent_of_world_result_order(self):
        for reverse in (False, True):
            with self.subTest(reverse=reverse):
                self.setUp()
                self.runlua("""setup(); a=build(root,101); b=build(root,102); all={a,b}; saved={}
                  a.pos={50,0,50}; b.pos={50,0,50}
                  for i=1,12 do local u=build(root,200+i); u.pos={50,0,50}; table.insert(all,u); saved[u]=u.q end
                """)
                self.runlua("reverse=" + str(reverse).lower() + """; function GetUnitsInRect()
                  local result={}; for i=1,table.getn(all) do
                    local j=reverse and table.getn(all)-i+1 or i; table.insert(result,all[j])
                  end; return result end
                  now=30; rt:Tick(); assert(g.sent==1 and not g.fault and not rt:Snapshot(1).rallyBlockers)
                  assert(table.getn(calls)==2 and calls[1][2][1]==a and calls[1][2][2]==b)
                  assert(table.getn(g.units)==12)
                  for u,q in pairs(saved) do
                    assert(u.q==q); for _,c in ipairs(calls) do for _,v in ipairs(c[2]) do assert(v~=u) end end
                    for _,v in ipairs(cleared) do assert(v~=u) end
                  end
                """)

    def test_unreadable_structure_id_never_turns_obstacle_into_safe_area(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); blocker=make(900,true)
          a.pos={50,0,50}; b.pos={50,0,50}; blocker.q={{commandType=25}}
          function blocker:GetEntityId() error('unavailable') end
          function GetUnitsInRect() return {a,b,blocker} end
          now=30; rt:Tick()
          assert(g.sent==0 and not g.fault and g.dispatchWaitReason=='friendly_at_rally')
          assert(not rt:Snapshot(1).rallyBlockers and table.getn(calls)==0)
          assert(blocker.q[1].commandType==25)
          for _,u in ipairs(cleared) do assert(u~=blocker) end
        ''')

    def test_dispatch_prefers_eligible_members_near_rally_over_distant_extras(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); c=build(root,103)
          a.pos={63,0,50}; b.pos={50,0,50}; c.pos={51,0,50}; a.q={}; b.q={}; c.q={}
          -- An earlier larger approach may have a wider arrival radius.
          for _,e in ipairs(g.units) do e.departed=true; e.commanded=true; e.phase='held'; e.staged=true; e.arrivalRadius=15 end
          function GetUnitsInRect(x1,z1,x2,z2)
            local result={}; for _,u in ipairs({a,b,c}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(result,u) end
            end; return result
          end
          now=30; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(calls)==2)
          assert(calls[1][2][1]==b and calls[1][2][2]==c)
          assert(table.getn(g.units)==1 and g.units[1].object==a and table.getn(a.q)==0)
        ''')

    def test_excess_builds_do_not_inflate_current_approach_to_an_impossible_radius(self):
        self.runlua('''setup(); units={}; for i=1,300 do units[i]=build(root,1000+i) end
          now=30; rt:Tick()
          assert(not g.fault and table.getn(calls)==1 and table.getn(calls[1][2])==2)
          assert(units[1].moveTo and units[2].moveTo and not units[3].moveTo)
          assert(g.units[1].stage and g.units[1].stage.radius<10)
        ''')

    def test_excess_dimensions_still_screen_approach_conservatively(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); extra=build(root,103)
          function extra:GetBlueprint() return {BlueprintId='tank',Footprint={SizeMax=50}} end
          now=30; rt:Tick(); assert(table.getn(calls)==0 and not g.fault)
          local found=false; for _,s in ipairs(logs) do
            if string.find(s,'reason=unknown_size',1,true) then found=true end
          end; assert(found)
        ''')

    def test_preferred_selection_preserves_blueprint_quotas_and_player_order(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=1},{blueprint='scout',count=1}},repeats=1}},true)
          far=build(root,101,'tank'); near=build(root,102,'tank'); scout=build(root,103,'scout')
          far.pos={63,0,50}; near.pos={50,0,50}; scout.pos={51,0,50}
          for _,e in ipairs(g.units) do e.object.q={}; e.departed=true; e.commanded=true; e.phase='held'; e.staged=true; e.arrivalRadius=15 end
          function GetUnitsInRect(x1,z1,x2,z2)
            local result={}; for _,u in ipairs({far,near,scout}) do
              if u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(result,u) end
            end; return result
          end
          near.q={{commandType=2,x=222,z=222}} -- explicit player order: never select this unit
          now=30; rt:Tick(); assert(g.sent==1 and near.q[1].x==222 and g.released==1)
          assert(table.getn(calls)==2 and table.getn(calls[1][2])==2)
          assert(calls[1][2][1]==far and calls[1][2][2]==scout)
          for _,call in ipairs(calls) do for _,u in ipairs(call[2]) do assert(u~=near) end end
        ''')
