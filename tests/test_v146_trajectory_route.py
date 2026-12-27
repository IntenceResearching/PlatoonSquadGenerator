"""v146: the route a squad walks along a trajectory.

The model turns an assigned trajectory into the sim's own route shape
(`{action='move'|'patrol', position={x,y,z}}`), so dispatch, formation and the
correction window need no new branch. Checked here:

* the walk starts at the point nearest to the group, then follows the order the
  player made, and closes with a patrol back to that first point;
* fewer than two points is not a route (one point is a rally, not a path);
* an unassigned or disabled group gets nothing, so its own route is used;
* 'precise' always walks the trajectory, 'alternate' only on its own dispatch,
  and a joined pair alternates between the two trajectories.

The runtime side is checked for what it is: an explicit call from
`Methods:ReadRoute` before the plan and the editor route, and the alternation bit
flipped once per dispatch in `Methods:RecordDispatch` -- a counter inside
ReadRoute would flip many times inside one dispatch.

Mock/Lua-level only: nothing here proves a squad moved in the game.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-146/PlatoonSquadGenerator'


def reason(message):
    args = message['args']
    return None if args is None else args['reason']


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    module = lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))
    return lua, module


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.traj = load('trajectory')
        self.state = self.traj.New()
        self.tbl = self.lua.table_from
        # Lua answers with one or two values; a table carries both back.
        self.probe = self.lua.eval(
            'function(mod,state,g,x,z,turn) local s,t=mod.Route(state,g,x,z,turn);'
            ' return {steps=s,trajectory=t} end')

    def snapshot(self):
        return self.traj.Snapshot(self.state)

    def make(self, points, mode='precise', link=None):
        created = self.traj.Action(self.state, 'trajectory_create', self.tbl({'name': 'walk'}))
        self.assertEqual(created['key'], 'trajectory_ok')
        # The reply does not carry the id; the model's own list does.
        ident = None
        for item in self.snapshot()['list'].values():
            ident = item['id']
        for x, z in points:
            message = self.traj.Action(self.state, 'trajectory_point_add',
                                       self.tbl({'id': ident, 'x': x, 'z': z}))
            self.assertEqual(message['key'], 'trajectory_ok', reason(message))
        if mode != 'precise':
            self.assertEqual(self.traj.Action(self.state, 'trajectory_mode',
                                              self.tbl({'id': ident, 'mode': mode}))['key'],
                             'trajectory_ok')
        return ident, link

    def enable(self, value=True):
        """The tab has its own switch; a route exists only while it is on."""
        message = self.traj.Action(self.state, 'trajectory_toggle', self.tbl({'value': value}))
        self.assertEqual(message['key'], 'trajectory_ok')

    def assign(self, ident, group=1):
        self.enable()
        message = self.traj.Action(self.state, 'trajectory_assign',
                                   self.tbl({'id': ident, 'groupId': group, 'on': True}))
        self.assertEqual(message['key'], 'trajectory_ok', reason(message))

    def route(self, ident, group=1, x=0, z=0, turn=None):
        result = self.probe(self.traj, self.snapshot(), group, x, z, turn)
        return result['steps'], result['trajectory']

    def positions(self, steps):
        return [(step['position'][1], step['position'][3]) for step in steps.values()]

    def actions(self, steps):
        return [step['action'] for step in steps.values()]

    # --- the steps ---------------------------------------------------------

    def test_the_walk_starts_at_the_nearest_point_and_closes_the_loop(self):
        ident, _ = self.make([(0, 0), (100, 0), (100, 100)])
        self.assign(ident)
        steps, trajectory = self.route(ident, x=95, z=5)
        self.assertEqual(trajectory['id'], ident)
        # nearest to (95,5) is the second point; the cycle is 2 -> 3 -> 1
        self.assertEqual(self.positions(steps), [(100, 0), (100, 100), (0, 0), (100, 0)])
        self.assertEqual(self.actions(steps), ['move', 'move', 'move', 'patrol'])

    def test_the_last_step_patrols_back_to_the_first_point(self):
        ident, _ = self.make([(10, 10), (20, 20), (30, 30)])
        self.assign(ident)
        steps, _ = self.route(ident, x=10, z=10)
        self.assertEqual(self.actions(steps)[-1], 'patrol')
        self.assertEqual(self.positions(steps)[-1], self.positions(steps)[0])

    def test_one_point_is_a_rally_not_a_route(self):
        ident, _ = self.make([(10, 10)])
        self.assign(ident)
        steps, trajectory = self.route(ident)
        self.assertIsNone(steps)
        self.assertIsNone(trajectory)

    def test_a_group_without_a_trajectory_keeps_its_own_route(self):
        ident, _ = self.make([(10, 10), (20, 20)])
        self.assign(ident, group=1)
        steps, _ = self.route(ident, group=2)
        self.assertIsNone(steps)

    def test_the_switch_off_takes_the_route_away(self):
        ident, _ = self.make([(10, 10), (20, 20)])
        self.assign(ident)
        self.traj.Action(self.state, 'trajectory_toggle', self.tbl({'value': False}))
        steps, _ = self.route(ident)
        self.assertIsNone(steps)

    def test_without_coordinates_the_walk_starts_at_the_first_point(self):
        ident, _ = self.make([(10, 10), (20, 20), (30, 30)])
        self.assign(ident)
        steps, _ = self.route(ident, x=None, z=None)
        self.assertEqual(self.positions(steps), [(10, 10), (20, 20), (30, 30), (10, 10)])

    # --- modes -------------------------------------------------------------

    def test_precise_always_walks_the_trajectory(self):
        ident, _ = self.make([(10, 10), (20, 20)], mode='precise')
        self.assign(ident)
        for turn in (None, True, False):
            steps, _ = self.route(ident, turn=turn)
            self.assertIsNotNone(steps, f'turn={turn}')

    def test_alternate_gives_the_trajectory_every_other_dispatch(self):
        ident, _ = self.make([(10, 10), (20, 20)], mode='alternate')
        self.assign(ident)
        self.assertIsNotNone(self.route(ident, turn=True)[0])
        self.assertIsNone(self.route(ident, turn=False)[0])
        self.assertIsNone(self.route(ident, turn=None)[0])

    def test_a_joined_pair_alternates_between_the_two_trajectories(self):
        first, _ = self.make([(10, 10), (20, 20)], mode='alternate')
        second, _ = self.make([(300, 300), (400, 400)], mode='alternate')
        message = self.traj.Action(self.state, 'trajectory_link',
                                   self.tbl({'id': first, 'otherId': second}))
        self.assertEqual(message['key'], 'trajectory_ok', reason(message))
        self.assign(first)
        mine, _ = self.route(first, turn=True)
        theirs, trajectory = self.route(first, turn=False)
        self.assertEqual(self.positions(mine), [(10, 10), (20, 20), (10, 10)])
        self.assertEqual(self.positions(theirs), [(300, 300), (400, 400), (300, 300)])
        self.assertEqual(trajectory['id'], second)


class RuntimeHookTests(unittest.TestCase):
    """ReadRoute has to ask the model and RecordDispatch has to flip the bit once."""

    def setUp(self):
        self.runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def body(self, name):
        start = self.runtime.index(f'function Methods:{name}(')
        return self.runtime[start:start + 2600]

    def test_read_route_asks_the_model_before_plan_and_editor_route(self):
        body = self.body('ReadRoute')
        ask = body.index('TRAJECTORY.Route(')
        plan = body.index('local plan=g.plans[g.planIndex]')
        self.assertLess(ask, plan, 'the trajectory must outrank the plan route')
        self.assertIn('self:TrajectorySnapshot()', body)
        self.assertIn('g.trajectoryTurn', body)
        self.assertIn('g.routeFromTrajectory=true', body)

    def test_the_alternation_bit_flips_once_per_dispatch(self):
        body = self.body('RecordDispatch')
        self.assertIn('g.trajectoryTurn=not (g.routeFromTrajectory==true)', body)
        self.assertNotIn('trajectoryTurn', self.body('ReadRoute').split('g.trajectoryTurn')[0][-200:]
                         .replace('g.trajectoryTurn', ''))

    def test_a_missing_model_still_gives_the_runtime_a_stub(self):
        self.assertIn('Route=function() return nil end', self.runtime)
        self.assertIn('Steps=function() return nil end', self.runtime)


if __name__ == '__main__':
    unittest.main()
