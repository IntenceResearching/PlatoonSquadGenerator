"""v131, block A1: a group outlives its factories.

Owner's rules of 2026-12-23 (docs/handoff/PROMPT-PSG-SCD-2026-12-23.md, part A1):
the main factory is lost -> another factory of the group leads it; none fits -> the group
waits for the rebuilt one; a helper with the player's own order leaves the group for good.

The world below is a small model of factories, written from the FAF sources (see the
comments). It checks the mod's decisions and does not prove the game behaviour.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_runtime as fixture
import test_v108_perf as v108
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD131 = ROOT / 'experiments/rally-131/PlatoonSquadGenerator'

# Every factory has its own order queue. A helper carries out its own queue first and
# then takes from the queue of the factory it assists only what it can build itself.
ENGINE = '''
  __blueprints.t3={BlueprintId='t3',CategoriesHash={MOBILE=true,LAND=true},SizeX=1,SizeZ=1,
    Footprint={SizeX=1,SizeZ=1},Physics={MotionType='RULEUMT_Land'}}
  factories={}; assists={}; lots={}; dead=0
  function IsCommandDone() return true end
  function fac(id,x,z,tier,army)
    local f=make(id,true,army); f.pos={x,0,z}; f.paused=false; f.land=true; f.tier=tier or 3; f.native={}; f.q={}
    f.EntityId=id; f.PSGNativeRepeat=false; f.rally={x,0,z+15}
    function f:CanBuild(bp) return bp=='tank' or bp=='heavy' and self.tier>=2 or bp=='t3' and self.tier>=3 end
    function f:GetNumBuildOrders() return table.getn(self.native) end
    function f:GetGuards()
      local out={}
      for _,o in ipairs(factories) do if not o.Dead and rawequal(o.guard,self) then table.insert(out,o) end end
      return out
    end
    function f:GetGuardedUnit() if self.guard and not self.guard.Dead then return self.guard end end
    function f:GetCommandQueue()
      if self.Dead then error('Game object has been destroyed') end
      local out={}
      for _,bp in ipairs(self.native) do table.insert(out,{commandType=7,blueprintId=bp}) end
      for _,c in ipairs(self.q) do table.insert(out,c) end
      if self.assist then table.insert(out,{commandType=15}) end
      return out
    end
    function f:IsUnitState(s) return s=='Upgrading' and self.upgrading or nil end
    function f:GetBlueprint()
      return {BlueprintId='fac'..self.tier,General={FactionName=self.faction or 'UEF'},
        Physics={SkirtSizeX=8,SkirtSizeZ=8},
        CategoriesHash={STRUCTURE=true,FACTORY=true,LAND=true,TECH1=self.tier==1,TECH2=self.tier==2,TECH3=self.tier==3}}
    end
    -- A native call on a destroyed object writes a dump of the whole object into the log.
    for _,name in ipairs({'GetPosition','GetRallyPoint','GetEntityId','GetBlueprint','CanBuild','GetNumBuildOrders',
        'GetGuards','GetGuardedUnit','GetCommandQueue','IsPaused','IsUnitState','GetFractionComplete','GetArmy'}) do
      local call=f[name]
      f[name]=function(self,a) if self.Dead then dead=dead+1; deadAt=debug.traceback(name); error('destroyed object: '..name) end; return call(self,a) end
    end
    table.insert(factories,f); table.insert(structures,f)
    return f
  end
  function IssueBuildFactory(units,bp,n)
    for _,f in ipairs(units) do for i=1,n do table.insert(f.native,bp) end end
    table.insert(lots,{f=units[1],bp=bp,n=n})
  end
  function IssueFactoryAssist(units,target)
    for _,f in ipairs(units) do table.insert(assists,{f=f,target=target,at=now}); f.assist=target end
  end
  -- An assist order is taken up once the factory's own queue is empty.
  function engine()
    for _,f in ipairs(factories) do
      if not f.Dead then
        if f.guard and f.guard.Dead then f.guard=nil end
        if f.assist and table.getn(f.native)==0 and not f.job then
          if not f.assist.Dead then f.guard=f.assist end; f.assist=nil
        end
      end
    end
  end
  function begin(f)
    if f.job or f.Dead or f.upgrading then return f.job end
    local source=table.getn(f.native)>0 and f or f:GetGuardedUnit()
    if not source then return nil end
    for i,bp in ipairs(source.native) do
      if f:CanBuild(bp) then
        table.remove(source.native,i)
        nextId=nextId+1
        local u=make(nextId,false,f.army); u.bp=bp; u.EntityId=nextId; u.fraction=0.1; u.pos={f.pos[1],0,f.pos[3]}
        f.job=u; f:Event('start',u); return u
      end
    end
  end
  function finish(f)
    local u=f.job; if not u then return nil end
    f.job=nil; u.fraction=1; u.pos={f.pos[1]+12,0,f.pos[3]}; f:Event('built',u); return u
  end
  function work() for _,f in ipairs(factories) do if not f.Dead then finish(f); begin(f) end end end
  -- FAF: Dead is set, then the callbacks run, then the unit on the pad is killed.
  function kill(f)
    f.Dead=true; f:Event('OnKilled')
    if f.job then f.job.Dead=true; f.job=nil; f:Event('OnFailedToBuild') end
    f.native={}
    for i=table.getn(structures),1,-1 do if structures[i]==f then table.remove(structures,i) end end
  end
  function arrive()
    for _,group in ipairs(rt.groups) do for _,e in ipairs(group.units) do
      local u=e.object
      if u.moveTo then u.pos={u.moveTo[1],0,u.moveTo[3]}; u.moveTo=nil; u.q={} end
    end end
  end
  function run(n) for i=1,n or 1 do step(10); engine(); arrive() end end
  function runWork(n) for i=1,n do run(1); work() end end
  -- An upgrade as FAF does it: the new unit is reported as built, then the old one goes.
  function upgradeStart(f,id)
    local new=make(id,true,f.army); new.upgradeOf=f; new.fraction=0.1; f.upgrading=true; f.next=new; f:Event('start',new)
    return new
  end
  function upgradeEnd(f)
    local new=fac(f.next.id,f.pos[1],f.pos[3],f.tier+1,f.army)
    new.rally=f.rally; new.native=f.native; new.IsUpgrade=true
    -- the same object that was announced by the start callback
    for k,v in pairs(new) do f.next[k]=v end
    for i,o in ipairs(factories) do if o==new then factories[i]=f.next end end
    for i,o in ipairs(structures) do if o==new then structures[i]=f.next end end
    new=f.next
    f:Event('built',new)
    for _,o in ipairs(factories) do if rawequal(o.guard,f) then o.guard=new end end -- NotifyUpgrade
    new.guard=f.guard; f.guard=nil; f.Dead=true; f.upgrading=nil
    for i=table.getn(structures),1,-1 do if structures[i]==f then table.remove(structures,i) end end
    return new
  end
  function upgradeCancel(f) f.upgrading=nil; f.next.Dead=true; f:Event('OnFailedToBuild'); f.next=nil end
  function group(main,bp,count)
    assert(rt:Configure(1,main)); local g=rt.current[1]
    g.rally={main.rally[1],0,main.rally[3]}; g.nativeRally=rt:Copy(g.rally); g.retryIdleMoves=false
    local r=rt:SavePlans(g,{{items={{blueprint=bp,count=count}},repeats=1}},true); assert(r.key=='plans_saved',r.key)
    return g
  end
  function enable(g)
    rt.current[1]=g
    local r=rt:Action(1,'production_enable',{},nil,{groupId=g.id,expectedRevision=g.revision,nativeRepeat=false}).key
    assert(r=='production_started',r)
  end
  function sent(g,name,data)
    data=data or {}; data.groupId=g.id; data.expectedRevision=g.revision
    local r=rt:Action(1,name,data.units or {},data.p,data); return r and r.key
  end
  function has(g,f) local rec=rt.bindings[f]; return rec~=nil and not rec.retired and rec.group==g end
  function ordered(bp) local n=0; for _,o in ipairs(lots) do if o.bp==bp then n=n+o.n end end; return n end
  function queued(g)
    local n=0
    for _,rec in ipairs(g.factories) do n=n+table.getn(rec.object.native)+(rec.object.job and 1 or 0) end
    return n
  end
  function owned(g) return table.getn(g.units)+queued(g) end
  -- The world of the shared fixture had a group of its own.
  rt:Action(1,'disable',{}); rt.current[1]=nil
'''

# Main factory at (200,200), two helpers; ten t3 per squad.
THREE = '''
  main=fac(100,200,200,3); a=fac(120,220,200,3); b=fac(110,240,200,3)
  g=group(main,'t3',10)
  a.guard=main; b.guard=main; run(4)
  assert(has(g,a) and has(g,b),'helpers enrolled')
  g.confirmedRoute={{action='patrol',position={300,0,300}},{action='patrol',position={320,0,320}}}
  g.confirmedKey=string.format('%.1f,%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
'''


def boot(case, mod=MOD131):
    old, v127.MOD127 = v127.MOD127, mod
    try:
        v127.boot(case)
    finally:
        v127.MOD127 = old
    case.runlua(ENGINE)


class Base(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        boot(self)

    def tearDown(self):
        # No order is given to a destroyed unit and no group stops with a fault.
        self.runlua('''
          for _,o in ipairs(assists) do assert(o.f~=o.target,'a factory assists itself') end
          assert(dead==0,'calls on destroyed factories: '..dead..' '..tostring(deadAt))
          for _,x in ipairs(rt.groups) do assert(not x.fault,'fault '..tostring(x.fault)) end
        ''')


class MainFactoryLostTests(Base):
    def test_successor_takes_the_group_over(self):
        self.runlua(THREE + '''
          enable(g); runWork(4); assert(table.getn(g.units)>0)
          squad=table.getn(g.units); plans=g.plans; revision=g.revision; rally={g.rally[1],g.rally[3]}
          kill(main); run(2)
          assert(g.root==b,'equal level: the smaller EntityId leads')
          assert(table.getn(g.units)>=squad,'the squad kept its units')
          assert(g.plans==plans and g.revision>revision and g.production.enabled and not g.paused)
          assert(b.rally[1]==rally[1] and b.rally[3]==rally[2],'the group rally went to the successor')
          assert(g.rally[1]==rally[1] and g.rally[3]==rally[2],'the group rally did not move')
          assert(table.getn(assists)==1 and assists[1].f==a and assists[1].target==b,'one assist order')
          run(3); assert(a.guard==b and not rt.bindings[a].joining)
          for _,e in ipairs(g.units) do assert(e.producer and not e.producer.Dead,'a unit without a producer') end
          assert(rt.productionLocks[main]==nil and rt.productionLocks[b]==g.production)
          assert(logHas('event=main_factory') and logHas('event=factory_lost role=root'))
        ''')

    def test_the_books_move_with_the_main_factory_before_any_new_order(self):
        # ClaimIdleCandidates compares the ledger of the main factory with the group's own.
        self.runlua(THREE + '''
          enable(g); runWork(2); g.nativeRally={1,0,1}; kill(main); orders=table.getn(lots)
          rt:TickFactories(g); now=now+10; rt:TickFactories(g)
          assert(g.root==b and table.getn(lots)==orders and rt.productionLocks[b]==g.production)
          assert(g.nativeRally[1]==g.rally[1] and g.nativeRally[3]==g.rally[3]); g.nativeCandidate=nil
        ''')

    def test_the_whole_squad_is_built_and_nothing_twice(self):
        self.runlua(THREE + '''
          enable(g); runWork(4); lostOrders=table.getn(main.native)+(main.job and 1 or 0)
          kill(main)
          for i=1,60 do
            run(1); assert(g.sent>0 or owned(g)<=10,'ordered twice: '..owned(g)); work()
            if g.sent>0 then break end
          end
          assert(g.sent==1,'sent='..g.sent..' units='..table.getn(g.units)..' '..tostring(g.production.blocked)..' '..tostring(g.production.status))
          assert(ordered('t3')<=10+lostOrders+10,'ordered '..ordered('t3'))
        ''')

    def test_the_route_survives_and_an_empty_queue_does_not_erase_it(self):
        self.runlua(THREE + '''
          for i=1,3 do assert(table.getn(rt:Route(g))==2); run(1) end
          kill(main); run(2); assert(g.root==b and table.getn(rt:Route(g))==2,'route lost')
          for i=1,5 do
            rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=g.revision,entityId=b.id,
              observedTick=now,status='empty',commands={}})
            run(1)
          end
          assert(table.getn(rt:Route(g))==2,'an empty queue of the new factory erased the route')
          -- The player's own route on the new factory replaces it, and then a deletion counts again.
          for i=1,3 do
            rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=g.revision,entityId=b.id,
              observedTick=now,status='ok',commands={{type='Move',ID=1,position=b.rally},{type='Patrol',ID=2,position={90,0,90}}}})
            run(1)
          end
          assert(table.getn(rt:Route(g))==1 and rt:Route(g)[1].position[1]==90)
          assert(not g.routeInherited)
        ''')

    def test_higher_level_leads_and_a_factory_that_cannot_build_does_not(self):
        self.runlua('''
          main=fac(100,200,200,3); low=fac(110,220,200,1); mid=fac(120,240,200,2); high=fac(130,260,200,3)
          g=group(main,'heavy',4); for _,f in ipairs({low,mid,high}) do f.guard=main end; run(5)
          assert(table.getn(g.factories)==4)
          kill(main); run(2); assert(g.root==high,'T3 first')
          kill(high); run(2); assert(g.root==mid,'then T2')
          kill(mid); run(3); assert(g.root==nil and g.awaiting,'T1 does not build the plan')
          assert(logHas('event=successor_rejected') and logHas('cannot_build:heavy'))
          assert(not low.Dead and has(g,low),'the helper is still there')
        ''')

    def test_a_lost_hq_takes_the_plan_from_support_factories_until_it_is_back(self):
        # FAF removes T2/T3 from support factories when the last HQ dies.
        self.runlua(THREE + '''
          enable(g); runWork(3)
          kill(main); a.tier=1; b.tier=1; run(3)
          assert(g.root==nil and g.awaiting and g.production.enabled and not g.fault)
          assert(table.getn(assists)==0,'nobody to assist')
          a.tier=3; run(2); assert(g.root==a and g.awaiting==nil,'able again: leads the group')
        ''')

    def test_captured_and_given_factories_are_lost_without_a_place(self):
        for event in ('OnCaptured', 'OnGiven'):
            with self.subTest(event):
                boot(self)
                self.runlua(THREE + f'''
                  main:Event('{event}'); main.army=2; run(1); main.Dead=true; run(2)
                  assert(g.root==b and table.getn(g.sites or {{}})==0)
                ''')

    def test_a_factory_destroyed_without_the_callback_is_noticed(self):
        # Unit:Destroy() skips OnKilled.
        self.runlua(THREE + 'main.Dead=true; main.native={}; run(3); assert(g.root==b)')

    def test_an_open_draft_can_still_be_saved(self):
        self.runlua(THREE + '''
          draft=g.revision; kill(main); run(3); assert(g.revision>draft)
          r=rt:Action(1,'plans_save',{},nil,{groupId=g.id,expectedRevision=draft,plans={{items={{blueprint='t3',count=3}},repeats=1}}})
          assert(r.key=='plans_saved' or r.key=='plans_pending',r.key)
          -- A draft older than another save is still refused.
          r=rt:Action(1,'plans_save',{},nil,{groupId=g.id,expectedRevision=draft,plans={{items={{blueprint='t3',count=4}},repeats=1}}})
          assert(r.key=='revision_conflict',r.key)
        ''')

    def test_unit_of_a_helper_finished_after_the_loss_is_kept(self):
        self.runlua(THREE + '''
          enable(g); runWork(3); assert(a.job and b.job); before=table.getn(g.units)
          kill(main); finish(a); finish(b); run(1)
          assert(table.getn(g.units)==before+2,'late units: '..table.getn(g.units)-before)
          for u in pairs(g.production.active) do error('active left') end
        ''')


class AwaitingTests(Base):
    ALONE = '''
      main=fac(100,200,200,3); g=group(main,'t3',10); run(4); enable(g)
      g.confirmedRoute={{action='patrol',position={300,0,300}}}
      g.confirmedKey=string.format('%.1f,%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
      runWork(5); squad=table.getn(g.units); assert(squad>2)
    '''

    def test_no_successor_waits_and_keeps_everything(self):
        self.runlua(self.ALONE + '''
          kill(main); runWork(30)
          assert(g.root==nil and g.awaiting and g.enabled and not g.fault)
          assert(table.getn(g.units)==squad and g.production.enabled)
          assert(g.production.status=='awaiting_factory')
          s=rt:Snapshot(1); assert(s.rootLost and s.awaiting.key=='rebuild' and s.awaiting.to=='T3')
          assert(s.state=='waiting' and s.fault==nil and table.getn(s.plans)==1)
          row=rt:Groups(1)[table.getn(rt:Groups(1))]; assert(row.awaiting and row.status=='waiting')
        ''')

    def test_the_waiting_group_can_be_removed(self):
        self.runlua(self.ALONE + '''
          kill(main); run(3); assert(sent(g,'disable')~=nil); assert(not g.enabled); run(3)
        ''')

    def test_a_waiting_group_refuses_orders_that_need_a_factory(self):
        self.runlua(self.ALONE + '''
          kill(main); run(3)
          for _,name in ipairs({'plans_save','rally','bind','production_enable','repair'}) do
            assert(sent(g,name,{plans={}})=='awaiting_action',name)
          end
          assert(sent(g,'production_disable')~='awaiting_action')
        ''')

    def test_no_command_and_no_tick_needs_the_missing_factory(self):
        # Every command of the panel, addressed and not, in every influence mode.
        source = (MOD131 / 'lua/runtime.lua').read_text()
        actions = sorted(set(re.findall(r"action=='([a-z_]+)'", source)) - {'disable', 'assign_root'})
        self.assertGreater(len(actions), 20)
        for mode in ('green', 'yellow', 'red'):
            for addressed in ('true', 'false'):
                for action in actions:
                    with self.subTest(mode=mode, addressed=addressed, action=action):
                        boot(self)
                        self.runlua(self.ALONE + f'''
                          assert(rt:SetInfluenceMode('{mode}')); kill(main); run(3); assert(g.awaiting)
                          rt.current[1]=g; local units=table.getn(g.units)
                          local data={{expectedRevision=g.revision,expectedInfluenceRevision=rt.influenceRevision,mode='red',
                            entityId=100,status='ok',commands={{}},observedTick=now,enabled=true,ids={{100}},
                            plans={{{{items={{{{blueprint='t3',count=2}}}},repeats=1}}}}}}
                          if {addressed} then data.groupId=g.id end
                          rt:Action(1,'{action}',{{}},{{250,0,250}},data); run(12)
                          assert(g.enabled and not g.root and not g.fault and table.getn(g.units)==units,'the group is kept')
                          rt.current[1]=g; rt:Snapshot(1); rt:Groups(1); rt:Counters(1)
                        ''')

    def test_rebuilt_factory_on_the_same_place_leads_again(self):
        self.runlua(self.ALONE + '''
          kill(main); run(5)
          foreign=fac(301,200,200,3,2); run(3); assert(g.root==nil,'another army')
          kill(foreign); other=fac(302,200,200,3); other.faction='Aeon'; run(3); assert(g.root==nil,'another faction')
          kill(other); aside=fac(303,202,200,3); run(3); assert(g.root==nil,'another place')
          building=fac(304,200,200,3); building.fraction=0.5; run(3); assert(g.root==nil,'unfinished')
          building.fraction=1; run(2); assert(g.root==building,'back')
          assert(table.getn(rt:Route(g))==1 and table.getn(g.units)==squad)
          for i=1,40 do run(1); assert(g.sent>0 or owned(g)<=10,'twice'); work(); if g.sent>0 then break end end
          assert(g.sent==1)
        ''')

    def test_a_t1_waits_until_it_builds_the_plan(self):
        self.runlua(self.ALONE + '''
          kill(main); run(2); new=fac(300,200,200,1); run(20)
          assert(g.root==nil and table.getn(assists)==0 and table.getn(new.native)==0,'no orders for a T1')
          info=rt:Snapshot(1).awaiting; assert(info.key=='level' and info.from=='T1' and info.to=='T3' and info.missing=='t3')
          assert(logCount('event=factory_not_ready')==1)
          upgradeStart(new,310); run(3); new=upgradeEnd(new); run(3); assert(g.root==nil and not new.Dead)
          upgradeStart(new,320); run(3); new=upgradeEnd(new); run(3); assert(g.root==new,'T3 leads the group')
        ''')

    def test_all_factories_lost_and_rebuilt(self):
        self.runlua(THREE + '''
          enable(g); runWork(3); kill(main); kill(a); kill(b); run(3)
          assert(g.root==nil and table.getn(g.sites)==3 and table.getn(g.factories)==0)
          a2=fac(400,220,200,3); run(2); assert(g.root==a2,'the first one back leads the group')
          m2=fac(401,200,200,3); b2=fac(402,240,200,3); run(4)
          assert(g.root==a2 and m2.guard==a2 and b2.guard==a2,'the others help it')
          assert(table.getn(g.sites)==0 and table.getn(g.factories)==3)
        ''')

    def test_helpers_are_free_while_the_group_waits(self):
        self.runlua('''
          main=fac(100,200,200,3); one=fac(110,220,200,1); two=fac(120,240,200,1)
          g=group(main,'t3',10); one.guard=main; two.guard=main; run(4)
          other=fac(200,300,200,1); g2=group(other,'tank',5)
          kill(main); run(3); assert(g.root==nil and has(g,one) and has(g,two))
          one.guard=other; run(6); assert(has(g2,one) and not has(g,one),'the player gave it to another group')
          back=fac(300,200,200,3); run(4)
          assert(g.root==back and two.guard==back and one.guard==other)
          for _,o in ipairs(assists) do assert(o.f==two) end
        ''')

    def test_the_player_names_the_new_main_factory(self):
        self.runlua(self.ALONE + '''
          kill(main); run(2); low=fac(300,400,400,1); new=fac(301,420,400,3)
          assert(sent(g,'assign_root',{units={low}})=='assign_cannot_build')
          assert(sent(g,'assign_root',{units={}})=='m01')
          assert(sent(g,'assign_root',{units={new}})=='assigned'); assert(g.root==new)
          assert(sent(g,'assign_root',{units={new}})=='assign_not_needed')
          run(2); assert(table.getn(g.units)==squad and table.getn(new.native)==10-squad)
        ''')

    def test_waiting_group_does_not_stop_the_others(self):
        self.runlua(self.ALONE + '''
          other=fac(200,300,300,3); g2=group(other,'tank',4); run(4); enable(g2)
          kill(main); for i=1,30 do run(1); work() end
          assert(g.root==nil and ordered('tank')>=4,'the second group works')
        ''')


class HelperTests(Base):
    def test_a_lost_helper_comes_back_to_its_place(self):
        self.runlua(THREE + '''
          enable(g); runWork(3); before=table.getn(g.units)
          assert(a.job and g.production.active[a.job]); evidence=g.searchEvidence.count
          kill(a); for u,f in pairs(g.production.activeProducer) do assert(f~=a) end
          assert(g.searchEvidence.count==evidence-1,'search '..evidence..' '..g.searchEvidence.count)
          run(3); assert(g.root==main and not g.fault and table.getn(g.units)>=before)
          assert(g.production.blocked==nil or g.production.blocked~='build_cancelled')
          new=fac(300,220,200,3); run(4); assert(new.guard==main and has(g,new))
          for i=1,40 do run(1); assert(g.sent>0 or owned(g)<=10,'twice'); work(); if g.sent>0 then break end end
          assert(g.sent==1,tostring(g.production.blocked))
        ''')

    def test_a_rebuilt_helper_with_the_players_order_is_left_alone(self):
        self.runlua(THREE + '''
          other=fac(200,300,200,3); g2=group(other,'tank',5)
          kill(a); run(2); new=fac(300,220,200,3); new.guard=other; run(5)
          assert(has(g2,new) and not has(g,new) and table.getn(assists)==0 and table.getn(g.sites)==0)
        ''')

    def test_the_players_order_takes_the_helper_out_for_good(self):
        self.runlua(THREE + '''
          enable(g); runWork(3); a.guard=nil; run(3)
          assert(not has(g,a) and not g.fault and has(g,b),'only that factory left')
          runWork(20); assert(not has(g,a) and a.guard==nil and table.getn(assists)==0,'nobody calls it back')
          a.guard=main; run(4); assert(has(g,a),'the player brought it back')
        ''')

    def test_a_helper_added_by_hand_leaves_the_same_way(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'t3',5); a=fac(120,220,200,3); a.guard=main
          assert(sent(g,'bind',{units={a}})); assert(rt.bindings[a] and not rt.bindings[a].automatic)
          a.guard=nil; run(3); assert(not g.fault and not has(g,a))
        ''')

    def test_a_player_order_after_the_loss_is_respected(self):
        self.runlua(THREE + '''
          kill(main); other=fac(200,300,200,3); a.guard=other; run(6)
          assert(g.root==b and not has(g,a) and a.guard==other and table.getn(assists)==0)
        ''')

    def test_a_stopped_helper_is_not_ordered_again(self):
        self.runlua(THREE + '''
          kill(main); run(1); run(1); assert(table.getn(assists)==1)
          run(2); assert(a.guard==b); a.guard=nil; run(20)
          assert(table.getn(assists)==1 and not has(g,a))
        ''')

    def test_an_assist_order_the_engine_dropped_is_repeated_and_bounded(self):
        self.runlua(THREE + '''
          kept=IssueFactoryAssist
          IssueFactoryAssist=function(units,target) table.insert(assists,{f=units[1],target=target,at=now}) end
          kill(main); run(40)
          assert(table.getn(assists)==3 and not has(g,a) and logHas('reason=assist_not_taken'))
          IssueFactoryAssist=kept
        ''')

    def test_a_busy_helper_joins_after_its_own_queue(self):
        self.runlua(THREE + '''
          for i=1,3 do table.insert(a.native,'tank') end
          kill(main); run(10); assert(g.root==b and has(g,a) and table.getn(assists)==1 and not a.guard)
          for i=1,6 do run(1); finish(a); begin(a) end; run(2)
          assert(a.guard==b and not rt.bindings[a].joining)
          for _,e in ipairs(g.units) do assert(e.blueprint=='t3','a foreign unit joined the squad') end
        ''')

    def test_a_dropped_assist_order_is_not_repeated_while_the_helper_works(self):
        # Without its own queue being empty nothing says that the order was refused.
        self.runlua(THREE + '''
          kept=IssueFactoryAssist
          IssueFactoryAssist=function(units,target) table.insert(assists,{f=units[1],target=target,at=now}) end
          for i=1,3 do table.insert(a.native,'tank') end
          kill(main); run(20); assert(has(g,a) and table.getn(assists)==1,'orders '..table.getn(assists))
          IssueFactoryAssist=kept; a.native={}; run(8)
          assert(a.guard==b and has(g,a) and table.getn(assists)==2)
        ''')

    def test_a_unit_on_the_pad_of_a_factory_that_left_the_group_and_died(self):
        self.runlua(THREE + '''
          enable(g); runWork(3); local u=finish(a); u.pos={a.pos[1],0,a.pos[3]}; run(1)
          local e; for _,x in ipairs(g.units) do if x.object==u then e=x end end
          assert(e and not e.departed,'on the pad')
          a.guard=nil; run(3); assert(not has(g,a) and not e.departed)
          kill(a); run(4); assert(e.departed and e.orphan and not g.fault)
        ''')


class UpgradeTests(Base):
    PAIR = '''
      main=fac(100,200,200,3); a=fac(120,220,200,2)
      g=group(main,'t3',6); a.guard=main; run(4); assert(has(g,a))
    '''

    def test_order_before_during_and_after_the_upgrade(self):
        self.runlua(self.PAIR + '''
          -- before: the player takes it away and upgrades it himself
          a.guard=nil; run(2); assert(not has(g,a)); upgradeStart(a,130); run(3); a=upgradeEnd(a); run(5)
          assert(not has(g,a) and table.getn(assists)==0)
        ''')
        boot(self)
        self.runlua(self.PAIR + '''
          -- during: cancelled by the player, the helper stays a helper
          upgradeStart(a,130); run(3); upgradeCancel(a); run(3); assert(has(g,a) and a.guard==main)
          -- during: the upgrade ends and another order stands on the new factory
          upgradeStart(a,131); run(3); a.guard=nil; run(2); a=upgradeEnd(a); run(4)
          assert(not has(g,a) and not g.fault and table.getn(assists)==0)
        ''')
        boot(self)
        self.runlua(self.PAIR + '''
          upgradeStart(a,130); run(3); a=upgradeEnd(a); run(4); assert(has(g,a) and a.guard==main)
          a.guard=nil; run(3); assert(not has(g,a) and table.getn(assists)==0)
        ''')

    def test_main_factory_lost_while_the_helper_upgrades(self):
        self.runlua(self.PAIR + '''
          upgradeStart(a,130); run(2); kill(main); run(5)
          assert(g.root==nil and table.getn(assists)==0,'no order for an upgrading factory')
          a=upgradeEnd(a); run(3); assert(g.root==a,'the finished T3 leads the group')
        ''')

    def test_successor_waits_for_the_upgrading_helper(self):
        self.runlua(THREE + '''
          upgradeStart(b,140); run(2); kill(main); run(3)
          assert(g.root==a and table.getn(assists)==0 and rt.bindings[b].joining)
          upgradeCancel(b); run(3); assert(b.guard==a and table.getn(assists)==1)
        ''')

    def test_the_main_factory_dies_during_its_own_upgrade(self):
        self.runlua('''
          main=fac(100,200,200,2); a=fac(120,220,200,2); g=group(main,'heavy',6); a.guard=main; run(4)
          upgradeStart(main,130); run(2); kill(main); run(3)
          assert(g.root==a and not g.fault); assert(rt.possibleUpgradeLocks[main]==nil)
        ''')


class CatalogueTests(Base):
    """A2: the catalogue, the editor and saving ask the main factory, and only it."""

    def test_faction_layer_and_level_of_the_main_factory_decide(self):
        self.runlua('''
          main=fac(100,200,200,1); a=fac(110,220,200,3); g=group(main,'tank',3); a.guard=main; run(4); assert(has(g,a))
          local own=main.CanBuild; aeon=false
          local list=table.concat(rt:Catalogue(g),','); assert(list=='tank',list)
          for _,bp in ipairs({'t3','plane','frigate'}) do
            r=rt:SavePlans(g,{{items={{blueprint=bp,count=1}},repeats=1}},true)
            assert(r.key=='plan_not_buildable' and r.args[1]==bp,bp..' '..r.key)
          end
        ''')

    def test_catalogue_follows_the_hq_within_ten_seconds(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'t3',3); run(1)
          assert(table.concat(rt:Catalogue(g),',')=='heavy,t3,tank')
          main.tier=1; run(10); assert(table.concat(rt:Catalogue(g),',')=='tank')
          main.tier=3; run(10); assert(table.concat(rt:Catalogue(g),',')=='heavy,t3,tank')
        ''')

    def test_the_answer_of_another_factory_is_not_reused(self):
        self.runlua('''
          main=fac(100,200,200,3); a=fac(110,220,200,2); g=group(main,'heavy',3); a.guard=main; run(4)
          assert(rt:Buildable(g,'t3')); kill(main); run(2); assert(g.root==a)
          assert(not rt:Buildable(g,'t3') and rt:Buildable(g,'heavy'))
        ''')

    def test_an_unknown_type_does_not_cost_the_group_its_factory(self):
        # cfunc_UnitCanBuildL raises for a type the rules do not know, on a live factory too.
        self.runlua('''
          main=fac(100,200,200,1); a=fac(110,220,200,1); g=group(main,'tank',3); a.guard=main; run(4)
          local can=main.CanBuild
          function main:CanBuild(bp) if bp=='nosuch' then error('unknown blueprint') end return can(self,bp) end
          local r=rt:SavePlans(g,{{items={{blueprint='nosuch',count=1}},repeats=1}},true)
          assert(r.key=='plan_not_buildable' and r.args[1]=='nosuch',r.key)
          run(5); assert(g.root==main and not g.awaiting and has(g,a),'the main factory stays')
          assert(rt:Buildable(g,'tank') and logHas('event=blueprint_unknown bp=nosuch') and not logHas('event=factory_lost'))
        ''')

    def test_a_main_factory_changed_without_a_reset_is_asked_anew(self):
        self.runlua('''
          main=fac(100,200,200,3); a=fac(110,220,200,1); g=group(main,'tank',3); a.guard=main; run(4)
          assert(rt:Buildable(g,'t3')); g.root=a; assert(not rt:Buildable(g,'t3')); g.root=main; assert(rt:Buildable(g,'t3'))
        ''')

    def test_a_factory_destroyed_without_a_callback_is_replaced(self):
        # Destroy() without OnKilled and without Dead: only failed calls tell about the loss.
        self.runlua('''
          main=fac(100,200,200,3); a=fac(110,220,200,3); g=group(main,'t3',3); a.guard=main; run(4); assert(has(g,a))
          for i,f in ipairs(factories) do if f==main then table.remove(factories,i); break end end
          for i,f in ipairs(structures) do if f==main then table.remove(structures,i); break end end
          calls=0
          for _,name in ipairs({'GetPosition','GetRallyPoint','GetEntityId','GetBlueprint','CanBuild','GetNumBuildOrders','GetGuards',
              'GetGuardedUnit','GetCommandQueue','IsPaused','IsUnitState','GetFractionComplete','GetArmy'}) do
            main[name]=function() calls=calls+1; error('Game object has been destroyed') end
          end
          a.guard=nil; g.buildCache=nil; assert(not rt:Buildable(g,'t3')); run(4)
          assert(g.root==a,'the other factory of the group takes over'); local was=calls
          run(40); assert(calls==was,'the destroyed object is not asked again: '..was..' '..calls)
          assert(calls<=8,'engine dumps: '..calls)
        ''')

    def test_the_answer_is_not_asked_every_time(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'t3',3); run(1); asked=0
          local can=main.CanBuild; function main:CanBuild(bp) asked=asked+1; return can(self,bp) end
          for i=1,20 do rt:Catalogue(g) end; first=asked; for i=1,20 do rt:Catalogue(g) end; assert(asked==first)
        ''')

    def test_production_waits_for_the_hq_and_names_the_unit(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'t3',6); run(4); enable(g); runWork(2); main.native={}
          main.tier=1; finish(main); run(40)
          rt.current[1]=g; local p=rt:Snapshot(1).production
          assert(p.status=='blueprint_unavailable' and p.unavailable=='t3',tostring(p.status)..' '..tostring(p.unavailable))
          assert(logCount('event=blueprint_unavailable')<=2)
          main.tier=3; run(8); assert(g.production.blocked==nil,'goes on by itself: '..tostring(g.production.blocked))
          for i=1,40 do run(1); assert(g.sent>0 or owned(g)<=6); work() end
          assert(table.getn(g.units)>=6 or g.sent>0,'units '..table.getn(g.units))
        ''')


class BridgeTests(Base):
    """The contract with Supreme Commander Domain, section 3 of the prompt."""
    ALONE = AwaitingTests.ALONE

    def test_owns(self):
        self.runlua(self.ALONE + '''
          local a,b=rt:BridgeOwns(1,200.4,199.7); assert(a and b)
          a,b=rt:BridgeOwns(1,201.2,200); assert(not a and not b)
          a=rt:BridgeOwns(2,200,200); assert(not a)
          kill(main); run(2); a,b=rt:BridgeOwns(1,200,200); assert(a and b,'the place of a lost factory')
          sent(g,'production_disable'); a,b=rt:BridgeOwns(1,200,200); assert(a and not b)
        ''')

    def test_no_orders_between_rebuild_and_restored(self):
        self.runlua(self.ALONE + '''
          kill(main); assert(rt:BridgeNotify('rebuild',200,200)); run(3)
          assert(rt:Snapshot(1).awaiting.key=='scd')
          new=fac(300,200,200,1); run(5); upgradeStart(new,310); run(2); new=upgradeEnd(new); run(5)
          upgradeStart(new,320); run(2); new=upgradeEnd(new); run(10)
          assert(g.root==nil and table.getn(new.native)==0 and table.getn(assists)==0,'an order before restored')
          assert(rt:BridgeNotify('restored',200,200,new)); run(2)
          assert(g.root==new and table.getn(g.units)==squad); run(2); assert(table.getn(new.native)>0)
        ''')

    def test_cancelled_on_t2_forgets_the_factory(self):
        self.runlua(self.ALONE + '''
          kill(main); rt:BridgeNotify('rebuild',200,200); run(3); new=fac(300,200,200,2); run(3)
          rt:BridgeNotify('cancelled',200,200); run(3)
          assert(table.getn(g.sites)==0 and rt:Snapshot(1).awaiting.key=='released')
          new.tier=3; run(10); assert(g.root==nil,'forgotten until the player names it')
          assert(sent(g,'assign_root',{units={new}})=='assigned')
        ''')

    def test_released_hands_the_search_back(self):
        self.runlua(self.ALONE + '''
          kill(main); rt:BridgeNotify('rebuild',200,200); run(3); rt:BridgeNotify('released',200,200)
          new=fac(300,200,200,3); run(3); assert(g.root==new)
        ''')

    def test_helper_restored_by_the_other_mod(self):
        self.runlua(THREE + '''
          kill(a); rt:BridgeNotify('rebuild',220,200); run(2); new=fac(300,220,200,3); run(10)
          assert(table.getn(assists)==0 and not has(g,new))
          rt:BridgeNotify('restored',220,200,new); run(4); assert(new.guard==main and has(g,new))
        ''')

    def test_the_notice_may_come_before_the_loss_is_seen(self):
        self.runlua(self.ALONE + '''
          main.Dead=true; main.native={}; rt:BridgeNotify('rebuild',200,200); run(2)
          assert(g.sites[1].scd,'the place inherits the notice')
        ''')

    def test_messages_only_remember(self):
        self.runlua(self.ALONE + '''
          kill(main); run(2); n=table.getn(factoryCalls); new=fac(300,200,200,3)
          rt:BridgeNotify('restored',200,200,new); assert(g.root==nil and table.getn(factoryCalls)==n)
          assert(not rt:BridgeNotify('nonsense',1,1) and not rt:BridgeNotify('rebuild','x',1))
          for i=1,1000 do rt:BridgeNotify('rebuild',900,900) end; assert(table.getn(rt.bridgeEvents)<=256)
        ''')


class ServiceBridgeTests(unittest.TestCase):
    """The table the other mod reads, as service.lua creates it."""

    def test_the_global_table(self):
        with patch.object(v108, 'MOD', MOD131), patch.object(fixture, 'MOD', MOD131):
            case = v108.ServicePublishTests('test_heartbeat_republishes_a_fresh_tick')
            case.setUp()
            case.runlua('local New=Runtime.New; Runtime.New=function() rt0=New(); return rt0 end')
            case.settle()
        case.runlua('''
          local bridge=rawget(_G,'PSGFactoryBridge'); assert(bridge and bridge.version==1)
          local mine=rt0.groups[1].root
          local a,b=bridge.Owns(1,mine.pos[1],mine.pos[3]); assert(a==true and b==false)
          a,b=bridge.Owns(2,mine.pos[1],mine.pos[3]); assert(a==false and b==false,'no such army')
          bridge.Notify('rebuild',1,mine.pos[1],mine.pos[3]); assert(table.getn(rt0.bridgeEvents)==1)
          bridge.Notify('rebuild',2,mine.pos[1],mine.pos[3]); assert(table.getn(rt0.bridgeEvents)==1)
        ''')


class SeveralGroupsTests(Base):
    def test_two_groups_change_their_factories_independently(self):
        self.runlua('''
          m1=fac(100,200,200,3); h1=fac(110,220,200,3); m2=fac(120,300,200,3); h2=fac(130,320,200,3)
          g1=group(m1,'t3',5); g2=group(m2,'t3',5); h1.guard=m1; h2.guard=m2; run(6)
          assert(has(g1,h1) and has(g2,h2)); enable(g1); enable(g2); runWork(3)
          kill(m1); kill(m2); run(3)
          assert(g1.root==h1 and g2.root==h2)
          for i=1,40 do run(1); assert(g1.sent>0 or owned(g1)<=5); assert(g2.sent>0 or owned(g2)<=5); work() end
        ''')

    def test_a_successor_is_never_a_factory_of_another_group(self):
        self.runlua('''
          m1=fac(100,200,200,3); m2=fac(120,300,200,3); g1=group(m1,'t3',5); g2=group(m2,'t3',5); run(4)
          kill(m1); run(5); assert(g1.root==nil and g2.root==m2)
          assert(sent(g1,'assign_root',{units={m2}})=='factory_already_registered')
        ''')

    def test_two_armies_do_not_touch_each_other(self):
        self.runlua('''
          rtA=rt; m1=fac(100,200,200,3); h1=fac(110,220,200,3); gA=group(m1,'t3',5); h1.guard=m1; run(5)
          rtB=Runtime.New(); m2=fac(200,300,200,3,2); h2=fac(210,320,200,3,2)
          assert(rtB:Configure(2,m2)); gB=rtB.current[2]; gB.plans=rt:Copy(gA.plans); h2.guard=m2
          function both(n) for i=1,n do step(10); rtB:Tick(); engine() end end
          both(5); assert(rtB.bindings[h2] and rtB.bindings[h2].group==gB)
          kill(m1); both(3); assert(gA.root==h1 and gB.root==m2)
          -- An enemy factory on the old place is not ours.
          fac(300,200,200,3,2); both(3); assert(table.getn(gA.sites)==1 and rtB.bindings[factories[table.getn(factories)]]==nil)
          kill(m2); both(3); assert(gB.root==h2 and gA.root==h1)
          for _,o in ipairs(assists) do assert(o.f.army==o.target.army) end
        ''')


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class Lua50Tests(unittest.TestCase):
    def run50(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case.lua'
            path.write_text(text, encoding='utf-8')
            return subprocess.run([os.environ['LUA50'], str(path)], capture_output=True, text=True, timeout=60)

    def test_every_source_compiles(self):
        result = self.run50('\n'.join(f'assert(loadfile([[{p}]]))' for p in sorted(MOD131.rglob('*.lua'))))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_loss_and_return_cycle(self):
        source = Path(fixture.__file__).read_text(encoding='utf-8')
        world = re.search(r"self\.lua\.execute\(\'\'\'(.*?)\'\'\'\)", source, re.S).group(1)
        name = re.search(r'PSGChainDiagnostics\d+', (MOD131 / 'lua/runtime.lua').read_text(encoding='utf-8')).group(0)
        module = MOD131 / 'lua/composition.lua'  # v132+
        version = re.search(r'rally-(\d+)', str(module)).group(1)
        composition = f'PSGComposition{version}=assert(loadfile([[{module}]]))()' if module.exists() else ''
        result = self.run50(f"""
          {name}=assert(loadfile([[{MOD131}/lua/chain_diagnostics.lua]]))()
          L=assert(loadfile([[{MOD131}/lua/localization.lua]]))()
          PSGSuccession131=assert(loadfile([[{MOD131}/lua/succession.lua]]))()
          {composition}
          Runtime=assert(loadfile([[{MOD131}/lua/runtime.lua]]))()
          {world}
          {v127.WORLD}
          {ENGINE}
          {THREE}
          enable(g); runWork(4); kill(main); runWork(4); assert(g.root==b and not g.fault,tostring(g.fault))
          kill(a); kill(b); runWork(4); assert(g.root==nil and g.awaiting and not g.fault)
          rt:BridgeNotify('rebuild',200,200); new=fac(300,200,200,3); runWork(3); assert(g.root==nil)
          rt:BridgeNotify('restored',200,200,new); runWork(30); assert(g.root==new and g.sent>0,'sent='..g.sent)
          print('cycle ok')
        """)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertIn('cycle ok', result.stdout)


if __name__ == '__main__':
    unittest.main()
