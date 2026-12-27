"""v162: четыре решения владельца (2026-12-27) записаны и проверены кодом.

Ответы владельца дословно:

1. `HEAVY_OVERRIDE` — **«Никаких блюпринтов»**. Ручных весов нет, порядок целиком
   считает формула. Механизм остаётся пустой заготовкой (его используют старые
   наборы), но в поставляемом файле таблица обязана быть пустой — это и
   проверяется.
2. ПВО — «Сквад с ПВО. Не "одна единица", хотя в контексте единица = полный
   сквад, то да. **На всю группу один сквад с ПВО**, будь то 1 экспа или 3, в
   одном скваде (3 экспы и 5 отрядов)». Значит: волна продвигает **ровно один**
   сквад с ПВО (лучший тир), остальные идут по весу; второй и третий сквады с ПВО
   ничего не выигрывают. ПВО остаётся приоритетом, не требованием.
3. `Precise Group` — **сохранять маршрут завода «на потом»**. Траектория его не
   стирает, и при выключенной траектории группа возвращается к своему маршруту.
4. Поправка 0,5 к «дешёвым амфибиям» — **только Т2** (уже так в `heavy.lua`;
   теперь это закреплено тестом, чтобы её не расширили случайно).

Только mock: в игре не запускалось.
"""

import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-162/PlatoonSquadGenerator'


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


def bp(tech=2, mass=300, health=2000, dps=100, amphibious=True, aa=False):
    categories = {'MOBILE': True, 'LAND': True, 'TECH%d' % tech: True}
    if amphibious:
        categories['AMPHIBIOUS'] = True
    if aa:
        categories['ANTIAIR'] = True
    return {'CategoriesHash': categories,
            'Defense': {'Health': health},
            'Economy': {'BuildCostMass': mass},
            'Weapon': [{'WeaponCategory': 'Direct Fire', 'Damage': dps,
                        'RateOfFire': 1, 'MuzzleSalvoSize': 1}]}


class HeavyOverrideIsEmptyTests(unittest.TestCase):
    """Ответ 1: никаких блюпринтов."""

    def test_the_shipped_table_has_no_entries(self):
        source = (MOD / 'lua/heavy.lua').read_text(encoding='utf-8')
        self.assertIn('Module.OVERRIDES = {}', source)

    def test_no_blueprint_id_is_pinned_in_the_source(self):
        source = (MOD / 'lua/heavy.lua').read_text(encoding='utf-8')
        start = source.index('Module.OVERRIDES = {}')
        # Nothing may be added to the table between its declaration and the next
        # declaration of the module.
        tail = source[start:start + 400]
        self.assertNotIn('] =', tail.split('Module.AMPHIBIOUS_HALF_FROM_TECH')[0])

    def test_the_weight_is_the_formula(self):
        lua, heavy = load('heavy')
        weight, reason = heavy.Weigh(table(lua, bp(tech=2, mass=300, health=2000, dps=100)), 'uel0202')
        # HP x DPS = 200 000, cheap amphibious T2 counts half, T3 not doubled here.
        self.assertEqual(100000, weight)
        self.assertIsNone(reason)


class AmphibiousCorrectionTests(unittest.TestCase):
    """Ответ 4: поправка 0,5 — только Т2."""

    def weight(self, tech, mass=300):
        lua, heavy = load('heavy')
        return heavy.Weigh(table(lua, bp(tech=tech, mass=mass)), None)

    def test_a_cheap_amphibious_t2_counts_half(self):
        self.assertEqual(100000, self.weight(2)[0])

    def test_a_cheap_amphibious_t3_is_not_halved(self):
        # T3 doubles the weight and the amphibious correction does not apply.
        self.assertEqual(400000, self.weight(3)[0])

    def test_a_cheap_amphibious_t1_is_not_halved(self):
        self.assertEqual(200000, self.weight(1)[0])

    def test_an_expensive_t2_amphibian_is_not_halved(self):
        self.assertEqual(200000, self.weight(2, mass=1200)[0])

    def test_the_switch_is_t2_on_both_ends(self):
        lua, heavy = load('heavy')
        self.assertEqual(2, int(heavy.AMPHIBIOUS_HALF_FROM_TECH))
        self.assertEqual(2, int(heavy.AMPHIBIOUS_HALF_UNTIL_TECH))


class OneAntiAirSquadPerGroupTests(unittest.TestCase):
    """Ответ 2: один сквад с ПВО на всю группу."""

    def setUp(self):
        self.lua, self.model = load('experimental')

    def squads(self, items):
        return table(self.lua, items)

    def order(self, items):
        ordered, aa = self.model.GroupOrder(self.squads(items))
        return [ordered[index].id for index in range(1, len(ordered) + 1)], aa

    def test_one_anti_air_squad_comes_second_and_the_rest_by_weight(self):
        order, aa = self.order([
            {'id': 1, 'aaTier': 3, 'heavy': {'t3': 2, 't2': 0, 't1': 0, 'score': 500}},
            {'id': 2, 'aaTier': 2, 'heavy': {'t3': 0, 't2': 1, 't1': 0, 'score': 900}},
            {'id': 3, 'aaTier': 0, 'heavy': {'t3': 3, 't2': 0, 't1': 0, 'score': 1200}},
            {'id': 4, 'aaTier': 1, 'heavy': {'t3': 0, 't2': 0, 't1': 1, 'score': 100}},
        ])
        self.assertEqual(order[0], 1)          # the best anti-air squad first
        self.assertEqual(aa['id'], 1)
        self.assertEqual(aa['count'], 3)
        self.assertEqual(sorted(order[1:]), [2, 3, 4])
        # and the second anti-air squad does not jump ahead of the heavy one
        self.assertEqual(order[1], 3)

    def test_the_marked_squad_outranks_anti_air(self):
        order, aa = self.order([
            {'id': 1, 'aaTier': 3, 'heavy': {'t3': 1, 't2': 0, 't1': 0, 'score': 400}},
            {'id': 2, 'explicit': True, 'aaTier': 0,
             'heavy': {'t3': 0, 't2': 0, 't1': 0, 'score': 10}},
        ])
        self.assertEqual(order[0], 2)
        self.assertEqual(order[1], 1)
        self.assertEqual(aa['id'], 1)

    def test_a_marked_anti_air_squad_is_not_promoted_twice(self):
        order, aa = self.order([
            {'id': 1, 'explicit': True, 'aaTier': 3,
             'heavy': {'t3': 1, 't2': 0, 't1': 0, 'score': 400}},
            {'id': 2, 'aaTier': 0, 'heavy': {'t3': 1, 't2': 0, 't1': 0, 'score': 300}},
        ])
        self.assertEqual(order, [1, 2])
        self.assertIsNone(aa['id'])

    def test_no_anti_air_is_not_a_refusal(self):
        order, aa = self.order([
            {'id': 2, 'aaTier': 0, 'heavy': {'t3': 0, 't2': 1, 't1': 0, 'score': 10}},
            {'id': 1, 'aaTier': 0, 'heavy': {'t3': 1, 't2': 0, 't1': 0, 'score': 20}},
        ])
        self.assertEqual(aa['count'], 0)
        self.assertIsNone(aa['id'])
        self.assertEqual(sorted(order), [1, 2])

    def test_the_same_input_gives_the_same_order_twice(self):
        items = [
            {'id': 3, 'aaTier': 2, 'heavy': {'t3': 0, 't2': 1, 't1': 0, 'score': 50}},
            {'id': 1, 'aaTier': 2, 'heavy': {'t3': 0, 't2': 1, 't1': 0, 'score': 50}},
            {'id': 2, 'aaTier': 0, 'heavy': {'t3': 1, 't2': 0, 't1': 0, 'score': 50}},
        ]
        self.assertEqual(self.order(items)[0], self.order(items)[0])
        # equal tier, equal weight -> the lower id takes the anti-air slot
        self.assertEqual(self.order(items)[1]['id'], 1)

    def test_the_input_list_is_not_reordered_in_place(self):
        items = [{'id': 2, 'aaTier': 3, 'heavy': {'score': 10}},
                 {'id': 1, 'aaTier': 0, 'heavy': {'score': 99}}]
        squads = self.squads(items)
        self.model.GroupOrder(squads)
        self.assertEqual([squads[index].id for index in range(1, 3)], [2, 1])

    def test_the_wave_order_is_used_by_the_runtime_and_logged(self):
        source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        body = source.split('function Methods:WaveSquads(', 1)[1].split('function Methods:ExperimentalWavePlan(', 1)[0]
        self.assertIn('EXPERIMENTAL.GroupOrder(list)', body)
        self.assertIn("experimentalLog('experimental_aa'", body)
        self.assertIn('rule=one_per_group', body)


class PreciseKeepsTheFactoryRouteTests(unittest.TestCase):
    """Ответ 3: маршрут завода у Precise-группы сохраняется «на потом»."""

    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_the_plan_route_still_answers_when_no_trajectory_does(self):
        body = self.source.split('function Methods:ReadRoute(', 1)[1]
        body = body.split('function Methods:', 1)[0]
        self.assertIn('local plan=g.plans[g.planIndex]', body)
        self.assertIn('g.route', body)

    def test_a_trajectory_never_writes_the_groups_route(self):
        # Assigning or enabling a trajectory is model state; the group's own route and
        # plan are not touched anywhere in the trajectory actions.
        actions = self.source.split('function Methods:TrajectoryAction(', 1)[1]
        actions = actions.split('function Methods:', 1)[0]
        self.assertNotIn('g.route=', actions)
        self.assertNotIn('g.plans=nil', actions)

    def test_turning_the_trajectory_off_returns_the_group_to_its_route(self):
        body = self.source.split('function Methods:ReadRoute(', 1)[1]
        body = body.split('function Methods:', 1)[0]
        self.assertIn('g.routeFromTrajectory=nil', body)


class VersionTests(unittest.TestCase):
    def test_the_version_and_uid_are_v162(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_162"', info)
        self.assertIn('version = 162', info)

    def test_the_loader_reads_the_v162_globals(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        for name in ('PSGComposition162', 'PSGSacu162', 'PSGExperimental162'):
            self.assertIn(f"rawget(_G,'{name}')", runtime, name)


if __name__ == '__main__':
    unittest.main()
