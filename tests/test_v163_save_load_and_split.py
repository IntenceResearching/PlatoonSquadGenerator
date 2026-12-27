"""v163: потеря состояния при save/load и смешанный сквад (§8 и §12 п.1).

Две вещи, которые оставались словами в постановке.

**§8, загрузка сохранения.** «Траектории и `phase` обязаны пережить save/load; если
состояние потеряно — `trajectory_lost`, траектория выключается до подтверждения
игроком, а не „угадывается“». Изнутри мода проверяемо ровно одно: осталась ли в
таблице сценария отметка сессии, в которой траектории были, при пустой модели перед
нами. Это и есть потеря: вкладка выключает себя, пишет
`trajectory_lost reason=save_load count=…`, а включает её обратно только игрок —
и это подтверждение (`trajectory_restored reason=player_confirmed`). Нагрузка
состояния заново не выдумывается.

Отметка — **на армию**: две человеческие армии грузят два рантайма, и пустая модель
одной не должна выглядеть потерей у другой.

**§12 п.1, смешанный сквад.** Решение принято раньше и не отменялось: смешанный
сквад **делится** по проходимости, без предупреждения и без отказа — «сказать и не
отправить» было отвергнуто владельцем. Здесь это закреплено проверками, чтобы
поведение не поменялось молча.

Только mock: в игре save/load не проверялся ни разу.
"""

import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-163/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


def table(lua, value):
    if isinstance(value, dict):
        made = lua.table()
        for key, item in value.items():
            made[key] = table(lua, item)
        return made
    if isinstance(value, (list, tuple)):
        return lua.table(*[table(lua, item) for item in value])
    return value


def blueprint(motion='RULEUMT_Land', categories=None):
    hash_ = {'MOBILE': True}
    for name in (categories or ['LAND', 'TECH2']):
        hash_[name] = True
    return {'CategoriesHash': hash_, 'Physics': {'MotionType': motion}}


class SaveLoadTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('trajectory')
        # The scenario table is the one thing a load is known to keep.
        self.scenario = self.lua.table()
        self.lua.globals().ScenarioInfo = self.scenario

    def session(self):
        return self.model.New()

    def with_trajectories(self, army=1):
        state = self.model.AttachSession(self.session(), army)
        self.model.Action(state, 'trajectory_toggle', {'value': True})
        self.model.Action(state, 'trajectory_create', {'name': 'A'})
        self.model.Action(state, 'trajectory_create', {'name': 'B'})
        self.model.Sync(state, army)
        return state

    def test_a_fresh_scenario_is_not_a_loss(self):
        state = self.model.AttachSession(self.session(), 1)
        self.assertIsNone(state.lost)
        self.assertFalse(state.enabled)

    def test_the_marker_follows_the_state(self):
        self.with_trajectories(1)
        marker = self.scenario[self.model.SESSION_MARKER]
        self.assertTrue(marker['valid'])
        self.assertEqual(marker['byArmy']['1']['count'], 2)

    def test_a_lost_state_switches_the_tab_off_and_says_why(self):
        self.with_trajectories(1)
        # A load: the scenario survived, the model did not.
        fresh = self.model.AttachSession(self.session(), 1)
        self.assertFalse(fresh.enabled)
        self.assertEqual(fresh.lost['reason'], 'save_load')
        self.assertEqual(fresh.lost['count'], 2)

    def test_the_loss_is_not_written_over_before_the_player_confirms(self):
        self.with_trajectories(1)
        fresh = self.model.AttachSession(self.session(), 1)
        self.model.Sync(fresh, 1)
        marker = self.scenario[self.model.SESSION_MARKER]['byArmy']['1']
        self.assertEqual(marker['count'], 2, 'the evidence must survive until confirmed')

    def test_the_player_turning_it_on_is_the_confirmation(self):
        self.with_trajectories(1)
        fresh = self.model.AttachSession(self.session(), 1)
        self.assertTrue(self.model.Confirm(fresh, 1))
        self.assertIsNone(fresh.lost)
        marker = self.scenario[self.model.SESSION_MARKER]['byArmy']['1']
        self.assertEqual(marker['count'], 0)
        self.assertFalse(self.model.Confirm(fresh, 1))

    def test_the_snapshot_publishes_the_loss(self):
        self.with_trajectories(1)
        fresh = self.model.AttachSession(self.session(), 1)
        snapshot = self.model.Snapshot(fresh)
        self.assertEqual(snapshot['lost']['reason'], 'save_load')
        self.assertEqual(snapshot['lost']['count'], 2)
        self.assertFalse(snapshot['on'])

    def test_another_armys_empty_model_is_not_a_loss(self):
        self.with_trajectories(1)
        other = self.model.AttachSession(self.session(), 2)
        self.assertIsNone(other.lost)

    def test_two_instances_for_one_army_fail_closed(self):
        first = self.model.AttachSession(self.session(), 1)
        self.model.Action(first, 'trajectory_toggle', {'value': True})
        self.model.Action(first, 'trajectory_create', {'name': 'A'})
        self.model.Sync(first, 1)
        second = self.model.New()
        self.model.Action(second, 'trajectory_toggle', {'value': True})
        self.model.Action(second, 'trajectory_create', {'name': 'B'})
        guarded = self.model.AttachSession(second, 1)
        self.assertEqual(guarded.lost['reason'], 'second_instance')

    def test_no_scenario_table_means_no_marker_and_no_loss(self):
        self.lua.globals().ScenarioInfo = self.lua.eval('nil')
        state = self.model.AttachSession(self.session(), 1)
        self.assertIsNone(state.lost)


class RuntimeSaveLoadTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def body(self, name):
        start = self.source.index(f'function Methods:{name}(')
        return self.source[start:start + 2600]

    def test_attaching_a_state_first_logs_the_loss(self):
        # The model owns the session; the runtime only reports it.
        body = (MOD / 'lua/trajectory.lua').read_text(encoding='utf-8')
        attach = body.split('function Methods:TrajectoryState(', 1)[1].split('function Methods:', 1)[0]
        self.assertIn('Module.AttachSession(Module.New(), self.army)', attach)
        self.assertIn('trajectory_lost reason=', attach)

    def test_every_action_syncs_the_marker_and_a_toggle_confirms(self):
        body = (MOD / 'lua/trajectory.lua').read_text(encoding='utf-8')
        action = body.split('function Methods:TrajectoryAction(', 1)[1].split('function Methods:', 1)[0]
        self.assertIn('Module.Confirm(state, self.army)', action)
        self.assertIn('trajectory_restored reason=player_confirmed', action)
        self.assertIn('Module.Sync(state, self.army)', action)


class MixedSquadTests(unittest.TestCase):
    """§12 п.1: смешанный сквад делится, без предупреждения и без отказа."""

    def setUp(self):
        self.lua, self.model = load('trajectory')

    def select(self, trajectory, entries, terrain):
        env = table(self.lua, {'Radius': 0, 'Terrain': None})
        env['Terrain'] = self.lua.eval('function(x, z) return %r end' % terrain)
        return self.model.Select(table(self.lua, trajectory), table(self.lua, entries), env)

    def trajectory(self, wet=True, dry=True):
        points = []
        if wet:
            points.append([100, 0, 100])
        if dry:
            points.append([200, 0, 200])
        return {'enabled': True, 'mode': 'precise', 'points': points,
                'filter': {'land': True, 'sea': True, 'air': True}}

    def test_a_mixed_squad_is_split_not_refused(self):
        entries = [
            {'unit': 'tank', 'blueprint': blueprint('RULEUMT_Land')},
            {'unit': 'ship', 'blueprint': blueprint('RULEUMT_Water', ['NAVAL', 'TECH2'])},
            {'unit': 'plane', 'blueprint': blueprint('RULEUMT_Air', ['AIR', 'TECH2'])},
        ]
        # Both points wet: the tank cannot walk, the ship and the plane can.
        route = self.trajectory(wet=True, dry=False)
        fit, excluded = self.select(route, entries, -5)
        self.assertEqual(len(fit), 2)
        self.assertEqual(len(excluded), 1)
        self.assertEqual(excluded[1]['unit'], 'tank')
        self.assertIn('point_wet', excluded[1]['reason'])

    def test_the_split_is_logged_and_not_a_refusal(self):
        source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn("'trajectory_route_split'", source)
        self.assertIn('kept=', source)
        self.assertIn('excluded=', source)
        split = source.split("assemblyLog(g,'trajectory_route_split'", 1)[1][:600]
        self.assertIn('reason=', split)

    def test_a_squad_that_fits_everywhere_is_not_split(self):
        entries = [{'unit': 'plane', 'blueprint': blueprint('RULEUMT_Air', ['AIR'])}]
        fit, excluded = self.select(self.trajectory(), entries, -5)
        self.assertEqual(len(fit), 1)
        self.assertEqual(len(excluded), 0)

    def test_nothing_waterless_is_invented_for_a_dry_route(self):
        entries = [{'unit': 'ship', 'blueprint': blueprint('RULEUMT_Water', ['NAVAL'])}]
        fit, excluded = self.select(self.trajectory(wet=False, dry=True), entries, 10)
        self.assertEqual(len(fit), 0)
        self.assertIn('point_dry', excluded[1]['reason'])


class VersionTests(unittest.TestCase):
    def test_the_version_and_uid_are_v163(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_163"', info)
        self.assertIn('version = 163', info)

    def test_the_loader_reads_the_v163_globals(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        for name in ('PSGComposition163', 'PSGSacu163', 'PSGExperimental163'):
            self.assertIn(f"rawget(_G,'{name}')", runtime, name)


if __name__ == '__main__':
    unittest.main()
