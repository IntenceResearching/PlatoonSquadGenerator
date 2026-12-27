"""v152: the take is a total for the wave, not a per-experimental number.

The owner's clarification: it is "as if you selected three experimentals and a hundred
units, five squads of twenty, and ordered them all in one formation at once" -- three
leaders and five squads, split between them as evenly as the count allows. No
identified experimental means no plan: squads are never reserved for a leader that is
not there.
"""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-152/PlatoonSquadGenerator'


class WaveTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.model = self.lua.execute((MOD / 'lua/experimental.lua').read_text(encoding='utf-8'))

    def plan(self, leaders, squads, take=None):
        return self.model.Plan(self.lua.evaluate('function(a) return a end')(leaders),
                               self.lua.evaluate('function(a) return a end')(squads),
                               take)

    def leaders(self, count):
        return self.lua.execute(
            'local t={} for i=1,%d do t[i]={id=i,idle=true,position={i,0,i}} end return t' % count)

    def squads(self, count):
        return self.lua.execute(
            'local t={} for i=1,%d do t[i]={id=100+i} end return t' % count)

    def test_three_leaders_and_five_squads_form_one_wave(self):
        result = self.model.Plan(self.leaders(3), self.squads(10), 5)
        self.assertEqual(table_len(self, result['leaders']), 3)
        self.assertEqual(table_len(self, result['squads']), 5, 'five squads in total, not five each')
        self.assertEqual(dict(result['split'].items()), {1: 2, 2: 2, 3: 1})

    def test_two_leaders_split_five_squads_three_and_two(self):
        result = self.model.Plan(self.leaders(2), self.squads(10), 5)
        self.assertEqual(dict(result['split'].items()), {1: 3, 2: 2})

    def test_the_default_take_is_two_squads_in_total(self):
        result = self.model.Plan(self.leaders(3), self.squads(10))
        self.assertEqual(table_len(self, result['squads']), 2)
        self.assertEqual(table_len(self, result['leaders']), 3, 'all three leaders share the wave')

    def test_leaders_are_capped_at_three(self):
        result = self.model.Plan(self.leaders(5), self.squads(10), 5)
        self.assertEqual(table_len(self, result['leaders']), 3)

    def test_no_identified_experimental_means_no_plan(self):
        plan, reason = self.model.Plan(self.leaders(0), self.squads(4), 5)
        self.assertIsNone(plan)
        self.assertEqual(reason, 'no_experimental')

    def test_no_ready_squads_is_reported_not_invented(self):
        plan, reason = self.model.Plan(self.leaders(2), self.squads(0), 5)
        self.assertIsNone(plan)
        self.assertEqual(reason, 'no_squads')


def table_len(case, value):
    return sum(1 for _ in value.values()) if value is not None else 0


if __name__ == '__main__':
    unittest.main()
