"""v142: who the experimental takes, and why.

The rules are the owner's (docs/design/TRAJECTORY.md 11.1, 11.4, 11.5.2). The
module is a pure function over plain data, so every rule can be checked without
the game -- which is the only way to know the priority order is what was asked
for instead of what felt reasonable while writing it.

Nothing here claims a squad was taken: routing and the merge itself are ahead.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-142/PlatoonSquadGenerator'


class ExperimentalTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.module = self.lua.execute((MOD / 'lua/experimental.lua').read_text(encoding='utf-8'))

    def squad(self, id, **fields):
        data = {'id': id, 'sent': False, 'manual': False, 'explicit': False, 'baseTier': 1,
                'aaTier': 0, 'heavy': {'t3': 0, 't2': 0, 't1': 0, 'score': 0},
                'center': {1: 0, 2: 0, 3: 0}}
        data.update(fields)
        return self.tbl(data)

    def tbl(self, mapping):
        out = {}
        for key, value in mapping.items():
            if isinstance(value, dict):
                value = {k: v for k, v in value.items()} if all(isinstance(k, int) for k in value) else value
                value = self.lua.table_from(value)
            out[key] = value
        return self.lua.table_from(out)

    def squads(self, *items):
        return self.lua.table_from({index: item for index, item in enumerate(items, start=1)})

    def picked(self, *items):
        picked = self.module.Pick(self.squads(*items))
        return picked

    def test_the_marked_squad_goes_first(self):
        picked, reason = self.picked(self.squad(1, baseTier=3), self.squad(2, explicit=True))
        self.assertEqual(picked['id'], 2)
        self.assertEqual(reason, 'explicit')

    def test_a_squad_with_anti_air_beats_a_heavier_one_without_it(self):
        picked, reason = self.picked(self.squad(1, heavy={'t3': 9, 't2': 0, 't1': 0, 'score': 5000}),
                                     self.squad(2, aaTier=1))
        self.assertEqual(picked['id'], 2)
        self.assertEqual(reason, 'aa1')

    def test_the_tier_of_the_anti_air_is_what_counts(self):
        picked, reason = self.picked(self.squad(1, aaTier=1), self.squad(2, aaTier=3), self.squad(3, aaTier=2))
        self.assertEqual(picked['id'], 2)
        self.assertEqual(reason, 'aa3')

    def test_anti_air_is_a_bonus_not_a_requirement(self):
        # The owner's answer: if nothing has anti-air the group is still formed.
        picked, reason = self.picked(self.squad(1, heavy={'t3': 1, 't2': 0, 't1': 0, 'score': 10}))
        self.assertEqual(picked['id'], 1)
        self.assertEqual(reason, 'heavy')

    def test_the_heavy_count_is_compared_tier_by_tier(self):
        # The literal `totalHEAVYcount: Т3>T2>T1`: one T3 heavy beats ten T1 ones.
        picked, _ = self.picked(self.squad(1, heavy={'t3': 0, 't2': 0, 't1': 10, 'score': 900}),
                                self.squad(2, heavy={'t3': 1, 't2': 0, 't1': 0, 'score': 100}))
        self.assertEqual(picked['id'], 2)
        picked, _ = self.picked(self.squad(1, heavy={'t3': 1, 't2': 0, 't1': 0, 'score': 100}),
                                self.squad(2, heavy={'t3': 1, 't2': 5, 't1': 0, 'score': 100}))
        self.assertEqual(picked['id'], 2)

    def test_the_weighted_score_and_then_the_base_tier_break_ties(self):
        picked, _ = self.picked(self.squad(1, heavy={'t3': 1, 't2': 0, 't1': 0, 'score': 100}),
                                self.squad(2, heavy={'t3': 1, 't2': 0, 't1': 0, 'score': 900}))
        self.assertEqual(picked['id'], 2)
        picked, _ = self.picked(self.squad(1, baseTier=1), self.squad(2, baseTier=3))
        self.assertEqual(picked['id'], 2)

    def test_a_full_tie_goes_to_the_lower_squad_number(self):
        picked, _ = self.picked(self.squad(7), self.squad(3), self.squad(5))
        self.assertEqual(picked['id'], 3)

    def test_a_sent_squad_or_one_with_a_manual_order_is_never_taken(self):
        picked, _ = self.picked(self.squad(1, baseTier=3, sent=True),
                                self.squad(2, baseTier=3, manual=True),
                                self.squad(3, baseTier=1))
        self.assertEqual(picked['id'], 3)
        self.assertIsNone(self.module.Pick(self.squads(self.squad(1, sent=True))))

    def test_the_leads_are_the_two_closest_squads(self):
        experimental = self.tbl({'center': {1: 0, 2: 0, 3: 0}})
        squads = self.squads(self.squad(1, center={1: 500, 2: 0, 3: 0}),
                             self.squad(2, center={1: 100, 2: 0, 3: 0}),
                             self.squad(3, center={1: 300, 2: 0, 3: 0}))
        leads = self.module.Leads(experimental, squads)
        self.assertEqual([lead['squad']['id'] for lead in leads.values()], [2, 3])
        self.assertAlmostEqual(leads[1]['distance'], 100, places=3)

    def test_a_tie_goes_to_the_lower_squad_number_and_a_refused_squad_is_passed_over(self):
        experimental = self.tbl({'center': {1: 0, 2: 0, 3: 0}})
        squads = self.squads(self.squad(9, center={1: 100, 2: 0, 3: 0}),
                             self.squad(4, center={1: 100, 2: 0, 3: 0}),
                             self.squad(2, center={1: 50, 2: 0, 3: 0}))
        leads = self.module.Leads(experimental, squads, self.lua.eval('function(s) return s.id ~= 2 end'))
        self.assertEqual([lead['squad']['id'] for lead in leads.values()], [4, 9])

    def test_the_marked_squad_leads_and_the_second_is_closest_to_it(self):
        # 11.5.3: the merged squad must not be a thin line across the whole map.
        experimental = self.tbl({'center': {1: 0, 2: 0, 3: 0}})
        squads = self.squads(self.squad(1, explicit=True, center={1: 1000, 2: 0, 3: 0}),
                             self.squad(2, center={1: 0, 2: 0, 3: 0}),
                             self.squad(3, center={1: 1100, 2: 0, 3: 0}))
        leads = self.module.Leads(experimental, squads)
        self.assertEqual([lead['squad']['id'] for lead in leads.values()], [1, 3])

    def test_one_experimental_leads_two_squads_and_never_more(self):
        experimental = self.tbl({'center': {1: 0, 2: 0, 3: 0}})
        squads = self.squads(*[self.squad(i, center={1: i * 10, 2: 0, 3: 0}) for i in range(1, 6)])
        self.assertEqual(len(list(self.module.Leads(experimental, squads).values())), 2)
        self.assertEqual(self.module.MAX_LEADS, 2)

    def test_the_experimental_goes_on_top_of_the_plan(self):
        planned = self.module.AbovePlan(20, True)
        self.assertEqual((planned['plan'], planned['extra'], planned['total']), (20, 1, 21))
        self.assertEqual(planned['marker'], 'experimental_above_plan')
        without = self.module.AbovePlan(20, False)
        self.assertEqual((without['plan'], without['extra'], without['total']), (20, 0, 20))


if __name__ == '__main__':
    unittest.main()
