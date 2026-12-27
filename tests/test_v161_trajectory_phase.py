"""v161: чередование и соединение — счётчик в модели, а не в группе (§3.2–3.3).

Фаза 3 постановки (`docs/design/TRAJECTORY.md` §9 п.3) требует: маршрут по точкам,
`Precise`/`Alternate`, «Соединение», детерминированность на двух клиентах и запрет
цепочек. Маршрут, режимы и запрет цепочек были сделаны раньше (v146–v149). Чего не
было — того, о чём §3.2 говорит прямо: **счётчик — `trajectory.phase`, в sim,
детерминированный, на пару «группа ↔ траектория»**. Вместо него жил бит на группе
(`g.trajectoryTurn`), и это ломалось на трёх вещах:

* группу пересобрали (новое ралли, сквад завершён) — бит умер вместе с ней, и
  чередование начиналось заново с «своего» маршрута;
* две группы на одной траектории вели каждый свой бит, а снапшот показывал
  `phase = 0` всегда, потому что поле никто не двигал;
* в логе не было ни числа фазы, ни того, какой стороной чередования пошёл приказ.

Что проверяется здесь:

* модель: фаза начинается с 0 и растёт по одному на выдачу; она **на пару**, а не
  на группу и не на армию; переживает правку точек и удаление соседней траектории;
  публикуется в снапшоте (и на пару, и итогом на траекторию);
* маршрут: без явного бита `Route` берёт фазу из модели — `Alternate` даёт «свой,
  траектория, свой, траектория», `Precise` идёт по траектории всегда, а соединённая
  пара чередует **две траектории** и никогда не отдаёт «свой» маршрут;
* запреты: цепочка длиннее двух, Precise в соединении, ссылка на себя;
* детерминированность: два независимых состояния с одинаковыми действиями дают
  одинаковую последовательность маршрутов и фаз;
* рантайм: `RecordDispatch` двигает счётчик модели, зеркалит его в бит роутера и
  пишет `trajectory_phase … went=…`; `trajectory_route` цитирует фазу.

Только mock: в игре не запускалось, и то, что два клиента действительно сойдутся,
отсюда не следует — это следует из того, что фаза живёт в состоянии модели.
"""

import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-161/PlatoonSquadGenerator'


def load():
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / 'lua/trajectory.lua').read_text(encoding='utf-8'))


class Base(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load()
        self.state = self.model.New()
        self.act('trajectory_toggle', {'value': True})

    def act(self, action, data):
        """Actions get a real Lua table: a Python dict would hand Lua a wrapper, and
        the model reads `data.id` with `type(...) == 'number'`."""
        return self.model.Action(self.state, action,
                                 self.lua.table(**data) if data else self.lua.table())

    # --- fixtures ---------------------------------------------------------
    def create(self, name='T', mode='alternate', points=None):
        made = self.act('trajectory_create', {'name': name})
        ident = made['args']['id']
        if mode:
            self.act('trajectory_mode', {'id': ident, 'mode': mode})
        for x, z in (points or [(100, 100), (200, 200)]):
            self.act('trajectory_point_add', {'id': ident, 'x': x, 'z': z})
        return ident

    def assign(self, ident, group):
        return self.act('trajectory_assign', {'id': ident, 'groupId': group})

    def route(self, group, turn=None):
        snapshot = self.model.Snapshot(self.state)
        if turn is None:
            return self.model.Route(snapshot, group, 0, 0)
        return self.model.Route(snapshot, group, 0, 0, turn)

    def sides(self, group, count, turn=None):
        """`trajectory` / `own` for `count` dispatches, advancing the model each time.

        `Route` answers a bare `nil` when this dispatch is the group's own route, and
        `steps, trajectory` otherwise -- the shape v146 defined."""
        seen, trajectory = [], None
        for _ in range(count):
            answer = self.route(group, turn)
            if answer is None or not isinstance(answer, tuple):
                seen.append('own')
                trajectory = None
            else:
                steps, found = answer
                seen.append('trajectory' if steps is not None else 'own')
                trajectory = found
            assigned = self.model.Assigned(self.model.Snapshot(self.state), group)
            if assigned:
                self.model.Advance(self.state, assigned['id'], group)
        return seen, trajectory


class PhaseTests(Base):
    def test_a_fresh_pair_is_on_the_own_side(self):
        ident = self.create()
        self.assertEqual(self.model.Phase(self.state, ident, 1), 0)
        self.assertFalse(self.model.Turn(self.state, ident, 1))

    def test_the_counter_grows_by_one_per_dispatch(self):
        ident = self.create()
        self.assertEqual(self.model.Advance(self.state, ident, 1), 1)
        self.assertTrue(self.model.Turn(self.state, ident, 1))
        self.assertEqual(self.model.Advance(self.state, ident, 1), 2)
        self.assertFalse(self.model.Turn(self.state, ident, 1))

    def test_the_counter_is_per_pair_not_per_group_or_army(self):
        left, right = self.create('A'), self.create('B')
        self.model.Advance(self.state, left, 1)
        self.assertEqual(self.model.Phase(self.state, left, 1), 1)
        # another group on the same trajectory is untouched
        self.assertEqual(self.model.Phase(self.state, left, 2), 0)
        # the same group on another trajectory is untouched
        self.assertEqual(self.model.Phase(self.state, right, 1), 0)

    def test_the_trajectory_total_is_the_sum_of_its_pairs(self):
        ident = self.create()
        self.model.Advance(self.state, ident, 1)
        self.model.Advance(self.state, ident, 1)
        self.model.Advance(self.state, ident, 2)
        entry = self.model.Snapshot(self.state)['list'][1]
        self.assertEqual(entry['phase'], 3)

    def test_the_snapshot_publishes_the_counters(self):
        ident = self.create()
        self.model.Advance(self.state, ident, 1)
        snapshot = self.model.Snapshot(self.state)
        self.assertEqual(snapshot['phases']['%d:1' % ident], 1)
        self.assertEqual(snapshot['list'][1]['phases'][1], 1)

    def test_editing_the_points_does_not_reset_the_phase(self):
        ident = self.create()
        self.model.Advance(self.state, ident, 1)
        self.act('trajectory_point_add', {'id': ident, 'x': 300, 'z': 300})
        self.assertEqual(self.model.Phase(self.state, ident, 1), 1)

    def test_deleting_another_trajectory_does_not_reset_the_phase(self):
        keep, other = self.create('keep'), self.create('other')
        self.model.Advance(self.state, keep, 1)
        self.act('trajectory_delete', {'id': other})
        self.assertEqual(self.model.Phase(self.state, keep, 1), 1)


class RouteSidesTests(Base):
    def test_alternate_walks_own_then_trajectory_then_own(self):
        ident = self.create(mode='alternate')
        self.assign(ident, 1)
        sides, last = self.sides(1, 4)
        self.assertEqual(sides, ['own', 'trajectory', 'own', 'trajectory'])
        self.assertEqual(last['id'], ident)

    def test_precise_ignores_the_phase(self):
        ident = self.create(mode='precise')
        self.assign(ident, 1)
        sides, _ = self.sides(1, 3)
        self.assertEqual(sides, ['trajectory', 'trajectory', 'trajectory'])

    def test_a_joined_pair_alternates_between_two_trajectories(self):
        left = self.create('A')
        right = self.create('B')
        self.assign(left, 1)
        linked = self.act('trajectory_link', {'id': left, 'otherId': right})
        self.assertEqual(linked['key'], 'trajectory_ok')
        seen = []
        for _ in range(4):
            steps, found = self.route(1)
            seen.append(found['id'])
            self.model.Advance(self.state, left, 1)
        self.assertEqual(seen, [right, left, right, left])

    def test_an_explicit_turn_still_wins(self):
        ident = self.create(mode='alternate')
        self.assign(ident, 1)
        self.assertIsNone(self.route(1, False))
        answer = self.route(1, True)
        self.assertIsNotNone(answer)
        self.assertIsNotNone(answer[0])

    def test_two_groups_on_one_trajectory_keep_separate_phases(self):
        ident = self.create(mode='alternate')
        self.assign(ident, 1)
        self.assign(ident, 2)
        self.sides(1, 1)                       # group 1 takes its own side
        sides, _ = self.sides(2, 2)            # group 2 starts from its own side too
        self.assertEqual(sides, ['own', 'trajectory'])


class BanTests(Base):
    def test_a_chain_longer_than_two_is_refused(self):
        left = self.create('A')
        right = self.create('B')
        third = self.create('C')
        self.act('trajectory_link', {'id': left, 'otherId': right})
        refused = self.act('trajectory_link', {'id': third, 'otherId': right})
        self.assertEqual(refused['key'], 'trajectory_link_chain')

    def test_a_precise_trajectory_cannot_be_linked(self):
        left = self.create('A', mode='precise')
        right = self.create('B')
        refused = self.act('trajectory_link', {'id': left, 'otherId': right})
        self.assertEqual(refused['key'], 'trajectory_link_invalid')
        self.assertEqual(refused['args']['reason'], 'mode')

    def test_a_link_to_itself_is_refused(self):
        left = self.create('A')
        refused = self.act('trajectory_link', {'id': left, 'otherId': left})
        self.assertEqual(refused['key'], 'trajectory_link_invalid')
        self.assertEqual(refused['args']['reason'], 'self')


class DeterminismTests(unittest.TestCase):
    def script(self):
        lua, model = load()
        state = model.New()
        model.Action(state, 'trajectory_toggle', {'value': True})
        left = model.Action(state, 'trajectory_create', {'name': 'A'})['args']['id']
        right = model.Action(state, 'trajectory_create', {'name': 'B'})['args']['id']
        for ident in (left, right):
            model.Action(state, 'trajectory_mode', {'id': ident, 'mode': 'alternate'})
            for x in (100, 200):
                model.Action(state, 'trajectory_point_add',
                             {'id': ident, 'x': x, 'z': x})
        model.Action(state, 'trajectory_assign', {'id': left, 'groupId': 1})
        model.Action(state, 'trajectory_assign', {'id': left, 'groupId': 2})
        model.Action(state, 'trajectory_link', {'id': left, 'otherId': right})
        seen = []
        for _ in range(6):
            snapshot = model.Snapshot(state)
            for group in (1, 2):
                answer = model.Route(snapshot, group, 0, 0)
                trajectory = None
                if isinstance(answer, tuple) and len(answer) > 1:
                    trajectory = answer[1]
                seen.append((group,
                             trajectory['id'] if trajectory else None,
                             model.Phase(state, left, group)))
            for group in (1, 2):
                model.Advance(state, left, group)
        return seen

    def test_the_same_actions_give_the_same_routes_and_phases(self):
        first = self.script()
        second = self.script()
        self.assertEqual(first, second)
        # and the phases really moved: 0,1,2,3,4,5 for each group
        self.assertEqual([phase for _, _, phase in first],
                         [0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5])


class RuntimeWiringTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def body(self, name, limit=3000):
        start = self.source.index(f'function Methods:{name}(')
        return self.source[start:start + limit]

    def test_the_dispatch_advances_the_models_counter(self):
        body = self.body('RecordDispatch')
        self.assertIn('TRAJECTORY.Advance(self:TrajectoryState()', body)
        self.assertIn('TRAJECTORY.Assigned(', body)
        self.assertIn("assemblyLog(g,'trajectory_phase'", body)
        self.assertIn('went=', body)

    def test_the_group_bit_is_derived_from_the_counter(self):
        body = self.body('RecordDispatch')
        self.assertIn('g.trajectoryTurn=math.mod(phase,2)==1', body)
        # and the old rule still stands when no trajectory is assigned
        self.assertIn('g.trajectoryTurn=not (g.routeFromTrajectory==true)', body)

    def test_the_route_log_quotes_the_phase(self):
        body = self.body('ReadRoute')
        self.assertIn('phase=', body)
        self.assertIn('TRAJECTORY.Phase(', body)

    def test_the_alternation_bit_is_still_read_not_written_by_read_route(self):
        body = self.body('ReadRoute')
        self.assertIn('g.trajectoryTurn', body)
        self.assertNotIn('g.trajectoryTurn=not', body)

    def test_the_model_may_be_missing_without_breaking_the_dispatch(self):
        self.assertIn("type(TRAJECTORY.Assigned)=='function'", self.source)
        self.assertIn("type(TRAJECTORY.Advance)=='function'", self.source)


class VersionTests(unittest.TestCase):
    def test_the_version_and_uid_are_v161(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_161"', info)
        self.assertIn('version = 161', info)

    def test_the_loader_reads_the_v161_globals(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        for name in ('PSGComposition161', 'PSGSacu161', 'PSGExperimental161'):
            self.assertIn(f"rawget(_G,'{name}')", runtime, name)


if __name__ == '__main__':
    unittest.main()
