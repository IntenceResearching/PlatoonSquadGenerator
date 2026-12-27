"""v148: what the squad waits for when no unit can walk the trajectory.

Nobody is dropped or forgotten: the group asks again every tick and goes the
moment the trajectory becomes walkable. But the reason has to be visible -- a log
line alone leaves a silent squad and no idea why -- so it travels in the snapshot
and lands on the point's own row in the panel.
"""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD148 = ROOT / 'experiments/rally-148/PlatoonSquadGenerator'

OPEN_TAB = '''
local function byName(name)
  for _,c in ipairs(controls) do if c.psgName==name then return c end end
end
byName('trajectory'):OnClick()
'''

SNAPSHOT = '''Update({army=1,groups={},snapshot={id=1,entityId=10,revision=3,state='running',
  production={enabled=true},influenceMode='yellow',influenceRevision=2,
  controlOn=true,controlRevision=1,plans={},items={},route={},catalogue={},
  cycleList=true,trajectoryOn=true,trajectoryRevision=5,trajectoryUnfit=%s,
  trajectories={{id=7,revision=4,points={{100,0,200},{300,0,400}},groups={1},
    mode='precise',filter={land=true,sea=true,air=true}}}}})

local function byName(name)
  for _,c in ipairs(controls) do if c.psgName==name then return c end end
end
byName('trajectory'):OnClick()
'''


class UnfitRowTests(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def setUp(self):
        with patch.object(integration, 'MOD', MOD148):
            integration.PlaytestUITests.setUp(self)
        self.runlua(OPEN_TAB)

    def rows(self):
        return [self.ev(f"lists['trajectory_point_list'] and 1") and row for row in ()] or self.runlua(
            "local out={} for _,l in ipairs(lists) do for _,row in ipairs(l.rows or {}) do"
            " out[table.getn(out)+1]=row end return table.concat(out,'\\n')")

    def test_the_blocked_point_says_why(self):
        self.runlua(SNAPSHOT % "{groupId=1,trajectoryId=7,point='2',revision=4,reason='point_wet:2'}")
        text = self.runlua("local out={} for _,l in ipairs(lists) do for _,row in ipairs(l.rows or {}) do"
                           " out[table.getn(out)+1]=row end end return table.concat(out,'\\n')")
        self.assertIn('вода', text, text)
        self.assertIn('2', text)

    def test_a_point_of_another_trajectory_is_not_marked(self):
        self.runlua(SNAPSHOT % "{groupId=1,trajectoryId=9,point='1',revision=4,reason='point_wet:1'}")
        text = self.runlua("local out={} for _,l in ipairs(lists) do for _,row in ipairs(l.rows or {}) do"
                           " out[table.getn(out)+1]=row end end return table.concat(out,'\\n')")
        self.assertNotIn('вода', text)

    def test_no_record_no_marks(self):
        self.runlua(SNAPSHOT % 'false')
        text = self.runlua("local out={} for _,l in ipairs(lists) do for _,row in ipairs(l.rows or {}) do"
                           " out[table.getn(out)+1]=row end end return table.concat(out,'\\n')")
        self.assertNotIn('вода', text)


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.source = (MOD148 / 'lua/runtime.lua').read_text(encoding='utf-8')

    def test_the_wait_is_explained_and_rate_limited(self):
        self.assertIn("waiting_for_a_walkable_trajectory", self.source)
        self.assertIn("g.lastUnfitLog", self.source)
        self.assertIn("g.trajectoryUnfit={reason=reason", self.source)

    def test_the_reason_travels_into_the_snapshot(self):
        block = self.source[self.source.index('out.trajectoryUnfit='):][:260]
        self.assertIn('groupId=group.id', block)
        self.assertIn('reason=group.trajectoryUnfit.reason', block)

    def test_a_fitting_route_clears_the_record(self):
        self.assertIn('g.trajectoryUnfit=nil', self.source)


if __name__ == '__main__':
    unittest.main()
