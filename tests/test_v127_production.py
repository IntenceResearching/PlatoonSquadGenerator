"""v127: carriers launch the squad's own planes; the factory queue settles latches.

game_28306922: 345 snapshots of blocked=unknown_result. In 292 the orders were
still in the factory queue, in 50 nothing was waited for, in 3 the factory had
dropped the request. The mock models the queue count, not the engine.
"""
import unittest

import test_playtest_runtime as fixture
from v127_fixture import boot

CARRIER = '''
  function runThreads()
    local list=threads; threads={}
    for _,fn in ipairs(list) do
      local co=coroutine.create(fn)
      while coroutine.status(co)~='dead' do assert(coroutine.resume(co)) end
    end
  end
  function carrier(id)
    local s=make(id,false); s.EntityId=id; s.pos={20,0,20}; s.naval=true; s.land=false
    s.stats={AutoDeploy=0}; s.log={}; s.cargo={}
    function s:GetBlueprint() return {BlueprintId='carrier',General={StatToggles={AutoDeploy=true}}} end
    function s:GetStat(k,d) return {Value=self.stats[k] or d} end
    function s:UpdateStat(k,v) self.stats[k]=v; table.insert(self.log,v) end
    function s:GetCargo() return self.cargo end
    return s
  end
  -- FAF: build callbacks first, then the switch is read, in the same call.
  function finish(u)
    root:Event('built',u)
    if ship.stats.AutoDeploy~=1 then u.attached=true; table.insert(ship.cargo,u) end
  end
  function begin(bp)
    nextId=nextId+1
    local u=make(nextId,false); u.bp=bp; u.EntityId=nextId; u.air=true; u.land=false; u.pos={20,0,20}
    root:Event('start',u); return u
  end
  unloads={}
  function IssueTransportUnloadSpecific(units,category,pos)
    table.insert(unloads,{ship=units[1],category=category,pos=pos})
  end
  categories.plane='cat_plane'
  ship=carrier(77); root.Parent=ship
  g.production={enabled=true,issued={plane=2},active={},activeProducer={},issuedAt={},status='ready',issuedCalls=1}
  plan('plane',2)
  g.production.blocked=nil; g.production.issued={plane=2}
'''


class Base(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev


class CarrierTests(Base):
    def setUp(self):
        boot(self)
        self.runlua(CARRIER)

    def test_own_plane_is_launched_and_the_switch_is_put_back(self):
        self.runlua('''
          a=begin('plane'); finish(a)
          assert(not a.attached and ship.stats.AutoDeploy==1)
          runThreads()
          assert(ship.stats.AutoDeploy==0 and table.getn(ship.log)==2)
          step(30); arriveOrders(); step(10)
          assert(table.getn(moves)==1 and g.units[1].staged,'the plane joins the grid')
        ''')

    def test_plane_of_the_player_stays_inside(self):
        self.runlua('''
          g.production.issued={}
          a=begin('plane'); finish(a)
          assert(a.attached and table.getn(ship.log)==0)
        ''')

    def test_players_own_choice_is_never_overwritten(self):
        self.runlua('''
          ship.stats.AutoDeploy=1; a=begin('plane'); finish(a); runThreads()
          assert(ship.stats.AutoDeploy==1 and table.getn(ship.log)==0)
          ship.stats.AutoDeploy=0
          b=begin('plane'); finish(b); assert(ship.stats.AutoDeploy==1)
          ship.stats.AutoDeploy=0 -- switched off by the player within the tick
          ship.log={}; runThreads()
          assert(ship.stats.AutoDeploy==0 and table.getn(ship.log)==0)
        ''')

    def test_ordinary_factory_has_no_switch_to_touch(self):
        self.runlua('''
          root.Parent=nil; a=begin('plane'); root:Event('built',a)
          assert(table.getn(ship.log)==0 and not g.units[1].carrier and not g.fault)
        ''')

    def test_unload_order_only_when_every_plane_of_the_type_is_ours(self):
        self.runlua('''
          function ship:UpdateStat() end -- the switch did not work
          a=begin('plane'); finish(a); assert(a.attached)
          step(30); assert(table.getn(unloads)==1 and unloads[1].category=='cat_plane')
          stranger=make(9000,false); stranger.bp='plane'; table.insert(ship.cargo,stranger)
          step(110); assert(table.getn(unloads)==1,'a foreign plane must stay inside')
          assert(rt:Snapshot(1).carrierWait==1 and logHas('event=carrier_manual'))
          a.attached=false; step(10)
          assert(rt:Snapshot(1).carrierWait==0)
        ''')

    def test_busy_carrier_is_not_interrupted(self):
        self.runlua('''
          function ship:UpdateStat() end
          a=begin('plane'); finish(a); ship.q={{commandType=2,x=1,z=1}}
          step(30); assert(table.getn(unloads)==0 and table.getn(ship.q)==1)
        ''')


PRODUCTION = '''
  root.q={}; root.paused=false; root.PSGNativeRepeat=false
  native=0
  function root:GetNumBuildOrders() return native end
  orders={}
  function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); native=native+n end
  function IsCommandDone() return true end
  plan('tank',4)
  function start()
    native=native-1; nextId=nextId+1
    local u=make(nextId,false); u.EntityId=nextId; u.pos={30,0,20}; root:Event('start',u); return u
  end
  local r=rt:Action(1,'production_enable',{},nil,{groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
  assert(r.key=='production_started',r.key)
'''


class QueueSettlementTests(Base):
    def setUp(self):
        boot(self)
        self.runlua(PRODUCTION)

    def test_slow_order_still_in_the_queue_is_never_a_block(self):
        self.runlua('''
          step(10); assert(table.getn(orders)==1 and orders[1].count==4)
          for i=1,200 do step(10); assert(g.production.blocked==nil,tostring(g.production.blocked)) end
          assert(table.getn(orders)==1,'no duplicate order')
        ''')

    def test_block_with_a_live_order_is_lifted_without_a_new_order(self):
        self.runlua('''
          step(10); g.production.blocked='unknown_result'
          step(10); assert(g.production.blocked==nil and table.getn(orders)==1)
          assert(logHas('event=production_order_alive'))
        ''')

    def test_dropped_order_is_requested_again_once(self):
        self.runlua('''
          step(10); a=start(); root:Event('built',a); b=start(); root:Event('built',b)
          native=0 -- the factory lost the remaining two
          for i=1,100 do step(10) end
          assert(logHas('event=production_settled cause=unknown_result not_built=2'))
          assert(table.getn(orders)==2 and orders[2].count==2,'only the deficit')
          assert(g.production.blocked==nil)
        ''')

    def test_factory_that_never_starts_is_asked_a_bounded_number_of_times(self):
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}) end
          for i=1,1000 do step(10) end
          assert(table.getn(orders)==4 and g.production.blocked=='unknown_result',tostring(table.getn(orders)))
        ''')

    def test_failed_native_call_stays_blocked(self):
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp}); error('native') end
          for i=1,200 do step(10) end
          assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
        ''')

    def test_unattributed_build_is_lifted_when_the_queue_is_empty(self):
        self.runlua('''
          step(10); for i=1,4 do local u=start(); root:Event('built',u) end
          g.production.blocked='unattributed_build'
          native=2; for i=1,10 do step(10) end
          assert(g.production.blocked=='unattributed_build','orders are still queued')
          native=0; for i=1,3 do step(10) end
          assert(g.production.blocked==nil)
        ''')

    def test_unreadable_queue_changes_nothing(self):
        self.runlua('''
          step(10); g.production.blocked='unattributed_build'
          function root:GetNumBuildOrders() error('denied') end
          for i=1,50 do step(10) end
          assert(g.production.blocked=='unattributed_build' and table.getn(orders)==1)
        ''')

    def test_unit_under_construction_keeps_the_block(self):
        self.runlua('''
          step(10); a=start(); native=0
          g.production.blocked='unattributed_build'
          for i=1,20 do step(10) end
          assert(g.production.blocked=='unattributed_build')
        ''')

    def test_candidate_timeout_is_lifted_once_the_ledger_is_empty(self):
        self.runlua('''
          step(10); for i=1,4 do local u=start(); root:Event('built',u) end
          native=0; g.production.blocked='candidate_timeout'; g.production.unmatchedAt={}
          step(10); assert(g.production.blocked~='candidate_timeout',tostring(g.production.blocked))
        ''')


if __name__ == '__main__':
    unittest.main()
