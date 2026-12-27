"""v141: the Trajectory model and the computed weight of heavy land units.

The specification is docs/design/TRAJECTORY.md; the weight research is
docs/research/HEAVY-WEIGHT-METRIC.md. v141 ships the state, the protocol and the
passability rule only -- no routing, no panel, no map editor yet, so nothing here
claims a squad walked anywhere.

All expectations are Lua-level: the model is pure data, which is exactly why it
can be checked without the game. Native behaviour (real orders, real terrain)
still needs a game run.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-141/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    module = lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))
    return lua, module


class TrajectoryModelTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.traj = load('trajectory')
        self.state = self.traj.New()

    def tbl(self, mapping):
        """Lua sees a plain table: a Python dict answers only `data['key']`,
        while the protocol reads `data.key`."""
        return self.lua.table_from({k: v for k, v in mapping.items() if v is not None})

    def act(self, action, **data):
        return self.traj.Action(self.state, action, self.tbl(data))

    def env(self, terrain, radius):
        return self.lua.table_from({'Terrain': terrain, 'Radius': radius})

    def create(self, name='attack'):
        message = self.act('trajectory_create', name=name)
        self.assertEqual(message['key'], 'trajectory_ok')
        return message['args']['id']

    def add_point(self, tid, x, z, **extra):
        return self.act('trajectory_point_add', id=tid, x=x, z=z, **extra)

    def test_a_new_trajectory_starts_empty_precise_and_filtered_on(self):
        tid = self.create()
        snapshot = self.traj.Snapshot(self.state)
        self.assertFalse(snapshot['on'])
        self.assertEqual(len(list(snapshot['list'].values())), 1)
        item = snapshot['list'][1]
        self.assertEqual(item['id'], tid)
        self.assertEqual(item['mode'], 'precise')
        self.assertTrue(item['filter']['land'])
        self.assertTrue(item['filter']['sea'])
        self.assertTrue(item['filter']['air'])
        self.assertEqual(len(list(item['points'].values())), 0)

    def test_toggle_needs_the_army_revision(self):
        self.assertEqual(self.act('trajectory_toggle', value=True)['key'], 'trajectory_ok')
        self.assertTrue(self.traj.Snapshot(self.state)['on'])
        stale = self.act('trajectory_toggle', value=False, expectedTrajectoryRevision=0)
        self.assertEqual(stale['key'], 'trajectory_revision_conflict')
        self.assertTrue(self.traj.Snapshot(self.state)['on'])

    def test_points_keep_the_players_order_and_are_never_resorted(self):
        tid = self.create()
        for x, z in ((100, 100), (50, 50), (200, 20)):
            self.assertEqual(self.add_point(tid, x, z)['key'], 'trajectory_ok')
        points = self.traj.Snapshot(self.state)['list'][1]['points']
        self.assertEqual([(p[1], p[3]) for p in points.values()], [(100, 100), (50, 50), (200, 20)])
        # An explicit index inserts where the player asked, not sorted by distance.
        self.assertEqual(self.add_point(tid, 10, 10, index=2)['key'], 'trajectory_ok')
        points = self.traj.Snapshot(self.state)['list'][1]['points']
        self.assertEqual([(p[1], p[3]) for p in points.values()],
                         [(100, 100), (10, 10), (50, 50), (200, 20)])

    def test_point_limits_and_minimum_spacing(self):
        tid = self.create()
        self.assertEqual(self.add_point(tid, 0, 0)['key'], 'trajectory_ok')
        too_close = self.add_point(tid, 0.5, 0.5)
        self.assertEqual(too_close['key'], 'trajectory_invalid')
        self.assertEqual(too_close['args']['reason'], 'spacing')
        for step in range(1, self.traj.MAX_POINTS):
            self.assertEqual(self.add_point(tid, step * 100, 0)['key'], 'trajectory_ok')
        over = self.add_point(tid, 9000, 9000)
        self.assertEqual(over['args']['reason'], 'points')

    def test_move_and_remove_address_the_index_and_the_revision(self):
        tid = self.create()
        for x in (100, 200, 300):
            self.add_point(tid, x, 0)
        before = self.traj.Snapshot(self.state)['list'][1]['revision']
        self.assertEqual(self.act('trajectory_point_move', id=tid, index=2, x=250, z=5)['key'],
                         'trajectory_ok')
        moved = self.traj.Snapshot(self.state)['list'][1]['points'][2]
        self.assertEqual((moved[1], moved[3]), (250, 5))
        stale = self.act('trajectory_point_move', id=tid, index=1, x=1, z=1, expectedRevision=before)
        self.assertEqual(stale['key'], 'trajectory_revision_conflict')
        self.assertEqual(self.act('trajectory_point_remove', id=tid, index=1)['key'], 'trajectory_ok')
        self.assertEqual(len(list(self.traj.Snapshot(self.state)['list'][1]['points'].values())), 2)
        self.assertEqual(self.act('trajectory_point_remove', id=tid, index=9)['args']['reason'], 'index')

    def test_mixing_a_move_into_a_neighbouring_point_is_refused(self):
        tid = self.create()
        self.add_point(tid, 100, 0)
        self.add_point(tid, 200, 0)
        clash = self.act('trajectory_point_move', id=tid, index=1, x=199, z=0)
        self.assertEqual(clash['key'], 'trajectory_invalid')
        self.assertEqual(clash['args']['reason'], 'spacing')

    def test_modes_are_precise_or_alternate_only(self):
        tid = self.create()
        self.assertEqual(self.act('trajectory_mode', id=tid, mode='alternate')['key'], 'trajectory_ok')
        self.assertEqual(self.traj.Snapshot(self.state)['list'][1]['mode'], 'alternate')
        self.assertEqual(self.act('trajectory_mode', id=tid, mode='sideways')['args']['reason'], 'mode')

    def test_linking_needs_two_alternate_trajectories_and_stays_a_pair(self):
        first, second, third = self.create('a'), self.create('b'), self.create('c')
        precise = self.act('trajectory_link', id=first, otherId=second)
        self.assertEqual(precise['key'], 'trajectory_link_invalid')
        self.assertEqual(precise['args']['reason'], 'mode')
        for tid in (first, second, third):
            self.act('trajectory_mode', id=tid, mode='alternate')
        self.assertEqual(self.act('trajectory_link', id=first, otherId=first)['args']['reason'], 'self')
        self.assertEqual(self.act('trajectory_link', id=first, otherId=second)['key'], 'trajectory_ok')
        list_ = self.traj.Snapshot(self.state)['list'].values()
        by_id = {item['id']: item for item in list_}
        self.assertEqual(by_id[first]['link'], second)
        self.assertEqual(by_id[second]['link'], first)
        # A third trajectory cannot join a finished pair: that would be a chain.
        chained = self.act('trajectory_link', id=third, otherId=first)
        self.assertEqual(chained['key'], 'trajectory_link_chain')
        # Unlinking releases both sides.
        self.assertEqual(self.act('trajectory_link', id=first, otherId=None)['key'], 'trajectory_ok')
        list_ = self.traj.Snapshot(self.state)['list'].values()
        self.assertIsNone({item['id']: item for item in list_}[second]['link'])

    def test_switching_back_to_precise_drops_the_link_and_deleting_clears_it(self):
        first, second = self.create('a'), self.create('b')
        for tid in (first, second):
            self.act('trajectory_mode', id=tid, mode='alternate')
        self.act('trajectory_link', id=first, otherId=second)
        self.act('trajectory_mode', id=first, mode='precise')
        by_id = {item['id']: item for item in self.traj.Snapshot(self.state)['list'].values()}
        self.assertIsNone(by_id[first]['link'])
        self.assertIsNone(by_id[second]['link'])
        self.act('trajectory_mode', id=second, mode='alternate')
        self.act('trajectory_mode', id=first, mode='alternate')
        self.act('trajectory_link', id=first, otherId=second)
        self.assertEqual(self.act('trajectory_delete', id=first)['key'], 'trajectory_ok')
        by_id = {item['id']: item for item in self.traj.Snapshot(self.state)['list'].values()}
        self.assertIsNone(by_id[second]['link'])

    def test_assign_and_filter_are_ordinary_revisioned_actions(self):
        tid = self.create()
        self.assertEqual(self.act('trajectory_assign', id=tid, groupId=3)['key'], 'trajectory_ok')
        self.assertEqual(self.act('trajectory_assign', id=tid, groupId=3)['key'], 'trajectory_ok')
        self.assertEqual(list(self.traj.Snapshot(self.state)['list'][1]['groups'].values()), [3])
        self.act('trajectory_assign', id=tid, groupId=3, value=False)
        self.assertEqual(list(self.traj.Snapshot(self.state)['list'][1]['groups'].values()), [])
        self.act('trajectory_filter', id=tid, kind='sea', value=False)
        self.assertFalse(self.traj.Snapshot(self.state)['list'][1]['filter']['sea'])
        self.assertEqual(self.act('trajectory_filter', id=tid, kind='space', value=False)['args']['reason'],
                         'kind')

    def test_the_army_holds_a_bounded_number_of_trajectories(self):
        for _ in range(self.traj.MAX_TRAJECTORIES):
            self.create()
        extra = self.act('trajectory_create', name='late')
        self.assertEqual(extra['key'], 'trajectory_invalid')
        self.assertEqual(extra['args']['reason'], 'limit')

    def test_unknown_ids_never_create_state(self):
        self.assertEqual(self.act('trajectory_point_add', id=99, x=1, z=1)['args']['reason'], 'id')
        self.assertEqual(self.act('trajectory_whatever', id=99)['args']['reason'], 'id')
        self.assertEqual(self.act('trajectory_delete', id=99)['args']['reason'], 'id')

    def test_the_squad_starts_at_the_nearest_point_and_then_cycles(self):
        tid = self.create()
        for point in ((0, 0), (100, 0), (200, 0)):
            self.add_point(tid, point[0], point[1])
        points = self.traj.Snapshot(self.state)['list'][1]['points']
        index, distance = self.traj.NearestPoint(points, 120, 10)
        self.assertEqual(index, 2)
        self.assertAlmostEqual(distance, 22.36, places=1)
        self.assertEqual(list(self.traj.Cycle(points, index).values()), [2, 3, 1])
        # A tie lands on the lower index, so two clients pick the same start.
        self.assertEqual(self.traj.NearestPoint(points, 50, 0)[0], 1)

    # -- the strict passability rule ---------------------------------------
    def blueprint(self, categories, motion=None, health=1000):
        return self.lua.table_from({
            'CategoriesHash': self.lua.table_from(categories),
            'Physics': self.lua.table_from({'MotionType': motion or 'RULEUMT_Land'}),
            'Defense': self.lua.table_from({'Health': health})})

    def test_land_units_are_refused_at_a_wet_point(self):
        tid = self.create()
        self.add_point(tid, 0, 0)
        self.add_point(tid, 100, 0)
        item = self.traj.Snapshot(self.state)['list'][1]
        env = self.env(lambda x, z: -5 if x >= 100 else 10, 0)
        tank = self.blueprint({'MOBILE': True, 'LAND': True})
        ok, reason = self.traj.Fits(item, tank, env)[:2]
        self.assertFalse(ok)
        self.assertEqual(reason, 'point_wet:2')

    def test_water_units_are_refused_on_land_and_amphibians_go_anywhere(self):
        tid = self.create()
        self.add_point(tid, 0, 0)
        self.add_point(tid, 100, 0)
        item = self.traj.Snapshot(self.state)['list'][1]
        env = self.env(lambda x, z: -5 if x >= 100 else 10, 0)
        ship = self.blueprint({'MOBILE': True, 'NAVAL': True}, 'RULEUMT_Water')
        self.assertEqual(self.traj.Fits(item, ship, env)[1], 'point_dry:1')
        amphib = self.blueprint({'MOBILE': True, 'AMPHIBIOUS': True, 'LAND': True}, 'RULEUMT_Amphibious')
        self.assertTrue(self.traj.Fits(item, amphib, env)[0])
        hover = self.blueprint({'MOBILE': True, 'LAND': True}, 'RULEUMT_Hover')
        self.assertTrue(self.traj.Fits(item, hover, env)[0])
        air = self.blueprint({'MOBILE': True, 'AIR': True}, 'RULEUMT_Air')
        self.assertTrue(self.traj.Fits(item, air, env)[0])

    def test_the_shoreline_is_sampled_around_the_point(self):
        tid = self.create()
        self.add_point(tid, 100, 0)
        item = self.traj.Snapshot(self.state)['list'][1]
        # The point itself is dry, but ten metres away the water starts.
        env = self.env(lambda x, z: 1 if abs(x - 100) < 5 else -3, 10)
        tank = self.blueprint({'MOBILE': True, 'LAND': True})
        self.assertFalse(self.traj.Fits(item, tank, env)[0])
        env_dry = self.env(lambda x, z: 1, 10)
        self.assertTrue(self.traj.Fits(item, tank, env_dry)[0])

    def test_the_owner_filter_is_checked_before_the_terrain(self):
        tid = self.create()
        self.add_point(tid, 0, 0)
        self.act('trajectory_filter', id=tid, kind='air', value=False)
        self.act('trajectory_filter', id=tid, kind='land', value=False)
        item = self.traj.Snapshot(self.state)['list'][1]
        env = self.env(lambda x, z: 10, 0)
        air = self.blueprint({'MOBILE': True, 'AIR': True}, 'RULEUMT_Air')
        tank = self.blueprint({'MOBILE': True, 'LAND': True})
        self.assertEqual(self.traj.Fits(item, air, env)[1], 'filter_air')
        self.assertEqual(self.traj.Fits(item, tank, env)[1], 'filter_land')

    def test_categories_and_motion_type_disagreeing_is_reported_not_guessed(self):
        tid = self.create()
        self.add_point(tid, 0, 0)
        item = self.traj.Snapshot(self.state)['list'][1]
        env = self.env(lambda x, z: 10, 0)
        # A "land" blueprint whose motion type says it swims: both sources are kept.
        odd = self.blueprint({'MOBILE': True, 'LAND': True}, 'RULEUMT_Water')
        ok, reason, conflict = self.traj.Fits(item, odd, env)
        self.assertTrue(conflict)
        self.assertEqual(reason, 'point_dry:1')
        plain = self.blueprint({'MOBILE': True, 'LAND': True})
        self.assertFalse(self.traj.Fits(item, plain, env)[2])

    def test_no_points_or_an_unknown_type_is_not_passable(self):
        tid = self.create()
        item = self.traj.Snapshot(self.state)['list'][1]
        self.assertEqual(self.traj.Fits(item, self.blueprint({'MOBILE': True, 'LAND': True}), self.tbl({}))[1],
                         'no_points')
        self.add_point(tid, 0, 0)
        item = self.traj.Snapshot(self.state)['list'][1]
        self.assertEqual(self.traj.Fits(item, {'CategoriesHash': {'MOBILE': True}, 'Physics': {}}, self.tbl({}))[1],
                         'unknown_type')


class HeavyWeightTests(unittest.TestCase):
    """Numbers from docs/research/HEAVY-WEIGHT-METRIC.md, verified in v141."""

    def setUp(self):
        self.lua, self.heavy = load('heavy')

# Lua tables iterate by key in Lupa; values() is what a caller means here.

    def unit(self, health, damage, rate, mass, tech=3, categories=None, motion='RULEUMT_Land',
             category='Direct Fire', salvo=1):
        cats = {'MOBILE': True, 'LAND': True, ('TECH%d' % tech): True}
        for name in categories or ():
            cats[name] = True
        weapon = self.lua.table_from({'WeaponCategory': category, 'Damage': damage,
                                      'RateOfFire': rate, 'MuzzleSalvoSize': salvo})
        return self.lua.table_from({
            'CategoriesHash': self.lua.table_from(cats),
            'Physics': self.lua.table_from({'MotionType': motion}),
            'Defense': self.lua.table_from({'Health': health}),
            'Economy': self.lua.table_from({'BuildCostMass': mass}),
            'Weapon': self.lua.table_from({1: weapon})})

    def test_the_owners_ranking_comes_out_of_the_numbers(self):
        titan = self.unit(2400, 45, 10 / 3.0, 480)
        percival = self.unit(7200, 1450, 10 / 43.0, 1280, motion='RULEUMT_Amphibious',
                             categories=('AMPHIBIOUS',))
        brick = self.unit(7500, 118, 2.5, 1280, motion='RULEUMT_Amphibious',
                          categories=('AMPHIBIOUS',))
        harbinger = self.unit(3600, 160, 2.0, 840)
        weights = {name: self.heavy.Weigh(unit)[0] for name, unit in
                   (('titan', titan), ('percival', percival), ('brick', brick),
                    ('harbinger', harbinger))}
        self.assertLess(weights['titan'], weights['percival'])
        self.assertLess(weights['titan'], weights['brick'])
        self.assertLess(weights['harbinger'], weights['percival'])
        self.assertGreater(weights['harbinger'], weights['titan'])
        # Percival and the Brick are a close pair, as in the game.
        self.assertLess(abs(weights['percival'] - weights['brick']) / weights['percival'], 0.2)

    def test_the_documented_numbers_come_out_of_the_formula(self):
        # docs/research/HEAVY-WEIGHT-METRIC.md, the T2 rows: no tier multiplier
        # and no amphibious correction apply, so weight is exactly HP x DPS.
        documented = {
            'percival': (7200, 337, 2426400),
            'brick': (7500, 295, 2212500),
            'othuum': (4700, 412, 1936400),
            'harbinger': (3600, 320, 1152000),
            'titan': (2400, 150, 360000),
            'pillar': (1500, 29, 43500),
        }
        for name, (health, dps, expected) in documented.items():
            unit = self.unit(health, dps, 1, 500, tech=2)
            self.assertEqual(self.heavy.Weigh(unit)[0], expected, name)
        artillery = self.unit(950, 0, 1, 800, tech=2, category='Artillery')
        self.assertEqual(self.heavy.Weigh(artillery)[0], 0)

    def test_artillery_and_snipers_do_not_win(self):
        artillery = self.unit(950, 750, 0.1, 800, category='Artillery')
        self.assertEqual(self.heavy.Weigh(artillery)[1], 'heavy_rank_missing')
        sniper = self.unit(700, 2000, 0.0658, 780)
        percival = self.unit(7200, 1450, 10 / 43.0, 1280, motion='RULEUMT_Amphibious',
                             categories=('AMPHIBIOUS',))
        self.assertLess(self.heavy.Weigh(sniper)[0], self.heavy.Weigh(percival)[0] / 5)

    def test_engineers_sacu_and_experimentals_are_not_heavy(self):
        engineer = self.unit(700, 10, 1, 312, categories=('ENGINEER',))
        sacu = self.unit(16000, 300, 1, 2100, categories=('ENGINEER', 'SUBCOMMANDER'))
        experimental = self.unit(20000, 500, 1, 4000, categories=('EXPERIMENTAL',))
        self.assertEqual(self.heavy.Weigh(engineer)[1], 'engineer')
        self.assertEqual(self.heavy.Weigh(sacu)[1], 'subcommander')
        self.assertEqual(self.heavy.Weigh(experimental)[1], 'experimental')

    def test_a_cheap_amphibious_t2_tank_ranks_below_a_normal_one(self):
        normal = self.unit(1500, 35, 0.833, 198, tech=2)
        amphibious = self.unit(1800, 13.5, 10 / 3.0, 320, tech=2,
                               motion='RULEUMT_Hover', categories=('AMPHIBIOUS',))
        self.assertLess(self.heavy.Weigh(amphibious)[0], self.heavy.Weigh(normal)[0])

    def test_the_override_list_wins_and_is_only_about_disputed_blueprints(self):
        self.heavy.OVERRIDES['uel0202'] = 999999
        try:
            unit = self.unit(1500, 35, 0.833, 198, tech=2)
            weight, reason = self.heavy.Weigh(unit, 'uel0202')
            self.assertEqual(weight, 999999)
            self.assertEqual(reason, 'override')
        finally:
            self.heavy.OVERRIDES['uel0202'] = None

    def test_ranking_is_deterministic_for_equal_weights(self):
        entries = self.lua.table_from({index: self.lua.table_from(entry) for index, entry in enumerate(
            ({'id': 3, 'weight': 10}, {'id': 1, 'weight': 10}, {'id': 2, 'weight': 20}), start=1)})
        ranked = self.heavy.Rank(entries)
        self.assertEqual([entry['id'] for entry in ranked.values()], [2, 1, 3])


if __name__ == '__main__':
    unittest.main()
