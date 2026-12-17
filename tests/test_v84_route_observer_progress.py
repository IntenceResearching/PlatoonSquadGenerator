"""v84 mock regressions: validated route observations during an approach.

The tests explicitly simulate arrival; they do not model FAF movement, queue
semantics, visual height, or prove that UI observation captures every order.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84RouteObserverProgress(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]
          setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end
          factoryRouteClear()
          function observe(status, commands, stamp)
            return rt:Action(1,'native_route_observe',{},nil,
              {groupId=g.id,expectedRevision=g.revision,entityId=root.id,
               observedTick=stamp or now,status=status,commands=commands})
          end
          function patrol(id,x,y,z) return {type='Patrol',ID=id,position={x,y,z}} end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_updated_observation_during_approach_dispatches_latest_route(self):
        self.runlua('''
          a=build(root,101); b=build(root,102)
          now=20; observe('ok',{patrol(1,100,12,111)},20)
          assert(g.nativeObservation and g.nativeObservation.route[1].position[1]==100)
          now=30; rt:Tick()
          assert(g.sent==0 and a.moveTo and b.moveTo and table.getn(calls)==1)
          now=40; observe('ok',{patrol(2,200,27,222),patrol(3,300,31,333)},40)
          assert(g.nativeObservation.route[1].position[1]==200)
          drive(a); drive(b); now=41; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==3)
          assert(calls[2][1]=='patrol' and calls[2][3][1]==200 and calls[2][3][2]==27 and calls[2][3][3]==222)
          assert(calls[3][1]=='patrol' and calls[3][3][1]==300 and calls[3][3][2]==31 and calls[3][3][3]==333)
          assert(calls[2][2][1]==a and calls[2][2][2]==b)
        ''')

    def test_empty_observation_blocks_old_route_until_fresh_route_recovers(self):
        self.runlua('''
          a=build(root,101); b=build(root,102)
          now=20; observe('ok',{patrol(1,100,0,100)},20)
          now=30; rt:Tick()
          assert(a.moveTo and b.moveTo and g.sent==0 and table.getn(calls)==1)
          now=40; observe('empty',{},40)
          assert(g.nativeObservation.status=='empty')
          drive(a); drive(b); now=41; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and rt:Snapshot(1).reason=='no_route')
          now=50; observe('ok',{patrol(2,200,0,210)},50)
          now=51; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==2 and calls[2][3][1]==200 and calls[2][3][3]==210)
        ''')

    def test_fresh_sim_route_takes_priority_over_ui_sample(self):
        self.runlua('''
          a=build(root,101); b=build(root,102)
          now=20; observe('ok',{patrol(1,100,0,100)},20)
          factoryRoute({{200,0,210}})
          now=30; rt:Tick()
          assert(a.moveTo and b.moveTo and g.sent==0)
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==2 and calls[2][3][1]==200 and calls[2][3][3]==210)
        ''')

    def test_empty_sample_blocks_inherited_route_without_prior_ui_route(self):
        self.runlua('''
          a=build(root,101); b=build(root,102)
          for _,u in ipairs({a,b}) do
            u.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}}
          end
          now=20; observe('empty',{},20)
          assert(g.nativeObservation and g.nativeObservation.status=='empty')
          now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==0 and rt:Snapshot(1).reason=='no_route')
          now=40; observe('ok',{patrol(1,200,0,200)},40)
          now=41; rt:Tick(); assert(a.moveTo and b.moveTo)
          drive(a); drive(b); now=42; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==2 and calls[2][3][1]==200)
        ''')

    def test_empty_sample_is_not_inferred_from_unavailable_or_invalid_data(self):
        self.runlua('''
          a=build(root,101); b=build(root,102)
          now=20; observe('ok',{patrol(1,100,0,100)},20)
          old=g.nativeObservation
          now=30; observe('unavailable',{},30); assert(g.nativeObservation==old)
          now=40; observe('unsupported',{},40); assert(g.nativeObservation==old)
          now=50; observe('ok',{{type='Attack',ID=2,target=123,position={200,0,200}}},50)
          assert(g.nativeObservation==old)
          now=60; observe('empty',{patrol(3,300,0,300)},60); assert(g.nativeObservation==old)
          now=70; observe('empty',{},20); assert(g.nativeObservation==old)
          now=80; observe('empty',{},80); assert(g.nativeObservation.status=='empty')
          now=90; observe('ok',{patrol(4,200,0,200)},90); rt:Tick()
          assert(a.moveTo and b.moveTo); drive(a); drive(b); now=94; rt:Tick()
          assert(g.sent==1 and calls[2][3][1]==200)
        ''')

    def test_real_capture_with_only_nonroute_commands_blocks_old_route(self):
        diagnostics = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator/lua/route_diagnostics.lua'
        self.lua.globals().D = self.lua.execute(diagnostics.read_text(encoding='utf-8'))
        self.runlua('''
          a=build(root,101); b=build(root,102)
          now=20; observe('ok',{patrol(1,100,0,100)},20)
          now=30; rt:Tick(); assert(a.moveTo and b.moveTo and g.sent==0)
          uiFactory={IsDead=function() return false end, GetArmy=function() return 1 end,
            GetCommandQueue=function() return {{type='Build',ID=9}} end}
          function resolve(id) assert(id==root.id); return uiFactory end
          now=40; sample=D.CaptureFactory({entityId=root.id,tick=now},1,resolve)
          assert(sample.status=='empty' and table.getn(sample.commands)==0)
          sample.groupId=g.id; sample.expectedRevision=g.revision
          rt:Action(1,'native_route_observe',{},nil,sample)
          assert(g.nativeObservation.status=='empty')
          drive(a); drive(b); now=41; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and rt:Snapshot(1).reason=='no_route')
        ''')

    def test_live_sim_route_remains_reported_after_dispatch_then_clear_is_not_resurrected(self):
        self.runlua('''
          factoryRoute({{100,0,110},{200,0,210}})
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(a.moveTo and b.moveTo); drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and table.getn(g.units)==0 and table.getn(calls)==3)
          local route=rt:Route(g)
          assert(table.getn(route)==2 and route[1].position[1]==100 and route[2].position[3]==210)
          assert(rt:Snapshot(1).reason~='no_route')
          factoryRouteClear(); now=35
          assert(table.getn(rt:Route(g))==0 and table.getn(calls)==3)
        ''')

    def test_new_ui_observation_does_not_redirect_a_sent_batch(self):
        self.runlua('''
          a=build(root,101); b=build(root,102)
          now=20; observe('ok',{patrol(1,100,0,100)},20)
          now=30; rt:Tick()
          assert(a.moveTo and b.moveTo); drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==2)
          a.q={{commandType=10,x=333,z=444}}; now=40
          observe('ok',{patrol(2,200,0,200)},40)
          for t=41,100 do now=t; rt:Tick() end
          assert(g.sent==1 and table.getn(calls)==2 and a.q[1].commandType==10 and a.q[1].x==333)
        ''')


if __name__ == '__main__':
    unittest.main()
