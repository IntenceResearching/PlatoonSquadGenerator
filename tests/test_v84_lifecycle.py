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
