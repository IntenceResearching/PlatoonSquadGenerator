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
          c=build(root,103); now=110; rt:Tick()
          if g.sent==0 then
            -- v84 first moves the final arrival; it must not dispatch until
            -- that actual command has reached its target in this mock.
            assert(c.moveTo and c.moveTo[1]==50 and c.moveTo[3]==50)
            assert(table.getn(calls)==2 and table.getn(calls[2][2])==1 and calls[2][2][1]==c)
            now=111; rt:Tick(); assert(g.sent==0 and table.getn(calls)==2)
            drive(c); now=114; rt:Tick()
          end''')
        self.assertEqual(self.ev('g.sent'),1)
        self.assertEqual(self.ev('table.getn(dispatchCalls()[2][2])'),3)
        self.assertTrue(self.ev('dispatchCalls()[2][2][1]==a and dispatchCalls()[2][2][2]==b and dispatchCalls()[2][2][3]==c'))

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
          obstacle=make(900,true); reads=0
          if Runtime.SelectRallyPoint then function obstacle:GetBlueprint() error('size unavailable') end end
          function GetUnitsInRect() reads=reads+1; return {obstacle} end
          a=build(root,101); now=30; rt:Tick(); now=60; rt:Tick()''')
        self.assertEqual(self.ev('table.getn(calls)'),0)
        self.assertLessEqual(self.ev('reads'),8)
        self.assertGreater(self.ev('reads'),0)
        self.assertEqual(self.ev('g.units[1].phase'), 'exit' if self.ev('Runtime.SelectRallyPoint~=nil') else 'held')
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
          assert(first.units[1].stage)
          if second.units[1].stage then
            -- v82 assigns different staging slots.
            assert(first.units[1].stage.target[1]~=second.units[1].stage.target[1]
               or first.units[1].stage.target[3]~=second.units[1].stage.target[3])
          else
            -- v84 reserves the exact rally while the first approach is active.
            assert(a.moveTo and not b.moveTo and table.getn(calls)==1)
            assert(a.moveTo[1]==50 and a.moveTo[3]==50 and not first.fault and not second.fault)
            drive(a); now=90; rt:Tick(); other:Tick()
            assert(b.moveTo and b.moveTo[1]==50 and b.moveTo[3]==50)
            assert(table.getn(calls)==2 and calls[2][2][1]==b)
          end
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
          function a:CanPathTo(p) table.insert(tried,{p[1],p[3]}); return p[1]>50 end
          function b:CanPathTo(p) return p[1]>50 end
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and table.getn(tried)==1)
          now=60; rt:Tick(); assert(table.getn(tried)>=2)
          if g.sent==0 then
            -- v84 checks only the exact rally, not alternative staging points.
            assert(table.getn(calls)==0 and tried[1][1]==50 and tried[2][1]==50 and not g.fault)
            function a:CanPathTo(p) table.insert(tried,{p[1],p[3]}); return true end
            function b:CanPathTo(p) return true end
            now=90; rt:Tick()
            assert(g.sent==0 and table.getn(calls)==1 and a.moveTo and b.moveTo)
            assert(a.moveTo[1]==50 and a.moveTo[3]==50)
            drive(a); drive(b); now=94; rt:Tick(); assert(g.sent==1 and not g.fault)
          else
            assert(calls[1][3][1]>50)
          end
        """)

    def test_unknown_or_errored_path_never_issues_orders(self):
        self.runlua("""setup(); function GetUnitsInRect() return nil end
          a=build(root,101); b=build(root,102)
          function a:CanPathTo(p) return nil end
          now=30; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
          function a:CanPathTo(p) error('native path unavailable') end
          now=60; rt:Tick(); assert(g.sent==0 and table.getn(calls)==0 and not g.fault)
          function a:CanPathTo(p) return true end
          now=90; rt:Tick()
          if g.sent==0 then
            assert(table.getn(calls)==1 and a.moveTo and b.moveTo and not g.fault)
            drive(a); drive(b); now=94; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
        """)

    def test_all_units_checked_with_bounded_work_over_multiple_ticks(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          pathCalls=0; agents={}; checked={}; perTick={}; approachCount=0
          for i=1,20 do
            local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p)
              pathCalls=pathCalls+1; perTick[now]=(perTick[now] or 0)+1
              checked[self]=(checked[self] or 0)+1; return true
            end
          end
          local originalMove=IssueFormMove
          function IssueFormMove(units,p,f,a)
            for _,u in ipairs(units) do assert(checked[u] and checked[u]>0) end
            approachCount=approachCount+1
            return originalMove(units,p,f,a)
          end
          now=30; rt:Tick(); assert(g.sent==0 and pathCalls==8)
          now=40; rt:Tick(); assert(g.sent==0 and pathCalls==16)
          now=50; rt:Tick(); assert(pathCalls==20 and approachCount>0)
          for _,u in ipairs(agents) do assert(checked[u]==1) end
          for _,n in pairs(perTick) do assert(n>0 and n<=8) end
          -- v84 sends checked batches toward rally, then waits for observed
          -- arrival; v82 dispatches directly after completing all probes.
          if g.sent==0 then
            for _,u in ipairs(agents) do assert(u.moveTo); drive(u) end
            now=60; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)
        """)

    def test_changed_member_invalidates_partial_path_checks(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=12}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          pathCalls=0; agents={}; checks={}; checkedAt={}; issued={}
          for i=1,12 do local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p)
              pathCalls=pathCalls+1; checks[self]=(checks[self] or 0)+1
              checkedAt[self]={self.pos[1],self.pos[3]}; return true
            end
          end
          local originalMove=IssueFormMove
          function IssueFormMove(units,p,f,a)
            for _,u in ipairs(units) do assert(checks[u]); issued[u]=(issued[u] or 0)+1 end
            return originalMove(units,p,f,a)
          end
          now=30; rt:Tick(); assert(g.sent==0 and pathCalls==8)
          agents[1].pos={34,0,20} -- moved beyond the probe tolerance
          if table.getn(calls)==0 then
            -- v82 keeps a partially checked 12-unit dispatch certificate.
            now=40; rt:Tick(); assert(g.sent==1 and pathCalls==13)
            assert(checks[agents[1]]==2 and checkedAt[agents[1]][1]==34)
          else
            -- v84 has already commanded the first checked batch. Its members
            -- are not re-commanded; an unchecked member is probed where it is.
            assert(table.getn(calls)==1 and issued[agents[1]]==1)
            agents[9].pos={34,0,20}
            now=40; rt:Tick(); assert(g.sent==0 and pathCalls==12)
            assert(checks[agents[1]]==1 and issued[agents[1]]==1)
            assert(checks[agents[9]]==1 and checkedAt[agents[9]][1]==34)
            for _,u in ipairs(agents) do assert(checks[u] and issued[u]==1 and u.moveTo); drive(u) end
            now=50; rt:Tick(); assert(g.sent==1 and not g.fault)
          end
        """)

    def test_twenty_units_progress_when_one_checked_unit_is_pushed_aside(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          agents={}; pathCalls=0
          for i=1,20 do local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p) pathCalls=pathCalls+1; return true end end
          now=30; rt:Tick(); assert(g.sent==0 and pathCalls==8)
          agents[1].pos={34,0,20}; now=40; rt:Tick(); assert(g.sent==0 and pathCalls==16)
          now=50; rt:Tick()
          if g.sent==0 then
            -- v84 already issued the first batch before the push. It must not
            -- repeat that command; the mock then completes all issued moves.
            assert(pathCalls==20 and table.getn(calls)==3)
            local seen={}; for _,call in ipairs(calls) do
              assert(call[1]=='move' and table.getn(call[2])<=8)
              for _,u in ipairs(call[2]) do seen[u]=(seen[u] or 0)+1 end
            end
            for _,u in ipairs(agents) do assert(u.moveTo and seen[u]==1); drive(u) end
            now=60; rt:Tick(); assert(g.sent==1 and pathCalls==20 and not g.fault)
          else
            assert(pathCalls==21) -- v82 rechecks the pending certificate
          end
        """)

    def test_native_path_probe_cannot_mutate_saved_or_issued_destination(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          function GetUnitsInRect() return nil end
          agents={}; checks=0
          for i=1,20 do local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p) checks=checks+1; p[1]=999; p[3]=999; return true end
          end
          for i=1,5 do now=20+i*10; rt:Tick(); if g.sent>0 then break end end
          assert(checks==20 and g.rally[1]==50 and g.rally[3]==50)
          if g.sent==0 then
            for _,u in ipairs(agents) do assert(u.moveTo and u.moveTo[1]==50 and u.moveTo[3]==50); drive(u) end
            now=80; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and calls[1][3][1]<100 and calls[1][3][3]<100)
          for _,c in ipairs(calls) do assert(c[3][1]~=999 and c[3][3]~=999) end
        """)

    def test_full_squad_waits_if_destination_occupied(self):
        self.runlua("""setup(); blocker=make(900,true); blocker.pos={50,0,50}; blocker.q={{commandType=25}}; count=0
          local originalQueue=blocker.q
          function GetUnitsInRect() count=count+1; return {blocker} end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          -- Both versions still wait for a structure; mobile units alone no
          -- longer block v84. v82 searches alternatives, v84 queries once.
          assert(g.sent==0 and table.getn(g.units)==2 and count>0 and count<=25)
          if Runtime.SelectRallyPoint then
            assert(a.moveTo and b.moveTo and (a.moveTo[1]~=50 or a.moveTo[3]~=50))
            assert(blocker.q==originalQueue and blocker.q[1].commandType==25)
            drive(a); drive(b); now=34; rt:Tick()
            assert(g.sent==1 and not g.fault)
            for _,u in ipairs(cleared) do assert(u~=blocker) end
            return
          end
          assert(table.getn(calls)==0 and blocker.q==originalQueue and blocker.q[1].commandType==25)
          function GetUnitsInRect() return nil end
          now=60; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and b.moveTo and table.getn(calls)==1)
            drive(a); drive(b); now=64; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and blocker.q==originalQueue and blocker.q[1].commandType==25)
          for _,u in ipairs(cleared) do assert(u~=blocker) end
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=blocker) end end
        """)

    def test_dispatch_finds_clear_intermediate_point_near_rally(self):
        self.runlua("""setup(); blocker=make(900,false); blocker.bp='engineer'
          blocker.q={{commandType=25}}; originalQueue=blocker.q; queries=0; clearedByPlayer=false
          function GetUnitsInRect(x1,z1,x2,z2)
            queries=queries+1
            local x=(x1+x2)/2; local z=(z1+z2)/2
            -- The old search can find this free candidate; the direct-rally
            -- model must instead wait for the actual rally to be clear.
            if clearedByPlayer or (x>50 and x<56 and math.abs(z-50)<0.01) then return nil end
            return {blocker}
          end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          if g.sent==1 then
            assert(queries==2)
            local target=calls[1][3]
            assert(target[1]>50 and target[1]<56 and math.abs(target[3]-50)<0.01)
            assert((target[1]-50)^2+(target[3]-50)^2<=30^2)
          else
            -- Current v84 permits mobile neighbours but does not divert to a
            -- side point or issue them commands.
            assert(g.sent==0 and queries>0 and table.getn(calls)==1 and not g.fault)
            assert(a.moveTo and b.moveTo and a.moveTo[1]==50 and a.moveTo[3]==50)
            drive(a); drive(b); now=34; rt:Tick()
            assert(g.sent==1 and not g.fault)
          end
          assert(blocker.q==originalQueue and blocker.q[1].commandType==25)
          for _,u in ipairs(cleared) do assert(u~=blocker) end
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=blocker) end end
        """)

    def test_stage_targets_producer_neighborhood_even_with_distant_root_rally(self):
        self.runlua("""setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true)
          root.rally={450,0,450}; g.rally={450,0,450}; g.nativeRally={450,0,450}
          helper=make(30,true); helper.pos={100,0,100}; helper.guard=root
          assert(rt:Install(g,helper)); g.stageCursor=1
          function GetUnitsInRect() return nil end
          a=build(helper,101); a.pos={110,0,100}; now=30; rt:Tick(); now=60; rt:Tick(); now=90; rt:Tick()
          assert(a.moveTo and table.getn(calls)==1 and calls[1][2][1]==a and g.sent==0)
          if a.moveTo[1]==450 and a.moveTo[3]==450 then
            -- v84 assembles directly at the player's rally, even from a
            -- remote helper; do not silently replace it with a local slot.
            drive(a); now=94; rt:Tick()
            assert(g.sent==0 and g.units[1].staged and table.getn(calls)==1 and not g.fault)
          else
            assert((a.moveTo[1]-100)^2+(a.moveTo[3]-100)^2<=30^2+0.01)
            assert((a.moveTo[1]-450)^2+(a.moveTo[3]-450)^2>100^2)
          end
        """)

    def test_dispatch_stays_near_rally_at_initial_and_expanded_boundaries(self):
        self.runlua("""setup(); root.pos={267.5,0,75.5}; root.rally={273.896,0,66.754}
          g.rally={273.896,0,66.754}; g.nativeRally={273.896,0,66.754}
          ScenarioInfo.PlayableArea={220,60,304,116}
          function GetUnitsInRect() return nil end
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(table.getn(calls)>0 and calls[1][3])
          local target=calls[1][3]
          assert((target[1]-g.rally[1])^2+(target[3]-g.rally[3])^2<=30^2+0.01)
          assert(target[1]>=220 and target[1]<=304 and target[3]>=60 and target[3]<=116)
          if g.sent==0 then
            assert(a.moveTo and b.moveTo and a.moveTo[1]==g.rally[1] and a.moveTo[3]==g.rally[3])
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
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
          now=60; rt:Tick()
          if g.sent==0 and table.getn(calls)==0 then
            -- v84 screens the formation radius at the exact rally, without
            -- searching alternate points; 48,48 is too close to the edge.
            assert(not g.fault and not a.moveTo and not b.moveTo)
            root.rally={40,0,40}; g.rally={40,0,40}; g.nativeRally={40,0,40}
            now=90; rt:Tick(); assert(a.moveTo and b.moveTo and g.sent==0)
            drive(a); drive(b); now=94; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
          local target=calls[1][3]
          assert(target[1]>=0 and target[1]<=50 and target[3]>=0 and target[3]<=50)
        """)

    def test_dispatch_remains_local_after_expansion(self):
        self.runlua("""setup(); root.pos={256.5,0,99.5}; root.rally={239.864,0,89.285}
          g.rally={239.864,0,89.285}; g.nativeRally={239.864,0,89.285}
          ScenarioInfo.PlayableArea={24,60,360,184}
          a=build(root,201); b=build(root,202); now=now+30; rt:Tick()
          if g.sent==0 then
            -- v84 first approaches the rally, then dispatches after arrival.
            assert(a.moveTo and b.moveTo and table.getn(calls)>0 and not g.fault)
            drive(a); drive(b); now=now+4; rt:Tick()
          end
          local target=calls[1][3]
          assert(g.sent==1 and not g.fault and (target[1]-g.rally[1])^2+(target[3]-g.rally[3])^2<=30^2+0.01)
          assert(target[1]>=24 and target[1]<=360 and target[3]>=60 and target[3]<=184)
        """)

    def test_air_squad_does_not_treat_mobile_ground_as_solid_occupancy(self):
        self.runlua("""setup(); ground=make(900,false); ground.q={{commandType=25}}; reads=0
          local originalQueue=ground.q
          function GetUnitsInRect() reads=reads+1; return {ground} end
          a=build(root,101); b=build(root,102)
          a.air=true; a.land=false; b.air=true; b.land=false
          now=30; rt:Tick()
          -- v84 first commands an approach and dispatches only after observed
          -- arrival. v82 can dispatch immediately. Simulate arrival only when
          -- an actual approach target was issued; never fabricate an order.
          if g.sent==0 and a.moveTo and b.moveTo then
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(reads>0 and g.sent==1 and not g.fault)
          assert(ground.q==originalQueue and ground.q[1].commandType==25)
          for _,u in ipairs(cleared) do assert(u~=ground) end
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=ground) end end
        """)

    def test_air_squad_still_avoids_structures_and_other_aircraft(self):
        self.runlua("""setup(); blocker=make(900,true); blocker.pos={50,0,50}
          function GetUnitsInRect() return {blocker} end
          a=build(root,101); b=build(root,102)
          a.air=true; a.land=false; b.air=true; b.land=false
          now=30; rt:Tick()
          if Runtime.SelectRallyPoint then
            assert(g.sent==0 and a.moveTo and b.moveTo and (a.moveTo[1]~=50 or a.moveTo[3]~=50))
            drive(a); drive(b); now=34; rt:Tick(); assert(g.sent==1 and not g.fault)
            for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=blocker) end end
            return
          end
          assert(g.sent==0 and table.getn(calls)==0)
          blocker.factory=false; blocker.structure=false; blocker.mobile=true; blocker.air=true
          now=60; rt:Tick()
          if a.moveTo and b.moveTo then
            assert(g.sent==0 and table.getn(calls)==1)
            for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=blocker) end end
            drive(a); drive(b); now=64; rt:Tick(); assert(g.sent==1 and not g.fault)
          else
            -- v82 keeps waiting for another aircraft.
            assert(g.sent==0 and table.getn(calls)==0)
          end
        """)

    def test_staged_unit_timed_out_is_released_without_further_orders(self):
        self.prepare()
        self.runlua("""now=700; rt:Tick()
          assert(g.released==2 and table.getn(g.units)==0)
          assert(table.getn(calls)==1 and table.getn(a.q)==1)
        """)

    def test_staging_timeout_blocks_automatic_replacement(self):
        self.prepare()
        self.runlua("""g.production={enabled=true,issued={},active={},status='ready'}
          now=700; rt:Tick()
          assert(g.released==2 and g.production.blocked=='candidate_timeout')
          assert(table.getn(calls)==1)
        """)

    def test_stopped_away_from_stage_blocks_automatic_replacement(self):
        self.prepare()
        self.runlua("""g.production={enabled=true,issued={},active={},status='ready'}
          a.q={}; now=70; rt:Tick()
          assert(g.released==1 and g.production.blocked=='candidate_released')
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
            assert(reads-before<=8, 'at most one staging scan per tick')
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
          agents={}; checked={}; perTick={}
          for i=1,100 do local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p) checked[self]=(checked[self] or 0)+1; perTick[now]=(perTick[now] or 0)+1; return true end
          end
          local originalMove=IssueFormMove
          function IssueFormMove(units,p,f,angle)
            for _,u in ipairs(units) do assert(checked[u] and checked[u]>0) end
            return originalMove(units,p,f,angle)
          end
          for i=1,20 do now=20+i*10; rt:Tick(); if g.sent>0 then break end end
          if g.sent==0 then
            assert(table.getn(calls)==13)
            local seen={}; for _,call in ipairs(calls) do
              assert(call[1]=='move' and table.getn(call[2])<=8 and call[3][1]==50 and call[3][3]==50)
              for _,u in ipairs(call[2]) do seen[u]=(seen[u] or 0)+1 end
            end
            for _,u in ipairs(agents) do assert(checked[u]==1 and u.moveTo and seen[u]==1); drive(u) end
            for _,n in pairs(perTick) do assert(n<=8) end
            now=240; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)
          local n=table.getn(calls); local move=calls[n-1]; local patrol=calls[n]
          assert(move[1]=='move' and patrol[1]=='patrol' and table.getn(move[2])==100 and table.getn(patrol[2])==100)
          for i,u in ipairs(agents) do assert(move[2][i]==u and patrol[2][i]==u) end
        """)

if __name__=='__main__': unittest.main()
