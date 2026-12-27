"""v157: the lone SACU (TRAJECTORY.md 10) and the wait for a higher tier.

The owner, 2026-12-26: combat engineers and mini-ACUs (`SUBCOMMANDER`) built in a
squad "могли занимать позицию внутри ближайшего отряда, если у них одиночный
сквад" -- one SACU walks into the nearest squad with a free place, two or more are
a squad of their own. The owner, 2026-12-27: "пусть экспы ждут тир сквада повыше в
районе двух сквадов от целевого" -- an automatic merge is held back when a better
tier is within two squads of the pair.

Mock only: nothing here proves a SACU walked anywhere in game.
"""

import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-157/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


class SacuTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.sacu = load('sacu')

    def blueprints(self):
        return self.lua.execute('''
          return {sac={CategoriesHash={SUBCOMMANDER=true,ENGINEER=true,LAND=true}},
                  tank={CategoriesHash={MOBILE=true,LAND=true,TECH2=true}},
                  list={SUBCOMMANDER=true}}''')

    @staticmethod
    def unwrap(value):
        """A Lua call with two answers arrives as a tuple."""
        return value if isinstance(value, tuple) else (value, None)

    def entries(self, *names):
        bp = self.blueprints()
        body = ','.join('{blueprint=bp.%s}' % name for name in names)
        return self.lua.eval('function(bp) return {' + body + '} end')(bp)

    def test_a_sacu_is_the_category(self):
        bp = self.blueprints()
        self.assertTrue(bool(self.sacu.IsSac(bp.sac)))
        self.assertFalse(bool(self.sacu.IsSac(bp.tank)))
        # The list form of the categories answers the same way.
        self.assertTrue(bool(self.sacu.IsSac(self.lua.execute(
            'return {Categories={"SUBCOMMANDER","ENGINEER"}}'))))

    def test_two_sacus_are_not_a_lone_sacu(self):
        self.assertTrue(self.unwrap(self.sacu.Alone(self.entries('sac')))[0])
        self.assertFalse(self.unwrap(self.sacu.Alone(self.entries('sac', 'sac')))[0])
        self.assertFalse(self.unwrap(self.sacu.Alone(self.entries('tank')))[0])
        self.assertFalse(self.unwrap(self.sacu.Alone(self.lua.execute('return {}')))[0])

    def test_the_count_of_sacus(self):
        self.assertEqual(1, int(self.sacu.Count(self.entries('sac'))))
        self.assertEqual(2, int(self.sacu.Count(self.entries('sac', 'tank', 'sac'))))

    def test_the_nearest_squad_with_a_free_place_wins(self):
        candidates = self.lua.execute('''return {
            {id=5,center={100,0,100},free=3},
            {id=2,center={10,0,10},free=0},
            {id=7,center={50,0,50},free=1}}''')
        choice = self.unwrap(self.sacu.Choose(
            candidates, self.lua.execute('return {0,0,0}'), None))[0]
        self.assertEqual(7, int(choice.target))
        self.assertEqual(1, int(choice.slot))

    def test_a_full_squad_is_not_a_target(self):
        candidates = self.lua.execute('return {{id=2,center={10,0,10},free=0}}')
        choice, why = self.sacu.Choose(candidates, self.lua.execute('return {0,0,0}'), None)
        self.assertIsNone(choice)
        self.assertEqual('no_target', why)

    def test_a_sent_or_manual_squad_is_not_a_target(self):
        candidates = self.lua.execute('''return {
            {id=1,center={10,0,10},free=3,sent=true},
            {id=2,center={20,0,20},free=3,manual=true},
            {id=3,center={30,0,30},free=2}}''')
        choice = self.unwrap(self.sacu.Choose(
            candidates, self.lua.execute('return {0,0,0}'), None))[0]
        self.assertEqual(3, int(choice.target))

    def test_a_tie_goes_to_the_lower_id(self):
        candidates = self.lua.execute('return {{id=9,center={10,0,10},free=1},{id=4,center={10,0,10},free=1}}')
        choice = self.unwrap(self.sacu.Choose(
            candidates, self.lua.execute('return {0,0,0}'), None))[0]
        self.assertEqual(4, int(choice.target))

    def test_the_route_check_is_the_callers(self):
        candidates = self.lua.execute('return {{id=1,center={10,0,10},free=1}}')
        fits = self.lua.eval('function() return false end')
        choice, why = self.sacu.Choose(candidates, self.lua.execute('return {0,0,0}'), fits)
        self.assertIsNone(choice)
        self.assertEqual('no_target', why)

    def test_an_unknown_reason_becomes_unknown(self):
        self.assertEqual('unknown', str(self.sacu.Reason('nonsense')))
        self.assertEqual('joined', str(self.sacu.Reason('joined')))

    def test_the_radius_is_a_number(self):
        self.assertEqual(40, int(self.sacu.JOIN_RADIUS))


class WaitTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.model = load('experimental')

    def squads(self, *tiers):
        body = ','.join('{id=%d,tier=%d,tierTotal=%d}' % (index + 1, tier, tier * 5)
                        for index, tier in enumerate(tiers))
        return self.lua.eval('function() return {' + body + '} end')()

    def test_a_better_tier_within_two_squads_is_waited_for(self):
        wait = self.model.Wait(self.squads(2, 2), self.squads(3))
        self.assertEqual(1, int(wait.id), 'the third squad is the one worth waiting for')

    def test_the_same_tier_is_not_waited_for(self):
        self.assertIsNone(self.model.Wait(self.squads(2, 2), self.squads(2, 2)))

    def test_only_the_two_nearest_ahead_count(self):
        # Two squads of the same tier come first; the better one is the third and
        # outside the window the owner named.
        ahead = self.squads(1, 1, 3)
        self.assertIsNone(self.model.Wait(self.squads(2, 2), ahead))

    def test_a_pair_that_already_carries_the_best_tier_waits_for_nothing(self):
        self.assertIsNone(self.model.Wait(self.squads(3, 2), self.squads(3)))

    def test_nothing_to_compare_means_no_wait(self):
        self.assertIsNone(self.model.Wait(self.squads(), self.squads(3)))
        self.assertIsNone(self.model.Wait(self.squads(2), self.squads()))

    def test_the_window_is_two_by_default(self):
        self.assertEqual(2, int(self.model.WAIT_WINDOW))
        self.assertFalse(bool(self.model.WAIT_BY_TOTAL))

    def test_the_total_reading_is_switchable(self):
        # With the switch on, the summed tier decides instead of the highest one.
        model = self.model
        model.WAIT_BY_TOTAL = True
        try:
            pair = self.squads(2)          # tierTotal 10
            ahead = self.lua.execute('return {{id=1,tier=1,tierTotal=30}}')
            self.assertIsNotNone(model.Wait(pair, ahead))
        finally:
            model.WAIT_BY_TOTAL = False


class WeightTierTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.heavy = load('heavy')

    def test_a_squad_names_its_highest_tier(self):
        self.heavy.OVERRIDES['t2'] = 100
        self.heavy.OVERRIDES['t3'] = 100
        entries = self.lua.eval('''function() return {{blueprint={CategoriesHash={TECH2=true,MOBILE=true,LAND=true}},id='t2'},
            {blueprint={CategoriesHash={TECH3=true,MOBILE=true,LAND=true}},id='t3'}} end''')()
        bundle = self.heavy.Squad(entries)
        self.assertEqual(3, int(bundle.tier))
        self.heavy.OVERRIDES['t2'] = None
        self.heavy.OVERRIDES['t3'] = None


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')

    def block(self, name):
        start = self.source.index(f'function Methods:{name}')
        end = self.source.find('\nfunction Methods:', start + 1)
        return self.source[start:end if end > 0 else len(self.source)]

    def test_the_module_is_loaded_like_the_others(self):
        self.assertIn("local SACU=rawget(_G,'PSGSacu157')", self.source)
        self.assertIn("import(mod.location .. '/lua/sacu.lua')", self.source)
        self.assertIn('SACU={JOIN_RADIUS=40', self.source, 'the harness fallback')

    def test_the_pass_runs_before_the_group_acts(self):
        tick = self.block('TickGroup')
        self.assertIn('self:TickSacu(g)', tick)
        self.assertLess(tick.index('self:TickSacu(g)'), tick.index('RefreshGrid'))

    def test_a_lone_sacu_walks_and_then_joins(self):
        pass_ = self.block('TickSacu')
        self.assertIn('SACU.IsSac(blueprint)', pass_)
        self.assertIn('D.Pcall(IssueMove,{entry.object},choice.center)', pass_)
        self.assertIn('sacu_walking', pass_)
        self.assertIn('sacu_joined', pass_)
        self.assertIn('target.required[entry.blueprint]', pass_, 'the newcomer must be wanted')

    def test_two_sacus_are_left_alone(self):
        # The rule only fires for a squad of exactly one unit.
        self.assertIn('table.getn(g.units or {})~=1 then return false end', self.block('TickSacu'))

    def test_the_join_reorders_nobody(self):
        pass_ = self.block('TickSacu')
        for forbidden in ('IssueForm', 'SetTarget', 'SetRally', 'IssueClear'):
            self.assertNotIn(forbidden, pass_, forbidden)

    def test_the_wait_reaches_the_merge(self):
        merge = self.block('ExperimentalMergeAction')
        self.assertIn('experimental_merge_wait', merge)
        self.assertIn("reason='better_tier'", merge)
        self.assertIn("if why~='manual' then", merge, 'a named squad is not held back')

    def test_the_wait_compares_the_two_ahead(self):
        wait = self.block('ExperimentalWait')
        self.assertIn('EXPERIMENTAL.Order(candidates,nil)', wait)
        self.assertIn('EXPERIMENTAL.Wait(pair,ahead)', wait)

    def test_the_snapshot_carries_the_sacu_state(self):
        self.assertIn('out.sacu=self:SacuSnapshot()', self.source)
        snapshot = self.block('SacuSnapshot')
        self.assertIn('joined=', snapshot)
        self.assertIn('walking=', snapshot)


class PanelTests(unittest.TestCase):
    def test_the_zone_page_names_the_sacu_state(self):
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.assertIn("'trajectory_sacu_row'", ui)
        self.assertIn("'trajectory_pick_wait'", ui)

    def test_the_new_texts_are_in_both_languages(self):
        localization = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')
        for key in ('trajectory_sacu_row', 'trajectory_pick_wait'):
            for language in ('L.ru.', 'L.en.'):
                self.assertEqual(localization.count(f'{language}{key}='), 1, language + key)

    def test_no_preset_word(self):
        for name in ('sacu.lua', 'ui.lua', 'experimental.lua', 'runtime.lua', 'localization.lua'):
            self.assertNotIn('preset', (MOD / 'lua' / name).read_text(encoding='utf-8').lower(), name)


if __name__ == '__main__':
    unittest.main()
