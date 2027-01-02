"""v194: water is a surface above the terrain, not a terrain below zero.

game_28361825 (PSG v193, faf_coop_fort_clarke_assault): two naval squads, each on
its own sea trajectory, never left the rally -- `trajectory_route_unfit
point_dry:1 kind=water` eight and three times, no `dispatch_recorded`.  The
trajectory model calls a point wet when its terrain source is negative; v147
handed it `GetTerrainHeight`.  In FA the heightmap is never negative: water is a
surface *above* the terrain (`GetSurfaceHeight`), exactly what the rally grid
(`landscapeIsWater`) and FAF's own nav mesh (`lua/sim/NavGenerator.lua`, depth =
surface - terrain) read.  So no trajectory point had ever been wet: a ship waited
for good, a ground squad was never stopped by a wet point, the panel counted
`water 0` on every sea route, and the v149 water-only rule never ran.

v194 keeps the model's contract (negative = under water) and hands it the
terrain relative to the water surface from every sim source (`trajectoryTerrain`
in runtime.lua, `Methods:TrajectoryTerrain` in trajectory.lua); a ship also needs
the FAF naval depth (`MIN_NAVAL_DEPTH` = 1.5) somewhere in the point's square;
`RULEUMT_SurfacingSub` is water; the v149 template rule keeps ships and aircraft
and doubles amphibious only when ground units were dropped; the unfit log names
the heights behind the verdict.

Checked here on the model alone (lupa) and on the runtime with the real modules
(the playtest harness, its `GetSurfaceHeight` raised above the terrain where the
sea is).
"""
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-194/PlatoonSquadGenerator'

SEA = 17.5   # water surface of the FA map in game_28361825-like terms
FLOOR = 12.0  # sea floor: above zero, below the surface


def model():
    lua = LuaRuntime(unpack_returned_tuples=True)
    module = lua.execute((MOD / 'lua/trajectory.lua').read_text(encoding='utf-8'))
    return lua, module.GetTrajectory()


class FitsTests(unittest.TestCase):
    """Module.Fits with a relative terrain source."""

    def setUp(self):
        self.lua, self.traj = model()

    def route(self, points):
        body = ','.join('{%d,0,%d}' % point for point in points)
        return self.lua.execute('return {points={' + body + '}, filter={land=true,sea=true,air=true}}')

    def blueprint(self, categories, motion, size=1):
        cats = ','.join(f'{name}=true' for name in categories)
        return self.lua.execute(
            f"return {{CategoriesHash={{{cats}}},Physics={{MotionType='{motion}'}},"
            f"Footprint={{SizeX={size},SizeZ={size}}}}}")

    def env(self, terrain):
        return self.lua.table_from({'Radius': 0, 'Terrain': terrain})

    def ship(self):
        return self.blueprint(['MOBILE', 'NAVAL'], 'RULEUMT_Water')

    def tank(self):
        return self.blueprint(['MOBILE', 'LAND'], 'RULEUMT_Land')

    def test_a_sea_floor_above_zero_is_dry_to_the_old_reading(self):
        # The defect, stated on the contract: a plain terrain height under the
        # sea of an FA map is positive, and positive is dry.
        route = self.route([(100, 300), (200, 300), (300, 300)])
        ok, reason = self.traj.Fits(route, self.ship(), self.env(lambda x, z: FLOOR))[:2]
        self.assertFalse(ok)
        self.assertEqual('point_dry:1', reason)

    def test_the_relative_terrain_lets_the_ship_through(self):
        route = self.route([(100, 300), (200, 300), (300, 300)])
        ok, reason = self.traj.Fits(route, self.ship(), self.env(lambda x, z: FLOOR - SEA))[:2]
        self.assertTrue(ok, reason)

    def test_a_ship_needs_the_faf_naval_depth(self):
        self.assertEqual(1.5, self.traj.MIN_NAVAL_DEPTH)
        route = self.route([(100, 300), (200, 300)])
        shallows = self.env(lambda x, z: -1.0 if abs(x - 200) <= 2 else -5.0)
        ok, reason = self.traj.Fits(route, self.ship(), shallows)[:2]
        self.assertFalse(ok)
        self.assertEqual('point_dry:2', reason)
        exact = self.env(lambda x, z: -1.5)
        self.assertTrue(self.traj.Fits(route, self.ship(), exact)[0], 'a depth of exactly 1.5 is navigable')

    def test_the_shallows_are_still_wet_to_a_tank(self):
        route = self.route([(100, 300), (200, 300)])
        shallows = self.env(lambda x, z: -1.0 if abs(x - 200) <= 2 else 5.0)
        ok, reason = self.traj.Fits(route, self.tank(), shallows)[:2]
        self.assertFalse(ok)
        self.assertEqual('point_wet:2', reason)

    def test_deep_water_in_the_units_square_is_enough(self):
        # The point itself sits on the shore; the square of an 8-tile ship reaches
        # the deep water beside it.
        route = self.route([(100, 300)])
        shore = self.env(lambda x, z: -3.0 if x >= 103 else 0.0)
        self.assertFalse(self.traj.Fits(route, self.ship(), shore)[0])
        big = self.blueprint(['MOBILE', 'NAVAL'], 'RULEUMT_Water', size=8)
        self.assertTrue(self.traj.Fits(route, big, shore)[0])

    def test_the_water_counts_and_water_only_follow_the_same_sign(self):
        route = self.route([(100, 300), (200, 300)])
        self.assertTrue(self.traj.WaterOnly(route, self.env(lambda x, z: FLOOR - SEA)))
        self.assertFalse(self.traj.WaterOnly(route, self.env(lambda x, z: FLOOR)))


class ClassTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.traj = model()

    def test_a_surfacing_sub_is_water_by_motion(self):
        # game_28361825: xss0201 (Seraphim destroyer) logged `motion=none`.
        bp = self.lua.execute(
            "return {CategoriesHash={MOBILE=true,NAVAL=true},Physics={MotionType='RULEUMT_SurfacingSub'}}")
        kind, conflict, by_categories, by_motion = self.traj.Class(bp)
        self.assertEqual('water', kind)
        self.assertFalse(conflict)
        self.assertEqual('water', by_motion)
        tags = self.traj.Tags(bp)
        self.assertEqual('water', tags['motion'])


def runtime_harness(blueprints):
    """The playtest runtime with the real v194 modules and the given blueprints.

    `blueprints` is Lua source for the `__blueprints` entries the test needs; the
    factory can build every one of them.  `GetSurfaceHeight` is the sea level
    wherever `sea(x, z)` says so (the test sets `sea`), the terrain the floor.
    """
    class Harness(fixture.PlaytestRuntimeTests):
        def runTest(self):
            pass

    with patch.object(fixture, 'MOD', MOD):
        harness = Harness('runTest')
        harness.setUp()
    lua = harness.lua
    for filename, global_name, accessor in (
        ('trajectory.lua', 'PSGTrajectory152', 'GetTrajectory'),
        ('heavy.lua', 'PSGHeavy152', 'GetHeavy'),
        ('experimental.lua', 'PSGExperimental172', 'GetExperimental'),
        ('sacu.lua', 'PSGSacu172', 'GetSacu'),
    ):
        lua.globals()['_v194_source'] = (MOD / 'lua' / filename).read_text(encoding='utf-8')
        lua.execute(f'_v194_module=assert(loadstring(_v194_source))(); {global_name}=_v194_module.{accessor}()')
    lua.globals()['Runtime'] = lua.execute((MOD / 'lua/runtime.lua').read_text(encoding='utf-8'))
    harness.runlua(blueprints + '''
      -- The sea: the floor is above zero and the surface above the floor, as on an
      -- FA map. Land is where the surface meets the terrain.
      function sea(x,z) return true end
      function GetTerrainHeight(x,z) return %s end
      function GetSurfaceHeight(x,z) if sea(x,z) then return %s end return %s end
      local oldmake=make
      function make(id,isfactory,army)
        local u=oldmake(id,isfactory,army)
        if not isfactory then
          function u:GetBlueprint() return __blueprints[self.bp] end
        end
        return u
      end
      rt=Runtime.New(); root=make(10,true)
      function root:CanBuild(bp) return __blueprints[bp]~=nil end
      -- The order is read from the factory queue when the group is configured.
      function start(queue)
        root.q=queue
        assert(rt:Configure(1,root)); g=rt.current[1]
      end
      function go(u)
        if u.moveTo then drive(u)
        elseif u.q[1] and u.q[1].commandType==2 then u.pos={u.q[1].x,u.q[1].y or 0,u.q[1].z}; u.q={} end
      end
      function seaRoute(points)
        local made=rt:Action(1,'trajectory_create',{},nil,{}); assert(made.key=='trajectory_ok',made.key)
        local tid=made.args.id
        for _,p in ipairs(points) do
          local added=rt:Action(1,'trajectory_point_add',{},nil,{id=tid,x=p[1],z=p[2]})
          assert(added.key=='trajectory_ok',added.key)
        end
        local on=rt:Action(1,'trajectory_toggle',{},nil,{value=true}); assert(on.key=='trajectory_ok',on.key)
        local assigned=rt:Action(1,'trajectory_assign',{},nil,{id=tid,groupId=g.id,value=true})
        assert(assigned.key=='trajectory_ok',assigned.key)
        return tid
      end
      function found(pattern)
        local out={}
        for _,l in ipairs(logs) do if string.find(l,pattern,1,true) then table.insert(out,l) end end
        return out
      end
      function templateText()
        local parts={}
        for _,item in ipairs(g.template or {}) do table.insert(parts,item.blueprint..':'..item.count) end
        return table.concat(parts,',')
      end
    ''' % (FLOOR, SEA, FLOOR))
    return harness


SHIPS = '''
  __blueprints.ship={BlueprintId='ship',CategoriesHash={MOBILE=true,NAVAL=true},
    Physics={MotionType='RULEUMT_Water'},Footprint={SizeX=3,SizeZ=3}}
  __blueprints.hover={BlueprintId='hover',CategoriesHash={MOBILE=true,LAND=true},
    Physics={MotionType='RULEUMT_Hover'},Footprint={SizeX=1,SizeZ=1}}
  __blueprints.tank={BlueprintId='tank',CategoriesHash={MOBILE=true,LAND=true},
    Physics={MotionType='RULEUMT_Land'},Footprint={SizeX=1,SizeZ=1}}
'''


class NavalSquadTests(unittest.TestCase):
    """The owner's case: a naval squad on its own sea trajectory."""

    def setUp(self):
        self.h = runtime_harness(SHIPS)

    def sail(self, points='{{100,300},{200,300},{300,300}}', ticks=14):
        return self.h.runlua('''
          start({{commandType=7,blueprintId='ship'},{commandType=7,blueprintId='ship'}})
          logs={}
          action('rally',{}, {50,0,50})
          seaRoute(%s)
          a=build(root,101,'ship'); b=build(root,102,'ship')
          now=30; rt:Tick(); go(a); go(b)
          for i=1,%d do now=now+10; rt:Tick(); go(a); go(b) end
          rt:AdjustTemplate(g) -- what Wanted does for every unit the factory finishes
          local snap=rt:Snapshot(99)
          return g.sent, snap.trajectories[1].water, snap.trajectories[1].dry
        ''' % (points, ticks))

    def test_the_squad_sails_when_the_floor_lies_under_the_surface(self):
        sent, water, dry = self.sail()
        self.assertEqual(1, sent, self.h.ev('table.concat(found("trajectory_route"),"\\n")'))
        self.assertEqual((3, 0), (water, dry), 'the panel counts the sea points as water')
        self.assertEqual(1, len(self.h.ev('found("dispatch_recorded")')))
        self.assertEqual(0, len(self.h.ev('found("trajectory_route_unfit")')))

    def test_on_dry_ground_it_waits_and_the_log_names_the_heights(self):
        self.h.runlua('function sea(x,z) return false end')
        sent, water, dry = self.sail()
        self.assertEqual(0, sent)
        self.assertEqual((0, 3), (water, dry))
        unfit = self.h.ev('found("trajectory_route_unfit")')
        self.assertEqual(1, len(unfit), 'one line per 300 ticks')
        line = unfit[1]
        self.assertIn('reason=point_dry:1', line)
        self.assertIn('kind=water', line)
        self.assertIn(' x=100 z=300 terrain=12 surface=12', line)
        self.assertIn('waiting_for_a_walkable_trajectory', line)

    def test_a_ship_squad_keeps_its_own_order_on_a_water_only_route(self):
        # v149 kept amphibious alone: a naval order would have been emptied.
        self.sail()
        self.assertEqual('ship:2', self.h.ev('templateText()'))
        self.assertEqual([], list(self.h.ev('found("trajectory_water_only")').values()))
        self.assertFalse(self.h.ev('g.templateAdjusted'))

    def test_the_shallows_stop_the_ship(self):
        # One point where the water is a metre deep: FAF's nav mesh lets no ship
        # there (MinWaterDepthNaval), so the squad waits and says which point.
        self.h.runlua('''
          function GetSurfaceHeight(x,z) if x>=150 and x<=250 then return %s+1 end return %s end
        ''' % (FLOOR, SEA))
        sent, water, dry = self.sail()
        self.assertEqual(0, sent)
        self.assertEqual((3, 0), (water, dry), 'wet to the panel, too shallow for the ship')
        unfit = self.h.ev('found("trajectory_route_unfit")')
        self.assertEqual(1, len(unfit))
        self.assertIn('reason=point_dry:2', unfit[1])
        self.assertIn(' x=200 z=300 terrain=12 surface=13', unfit[1])


class GroundSquadTests(unittest.TestCase):
    """The other side of the same reading: a ground squad and a wet point."""

    def setUp(self):
        self.h = runtime_harness(SHIPS)

    def roll(self, queue, points='{{100,300},{200,300},{300,300}}', ticks=14):
        return self.h.runlua('''
          start(%s)
          logs={}
          action('rally',{}, {50,0,50})
          seaRoute(%s)
          a=build(root,101,root.q[1].blueprintId); b=build(root,102,root.q[2].blueprintId)
          now=30; rt:Tick(); go(a); go(b)
          for i=1,%d do now=now+10; rt:Tick(); go(a); go(b) end
          rt:AdjustTemplate(g) -- what Wanted does for every unit the factory finishes
          return g.sent
        ''' % (queue, points, ticks))

    def test_a_wet_point_stops_a_tank_now(self):
        self.h.runlua('function sea(x,z) return x==200 end')
        sent = self.roll("{{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}")
        self.assertEqual(0, sent)
        unfit = self.h.ev('found("trajectory_route_unfit")')
        self.assertEqual(1, len(unfit))
        self.assertIn('reason=point_wet:2', unfit[1])
        self.assertIn('kind=land', unfit[1])
        self.assertIn(' x=200 z=300 terrain=12 surface=17.5', unfit[1])

    def test_a_ground_only_order_on_a_water_only_route_is_reported_and_kept(self):
        self.roll("{{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}")
        self.assertEqual('tank:2', self.h.ev('templateText()'))
        self.assertEqual(1, len(self.h.ev('found("trajectory_water_only_no_amphibious")')))

    def test_ground_is_dropped_amphibious_doubled_ships_kept(self):
        self.roll("{{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='hover'},"
                  "{commandType=7,blueprintId='ship'}}")
        self.assertEqual('hover:2,ship:1', self.h.ev('templateText()'))
        self.assertTrue(self.h.ev('g.templateAdjusted'))
        lines = self.h.ev('found("event=trajectory_water_only ")')
        self.assertEqual(1, len(lines))
        self.assertIn('types=2 dropped=1', lines[1])
        self.assertIn('ships_and_air_kept', lines[1])

    def test_the_players_order_comes_back_when_a_point_moves_onto_land(self):
        self.roll("{{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='hover'}}")
        self.assertEqual('hover:2', self.h.ev('templateText()'))
        self.h.runlua('''
          function sea(x,z) return x~=300 end
          local moved=rt:Action(1,'trajectory_point_move',{},nil,{id=1,index=3,x=300,z=310})
          assert(moved.key=='trajectory_ok',moved.key)
          now=now+10; rt:Tick(); rt:AdjustTemplate(g)
        ''')
        self.assertEqual('tank:1,hover:1', self.h.ev('templateText()'))
        self.assertFalse(self.h.ev('g.templateAdjusted'))


class RuntimeSourceTests(unittest.TestCase):
    """The reading is one function, used by every sim source."""

    def setUp(self):
        self.runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.trajectory = (MOD / 'lua/trajectory.lua').read_text(encoding='utf-8')

    def test_every_terrain_source_is_the_shared_one(self):
        self.assertEqual(1, self.runtime.count('local function trajectoryTerrain(x,z)'))
        self.assertEqual(4, self.runtime.count('trajectoryEnv()'),
                         'the definition, then AdjustTemplate, SquadWalksMerge and the routing pass')
        self.assertNotIn('Terrain=function(x,z)', self.runtime)
        block = self.runtime[self.runtime.index('local function trajectoryTerrain'):][:600]
        self.assertIn('D.Pcall(GetTerrainHeight,x,z)', block)
        self.assertIn('D.Pcall(GetSurfaceHeight,x,z)', block)
        self.assertIn('return terrain-surface', block)

    def test_the_snapshot_source_reads_the_surface_too(self):
        block = self.trajectory[self.trajectory.index('function Methods:TrajectoryTerrain'):][:1200]
        self.assertIn("rawget(_G, 'GetTerrainHeight')", block)
        self.assertIn("rawget(_G, 'GetSurfaceHeight')", block)
        self.assertIn('return height - level', block)

    def test_the_unfit_line_carries_the_heights(self):
        block = self.runtime[self.runtime.index("assemblyLog(g,'trajectory_route_unfit'"):][:400]
        self.assertIn('trajectoryPointHeights(at)', block)

    def test_the_v149_literals_stay(self):
        block = self.runtime[self.runtime.index('function Methods:AdjustTemplate'):][:3600]
        for literal in ("kind=='amphibious'", 'count=item.count*2', 'trajectory_water_only_no_amphibious',
                        "kind=='water' or kind=='air'", 'if dropped==0 then'):
            self.assertIn(literal, block)

    def test_the_version_line(self):
        self.assertIn("rawget(_G,'PSGComposition194')", self.runtime)
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('version = 194', info)
        self.assertIn('uid = "platoon_squad_generator_194"', info)


if __name__ == '__main__':
    unittest.main()
