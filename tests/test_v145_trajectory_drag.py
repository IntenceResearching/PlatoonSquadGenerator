"""v145: the trajectory on the map and grabbing a placed point.

Two things are checked: the map picture (the points of the trajectory the player is
editing, plus the loop that walks them) and the grab -- press near a point, release
to move it. The hit test is in screen space (`view:Project`), so a point can be
grabbed at any zoom.

Mock only: whether `WorldView:Project` really answers like this in the game, and
whether the release coordinate is the one the player sees, is on the playtest
checklist (`docs/research/TRAJECTORY-NATIVE-UI-RECON.md`, section 6).
"""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD145 = ROOT / 'experiments/rally-145/PlatoonSquadGenerator'
MARKERS = MOD145 / 'lua/map_markers.lua'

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

# The harness answers GetMouseWorldPos() with {42,0,99} both on press and on
# release, and view:Project(p) with {x=p[1],y=p[3]}.
TWO_POINTS = '{{42,0,99},{200,0,300}}'


class TrajectoryMapTests(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def setUp(self):
        with patch.object(integration, 'MOD', MOD145):
            integration.PlaytestUITests.setUp(self)
        self.runlua(OPEN_TAB)

    def update(self, points=TWO_POINTS):
        self.runlua(SNAPSHOT % points)

    def press(self, x, y, button='Left'):
        self.runlua(f"view:HandleEvent({{Type='ButtonPress',Modifiers={{{button}=true}},x={x},y={y}}})")

    def release(self, x, y):
        self.runlua(f"view:HandleEvent({{Type='ButtonRelease',Modifiers={{Left=true}},x={x},y={y}}})")

    # --- the picture -------------------------------------------------------

    def test_the_scene_draws_the_edited_trajectory_and_its_loop(self):
        self.update()
        # Load the module from its own file: the scene is a pure function of its
        # input, so the map picture is checked without the game's meshes.
        self.runlua(f"""
            dofile('{MARKERS}')
            mapScene=GetMapMarkers().Scene({{mode='always',army=1,main=1,groups={{}},snapshot={{}},
                trajectory={{id=7,points={{{{42,0,99}},{{200,0,300}}}}}}}})
        """)
        self.assertEqual(self.ev('table.getn(mapScene.points)'), 2)
        self.assertEqual(self.ev('mapScene.points[1].kind'), 'trajectory')
        self.assertEqual(self.ev('mapScene.points[2].text'), '2')
        self.assertEqual(self.ev('table.getn(mapScene.tracks)'), 1, 'the loop that walks the points')
        self.assertEqual(self.ev('mapScene.tracks[1].rgb'), 'c69bff')

    def test_a_single_point_draws_no_loop(self):
        self.runlua(f"""
            dofile('{MARKERS}')
            mapScene=GetMapMarkers().Scene({{mode='always',army=1,main=1,groups={{}},snapshot={{}},
                trajectory={{id=7,points={{{{42,0,99}}}}}}}})
        """)
        self.assertEqual(self.ev('table.getn(mapScene.tracks)'), 0)

    # --- the grab ----------------------------------------------------------

    def test_a_press_near_a_point_grabs_it_and_the_release_sends_the_move(self):
        self.update()
        self.press(45, 102)          # within 16 px of the first point at (42,99)
        self.assertEqual(self.ev('table.getn(sent)'), 0, 'the grab itself sends nothing')
        self.release(45, 102)
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_point_move')
        self.assertEqual(self.ev('sent[1].Args.index'), 1)
        self.assertEqual(self.ev('sent[1].Args.id'), 7)
        self.assertEqual(self.ev('sent[1].Args.expectedRevision'), 4)
        self.assertEqual(self.ev('sent[1].Args.x'), 42)
        self.assertEqual(self.ev('sent[1].Args.z'), 99)

    def test_a_press_away_from_every_point_goes_to_the_game(self):
        self.update()
        before = self.ev('stockEvents')
        self.press(500, 500)
        self.release(500, 500)
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertGreater(self.ev('stockEvents'), before, 'an ordinary click is not swallowed')

    def test_the_second_point_is_grabbable_too(self):
        self.update()
        self.press(203, 297)         # the point at (200,300)
        self.release(203, 297)
        self.assertEqual(self.ev('sent[1].Args.index'), 2)

    def test_right_click_drops_the_grab_without_moving_anything(self):
        self.update()
        self.press(45, 102)
        self.press(45, 102, 'Right')
        self.release(45, 102)
        self.assertEqual(self.ev('table.getn(sent)'), 0, 'a cancelled grab moves nothing')

    def test_leaving_the_tab_drops_the_grab(self):
        self.update()
        self.press(45, 102)
        self.runlua("local function byName(n) for _,c in ipairs(controls) do if c.psgName==n then return c end end end"
                    " byName('groups'):OnClick()")
        self.release(45, 102)
        self.assertEqual(self.ev('table.getn(sent)'), 0)

    def test_without_a_selected_trajectory_a_click_is_the_game_s(self):
        self.update('{}')
        before = self.ev('stockEvents')
        self.press(45, 102)
        self.release(45, 102)
        self.assertEqual(self.ev('table.getn(sent)'), 0)
        self.assertGreater(self.ev('stockEvents'), before)


if __name__ == '__main__':
    unittest.main()
