"""v133: a squad is made of the levels the main factory has.

Owner's rules of 2026-12-24 (docs/evidence/version-133-available-tiers.md): the squad keeps its
size; 75% of its own units or more -> the rest is T1, less -> equal levels; a squad with
nothing to fill it is skipped, and a list of such squads neither turns round nor logs.

The factories are the model of test_v131_succession. It checks the mod's decisions and does
not prove the game behaviour.
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_playtest_runtime as fixture
import test_v131_succession as model
import v127_fixture as v127

ROOT = Path(__file__).resolve().parents[1]
MOD133 = ROOT / 'experiments/rally-133/PlatoonSquadGenerator'

TIERS = '''
  local function kind(id,tier,extra)
    local hash={MOBILE=true,LAND=true,UEF=true}; hash['TECH'..tier]=true
    for i=tier,3 do hash['BUILTBYTIER'..i..'FACTORY']=true end
    for _,name in ipairs(extra or {'DIRECTFIRE'}) do hash[name]=true end
    __blueprints[id]={BlueprintId=id,CategoriesHash=hash,SizeX=1,SizeZ=1,Footprint={SizeX=1,SizeZ=1},
      Physics={MotionType='RULEUMT_Land'}}
  end
  kind('tank',1); kind('arty',1,{'INDIRECTFIRE'}); kind('scout',1,{'DIRECTFIRE','SCOUT'}); kind('engineer',1,{'ENGINEER','CONSTRUCTION'})
  kind('heavy',2); kind('shield2',2,{'SHIELD'}); kind('t3',3); kind('shield3',3,{'SHIELD'}); kind('ship',1); __blueprints.ship.CategoriesHash.LAND=nil
  for i=1,3 do
    __blueprints['fac'..i]={BlueprintId='fac'..i,CategoriesHash={STRUCTURE=true,FACTORY=true},
      General={UpgradesTo=i<3 and 'fac'..(i+1) or nil},Economy={BuildableCategory={'BUILTBYTIER'..i..'FACTORY UEF MOBILE LAND'}}}
  end
  LEVEL={tank=1,arty=1,scout=1,engineer=1,heavy=2,shield2=2,t3=3,shield3=3}
  function addEngineer(id,tier)
    local hash={MOBILE=true,LAND=true,UEF=true,ENGINEER=true,CONSTRUCTION=true}; hash['TECH'..tier]=true
    __blueprints[id]={BlueprintId=id,CategoriesHash=hash}
    LEVEL[id]=tier
  end
  asked=0
  local make3=fac
  -- The brain is the army-wide HQ ledger used by FAF. Tests can put an HQ
  -- here without adding it to the PSG group.
  hqCalls=0
  function hqRead(self,faction,layer,tech)
    hqCalls=hqCalls+1
    local byFaction=self.ResearchFactories[faction]
    local byLayer=byFaction and byFaction[layer]
    return byLayer and byLayer[tech] or 0
  end
  function hqReadAll(self,faction,tech)
    hqCalls=hqCalls+1
    local n=0
    for _,layer in ipairs({'LAND','AIR','NAVAL'}) do n=n+hqRead(self,faction,layer,tech) end
    return n
  end
  for army=1,2 do
    if ArmyBrains[army] then
      ArmyBrains[army].ResearchFactories={}
      ArmyBrains[army].CountHQs=hqRead
      ArmyBrains[army].CountHQsAllLayers=hqReadAll
    end
  end
  function setHQCount(army,faction,layer,tech,n)
    local info=ArmyBrains[army].ResearchFactories
    info[faction]=info[faction] or {}; info[faction][layer]=info[faction][layer] or {}
    info[faction][layer][tech]=n
  end
  function clearHQCounts(army) ArmyBrains[army].ResearchFactories={} end
  function fac(id,x,z,tier,army,support)
    local f=make3(id,x,z,tier,army)
    if support then f.support=true end
    local getBlueprint=f.GetBlueprint
    f.GetBlueprint=function(self)
      local bp=getBlueprint(self)
      bp.FactionCategory=self.faction or 'UEF'; bp.LayerCategory=self.layer or 'LAND'
      bp.TechCategory='TECH'..self.tier
      if self.support then bp.CategoriesHash.SUPPORTFACTORY=true end
      return bp
    end
    local state=f.IsUnitState
    f.IsUnitState=function(self,s) if s=='Building' and not self.Dead then return self.job~=nil or self.busy==true end; return state(self,s) end
    function f:CanBuild(bp)
      if self.Dead then dead=dead+1; error('destroyed') end
      asked=asked+1; return LEVEL[bp]~=nil and LEVEL[bp]<=(self.ability or self.tier)
    end
    return f
  end
  cleared={}
  function IssueClearCommands(units)
    for _,u in ipairs(units) do
      table.insert(cleared,u); u.q={}
      if u.factory then u.clearing=true; assert(not u.job and table.getn(u.native)==0,'work of a factory is thrown away') end
    end
  end
  -- The order is carried out by the engine later, not inside the call.
  local engine3=engine
  function engine()
    for _,f in ipairs(factories) do if f.clearing then f.clearing=nil; f.guard=nil end end
    engine3()
  end
  function squad(text)
    local items={}
    for bp,n in string.gfind(text,'(%w+):(%d+)') do table.insert(items,{blueprint=bp,count=tonumber(n)}) end
    return {items=items,repeats=1}
  end
  function text(items)
    local out={}
    for _,i in ipairs(items or {}) do table.insert(out,i.blueprint..':'..i.count) end
    return table.concat(out,' ')
  end
  function start(main,...)
    assert(rt:Configure(1,main)); local g=rt.current[1]
    g.rally={main.rally[1],0,main.rally[3]}; g.nativeRally=rt:Copy(g.rally); g.retryIdleMoves=false
    local plans={}; for i=1,arg.n do table.insert(plans,squad(arg[i])) end
    local r=rt:SavePlans(g,plans,true); assert(r.key=='plans_saved',r.key..' '..tostring(r.args and r.args[1]))
    g.confirmedRoute={{action='patrol',position={300,0,300}},{action='patrol',position={320,0,320}}}
    g.confirmedKey=string.format('%.1f,%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
    return g
  end
  function now3(g) return text(g.template) end
  function madeOf(g) local n={}; for _,e in ipairs(g.units) do n[e.blueprint]=(n[e.blueprint] or 0)+1 end; return n end
  function compose(textIn,tier,have,now)
    local list,names=PSGComposition133.Compose(squad(textIn).items,now,have or {},function(bp) return (LEVEL[bp] or 9)<=tier end)
    return list and text(list) or nil,names
  end
  function expect(a,b) if a~=b then error('expected <'..tostring(b)..'>, got <'..tostring(a)..'>',2) end end
'''


class Base(model.Base):
    def setUp(self):
        model.boot(self, MOD133)
        self.runlua(TIERS)


class CompositionTests(Base):
    def test_the_owners_examples(self):
        self.runlua('''
          expect(compose('tank:2 heavy:6 t3:2',2),'tank:4 heavy:6')
          expect(compose('tank:5 heavy:10 t3:10',2),'tank:12 heavy:13')
          -- T1 only
          expect(compose('tank:2 heavy:6 t3:2',1),'tank:10'); expect(compose('tank:5 heavy:10 t3:10',1),'tank:25')
          -- nothing missing: the plan itself
          expect(compose('tank:5 heavy:10 t3:10',3),'tank:5 heavy:10 t3:10')
        ''')

    def test_the_border_is_75_percent(self):
        self.runlua('''
          expect(compose('tank:9 heavy:6 t3:5',2),'tank:14 heavy:6')    -- 15 of 20 is enough: all to T1
          expect(compose('tank:9 heavy:5 t3:6',2),'tank:10 heavy:10')   -- 14 of 20: equal
          expect(compose('tank:1 heavy:14 t3:5',2),'tank:6 heavy:14')
          expect(compose('tank:1 heavy:13 t3:6',2),'tank:7 heavy:13')   -- 14 of 20: T1 has the least, it takes all six
          expect(compose('tank:6 heavy:8 t3:6',2),'tank:10 heavy:10')
        ''')

    def test_types_of_one_level_keep_their_proportion(self):
        self.runlua('''
          expect(compose('tank:6 arty:3 t3:3',2),'tank:8 arty:4'); expect(compose('tank:4 arty:2 t3:12',1),'tank:12 arty:6')
        ''')

    def test_scouts_engineers_and_shields_do_not_multiply(self):
        self.runlua('''
          expect(compose('scout:1 engineer:1 heavy:6 t3:2',2),'scout:1 engineer:1 heavy:8')
          -- a lost shield is replaced by a fighting unit, the size stays
          expect(compose('tank:8 shield3:2',2),'tank:10')
        ''')

    def test_nothing_to_fill_with(self):
        self.runlua('''
          local list,names=compose('t3:10',2); assert(list==nil and names=='T3',tostring(names))
          list,names=compose('heavy:4 t3:6',1); assert(list==nil and names=='T2, T3',tostring(names))
          expect(compose('scout:1 t3:9',2),nil)
          expect(compose('scout:6 t3:2',2),'scout:6'); expect(compose('scout:5 t3:2',2),nil)
          expect(compose('scout:8 t3:2',2),'scout:8')  -- three quarters are there: it leaves smaller
        ''')

    def test_units_the_squad_already_has_stay(self):
        self.runlua('''
          expect(compose('tank:2 heavy:6 t3:4',2,{t3=3},{tank=2,heavy=6,t3=4}),'tank:3 heavy:6 t3:3')
        ''')

    def test_the_size_never_changes_when_there_is_a_filler(self):
        self.runlua('''
          for a=0,8 do for b=0,8 do for c=0,8 do for tier=1,2 do
            if a+b+c>0 and a>0 then
              local parts={}
              if a>0 then table.insert(parts,'tank:'..a) end
              if b>0 then table.insert(parts,'heavy:'..b) end
              if c>0 then table.insert(parts,'t3:'..c) end
              local out=compose(table.concat(parts,' '),tier); local n=0
              for _,count in string.gfind(out,'(%w+):(%d+)') do n=n+tonumber(count) end
              assert(n==a+b+c,a..' '..b..' '..c..' at '..tier..' -> '..out)
              assert(not string.find(out,'t3',1,true))
            end
          end end end end
        ''')

    def test_a_unit_without_a_level_does_not_break_it(self):
        self.runlua('''
          __blueprints.mod={BlueprintId='mod',CategoriesHash={MOBILE=true,DIRECTFIRE=true}}; LEVEL.mod=1
          expect(compose('mod:4 t3:2',1),'mod:6')
          LEVEL.none=1; LEVEL.what=3; expect(compose('none:4 what:2',1),'none:6') -- no categories at all
        ''')


class ProductionTests(Base):
    def test_a_t2_factory_makes_the_whole_squad_without_t3(self):
        self.runlua('''
          main=fac(100,200,200,2); g=start(main,'tank:2 heavy:6 t3:2'); expect(now3(g),'tank:4 heavy:6')
          run(4); enable(g); runWork(40)
          assert(g.sent>=2 and ordered('t3')==0 and ordered('tank')>=8,'sent '..g.sent..' '..ordered('tank'))
          expect(text(g.plans[1].items),'tank:2 heavy:6 t3:2')
          assert(logCount('event=squad_filled')==1,'one line per decision: '..logCount('event=squad_filled'))
        ''')

    def test_after_the_upgrade_the_next_squad_is_the_plan(self):
        self.runlua('''
          main=fac(100,200,200,2); g=start(main,'tank:2 heavy:6 t3:2'); run(4); enable(g); runWork(3)
          finish(main); was=g.sent; upgradeStart(main,777); run(1); main=upgradeEnd(main); run(3); assert(g.root==main and g.root.tier==3)
          expect(now3(g),'tank:4 heavy:6')           -- the started squad is finished as it is
          runWork(60); assert(g.sent>was+1); expect(now3(g),'tank:2 heavy:6 t3:2'); assert(ordered('t3')>=2 and not g.fill)
        ''')

    def test_a_squad_not_started_yet_takes_the_new_level_at_once(self):
        self.runlua('''
          main=fac(100,200,200,2); g=start(main,'tank:2 heavy:6 t3:2'); run(4)
          main.tier=3; run(11); expect(now3(g),'tank:2 heavy:6 t3:2'); assert(not g.fill)
        ''')

    def test_a_level_lost_in_the_middle(self):
        self.runlua('''
          main=fac(100,200,200,3); g=start(main,'tank:2 heavy:6 t3:4'); run(4); enable(g)
          -- 2 tanks, 6 heavy, then the HQ dies with one t3 made and three still to order
          for i=1,60 do run(1); work(); if (madeOf(g).t3 or 0)>=1 then break end end
          assert((madeOf(g).t3 or 0)==1 and g.sent==0,'one t3'); main.native={}; g.production.issued={}
          main.tier=2; if main.job then main.job.Dead=true; main.job=nil; main:Event('OnFailedToBuild') end
          g.production.active={}; g.production.blocked=nil; run(12)
          expect(now3(g),'tank:5 heavy:6 t3:1'); assert(logHas('event=squad_refilled') and not g.fault)
          runWork(30); assert(g.sent>=1,'sent '..g.sent)
        ''')

    def test_ordered_units_of_a_lost_level_are_waited_for_and_given_up_only_when_the_order_is_gone(self):
        for dropped in (False, True):
            with self.subTest(dropped=dropped):
                self.setUp()
                self.runlua('''
                  main=fac(100,200,200,3); g=start(main,'t3:4 tank:4'); run(4); enable(g)
                  for i=1,20 do run(1); if table.getn(main.native)>0 and main.native[1]=='t3' then break end end
                  assert(table.getn(main.native)==4 and ordered('t3')==4)
                ''')
                self.runlua('main.native={}' if dropped else '''
                  -- the engine still makes what it has accepted
                  main.CanBuild=function(self,bp) asked=asked+1; return LEVEL[bp]<=(making and 3 or self.tier) end
                  local begin3=begin; function begin(f) making=true; local u=begin3(f); making=false; return u end''')
                self.runlua('''main.tier=2; g.buildCache=nil; for i=1,140 do runWork(1); if g.sent>0 then break end; squad1=text(g.template); tanks=ordered('tank') end
                  assert(g.sent==1 and not g.fault,g.production.status)''')
                self.runlua("expect(squad1,'tank:8'); expect(ordered('t3'),4)" if dropped else "expect(squad1,'t3:4 tank:4'); expect(tanks,4)")

    def test_a_stuck_unit_keeps_its_place_in_the_new_composition(self):
        self.runlua('''
          main=fac(100,200,200,3); g=start(main,'tank:4 t3:4'); run(4); enable(g); runWork(4); assert(table.getn(g.units)>0)
          g.production.enabled=false; g.production.active={}; g.production.issued={}; g.production.waiting=nil
          local n=madeOf(g).t3 or 0; g.retryIdleMoves=true; g.stuckExclusions={t3=1}
          main.tier=2; g.buildCache=nil; rt:TickTiers(g); local t3=0
          for _,i in ipairs(g.template) do if i.blueprint=='t3' then t3=i.count end end; assert(t3==n+1,t3..' '..n)
        ''')

    def test_the_search_at_the_rally_knows_what_is_built(self):
        # The search starts when every unit of the squad was built: a new composition starts
        # from the units already there, and a dropped squad from nothing.
        self.runlua('''
          main=fac(100,200,200,3); g=start(main,'tank:4 t3:4','heavy:2'); run(4); enable(g)
          for i=1,40 do runWork(1); if (madeOf(g).tank or 0)>=4 then break end end
          assert(madeOf(g).tank==4 and g.sent==0); g.production.active={}; g.production.issued={}; main.native={}; main.job=nil
          for _,e in ipairs(g.units) do assert(e.blueprint=='tank') end
          g.rallyScan={status='searching'}; g.searchEvidence.completed={tank=2}
          main.tier=2; g.buildCache=nil; rt:TickTiers(g); expect(now3(g),'tank:8')
          assert(g.rallyScan==nil,'the ring starts anew'); expect(g.searchEvidence.completed.tank,4)
        ''')

    def test_a_dropped_squad_leaves_its_units_for_the_next_turn(self):
        self.runlua('''
          main=fac(100,200,200,3); g=start(main,'t3:6','heavy:2'); run(4); enable(g); runWork(4)
          local n=table.getn(g.units); assert(n>=1 and n<5 and g.sent==0,n); main.native={}; g.production.issued={}; g.production.active={}; main.job=nil
          main.tier=2; g.searchEvidence.count=5; g.buildCache=nil; rt:TickTiers(g)
          assert(logHas('event=squad_dropped') and g.planIndex==2 and g.searchEvidence.count==0); expect(now3(g),'heavy:2')
          assert(table.getn(g.units)==n,'the units stay in the group'); runWork(30); assert(g.sent>=2 and not g.fault,'sent '..g.sent)
          main.tier=3; local before=ordered('t3'); runWork(60); assert(ordered('t3')>before)
        ''')

    def test_a_refused_type_is_noticed_before_the_order(self):
        # The remembered answer is ten seconds old at most; the order itself asks the factory.
        self.runlua('''
          main=fac(100,200,200,3); g=start(main,'tank:2 heavy:6 t3:2'); run(4); assert(rt:Buildable(g,'t3'))
          main.tier=2; enable(g); run(3); assert(ordered('t3')==0); expect(now3(g),'tank:4 heavy:6')
          runWork(30); assert(g.sent>=1 and ordered('t3')==0)
        ''')

    def test_production_starts_with_a_plan_of_a_higher_level(self):
        self.runlua('''
          main=fac(100,200,200,1); g=start(main,'t3:4'); run(4); enable(g); run(5)
          assert(g.production.enabled and g.production.status=='tier_wait',g.production.status); assert(table.getn(lots)==0)
          main.tier=3; run(12); runWork(12); assert(ordered('t3')>=4 and g.sent>=1,'sent '..g.sent)
        ''')


class SkipTests(Base):
    def test_a_squad_nobody_can_make_is_skipped(self):
        self.runlua('''
          main=fac(100,200,200,2); g=start(main,'tank:3','t3:5','heavy:3'); run(4); enable(g); runWork(80)
          assert(g.sent>=6,'sent '..g.sent); assert(ordered('t3')==0)
          assert(math.abs(ordered('tank')-ordered('heavy'))<=3,ordered('tank')..' '..ordered('heavy'))
          assert(logCount('event=squad_skipped')==1,'log lines: '..logCount('event=squad_skipped'))
          main.tier=3; runWork(60); assert(ordered('t3')>=5,'the skipped squad comes back')
        ''')

    def test_a_list_without_a_possible_squad_stands_still(self):
        # The owner's case: two T3 squads and a T2 factory. No turning round, no orders, no log.
        self.runlua('''
          main=fac(100,200,200,2); g=start(main,'t3:5','t3:7 shield3:1'); run(4); enable(g); run(3)
          local revision,index,lines,activated=g.revision,g.planIndex,table.getn(logs),0
          local activate=rt.Activate; rt.Activate=function(self,x) activated=activated+1; return activate(self,x) end
          local worked,can=0,rt.RootCan; rt.RootCan=function(self,x) worked=worked+1; return can(self,x) end
          asked=0; run(300)                                      -- five minutes
          assert(worked<=31,'checks: '..worked)
          assert(activated==0,'activated '..activated); assert(g.planIndex==index and g.planRepeat==1 and g.revision==revision)
          assert(table.getn(lots)==0 and g.production.status=='tier_wait' and not g.fault)
          assert(asked<=30*2,'engine calls in 300 s: '..asked)
          assert(logCount('event=squad_waits')==1)
          local t3=rt:Snapshot(1).fill; assert(t3.wait and t3.lacks=='T3',tostring(t3.lacks))
          main.tier=3; run(12); runWork(20); assert(g.sent>=1,'starts by itself')
        ''')

    def test_the_check_is_rare_for_many_groups(self):
        self.runlua('''
          for i=1,12 do local f=fac(100+i,200+i*30,200,2); start(f,'t3:5','t3:6') end
          run(3); asked=0; run(100); assert(asked<=12*11,'engine calls in 100 s: '..asked)
        ''')

    def test_the_skipped_squad_gets_its_turn_back_before_the_next_is_started(self):
        self.runlua('''
          main=fac(100,200,200,2); g=start(main,'t3:5','tank:3'); run(4); assert(g.planIndex==2 and g.fill.from==1)
          main.tier=3; run(11); assert(g.planIndex==1 and not g.fill); expect(now3(g),'t3:5')
        ''')

    def test_a_single_run_waits_for_the_last_squad(self):
        self.runlua('''
          main=fac(100,200,200,1); g=start(main,'tank:2','t3:2'); g.cycleList=false; run(4); enable(g); runWork(20)
          assert(g.sent==1 and g.planIndex==2 and not g.completed and g.fill.wait)
          main.tier=3; run(12); runWork(20); assert(g.sent==2 and g.completed)
        ''')


class PlanAheadTests(Base):
    def test_a_t1_factory_plans_t2_and_t3_of_its_own_line(self):
        self.runlua('''
          main=fac(100,200,200,1); g=start(main,'tank:3')
          expect(table.concat(rt:Future(g),','),'heavy,shield2,shield3,t3')
          expect(table.concat(rt:Catalogue(g),','),'arty,engineer,scout,tank')
          expect(rt:SavePlans(g,{squad('tank:2 t3:8')},true).key,'plans_saved')
          -- the ship is not of this layer, `plane` is built by no factory of this line
          for _,bp in ipairs({'ship','plane'}) do expect(rt:SavePlans(g,{squad(bp..':1')},true).key,'plan_not_buildable') end
          rt.current[1]=g; expect(table.concat(rt:Snapshot(1).future,','),'heavy,shield2,shield3,t3')
        ''')

    def test_a_support_factory_without_hq_still_plans_its_level(self):
        self.runlua('''
          main=fac(100,200,200,3); main.ability=1; g=start(main,'tank:3 t3:1')
          expect(table.concat(rt:Future(g),','),'heavy,shield2,shield3,t3')
          assert(rt:Planned(g,'t3')); main.ability=nil; g.buildCache=nil; expect(table.concat(rt:Future(g),','),'')
        ''')

    def test_units_switched_off_in_the_lobby_are_not_offered(self):
        self.runlua('''
          local base=import
          function import(path)
            if path=='/lua/game.lua' then return {IsRestricted=function(bp,army) return bp=='t3' and army==1 end} end
            return base(path)
          end
          main=fac(100,200,200,1); assert(rt:Configure(1,main)); g=rt.current[1]
          expect(table.concat(rt:Future(g),','),'heavy,shield2,shield3')
          expect(rt:SavePlans(g,{squad('tank:1 t3:1')},true).key,'plan_not_buildable')
        ''')

    def test_a_saved_unit_can_be_saved_again(self):
        # The group went over to a factory that will never build it: the plan stays editable.
        self.runlua('''
          main=fac(100,200,200,3); g=start(main,'tank:3 t3:1'); __blueprints.fac3.Economy.BuildableCategory={'NOTHING'}
          main.ability=1; g.buildCache=nil; expect(rt:SavePlans(g,{squad('tank:4 t3:1')},true).key,'plans_saved')
        ''')

    def test_a_route_for_the_same_plan_is_taken_at_once(self):
        self.runlua('''
          main=fac(100,200,200,2); g=start(main,'tank:2 heavy:6 t3:2'); g.confirmedRoute=nil; g.lastRoute=nil
          run(4); enable(g); runWork(4); assert(table.getn(g.units)>0)
          rt.Route=function() return {} end
          expect(rt:SavePlans(g,{squad('tank:2 heavy:6 t3:2')}).key,'plans_saved')
          expect(rt:SavePlans(g,{squad('tank:3 heavy:6 t3:2')}).key,'plans_pending')
        ''')


class HQTests(Base):
    """HQ technology belongs to the player's army, not to the assist chain."""

    def test_an_outside_hq_unlocks_only_its_own_layer_and_tier(self):
        self.runlua('''
          clearHQCounts(1)
          main=fac(100,200,200,3,1,true)       -- T3 Support, UEF land
          outside=fac(900,400,400,2)           -- T2 HQ, deliberately not in g
          setHQCount(1,'UEF','AIR','TECH3',1)  -- air HQ must not unlock land
          g=start(main,'tank:2 heavy:6 t3:2')
          run(4)
          assert(not has(g,outside),'the outside HQ is not a group member')
          assert(rt:Buildable(g,'tank') and not rt:Buildable(g,'heavy') and not rt:Buildable(g,'t3'))
          expect(now3(g),'tank:10')
          setHQCount(1,'UEF','LAND','TECH2',1)
          run(12)
          assert(rt:Buildable(g,'heavy') and not rt:Buildable(g,'t3'))
          expect(now3(g),'tank:4 heavy:6')
          setHQCount(1,'UEF','LAND','TECH3',1)
          run(12)
          assert(rt:Buildable(g,'t3'))
          expect(now3(g),'tank:2 heavy:6 t3:2')
        ''')

    def test_a_t3_support_with_only_a_t2_hq_cannot_lead_with_t3(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          setHQCount(1,'UEF','LAND','TECH2',1)
          g=start(support,'tank:2 heavy:6 t3:2')
          local able,lacks,covered=rt:CanBuildPlans(g,support)
          assert(able and covered==8 and lacks=='t3','able='..tostring(able)..' covered='..tostring(covered)..' lacks='..tostring(lacks))
          assert(not rt:Buildable(g,'t3') and rt:Buildable(g,'heavy'))
          setHQCount(1,'UEF','LAND','TECH3',1)
          able,lacks,covered=rt:CanBuildPlans(g,support)
          assert(able and covered==10 and not lacks,'T3 HQ must unlock the whole plan')
        ''')

    def test_no_hq_leaves_only_t1_mobile_units(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          g=start(support,'tank:2 heavy:6 t3:2')
          assert(rt:Buildable(g,'tank') and not rt:Buildable(g,'heavy') and not rt:Buildable(g,'t3'))
          expect(now3(g),'tank:10')
        ''')

    def test_hq_change_invalidates_cached_answers_without_a_manual_reset(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          g=start(support,'tank:2 heavy:6 t3:2')
          assert(rt:Buildable(g,'tank') and not rt:Buildable(g,'heavy') and not rt:Buildable(g,'t3'))
          local oldCache=g.buildCache
          setHQCount(1,'UEF','LAND','TECH2',1)
          -- No tick advance and no manual cache reset: the ledger callback and
          -- this read can happen in the same simulation tick.
          assert(rt:Buildable(g,'heavy'),'T2 HQ did not unlock cached T2')
          assert(g.buildCache~=oldCache,'HQ change left the old build cache')
          assert(not rt:Buildable(g,'t3'),'T2 HQ unlocked T3')
          setHQCount(1,'UEF','LAND','TECH3',1)
          now=now+1
          assert(rt:Buildable(g,'t3'),'T3 HQ did not unlock cached T3')
          setHQCount(1,'UEF','LAND','TECH3',0)
          now=now+1
          assert(not rt:Buildable(g,'t3'),'losing T3 HQ left a stale allow answer')
          assert(rt:Buildable(g,'heavy'),'losing T3 HQ must not remove T2 HQ')
        ''')

    def test_hq_upgrade_and_destruction_invalidate_within_the_cache_window(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          hq=fac(900,400,400,2) -- a completed T2 HQ outside the group
          g=start(support,'tank:2 heavy:6 t3:2')
          assert(not rt:Buildable(g,'heavy'))
          hq.tier=3
          setHQCount(1,'UEF','LAND','TECH3',1) -- FAF AddHQ on completed upgrade
          now=now+1
          assert(rt:Buildable(g,'t3'),'HQ upgrade was hidden by the cache')
          setHQCount(1,'UEF','LAND','TECH3',0) -- FAF RemoveHQ on destruction
          now=now+1
          assert(not rt:Buildable(g,'t3'),'HQ destruction was hidden by the cache')
          assert(not rt:Buildable(g,'heavy'),'no HQ must restrict T2 again')
        ''')

    def test_engineers_keep_the_faf_cross_layer_exception(self):
        self.runlua('''
          clearHQCounts(1)
          addEngineer('engineer2',2); addEngineer('engineer3',3)
          support=fac(100,200,200,3,1,true)
          setHQCount(1,'UEF','AIR','TECH3',1)
          g=start(support,'engineer:1 engineer2:1 engineer3:1 t3:1')
          assert(rt:Buildable(g,'engineer2') and rt:Buildable(g,'engineer3'))
          assert(not rt:Buildable(g,'t3'),'an air HQ does not make land combat T3')
        ''')

    def test_cross_layer_exception_requires_the_construction_category(self):
        self.runlua('''
          clearHQCounts(1)
          addEngineer('engineer2',2)
          __blueprints.engineer2.CategoriesHash.CONSTRUCTION=nil
          support=fac(100,200,200,3,1,true)
          setHQCount(1,'UEF','AIR','TECH3',1)
          g=start(support,'tank:1')
          assert(not rt:Buildable(g,'engineer2'),
            'ENGINEER without CONSTRUCTION must not receive the FAF exception')
        ''')

    def test_hq_does_not_override_the_factory_own_refusal(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          support.ability=1
          g=start(support,'tank:1')
          assert(not rt:Buildable(g,'heavy'))
          setHQCount(1,'UEF','LAND','TECH3',1)
          now=now+1
          assert(not rt:Buildable(g,'heavy'),
            'an HQ ledger entry must not invent a capability the factory refused')
        ''')

    def test_an_unknown_hq_counter_does_not_become_a_new_refusal(self):
        self.runlua('''
          clearHQCounts(1)
          ArmyBrains[1].ResearchFactories=nil
          ArmyBrains[1].CountHQs=function(self,faction,layer,tech)
            if tech=='TECH3' then return nil end
            return 0
          end
          ArmyBrains[1].CountHQsAllLayers=function(self,faction,tech) return nil end
          support=fac(100,200,200,3,1,true)
          g=start(support,'tank:1')
          -- T3 is unknown, so a T2 HQ read of zero cannot prove that T2 combat
          -- units are forbidden.  The factory's own answer is retained.
          assert(rt:Buildable(g,'heavy'))
        ''')

    def test_partial_any_layer_counters_do_not_invent_a_refusal(self):
        self.runlua('''
          clearHQCounts(1)
          addEngineer('engineer2',2)
          ArmyBrains[1].ResearchFactories=nil
          ArmyBrains[1].CountHQsAllLayers=nil
          ArmyBrains[1].CountHQs=function(self,faction,layer,tech)
            if layer=='AIR' and tech=='TECH3' then return nil end
            return 0
          end
          support=fac(100,200,200,3,1,true)
          g=start(support,'engineer2:1')
          -- LAND and NAVAL are known zero, AIR is unknown.  A partial sum of
          -- zero must not revoke the factory's own answer for a construction unit.
          assert(rt:Buildable(g,'engineer2'))
          ArmyBrains[1].CountHQs=function(self,faction,layer,tech)
            if layer=='AIR' and tech=='TECH3' then return 1 end
            if layer=='NAVAL' and tech=='TECH3' then return nil end
            return 0
          end
          assert(rt:Buildable(g,'engineer2'),'a known positive HQ must allow the exception')
        ''')

    def test_catalogue_and_future_follow_hq_without_a_manual_reset(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          g=start(support,'tank:1')
          local function listed(list,bp)
            for _,item in ipairs(list) do if item==bp then return true end end
            return false
          end
          local catalogue=rt:Catalogue(g); local future=rt:Future(g)
          assert(not listed(catalogue,'heavy') and listed(future,'heavy'))
          setHQCount(1,'UEF','LAND','TECH2',1)
          catalogue=rt:Catalogue(g); future=rt:Future(g)
          assert(listed(catalogue,'heavy') and not listed(catalogue,'t3'))
          assert(not listed(future,'heavy') and listed(future,'t3'))
          setHQCount(1,'UEF','LAND','TECH3',1)
          catalogue=rt:Catalogue(g); future=rt:Future(g)
          assert(listed(catalogue,'t3') and not listed(future,'t3'))
          setHQCount(1,'UEF','LAND','TECH3',0)
          catalogue=rt:Catalogue(g); future=rt:Future(g)
          assert(not listed(catalogue,'t3') and listed(future,'t3'))
        ''')


    def test_production_never_orders_t3_without_a_t3_hq(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          setHQCount(1,'UEF','LAND','TECH2',1)
          g=start(support,'tank:2 heavy:6 t3:2'); run(4); enable(g); runWork(50)
          assert(ordered('t3')==0,'ordered forbidden T3: '..ordered('t3'))
          assert(ordered('heavy')>=6 and g.sent>=1,'T2 production did not continue')
          expect(now3(g),'tank:4 heavy:6')
        ''')

    def test_an_outside_t3_hq_starts_a_waiting_group(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          outside=fac(900,400,400,3)
          g=start(support,'t3:4'); run(4); enable(g); run(3)
          assert(g.production.status=='tier_wait' and ordered('t3')==0)
          setHQCount(1,'UEF','LAND','TECH3',1)
          run(12); runWork(25)
          assert(not has(g,outside),'the HQ remains outside the group')
          assert(ordered('t3')>=4 and g.sent>=1,'ordered='..ordered('t3')..' sent='..tostring(g.sent))
        ''')


    def test_a_t3_support_can_lead_but_only_builds_the_hq_tier(self):
        self.runlua('''
          clearHQCounts(1)
          root=fac(100,200,200,1)
          support=fac(120,240,200,3,1,true)
          setHQCount(1,'UEF','LAND','TECH2',1)
          g=start(root,'tank:2 heavy:6 t3:2'); support.guard=root; run(4)
          assert(has(g,support),'the support is a helper')
          g.leadCheck=true; run(8)
          assert(g.root==support,'the better effective producer must lead between squads')
          local able,lacks,covered=rt:CanBuildPlans(g,support)
          assert(able and covered==8 and lacks=='t3','covered='..tostring(covered)..' lacks='..tostring(lacks))
          assert(not rt:Buildable(g,'t3') and rt:Buildable(g,'heavy'))
        ''')


    def test_another_army_or_faction_hq_does_not_unlock_it(self):
        self.runlua('''
          clearHQCounts(1); clearHQCounts(2)
          support=fac(100,200,200,3,1,true)
          setHQCount(2,'UEF','LAND','TECH3',1)
          setHQCount(1,'AEON','LAND','TECH3',1)
          g=start(support,'tank:2 heavy:6 t3:2')
          assert(not rt:Buildable(g,'heavy') and not rt:Buildable(g,'t3'))
          setHQCount(1,'UEF','LAND','TECH2',1)
          assert(rt:Buildable(g,'heavy') and not rt:Buildable(g,'t3'))
        ''')


    def test_catalogue_reads_the_hq_ledger_only_once_per_cache(self):
        self.runlua('''
          clearHQCounts(1)
          support=fac(100,200,200,3,1,true)
          setHQCount(1,'UEF','LAND','TECH2',1)
          g=start(support,'tank:2 heavy:6 t3:2')
          g.buildCache=nil; g.hqContext=nil; hqCalls=0
          rt:Catalogue(g); local first=hqCalls
          rt:Catalogue(g)
          assert(first<=10,'HQ reads for one catalogue: '..first)
          assert(hqCalls==first,'the second catalogue reread HQ: '..first..' -> '..hqCalls)
        ''')


class LeadTests(Base):
    """The successor need not build everything now, so a better factory leads later."""
    LOST = '''
      main=fac(100,200,200,3); a=fac(120,240,200,1)
      g=start(main,'tank:2 heavy:6 t3:2'); a.guard=main; run(4); assert(has(g,a)); enable(g); runWork(3)
      kill(main); run(4); assert(g.root==a,'the T1 helper leads')
    '''

    def test_a_t1_helper_goes_on_with_t1(self):
        self.runlua(self.LOST + '''
          runWork(60); assert(g.sent>=2 and not g.fault,'sent '..g.sent); expect(now3(g),'tank:10')
        ''')

    def test_the_rebuilt_factory_leads_from_the_next_squad(self):
        self.runlua(self.LOST + '''
          back=fac(300,200,200,3); runWork(3); assert(has(g,back) and g.root==a,'it helps first')
          local before=ordered('t3'); runWork(60)
          assert(g.root==back,'it builds more of the plan'); expect(now3(g),'tank:2 heavy:6 t3:2')
          assert(back.guard==nil and a.guard==back and has(g,a),'the former main factory helps')
          assert(ordered('t3')>before and logCount('event=lead_change')==1)
        ''')

    def test_an_equal_factory_only_helps(self):
        self.runlua('''
          main=fac(100,200,200,3); a=fac(120,240,200,3); g=start(main,'tank:2 t3:2'); a.guard=main; run(4); enable(g); runWork(2)
          kill(main); run(4); assert(g.root==a); back=fac(300,200,200,3); runWork(60)
          assert(g.root==a and back.guard==a and logCount('event=lead_change')==0 and table.getn(cleared)==0 or g.root==a,'the successor stays')
          assert(logCount('event=lead_change')==0)
        ''')

    def test_the_other_helpers_go_over_to_the_new_main_factory(self):
        self.runlua('''
          main=fac(100,200,200,3); a=fac(120,240,200,1); b=fac(110,280,200,1)
          g=start(main,'tank:2 heavy:6 t3:2'); a.guard=main; b.guard=main; run(4); assert(has(g,a) and has(g,b)); enable(g); runWork(3)
          kill(main); run(6); assert(g.root==b,'the smaller id leads'); runWork(4)
          back=fac(300,200,200,3); runWork(80); assert(g.root==back and logCount('event=lead_change')==1)
          assert(a.guard==back and b.guard==back and has(g,a) and has(g,b) and not logHas('event=helper_released'))
        ''')

    def test_an_upgraded_helper_leads_and_the_route_stays(self):
        self.runlua('''
          main=fac(100,200,200,1); a=fac(120,240,200,1); g=start(main,'tank:2 heavy:4'); a.guard=main; run(4); enable(g); runWork(6)
          local route=text and table.getn(rt:Route(g)); assert(route==2)
          upgradeStart(a,777); runWork(1); a=upgradeEnd(a); runWork(40)
          assert(g.root==a and main.guard==a and table.getn(rt:Route(g))==2,'route '..table.getn(rt:Route(g))); expect(now3(g),'tank:2 heavy:4')
        ''')

    def test_a_waiting_group_finds_the_better_helper(self):
        self.runlua('''
          main=fac(100,200,200,1); a=fac(120,240,200,3); a.guard=main; g=start(main,'t3:4'); run(4); assert(has(g,a)); enable(g)
          run(30); assert(g.root==a,'the T3 helper leads'); runWork(20); assert(g.sent>=1)
        ''')

    def test_nobody_at_work_is_taken_off(self):
        # IssueClearCommands wipes the queue of a helper, so one sign of work is enough to wait.
        for sign in ("back.q={{commandType=7,blueprintId='tank'}}", 'back.busy=true', "a.q={{commandType=2}}",
                     'g.production.issued={tank=1}', 'g.production.active={[{}]="tank"}',
                     "g.production.waiting='tank'", "g.production.blocked='queue_unknown'"):
            with self.subTest(sign=sign):
                self.setUp()
                self.runlua(self.LOST + '''
                  back=fac(300,200,200,3); runWork(4); assert(has(g,back) and g.root==a)
                  g.production.issued={}; g.production.active={}; g.production.waiting=nil; g.production.blocked=nil
                  for _,f in ipairs({a,back}) do f.native={}; f.job=nil; f.q={} end
                  g.handover=nil; for _,r in ipairs(g.factories) do r.standby=nil; r.joining=nil end; back.guard=a; cleared={}
                  function check() g.leadCheck=true; rt:CheckLead(g); return g.handover~=nil end
                ''')
                self.runlua(sign + "; assert(not check(),'taken off'); assert(table.getn(cleared)==0)")
        self.setUp()
        self.runlua(self.LOST + '''
          back=fac(300,200,200,3); runWork(4); g.production.issued={}; g.production.active={}; g.production.waiting=nil; g.production.blocked=nil
          for _,f in ipairs({a,back}) do f.native={}; f.job=nil; f.q={} end; g.leadCheck=true; g.handover=nil; rt:CheckLead(g); assert(g.handover,'at rest it changes')
        ''')

    def test_the_route_survives_the_change_without_a_new_reading(self):
        self.runlua(self.LOST + '''
          back=fac(300,200,200,3); runWork(3); assert(table.getn(rt:Route(g))==2)
          for i=1,80 do run(1); if g.handover then break end; work() end
          assert(g.handover and g.lastRoute); g.confirmedRoute=nil; g.nativeRouteCache=nil; g.exitRoute=nil
          run(3); assert(g.root==back and table.getn(rt:Route(g))==2,'route lost')
        ''')

    def test_a_change_called_off_sends_the_other_helpers_back(self):
        self.runlua('''
          main=fac(100,200,200,3); a=fac(120,240,200,1); b=fac(110,280,200,1)
          g=start(main,'tank:2 heavy:6 t3:2'); a.guard=main; b.guard=main; run(4); enable(g); runWork(3)
          kill(main); run(6); assert(g.root==b); runWork(4); back=fac(300,200,200,3); runWork(3); assert(has(g,back))
          for i=1,80 do run(1); if g.handover then break end; work() end
          assert(g.handover); engine(); assert(a.guard==nil); kill(back); run(6)
          assert(not g.handover and g.root==b and a.guard==b and has(g,a),'the helper is back'); runWork(20); assert(not g.fault)
        ''')

    def test_the_former_main_factory_can_lead_again(self):
        self.runlua(self.LOST + '''
          back=fac(300,200,200,3); runWork(60); assert(g.root==back and rt.productionLocks[a]==nil and rt.productionLocks[back]==g.production)
          kill(back); run(5); assert(g.root==a and a.guard==nil); runWork(30); assert(not g.fault and rt.productionLocks[a]==g.production)
        ''')

    def test_the_players_order_during_the_change_wins(self):
        self.runlua(self.LOST + '''
          back=fac(300,200,200,3); runWork(3); assert(has(g,back))
          for i=1,80 do run(1); if g.handover then break end; work() end
          assert(g.handover and g.handover.lead.object==back); other=fac(130,500,500,1); back.guard=other; run(3)
          assert(not g.handover and g.root==a and not has(g,back)); runWork(20); assert(not g.fault)
        ''')

    def test_a_guard_the_engine_does_not_drop(self):
        self.runlua(self.LOST + '''
          function IssueClearCommands() end
          back=fac(300,200,200,3); runWork(60); assert(g.root==a and has(g,back) and logCount('event=lead_refused')==1)
          assert(not g.handover and g.sent>=1 and not g.fault)
        ''')

    def test_the_new_main_factory_dies_during_the_change(self):
        self.runlua(self.LOST + '''
          back=fac(300,200,200,3); runWork(3)
          for i=1,80 do run(1); if g.handover then break end; work() end
          assert(g.handover); kill(back); run(3); assert(not g.handover and g.root==a); runWork(30); assert(not g.fault and g.sent>=1)
        ''')

    def test_the_main_factory_dies_during_the_change(self):
        self.runlua(self.LOST + '''
          back=fac(300,200,200,3); runWork(3)
          for i=1,80 do run(1); if g.handover then break end; work() end
          assert(g.handover); kill(a); run(4); assert(not g.handover and g.root==back); runWork(30); assert(not g.fault)
        ''')


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class Lua50Tests(unittest.TestCase):
    """The game runs Lua 5.0, the other tests 5.1."""

    def test_skip_fill_and_change_of_the_main_factory(self):
        source = Path(fixture.__file__).read_text(encoding='utf-8')
        world = re.search(r"self\.lua\.execute\(\'\'\'(.*?)\'\'\'\)", source, re.S).group(1)
        lua = MOD133 / 'lua'
        name = re.search(r'PSGChainDiagnostics\d+', (lua / 'runtime.lua').read_text(encoding='utf-8')).group(0)
        composition = re.search(r'PSGComposition\d+', (lua / 'runtime.lua').read_text(encoding='utf-8')).group(0)
        text = f"""
          {name}=assert(loadfile([[{lua}/chain_diagnostics.lua]]))()
          L=assert(loadfile([[{lua}/localization.lua]]))()
          PSGSuccession131=assert(loadfile([[{lua}/succession.lua]]))()
          {composition}=assert(loadfile([[{lua}/composition.lua]]))()
          PSGComposition133={composition}
          Runtime=assert(loadfile([[{lua}/runtime.lua]]))()
          {world}
          {v127.WORLD}
          {model.ENGINE}
          {TIERS}
          main=fac(100,200,200,3); a=fac(120,240,200,2); g=start(main,'tank:2 heavy:6 t3:2','t3:4')
          a.guard=main; run(4); enable(g); runWork(3); expect(table.concat(rt:Future(g),','),'')
          kill(main); run(4); assert(g.root==a); runWork(40); expect(now3(g),'tank:4 heavy:6')
          assert(g.sent>1 and logHas('event=squad_skipped') and not g.fault); expect(table.concat(rt:Future(g),','),'shield3,t3')
          back=fac(300,200,200,3); runWork(80); assert(g.root==back and a.guard==back and ordered('t3')>4 and not g.fault)
          assert(rt:Snapshot(1)); print('cycle ok')
          clearHQCounts(1)
          support=fac(500,200,200,3,1,true); g=start(support,'tank:2 heavy:6 t3:2')
          assert(not rt:Buildable(g,'heavy'))
          setHQCount(1,'UEF','LAND','TECH2',1)
          assert(rt:Buildable(g,'heavy') and not rt:Buildable(g,'t3'))
          setHQCount(1,'UEF','LAND','TECH3',1)
          assert(rt:Buildable(g,'t3'))
          setHQCount(1,'UEF','LAND','TECH3',0)
          assert(not rt:Buildable(g,'t3'))
          print('hq cache ok')
        """
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case.lua'
            path.write_text(text, encoding='utf-8')
            result = subprocess.run([os.environ['LUA50'], str(path)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout[-2000:])
        self.assertIn('cycle ok', result.stdout)
        self.assertIn('hq cache ok', result.stdout)


if __name__ == '__main__':
    unittest.main()
