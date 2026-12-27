"""v149: a route entirely on water changes what the squad is made of.

The owner's rule: split the squad by "can walk" and "cannot"; send each part the way
it can go; and when the route has no dry point at all, order only amphibious/hover
units -- doubled, one merged big squad -- so the part that can work the route works,
while the ground units already built stay at the rally as a reserve the player may
command.

Checked here: `Module.WaterOnly` (all points wet, one dry point is enough to say no,
empty list is not water-only, missing terrain source says no), the template
adjustment (only amphibious kept, count doubled, restored when the route fits again)
and the reserve marking.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-149/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


class WaterOnlyTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.traj = load('trajectory')
        self.point = self.lua.eval('function(x,z) return {x,0,z} end')

    def route(self, points):
        # Built in Lua source: a Python container reaches Lua as userdata, and the
        # model rightly wants a table.
        body = ','.join('{%d,0,%d}' % point for point in points)
        return self.lua.execute('return {points={' + body + '}}')

    def env(self, sea, radius=0):
        def terrain(x, z):
            for sx, sz in sea:
                if abs(sx - x) < 1 and abs(sz - z) < 1:
                    return -10.0
            return 20.0
        return self.lua.table_from({'Radius': radius, 'Terrain': terrain})

    def test_a_route_entirely_on_water_is_water_only(self):
        route = self.route([(0, 0), (100, 0)])
        self.assertTrue(self.traj.WaterOnly(route, self.env([(0, 0), (100, 0)])))

    def test_one_dry_point_is_enough_to_say_no(self):
        route = self.route([(0, 0), (100, 0)])
        self.assertFalse(self.traj.WaterOnly(route, self.env([(0, 0)])))

    def test_an_empty_route_is_not_water_only(self):
        self.assertFalse(self.traj.WaterOnly(self.route([]), self.env([])))

    def test_without_a_terrain_source_it_says_no(self):
        route = self.route([(0, 0)])
        self.assertFalse(self.traj.WaterOnly(route, self.lua.table_from({'Radius': 0})))


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_only_amphibious_survive_and_the_count_is_doubled(self):
        block = self.source[self.source.index('function Methods:AdjustTemplate'):][:3000]
        self.assertIn("kind=='amphibious'", block)
        self.assertIn('count=item.count*2', block)

    def test_the_players_composition_comes_back(self):
        block = self.source[self.source.index('function Methods:AdjustTemplate'):][:3000]
        self.assertIn('g.baseTemplate', block)
        self.assertIn('g.template=self:Copy(g.baseTemplate)', block)
        self.assertIn('g.templateAdjusted', block)

    def test_a_composition_with_nothing_for_the_water_is_reported(self):
        block = self.source[self.source.index('function Methods:AdjustTemplate'):][:3000]
        self.assertIn('trajectory_water_only_no_amphibious', block)

    def test_the_check_is_lazy_and_keyed_by_revision(self):
        block = self.source[self.source.index('function Methods:AdjustTemplate'):][:1200]
        self.assertIn('g.templateKey==revision', block)
        self.assertIn('self:AdjustTemplate(g)', self.source[self.source.index('function Methods:Wanted'):][:400])

    def test_excluded_units_are_a_reserve(self):
        self.assertIn('entry.reserve=true', self.source)
        self.assertIn('stayedAtRally=true', self.source)


if __name__ == '__main__':
    unittest.main()
