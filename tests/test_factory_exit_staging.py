"""Runtime safety checks. FAF-native pathing and command queues need playtesting."""
import unittest
import test_playtest_runtime as fixture

class FactoryExitStagingTests(unittest.TestCase):
    setUp=fixture.PlaytestRuntimeTests.setUp
    runlua=fixture.PlaytestRuntimeTests.runlua
    ev=fixture.PlaytestRuntimeTests.ev

    def prepare(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          obstacle=make(900,false); obstacle.bp='engineer';
          function GetUnitsInRect(x1,z1,x2,z2) return nil end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          now=60; rt:Tick()''')

    def test_incomplete_units_move_once_and_wait_for_arrival(self):
        self.prepare()
        self.assertEqual(self.ev('table.getn(calls)'),1)
        self.assertEqual(self.ev('table.getn(calls[1][2])'),2)
        self.assertEqual(self.ev('g.units[1].phase'),'staging')
        self.assertEqual(self.ev('g.sent'),0)
        self.runlua('''now=70; rt:Tick(); assert(table.getn(calls)==1 and g.sent==0)
          a.pos=a.moveTo; b.pos=b.moveTo; a.q={}; b.q={}; now=80; rt:Tick()
          assert(g.units[1].staged and g.units[2].staged)
          c=build(root,103); now=110; rt:Tick()''')
        self.assertEqual(self.ev('g.sent'),1)
        self.assertEqual(self.ev('table.getn(dispatchCalls()[2][2])'),3)

    def test_external_order_during_transit_released_not_overwritten(self):
        self.prepare()
        self.runlua('''a.q={{commandType=10,x=333,z=333}}; now=70; rt:Tick()''')
        self.assertEqual(self.ev('g.released'),1)
        self.assertEqual(self.ev('a.q[1].commandType'),10)
        self.assertEqual(self.ev('table.getn(calls)'),1)

    def test_stop_away_from_staging_released_without_reissue(self):
        self.prepare()
        self.runlua('''a.q={}; now=70; rt:Tick()''')
        self.assertEqual(self.ev('g.released'),1)
        self.assertEqual(self.ev('table.getn(calls)'),1)

    def test_blocked_or_unknown_candidate_no_order_to_any_unit(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          obstacle=make(900,false); obstacle.bp='engineer'; reads=0
          function GetUnitsInRect() reads=reads+1; return {obstacle} end
          a=build(root,101); now=30; rt:Tick(); now=60; rt:Tick()''')
        self.assertEqual(self.ev('table.getn(calls)'),0)
        self.assertLessEqual(self.ev('reads'),50)  # <=25 deterministic candidates per attempt, two ticks
        self.assertGreater(self.ev('reads'),0)
        self.assertEqual(self.ev('g.units[1].phase'),'held')
        self.assertEqual(self.ev('obstacle.q[1]'),None)
        self.runlua('''function GetUnitsInRect() error('query failed') end; now=100; rt:Tick()''')
        self.assertEqual(self.ev('table.getn(calls)'),0)
        self.assertIsNone(self.ev('g.fault'))

    def test_other_runtimes_reserve_separate_destinations(self):
        self.runlua('''setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          first=g; f2=make(30,true); template(f2); f2.rally={50,0,50}
          other=Runtime.New(); assert(other:Configure(1,f2)); second=other.current[1]
          other:SavePlans(second,{{items={{blueprint='tank',count=3}},repeats=1}},true); second.route=first.route
          function GetUnitsInRect() return nil end
          a=build(root,101); b=build(f2,201); now=30; rt:Tick(); other:Tick()
          now=60; rt:Tick(); other:Tick()
          assert(first.units[1].stage and second.units[1].stage)
          assert(first.units[1].stage.target[1]~=second.units[1].stage.target[1]
             or first.units[1].stage.target[3]~=second.units[1].stage.target[3])
        ''')

    def test_two_factories_sixty_unit_pressure_and_nonparticipant(self):
        self.runlua("""setup()
          rt:SavePlans(g,{{items={{blueprint='tank',count=60}},repeats=1}},true)
          f2=make(40,true); f2.pos={32,0,20}; f2.guard=root
          assert(rt:Install(g,f2))
          helper=make(900,false); helper.bp='engineer'; helper.pos={26,0,24}; helper.q={{commandType=25}}
          world={root,f2,helper}; reads=0
          function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; local found={}
            for _,u in ipairs(world) do
              if not u.Dead and u.pos[1]>=x1 and u.pos[1]<=x2 and u.pos[3]>=z1 and u.pos[3]<=z2 then table.insert(found,u) end
            end
            return found
          end
          for i=1,30 do
            local a=build(root,1000+i); local b=build(f2,2000+i)
            a.pos={30,0,20}; b.pos={42,0,20}
            table.insert(world,a); table.insert(world,b)
            now=now+30; rt:Tick()
            for _,e in ipairs(g.units) do if e.stage then drive(e.object) end end
          end
          for i=1,100 do
            now=now+30; rt:Tick()
            for _,e in ipairs(g.units) do if e.stage then drive(e.object) end end
            if g.sent>0 then break end
          end
          assert(g.sent==1 and not g.fault and reads>0)
          assert(helper.q[1].commandType==25)
          for _,c in ipairs(calls) do
            for _,u in ipairs(c[2]) do assert(u~=helper and u~=root and u~=f2) end
          end
        """)

    def test_unreachable_candidate_advances_to_another_without_ordering_it(self):
        self.runlua("""setup(); function GetUnitsInRect() return nil end
          a=build(root,101); b=build(root,102); tried={}
          function a:CanPathTo(p) table.insert(tried,{p[1],p[3]}); return p[1]<=50 end
          function b:CanPathTo(p) return p[1]<=50 end
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and table.getn(tried)==1)
          now=60; rt:Tick(); assert(g.sent==1 and table.getn(tried)>=2)
          assert(calls[1][3][1]<=50)
        """)

    def test_unknown_or_errored_path_never_issues_orders(self):
        self.runlua("""setup(); function GetUnitsInRect() return nil end
          a=build(root,101); b=build(root,102)
          function a:CanPathTo(p) return nil end
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
          function a:CanPathTo(p) error('native path unavailable') end
          now=60; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
          function a:CanPathTo(p) return true end
          now=90; rt:Tick(); assert(g.sent==1)
        """)

    def test_all_units_checked_with_bounded_work_over_multiple_ticks(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          pathCalls=0; agents={}
          for i=1,20 do
            local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p) pathCalls=pathCalls+1; return true end
          end
          now=30; rt:Tick(); assert(g.sent==0 and pathCalls==8)
          now=40; rt:Tick(); assert(g.sent==0 and pathCalls==16)
          now=50; rt:Tick(); assert(g.sent==1 and pathCalls==20)
        """)

    def test_changed_member_invalidates_partial_path_checks(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=12}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          pathCalls=0; agents={}
          for i=1,12 do local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p) pathCalls=pathCalls+1; return true end end
          now=30; rt:Tick(); assert(g.sent==0 and pathCalls==8)
          agents[1].pos={34,0,20} -- moved beyond the probe tolerance
          now=40; rt:Tick(); assert(g.sent==1 and pathCalls==13)
        """)

    def test_twenty_units_progress_when_one_checked_unit_is_pushed_aside(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          agents={}; pathCalls=0
          for i=1,20 do local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p) pathCalls=pathCalls+1; return true end end
          now=30; rt:Tick(); assert(g.sent==0 and pathCalls==8)
          agents[1].pos={34,0,20}; now=40; rt:Tick(); assert(g.sent==0 and pathCalls==16)
          now=50; rt:Tick(); assert(g.sent==1 and pathCalls==21)
        """)

    def test_native_path_probe_cannot_mutate_saved_or_issued_destination(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          for i=1,20 do local u=build(root,1000+i)
            function u:CanPathTo(p) p[1]=999; p[3]=999; return true end
          end
          for i=1,5 do now=20+i*10; rt:Tick(); if g.sent>0 then break end end
          assert(g.sent==1 and calls[1][3][1]<100 and calls[1][3][3]<100)
        """)

    def test_full_squad_waits_if_destination_occupied(self):
        self.runlua("""setup(); blocker=make(900,false); blocker.bp='engineer'; count=0
          function GetUnitsInRect() count=count+1; return {blocker} end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(g.sent==0 and table.getn(g.units)==2 and count<=25 and count>0)
          assert(table.getn(calls)==0 and blocker.q[1]==nil)
          function GetUnitsInRect() return nil end
          now=60; rt:Tick(); assert(g.sent==1)
        """)

    def test_busy_base_expands_outward_then_returns_to_base_when_clear(self):
        self.runlua("""setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={50,0,50}; blocker=make(900,false)
          function GetUnitsInRect(x1,z1,x2,z2)
            local x=(x1+x2)/2; local z=(z1+z2)/2
            if (x-50)*(x-50)+(z-50)*(z-50)<400 then return {blocker} end
            return nil
          end
          now=30; rt:Tick(); assert(g.sent==1 and table.getn(g.units)==0)
          first=dispatchCalls()[1][3]
          local d1=math.sqrt((first[1]-50)^2+(first[3]-50)^2)
          assert(d1>20 and d1<=35)
          -- The next batch sees the original neighbourhood clear and searches
          -- from the base ring again rather than retaining a stale expansion.
          function GetUnitsInRect() return nil end
          c=build(root,103); d=build(root,104); c.pos={50,0,50}; d.pos={50,0,50}
          now=60; rt:Tick(); assert(g.sent==2)
          second=dispatchCalls()[4][3]
          local d2=math.sqrt((second[1]-50)^2+(second[3]-50)^2)
          assert(d2<=20)
          assert(blocker.q[1]==nil)
        """)

    def test_stage_targets_producer_neighborhood_even_with_distant_root_rally(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          root.rally={450,0,450}; g.rally={450,0,450}; g.nativeRally={450,0,450}
          helper=make(30,true); helper.pos={100,0,100}; helper.guard=root
          assert(rt:Install(g,helper)); g.stageCursor=1
          function GetUnitsInRect() return nil end
          a=build(helper,101); a.pos={110,0,100}; now=30; rt:Tick(); now=60; rt:Tick(); now=90; rt:Tick()
          assert(a.moveTo and (a.moveTo[1]-100)^2+(a.moveTo[3]-100)^2<=30^2+0.01)
          assert((a.moveTo[1]-450)^2+(a.moveTo[3]-450)^2>100^2)
        """)

    def test_dispatch_stays_near_rally_at_initial_and_expanded_boundaries(self):
        self.runlua("""setup(); root.pos={267.5,0,75.5}; root.rally={273.896,0,66.754}
          g.rally={273.896,0,66.754}; g.nativeRally={273.896,0,66.754}
          ScenarioInfo.PlayableArea={220,60,304,116}
          function GetUnitsInRect() return nil end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          local target=calls[1][3]
          assert(g.sent==1 and target)
          assert((target[1]-g.rally[1])^2+(target[3]-g.rally[3])^2<=30^2+0.01)
          assert(target[1]>=220 and target[1]<=304 and target[3]>=60 and target[3]<=116)
        """)

    def test_current_scenario_rectangle_and_physical_map_intersection(self):
        self.runlua("""setup(); ScenarioInfo.size={50,50}
          ScenarioInfo.PlayableArea={0,0,50,50} -- stale asynchronous value
          ScenarioInfo.MapData={PlayableRect={0,0,5,5}}
          function GetUnitsInRect() return nil end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==0)
          -- Expansion is visible immediately, even before PlayableArea updates.
          ScenarioInfo.MapData.PlayableRect={-100,-100,100,100}
          root.rally={48,0,48}; g.rally={48,0,48}; g.nativeRally={48,0,48}
          now=60; rt:Tick(); assert(g.sent==1)
          local target=calls[1][3]
          assert(target[1]>=0 and target[1]<=50 and target[3]>=0 and target[3]<=50)
        """)

    def test_dispatch_remains_local_after_expansion(self):
        self.runlua("""setup(); root.pos={256.5,0,99.5}; root.rally={239.864,0,89.285}
          g.rally={239.864,0,89.285}; g.nativeRally={239.864,0,89.285}
          ScenarioInfo.PlayableArea={24,60,360,184}
          a=build(root,201); b=build(root,202); now=now+30; rt:Tick()
          local target=calls[1][3]
          assert(g.sent==1 and (target[1]-g.rally[1])^2+(target[3]-g.rally[3])^2<=30^2+0.01)
        """)

    def test_air_squad_does_not_treat_mobile_ground_as_solid_occupancy(self):
        self.runlua("""setup(); ground=make(900,false); ground.q={{commandType=25}}
          function GetUnitsInRect() return {ground} end
          a=build(root,101); b=build(root,102)
          a.air=true; a.land=false; b.air=true; b.land=false
          now=30; rt:Tick()
          assert(g.sent==1 and ground.q[1].commandType==25)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=ground) end end
        """)

    def test_air_squad_still_avoids_structures_and_other_aircraft(self):
        self.runlua("""setup(); blocker=make(900,true)
          function GetUnitsInRect() return {blocker} end
          a=build(root,101); b=build(root,102)
          a.air=true; a.land=false; b.air=true; b.land=false
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0)
          blocker.factory=false; blocker.structure=false; blocker.mobile=true; blocker.air=true
          now=60; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0)
        """)

    def test_staged_unit_timed_out_is_released_without_further_orders(self):
        self.prepare()
        self.runlua("""now=700; rt:Tick()
          assert(g.released==2 and table.getn(g.units)==0)
          assert(table.getn(calls)==1 and table.getn(a.q)==1)
        """)

    def test_staging_timeout_releases_exact_member_and_unlatches_deficit(self):
        self.prepare()
        self.runlua("""g.production={enabled=true,issued={},active={},status='ready'}
          now=700; rt:Tick()
          assert(g.released==2 and g.production.blocked~='candidate_timeout')
          assert(table.getn(calls)==1)
        """)

    def test_stopped_away_from_stage_releases_exact_member_and_unlatches(self):
        self.prepare()
        self.runlua("""g.production={enabled=true,issued={},active={},status='ready'}
          a.q={}; now=70; rt:Tick()
          assert(g.released==1 and g.production.blocked~='candidate_released')
          assert(table.getn(calls)==1)
        """)

    def test_stage_queue_identity_change_is_player_override(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          oldIssue=IssueFormMove
          function IssueFormMove(units,p,f,a)
            oldIssue(units,p,f,a); for _,u in ipairs(units) do u.q[1].ID=44 end
          end
          a=build(root,101); now=30; rt:Tick(); now=60; rt:Tick()
          assert(g.units[1].stage)
          a.q[1].ID=45; now=70; rt:Tick()
          assert(g.released==1 and a.q[1].ID==45 and table.getn(calls)==1)
        """)

    def test_four_competing_groups_get_round_robin_staging_without_starvation(self):
        self.runlua("""setup()
          rt:SavePlans(g,{{items={{blueprint='tank',count=100}},repeats=1}},true)
          groups={g}; factories={root}; roots={}
          for id=2,4 do
            local f=make(10+id,true); f.pos={20+id*25,0,20}; f.rally={150+id*80,0,150}
            template(f); assert(rt:Configure(1,f))
            local grp=rt.current[1]; grp.route={{action='patrol',position={400,0,400}}}
            rt:SavePlans(grp,{{items={{blueprint='tank',count=100}},repeats=1}},true)
            table.insert(groups,grp); table.insert(factories,f)
          end
          local reads=0
          function GetUnitsInRect() reads=reads+1; return nil end
          for i,f in ipairs(factories) do
            local u=build(f,100+i); u.pos={f.pos[1]+10,0,f.pos[3]}; roots[i]=u
          end
          for i=1,40 do
            now=i*10; local before=reads; rt:Tick()
            assert(reads-before<=25, 'at most one bounded 25-candidate scan per tick')
          end
          for i,grp in ipairs(groups) do
            assert(grp.units[1].stage, 'group '..i..' starved')
          end
        """)

    def test_unselected_nearby_engineer_is_not_in_stage_or_cleared(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=100}},repeats=1}},true)
          engineer=make(909,false); engineer.bp='engineer'; engineer.pos={27,0,20}
          engineer.q={{commandType=25,x=20,z=20}}
          a=build(root,101); now=30; rt:Tick(); now=60; rt:Tick()
          for _,u in ipairs(calls[1][2]) do assert(u~=engineer) end
          for _,u in ipairs(cleared) do assert(u~=engineer) end
          assert(engineer.q[1].commandType==25)
        """)

    def test_one_hundred_light_units_can_dispatch_when_area_is_clear(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=100}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          for i=1,100 do build(root,1000+i) end
          for i=1,20 do now=20+i*10; rt:Tick(); if g.sent>0 then break end end
          assert(g.sent==1 and not g.fault)
          assert(calls[1][1]=='move' and table.getn(calls[1][2])==100)
        """)

if __name__=='__main__': unittest.main()
