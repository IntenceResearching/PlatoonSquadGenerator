"""Run existing Guard, upgrade and production mock invariants against v84.

The mock cannot verify engine event ordering, native queue ownership or multiplayer.
"""
from pathlib import Path
import test_manager_guards as guard_tests
import test_manager_production as production_tests
import test_playtest_runtime as fixture


def setup_v84(self):
    fixture.PlaytestRuntimeTests.setUp(self)
    source = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'
    self.lua.globals().Runtime = self.lua.execute(source.read_text(encoding='utf-8'))
    self.lua.execute("rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]")


class V84GuardLifecycleTests(guard_tests.ManagerGuardTests):
    setUp = setup_v84


class V84ProductionLifecycleTests(production_tests.ManagerProductionTests):
    def test_ambiguous_two_remaining_builds_are_not_automatically_reordered(self):
        # v82's inherited test treats same-blueprint starts as proof that a nil
        # native issue completed, and expects another automatic order. That is
        # not established: v84 preserves the uncertain issue even after those
        # starts. The original v82 test remains unchanged in its own module.
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(g.production.blocked=='unknown_result' and g.production.issued.tank==2)
          a=build(root,101); b=build(root,102)
          assert(g.production.issued.tank==0 and table.getn(g.units)==2)
          for t=10,2000,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
        ''')

    setUp = setup_v84

    def test_disable_during_observed_root_upgrade_quarantines_possible_successor(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(g.production.blocked=='unknown_result' and table.getn(orders)==1)
          old=root; successor=make(44,true); successor.PSGNativeRepeat=false
          old:Event('start',successor); assert(rt.bindings[old].upgradePending==successor)
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          old:Event('built',successor); old.Dead=true; old:Event('OnKilled')
          template(successor); assert(rt:Configure(1,successor).key=='m05')
          root=successor; g=rt.current[1]; root.q={}
          function root:GetNumBuildOrders() return table.getn(self.q) end
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          for i=1,50 do now=now+10; rt:Tick() end; assert(table.getn(orders)==1)
          assert(request('production_enable',{nativeRepeat=false,resolveLock=true}).key=='production_started')
          assert(not rt.possibleUpgradeLocks[successor])
        ''')

    def test_disable_after_upgrade_completion_before_transfer_quarantines_successor(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); old=root; successor=make(44,true); successor.PSGNativeRepeat=false
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          assert(g.pendingFactoryUpgrades and table.getn(g.pendingFactoryUpgrades)==1)
          rt:Action(1,'disable',{},nil,{groupId=g.id}); old.Dead=true; old:Event('OnKilled')
          template(successor); rt:Configure(1,successor); root=successor; g=rt.current[1]; root.q={}
          function root:GetNumBuildOrders() return table.getn(self.q) end
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(table.getn(orders)==1)
        ''')

    def test_upgrade_quarantine_resolution_is_not_lost_on_failed_preflight(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); old=root; successor=make(44,true); successor.PSGNativeRepeat=false
          old:Event('start',successor); rt:Action(1,'disable',{},nil,{groupId=g.id})
          old.Dead=true; old:Event('OnKilled'); template(successor); rt:Configure(1,successor)
          root=successor; g=rt.current[1]; root.q={{commandType=7,blueprintId='tank'}}
          function root:GetNumBuildOrders() return table.getn(self.q) end
          assert(request('production_enable',{nativeRepeat=false,resolveLock=true}).key=='production_queue_busy')
          assert(rt.possibleUpgradeLocks[successor])
          root.q={}; assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(table.getn(orders)==1)
        ''')

    def test_quarantine_never_overwrites_successors_existing_ledger(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); old=root; successor=make(44,true)
          otherLock={blocked='unknown_result',issued={scout=1},active={}}
          rt.productionLocks[successor]=otherLock
          old:Event('start',successor); rt:Action(1,'disable',{},nil,{groupId=g.id})
          assert(rt.possibleUpgradeLocks[successor] and rt.productionLocks[successor]==otherLock)
          assert(rt.productionLocks[old]==g.production and table.getn(orders)==1)
        ''')

    def test_disable_after_resolved_ledger_does_not_quarantine_successor(self):
        self.prepare()
        self.runlua('''
          old=root; successor=make(44,true)
          rt.productionLocks[old]={issued={},active={},waiting={done=true}}
          old:Event('start',successor); rt:Action(1,'disable',{},nil,{groupId=g.id})
          assert(not rt.possibleUpgradeLocks[successor])
        ''')

    def test_failed_native_handle_check_preserves_upgrade_quarantine(self):
        self.prepare()
        self.runlua('''
          old=root; successor=make(44,true)
          rt.productionLocks[old]={issued={},active={},waiting={}}
          function IsCommandDone() error('engine unavailable') end
          old:Event('start',successor)
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          assert(rt.possibleUpgradeLocks[successor] and not g.fault)
        ''')

    def test_successor_quarantine_survives_lua_garbage_collection(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); old=root; successor=make(44,true)
          local weak=setmetatable({successor},{__mode='v'})
          old:Event('start',successor); rt:Action(1,'disable',{},nil,{groupId=g.id})
          successor=nil; collectgarbage('collect'); collectgarbage('collect')
          assert(weak[1] and rt.possibleUpgradeLocks[weak[1]])
        ''')

    def test_known_dead_member_refills_only_deficit_while_other_member_is_approaching(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); assert(table.getn(orders)==1 and orders[1].count==2)
          a=build(root,101); b=build(root,102); handles[1].done=true
          now=30; rt:Tick(); assert(a.moveTo and b.moveTo and table.getn(calls)==1)
          a.Dead=true; now=40; rt:Tick()
          assert(table.getn(orders)==2 and orders[2].bp=='tank' and orders[2].count==1)
          assert(table.getn(calls)==1 and b.moveTo and not g.fault)
          for t=50,300,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==2 and table.getn(calls)==1)
        ''')

    def test_failed_handle_observation_waits_and_recovers_without_duplicate_order(self):
        for result in ("error('native read failure')", 'return nil', "return 'bad'"):
            with self.subTest(result=result):
                self.setUp(); self.prepare()
                self.runlua("rt:Tick(); assert(table.getn(orders)==1 and g.production.waiting)")
                self.runlua("function IsCommandDone(handle) " + result + " end")
                self.runlua('''for t=10,200,10 do now=t; rt:Tick() end
                  assert(not g.fault and g.production.status=='waiting_handle_unknown')
                  assert(g.production.waiting and g.production.issued.tank==2 and table.getn(orders)==1)
                  local count=0; for _,s in ipairs(logs) do
                    if string.find(s,'event=production_wait',1,true) and string.find(s,'handle_observation_unknown',1,true) then count=count+1 end
                  end; assert(count==2)
                  function IsCommandDone(handle) return handle.done end
                  a=build(root,101); b=build(root,102); handles[1].done=true
                  now=210; rt:Tick()
                  assert(not g.fault and table.getn(orders)==2 and orders[2].bp=='scout')
                ''')

    def test_player_released_member_is_refilled_when_all_requests_are_accounted_for(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); a=build(root,101); b=build(root,102); handles[1].done=true
          now=30; rt:Tick(); assert(a.moveTo and b.moveTo and table.getn(orders)==1)
          a.q={{commandType=10,x=333,z=333}}; now=40; rt:Tick()
          assert(a.q[1].commandType==10 and a.q[1].x==333 and g.released==1)
          assert(table.getn(orders)==2 and orders[2].bp=='tank' and orders[2].count==1)
          for t=50,300,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==2 and a.q[1].x==333 and not g.fault)
        ''')

    def test_release_does_not_duplicate_still_unaccounted_request(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); a=build(root,101); handles[1].done=true
          now=30; rt:Tick(); assert(a.moveTo and g.production.issued.tank==1)
          a.q={{commandType=10,x=333,z=333}}; now=40; rt:Tick()
          assert(g.released==1 and table.getn(orders)==1 and g.production.issued.tank==1)
          b=build(root,102); now=50; rt:Tick()
          assert(table.getn(orders)==2 and orders[2].count==1 and orders[2].bp=='tank')
          assert(a.q[1].x==333 and not g.fault)
        ''')

    def test_player_release_does_not_overwrite_unknown_native_result(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(g.production.blocked=='unknown_result')
          a=build(root,101); now=30; rt:Tick(); assert(a.moveTo)
          a.q={{commandType=10,x=333,z=333}}; now=40; rt:Tick()
          assert(g.production.blocked=='unknown_result' and table.getn(orders)==1 and a.q[1].x==333)
        ''')

    def test_released_member_with_missing_native_start_becomes_unknown_not_duplicate(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); a=build(root,101); handles[1].done=true
          now=30; rt:Tick(); assert(a.moveTo and g.production.issued.tank==1)
          a.q={{commandType=10,x=333,z=333}}; now=40; rt:Tick()
          assert(g.production.issued.tank==1 and table.getn(orders)==1)
          for t=50,700,10 do now=t; rt:Tick() end
          assert(g.production.blocked=='unknown_result' and table.getn(orders)==1)
          assert(a.q[1].x==333 and not g.fault)
        ''')

    def test_released_member_recovers_after_other_active_build_dies(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); a=build(root,101); b=make(102,false); root:Event('start',b)
          assert(g.production.active[b]=='tank' and g.production.issued.tank==0)
          handles[1].done=true; now=30; rt:Tick(); assert(a.moveTo)
          b.Dead=true; a.q={{commandType=10,x=333,z=333}}; now=40; rt:Tick()
          assert(not g.production.active[b] and g.production.lost==1)
          assert(table.getn(orders)==2 and orders[2].bp=='tank' and orders[2].count==2)
          assert(a.q[1].x==333 and not g.fault)
        ''')

    def test_handle_observation_unknown_status_is_localized(self):
        source = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/localization.lua'
        localization = self.lua.execute(source.read_text(encoding='utf-8'))
        for lang in ('ru', 'en'):
            self.assertTrue(localization[lang]['prod_waiting_handle_unknown'])
            self.assertTrue(localization[lang]['prod_candidate_foreign_release'])

    def test_ambiguous_stop_does_not_auto_reorder_as_confirmed_foreign_command(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); a=build(root,101); b=build(root,102); handles[1].done=true
          now=30; rt:Tick(); assert(a.moveTo and b.moveTo and table.getn(orders)==1)
          a.q={}; now=40; rt:Tick()
          assert(g.released==1 and g.production.blocked=='candidate_released')
          for t=50,300,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==1 and not g.fault)
        ''')

    def test_root_upgrade_preserves_conflicting_successor_ledger_and_quarantines(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); assert(table.getn(orders)==1)
          old=root; local oldLock=rt.productionLocks[old]; assert(oldLock)
          successor=make(44,true); successor.PSGNativeRepeat=false
          local otherLock={issued={scout=1},active={},blocked='unknown_result'}
          rt.productionLocks[successor]=otherLock
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          old.Dead=true; old:Event('OnKilled'); now=10; rt:Tick()
          assert(g.fault=='upgrade_ledger_conflict')
          assert(rt.productionLocks[old]==oldLock and rt.productionLocks[successor]==otherLock)
          assert(rt.possibleUpgradeLocks[successor] and table.getn(orders)==1)
          assert(rt:Action(2,'disable',{},nil,{groupId=g.id}).key=='group_unavailable')
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          assert(not g.enabled and table.getn(rt.groups)==0)
          template(successor); assert(rt:Configure(1,successor).key=='m05')
          root=successor; g=rt.current[1]; root.q={}
          function root:GetNumBuildOrders() return table.getn(self.q) end
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          for t=20,200,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==1 and rt.productionLocks[successor]==otherLock)
        ''')

    def test_root_upgrade_cannot_adopt_independent_ledger_when_old_has_none(self):
        self.prepare()
        self.runlua('''
          old=root; assert(not rt.productionLocks[old]); successor=make(44,true)
          local otherLock={issued={scout=1},active={}}
          rt.productionLocks[successor]=otherLock
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          old.Dead=true; old:Event('OnKilled'); now=10; rt:Tick()
          assert(g.fault=='upgrade_ledger_conflict' and rt.possibleUpgradeLocks[successor])
          assert(rt.productionLocks[successor]==otherLock and not rt.productionLocks[old])
          assert(table.getn(orders)==0)
        ''')

    def test_root_upgrade_accepts_the_same_ledger_without_a_false_conflict(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); old=root; local lock=rt.productionLocks[old]; assert(lock)
          successor=make(44,true); rt.productionLocks[successor]=lock
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          old.Dead=true; old:Event('OnKilled'); now=10; rt:Tick()
          assert(g.root==successor and not g.fault and rt.productionLocks[successor]==lock)
          assert(not rt.productionLocks[old] and not rt.possibleUpgradeLocks[successor])
          assert(table.getn(orders)==1)
        ''')

    def test_upgrade_quarantine_stops_already_enabled_production(self):
        self.prepare()
        self.runlua('''
          assert(g.production.enabled and table.getn(orders)==0)
          rt.possibleUpgradeLocks[root]=true
          for t=0,200,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==0 and g.production.status=='upgrade_quarantine')
          assert(rt:Snapshot(1).production.status=='upgrade_quarantine')
          assert(g.production.enabled and not g.fault)
          request('production_disable')
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(table.getn(orders)==0 and rt.possibleUpgradeLocks[root])
          assert(request('production_enable',{nativeRepeat=false,resolveLock=true}).key=='production_started')
          now=210; rt:Tick()
          assert(table.getn(orders)==1 and not rt.possibleUpgradeLocks[root])
        ''')

    def test_already_bound_upgrade_successor_is_quarantined_before_transfer(self):
        self.prepare()
        self.runlua('''
          old=root; first=g; successor=make(44,true); successor.PSGNativeRepeat=false
          successor.paused=false; template(successor); assert(rt:Configure(1,successor).key=='m05')
          second=rt.current[1]; successor.q={}
          function successor:GetNumBuildOrders() return table.getn(self.q) end
          rt:SavePlans(second,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          assert(rt:Action(1,'production_enable',{},nil,{groupId=second.id,expectedRevision=second.revision,nativeRepeat=false}).key=='production_started')
          assert(not rt.productionLocks[successor])
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          old.Dead=true; old:Event('OnKilled'); now=10; rt:Tick()
          assert(first.fault=='upgrade_successor_bound' and rt.possibleUpgradeLocks[successor])
          assert(first.root==old and rt.bindings[successor].group==second)
          for t=20,200,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==0 and second.production.status=='upgrade_quarantine')
        ''')

    def test_quarantined_guard_blocks_enabled_and_restarted_production(self):
        self.prepare()
        self.runlua('''
          helper=make(44,true); helper.guard=root; helper.q={}
          function helper:GetNumBuildOrders() return table.getn(self.q) end
          assert(rt:Install(g,helper)); rt.possibleUpgradeLocks[helper]=true
          for t=0,100,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==0 and rt:Snapshot(1).production.status=='upgrade_quarantine')
          request('production_disable')
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(rt.possibleUpgradeLocks[helper] and table.getn(orders)==0)
          assert(request('production_enable',{nativeRepeat=false,resolveLock=true}).key=='production_started')
          assert(not rt.possibleUpgradeLocks[helper]); now=110; rt:Tick()
          assert(table.getn(orders)==1)
        ''')

    def test_lost_root_group_remains_visible_read_only_and_removable(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); local old=root; local id=g.id; local revision=g.revision
          -- Simulate a handle throwing before the Dead flag has propagated.
          old.Dead=false
          function old:GetEntityId() error('destroyed') end
          function old:GetBlueprint() error('destroyed') end
          function old:GetArmy() error('destroyed') end
          function old:GetPosition() error('destroyed') end
          function old:GetCommandQueue() error('destroyed') end
          local groups=rt:Groups(1); assert(table.getn(groups)==1)
          assert(groups[1].id==id and groups[1].rootLost and groups[1].status=='fault')
          assert(groups[1].rootEntityId==10 and groups[1].rootBlueprintId=='factory')
          assert(table.getn(rt:Groups(2))==0 and table.getn(rt:Counters(1))==0)
          assert(rt:Action(2,'group_open',{},nil,{groupId=id}).key=='group_unavailable')
          assert(rt:Action(1,'group_open',{},nil,{groupId=id}).key=='opened')
          local snap=rt:Snapshot(1,id)
          assert(snap.id==id and snap.revision==revision and snap.rootLost and snap.state=='fault')
          assert(rt:Action(1,'plans_delete',{},nil,{groupId=id,expectedRevision=revision}).key=='group_unavailable')
          assert(rt:Action(1,'move',{}, {300,0,300}).key=='group_unavailable')
          assert(rt:Action(1,'power',{}).key=='group_unavailable')
          assert(rt:Action(1,'disable',{},nil,{groupId=id,expectedRevision=revision}).key=='m09')
          assert(table.getn(rt:Groups(1))==0 and rt.productionLocks[old] and table.getn(orders)==1)
          assert(rt:Snapshot(1).state=='none' and not rt.current[1])
        ''')

    def test_service_publishes_lost_group_then_removes_it_without_status_failure(self):
        from pathlib import Path
        service = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator/lua/service.lua'
        self.lua.execute(service.read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          local id=Sync.SquadAssemblyPlaytest.armies[1].snapshot.id
          local revision=Sync.SquadAssemblyPlaytest.armies[1].snapshot.revision
          root.Dead=false
          function root:GetArmy() error('destroyed') end
          function root:GetEntityId() error('destroyed') end
          function root:GetBlueprint() error('destroyed') end
          Request(Runtime,1,'group_open',{},nil,{groupId=id})
          local publication=Sync.SquadAssemblyPlaytest.armies[1]
          assert(publication.message.key=='opened' and publication.snapshot.id==id)
          assert(publication.snapshot.rootLost and publication.groups[1].rootLost)
          Request(Runtime,1,'disable',{},nil,{groupId=id,expectedRevision=revision})
          publication=Sync.SquadAssemblyPlaytest.armies[1]
          assert(publication.message.key=='m09' and publication.snapshot.state=='none')
          assert(table.getn(publication.groups)==0 and table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_repeated_lost_root_teardown_frees_active_group_slots(self):
        self.runlua('''
          -- The initial setup group is also retired; no production is started.
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          for i=1,270 do
            local f=make(1000+i,true); template(f)
            assert(rt:Configure(1,f).key=='m05')
            local lost=rt.current[1]; f.Dead=true
            local rows=rt:Groups(1); assert(table.getn(rows)==1 and rows[1].rootLost)
            assert(rt:Action(1,'group_open',{},nil,{groupId=lost.id}).key=='opened')
            assert(rt:Action(1,'disable',{},nil,{groupId=lost.id,expectedRevision=lost.revision}).key=='m09')
            assert(table.getn(rt.groups)==0 and not rt.current[1])
          end
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_parallel_build_callbacks_do_not_lose_active_commitment_to_gc(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); assert(table.getn(orders)==1 and orders[1].count==2)
          a=make(101,false); a.fraction=0.5; root:Event('start',a)
          b=make(102,false); b.fraction=0.5; root:Event('start',b)
          assert(g.production.issued.tank==0 and g.production.active[a] and g.production.active[b])
          local weak=setmetatable({a},{__mode='v'}); a=nil
          collectgarbage('collect'); collectgarbage('collect')
          assert(weak[1] and g.production.active[weak[1]]=='tank')
          b.fraction=1; root:Event('built',b); handles[1].done=true
          now=30; rt:Tick(); assert(table.getn(orders)==1 and not g.fault)
          -- An observed death, unlike GC or an empty queue, opens one deficit.
          weak[1].Dead=true; now=40; rt:Tick()
          assert(table.getn(orders)==2 and orders[2].bp=='tank' and orders[2].count==1)
        ''')

    def test_retired_production_lock_survives_gc_but_observed_death_releases_it(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); a=make(101,false); a.fraction=0.5; root:Event('start',a)
          handles[1].done=true; local lock=g.production; local weak=setmetatable({a},{__mode='v'})
          assert(lock.active[a]=='tank' and lock.issued.tank==0)
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          a=nil; collectgarbage('collect'); collectgarbage('collect')
          assert(weak[1] and lock.active[weak[1]]=='tank')
          template(root); assert(rt:Configure(1,root).key=='m05'); g=rt.current[1]; root.q={}
          function root:GetNumBuildOrders() return table.getn(self.q) end
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          weak[1].Dead=true
          assert(request('production_enable',{nativeRepeat=false}).key=='production_started')
          assert(next(lock.active)==nil and table.getn(orders)==1)
        ''')

    def test_retired_active_with_unreadable_death_stays_unresolved(self):
        self.prepare()
        self.runlua('''
          local active=setmetatable({}, {__index=function(_,key) if key=='Dead' then error('unavailable') end end})
          rt.productionLocks[root]={issued={},active={[active]='tank'}}
          request('production_disable')
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(rt.productionLocks[root].active[active]=='tank' and table.getn(orders)==0)
        ''')

    def test_overlapping_observed_builds_settle_by_unit_in_either_order(self):
        for order in ('ab', 'ba'):
            with self.subTest(order=order):
                self.setUp(); self.prepare()
                self.lua.globals().completionOrder=order
                self.runlua('''
                  rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
                  rt:Tick(); a=make(101,false); b=make(102,false)
                  a.fraction=0.5; b.fraction=0.5; root:Event('start',a); root:Event('start',b)
                  root:Event('start',a) -- delayed duplicate of the first callback
                  assert(rt.bindings[root].pending==b and g.production.issued.tank==0)
                  a.fraction=1; b.fraction=1
                  if completionOrder=='ab' then root:Event('built',a); root:Event('built',b)
                  else root:Event('built',b); root:Event('built',a) end
                  assert(not g.fault and next(g.production.active)==nil and table.getn(g.units)==2)
                  handles[1].done=true; now=30; rt:Tick()
                  assert(table.getn(orders)==1 and not g.fault)
                ''')

    def test_forwarded_duplicate_start_does_not_debit_a_second_reservation(self):
        self.prepare()
        self.runlua('''
          helper=make(44,true); helper.guard=root; assert(rt:Install(g,helper))
          rt:Tick(); a=make(101,false); a.fraction=0.5
          root:Event('start',a); helper:Event('start',a)
          assert(g.production.issued.tank==1 and g.production.active[a]=='tank')
          assert(not rt.bindings[helper].pending and not g.fault)
          a.fraction=1; helper:Event('built',a) -- forwarded, not the owning producer
          assert(g.production.active[a]=='tank' and table.getn(g.units)==0)
          root:Event('built',a)
          assert(not g.production.active[a] and table.getn(g.units)==1 and not g.fault)
        ''')

    def test_overlapping_started_unit_is_not_collected_after_squad_clear(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); a=make(101,false); b=make(102,false)
          root:Event('start',a); root:Event('start',b)
          assert(request('squads_clear').key=='squads_cleared')
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          root:Event('built',a); root:Event('built',b)
          assert(next(g.production.active)==nil and table.getn(g.units)==0 and not g.fault)
        ''')

    def test_duplicate_finished_callbacks_do_not_disrupt_a_new_pending_build(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); a=make(101,false); b=make(102,false)
          root:Event('start',a); root:Event('built',a)
          root:Event('start',b); root:Event('built',a); root:Event('start',a)
          assert(not g.fault and rt.bindings[root].pending==b)
          assert(g.production.active[b]=='tank' and g.production.issued.tank==0)
          root:Event('built',b)
          assert(not g.fault and table.getn(g.units)==2 and next(g.production.active)==nil)
        ''')

    def test_unreadable_active_owner_does_not_reopen_a_production_deficit(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); a=make(101,false); a.fraction=0.5; root:Event('start',a)
          handles[1].done=true
          function a:GetArmy() return nil end
          now=20; rt:Tick()
          assert(g.production.active[a]=='tank' and table.getn(orders)==1 and not g.fault)
          function a:GetArmy() return 1 end
          a.fraction=1; root:Event('built',a); now=30; rt:Tick()
          assert(table.getn(orders)==1 and not g.fault and table.getn(g.units)==1)
        ''')

    def test_foreign_release_waits_for_active_object_with_unreadable_owner(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); a=make(101,false); root:Event('start',a); handles[1].done=true
          g.production.blocked='candidate_foreign_release'
          function a:GetArmy() error('temporarily unavailable') end
          now=20; rt:Tick()
          assert(g.production.active[a]=='tank' and g.production.blocked=='candidate_foreign_release')
          assert(table.getn(orders)==1 and not g.fault)
          a.Dead=true; now=30; rt:Tick()
          assert(not g.production.active[a] and g.production.lost==1)
        ''')

    def test_active_object_transferred_to_another_army_counts_as_lost_with_nil_dead_flag(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); a=make(101,false); root:Event('start',a); handles[1].done=true
          assert(a.Dead==nil); a.army=2; now=20; rt:Tick()
          assert(not g.production.active[a] and g.production.lost==1 and table.getn(orders)==2)
          assert(a.army==2 and table.getn(a.q)==0 and not g.fault)
        ''')
