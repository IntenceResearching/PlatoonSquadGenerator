"""v156: the squad marked "for the experimental" (§11.5).

The owner's formula was written down long before it could decide anything: v142
computed the weight of a squad, v152 wrote the order down, and until v156 nothing
asked -- the merge took the two nearest and no squad could be marked. This version
closes that: the player marks one squad, the model takes it first, and when there
is no mark the order falls back to the owner's priorities -- anti-air by tier, then
the heavy count, then the weight, then (only then) distance.

The owner's answers of 2026-12-27, which this set pins down:

* the heavy correction of 0.5 applies to cheap amphibious units **on T2 only**;
* anti-air is a bonus and a priority, **never a wait**: "есть ПВО? круто. Но и
  ждать его мы не будем помимо остальных отрядов", so a squad without it stays
  eligible and simply ranks after one with it;
* one squad carries the mark, not a list.

Mock only: nothing here proves which squad the wave takes in game.
"""

import re
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-156/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


def rows(table):
    """A Lua sequence as a Python list -- iterating a LuaTable yields keys."""
    return list(table.values())


class MarkTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def test_a_mark_is_one_squad(self):
        self.assertEqual(7, int(self.model.MarkValue(7, None)))
        self.assertIsNone(self.model.MarkValue(7, 7))
        self.assertEqual(8, int(self.model.MarkValue(8, 7)))
        self.assertIsNone(self.model.MarkValue(None, 7))

    def test_ids_of_both_kinds_compare_through_same_id(self):
        self.assertIsNone(self.model.MarkValue('7', 7), 'a string id is the same squad')
        self.assertEqual(8, int(self.model.MarkValue(8, '7')))


class OrderTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')
        self.experimental = self.lua.execute('return {position={0,0,0}}')

    def squad(self, number, x, aa=0, heavy=None, explicit=False):
        return self.lua.eval('function(n,x,aa,t3,score,explicit) return {id=n,center={x,0,10},'
                             'aaTier=aa,heavy={t3=t3,t2=0,t1=0,score=score},'
                             'explicit=explicit} end')(number, x, aa, heavy or 0, 0, explicit)

    def order(self, *squads):
        body = ','.join(f'self_keep{i}'.replace('self_keep', '') for i in range(0))
        return self.model.Order(self.lua.eval('function(list) return list end')(
            self.lua.table_from(list(squads))), self.experimental)

    def leads(self, squads, limit=2):
        return rows(self.model.Leads(self.experimental,
                                     self.lua.table_from(list(squads)), None, limit))

    def test_without_a_mark_the_nearest_two_remain_the_rule(self):
        chosen = self.leads([self.squad(1, 100), self.squad(2, 200), self.squad(3, 300)])
        self.assertEqual([1, 2], [int(item.squad.id) for item in chosen])

    def test_the_marked_squad_leads_and_the_second_is_nearest_to_it(self):
        chosen = self.leads([self.squad(1, 100), self.squad(2, 200),
                             self.squad(9, 900, explicit=True)])
        self.assertEqual([9, 2], [int(item.squad.id) for item in chosen])

    def test_anti_air_beats_being_near(self):
        chosen = self.leads([self.squad(1, 100), self.squad(5, 500, aa=3)])
        self.assertEqual(5, int(chosen[0].squad.id))
        self.assertEqual('aa3', str(self.model.Reason(chosen[0].squad)))

    def test_a_higher_anti_air_tier_comes_first(self):
        chosen = self.leads([self.squad(1, 100, aa=1), self.squad(5, 500, aa=3)])
        self.assertEqual(5, int(chosen[0].squad.id))

    def test_a_squad_without_anti_air_is_still_eligible(self):
        # The owner: "есть ПВО? круто. Но и ждать его мы не будем помимо остальных
        # отрядов" -- the best squad without it is taken rather than nothing.
        chosen = self.leads([self.squad(1, 100), self.squad(5, 500, aa=3)], limit=2)
        self.assertEqual([5, 2 - 1], [int(item.squad.id) for item in chosen])
        only_plain = self.leads([self.squad(2, 200)])
        self.assertEqual(2, int(only_plain[0].squad.id))

    def test_the_heavy_count_decides_when_the_anti_air_is_equal(self):
        chosen = self.leads([self.squad(1, 100, heavy=0), self.squad(4, 400, heavy=2)])
        self.assertEqual(4, int(chosen[0].squad.id))
        self.assertEqual('heavy', str(self.model.Reason(chosen[0].squad)))

    def test_the_mark_wins_over_anti_air(self):
        chosen = self.leads([self.squad(1, 100, aa=3), self.squad(7, 700, explicit=True)])
        self.assertEqual(7, int(chosen[0].squad.id))
        self.assertEqual('explicit', str(self.model.Reason(chosen[0].squad)))

    def test_compare_itself_still_answers_which_is_worth_more(self):
        # The v142 comparison is unchanged: it says "worth more", not "comes first".
        worth = self.model.Compare(self.squad(1, 100), self.squad(5, 500, aa=2))
        self.assertFalse(bool(worth))
        self.assertTrue(bool(self.model.Compare(self.squad(5, 500, aa=2), self.squad(1, 100))))

    def test_a_manual_order_takes_the_squad_out_of_the_running(self):
        manual = self.lua.eval('function(n) return {id=n,center={0,0,0},manual=true} end')
        chosen = self.leads([manual(1), self.squad(2, 200)])
        self.assertEqual([2], [int(item.squad.id) for item in chosen])

    def test_nothing_marked_and_nothing_eligible_takes_nothing(self):
        self.assertEqual([], self.leads([]))


class HeavyTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.heavy = load('heavy')

    def blueprint(self, **categories):
        body = ','.join(f'{name}=true' for name in categories)
        return self.lua.execute(f'return {{CategoriesHash={{{body}}}}}')

    def test_the_anti_air_tier_is_the_tech_of_the_unit(self):
        self.assertEqual(3, int(self.heavy.AaTier(self.blueprint(ANTIAIR=True, TECH3=True))))
        self.assertEqual(2, int(self.heavy.AaTier(self.blueprint(ANTIAIR=True, TECH2=True))))
        self.assertEqual(1, int(self.heavy.AaTier(self.blueprint(ANTIAIR=True))))
        self.assertEqual(0, int(self.heavy.AaTier(self.blueprint(TECH3=True))))

    def test_a_squad_is_the_best_anti_air_and_the_heavy_count(self):
        # The weight comes from the metric; an override is the shortest way to a
        # known number here (the real formula is pinned down by the v141 set).
        aa = self.blueprint(ANTIAIR=True, TECH3=True, MOBILE=True, LAND=True)
        self.heavy.OVERRIDES['aa3'] = 500
        bundle = self.heavy.Squad(self.lua.eval(
            'function(a) return {{blueprint=a,id="aa3"},{blueprint=a,id="aa3"}} end')(aa))
        self.assertEqual(3, int(bundle.aaTier))
        self.assertEqual(2, int(bundle.heavy.t3), 'both are T3 and count')
        self.assertEqual(1000, int(bundle.heavy.score), 'the weights are summed')
        self.heavy.OVERRIDES['aa3'] = None

    def test_the_cheap_amphibious_halving_is_t2_only(self):
        # The owner's answer: the correction stays on T2. The switches say so, and
        # a T3 cheap amphibious unit is not halved.
        self.assertEqual(2, int(self.heavy.AMPHIBIOUS_HALF_FROM_TECH))
        self.assertEqual(2, int(self.heavy.AMPHIBIOUS_HALF_UNTIL_TECH))
        cheap = ('return {CategoriesHash={MOBILE=true,AMPHIBIOUS=true,TECH%d=true},'
                 'Defense={Health=1000},Economy={BuildCostMass=200},'
                 'Weapon={WeaponCategory="Direct Fire"}}')
        t2 = self.lua.execute(cheap % 2)
        t3 = self.lua.execute(cheap % 3)
        plain = self.lua.execute('return {CategoriesHash={MOBILE=true,LAND=true,TECH2=true},'
                                 'Defense={Health=1000},Economy={BuildCostMass=200},'
                                 'Weapon={WeaponCategory="Direct Fire"}}')
        self.heavy.OVERRIDES['cheap_t2'], self.heavy.OVERRIDES['cheap_t3'] = None, None
        plain_weight = int(self.heavy.Weigh(plain, 'plain')[0])
        t2_weight = int(self.heavy.Weigh(t2, 't2')[0])
        t3_weight = int(self.heavy.Weigh(t3, 't3')[0])
        self.assertEqual(plain_weight, t2_weight * 2, 'the cheap amphibious T2 is halved')
        self.assertEqual(0, t3_weight, 'a cheap T3 unit is not halved and has no weight here')

    def test_an_override_wins_over_the_formula(self):
        self.heavy.OVERRIDES['test_unit'] = 12345
        self.assertEqual(12345, int(self.heavy.Weigh(None, 'test_unit')[0]))
        self.heavy.OVERRIDES['test_unit'] = None


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def block(self, name):
        start = self.source.index(f'function Methods:{name}')
        end = self.source.find('\nfunction Methods:', start + 1)
        return self.source[start:end if end > 0 else len(self.source)]

    def test_the_mark_is_an_action_of_the_zone(self):
        self.assertIn("elseif action=='experimental_mark' then", self.source)
        self.assertIn('EXPERIMENTAL.MarkValue', self.source)
        self.assertIn('event=experimental_mark', self.source)

    def test_the_mark_is_in_the_revision_and_the_snapshot(self):
        # Both signature strings carry it, so a mark bumps the revision once.
        self.assertEqual(2, self.source.count("..'/'..tostring(zone.mark)"))
        self.assertIn('mark=zone.mark', self.block('ExperimentalZoneSnapshot'))
        self.assertIn('mark=nil', self.block('ExperimentalZone'))
        self.assertIn('mark=zone.mark', self.block('ExperimentalAction'))

    def test_the_candidates_carry_what_the_formula_needs(self):
        wave = self.block('WaveSquads')
        for marker in ('explicit=', 'aaTier=rank.aaTier', 'heavy=rank.heavy', 'SquadRank'):
            self.assertIn(marker, wave, marker)

    def test_the_rank_is_cached_on_the_group(self):
        rank = self.block('SquadRank')
        self.assertIn('HEAVY.Squad', rank)
        self.assertIn('g.mergeRank=bundle', rank)
        self.assertIn('cache.sig==sig', rank)

    def test_the_choice_is_logged_with_its_word(self):
        merge = self.block('ExperimentalMergeAction')
        self.assertIn("experimentalLog('experimental_squad_pick'", merge)
        self.assertIn("' reason='..tostring(word)", merge)
        self.assertIn("' score='", merge)
        self.assertIn("' why='..tostring(whyWord)", merge)

    def test_the_formula_module_is_asked_for(self):
        self.assertIn("rawget(_G,'PSGExperimental156')", self.source)
        self.assertIn("rawget(_G,'PSGComposition156')", self.source)

    def test_the_mark_issues_no_order(self):
        action = self.block('ExperimentalAction')
        for forbidden in ('IssueForm', 'IssueClear', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, action, forbidden)


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')

    def test_pressing_a_squad_marks_it(self):
        self.assertIn("SendExperimental('experimental_mark',{squad=group})", self.ui)

    def test_the_marked_squad_is_drawn_differently_and_named(self):
        self.assertIn("experimentalZone.mark==id", self.ui)
        self.assertIn("'trajectory_pick_marked'", self.ui)

    def test_the_hover_says_what_pressing_does(self):
        localization = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')
        for language in ('L.ru.tip_experimental_squad=', 'L.en.tip_experimental_squad='):
            line = re.search(re.escape(language) + r"'([^']*)'", localization).group(1)
            self.assertIn('эксп' if language.startswith('L.ru') else 'experimental', line, line)

    def test_the_new_texts_are_in_both_languages(self):
        localization = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')
        for key in ('trajectory_pick_marked',):
            for language in ('L.ru.', 'L.en.'):
                self.assertEqual(localization.count(f'{language}{key}='), 1, language + key)

    def test_no_preset_word(self):
        for name in ('ui.lua', 'experimental.lua', 'runtime.lua', 'heavy.lua', 'localization.lua'):
            body = (MOD / 'lua' / name).read_text(encoding='utf-8')
            self.assertNotIn('preset', body.lower(), name)


PANEL_SNAPSHOT = """local snap={id=1,entityId=10,revision=3,state='running',production={enabled=true},
  influenceMode='yellow',influenceRevision=2,controlOn=true,controlRevision=1,
  plans={},items={},route={},catalogue={},cycleList=true,
  trajectoryOn=true,trajectoryRevision=4,trajectories={},
  experimentalZone={shape='circle',x=0,z=0,radius=120,placed=true,revision=7,
    take=2,wave=true,formation='AttackFormation',mark=3},
  experimentalSuggest={pick=11,kind='amph',
    list={{id=11,kind='amph',squads={3,7},distance={12,25},fits=true,idle=true}},
    spare={9,10}}}
Update({army=1,groups={},snapshot=snap})
local function byName(name)
  for _,c in ipairs(controls) do if c.psgName==name then return c end end
end
byName('trajectory_sub_pick'):OnClick()
"""


class RenderTests(unittest.TestCase):
    """The page really draws a marked squad, and pressing one sends the mark."""

    runlua = __import__('test_playtest_integration').PlaytestUITests.runlua

    def setUp(self):
        import test_playtest_integration as integration
        with patch.object(integration, 'MOD', MOD):
            integration.PlaytestUITests.setUp(self)
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory' then c:OnClick() end end")

    def test_the_marked_squad_is_named_in_the_list(self):
        self.runlua(PANEL_SNAPSHOT)
        rows_text = self.runlua("""
          for _,c in ipairs(controls) do
            if c.psgHelpKey=='trajectory_pick_list' then return table.concat(c.rows,'\\n') end
          end
          return ''""")
        text = rows_text if isinstance(rows_text, str) else '\\n'.join(rows_text.values())
        self.assertIn('#3', text, 'the marked squad is named')
        self.assertIn('эксп', text.lower() if text else '', 'the line says what it is')

    def test_pressing_a_squad_sends_the_mark(self):
        self.runlua(PANEL_SNAPSHOT)
        sent = self.runlua("""
          sent={}
          local function byName(name)
            for _,c in ipairs(controls) do if c.psgName==name then return c end end
          end
          local cell=byName('experimental_squad_1')
          cell:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})
          cell:HandleEvent({Type='ButtonRelease',Modifiers={Left=true}})
          local out={}
          for _,entry in ipairs(sent) do
            local args=entry.Args or {}
            out[#out+1]=tostring(args.action)..':'..tostring(args.squad)
          end
          return table.concat(out,',')""")
        text = sent if isinstance(sent, str) else ','.join(sent.values())
        self.assertIn('experimental_mark:3', text)


if __name__ == '__main__':
    unittest.main()
