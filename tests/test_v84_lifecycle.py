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
