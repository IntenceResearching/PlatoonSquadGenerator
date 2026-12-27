"""v150: the mod registers the army's own experimentals itself.

The game never tells the mod "here is an experimental", so it looks: one bounded scan
of the map every 30 ticks, own army only, category EXPERIMENTAL. The registry keeps
the tick a unit was first seen on and reports the ones that are gone -- it is
bookkeeping, no order is issued here.
"""
import unittest
from pathlib import Path
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-150/PlatoonSquadGenerator'


def load(name):
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.lua, self.experimental = load('experimental')

    def test_the_experimental_category_is_the_mark(self):
        marked = self.lua.execute('return {CategoriesHash={EXPERIMENTAL=true}}')
        plain = self.lua.execute('return {CategoriesHash={LAND=true}}')
        listed = self.lua.execute("return {Categories={'EXPERIMENTAL','LAND'}}")
        self.assertTrue(self.experimental.IsExperimental(marked))
        self.assertFalse(self.experimental.IsExperimental(plain))
        self.assertTrue(self.experimental.IsExperimental(listed), 'a list of categories also counts')

    def test_a_blueprint_that_says_nothing_is_not_an_experimental(self):
        self.assertFalse(self.experimental.IsExperimental(self.lua.table_from({})))
        self.assertFalse(self.experimental.IsExperimental(None))

    def test_the_registry_keeps_the_first_seen_tick(self):
        seen = self.lua.execute("return {{id=7,blueprint='uel0001',position={1,0,2}}}")
        first, lost = self.experimental.Registry(seen, None, 100)
        self.assertEqual(sum(1 for _ in lost.values()), 0)
        self.assertEqual(first[7]['since'], 100)
        again, _ = self.experimental.Registry(seen, first, 400)
        self.assertEqual(again[7]['since'], 100, 'a rescan does not restart the clock')

    def test_a_unit_that_is_gone_is_reported_not_kept(self):
        seen = self.lua.execute("return {{id=7,blueprint='uel0001',position={1,0,2}}}")
        first, _ = self.experimental.Registry(seen, None, 100)
        registry, lost = self.experimental.Registry(self.lua.execute('return {}'), first, 400)
        self.assertEqual(sum(1 for _ in registry.values()), 0)
        self.assertEqual(lost[1]['id'], 7)


class RuntimeAndPanelTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')

    def test_the_scan_is_bounded_and_own_army_only(self):
        block = self.source[self.source.index('function Methods:ScanExperimentals'):][:2200]
        self.assertIn('EXPERIMENTAL_SCAN', block)
        self.assertIn('GetUnitsInRect', block)
        self.assertIn('u:GetArmy()==self.army', block)
        self.assertIn('IsExperimental', block)

    def test_the_panel_reads_plain_data(self):
        block = self.source[self.source.index('function Methods:ExperimentalList'):][:700]
        self.assertIn('leads', block)
        self.assertNotIn(':GetPosition()', block, 'no unit objects leave the sim')

    def test_the_registry_reaches_the_panel(self):
        self.assertIn('out.experimentals=self:ExperimentalList()', self.source)
        self.assertIn('trajectory_experimental_row', self.ui)


if __name__ == '__main__':
    unittest.main()
