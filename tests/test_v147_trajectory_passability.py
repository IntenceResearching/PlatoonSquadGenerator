"""v147: who can actually walk the trajectory.

One trajectory is one route for the squad, but going through its points is per
unit. The owner's model is three states:

* air -- anywhere, nothing to check;
* amphibious / hover -- land and water both;
* naval (water) -- water only;
* everything else -- **land only**, a wet point is a hard stop.

`Module.Select` answers with the units that can walk every point and with the ones
that cannot, each carrying the reason from `Module.Fits`. The runtime keeps the
excluded units at the rally instead of dragging them into water they cannot enter,
and refuses to dispatch at all when nobody can walk the route.

Lua-level: terrain here is a stub height function, the real one is the engine's.
Nothing in here proves a unit moved in the game.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-147/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))





class SelectionTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.traj = load('trajectory')
        self.tbl = self.lua.table_from
        # Build a point in Lua itself: a Python list of numbers does not always
        # survive `table_from` in the order it was written.
        self.point = self.lua.eval('function(x,z) return {x,0,z} end')
    def terrain(self, sea, x, z):
        """Land everywhere except the listed water points (a stub for the engine)."""
        for sx, sz in sea or ():
            if abs(sx - x) < 1 and abs(sz - z) < 1:
                return -10.0
        return 20.0

    def env(self, sea):
        return self.tbl({'Radius': 0, 'Terrain': lambda x, z: self.terrain(sea, x, z)})

    def blueprint(self, motion, naval=False):
        categories = self.tbl({'NAVAL': True} if naval else {'LAND': True})
        return self.tbl({'Physics': self.tbl({'MotionType': motion}), 'CategoriesHash': categories})

    def trajectory(self, points=((0, 0), (100, 0))):
        points_table = self.tbl({})
        for i, (x, z) in enumerate(points, start=1):
            points_table[i] = self.point(x, z)
        return self.tbl({'id': 7, 'enabled': True, 'mode': 'precise', 'groups': self.tbl({}),
                         'points': points_table,
                         'filter': self.tbl({'land': True, 'sea': True, 'air': True})})

    def select(self, trajectory, entries, sea=None):
        prepared = self.tbl({})
        for i, (unit, bp) in enumerate(entries, start=1):
            prepared[i] = self.tbl({'unit': unit, 'blueprint': bp})
        call = self.lua.eval('function(mod,traj,sel,env)'
                             ' local f,x=mod.Select(traj,sel,env); return {fit=f,excluded=x} end')
        result = call(self.traj, trajectory, prepared, self.env(sea))
        return result['fit'], result['excluded']

    def counts(self, result):
        return sum(1 for _ in result.values()) if result is not None else 0

    # --- the three states --------------------------------------------------

    def test_air_goes_anywhere_even_over_water(self):
        trajectory = self.trajectory(((0, 0), (100, 0)))
        fit, excluded = self.select(trajectory, [('plane', self.blueprint('RULEUMT_Air'))],
                                    sea=[(100, 0)])
        self.assertEqual(self.counts(fit), 1, 'air is never stopped by water')
        self.assertEqual(self.counts(excluded), 0)

    def test_amphibious_and_hover_walk_land_and_water(self):
        trajectory = self.trajectory(((0, 0), (100, 0)))
        entries = [('amph', self.blueprint('RULEUMT_Amphibious')),
                   ('hover', self.blueprint('RULEUMT_Hover'))]
        fit, excluded = self.select(trajectory, entries, sea=[(100, 0)])
        self.assertEqual(self.counts(fit), 2)
        self.assertEqual(self.counts(excluded), 0)

    def test_a_naval_unit_only_wants_water(self):
        trajectory = self.trajectory(((0, 0), (100, 0)))
        fit, excluded = self.select(trajectory, [('ship', self.blueprint('RULEUMT_Water', naval=True))])
        self.assertEqual(self.counts(fit), 0, 'a dry point stops a ship')
        first = excluded[1]
        self.assertEqual(first['reason'], 'point_dry:1')

    def test_a_naval_unit_walks_a_route_that_lies_on_water(self):
        trajectory = self.trajectory(((0, 0), (100, 0)))
        fit, excluded = self.select(trajectory, [('ship', self.blueprint('RULEUMT_Water', naval=True))],
                                    sea=[(0, 0), (100, 0)])
        self.assertEqual(self.counts(fit), 1)
        self.assertEqual(self.counts(excluded), 0)

    def test_land_is_a_hard_cap_and_the_reason_names_the_point(self):
        trajectory = self.trajectory(((0, 0), (100, 0), (200, 0)))
        fit, excluded = self.select(trajectory, [('tank', self.blueprint('RULEUMT_Land'))],
                                    sea=[(100, 0)])
        self.assertEqual(self.counts(fit), 0, 'ground cannot enter the water point')
        self.assertEqual(excluded[1]['reason'], 'point_wet:2')

    def test_a_mixed_squad_is_split_and_the_order_is_kept(self):
        trajectory = self.trajectory(((0, 0), (100, 0)))
        entries = [('tank', self.blueprint('RULEUMT_Land')), ('plane', self.blueprint('RULEUMT_Air')),
                   ('hover', self.blueprint('RULEUMT_Hover'))]
        fit, excluded = self.select(trajectory, entries, sea=[(100, 0)])
        self.assertEqual([name for name in fit.values()], ['plane', 'hover'])
        self.assertEqual([item['unit'] for item in excluded.values()], ['tank'])

    def test_the_player_filter_switch_still_counts(self):
        trajectory = self.trajectory()
        self.traj.Action(self.traj.New(), 'trajectory_toggle', None)  # no-op: keeps encoding honest
        filter_table = self.tbl({'land': True, 'sea': False, 'air': True})
        trajectory['filter'] = filter_table
        fit, excluded = self.select(trajectory, [('ship', self.blueprint('RULEUMT_Water', naval=True))],
                                    sea=[(0, 0), (100, 0)])
        self.assertEqual(self.counts(fit), 0)
        self.assertEqual(excluded[1]['reason'], 'filter_sea')

    def test_an_unknown_unit_is_not_assumed_to_walk(self):
        trajectory = self.trajectory()
        fit, excluded = self.select(trajectory, [('mystery', self.tbl({}))])
        self.assertEqual(self.counts(fit), 0)
        self.assertEqual(excluded[1]['reason'], 'unknown_type')


class RuntimeHookTests(unittest.TestCase):
    def setUp(self):
        self.runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_the_check_runs_before_the_route_is_issued(self):
        check = self.runtime.index('TRAJECTORY.Select(')
        issue = self.runtime.index("IssueClearCommands,chosen")
        self.assertLess(check, issue, 'units must be screened before the clear/issues')
        self.assertIn('trajectory_route_split', self.runtime)
        self.assertIn('trajectory_route_unfit', self.runtime)
        self.assertIn('no_unit_can_walk_every_point', self.runtime)

    def test_the_model_route_is_remembered_for_the_check(self):
        self.assertIn('g.trajectoryRoute=trajectory', self.runtime)

    def test_terrain_is_read_through_the_diagnostics_wrapper(self):
        block = self.runtime[self.runtime.index('if g.routeFromTrajectory==true'):][:1200]
        self.assertIn('D.Pcall(GetTerrainHeight,x,z)', block)


if __name__ == '__main__':
    unittest.main()
