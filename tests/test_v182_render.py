"""v181 (kept on v182): the assembled panel opens every page and sub-tab, empty and filled, with no overlaps.

AGENTS.md asks for this run with every panel change: `tools/check_ui_layout.py`
reads coordinates from the text and sees none of the code.  Here the shipped
`ui.lua` of v180 runs on the Maui stubs of `test_playtest_integration`, every
page tab and every «Траектория» sub-tab is clicked with an empty snapshot and
with a filled one, and on each the visible controls must not share a pixel
(`test_v170_render`).  The filled snapshot carries what v178 draws differently:
a joined pair of trajectories with the first one selected (the second row is the
yellow partner), a drawn zone, a suggestion list and the wave state -- in v178
the held-squad count, the forwarded-pair note and the mixed-wave note, the
longest words the state can show; the group row names the squad sent ahead.
v179 drew nothing new, v180 changed only the sim, and v181 touches the panel in
two places: every row of the trajectory list carries a hover (the v138 scan had
found the rows without one), and the enable button with several factories
selected sends `power` for the whole selection.  So the checks are that the
pages are still clean, that the list page survives the owner's sequence of
game_28342505 (a trajectory deleted and four created), and that a hovered row
still answers the click and the wheel.

v182 changes nothing the panel draws (the diagnostic wrapper, the idle-departure
sweep and the heap columns are sim/log work); the pages must still be clean on
the v182 `ui.lua`, which the packer ships.
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_v170_render as render  # noqa: E402

NEWEST = ROOT / 'experiments/rally-182/PlatoonSquadGenerator'

TABS = ('groups', 'overview', 'squads', 'trajectory', 'experimental')
SUBTABS = ('points', 'groups')

SNAPSHOT = """
  local snap={}
  snap.id=1; snap.entityId=10; snap.revision=3; snap.state='running'
  snap.production={enabled=true}
  snap.influenceMode='yellow'; snap.influenceRevision=2
  snap.controlOn=true; snap.controlRevision=1
  snap.plans={}; snap.items={}; snap.route={}; snap.catalogue={}; snap.cycleList=true
  snap.trajectoryOn=true; snap.trajectoryRevision=4
  snap.trajectories={
    {id=1,revision=2,mode='alternate',link=2,points={{600,0,700},{640,0,720},{600,0,760}},
      filter={air=true,sea=false,land=true},groups={1}},
    {id=2,revision=3,mode='alternate',link=1,points={{700,0,700},{740,0,740}},
      filter={air=true,sea=true,land=true},groups={}}}
  snap.experimentals={{id=83,bp='uel0401',since=7272,inArea=true}}
  snap.experimentalMerges={}; snap.sacu={joined=0,walking=0}
  snap.experimentalZone={shape='rect',placed=true,x=378,z=699,minX=358,maxX=398,minZ=676,maxZ=722,
    revision=1,wave=true,take=2,formation='AttackFormation'}
  -- v178: two of the four held squads already went ahead to the experimental.
  snap.experimentalWave={reason='squads_forming',held=4,take=5,kind='air',mixed=true,squads=4,forwarded=2,
    forming={{id=2,ready=8,total=20}}}
  snap.experimentalSuggest={pick=7,spare={3,4,5},list={
    {id=7,kind='land',fits=true,squads={1,2},distance={10,20}},
    {id=8,kind='air',fits=false,squads={},distance={40,50}}}}
  -- v178: a group row with two squads standing at the rally for the wave.
  Update({army=1,groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',status='running',
    factories={},assistants=0,squads=1,waveSquads=2}},snapshot=snap})
"""


class EveryPageIsCleanWhenEmpty(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(NEWEST)

    def test_every_page_tab_is_clean(self):
        for tab in TABS:
            render.click(self.ui, tab)
            rows = render.visible(self.ui)
            self.assertGreater(len(rows), 5, 'the page is drawn: %s' % tab)
            self.assertEqual([], render.overlaps(rows), 'overlaps on the page %s' % tab)

    def test_every_trajectory_sub_tab_is_clean(self):
        render.click(self.ui, 'trajectory')
        for sub in SUBTABS:
            render.click(self.ui, 'trajectory_sub_' + sub)
            rows = render.visible(self.ui)
            self.assertGreater(len(rows), 5, 'the sub-tab is drawn: %s' % sub)
            self.assertEqual([], render.overlaps(rows), 'overlaps on the sub-tab %s' % sub)


class EveryPageIsCleanWhenFilled(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(SNAPSHOT)

    def test_every_page_tab_renders_the_data_without_overlaps(self):
        for tab in TABS:
            render.click(self.ui, tab)
            rows = render.visible(self.ui)
            self.assertGreater(len(rows), 5, 'the page is drawn: %s' % tab)
            self.assertEqual([], render.overlaps(rows), 'overlaps on the page %s' % tab)

    def test_every_trajectory_sub_tab_renders_the_data_without_overlaps(self):
        render.click(self.ui, 'trajectory')
        for sub in SUBTABS:
            render.click(self.ui, 'trajectory_sub_' + sub)
            rows = render.visible(self.ui)
            self.assertGreater(len(rows), 5, 'the sub-tab is drawn: %s' % sub)
            self.assertEqual([], render.overlaps(rows), 'overlaps on the sub-tab %s' % sub)

    def test_the_partner_row_is_named_and_yellow(self):
        render.click(self.ui, 'trajectory')
        render.click(self.ui, 'trajectory_row_1')
        state = self.ui.runlua("""
          -- The row title is the first text control whose parent is the row button.
          local function title(name)
            local button=nil
            for _,c in ipairs(controls) do if c.psgName==name then button=c end end
            local best=nil
            for _,c in ipairs(controls) do
              if c.parent==button and c.text~=nil and (best==nil or c.Top()<best.Top()) then best=c end
            end
            return best or {}
          end
          local one,two=title('trajectory_row_1'),title('trajectory_row_2')
          return tostring(one.text)..'|'..tostring(one.color)..'|'..tostring(two.text)..'|'..tostring(two.color)""")
        text = '|'.join(state.values()) if isinstance(state, dict) else str(state)
        first, first_color, second, second_color = text.split('|')
        self.assertIn('<->', second, 'the joined row names its partner')
        self.assertNotIn('<->', first, 'the selected row is not the partner')
        self.assertEqual('ffffe066', second_color)
        self.assertNotEqual('ffffe066', first_color)


class TheListAfterTheOwnersSequence(unittest.TestCase):
    """game_28342505: #1 deleted, four created -- the sim now lists #2..#5 and the page draws them."""

    AFTER_DELETION = """
      local snap={}
      snap.id=1; snap.entityId=10; snap.revision=9; snap.state='running'
      snap.production={enabled=true}
      snap.plans={}; snap.items={}; snap.route={}; snap.catalogue={}
      snap.trajectoryOn=false; snap.trajectoryRevision=9
      snap.trajectories={
        {id=2,revision=1,mode='precise',points={},filter={air=true,sea=true,land=true},groups={}},
        {id=3,revision=1,mode='precise',points={},filter={air=true,sea=true,land=true},groups={}},
        {id=4,revision=1,mode='precise',points={},filter={air=true,sea=true,land=true},groups={}},
        {id=5,revision=1,mode='precise',points={},filter={air=true,sea=true,land=true},groups={}}}
      snap.experimentals={}; snap.experimentalMerges={}; snap.sacu={joined=0,walking=0}
      Update({army=1,groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',status='running',
        factories={},assistants=0,squads=0}},snapshot=snap})
    """

    # The page state `S` is an upvalue of the UI closures (test_v172_panel reaches
    # it the same way).
    FIND_STATE = """
      local function findState(fn)
        for i=1,30 do
          local name,value=debug.getupvalue(fn,i)
          if not name then return nil end
          if name=='S' and type(value)=='table' and value.snapshot~=nil then return value end
          if name=='fn' and type(value)=='function' then
            local found=findState(value)
            if found then return found end
          end
        end
        return nil
      end
      psgState=findState(Update)
      assert(psgState,'PSG UI state must be reachable in the mock')
    """

    def setUp(self):
        self.ui = render.boot(NEWEST)
        render.click(self.ui, 'trajectory')
        self.ui.runlua(self.AFTER_DELETION.replace('snap.trajectories={', 'snap.trajectories={{id=1,revision=1,mode=\'precise\',points={},filter={air=true,sea=true,land=true},groups={}},', 1)
                       .replace('snap.revision=9', 'snap.revision=8'))
        self.ui.runlua(self.FIND_STATE)
        # Create was pressed with one trajectory on the list; the next snapshot
        # is the owner's: the first one gone, four new ones.
        self.ui.runlua('psgState.trajectorySelectNew=1')
        self.ui.runlua(self.AFTER_DELETION)

    def titles(self):
        text = self.ui.runlua("""
          local out={}
          for index=1,4 do
            local button=nil
            for _,c in ipairs(controls) do if c.psgName=='trajectory_row_'..index then button=c end end
            local best=nil
            for _,c in ipairs(controls) do
              if c.parent==button and c.text~=nil and (best==nil or c.Top()<best.Top()) then best=c end
            end
            out[index]=best and tostring(best.text) or '-'
          end
          return table.concat(out,'|')""")
        return ('|'.join(text.values()) if isinstance(text, dict) else str(text)).split('|')

    def test_the_four_new_trajectories_are_drawn_and_the_newest_is_selected(self):
        self.assertEqual(self.titles(), ['Траектория #2', 'Траектория #3', 'Траектория #4', 'Траектория #5'])
        self.assertEqual(self.ui.runlua('return psgState.trajectoryIndex'), 4, 'the newest one is selected')
        self.assertIsNone(self.ui.runlua('return psgState.trajectorySelectNew'))
        rows = render.visible(self.ui)
        self.assertGreater(len(rows), 5)
        self.assertEqual([], render.overlaps(rows))
        for sub in SUBTABS:
            render.click(self.ui, 'trajectory_sub_' + sub)
            self.assertEqual([], render.overlaps(render.visible(self.ui)), sub)


class TheTrajectoryRowsHaveAHoverAndStillAnswer(unittest.TestCase):
    """v181: `Help` wraps the row's HandleEvent; the click and the wheel run through it."""

    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(SNAPSHOT)
        render.click(self.ui, 'trajectory')
        self.ui.runlua(TheListAfterTheOwnersSequence.FIND_STATE)

    def row(self, index):
        return "(function() for _,c in ipairs(controls) do if c.psgName=='trajectory_row_%d' then return c end end end)()" % index

    def test_every_row_names_its_trajectory_on_hover(self):
        for index, expected in ((1, 'Траектория #1'), (2, 'Траектория #2')):
            got = self.ui.runlua("""
              local row=%s
              tooltip=nil
              row:HandleEvent({Type='MouseEnter'})
              local shown=tooltip and tooltip.data or {}
              local text=tostring(shown.text)..'|'..tostring(shown.body)
              row:HandleEvent({Type='MouseExit'})
              return text..'|'..tostring(tooltip)""" % self.row(index))
            text = '|'.join(got.values()) if isinstance(got, dict) else str(got)
            title, body, after = text.split('|')
            self.assertEqual(title, expected)
            self.assertIn('Клик: выбрать траекторию', body)
            self.assertNotIn('tip_', body, 'the body is a text, not a key')
            self.assertEqual(after, 'false', 'MouseExit closes the tooltip')

    def test_an_empty_row_says_only_trajectory(self):
        got = self.ui.runlua("""
          local row=%s
          tooltip=nil; row:HandleEvent({Type='MouseEnter'})
          return tostring(tooltip and tooltip.data and tooltip.data.text)""" % self.row(4))
        self.assertEqual(str(got), 'Траектория')

    def test_the_click_still_selects_the_row(self):
        self.assertEqual(self.ui.runlua('return psgState.trajectoryIndex'), 1)
        self.ui.runlua("""
          local row=%s
          row:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})
          row:HandleEvent({Type='ButtonRelease',Modifiers={Left=true}})""" % self.row(2))
        self.assertEqual(self.ui.runlua('return psgState.trajectoryIndex'), 2)

    def test_the_wheel_still_scrolls_the_list(self):
        self.ui.runlua(TheListAfterTheOwnersSequence.AFTER_DELETION.replace(
            "{id=5,revision=1,mode='precise',points={},filter={air=true,sea=true,land=true},groups={}}}",
            "{id=5,revision=1,mode='precise',points={},filter={air=true,sea=true,land=true},groups={}},"
            "{id=6,revision=1,mode='precise',points={},filter={air=true,sea=true,land=true},groups={}}}"))
        # The render keeps the selected row in view: the middle one is visible
        # at both scroll positions of five rows in a window of four.
        self.ui.runlua('psgState.trajectoryIndex=3; psgState.Render()')
        self.assertEqual(self.ui.runlua('return psgState.trajectoryOffset or 0'), 0)
        self.ui.runlua("local row=%s; row:HandleEvent({Type='WheelRotation',WheelRotation=-1})" % self.row(1))
        self.assertEqual(self.ui.runlua('return psgState.trajectoryOffset or 0'), 1, 'the wheel did not reach the row')
        self.ui.runlua("local row=%s; row:HandleEvent({Type='WheelRotation',WheelRotation=1})" % self.row(2))
        self.assertEqual(self.ui.runlua('return psgState.trajectoryOffset or 0'), 0)
        self.assertEqual(self.ui.runlua('return psgState.trajectoryIndex'), 3, 'the wheel is not a click')
        self.assertEqual([], render.overlaps(render.visible(self.ui)))

if __name__ == '__main__':
    unittest.main()
