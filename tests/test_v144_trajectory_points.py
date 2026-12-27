"""v144: placing a trajectory point on the map.

The click is the mod's own WorldView handler -- the path that already exists for
picking a rally -- and FAF's `ping` command mode is asked only for its native
patrol cursor. That split is deliberate: FAF ends a command mode with
`isCancel=false` not only on a click but also when the selection changes
(lua/ui/game/commandmode.lua:197-207 at FAF 7302cf33), so hanging the action on
the mode's end-behaviour would add a point when the player selected another unit.

Checked here: the press arms, the click sends the point with the trajectory id and
its revision, right click cancels without sending, the native mode is started with
the patrol cursor and closed after the click, and the whole thing degrades to the
mod's own click handler when `CommandMode` is absent (another FAF build).

Mock only. Whether the native cursor and the mode really behave like this in the
game is on the playtest checklist, not in here.
"""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD144 = ROOT / 'experiments/rally-144/PlatoonSquadGenerator'

OPEN_TAB = '''
local function byName(name)
  for _,c in ipairs(controls) do if c.psgName==name then return c end end
end
byName('trajectory'):OnClick()
'''

SNAPSHOT = '''local snap={id=1,entityId=10,revision=3,state='running',production={enabled=true},
  influenceMode='yellow',influenceRevision=2,controlOn=true,controlRevision=1,
  plans={},items={},route={},catalogue={},cycleList=true,
  trajectoryOn=true,trajectoryRevision=5,
  trajectories={{id=7,revision=4,points=%s,groups={},mode='precise',
    filter={land=true,sea=true,air=true}}}}
Update({army=1,groups={},snapshot=snap})'''

STUB = '''
-- A stand-in for FAF's command mode: it records what the mod asks of it and
-- never touches the game. The real module only exists inside the game's UI.
commandModeStub={started=nil,ended=0}
local realImport=import
function import(path)
  if path=='/lua/ui/game/commandmode.lua' then
    return {
      StartCommandMode=function(mode,data) commandModeStub.started={mode=mode,data=data} end,
      EndCommandMode=function(isCancel) commandModeStub.ended=commandModeStub.ended+1;
        commandModeStub.cancel=isCancel end,
    }
  end
  return realImport(path)
end
'''


class TrajectoryPointTests(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def setUp(self):
        with patch.object(integration, 'MOD', MOD144):
            integration.PlaytestUITests.setUp(self)
        self.runlua(OPEN_TAB)

    def update(self, points='{}'):
        self.runlua(SNAPSHOT % points)

    def click(self, name):
        self.runlua(f"for _,c in ipairs(controls) do if c.psgName=='{name}' then c:OnClick() end end")

    def view_click(self, button='Left'):
        self.runlua(f"view:HandleEvent({{Type='ButtonPress',Modifiers={{{button}=true}}}})")

    def test_the_point_button_only_arms_the_click(self):
        self.update()
        self.click('trajectory_point')
        self.assertEqual(self.ev('table.getn(sent)'), 0, 'arming sends nothing')

    def test_the_click_sends_the_point_with_the_trajectory_and_its_revision(self):
        self.update()
        self.click('trajectory_point')
        self.view_click()
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_point_add')
        # GetMouseWorldPos() in the harness answers {42,0,99}; the model wants x/z.
        self.assertEqual(self.ev('sent[1].Args.x'), 42)
        self.assertEqual(self.ev('sent[1].Args.z'), 99)
        self.assertEqual(self.ev('sent[1].Args.id'), 7)
        self.assertEqual(self.ev('sent[1].Args.expectedRevision'), 4)

    def test_a_second_click_does_not_add_a_second_point(self):
        self.update()
        self.click('trajectory_point')
        self.view_click()
        before = self.ev('stockEvents')
        self.view_click()
        self.assertEqual(self.ev('table.getn(sent)'), 1, 'one arming, one point')
        self.assertGreater(self.ev('stockEvents'), before, 'the click goes back to the game')

    def test_right_click_cancels_without_sending(self):
        self.update()
        self.click('trajectory_point')
        self.view_click('Right')
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        before = self.ev('stockEvents')
        self.view_click()
        self.assertEqual(self.ev('table.getn(sent)'), 0, 'disarmed: nothing to add')
        self.assertGreater(self.ev('stockEvents'), before)

    def test_the_native_mode_supplies_the_patrol_cursor_and_is_closed_after_the_click(self):
        self.update()
        self.runlua(STUB)
        self.click('trajectory_point')
        self.assertEqual(self.ev('commandModeStub.started.mode'), 'ping')
        self.assertEqual(self.ev('commandModeStub.started.data.name'), 'RULEUCC_Patrol')
        self.assertEqual(self.ev('commandModeStub.ended'), 0, 'the mode stays open while aiming')
        self.view_click()
        self.assertEqual(self.ev('commandModeStub.ended'), 1, 'the mode must not outlive the click')
        self.assertEqual(self.ev('commandModeStub.cancel'), True)
        self.assertEqual(self.ev('table.getn(sent)'), 1)

    def test_right_click_also_closes_the_native_mode(self):
        self.update()
        self.runlua(STUB)
        self.click('trajectory_point')
        self.view_click('Right')
        self.assertEqual(self.ev('commandModeStub.ended'), 1)
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_without_the_faf_command_mode_the_click_still_places_a_point(self):
        # No stub here: `import` in the harness does not know that path, which is
        # exactly the "other FAF build" case.
        self.update()
        self.click('trajectory_point')
        self.view_click()
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_point_add')

    def test_leaving_the_tab_drops_the_armed_click_and_the_cursor(self):
        self.update()
        self.runlua(STUB)
        self.click('trajectory_point')
        self.runlua("local function byName(n) for _,c in ipairs(controls) do if c.psgName==n then return c end end end"
                    " byName('groups'):OnClick()")
        self.assertEqual(self.ev('commandModeStub.ended'), 1, 'the cursor must not survive the tab change')
        before = self.ev('stockEvents')
        self.view_click()
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertGreater(self.ev('stockEvents'), before)

    def test_removing_the_last_point_needs_two_presses(self):
        self.update('{{100,0,200},{50,0,60}}')
        click = "for _,c in ipairs(controls) do if c.psgName=='trajectory_point_remove' then c:OnClick() end end"
        self.runlua(click)
        self.assertEqual(self.ev('table.getn(sent)'), 0, 'one press must not remove')
        self.runlua(click)
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_point_remove')
        self.assertEqual(self.ev('sent[1].Args.index'), 2, 'the last point of two')
        self.assertEqual(self.ev('sent[1].Args.id'), 7)
        self.assertEqual(self.ev('sent[1].Args.expectedRevision'), 4)

    def test_removing_with_no_points_sends_nothing(self):
        self.update()
        self.click('trajectory_point_remove')
        self.click('trajectory_point_remove')
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_the_new_texts_exist_in_both_languages(self):
        language = self.runlua('return localization')
        for key in ('trajectory_point', 'trajectory_point_remove', 'trajectory_point_remove_sure',
                    'trajectory_point_armed', 'tip_trajectory_point',
                    'tip_trajectory_point_remove'):
            for code in ('ru', 'en'):
                text = language['Text'](key, None, code)
                self.assertNotEqual(str(text), key, f'{code}: {key}')
                self.assertTrue(str(text).strip(), f'{code}: {key}')


if __name__ == '__main__':
    unittest.main()
