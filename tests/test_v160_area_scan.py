"""v160: с какой областью скан ищет эксперименталов (§11.3 постановки).

До v160 скан (§153) умел: родное перечисление армии, прямоугольник до чтения
блюпринта, «idle **и** пустая очередь», сортировку по `EntityId` и один проход на
период. Не было того, что §11.3 называет своим: **области**. Область была только
та, что нарисовал игрок, а если он её не ставил — не было никакой, и «загребание
по области» не отличалось от «загребания везде».

Что проверяется здесь:

* модель: радиус области (клампы), построение областей по якорям, детерминизм
  порядка, попадание в круг и в квадрат SCD, расстояние для лога, и правило
  «внутри области — значит опознан» рядом со старыми «idle» и «zone»;
* реестр: вердикт по области едет вместе с записью (`inArea`, `area`,
  `distance`), а не остаётся внутри прохода;
* рантайм: якоря берутся из первой точки траектории сквада, иначе из ралли;
  область игрока главнее; `experimental_candidate` пишется **до** того, как
  реестр что-то с ней сделал (E-19); очередь перечитывается прямо перед
  слиянием и перед приказом волне;
* версия и UID — 160.

Только mock: ни одного запуска в игре. Что скан действительно нашёл
экспериментала на карте, отсюда не следует.
"""

import re
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-160/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


def items(lua_table):
    """A Lua array as a Python list: iterating a Lua table in Python yields keys."""
    return [lua_table[index] for index in range(1, len(lua_table) + 1)]


def table(lua, value):
    """Python data as a real Lua table: `table_from` leaves dicts as Python objects,
    and the model then reads them with Lua rules (`missing key is nil`)."""
    if isinstance(value, dict):
        made = lua.table()
        for key, item in value.items():
            made[key] = table(lua, item)
        return made
    if isinstance(value, (list, tuple)):
        return lua.table(*[table(lua, item) for item in value])
    return value


class ScanRadiusTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def test_the_radius_is_clamped_and_has_a_default(self):
        self.assertEqual(self.model.ScanRadius(10), 80)
        self.assertEqual(self.model.ScanRadius(99999), 3000)
        self.assertEqual(self.model.ScanRadius(self.lua.eval('nil')), 400)
        self.assertEqual(self.model.ScanRadius('не число'), 400)

    def test_the_period_is_a_model_number(self):
        self.assertEqual(self.model.SCAN_PERIOD_DEFAULT, 30)

    def test_the_radius_limits_are_ordered(self):
        self.assertLess(self.model.SCAN_RADIUS_MIN, self.model.SCAN_RADIUS_DEFAULT)
        self.assertLess(self.model.SCAN_RADIUS_DEFAULT, self.model.SCAN_RADIUS_MAX)


class AreasTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def areas(self, anchors, radius=400):
        return self.model.Areas(table(self.lua, anchors), radius)

    def test_one_area_per_centre_and_the_strongest_source_wins(self):
        areas = self.areas([{'x': 100, 'z': 100, 'source': 'rally'},
                            {'x': 100.2, 'z': 100, 'source': 'trajectory'},
                            {'x': 900, 'z': 900, 'source': 'rally'}])
        self.assertEqual(len(areas), 2)
        first, second = items(areas)
        self.assertEqual(first.source, 'trajectory')
        self.assertEqual(second.source, 'rally')
        self.assertEqual(first.radius, 400)

    def test_the_order_does_not_depend_on_the_input_order(self):
        left = self.areas([{'x': 300, 'z': 100}, {'x': 100, 'z': 300}])
        right = self.areas([{'x': 100, 'z': 300}, {'x': 300, 'z': 100}])
        self.assertEqual([(a.x, a.z) for a in items(left)],
                         [(a.x, a.z) for a in items(right)])

    def test_a_broken_anchor_is_skipped(self):
        self.assertEqual(len(self.areas([{'x': 1}, {'x': 'a', 'z': 2}])), 0)

    def test_a_point_is_inside_its_area_and_reports_the_source(self):
        areas = self.areas([{'x': 100, 'z': 100, 'source': 'trajectory'}])
        inside, source = self.model.InArea(areas, 110, 110)
        self.assertTrue(inside)
        self.assertEqual(source, 'trajectory')
        self.assertFalse(self.model.InArea(areas, -5000, -5000)[0])

    def test_a_square_area_is_a_square(self):
        lua, model = load('experimental')
        areas = table(lua, [{'shape': 'square', 'x': 0, 'z': 0, 'radius': 100,
                             'source': 'zone'}])
        self.assertTrue(model.InArea(areas, 90, 90)[0])
        self.assertFalse(model.InArea(areas, 90, 190)[0])

    def test_the_distance_is_to_the_nearest_centre(self):
        areas = self.areas([{'x': 0, 'z': 0}, {'x': 1000, 'z': 0}])
        self.assertAlmostEqual(self.model.AreaDistance(areas, 1000, 400), 400, places=3)

    def test_no_areas_means_no_distance_and_no_answer(self):
        self.assertEqual(self.model.AreaDistance(self.lua.table(), 5, 5), 0)
        self.assertFalse(self.model.InArea(self.lua.table(), 5, 5)[0])


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def qualifies(self, entry, zone=None):
        zone = zone or {'shape': 'circle', 'x': 5000, 'z': 5000, 'radius': 10,
                        'placed': True}
        return self.model.Qualifies(table(self.lua, entry), table(self.lua, zone))

    def test_inside_the_area_is_identified_without_being_idle(self):
        ok, why = self.qualifies({'id': 1, 'idle': False, 'position': [0, 0, 0],
                                  'inArea': True, 'area': 'trajectory'})
        self.assertTrue(ok)
        self.assertEqual(why, 'trajectory')

    def test_idle_still_comes_first(self):
        ok, why = self.qualifies({'id': 1, 'idle': True, 'position': [0, 0, 0],
                                  'inArea': True, 'area': 'rally'})
        self.assertTrue(ok)
        self.assertEqual(why, 'idle')

    def test_the_players_zone_still_beats_the_scan_area(self):
        ok, why = self.qualifies({'id': 1, 'idle': False, 'position': [5001, 0, 5000],
                                  'inArea': True, 'area': 'trajectory'},
                                 {'shape': 'circle', 'x': 5000, 'z': 5000,
                                  'radius': 10, 'placed': True})
        self.assertTrue(ok)
        self.assertEqual(why, 'zone')

    def test_a_busy_experimental_outside_every_area_is_not_identified(self):
        ok, why = self.qualifies({'id': 1, 'idle': False, 'position': [0, 0, 0],
                                  'inArea': False})
        self.assertFalse(ok)
        self.assertEqual(why, 'outside')


class RegistryCarriesTheVerdictTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def test_the_area_survives_the_registry(self):
        seen = table(self.lua, [{
            'id': 7, 'blueprint': 'uel0401', 'position': [100, 0, 100],
            'idle': False, 'queueEmpty': True, 'kind': 'land',
            'inArea': True, 'area': 'trajectory', 'areaDistance': 12}])
        registry, _lost = self.model.Registry(seen, table(self.lua, {}), 500)
        entry = registry[7]
        self.assertTrue(entry.inArea)
        self.assertEqual(entry.area, 'trajectory')
        self.assertEqual(entry.distance, 12)

    def test_an_older_word_is_kept_when_the_new_pass_has_none(self):
        previous = table(self.lua, {7: {'id': 7, 'blueprint': 'uel0401',
                                        'position': [0, 0, 0], 'idle': False,
                                        'since': 10, 'area': 'rally',
                                        'distance': 5, 'leads': {}}})
        seen = table(self.lua, [{'id': 7, 'blueprint': 'uel0401',
                                 'position': [0, 0, 0], 'idle': False,
                                 'queueEmpty': False, 'inArea': False}])
        registry, _lost = self.model.Registry(seen, previous, 600)
        self.assertEqual(registry[7].area, 'rally')
        self.assertEqual(registry[7].since, 10)


class RuntimeWiringTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_the_area_comes_from_the_trajectory_then_the_rally(self):
        for name in ('ExperimentalAreaAnchors', 'ExperimentalScanAreas',
                     'ExperimentalScanRadius'):
            self.assertEqual(self.source.count(f'function Methods:{name}('), 1, name)
        anchors = self.source.split('function Methods:ExperimentalAreaAnchors(', 1)[1]
        anchors = anchors.split('function Methods:ExperimentalScanAreas(', 1)[0]
        self.assertIn('g.trajectoryRoute', anchors)
        self.assertIn('points[1]', anchors)
        self.assertIn('g.rally', anchors)
        self.assertIn("'trajectory'", anchors)

    def test_the_placed_zone_wins_over_the_scan_area(self):
        body = self.source.split('function Methods:ExperimentalScanAreas(', 1)[1]
        body = body.split('\n-- v153: the player', 1)[0]
        self.assertIn('zone.placed', body)
        self.assertIn("source='zone'", body)
        self.assertIn('ExperimentalAreaAnchors', body)

    def test_the_scan_records_the_area_for_every_candidate(self):
        body = self.source.split('function Methods:ScanExperimentals(', 1)[1]
        body = body.split('-- The panel reads the registry', 1)[0]
        self.assertIn('self:ExperimentalScanAreas()', body)
        self.assertIn('EXPERIMENTAL.InArea(areas', body)
        self.assertIn('inArea=inArea==true', body)

    def test_the_candidate_line_comes_before_the_registry_takes_it(self):
        body = self.source.split('function Methods:ScanExperimentals(', 1)[1]
        body = body.split('-- The panel reads the registry', 1)[0]
        candidate = body.index('event=experimental_candidate')
        registry = body.index('EXPERIMENTAL.Registry(')
        self.assertLess(candidate, registry)
        line = body[candidate:candidate + 900]
        for field in ('in_area=', 'source=', 'areas=', 'queue='):
            self.assertIn(field, line)

    def test_the_queue_is_read_again_before_the_merge_and_before_the_order(self):
        self.assertEqual(self.source.count("result=busy'"), 2)
        merge = self.source.split('return Msg(\'experimental_invalid\',{reason=\'busy\'})', 1)
        self.assertEqual(len(merge), 2)
        before = merge[0][-800:]
        self.assertIn('GetCommandQueue', before)
        wave = self.source.split('reason=busy leaders=', 1)
        self.assertEqual(len(wave), 2)
        self.assertIn('GetCommandQueue', wave[0][-900:])

    def test_the_period_is_the_models_number(self):
        self.assertIn('local EXPERIMENTAL_SCAN=EXPERIMENTAL.SCAN_PERIOD_DEFAULT or 30',
                      self.source)


class VersionTests(unittest.TestCase):
    def test_the_version_and_uid_are_v160(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('uid = "platoon_squad_generator_160"', info)
        self.assertIn('version = 160', info)

    def test_the_loader_reads_the_v160_globals(self):
        runtime = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        for name in ('PSGComposition160', 'PSGSacu160', 'PSGExperimental160'):
            self.assertIn(f"rawget(_G,'{name}')", runtime, name)

    def test_the_hover_text_does_not_promise_an_in_game_run(self):
        info = (MOD / 'mod_info.lua').read_text(encoding='utf-8')
        self.assertIn('v139 to v160 were not run in game', info.replace('v139 to v159', 'v139 to v160'))


if __name__ == '__main__':
    unittest.main()
