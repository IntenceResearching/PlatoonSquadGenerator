"""v165: «закрепление» точки на цели (TRAJECTORY.md 5.1, последний пункт фазы 5).

Владелец: «если есть возможность — ровно как в игре и движке, т.е. да, отслеживание
живучести, снятие при гибели. Если такой возможности нет — не давать игроку
возможность кликать на конкретную цель, только на точку. Атаку по земле через Alt —
оставить». И отдельно: это «не фикс на этой идее, а кларификация движка».

Возможность есть, и вот чем она доказана (все три — аннотации движка в
`FAForever/fa`):

* `IssueFormAttack(units, target: Unit, formation, degrees)` — `engine/Sim.lua`,
  цель у формационного приказа **юнит**, а не позиция;
* `GetUnitById(id)` — `engine/Core.lua`, юнит находится по id (в симе и в UI);
* `Entity:BeenDestroyed()` и `Entity:GetHealth()` — `engine/Sim/Entity.lua`, живучесть
  спрашивается у самого движка. `Unit:IsDead()` в `lua/sim/Unit.lua` помечен
  `@deprecated`, поэтому им не пользуемся.

Поэтому версия делает «как в игре»: клик по точке ставит точку и, если под курсором
есть юнит, **закрепляет** её за ним; приказ идёт по этому юниту, а не по координате;
раз в 30 тиков мод спрашивает, жив ли он, и при гибели снимает точку
(`trajectory_pin_released`). Если движок не отвечает (`GetUnitsInRect` нет,
`GetUnitById` нет), точка ставится обычной: игроку не предлагают кликать цель,
которую мод не сможет отследить.

Alt+click остаётся игровым приказом «атаковать всё по пути»: он не называет цель,
поэтому отменять в нём нечего. Наш перехват клика его не съедает.

Только mock: в игре не запускалось.
"""

import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-165/PlatoonSquadGenerator'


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


class PinModelTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('trajectory')
        self.state = self.model.New()
        self.model.Action(self.state, 'trajectory_create', table(self.lua, {'name': 'raid'}))
        for index, x in enumerate((0, 300, 600), start=1):
            self.add(index, x)

    def add(self, index, x, target=None):
        data = {'id': 1, 'x': x, 'z': 0, 'index': index}
        if target is not None:
            data['target'] = target
        message = self.model.Action(self.state, 'trajectory_point_add', table(self.lua, data))
        self.assertEqual('trajectory_ok', message.key, message.key)
        return message

    def trajectory(self):
        return self.model.Snapshot(self.state).list[1]

    def test_a_click_on_a_unit_pins_the_point(self):
        self.model.Action(self.state, 'trajectory_point_remove', table(self.lua, {'id': 1, 'index': 1}))
        self.model.Action(self.state, 'trajectory_point_remove', table(self.lua, {'id': 1, 'index': 1}))
        self.add(2, 900, target={'id': 4711, 'army': 3, 'kind': 'attack'})
        point = self.trajectory().points[2]
        self.assertEqual(4711, point[4].id)
        self.assertEqual(3, point[4].army)
        self.assertEqual('attack', point[4].kind)

    def test_a_point_without_a_unit_is_a_plain_point(self):
        point = self.trajectory().points[1]
        self.assertIsNone(point[4])

    def test_the_pin_kind_follows_the_army(self):
        self.model.Action(self.state, 'trajectory_point_remove', table(self.lua, {'id': 1, 'index': 1}))
        self.add(1, 100, target={'id': 8, 'army': 1, 'kind': 'repair'})
        self.assertEqual('repair', self.trajectory().points[1][4].kind)

    def test_dragging_keeps_the_pin_unless_it_is_told_otherwise(self):
        self.model.Action(self.state, 'trajectory_point_move',
                          table(self.lua, {'id': 1, 'index': 1, 'x': 5000, 'z': 0}))
        self.model.Action(self.state, 'trajectory_point_add',
                          table(self.lua, {'id': 1, 'x': 500, 'z': 0, 'index': 4,
                                           'target': {'id': 99, 'army': 2}}))
        self.assertEqual(99, self.trajectory().points[4][4].id)
        self.model.Action(self.state, 'trajectory_point_move',
                          table(self.lua, {'id': 1, 'index': 4, 'x': 700, 'z': 0}))
        self.assertEqual(99, self.trajectory().points[4][4].id, 'a drag must not lose the pin')
        self.model.Action(self.state, 'trajectory_point_move',
                          table(self.lua, {'id': 1, 'index': 4, 'x': 720, 'z': 0, 'target': False}))
        self.assertIsNone(self.trajectory().points[4][4], 'false releases the pin')

    def test_a_pinned_point_becomes_an_attack_on_that_unit(self):
        self.model.Action(self.state, 'trajectory_toggle', table(self.lua, {'value': True}))
        self.model.Action(self.state, 'trajectory_point_add',
                          table(self.lua, {'id': 1, 'x': 900, 'z': 0, 'index': 2,
                                           'target': {'id': 4711, 'army': 3}}))
        steps = self.model.Steps(self.trajectory(), 0, 0)
        pinned = []
        for index in range(1, len(steps) + 1):
            step = steps[index]
            if step.target is not None:
                pinned.append(step)
        self.assertEqual(1, len(pinned))
        self.assertEqual('attack', pinned[0].action)
        self.assertEqual(4711, pinned[0].target.id)
        self.assertEqual(900, pinned[0].position[1])

    def test_the_repair_pin_is_a_repair_step(self):
        self.model.Action(self.state, 'trajectory_toggle', table(self.lua, {'value': True}))
        self.model.Action(self.state, 'trajectory_point_add',
                          table(self.lua, {'id': 1, 'x': 900, 'z': 0, 'index': 2,
                                           'target': {'id': 12, 'army': 1, 'kind': 'repair'}}))
        steps = self.model.Steps(self.trajectory(), 0, 0)
        kinds = []
        for index in range(1, len(steps) + 1):
            step = steps[index]
            if step.target is not None:
                kinds.append(step.action)
        self.assertEqual(['repair'], kinds)

    def test_a_dead_target_releases_the_point(self):
        self.add(4, 900, target={'id': 4711, 'army': 3})
        before = self.trajectory().revision
        message = self.model.ReleasePin(self.state, 1, 4, 'dead')
        self.assertEqual('trajectory_pin_released', message.key)
        self.assertEqual(4711, message.args['target'])
        self.assertEqual('dead', message.args.reason)
        self.assertGreater(self.trajectory().revision, before)
        self.assertIsNone(self.trajectory().points[4][4])

    def test_releasing_a_point_without_a_pin_is_refused(self):
        message = self.model.ReleasePin(self.state, 1, 2, 'dead')
        self.assertEqual('trajectory_invalid', message.key)
        self.assertEqual('pin', message.args.reason)

    def test_a_garbage_target_never_becomes_a_pin(self):
        message = self.model.Action(self.state, 'trajectory_point_add',
                                    table(self.lua, {'id': 1, 'x': 900, 'z': 0, 'index': 2,
                                                     'target': {'id': 'наверное', 'army': 3}}))
        self.assertEqual('trajectory_ok', message.key)
        self.assertIsNone(self.model.Snapshot(self.state).list[1].points[1][4])


class PinnedDispatchSourceTests(unittest.TestCase):
    """Сим спрашивает живучесть у движка и падает обратно на точку."""

    def setUp(self):
        self.runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.trajectory = (MOD / 'lua/trajectory.lua').read_text(encoding='utf-8')
        self.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')

    def test_the_engine_functions_are_the_ones_used(self):
        for name in ("rawget(_G,'GetUnitById')", "unit:BeenDestroyed()", "unit:GetHealth()",
                     "rawget(_G,'GetUnitsInRect')"):
            self.assertIn(name, self.runtime)
        # IsDead stays only in the old, pcall-guarded checks of v131; the pin asks
        # BeenDestroyed, because lua/sim/Unit.lua marks IsDead deprecated.
        self.assertIn('unit:BeenDestroyed()', self.runtime)
        self.assertIn('local okDead,dead=D.Pcall(function() return unit:BeenDestroyed() end)',
                      self.runtime)

    def test_a_targeted_order_goes_to_the_unit(self):
        self.assertIn('IssueFormAttack(chosen,pinUnit,g.formation,0)', self.runtime)
        self.assertIn('IssueFormAttack(units,unit,formation,0)', self.runtime)
        # Repair takes no formation in the engine.
        self.assertIn('IssueRepair(units,unit)', self.runtime)
        self.assertIn('IssueRepair(chosen,pinUnit)', self.runtime)

    def test_a_lost_pin_is_written_down_not_silently_downgraded(self):
        self.assertIn("assemblyLog(g,'trajectory_pin_lost'", self.runtime)
        self.assertIn("event=trajectory_pin_released", self.runtime)

    def test_the_liveness_pass_is_bounded_and_on_an_interval(self):
        self.assertIn('TRAJECTORY_PIN_INTERVAL=30', self.runtime)
        self.assertIn('TRAJECTORY_PIN_CHECKS=8', self.runtime)
        self.assertIn('if checked>=budget then break end', self.runtime)
        self.assertIn('self.lastPinCheck', self.runtime)

    def test_the_pin_rides_on_the_click_without_a_second_mode(self):
        self.assertIn("if action=='trajectory_point_add' and type(data)=='table' and data.target==nil then",
                      self.runtime)
        self.assertIn('event=trajectory_pin_added', self.runtime)
        self.assertIn('event=trajectory_pin_unavailable', self.runtime)

    def test_no_engine_answer_means_no_pin_at_all(self):
        # Without GetUnitsInRect nothing is pinned: the player is never asked to aim
        # at a target the mod cannot follow.
        self.assertIn("if type(rect)~='function' and type(rect)~='cfunction' then return nil,'unavailable' end",
                      self.runtime)
        self.assertIn('TRAJECTORY_PIN_PICK_RADIUS', self.runtime)

    def test_alt_click_stays_the_engine_order(self):
        self.assertIn('if event.Modifiers.Alt then return previous(self,event) end', self.ui)

    def test_the_release_keeps_the_model_and_the_marker_in_step(self):
        self.assertIn('TRAJECTORY.ReleasePin(state,id,index,reason)', self.runtime)
        self.assertIn('if type(TRAJECTORY.Sync)==\'function\' then TRAJECTORY.Sync(state,self.army) end',
                      self.runtime)


if __name__ == '__main__':
    unittest.main()
