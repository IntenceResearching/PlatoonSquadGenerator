"""v151: the experimental is identified by being idle, or by standing in the player's zone.

The owner's rule: one of those two conditions is enough to initialise an experimental
squad, and nothing is reserved for squads before such an experimental is identified.
The zone is our own -- circle or square -- drawn with the same technique SCD uses
(a bounding rectangle, SCD v69), while the shape is the player's choice. The player
also sets how many squads one experimental takes: 1..5, default 2, experimentals up
to three.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-151/PlatoonSquadGenerator'


class ZoneTests(unittest.TestCase):
    def setUp(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua = lua
        self.experimental = lua.execute((MOD / 'lua/experimental.lua').read_text(encoding='utf-8'))

    def test_a_circle_takes_what_is_inside_it(self):
        zone = self.experimental.Zone('circle', 100, 100, 50)
        self.assertTrue(self.experimental.Inside(zone, 100, 100))
        self.assertTrue(self.experimental.Inside(zone, 130, 100))
        self.assertFalse(self.experimental.Inside(zone, 200, 100))
        self.assertTrue(self.experimental.Inside(zone, 200, 100, 60), 'a margin widens the zone')

    def test_a_square_is_a_bounding_rectangle_like_scd(self):
        zone = self.experimental.Zone('square', 100, 100, 50)
        self.assertTrue(self.experimental.Inside(zone, 140, 140), 'the corner belongs to the square')
        self.assertFalse(self.experimental.Inside(zone, 160, 100))
        self.assertFalse(self.experimental.Inside(self.experimental.Zone('circle', 100, 100, 50), 140, 140),
                         'the same corner is outside the circle')

    def test_an_unknown_shape_falls_back_to_the_circle(self):
        zone = self.experimental.Zone('hexagon', 0, 0, 10)
        self.assertEqual(zone['shape'], 'circle')

    def test_idle_or_inside_is_enough(self):
        inside_idle = self.lua.execute("return {id=1,idle=true,position={100,0,100}}")
        inside_busy = self.lua.execute("return {id=2,idle=false,position={110,0,110}}")
        outside_busy = self.lua.execute("return {id=3,idle=false,position={900,0,900}}")
        zone = self.experimental.Zone('circle', 100, 100, 50)
        self.assertEqual(self.experimental.Qualifies(inside_idle, zone)[1], 'idle')
        self.assertEqual(self.experimental.Qualifies(inside_busy, zone)[1], 'zone')
        self.assertEqual(self.experimental.Qualifies(outside_busy, zone)[1], 'outside')

    def test_an_experimental_outside_and_busy_is_not_taken(self):
        outside = self.lua.execute("return {id=3,idle=false,position={900,0,900}}")
        ok, reason = self.experimental.Qualifies(outside, self.experimental.Zone('square', 100, 100, 50))
        self.assertFalse(ok)
        self.assertEqual(reason, 'outside')

    def test_the_take_is_one_to_five_by_default_two(self):
        self.assertEqual(self.experimental.Take(None), 2)
        self.assertEqual(self.experimental.Take(0), 1)
        self.assertEqual(self.experimental.Take(3), 3)
        self.assertEqual(self.experimental.Take(9), 5)
        self.assertEqual(self.experimental.EXPERIMENTAL_MAX, 3)

    def test_the_runtime_reads_idle_and_publishes_it(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn('idle=u:IsIdleState()==true', runtime)


if __name__ == '__main__':
    unittest.main()
