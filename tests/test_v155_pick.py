"""v155: the picker -- which experimental, and in what order.

The owner's rule of 2026-12-27: when more experimentals are identified than the
wave can take, the mod offers the list, the player picks, and the list follows his
order of movement types -- amphibious, air, naval, strictly land, and a mixture
last. The order is not frozen at the first scan: as another experimental turns up,
the list and the default pick move with it, so the answer is never "whatever came
first".

Checked here:

* the type of one experimental, from the blueprint alone, with the specific words
  winning over LAND (an amphibious one also carries LAND, a naval one may too);
* the type of a set (`Class`): the shared word, or `mixed`;
* the list: the owner's order, "two squads ready" before "not enough", then id;
* the default pick moves when a better type appears;
* the runtime: the pick travels in the snapshot, the merge takes the named one and
  says `pick=manual` or `pick=auto` in the log, and no order is issued here;
* the panel: four sub-tabs, the three areas, and still no order path;
* every new text in both languages.

Mock only: nothing here proves that an experimental turned up in game.
"""

import re
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-155/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


class KindTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def kind(self, **categories):
        body = ','.join(f'{name}=true' for name in categories)
        blueprint = self.lua.execute(f'return {{CategoriesHash={{{body}}}}}')
        return str(self.model.Kind(blueprint))

    def test_one_type_from_the_blueprint_alone(self):
        self.assertEqual('land', self.kind(LAND=True))
        self.assertEqual('amph', self.kind(LAND=True, AMPHIBIOUS=True))
        self.assertEqual('air', self.kind(AIR=True))
        self.assertEqual('naval', self.kind(NAVAL=True))

    def test_the_specific_word_wins_over_land(self):
        # An amphibious experimental also carries LAND, a naval one may too.
        self.assertEqual('air', self.kind(AIR=True, LAND=True, AMPHIBIOUS=True))
        self.assertEqual('naval', self.kind(NAVAL=True, LAND=True, AMPHIBIOUS=True))
        self.assertEqual('amph', self.kind(AMPHIBIOUS=True, LAND=True))

    def test_no_blueprint_is_land_and_never_a_crash(self):
        self.assertEqual('land', str(self.model.Kind(None)))
        self.assertEqual('land', str(self.model.Kind(self.lua.execute('return {}'))))

    def test_the_owner_order_is_the_sort_order(self):
        order = self.model.KIND_ORDER
        self.assertEqual(1, int(order.amph))
        self.assertEqual(2, int(order.air))
        self.assertEqual(3, int(order.naval))
        self.assertEqual(4, int(order.land))
        self.assertEqual(5, int(order.mixed))

    def test_a_set_is_mixed_only_when_the_words_disagree(self):
        two_air = self.lua.execute('return {{id=1,kind="air"},{id=2,kind="air"}}')
        air_land = self.lua.execute('return {{id=1,kind="air"},{id=2,kind="land"}}')
        self.assertEqual('air', str(self.model.Class(two_air).kind))
        self.assertEqual('mixed', str(self.model.Class(air_land).kind))
        empty = self.model.Class(self.lua.execute('return {}'))
        self.assertEqual('land', str(empty.kind))
        self.assertTrue(empty.empty)


class SuggestTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    @staticmethod
    def rows(table):
        """A Lua sequence as a Python list -- iterating a LuaTable yields keys."""
        return list(table.values())

    def suggest(self, qualified, squads=None):
        return self.model.Suggest(qualified, squads or self.lua.execute(
            'return {{id=1,center={10,0,10}},{id=2,center={20,0,20}},{id=3,center={30,0,30}}}'), None)

    def entries(self, *spec):
        body = ','.join(
            '{{id={0},kind="{1}",idle=true,position={{0,0,0}}}}'.format(number, kind)
            for number, kind in spec)
        return self.lua.execute('return {' + body + '}')

    def test_the_list_follows_the_owner_order(self):
        suggestions = self.suggest(self.entries((5, 'land'), (3, 'air'), (4, 'amph'), (9, 'naval')))
        ids = [int(item.id) for item in self.rows(suggestions)]
        self.assertEqual([4, 3, 9, 5], ids, 'amphibious, air, naval, land')

    def test_the_default_is_the_first_of_the_list_and_it_moves(self):
        only_land = self.suggest(self.entries((5, 'land')))
        pick = self.model.Suggested(only_land)[0]
        self.assertEqual(5, int(pick.id))
        # Another experimental turns up: the default moves with the order, it is
        # not "whatever the registry listed first".
        both = self.suggest(self.entries((5, 'land'), (4, 'amph')))
        pick = self.model.Suggested(both)[0]
        self.assertEqual(4, int(pick.id))

    def test_a_mixture_sorts_last_when_a_set_is_listed(self):
        # `mixed` is a property of a set; the order table keeps the word so a
        # set-level row sorts with the same rule.
        self.assertGreater(int(self.model.KIND_ORDER.mixed),
                           int(self.model.KIND_ORDER.land))

    def test_each_entry_names_the_two_squads_it_would_take(self):
        suggestions = self.suggest(self.entries((4, 'amph')))
        self.assertEqual(1, len(suggestions))
        first = self.rows(suggestions)[0]
        squads = [int(item) for item in self.rows(first.squads)]
        self.assertEqual([1, 2], squads)
        self.assertTrue(first.fits)

    def test_a_leader_without_two_free_squads_says_so(self):
        one_squad = self.lua.execute('return {{id=1,center={10,0,10}}}')
        suggestions = self.suggest(self.entries((4, 'amph')), one_squad)
        first = self.rows(suggestions)[0]
        self.assertFalse(first.fits)
        self.assertEqual([1], [int(item) for item in self.rows(first.squads)])

    def test_an_unfit_squad_is_still_offered_but_marked(self):
        # The list does not hide an experimental the owner may still want; it says
        # that the two squads are not there yet.
        squads = self.lua.execute('return {{id=7,center={10,0,10}}}')
        fits = self.lua.eval('function(squad) return true end')
        suggestions = self.model.Suggest(self.entries((4, 'amph')), squads, fits)
        first = self.rows(suggestions)[0]
        self.assertFalse(first.fits)
        self.assertEqual('amph', str(first.kind))

    def test_no_experimental_means_no_suggestion(self):
        suggestions = self.suggest(self.lua.execute('return {}'))
        self.assertEqual(0, len(self.rows(suggestions)))
        pick, reason = self.model.Suggested(suggestions)
        self.assertIsNone(pick)
        self.assertEqual('no_experimental', reason)


PANEL_SNAPSHOT = """local snap={id=1,entityId=10,revision=3,state='running',production={enabled=true},
  influenceMode='yellow',influenceRevision=2,controlOn=true,controlRevision=1,
  plans={},items={},route={},catalogue={},cycleList=true,
  trajectoryOn=true,trajectoryRevision=4,trajectories={},
  experimentalSuggest={pick=11,kind='amph',
    list={{id=11,kind='amph',squads={3,7},distance={12,25},fits=true,idle=true},
          {id=12,kind='air',squads={4,8},distance={40,55},fits=false,idle=true}},
    spare={9,10}}}
Update({army=1,groups={},snapshot=snap})
local function byName(name)
  for _,c in ipairs(controls) do if c.psgName==name then return c end end
end
byName('trajectory_sub_pick'):OnClick()
"""


class PanelRenderTests(unittest.TestCase):
    """The pick sub-tab actually renders: the harness boots the shipped ui.lua."""

    runlua = __import__('test_playtest_integration').PlaytestUITests.runlua

    def setUp(self):
        import test_playtest_integration as integration
        with patch.object(integration, 'MOD', MOD):
            integration.PlaytestUITests.setUp(self)
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory' then c:OnClick() end end")

    def test_the_page_opens_and_fills_its_blocks(self):
        self.runlua(PANEL_SNAPSHOT)
        state = self.runlua("""
          local out={}
          local function byName(name)
            for _,c in ipairs(controls) do if c.psgName==name then return c end end
          end
          local function hidden(cell)
            if cell==nil then return 'missing' end
            if cell.psgHidden then return 'hidden' end
            return 'shown'
          end
          for index=1,3 do
            out[#out+1]=index..':'..hidden(byName('experimental_pick_'..index))
          end
          for index=1,4 do
            out[#out+1]='s'..index..':'..hidden(byName('experimental_squad_'..index))
          end
          -- A List carries its key as the hover, not as a name.
          local list=nil
          for _,c in ipairs(controls) do
            if c.psgHelpKey=='trajectory_pick_list' then list=c end
          end
          if list==nil then out[#out+1]='rows:missing' else out[#out+1]='rows:'..tostring(#(list.rows or {})) end
          return table.concat(out,',')""")
        text = state if isinstance(state, str) else ','.join(state.values())
        self.assertIn('1:shown', text, 'the first block is offered')
        self.assertIn('2:shown', text, 'the second block is offered')
        self.assertIn('3:hidden', text, 'the third is empty, not a frame')
        self.assertIn('s1:shown', text)
        self.assertIn('s4:shown', text)
        self.assertIn('rows:2', text, 'a hint and the chosen row')

    def test_an_empty_snapshot_leaves_the_blocks_out(self):
        self.runlua("""local snap={id=1,entityId=10,revision=3,state='running',production={enabled=true},
          influenceMode='yellow',influenceRevision=2,controlOn=true,controlRevision=1,
          plans={},items={},route={},catalogue={},cycleList=true,
          trajectoryOn=true,trajectoryRevision=4,trajectories={},
          experimentalSuggest={list={},pick=nil}}
        Update({army=1,groups={},snapshot=snap})
        local function byName(name)
          for _,c in ipairs(controls) do if c.psgName==name then return c end end
        end
        byName('trajectory_sub_pick'):OnClick()""")
        state = self.runlua("""
          local function byName(name)
            for _,c in ipairs(controls) do if c.psgName==name then return c end end
          end
          local out={}
          for index=1,3 do out[#out+1]=tostring(byName('experimental_pick_'..index).psgHidden) end
          return table.concat(out,',')""")
        text = state if isinstance(state, str) else ','.join(state.values())
        self.assertEqual('true,true,true', text)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def block(self, name, size=None):
        # To the next method, not a fixed window: later versions add lines inside
        # this one (v156 put the squad-pick log here).
        start = self.source.index(f'function Methods:{name}')
        end = self.source.find('\nfunction Methods:', start + 1)
        return self.source[start:end if end > 0 else len(self.source)]

    def test_the_scan_records_the_type(self):
        self.assertIn("kind=EXPERIMENTAL.Kind and EXPERIMENTAL.Kind(bp) or 'land'", self.source)

    def test_the_picker_is_in_the_runtime(self):
        suggest = self.block('ExperimentalSuggest')
        self.assertIn('EXPERIMENTAL.Suggest', suggest)
        self.assertIn('EXPERIMENTAL.Suggested', suggest)
        self.assertIn('spare', suggest)

    def test_the_merge_takes_the_picked_one_and_says_which(self):
        lead = self.block('ExperimentalMergeLead')
        self.assertIn("return entry,'manual'", lead)
        self.assertIn("return entry,'auto'", lead)
        merge = self.block('ExperimentalMergeAction')
        self.assertIn("local pickWord=(why=='manual') and 'manual' or 'auto'", merge)
        self.assertIn("' pick='..tostring(pickWord)", merge)
        self.assertIn("' kind='", merge)

    def test_the_pick_travels_in_the_snapshot(self):
        self.assertIn('out.experimentalSuggest={list=rows,pick=best and best.id or nil,', self.source)
        self.assertIn('spare=spare or {}', self.source)

    def test_the_picker_issues_no_order(self):
        for name in ('ExperimentalSuggest',):
            block = self.block(name)
            for forbidden in ('IssueForm', 'IssueClear', 'GiveOrder', 'SetTarget', 'SetRally'):
                self.assertNotIn(forbidden, block, name)

    def test_the_runtime_asks_for_its_own_modules(self):
        # v156 and later keep the pattern; only the number moves.
        self.assertRegex(self.source, r"rawget\(_G,'PSGExperimental\d{3}'\)")
        self.assertRegex(self.source, r"rawget\(_G,'PSGComposition\d{3}'\)")

    def test_the_merge_pick_checks_each_unit_of_the_squad(self):
        # The owner's question about 11.1 item 4: v154 only asked "has a route and
        # is not marked unfit". Now the per-unit walk of the v147 model is part of
        # "who is fit", against the route the squad would actually walk.
        walk = self.block('SquadWalksMerge', 3000)
        self.assertIn('TRAJECTORY.Select', walk)
        self.assertIn('MergeWalkRoute', walk)
        self.assertIn("g.mergeWalk={sig=sig,ok=walks,reason=reason}", walk)
        fits = self.block('SquadFitsMerge', 900)
        self.assertIn('SquadWalksMerge', fits)

    def test_the_walk_route_is_the_squads_own(self):
        route = self.block('MergeWalkRoute', 1600)
        self.assertIn('g.trajectoryRoute', route)
        self.assertIn("filter={air=true,land=true,water=true,amphibious=true}", route)

    def test_the_walk_is_cached_on_the_group(self):
        self.assertIn('local cache=g.mergeWalk', self.source)
        self.assertIn('cache.sig==sig', self.source)

    def test_the_above_plan_line_is_written(self):
        # 11.4: the experimental goes on top of the plan, never into it, and the sum
        # in the log is what makes a game auditable.
        merge = self.block('ExperimentalMergeAction', 4200)
        self.assertIn("experimentalLog('experimental_above_plan'", merge)
        self.assertIn("'plan='..tostring(above.plan)", merge)
        self.assertIn("' extra='..tostring(above.extra)", merge)
        self.assertIn("' total='..tostring(above.total)", merge)

    def test_an_older_model_still_answers(self):
        self.assertIn("Suggest=function() return {} end", self.source)
        self.assertIn("Suggested=function(list) return (list or {})[1] end", self.source)
        self.assertIn("Kind=function() return 'land' end", self.source)


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.block = self.ui[self.ui.index('-- v143: the Trajectory tab'):self.ui.index('S.Render=function()')]

    def test_the_fourth_sub_tab_is_there_and_does_not_steal_the_tab_width(self):
        self.assertIn("Button(page,'trajectory_sub_pick',256,128,80", self.block)
        # 82 stays the width of the four page tabs; the panel tests find them by it.
        for name in ('trajectory_sub_points', 'trajectory_sub_groups', 'trajectory_sub_zone'):
            self.assertRegex(self.block, r"Button\(page,'" + name + r"',\d+,128,80,")

    def test_the_three_areas_are_there(self):
        self.assertIn("'experimental_pick_'..index", self.block)
        self.assertIn("'experimental_squad_'..index", self.block)
        self.assertIn("S.trajectoryPickList", self.block)

    def test_the_blocks_are_filled_from_the_snapshot(self):
        self.assertIn('experimentalSuggest', self.ui)
        self.assertIn('S.experimentalFocus', self.ui)
        self.assertIn("suggest.spare", self.ui)

    def test_the_page_still_issues_no_order(self):
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, self.block, forbidden)

    def test_no_preset_word(self):
        for name in ('ui.lua', 'experimental.lua', 'runtime.lua', 'localization.lua'):
            body = (MOD / 'lua' / name).read_text(encoding='utf-8')
            self.assertNotIn('preset', body, name)


class TextTests(unittest.TestCase):
    KEYS = ('trajectory_sub_pick', 'trajectory_pick_list', 'trajectory_pick_hint',
            'trajectory_pick_empty', 'trajectory_pick_fits', 'trajectory_pick_nofits',
            'trajectory_pick_row', 'trajectory_pick_no_group', 'experimental_squad_hint',
            'experimental_kind_amph', 'experimental_kind_air', 'experimental_kind_naval',
            'experimental_kind_land', 'experimental_kind_mixed',
            'tip_trajectory_sub_pick', 'tip_trajectory_pick_list', 'tip_experimental_pick',
            'tip_experimental_squad')

    def setUp(self):
        self.localization = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')

    def test_every_new_key_is_in_both_languages(self):
        for key in self.KEYS:
            for prefix in ('L.ru.', 'L.en.'):
                self.assertEqual(self.localization.count(f'{prefix}{key}='), 1, f'{prefix}{key}')

    def test_the_placeholders_match_between_the_languages(self):
        def holders(text):
            return sorted(re.findall(r'%[sd]', text))
        for key in self.KEYS:
            ru = re.search(r"L\.ru\." + key + r"='([^']*)'", self.localization)
            en = re.search(r"L\.en\." + key + r"='([^']*)'", self.localization)
            self.assertIsNotNone(ru, key)
            self.assertIsNotNone(en, key)
            self.assertEqual(holders(ru.group(1)), holders(en.group(1)), key)

    def test_no_hint_names_a_version_or_a_test(self):
        for key in self.KEYS:
            if not key.startswith('tip_'):
                continue
            text = re.search(r"L\.ru\." + key + r"='([^']*)'", self.localization).group(1)
            self.assertNotRegex(text, r'\bv\d{2,4}\b|тест|test', key)
            self.assertTrue(text.strip(), key)

    def test_the_types_read_as_the_owners_words(self):
        lua, localization = load('localization')
        expected = {'amph': 'амфибия', 'air': 'воздух', 'naval': 'корабль',
                    'land': 'земля', 'mixed': 'мешанина'}
        for kind, word in expected.items():
            text = str(localization.Text('experimental_kind_' + kind, None, 'ru'))
            self.assertEqual(word, text, kind)


if __name__ == '__main__':
    unittest.main()
