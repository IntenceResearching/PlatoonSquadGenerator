"""v154: the merge -- one experimental leads the two nearest squads.

`docs/design/TRAJECTORY.md` 11.1 asks for one thing the wave of v153 did not do:
the experimental does not merely stand next to squads, it takes the two nearest
ones and leads them as one, the player presses the button that does it, and the
merge can be undone with a reason on record.

Checked here, in the order the build adds them:

* the model: which two squads (nearest, ties to the lower id, a squad not on this
  route passed over), one experimental per squad (`stack`), the same squad twice
  (`same`), too few squads (`squads`), and the four words a merge can end with;
* the formation of 11.2: the same two words the squad editor writes, wide front
  by default, and it is part of the order's signature so a swap re-issues it;
* the runtime: the panel's three actions, the revision that covers them, the pass
  that ends a merge by itself, the registry row that names what is led, and the
  wave that takes merged squads first;
* the panel: three controls and one row per merge, and still no order path;
* every new text in both languages.

Mock only: nothing here proves an experimental fought, or that a merged front
survived water, a bridge or a lost leader in game.
"""

import re
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-154/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


def squads(lua, *ids):
    body = ','.join(
        '{{id={0}, center={{{0}*10,0,{0}*10}}}}'.format(number) for number in ids)
    return lua.execute('return {' + body + '}')


class SelectTests(unittest.TestCase):
    """Which two squads: the nearest ones, deterministically."""

    def setUp(self):
        self.lua, self.model = load('experimental')
        self.lead = self.lua.execute('return {id=9, idle=true, position={0,0,0}}')

    def test_the_two_nearest_squads_are_taken(self):
        list = squads(self.lua, 1, 2, 3)
        chosen = self.model.Leads(self.lead, list, None, 2)
        self.assertEqual(int(chosen[1].squad.id), 1)
        self.assertEqual(int(chosen[2].squad.id), 2)

    def test_a_tie_goes_to_the_lower_id(self):
        list = self.lua.execute('return {{id=7, center={50,0,0}}, {id=3, center={-50,0,0}}}')
        chosen = self.model.Leads(self.lead, list, None, 2)
        self.assertEqual(int(chosen[1].squad.id), 3)
        self.assertEqual(int(chosen[2].squad.id), 7)

    def test_a_squad_that_cannot_walk_is_passed_over(self):
        list = squads(self.lua, 1, 2, 3)
        fits = self.lua.eval('function(squad) return squad.id~=1 end')
        chosen = self.model.Leads(self.lead, list, fits, 2)
        self.assertEqual(int(chosen[1].squad.id), 2)
        self.assertEqual(int(chosen[2].squad.id), 3)

    def test_a_sent_squad_is_not_taken(self):
        list = self.lua.execute('return {{id=1, center={10,0,10}, sent=true}, {id=2, center={20,0,20}}}')
        # Only one squad is free, so the merge would have one: the model says so
        # instead of naming the sent one twice.
        chosen = self.model.Leads(self.lead, list, None, 2)
        self.assertEqual(2, int(chosen[1].squad.id))
        self.assertIsNone(chosen[2])

    def test_the_experimental_may_carry_a_position_instead_of_a_centre(self):
        # A registry entry has `position`; a candidate has `center`. Both work.
        list = squads(self.lua, 1, 2)
        chosen = self.model.Leads(self.lead, list, None, 2)
        self.assertEqual(2, len(chosen))


class MergeRecordTests(unittest.TestCase):
    """The record, and the four ways a merge is refused."""

    def setUp(self):
        self.lua, self.model = load('experimental')
        self.lead = self.lua.execute('return {id=9, idle=true, position={0,0,0}}')
        self.chosen = self.model.Leads(self.lead, squads(self.lua, 1, 2), None, 2)
        # lupa unpacks a Lua multi-return into three values; one wrapper table
        # keeps the assertions readable and the reason next to the record.
        self.merge = self.lua.eval(
            'function(m,lead,chosen,tick,taken)'
            ' local record,reason=m.Merge(lead,chosen,tick,taken)'
            ' return {ok=record~=nil, record=record, reason=reason} end')

    def test_the_record_names_the_leader_the_squads_and_the_distances(self):
        result = self.merge(self.model, self.lead, self.chosen, 500, None)
        self.assertTrue(result.ok, result.reason)
        record = result.record
        self.assertEqual(9, int(record.lead))
        self.assertEqual(1, int(record.squads[1]))
        self.assertEqual(2, int(record.squads[2]))
        self.assertAlmostEqual(14.14, float(record.distance[1]), places=1)
        self.assertEqual('merging', record.state)
        self.assertEqual(500, int(record.since))
        self.assertEqual('lead=9 squads=1,2', str(self.model.MergeWord(record)))

    def test_one_experimental_per_squad(self):
        taken = self.lua.eval('function() return {[1]=7} end')()
        result = self.merge(self.model, self.lead, self.chosen, 500, taken)
        self.assertFalse(result.ok)
        self.assertEqual('stack', result.reason)

    def test_the_same_experimental_may_merge_again_over_itself(self):
        taken = self.lua.eval('function() return {[1]=9} end')()
        result = self.merge(self.model, self.lead, self.chosen, 500, taken)
        self.assertTrue(result.ok, result.reason)

    def test_the_same_two_squads_cannot_be_picked_twice_over(self):
        # A merge that names one squad for both slots is a refusal, not one squad
        # listed twice in the panel.
        twice = self.lua.execute('return {{squad={id=4}},{squad={id=4}}}')
        result = self.merge(self.model, self.lead, twice, 500, None)
        self.assertFalse(result.ok)
        self.assertEqual('same', result.reason)

    def test_too_few_squads_is_a_refusal_with_a_word(self):
        result = self.merge(self.model, self.lead, self.lua.execute('return {}'), 500, None)
        self.assertFalse(result.ok)
        self.assertEqual('squads', result.reason)

    def test_a_missing_leader_is_a_refusal(self):
        result = self.merge(self.model, None, self.chosen, 500, None)
        self.assertFalse(result.ok)
        self.assertEqual('lead', result.reason)

    def test_an_unknown_end_word_becomes_the_players_own(self):
        record = self.lua.execute('return {lead=9, squads={1,2}}')
        split = self.model.Split(record, 'because')
        self.assertEqual('manual', split.reason)
        self.assertEqual('experimental_split', split.marker)
        for word in ('dead', 'manual', 'disabled', 'unreachable'):
            self.assertTrue(self.model.SPLIT_REASONS[word], word)

    def test_the_merge_index_says_who_leads_whom(self):
        merges = self.lua.execute('return {[9]={lead=9, squads={1,2}}, [12]={lead=12, squads={3,7}}}')
        index = self.model.MergeIndex(merges)
        self.assertEqual(9, int(index[1]))
        self.assertEqual(12, int(index[3]))


class FormationTests(unittest.TestCase):
    """11.2: the same two words the squad editor writes, wide front by default."""

    def setUp(self):
        self.lua, self.model = load('experimental')

    def test_the_wide_front_is_the_default(self):
        self.assertEqual('AttackFormation', self.model.Formation(None))
        self.assertEqual('AttackFormation', self.model.Formation('wide'))
        self.assertEqual('AttackFormation', self.model.Formation('nonsense'))
        self.assertEqual('GrowthFormation', self.model.Formation('column'))

    def test_the_engine_words_pass_through(self):
        for word in ('AttackFormation', 'GrowthFormation'):
            self.assertEqual(word, self.model.Formation(word))

    def plan(self, squads, formation='nil'):
        return self.lua.eval('function(m,formation)'
                             ' local lead={id=9}'
                             ' local plan=m.Plan({lead},' + squads + ',2,' + formation + ')'
                             ' return plan end')(self.model)

    def test_the_plan_carries_the_word_and_its_own_default(self):
        plan = self.plan('{{id=1},{id=2}}')
        self.assertEqual('AttackFormation', plan.formation)
        plan = self.plan('{{id=1},{id=2}}', "'column'")
        self.assertEqual('GrowthFormation', plan.formation)

    def test_the_plan_does_not_grow_a_third_squad_for_one_leader(self):
        plan = self.plan('{{id=1},{id=2},{id=3}}')
        self.assertEqual(2, len(plan.squads))


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def block(self, name):
        # To the next method, not a fixed window: later versions add lines inside
        # this one (v155 put the picker and the above-plan line here).
        start = self.source.index(f'function Methods:{name}')
        end = self.source.find('\nfunction Methods:', start + 1)
        return self.source[start:end if end > 0 else len(self.source)]

    def test_the_three_actions_exist(self):
        for action in ('experimental_merge', 'experimental_split', 'experimental_formation'):
            self.assertIn(action, self.source, action)

    def test_the_revision_covers_the_formation(self):
        action = self.block('ExperimentalAction')
        self.assertIn("tostring(zone.formation)", action)
        self.assertIn('experimental_revision_conflict', self.source)

    def test_the_merge_is_the_players_press_and_is_logged_before_it_counts(self):
        merge = self.block('ExperimentalMergeAction')
        self.assertIn("experimental_merge'", merge)
        self.assertIn("experimental_merge_failed", merge)
        self.assertIn('self.experimentalWaveDone=nil', merge)
        self.assertIn('zone.revision=zone.revision+1', merge)
        self.assertIn("entry.leads={record.squads[1],record.squads[2]}", merge)

    def test_the_distance_is_spelled_in_the_log(self):
        merge = self.block('ExperimentalMergeAction')
        self.assertIn("' d='", merge)
        self.assertIn("string.format('%.1f'", merge)

    def test_the_split_returns_the_squads_with_a_reason(self):
        split = self.block('ExperimentalSplit')
        self.assertIn("experimental_split'", split)
        self.assertIn("reason='no_merge'", split)
        self.assertIn("entry.leads={}", split)
        for word in ('dead', 'manual', 'disabled', 'unreachable'):
            self.assertIn(word, self.source, word)

    def test_a_merge_ends_by_itself_when_it_can_no_longer_work(self):
        tick = self.block('ExperimentalMergeTick')
        for word in ("reason='dead'", "reason='disabled'", "reason='unreachable'"):
            self.assertIn(word, tick, word)
        self.assertIn('SquadFitsMerge', tick)
        self.assertIn("record.state='led'", tick)
        self.assertIn('experimental_merge_ready', tick)

    def test_the_passability_check_is_named_as_the_partial_one_it_is(self):
        fits = self.block('SquadFitsMerge')
        self.assertIn('self:Route(g)', fits)
        self.assertIn('trajectoryUnfit', fits)

    def test_the_wave_takes_merged_squads_first(self):
        list = self.block('WaveSquads')
        self.assertIn('merged=merged[g.id]~=nil', list)
        self.assertIn('a.merged==true', list)

    def test_the_wave_uses_the_players_formation(self):
        wave = self.source[self.source.index('function Methods:ExperimentalWaveTick'):]
        self.assertIn('local formation=plan.formation', wave)
        self.assertIn('IssueFormPatrol(objects,step.position,formation,0)', wave)
        self.assertNotIn("IssueFormPatrol(objects,step.position,'AttackFormation',0)", wave)
        self.assertIn('experimental_wave_issued', wave)
        self.assertIn('ExperimentalMergeTick', wave)

    def test_a_formation_swap_reissues_the_order(self):
        signature = self.source[self.source.index('local function experimentalWaveSignature'):
                                self.source.index('local function experimentalRetire')]
        self.assertIn("'f'..tostring(plan.formation", signature)

    def test_the_snapshot_carries_the_merges(self):
        self.assertIn('out.experimentalMerges=self:ExperimentalMergeSnapshot()', self.source)
        self.assertIn('counter.merged=table.getn(out.experimentalMerges)', self.source)
        self.assertIn('counter.formation=', self.source)

    def test_the_zone_snapshot_carries_the_formation(self):
        snapshot = self.block('ExperimentalZoneSnapshot')
        self.assertIn('formation=zone.formation', snapshot)

    def test_the_runtime_asks_for_its_own_modules(self):
        # v155 and later keep the pattern; only the number moves.
        self.assertRegex(self.source, r"rawget\(_G,'PSGExperimental\d{3}'\)")
        self.assertRegex(self.source, r"rawget\(_G,'PSGComposition\d{3}'\)")

    def test_the_older_model_still_loads(self):
        # A harness without v154 gets a stub that refuses the merge instead of
        # guessing at two squads (the older stand-ins in this file).
        self.assertIn("Merge=function() return nil,'model' end", self.source)
        self.assertIn('SameId=function(a,b) return a==b end', self.source)


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.block = self.ui[self.ui.index('-- v143: the Trajectory tab'):self.ui.index('S.Render=function()')]

    def test_the_three_controls_are_on_the_page(self):
        for name in ('experimental_merge', 'experimental_split', 'experimental_formation'):
            self.assertIn(f"Button(page,'{name}'", self.block, name)

    def test_the_labels_come_from_the_snapshot(self):
        self.assertIn("T(zone.formation=='GrowthFormation'", self.ui)
        self.assertIn("'experimental_formation_column' or 'experimental_formation_wide'", self.ui)

    def test_every_merge_has_a_row(self):
        self.assertIn('trajectory_merge_row', self.ui)
        self.assertIn('trajectory_merge_none', self.ui)
        self.assertIn('MergeRows()', self.ui)

    def test_the_page_still_issues_no_order(self):
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, self.block, forbidden)

    def test_the_page_has_room_for_the_new_row(self):
        self.assertIn('Size(S.pages.trajectory,344,384)', self.ui)

    def test_no_preset_word(self):
        for name in ('ui.lua', 'experimental.lua', 'runtime.lua', 'localization.lua'):
            body = (MOD / 'lua' / name).read_text(encoding='utf-8')
            self.assertNotIn('preset', body, name)


class TextTests(unittest.TestCase):
    KEYS = ('experimental_merge', 'experimental_split', 'experimental_formation',
            'experimental_formation_wide', 'experimental_formation_column',
            'experimental_merge_state_merging', 'experimental_merge_state_led',
            'trajectory_merge_row', 'trajectory_merge_none',
            'tip_experimental_merge', 'tip_experimental_split', 'tip_experimental_formation')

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

    def test_the_merge_row_reads_as_a_sentence(self):
        lua, localization = load('localization')
        args = lua.execute("return {'12','3','7','40','55','joining'}")
        ru = str(localization.Text('trajectory_merge_row', args, 'ru'))
        en = str(localization.Text('trajectory_merge_row', args, 'en'))
        for text in (ru, en):
            for part in ('12', '3', '7'):
                self.assertIn(part, text)
        self.assertIn('ведёт', ru)
        self.assertIn('leads', en)


if __name__ == '__main__':
    unittest.main()
