"""v184: the factory column to the left of the panel (owner's sketch 04).

`TODO.md` «Группы заводов в траектории» (v174, owner's screenshot 04,
`docs/evidence/version-174-owner-ui-feedback.md` §E): the «Группы» list on
«Траектория» printed only «Группа N» and the player could not see which
factories a group is.  The owner's sketch: the panel grown by one column on the
LEFT -- the group number on top, a small icon per factory of that group below,
a click on an icon selects that factory (the way a «Фабрики» row on «Сбор»
does).

What is checked here, on the Maui stubs of `test_playtest_integration` booted
from the v184 overlay:

1. the column stands beside the panel on EVERY tab, hides with the panel, and
   a sync that arrives while the panel is closed leaves it hidden;
2. the number on top is the group's own number; the cells follow the group in
   order of factory number; an empty group or no group shows a dash and no cell;
3. a click on a cell selects that factory and sends nothing to the sim; a dead
   or foreign factory answers with the «группа недоступна» notice and no
   selection; an empty cell is not clickable;
4. on «Траектория» → «Группы» the column follows the row the player clicked in
   the list of assigned groups, the row stays lit across refills, the row names
   the group's main factory and its factory count, and a click on the number
   opens that group in the panel (one `group_open`, nothing else);
5. more than six factories: the first six, the «1–6 / 8» caption, the wheel
   pages, the caption hides when six or fewer;
6. every control of the column has a hover text (title and body, no raw key);
7. the geometry: the column never crosses the panel, and neither the column nor
   the panel leaves the screen on either side of the button;
8. the v182 render module re-run on the v184 overlay: every page and every
   sub-tab is clean with the column beside it.

These remain mock checks: the column has not yet been seen in a FAF game.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_v170_render as render  # noqa: E402
import test_v182_render as previous  # noqa: E402

NEWEST = ROOT / 'experiments/rally-184/PlatoonSquadGenerator'

TABS = ('groups', 'overview', 'squads', 'trajectory', 'experimental')

# The v182 filled snapshot with factories in the groups: group 1 is the open
# one (main T1 land, a T2 helper, a T3 helper whose Assist is gone), group 2 is
# a lone air factory; trajectory #1 holds both groups.
GROUPS = ("groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',rootTier='T1',status='running',"
          "factories={{entityId=10,blueprintId='ueb0101',kind='land',role='root',connected=true,tier='T1'},"
          "{entityId=11,blueprintId='ueb0201',kind='land',role='assistant',connected=true,tier='T2'},"
          "{entityId=12,blueprintId='ueb0301',kind='land',role='assistant',connected=false,tier='T3'}},"
          "assistants=2,squads=1,waveSquads=2},"
          "{id=2,rootEntityId=20,rootBlueprintId='uab0102',rootTier='T1',status='running',"
          "factories={{entityId=20,blueprintId='uab0102',kind='air',role='root',connected=true,tier='T1'}},"
          "assistants=0,squads=0}}")
SNAPSHOT = (previous.SNAPSHOT
            .replace("groups={{id=1,rootEntityId=10,rootBlueprintId='uel0001',status='running',\n"
                     "    factories={},assistants=0,squads=1,waveSquads=2}}", GROUPS)
            .replace("groups={1}}", "groups={1,2}}"))
assert GROUPS in SNAPSHOT and 'groups={1,2}' in SNAPSHOT

EIGHT = SNAPSHOT.replace(
    "{entityId=12,blueprintId='ueb0301',kind='land',role='assistant',connected=false,tier='T3'}}",
    "{entityId=12,blueprintId='ueb0301',kind='land',role='assistant',connected=false,tier='T3'},"
    "{entityId=13,blueprintId='ueb0101',kind='land',role='assistant',connected=true,tier='T1'},"
    "{entityId=14,blueprintId='ueb0101',kind='land',role='assistant',connected=true,tier='T1'},"
    "{entityId=15,blueprintId='ueb0101',kind='land',role='assistant',connected=true,tier='T1'},"
    "{entityId=16,blueprintId='ueb0101',kind='land',role='assistant',connected=true,tier='T1'},"
    "{entityId=17,blueprintId='ueb0101',kind='land',role='assistant',connected=true,tier='T1'}}")
assert EIGHT != SNAPSHOT

# Live, owned units for every factory id; SelectUnits records the pick.
UNITS = """
  function GetUnitById(id) return {GetEntityId=function() return id end,IsDead=function() return false end,GetArmy=function() return 1 end} end
  function SelectUnits(units) picked=units[1]:GetEntityId() end
  picked=nil
  -- The notice is written through S.notice:SetText (three wrapped lines);
  -- record every text it is given, as test_v176_audit does.
  notices={}
  local setText=psgState.notice.SetText
  psgState.notice.SetText=function(self,text) table.insert(notices,text); return setText(self,text) end
  -- The stub ItemList has no selection; give it the native method the panel
  -- calls so the lit row can be read (the panel keeps this check dynamic).
  function psgState.trajectoryGroupList:SetSelection(row) self.selectedRow=row end
"""

FIND_STATE = previous.TheListAfterTheOwnersSequence.FIND_STATE

CONTROL = "(function() for _,c in ipairs(controls) do if c.psgName=='%s' then return c end end end)()"


def strip_rows(ui):
    return [row for row in render.visible(ui) if row[0].startswith('factory_strip')]


def names(ui):
    return [row[0] for row in strip_rows(ui)]


def text(value):
    return '|'.join(value.values()) if isinstance(value, dict) else str(value)


class ColumnFixture(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(SNAPSHOT)
        self.ui.runlua(FIND_STATE)
        self.ui.runlua(UNITS)

    def header(self):
        return text(self.ui.runlua("return tostring(psgState.stripHeader.number.text)"))

    def click(self, name):
        self.ui.runlua("local c=%s; if c then c:OnClick() end" % (CONTROL % name))

    def sent(self):
        return int(self.ui.runlua("return table.getn(sent)"))

    def hover(self, name):
        got = self.ui.runlua("""
          local c=%s
          tooltip=nil; c:HandleEvent({Type='MouseEnter'})
          local shown=tooltip and tooltip.data or {}
          local out=tostring(shown.text)..'@@'..tostring(shown.body)
          c:HandleEvent({Type='MouseExit'})
          return out""" % (CONTROL % name))
        return text(got).split('@@')

    def last_notice(self):
        return text(self.ui.runlua("return tostring(notices[table.getn(notices)])"))


class TheColumnStandsOnEveryTab(ColumnFixture):
    def test_the_column_is_drawn_beside_the_panel_on_every_tab(self):
        for tab in TABS:
            render.click(self.ui, tab)
            self.assertEqual(names(self.ui),
                             ['factory_strip_group', 'factory_strip_1', 'factory_strip_2', 'factory_strip_3'],
                             'the column on the tab %s' % tab)
            self.assertEqual([], render.overlaps(render.visible(self.ui)), 'overlaps on the tab %s' % tab)
            left, right, panel_left, top, panel_top = (int(v) for v in text(self.ui.runlua(
                "return psgState.factoryStrip.Left()..'|'..psgState.factoryStrip.Right()..'|'"
                "..psgState.panel.Left()..'|'..psgState.factoryStrip.Top()..'|'..psgState.panel.Top()")).split('|'))
            self.assertLess(right, panel_left, 'the column is left of the panel on %s' % tab)
            self.assertLess(left, right)
            self.assertEqual(top, panel_top, 'the column starts with the panel on %s' % tab)

    def test_the_column_hides_with_the_panel_and_a_sync_while_closed_keeps_it_hidden(self):
        self.click('auto_panel')
        self.assertEqual(self.ui.runlua("return psgState.panel:IsHidden()"), True)
        self.assertEqual(names(self.ui), [])
        self.ui.runlua(SNAPSHOT)
        self.assertEqual(names(self.ui), [], 'a sync while closed leaves the column hidden')
        self.click('auto_panel')
        self.assertEqual(names(self.ui),
                         ['factory_strip_group', 'factory_strip_1', 'factory_strip_2', 'factory_strip_3'])


class TheNumberAndTheCells(ColumnFixture):
    def test_the_number_is_the_open_group_and_the_cells_are_its_factories_in_order(self):
        self.assertEqual(self.header(), '1')
        got = self.ui.runlua("""
          local out={}
          for i,cell in ipairs(psgState.stripCells) do
            out[i]=tostring(cell.factory and cell.factory.entityId)..':'..tostring(cell.button.color)..':'..tostring(cell.button.hidden)
          end
          return table.concat(out,' ')""")
        # The main factory, a helper, a helper with a lost link (the yellow
        # FUTURE_FRAME of the panel), then three empty cells in the row colour.
        self.assertEqual(text(got),
                         '10:ff469eae:false 11:ff273342:false 12:%s:false '
                         'nil:ff182632:true nil:ff182632:true nil:ff182632:true' % self.lost_frame())

    def lost_frame(self):
        source = (NEWEST / 'lua/ui.lua').read_text(encoding='utf-8')
        line = [l for l in source.splitlines() if l.startswith('local FUTURE_FRAME,FUTURE_FRAME_IN,FUTURE_ICON=')][0]
        return line.split('=', 1)[1].split(',')[0].strip().strip("'")

    def test_the_cell_icons_are_the_factory_blueprints(self):
        got = self.ui.runlua("""
          local out={}
          for i,cell in ipairs(psgState.stripCells) do out[i]=tostring(cell.image.texture) end
          return table.concat(out,' ')""")
        textures = text(got).split(' ')
        self.assertEqual(len(textures), 6)
        self.assertNotIn(textures[0], ('nil', ''))
        self.assertNotIn(textures[1], ('nil', ''))

    def test_no_group_shows_a_dash_and_no_cell(self):
        self.ui.runlua("""
          Update({army=1,groups={},snapshot={id=1,entityId=10,revision=4,state='running',plans={},items={},
            route={},catalogue={},trajectories={},experimentals={},experimentalMerges={},sacu={joined=0,walking=0}}})""")
        self.assertEqual(self.header(), '–')
        self.assertEqual(names(self.ui), ['factory_strip_group'])
        self.click('factory_strip_group')
        self.assertEqual(self.sent(), 0, 'nothing to open')
        self.assertEqual(self.last_notice(), 'Сначала включите автоотряды на фабрике.')


class TheClickSelectsTheFactory(ColumnFixture):
    def test_a_click_on_a_cell_selects_that_factory_and_sends_nothing(self):
        self.click('factory_strip_2')
        self.assertEqual(self.ui.runlua("return picked"), 11)
        self.assertEqual(self.sent(), 0)
        self.click('factory_strip_1')
        self.assertEqual(self.ui.runlua("return picked"), 10)
        self.click('factory_strip_3')
        self.assertEqual(self.ui.runlua("return picked"), 12, 'a helper with a lost link is still selectable')
        self.assertEqual(self.sent(), 0)

    def test_a_dead_or_foreign_factory_is_not_selected(self):
        self.ui.runlua("""
          function SelectUnits() error('must not select') end
          function GetUnitById(id) return {IsDead=function() return true end} end""")
        self.click('factory_strip_1')
        self.assertEqual(self.last_notice(), 'Группа недоступна. Обновите список.')
        self.ui.runlua("""
          notices={}
          function GetUnitById(id) return {IsDead=function() return false end,GetArmy=function() return 2 end} end""")
        self.click('factory_strip_1')
        self.assertEqual(self.last_notice(), 'Группа недоступна. Обновите список.')
        self.assertEqual(self.sent(), 0)

    def test_an_empty_cell_is_not_clickable(self):
        got = self.ui.runlua("local c=%s; return tostring(c.hidden)..'|'..tostring(c.noHit)" % (CONTROL % 'factory_strip_4'))
        self.assertEqual(text(got), 'true|true')
        self.click('factory_strip_4')
        self.assertIsNone(self.ui.runlua("return picked"))

    def test_the_click_runs_through_the_hover_wrapper(self):
        self.ui.runlua("""
          local c=%s
          c:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})
          c:HandleEvent({Type='ButtonRelease',Modifiers={Left=true}})""" % (CONTROL % 'factory_strip_2'))
        self.assertEqual(self.ui.runlua("return picked"), 11)


class TheTrajectoryGroupsListDrivesTheColumn(ColumnFixture):
    def setUp(self):
        super().setUp()
        render.click(self.ui, 'trajectory')
        render.click(self.ui, 'trajectory_sub_groups')

    def rows(self):
        return text(self.ui.runlua("return psgState.trajectoryGroupList.psgSignature")).split('\n')

    def selection(self):
        return self.ui.runlua("return psgState.trajectoryGroupList.selectedRow")

    def test_the_rows_name_the_main_factory_and_the_count(self):
        self.assertEqual(self.rows(), ['Группа 1 · T1 #10 · заводов: 3', 'Группа 2 · T1 #20 · заводов: 1'])

    def test_the_column_follows_the_open_group_until_a_row_is_clicked(self):
        self.assertEqual(self.header(), '1')
        self.assertEqual(len(names(self.ui)), 4)
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.header(), '2')
        self.assertEqual(names(self.ui), ['factory_strip_group', 'factory_strip_1'])
        self.click('factory_strip_1')
        self.assertEqual(self.ui.runlua("return picked"), 20, 'the cell is the factory of the clicked row')
        self.assertEqual(self.sent(), 0)

    def test_the_chosen_row_stays_lit_across_a_refill(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.selection(), 1)
        self.ui.runlua(SNAPSHOT.replace('snap.revision=3', 'snap.revision=4'))
        self.assertEqual(self.selection(), 1, 'the pick survives a sync')
        self.assertEqual(self.header(), '2')

    def test_the_pick_belongs_to_its_trajectory(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        render.click(self.ui, 'trajectory_sub_points')
        render.click(self.ui, 'trajectory_row_2')
        render.click(self.ui, 'trajectory_sub_groups')
        # Trajectory #2 has no groups: the column falls back to the open group.
        self.assertEqual(self.rows(), ['Ни одна группа не назначена.'])
        self.assertEqual(self.header(), '1')
        render.click(self.ui, 'trajectory_sub_points')
        render.click(self.ui, 'trajectory_row_1')
        render.click(self.ui, 'trajectory_sub_groups')
        self.assertEqual(self.header(), '2', 'back on #1 the pick is remembered')

    def test_the_column_is_the_open_group_again_on_another_tab(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.header(), '2')
        render.click(self.ui, 'groups')
        self.assertEqual(self.header(), '1')
        render.click(self.ui, 'trajectory')
        render.click(self.ui, 'trajectory_sub_points')
        self.assertEqual(self.header(), '1', 'only the Groups sub-tab follows the list')
        render.click(self.ui, 'trajectory_sub_groups')
        self.assertEqual(self.header(), '2')

    def test_a_click_on_the_number_opens_that_group(self):
        self.click('factory_strip_group')
        self.assertEqual(self.sent(), 0, 'the open group needs no opening')
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.click('factory_strip_group')
        self.assertEqual(self.sent(), 1)
        got = self.ui.runlua("local s=sent[1]; return tostring(s.Func)..'|'..tostring(s.Args.action)..'|'..tostring(s.Args.groupId or s.Args.id)")
        self.assertEqual(text(got).split('|')[:2], ['SquadAssemblyPlaytest', 'group_open'])
        self.assertEqual(text(got).split('|')[2], '2')


class MoreThanSixFactories(ColumnFixture):
    def setUp(self):
        super().setUp()
        self.ui.runlua(EIGHT)

    def caption(self):
        return text(self.ui.runlua("return tostring(psgState.stripPage.text)..'|'..tostring(psgState.stripPage.hidden)"))

    def test_the_first_six_and_the_caption(self):
        self.assertEqual(names(self.ui), ['factory_strip_group'] + ['factory_strip_%d' % i for i in range(1, 7)])
        self.assertEqual(self.caption(), '1–6 / 8|false')
        self.click('factory_strip_6')
        self.assertEqual(self.ui.runlua("return picked"), 15)

    def test_the_wheel_pages_and_the_cells_follow(self):
        self.ui.runlua("local c=%s; c:HandleEvent({Type='WheelRotation',WheelRotation=-1})" % (CONTROL % 'factory_strip_1'))
        self.assertEqual(self.caption(), '2–7 / 8|false')
        self.ui.runlua("local c=%s; c:HandleEvent({Type='WheelRotation',WheelRotation=-1})" % (CONTROL % 'factory_strip_1'))
        self.assertEqual(self.caption(), '3–8 / 8|false')
        self.ui.runlua("local c=%s; c:HandleEvent({Type='WheelRotation',WheelRotation=-1})" % (CONTROL % 'factory_strip_1'))
        self.assertEqual(self.caption(), '3–8 / 8|false', 'the last window ends on the last factory')
        self.assertEqual(names(self.ui), ['factory_strip_group'] + ['factory_strip_%d' % i for i in range(1, 7)],
                         'no half-empty window')
        self.click('factory_strip_1')
        self.assertEqual(self.ui.runlua("return picked"), 12)
        self.ui.runlua("local c=%s; c:HandleEvent({Type='WheelRotation',WheelRotation=1})" % (CONTROL % 'factory_strip_1'))
        self.assertEqual(self.caption(), '2–7 / 8|false')

    def test_the_offset_resets_with_the_group_and_the_caption_hides_at_six_or_fewer(self):
        self.ui.runlua("local c=%s; c:HandleEvent({Type='WheelRotation',WheelRotation=-1})" % (CONTROL % 'factory_strip_1'))
        self.assertEqual(self.ui.runlua("return psgState.stripOffset"), 1)
        render.click(self.ui, 'trajectory')
        render.click(self.ui, 'trajectory_sub_groups')
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.header(), '2')
        self.assertEqual(self.ui.runlua("return psgState.stripOffset"), 0)
        self.assertEqual(self.caption(), '|true')
        self.assertEqual(names(self.ui), ['factory_strip_group', 'factory_strip_1'])


class EveryControlOfTheColumnHasAHover(ColumnFixture):
    def test_the_number_names_the_group(self):
        title, body = self.hover('factory_strip_group')
        self.assertEqual(title, 'Группа 1')
        self.assertIn('Номер группы', body)
        self.assertNotIn('tip_', body)

    def test_a_cell_names_its_factory(self):
        title, body = self.hover('factory_strip_3')
        self.assertIn('#12', title)
        self.assertIn('ueb0301', title)
        self.assertIn('T3', title)
        self.assertIn('[помощник]', title)
        self.assertIn('связь нарушена', title)
        self.assertIn('Клик выделяет завод', body)
        title, _ = self.hover('factory_strip_1')
        self.assertIn('[основная]', title)
        self.assertNotIn('связь нарушена', title)

    def test_an_empty_cell_and_the_dash_still_have_a_title(self):
        title, body = self.hover('factory_strip_5')
        self.assertEqual(title, 'Заводы группы')
        self.assertNotIn('tip_', body)
        self.ui.runlua("Update({army=1,groups={},snapshot={id=1,entityId=10,revision=4,state='running',plans={},items={},"
                       "route={},catalogue={},trajectories={},experimentals={},experimentalMerges={},sacu={joined=0,walking=0}}})")
        title, _ = self.hover('factory_strip_group')
        self.assertEqual(title, 'Группа')


class TheGeometryOnBothSidesOfTheButton(unittest.TestCase):
    """The panel opens on the far side of the button; the column must fit there too."""

    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(SNAPSHOT)
        self.ui.runlua(FIND_STATE)

    def edges(self):
        return [int(v) for v in text(self.ui.runlua(
            "return psgState.factoryStrip.Left()..'|'..psgState.factoryStrip.Right()..'|'"
            "..psgState.panel.Left()..'|'..psgState.panel.Right()..'|'..frame.Left()..'|'..frame.Right()")).split('|')]

    def test_the_default_place_keeps_the_column_inside_the_screen(self):
        strip_left, strip_right, panel_left, panel_right, screen_left, screen_right = self.edges()
        self.assertGreaterEqual(strip_left, screen_left)
        self.assertLess(strip_right, panel_left)
        self.assertLessEqual(panel_right, screen_right)

    def test_the_column_fits_when_the_button_stands_at_the_left_edge(self):
        # The button dragged to the left edge: the panel opens to its right and
        # the column lies between the button and the panel.
        self.ui.runlua("""
          local b=(function() for _,c in ipairs(controls) do if c.psgName=='auto_panel' then return c end end end)()
          b.Left:Set(frame.Left()); psgState.Render()""")
        strip_left, strip_right, panel_left, panel_right, screen_left, screen_right = self.edges()
        button_right = int(self.ui.runlua("for _,c in ipairs(controls) do if c.psgName=='auto_panel' then return c.Right() end end"))
        self.assertGreaterEqual(strip_left, button_right)
        self.assertLess(strip_right, panel_left)
        self.assertLessEqual(panel_right, screen_right)

    def test_the_column_never_crosses_the_left_edge_of_the_screen(self):
        # A button just right of the middle: the panel opens to its left and
        # the column is clamped to the screen edge, the panel moving with it.
        self.ui.runlua("""
          local b=(function() for _,c in ipairs(controls) do if c.psgName=='auto_panel' then return c end end end)()
          b.Left:Set(frame.Left()+frame.Width()*0.5+10); psgState.Render()""")
        strip_left, strip_right, panel_left, panel_right, screen_left, screen_right = self.edges()
        self.assertGreaterEqual(strip_left, screen_left)
        self.assertLess(strip_right, panel_left)


class OnV184(unittest.TestSuite):
    """The v182 render cases, booted from the v184 overlay."""

    def run(self, result, debug=False):
        with patch.object(previous, 'NEWEST', NEWEST):
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v184_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())


def load_tests(loader, tests, pattern):
    inner = unittest.TestSuite([loader.loadTestsFromModule(previous)])
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    own = unittest.TestSuite()
    for case in (TheColumnStandsOnEveryTab, TheNumberAndTheCells, TheClickSelectsTheFactory,
                 TheTrajectoryGroupsListDrivesTheColumn, MoreThanSixFactories,
                 EveryControlOfTheColumnHasAHover, TheGeometryOnBothSidesOfTheButton):
        own.addTests(loader.loadTestsFromTestCase(case))
    return unittest.TestSuite([own, OnV184([inner])])


if __name__ == '__main__':
    unittest.main()
