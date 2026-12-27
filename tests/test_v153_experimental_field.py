"""v153: the experimental field -- the zone, the counter and the wave's one formation.

The list in `TODO.md` left three things: drawing the zone on the map, counting what
is identified, and giving the wave one common formation. The fourth item -- the scan
itself -- moves to the technique SCD uses, which the owner picked as the reference:
`brain:GetListOfUnits`, a bounding rectangle before any blueprint read, `IsIdleState`
and an empty queue, sorted by EntityId.

Checked here, in the order the build adds them:

* `experimental.lua` is one clean copy again (the v150 patch had left a second,
  dead copy of everything below `GetExperimental`, nested in the stub -- it parsed
  and passed every test, so it stayed), and the registry keeps the two flags the
  identification rule reads;
* the rectangle (`Bounds` / `IsInsideBounds`), the radius limits and the counter;
* the runtime: the native listing, the fallback to `GetUnitsInRect`, the sort, the
  zone actions with their revision, and the wave that issues ONE wide-front order;
* the panel: a third sub-tab, the zone controls, the counter next to the
  experimentals -- and no order path in the page;
* the map: a zone drawn louder than an ordinary ring;
* every new text in both languages.

Mock only: nothing here proves an experimental was identified or a wave moved.
"""

import re
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-153/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


class ModelCopyTests(unittest.TestCase):
    """One definition of every entry point: the v150 duplicate is gone."""

    def setUp(self):
        self.source = (MOD / 'lua/experimental.lua').read_text(encoding='utf-8')

    def test_every_entry_point_is_defined_exactly_once(self):
        for name in ('GetExperimental', 'IsExperimental', 'Registry', 'Zone', 'Inside',
                     'Qualifies', 'Take', 'Plan', 'Bounds', 'IsInsideBounds', 'Radius',
                     'Counter', 'Qualified', 'IdOrder'):
            self.assertEqual(self.source.count(f'function Module.{name}('), 1, name)

    def test_the_dead_nested_copy_is_not_there(self):
        # The v150 build had `function Module.GetExperimental()` followed by the
        # whole file again, and a bare `return Module.TAKE_DEFAULT end` at the top
        # level of that duplicate. The stub is one line now.
        self.assertIsNone(re.search(r'(?m)^return Module\.TAKE_DEFAULT end$', self.source),
                          'the nested duplicate is back')
        self.assertEqual(self.source.count('function Module.GetExperimental('), 1)
        self.assertEqual(len(re.findall(r'(?m)^return Module$', self.source)), 1)
        self.assertEqual(self.source.count('function Module.Take('), 1)
        self.assertEqual(self.source.count('function Module.Plan('), 1)

    def test_the_module_answers_the_old_loader(self):
        lua, module = load('experimental')
        same = lua.eval('function(m) return m.GetExperimental()==m end')
        self.assertTrue(same(module), 'import(...).GetExperimental() is how the runtime loads it')


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')
        self.entry = self.lua.eval(
            'function(id,idle,empty,x,z) return {id=id,blueprint="uel0401",'
            ' position={x,0,z}, idle=idle, queueEmpty=empty} end')

    def test_the_registry_keeps_the_flags_the_rule_reads(self):
        seen = self.lua.execute('return {}')
        seen[1] = self.entry(7, True, True, 100, 100)
        registry, _ = self.model.Registry(seen, None, 100)
        self.assertTrue(registry[7]['idle'])
        self.assertTrue(registry[7]['queueEmpty'])
        self.assertEqual(registry[7]['since'], 100)

    def test_the_registry_keeps_the_first_seen_tick_and_the_leads(self):
        seen = self.lua.execute('return {}')
        seen[1] = self.entry(7, True, True, 100, 100)
        first, _ = self.model.Registry(seen, None, 100)
        first[7]['leads'] = self.lua.execute('return {1,2}')
        again, _ = self.model.Registry(seen, first, 400)
        self.assertEqual(again[7]['since'], 100)
        self.assertEqual(list(again[7]['leads'].values()), [1, 2])

    def test_the_lost_list_is_sorted_not_pairs_order(self):
        previous = self.lua.execute(
            'return {[9]={id=9},[3]={id=3},[40]={id=40}}')
        registry, lost = self.model.Registry(self.lua.execute('return {}'), previous, 400)
        self.assertEqual(sum(1 for _ in registry.values()), 0)
        self.assertEqual([entry['id'] for entry in lost.values()], [3, 9, 40])


class RectangleAndRadiusTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def test_both_shapes_share_the_scd_rectangle(self):
        circle = self.model.Bounds(self.model.Zone('circle', 100, 200, 50), 0)
        square = self.model.Bounds(self.model.Zone('square', 100, 200, 50), 0)
        self.assertEqual(list(circle.values()), [50, 150, 150, 250])
        self.assertEqual(list(square.values()), list(circle.values()))

    def test_an_unplaced_zone_has_no_rectangle(self):
        zone = self.model.Zone('circle', 100, 200, 50)
        zone['placed'] = False
        self.assertIsNone(self.model.Bounds(zone, 0))

    def test_the_rectangle_is_inclusive_and_rejects_nonsense(self):
        bounds = self.lua.execute('return {50,150,150,250}')
        self.assertTrue(self.model.IsInsideBounds(bounds, 50, 150), 'the corner counts')
        self.assertTrue(self.model.IsInsideBounds(bounds, 150, 250))
        self.assertFalse(self.model.IsInsideBounds(bounds, 151, 200))
        self.assertFalse(self.model.IsInsideBounds(bounds, 100, 149))
        nan = float('nan')
        self.assertFalse(self.model.IsInsideBounds(bounds, nan, 200))

    def test_the_radius_is_clamped_and_steps_by_twenty(self):
        self.assertEqual(self.model.ZONE_STEP, 20)
        self.assertEqual(self.model.Radius(None), self.model.ZONE_DEFAULT)
        self.assertEqual(self.model.Radius(1), 20)
        self.assertEqual(self.model.Radius(900), 600)
        self.assertEqual(self.model.Radius(120), 120)


class IdentificationTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')
        self.zone = self.model.Zone('circle', 100, 100, 50)

    def test_idle_or_inside_and_nothing_else(self):
        registry = self.lua.execute('''
          return {
            [1]={id=1,blueprint='a',idle=true,position={900,0,900}},
            [2]={id=2,blueprint='b',idle=false,position={110,0,110}},
            [3]={id=3,blueprint='c',idle=false,position={900,0,900}}}''')
        qualified = self.model.Qualified(registry, self.zone)
        self.assertEqual([entry['id'] for entry in qualified.values()], [1, 2])
        self.assertEqual([entry['reason'] for entry in qualified.values()], ['idle', 'zone'])

    def test_string_ids_sort_the_same_way_on_both_clients(self):
        registry = self.lua.execute(
            "return {[1]={id='uel0002',idle=true,position={1,0,1}},"
            " [2]={id='uel0001',idle=true,position={2,0,2}}}")
        qualified = self.model.Qualified(registry, self.zone)
        self.assertEqual([entry['id'] for entry in qualified.values()], ['uel0001', 'uel0002'])


class CounterTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def leaders(self, count):
        return self.lua.execute(
            'local t={} for i=1,%d do t[i]={id=i,idle=true,position={i,0,i}} end return t' % count)

    def squads(self, count):
        return self.lua.execute(
            'local t={} for i=1,%d do t[i]={id=100+i,center={i,0,i}} end return t' % count)

    def test_no_identified_experimental_is_a_counter_with_zero_leaders(self):
        qualified = self.leaders(0)
        plan, reason = self.model.Plan(qualified, self.squads(3), 4)
        self.assertIsNone(plan)
        self.assertEqual(reason, 'no_experimental')
        counter = self.model.Counter(qualified, plan, 4)
        self.assertEqual(counter['identified'], 0)
        self.assertEqual(counter['leaders'], 0)
        self.assertEqual(counter['squads'], 0)
        self.assertEqual(counter['take'], 4)
        self.assertEqual(counter['max'], 3)

    def plan(self, leaders, squads, take):
        probe = self.lua.eval('function(m,l,s,t) local p,r=m.Plan(l,s,t); return {plan=p,reason=r} end')
        return probe(self.model, leaders, squads, take)

    def test_the_counter_says_what_the_plan_takes(self):
        qualified = self.leaders(3)
        answer = self.plan(qualified, self.squads(10), 5)
        plan, reason = answer['plan'], answer['reason']
        self.assertIsNone(reason)
        counter = self.model.Counter(qualified, plan, 5)
        self.assertEqual(counter['identified'], 3)
        self.assertEqual(counter['leaders'], 3)
        self.assertEqual(counter['squads'], 5, 'five squads in total, not per leader')
        self.assertEqual(counter['take'], 5)

    def test_the_wave_without_ready_squads_says_so(self):
        qualified = self.leaders(2)
        plan, reason = self.model.Plan(qualified, self.squads(0), 5)
        self.assertIsNone(plan)
        self.assertEqual(reason, 'no_squads')
        counter = self.model.Counter(qualified, plan, 5)
        self.assertEqual(counter['identified'], 2, 'the experimentals are still counted')
        self.assertEqual(counter['squads'], 0)


class RuntimeSourceTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.scan = self.source[self.source.index('function Methods:ScanExperimentals'):]
        self.scan = self.scan[:self.scan.index('function Methods:ExperimentalList')]

    def test_the_scan_is_the_one_scd_uses(self):
        self.assertIn('self:ExperimentalScanList()', self.scan)
        self.assertIn('IsInsideBounds', self.scan)
        self.assertIn('idle=u:IsIdleState()==true', self.scan)
        self.assertIn('next(q)==nil', self.scan)
        self.assertIn('u:GetArmy()==self.army', self.scan)
        self.assertIn('IsExperimental', self.scan)
        self.assertIn('table.sort', self.scan, 'GetListOfUnits promises no order')

    def test_the_rectangle_query_stays_as_the_fallback(self):
        listing = self.source[self.source.index('function Methods:ExperimentalScanList'):][:600]
        self.assertIn('GetListOfUnits', listing)
        self.assertIn('categories.EXPERIMENTAL', listing, 'the listing asks for the category')
        self.assertIn("'brain'", listing)
        self.assertIn('GetUnitsInRect', self.scan, 'a client without a brain keeps working')
        self.assertIn("'rect'", self.scan)

    def test_the_registry_reaches_the_panel_with_pairs(self):
        block = self.source[self.source.index('function Methods:ExperimentalList'):][:900]
        self.assertIn('for _,entry in pairs(self.experimentals or {})', block,
                      'the registry is a map: ipairs published an empty list')
        self.assertIn('idle=entry.idle==true', block)
        self.assertIn('leads', block)
        self.assertNotIn(':GetPosition()', block)

    def test_the_zone_is_army_level_state_with_a_revision(self):
        for marker in ('function Methods:ExperimentalZone()', 'function Methods:ExperimentalZoneSnapshot()',
                       'function Methods:ExperimentalAction(army,action,data)',
                       'experimental_zone_place', 'experimental_zone_shape',
                       'experimental_zone_radius', 'experimental_take', 'experimental_wave',
                       'experimental_revision_conflict'):
            self.assertIn(marker, self.source, marker)
        action = self.source[self.source.index('function Methods:Action'):][:900]
        self.assertIn("string.sub(action,1,13)=='experimental_'", action)

    def test_the_wave_issues_one_wide_front_order(self):
        wave = self.source[self.source.index('function Methods:ExperimentalWaveTick'):]
        self.assertIn('IssueFormPatrol', wave)
        self.assertIn('IssueFormMove', wave)
        self.assertIn("'AttackFormation'", wave)
        self.assertIn('IssueClearCommands', wave)
        self.assertIn('quarantineDepartures(objects)', wave)
        self.assertIn('experimental_wave_issued', wave)
        self.assertIn('experimental_wave_wait', wave)

    def test_the_wave_never_takes_a_busy_unit_or_a_foreign_order(self):
        wave = self.source[self.source.index('function Methods:ExperimentalWaveTick'):]
        self.assertIn('unitIdle(entry.object)', wave)
        self.assertIn('own(entry.object,self.army)', wave)

    def test_the_snapshot_carries_the_zone_and_the_counter(self):
        self.assertIn('out.experimentalZone=self:ExperimentalZoneSnapshot()', self.source)
        self.assertIn('out.experimentalWave=counter', self.source)
        self.assertIn('function Methods:ExperimentalWavePlan', self.source)
        self.assertIn('function Methods:WaveSquads', self.source)

    def test_the_runtime_asks_for_a_versioned_experimental_module(self):
        # v153 asked for ...153; a later build asks for its own number. What the
        # test pins is that the module is loaded by a versioned global, not that
        # the number stays 153 for ever.
        self.assertRegex(self.source, r"rawget\(_G,'PSGExperimental\d+'\)")
        self.assertIn('function Methods:ScanExperimentals', self.source)


class PanelSourceTests(unittest.TestCase):
    def setUp(self):
        self.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.block = self.ui[self.ui.index('-- v143: the Trajectory tab'):self.ui.index('S.Render=function()')]

    def test_the_page_has_three_sub_tabs(self):
        for name in ('trajectory_sub_points', 'trajectory_sub_groups', 'trajectory_sub_zone'):
            self.assertIn(name, self.ui, name)

    def test_the_zone_controls_are_on_the_page(self):
        for name in ('trajectory_zone_shape', 'trajectory_zone_radius_down', 'trajectory_zone_radius_up',
                     'trajectory_zone_place', 'trajectory_zone_clear', 'trajectory_zone_take_down',
                     'trajectory_zone_take_up', 'trajectory_zone_wave', 'trajectory_zone_list'):
            self.assertIn(name, self.ui, name)

    def test_the_page_sends_the_army_actions_with_their_revision(self):
        self.assertIn('SendExperimental(', self.block)
        self.assertIn("extra.expectedExperimentalRevision", self.block)
        for action in ('experimental_zone_shape', 'experimental_zone_radius', 'experimental_zone_clear',
                       'experimental_take', 'experimental_wave'):
            self.assertIn(action, self.block, action)

    def test_the_zone_centre_is_placed_by_a_click(self):
        self.assertIn("S.armed='experimental_zone_place'", self.block)
        self.assertIn("if action=='experimental_zone_place' then", self.ui)
        self.assertIn('extra.x=p[1]; extra.z=p[3]', self.ui)

    def test_the_counter_stands_next_to_the_experimentals(self):
        self.assertIn('groups[1]=WaveCounterText()', self.ui)
        self.assertIn('trajectory_experimental_row', self.ui)

    def test_the_page_still_issues_no_order(self):
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, self.block, forbidden)

    def test_no_preset_word(self):
        for name in ('ui.lua', 'experimental.lua', 'runtime.lua', 'map_markers.lua'):
            body = (MOD / 'lua' / name).read_text(encoding='utf-8')
            self.assertNotIn('preset', body, name)


class MapTests(unittest.TestCase):
    def setUp(self):
        self.markers = (MOD / 'lua/map_markers.lua').read_text(encoding='utf-8')

    def test_the_zone_is_drawn_louder_than_a_ring(self):
        self.assertIn("zone='ff4a1e'", self.markers)
        self.assertIn('local function DrawZone', self.markers)
        self.assertIn('DrawZone(layer,scene)', self.markers)
        self.assertIn('math.sin(self.clock*5.2)', self.markers, 'the drawing breathes')

    def test_the_shape_comes_from_the_snapshot(self):
        self.assertIn("if type(input.zone)=='table' and input.zone.placed==true then", self.markers)
        self.assertIn("scene.zone={shape=", self.markers)
        self.assertIn("kind='zone'", self.markers)

    def test_the_panel_passes_the_zone_to_the_map(self):
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.assertIn('trajectory=trajectory,zone=zone', ui)
        self.assertIn('local zone=mine and S.tab==\'trajectory\'', ui)


class TextTests(unittest.TestCase):
    KEYS = ('trajectory_sub_zone', 'trajectory_zone_hint', 'trajectory_zone_list', 'trajectory_zone_shape',
            'trajectory_zone_radius_down', 'trajectory_zone_radius_up', 'trajectory_zone_place',
            'trajectory_zone_clear', 'trajectory_zone_take', 'experimental_zone_armed',
            'experimental_zone_row', 'experimental_zone_place_row', 'experimental_zone_unplaced',
            'experimental_shape_circle', 'experimental_shape_square', 'experimental_wave_on',
            'experimental_wave_off', 'trajectory_wave_counter', 'trajectory_wave_no_experimental',
            'trajectory_wave_no_squads', 'trajectory_wave_ready', 'experimental_ok',
            'experimental_invalid', 'experimental_revision_conflict', 'marker_zone',
            'experimental_state_idle', 'experimental_state_waiting',
            'tip_trajectory_sub_zone', 'tip_trajectory_zone_shape', 'tip_trajectory_zone_radius_down',
            'tip_trajectory_zone_radius_up', 'tip_trajectory_zone_place', 'tip_trajectory_zone_clear',
            'tip_trajectory_zone_take_down', 'tip_trajectory_zone_take_up', 'tip_trajectory_zone_wave',
            'tip_trajectory_zone_list', 'tip_trajectory_experimental_row', 'tip_trajectory_wave_counter')

    def setUp(self):
        self.localization = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')

    def test_every_new_key_is_in_both_languages(self):
        for key in self.KEYS:
            for prefix in ('L.ru.', 'L.en.'):
                self.assertEqual(self.localization.count(f'{prefix}{key}='), 1, f'{prefix}{key}')

    def test_the_hints_speak_about_the_game_not_the_build(self):
        for key in self.KEYS:
            if not key.startswith('tip_'):
                continue
            match = re.search(r'L\.ru\.' + key + r"='([^']*)'", self.localization)
            self.assertIsNotNone(match, key)
            text = match.group(1)
            self.assertTrue(text.strip(), key)
            self.assertNotRegex(text, r'\bv\d{2,4}\b|тест|test', key)

    def test_the_counter_and_the_row_read_as_sentences(self):
        lua, localization = load('localization')
        counter = str(localization.Text('trajectory_wave_counter',
                                        lua.execute("return {'1','3','1','2','4'}"), 'ru'))
        for part in ('1', '3', '2', '4'):
            self.assertIn(part, counter)
        row = str(localization.Text('trajectory_experimental_row',
                                    lua.execute("return {'1','uel0401','idle','0'}"), 'en'))
        self.assertIn('uel0401', row)
        self.assertIn('idle', row)


if __name__ == '__main__':
    unittest.main()
