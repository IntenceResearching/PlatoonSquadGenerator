"""Mock checks of estimated rally radius vs physical/playable rectangles.

These do not prove the engine's eventual formation footprint or movement.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84PlayableBoundsTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          ScenarioInfo.size={50,50}; ScenarioInfo.PlayableArea={0,0,50,50}
          ScenarioInfo.MapData={PlayableRect={-100,-100,100,100}}
          reads=0; function GetUnitsInRect() reads=reads+1; return nil end
          a=build(root,101); b=build(root,102)
          function rally(x,z)
            root.rally={x,0,z}; g.rally={x,0,z}; g.nativeRally={x,0,z}
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_formation_radius_cannot_cross_any_physical_edge(self):
        for x, z in ((4,25), (46,25), (25,4), (25,46)):
            with self.subTest(x=x, z=z):
                self.setUp()
                self.runlua(f'''
                  rally({x},{z}); now=30; rt:Tick()
                  assert(g.sent==0 and table.getn(calls)==0 and not a.moveTo and not b.moveTo)
                  assert(reads==0 and not g.fault)
                  rally(25,25); now=60; rt:Tick()
                  assert(reads>0 and g.sent==0 and a.moveTo and b.moveTo)
                  assert(a.moveTo[1]==25 and a.moveTo[3]==25)
                  drive(a); drive(b); now=64; rt:Tick()
                  assert(g.sent==1 and not g.fault)
                ''')

    def test_near_rally_in_initial_and_expanded_area_without_reclaiming_first_squad(self):
        self.runlua('''
          ScenarioInfo.size={512,512}; ScenarioInfo.MapData=nil
          ScenarioInfo.PlayableArea={220,60,304,116}
          root.pos={267.5,0,75.5}; rally(273.896,66.754)
          a.pos={277.5,0,75.5}; b.pos={278.5,0,75.5}
          now=30; rt:Tick()
          assert(reads>0 and g.sent==0 and a.moveTo and b.moveTo and table.getn(calls)==1)
          assert(a.moveTo[1]==273.896 and a.moveTo[3]==66.754)
          assert(a.moveTo[1]>=220 and a.moveTo[1]<=304 and a.moveTo[3]>=60 and a.moveTo[3]<=116)
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and not g.fault)
          a.q={{commandType=10,x=333,z=333}}; local previous=a.q; local oldCalls=table.getn(calls)
          ScenarioInfo.PlayableArea={24,60,360,184}; rally(239.864,89.285)
          c=build(root,103); d=build(root,104); c.pos={277.5,0,75.5}; d.pos={278.5,0,75.5}
          now=60; rt:Tick()
          assert(g.sent==1 and c.moveTo and d.moveTo and a.q==previous)
          assert(c.moveTo[1]==239.864 and c.moveTo[3]==89.285)
          assert(c.moveTo[1]>=24 and c.moveTo[1]<=360 and c.moveTo[3]>=60 and c.moveTo[3]<=184)
          drive(c); drive(d); now=64; rt:Tick()
          assert(g.sent==2 and not g.fault and a.q==previous and a.q[1].x==333)
          for i=oldCalls+1,table.getn(calls) do
            for _,u in ipairs(calls[i][2]) do assert(u~=a and u~=b) end
          end
        ''')

    def test_larger_blueprint_radius_blocks_near_edge_until_room_is_available(self):
        self.runlua('''
          rally(40,25); a.pos={30,0,20}; b.pos={31,0,20}
          function a:GetBlueprint() return {BlueprintId='tank',SizeX=4,SizeZ=6} end
          function b:GetBlueprint() return {BlueprintId='tank',SizeX=4,SizeZ=6} end
          now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==0 and reads==0 and not g.fault)
          -- Largest dimension 6 gives an estimated radius > 10 for two;
          -- move the playable boundary, not the units, to give it room.
          ScenarioInfo.size={60,50}; ScenarioInfo.MapData.PlayableRect={0,0,60,50}
          now=60; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and reads>0 and a.moveTo and b.moveTo)
          assert(a.moveTo[1]==40 and a.moveTo[3]==25)
          drive(a); drive(b); now=64; rt:Tick(); assert(g.sent==1 and not g.fault)
        ''')

    def test_current_rect_takes_precedence_and_dispatch_rechecks_it(self):
        self.runlua('''
          ScenarioInfo.PlayableArea={0,0,5,5} -- stale asynchronous area
          ScenarioInfo.MapData.PlayableRect={0,0,50,50}
          rally(40,40); now=30; rt:Tick()
          assert(reads>0 and g.sent==0 and a.moveTo and b.moveTo)
          assert(a.moveTo[1]==40 and a.moveTo[3]==40 and table.getn(calls)==1)
          drive(a); drive(b)
          ScenarioInfo.MapData.PlayableRect={0,0,5,5}
          now=34; rt:Tick(); assert(g.sent==0 and table.getn(calls)==1 and not g.fault)
          ScenarioInfo.MapData.PlayableRect={0,0,50,50}
          now=64; rt:Tick(); assert(g.sent==1 and not g.fault)
        ''')

    def test_current_rect_can_restrict_physical_map_then_expand(self):
        self.runlua('''
          ScenarioInfo.MapData.PlayableRect={0,0,5,5}
          rally(25,25); now=30; rt:Tick()
          assert(reads==0 and table.getn(calls)==0 and g.sent==0 and not g.fault)
          ScenarioInfo.MapData.PlayableRect={0,0,50,50}
          now=60; rt:Tick()
          assert(reads>0 and a.moveTo and b.moveTo and g.sent==0)
          drive(a); drive(b); now=64; rt:Tick()
          assert(g.sent==1 and not g.fault)
        ''')


if __name__ == '__main__':
    unittest.main()
