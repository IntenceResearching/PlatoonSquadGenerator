"""Joint check of both mods: the real SCD Sim file and the real PSG runtime, each in its
own Lua state with its own engine mock; PSGFactoryBridge is passed through Python.
One world step is one SCD pass (5 s). A model, not the game.

    SCD_ROOT=/path/to/Supreme-Commander-Domain python tools/check_scd_bridge.py

SLICES=0 runs SCD's one-call pass instead of the ten slices used in the game.
PSG_VERSION=131 takes an earlier PSG; the default is the newest one.
"""
import os
import sys
import unittest
from pathlib import Path

SCD=os.environ.get('SCD_ROOT')
if not SCD: sys.exit('Set SCD_ROOT to a checkout of Supreme-Commander-Domain')
PSG=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(Path(SCD)/'tests')); import test_factory_variants as variants
sys.path.insert(0,str(PSG/'tests')); import test_v131_succession as psgt
MOD=PSG/'experiments'/('rally-'+os.environ.get('PSG_VERSION','132'))/'PlatoonSquadGenerator'
OFF=185  # SCD cell (15,15) <-> PSG (200,200)

SCD_SETUP=r"""
  queued,guards,rallies={}, 0, 0
  IssueBuildFactory=function(u,bp,n) table.insert(queued,bp); units=(units or 0)+n end
  IssueGuard=function() guards=guards+1 end
  IssueFactoryRallyPoint=function() rallies=rallies+1 end
  function factory(bp)
    local u=makeStructure({15,0,15},{Bp=bp}); u.Blueprint=__blueprints[bp]; u.Blueprint.BlueprintId=bp
    u.Queue={}; u.EntityId=tostring(u.EntityId)
    function u:GetCommandQueue() return self.Queue end
    function u:GetRallyPoint() return {15,0,30} end
    function u:IsUnitState(s) return s=='Upgrading' and self.UnitBeingBuilt~=nil and self.up==true end
    function u:CanBuild(w) local m={uab0102='uab0202',uab0202='uab0302'}; return m[bp]==w end
    return u
  end
  function put(...) ArmyBrains[1].Structures=arg end
  function pass(n) for _=1,n or 1 do
      for _,e in ipairs(ArmyBrains[1].Engineers) do if not e.Busy then e.Idle=true; e.Queue={} end end
      for _,s in ipairs(ArmyBrains[1].Structures) do s.Built=false end
      if SLICES then for i=0,9 do RosterTickSlice(i); if AFTER then AFTER() end end else RosterTick() end end end
  cur=factory('uab0302'); cur.Queue={{commandType=7,blueprintId='uel0303'},{commandType=7,blueprintId='uel0303'}}
  eng=makeJobEngineer({12,0,12}); eng.Buildables={uab0102=true}; eng.EntityId=tostring(eng.EntityId)
  ArmyBrains[1].Engineers={eng}; put(cur)
  function lose() cur.Dead=true; put() end
  function stand(bp) cur=factory(bp); put(cur); return cur end
"""

class World(unittest.TestCase):
    def setUp(self):
        self.psg=psgt.MainFactoryLostTests('test_successor_takes_the_group_over'); psgt.boot(self.psg,MOD)
        self.scd=variants.FactoryVariantTests().runtime()
        self.events=[]; self.logs=[]; self.at=0
        g=self.scd.globals()
        def owns(army,x,z):
            r=self.psg.lua.eval('function(a,x,z) return rt:BridgeOwns(a,x,z) end')(army,x+OFF,z+OFF)
            return r[0],r[1]
        def notify(event,army,x,z,unit=None):
            self.events.append(event); self.logs.append((self.at,event))
            assert (unit is not None)==(event=='restored')
            self.psg.lua.eval('''function(e,x,z,has) local u=nil
              if has then for _,s in ipairs(structures) do if s.pos[1]==x and s.pos[3]==z and not s.Dead then u=s end end; assert(u,'no unit') end
              assert(rt:BridgeNotify(e,x,z,u)) end''')(event,x+OFF,z+OFF,unit is not None)
        g.py_owns,g.py_notify=owns,notify
        self.scd.execute('''rawset(_G,'PSGFactoryBridge',{version=1,Owns=function(a,x,z) return py_owns(a,x,z) end,
          Notify=function(e,a,x,z,u) if u~=nil then py_notify(e,a,x,z,u) else py_notify(e,a,x,z) end end})''')
        self.scd.execute(SCD_SETUP); g.SLICES=os.environ.get('SLICES')!='0'
        self.scd.execute('WARNS={}; WARN=function(m) table.insert(WARNS,tostring(m)) end')
    def tearDown(self): self.psg.tearDown()
    def p(self,t): return self.psg.runlua(t)
    def s(self,t): return self.scd.execute(t)
    def step(self,n=1,first='psg'):
        for _ in range(n):
            self.at+=5
            if first=='psg': self.p('runWork(5)'); self.s('pass(1)')
            else: self.s('pass(1)'); self.p('runWork(5)')
    ALONE='''main=fac(100,200,200,3); g=group(main,'t3',10); run(4); enable(g); cur=main
      g.confirmedRoute={{action='patrol',position={300,0,300}}}
      g.confirmedKey=string.format('%.1f,%.1f',g.rally[1],g.rally[3]); g.confirmedTick=now
      runWork(5); squad=table.getn(g.units); assert(squad>2)'''
    WITH_HELPER='''main=fac(100,240,200,3); cur=fac(120,200,200,3); g=group(main,'t3',10); cur.guard=main; run(4)
      assert(has(g,cur)); enable(g); runWork(3)'''
    def lose(self): self.p('kill(cur)'); self.s('lose()')
    def stand(self,tier,bp): self.p(f'cur=fac({300+tier},200,200,{tier})'); self.s(f"stand('{bp}')")
    def begin_up(self,to): self.p('upgradeStart(cur,cur.id+100)'); self.s(f"cur.UnitBeingBuilt={{Dead=false,UnitId='{to}'}}; cur.up=true")
    def end_up(self,bp): self.p('cur=upgradeEnd(cur)'); self.s(f"cur.UnitBeingBuilt=nil; cur.Dead=true; stand('{bp}')")
    def ordered(self): return self.s('return Ordered()')
    def until(self,want,first='psg'):
        for _ in range(12):
            if self.ordered()==want: return
            self.step(1,first)
        self.fail('ordered '+self.ordered()+' instead of '+want)
    def climb(self,first='psg'):
        self.stand(1,'uab0102'); self.until('uab0202',first); self.begin_up('uab0202'); self.step(4,first); self.end_up('uab0202')
        self.until('uab0202,uab0302',first); self.begin_up('uab0302'); self.step(6,first)

class Scenarios(World):
    def test_main_factory_lost_and_restored(self):
        for first in ('psg','scd'):
            with self.subTest(first=first):
                self.setUp(); self.p(self.ALONE); self.step(2,first); self.lose(); self.step(3,first)
                self.assertEqual(self.events,['rebuild']); self.p("assert(rt:Snapshot(1).awaiting.key=='scd')")
                self.climb(first); self.p('assert(g.root==nil and table.getn(cur.native)==0)')
                self.end_up('uab0302'); self.step(4,first)
                self.assertEqual(self.events,['rebuild','restored'])
                self.p('assert(g.root==cur,"root"); assert(table.getn(rt:Route(g))==1); runWork(40); assert(g.sent>0 or owned(g)<=10)')
                self.assertEqual(self.s('return table.getn(queued)'),0)
    def test_helper_lost_and_restored(self):
        self.p(self.WITH_HELPER); self.step(2); self.lose(); self.step(3); self.climb(); self.end_up('uab0302'); self.step(4)
        self.assertEqual(self.events,['rebuild','restored'])
        self.p('assert(g.root==main and has(g,cur) and cur.guard==main)'); self.assertEqual(self.s('return guards'),0)
    def test_upgrade_cancelled_on_t2(self):
        self.p(self.ALONE); self.step(2); self.lose(); self.step(3); self.climb()
        self.p('upgradeCancel(cur)'); self.s('cur.UnitBeingBuilt=nil; cur.up=false'); self.step(6)
        self.assertEqual(self.events,['rebuild','cancelled'])
        self.assertEqual(self.ordered(),'uab0202,uab0302')
        self.p("assert(g.root==nil and table.getn(cur.native)==0 and rt:Snapshot(1).awaiting.key=='released',rt:Snapshot(1).awaiting.key)")
        self.step(10); self.assertEqual(self.ordered(),'uab0202,uab0302')
    @unittest.skipIf(os.environ.get('SLICES')=='0','needs the half-second slices')
    def test_upgrade_cancelled_within_one_pass(self):
        self.p(self.ALONE); self.step(2); self.lose(); self.step(3); self.stand(1,'uab0102')
        self.s("""local n=0; AFTER=function() if Ordered()=='' then return end; n=n+1
          if n==1 then cur.UnitBeingBuilt={Dead=false,UnitId='uab0202'}; cur.up=true
          elseif n==3 then cur.UnitBeingBuilt=nil; cur.up=false end end""")
        self.until('uab0202'); self.p('upgradeStart(cur,cur.id+100); upgradeCancel(cur)'); self.step(20)
        self.assertEqual(self.ordered(),'uab0202'); self.assertEqual(self.events,['rebuild','cancelled'])
        self.p("assert(g.root==nil and rt:Snapshot(1).awaiting.key=='released',rt:Snapshot(1).awaiting.key)")
    def test_production_off(self):
        self.p(self.ALONE); self.step(2); self.p("sent(g,'production_disable')"); self.lose(); self.step(3); self.climb(); self.end_up('uab0302'); self.step(4)
        self.assertEqual(self.events,['rebuild','restored']); self.assertEqual(self.s('return units'),2)
        self.p('runWork(10); assert(g.root==cur)')
    def demolish(self,instant):
        self.p(self.ALONE); self.step(2)
        if instant: self.s('MarkOwnerSelfDestruct({cur},true)')
        else: self.s('MarkOwnerSelfDestruct({cur}); cur.SelfDestructThread=true')
        self.lose(); self.step(4)
        self.assertEqual(self.events,['cancelled'])
        self.p("assert(rt:Snapshot(1).awaiting.key~='scd' and table.getn(g.sites)==0)")
    def test_owner_demolition_countdown(self): self.demolish(False)
    def test_owner_demolition_instant(self): self.demolish(True)
    def test_owner_reclaim(self):
        self.p(self.ALONE); self.step(2)
        self.s("eng.Busy=true; eng.Idle=false; eng.EntityBeingReclaimed=cur; eng.IsUnitState=function(_,s) return s=='Reclaiming' end; pass(1)")
        self.lose(); self.s("eng.Busy=false; eng.EntityBeingReclaimed=nil; eng.IsUnitState=function() return false end"); self.step(4)
        self.assertEqual(self.events,['cancelled'])
    def test_cold_domain(self):
        self.p(self.ALONE); self.step(2); self.lose(); self.step(3)
        self.s('ToggleDomainActivityAt({Position={15,0,15}})'); self.step(2); self.assertEqual(self.events,['rebuild','released'])
        self.stand(3,'uab0302'); self.step(2); self.p('assert(g.root==cur)')
    def test_domain_removed(self):
        self.p(self.ALONE); self.step(2); self.lose(); self.step(3)
        self.s('RemoveAtPosition({Position={15,0,15}})'); self.assertEqual(self.events,['rebuild','released'])
        self.stand(3,'uab0302'); self.p('runWork(4); assert(g.root==cur)')
    def test_lost_again_while_climbing(self):
        self.p(self.ALONE); self.step(2); self.lose(); self.step(3); self.stand(1,'uab0102'); self.until('uab0202'); self.lose(); self.step(3)
        self.assertEqual(self.events,['rebuild']); self.s('upgradeCalls={}'); self.climb(); self.end_up('uab0302'); self.step(4)
        self.assertEqual(self.events,['rebuild','restored']); self.p('assert(g.root==cur)')
    def test_bridge_error_leaves_both_mods_working(self):
        self.p(self.ALONE); self.step(2); self.s("PSGFactoryBridge.Owns=function() error('boom') end; PSGFactoryBridge.Notify=function() error('boom') end")
        self.lose(); self.step(3); self.climb(); self.end_up('uab0302'); self.step(4)
        self.assertEqual(self.events,[]); self.assertEqual(self.s('return units'),2)      # SCD acts as without PSG
        self.p('runWork(10); assert(g.root==cur)')                                        # PSG finds the factory itself
    # v132: a T1 or T2 factory could already make the group's squads, so PSG must keep its
    # hands off the factory while SCD brings it up, and take it as it is when SCD gives up.
    MIXED="LEVEL={tank=1,heavy=2,t3=3}; rt:SavePlans(g,{{items={{blueprint='tank',count=2},{blueprint='heavy',count=4},{blueprint='t3',count=4}},repeats=1}},true)"
    def mixed(self):
        self.p(self.ALONE)
        self.p("""local make=fac
          function fac(...) local f=make(unpack(arg)); f.CanBuild=function(x,bp) if x.Dead then error('destroyed') end; return (({tank=1,heavy=2,t3=3})[bp] or 9)<=x.tier end; return f end
          main.CanBuild=function(x,bp) if x.Dead then error('destroyed') end; return (({tank=1,heavy=2,t3=3})[bp] or 9)<=x.tier end""")
        self.p(self.MIXED); self.step(2); self.lose(); self.step(3)
    @unittest.skipIf(MOD.parent.name=='rally-131','v132 rule')
    def test_a_mixed_plan_waits_for_scd(self):
        self.mixed(); self.climb(); self.p('assert(g.root==nil and table.getn(cur.native)==0,"PSG used a factory SCD is raising")')
        self.end_up('uab0302'); self.step(4); self.assertEqual(self.events,['rebuild','restored'])
        self.p('assert(g.root==cur and not (g.fill and g.fill.wait))')
    @unittest.skipIf(MOD.parent.name=='rally-131','v132 rule')
    def test_a_mixed_plan_after_scd_gave_up_starts_by_the_players_button(self):
        self.mixed(); self.climb(); self.p('upgradeCancel(cur)'); self.s('cur.UnitBeingBuilt=nil; cur.up=false'); self.step(8)
        self.assertEqual(self.events,['rebuild','cancelled'])     # the contract: PSG forgets this place
        self.p("assert(g.root==nil and table.getn(cur.native)==0)")
        self.p("assert(rt:AssignRoot(g,cur).key=='assigned' and g.root==cur,'T2 is accepted'); runWork(60); assert(g.sent>0,'sent '..g.sent)")
    def test_no_psg(self):
        self.s("PSGFactoryBridge=nil"); self.step(2); self.s('lose()'); self.step(3)
        self.assertEqual(self.events,[]); self.climb(); self.end_up('uab0302'); self.step(4); self.assertEqual(self.s('return units'),2)
    def test_foreign_factory(self):
        self.p('main=fac(100,240,240,3); g=group(main,"t3",10); run(4); enable(g); cur=fac(120,200,200,3); run(2)')
        self.step(2); self.lose(); self.step(3); self.climb(); self.end_up('uab0302'); self.step(4)
        self.assertEqual(self.events,['rebuild','restored']); self.assertEqual(self.s('return units'),2)
        self.p('assert(g.root==main and not has(g,cur) and cur.guard==nil)')
if __name__=='__main__': unittest.main()
