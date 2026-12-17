"""Pure geometry regression only; does not claim engine path reachability."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT=Path(__file__).resolve().parents[1]

class RallyGeometryTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().R=self.lua.execute((ROOT/'experiments/rally-88/PlatoonSquadGenerator/lua/runtime.lua').read_text())

    def runlua(self,s): self.lua.execute(s)

    def test_building_near_but_not_at_target_does_not_relocate(self):
        self.runlua("local p,s=R.SelectRallyPoint({50,0,50},{{x=63,z=50,halfX=4,halfZ=4}},{0,0,512,512}); assert(s=='original' and p[1]==50 and p[3]==50)")

    def test_occupied_target_relocates_outside_footprint(self):
        self.runlua("local p,s=R.SelectRallyPoint({50,0,50},{{x=50,z=50,halfX=4,halfZ=4}},{0,0,512,512}); assert(s=='relocated' and (math.abs(p[1]-50)>6 or math.abs(p[3]-50)>6))")

    def test_invalid_dimensions_do_not_guess(self):
        self.runlua("local p,s=R.SelectRallyPoint({50,0,50},{{x=50,z=50,halfX=0,halfZ=4}},{0,0,512,512}); assert(not p and s=='unknown')")

    def test_fully_occupied_area_does_not_fabricate_point(self):
        self.runlua("local p,s=R.SelectRallyPoint({50,0,50},{{x=50,z=50,halfX=60,halfZ=60}},{0,0,512,512}); assert(not p and s=='occupied')")

    def test_sparse_obstacles_are_unknown_not_empty(self):
        self.runlua("local p,s=R.SelectRallyPoint({50,0,50},{[2]={x=50,z=50,halfX=4,halfZ=4}},{0,0,512,512}); assert(not p and s=='unknown')")

    def test_relocation_stays_inside_map(self):
        self.runlua("local p,s=R.SelectRallyPoint({3,0,3},{{x=3,z=3,halfX=2,halfZ=2}},{0,0,40,40}); assert(s=='relocated' and p[1]>=2 and p[3]>=2 and p[1]<=38 and p[3]<=38)")

import test_playtest_runtime as fixture

class RallyIntegrationTests(unittest.TestCase):
    runlua=fixture.PlaytestRuntimeTests.runlua
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime=self.lua.execute((ROOT/'experiments/rally-88/PlatoonSquadGenerator/lua/runtime.lua').read_text())
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          building=make(901,true); building.pos={50,0,50}
          function building:GetBlueprint() return {BlueprintId='building',Physics={SkirtSizeX=8,SkirtSizeZ=8}} end
          function GetUnitsInRect() return {building} end
          a=build(root,101); b=build(root,102)
        ''')
    def test_building_near_target_does_not_block_approach(self):
        self.runlua('''
          building.pos={63,0,50}; now=30; rt:Tick()
          assert(not g.fault and a.moveTo and b.moveTo)
          assert(a.moveTo[1]==50 and a.moveTo[3]==50)
          for _,u in ipairs(cleared) do assert(u~=building) end
        ''')
    def test_occupied_target_uses_same_centre_for_arrival_and_scan(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(not g.fault and a.moveTo and b.moveTo and g.assemblyRally)
          local p=g.assemblyRally
          assert(p[1]~=50 or p[3]~=50)
          assert(a.moveTo[1]==p[1] and a.moveTo[3]==p[3])
          assert(g.rally[1]==50 and g.rally[3]==50)
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and not g.fault)
          for _,u in ipairs(cleared) do assert(u~=building) end
        ''')
    def test_new_building_cannot_silently_retarget_inflight(self):
        self.runlua('''
          building.pos={100,0,100}; now=30; rt:Tick()
          local old=g.assemblyRally; assert(a.moveTo and old[1]==50 and old[3]==50)
          building.pos={50,0,50}; local count=table.getn(calls); now=60; rt:Tick()
          assert(g.assemblyResolutionBlocked=='target_occupied')
          assert(g.assemblyRally==old and table.getn(calls)==count)
        ''')

    def test_scan_and_arrival_share_relocated_centre_with_unknown_native_result(self):
        self.runlua('''
          now=30; rt:Tick(); local p=g.assemblyRally
          a.pos={p[1],0,p[3]}; a.q={}; g.units[1].phase='held'; g.units[1].staged=true
          b.pos={p[1]+12,0,p[3]}; b.q={}; g.units[2].phase='held'; g.units[2].staged=true
          g.production={unknownNativeIssue=true,blocked='unknown_result',issued={},active={}}
          now=40; rt:UpdateRallyScan(g)
          assert(g.rallyScan.x==p[1] and g.rallyScan.z==p[3] and g.rallyScan.status=='searching')
          assert(g.production.blocked=='unknown_result' and g.production.unknownNativeIssue)
          now=50; rt:UpdateRallyScan(g); assert(g.rallyScan.radius==6)
        ''')
    def test_unknown_query_does_not_issue_commands(self):
        self.runlua('''
          function GetUnitsInRect() error('query failed') end
          now=30; rt:Tick()
          assert(g.assemblyResolutionBlocked=='query_unknown' and not a.moveTo and not b.moveTo)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
          assert(rt:Snapshot(1).reason=='dispatch_wait_unknown')
        ''')
    def test_unknown_building_size_is_not_ignored(self):
        self.runlua('''
          function building:GetBlueprint() return {BlueprintId='building'} end
          now=30; rt:Tick()
          assert(g.assemblyResolutionBlocked=='unknown_size' and not a.moveTo and not b.moveTo)
          assert(rt:Snapshot(1).reason=='dispatch_wait_size')
        ''')
