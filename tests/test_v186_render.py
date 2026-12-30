"""v186: the trajectory column to the right of the panel, and nothing of ours
during a cinematic (owner, 2026-12-30).

The owner's two decisions after v185:

* a second column, to the RIGHT of the panel, about the trajectory selected in
  the list of the «Траектория» tab: its short code on top -- «A-1», the first
  letter of its Latin name and its number -- its name under the code, and the
  main factories of its groups below, in the order of assignment; on every tab,
  like the factory column on the left; a viewer only -- a cell selects that
  factory on the map, the code selects all of them -- a group is still put on a
  trajectory on «Траектория» → «Назначены»;
* the button and the whole panel are gameplay controls: while the game hides
  its own interface (a cinematic at the start or in the middle of a mission,
  the opening of a match, the hide-interface hotkey) nothing of ours is on the
  screen or under the mouse -- the button, the panel with both columns, the
  marks on the map, the counters over the factories -- and every armed mode
  ends; when the interface returns the button comes back, and the panel only if
  the player had it open.

What is checked here, on the Maui stubs of `test_playtest_integration` booted
from the v186 overlay:

1. the column: the code and the name, the cells in the trajectory's order with
   the main factory of each group, the click that selects one factory and the
   click on the code that selects them all, a vanished group without a cell,
   the dash without a trajectory, the frame of a group whose factory is lost,
   paging past six groups, the English panel, and that no click of the column
   sends a command;
2. the geometry: the panel keeps room for both columns on either side of the
   button, both stay inside the screen, no two visible controls overlap on any
   tab;
3. the cinematic: `SetGameplayVisible(false)` leaves nothing visible and nothing
   clickable, a sync while hidden changes nothing on the screen, the marks and
   the counters go and come back, an armed point mode ends and the map events
   pass to the game, the panel returns only if it was open, the calls are
   idempotent;
4. the hook: `hook/lua/ui/game/gamemain.lua` follows the game's `HideGameUI` --
   'on', 'off', the toggle without a state, 'on' while already hidden -- and
   does nothing before the panel exists or in a replay;
5. the v185, v184 and v182 render modules re-run on the v186 overlay with the
   same ``REPLACED`` list as v185 (nothing new is replaced).

These remain mock checks: the column and the cinematic behaviour have not yet
been seen in a FAF game.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_v170_render as render  # noqa: E402
import test_v184_render as v184  # noqa: E402
import test_v185_render as previous  # noqa: E402

NEWEST = ROOT / 'experiments/rally-186/PlatoonSquadGenerator'

SNAPSHOT = previous.SNAPSHOT
UNITS = previous.UNITS
FIND_STATE = previous.FIND_STATE
CONTROL = previous.CONTROL
text = previous.text
VANISHED = previous.VANISHED
NO_TRAJECTORY = previous.NO_TRAJECTORY
BROWN_ONLY = previous.BROWN_ONLY

# Eight groups on trajectory #1, each with its own main factory (ids 10, 20, … 80).
EIGHT_GROUPS = ','.join(
    "{id=%d,rootEntityId=%d,rootBlueprintId='uel0001',rootTier='T1',status='running',"
    "factories={{entityId=%d,blueprintId='ueb0101',kind='land',role='root',connected=true,tier='T1'}},"
    "assistants=0,squads=0}" % (i, i * 10, i * 10) for i in range(1, 9))
EIGHT_ON_ONE = (SNAPSHOT[:SNAPSHOT.index('Update({army=1,groups={')]
                + 'Update({army=1,groups={' + EIGHT_GROUPS + '},snapshot=snap})\n')
EIGHT_ON_ONE = EIGHT_ON_ONE.replace('groups={1,2}}', 'groups={1,2,3,4,5,6,7,8}}')
assert 'groups={1,2,3,4,5,6,7,8}' in EIGHT_ON_ONE and 'rootEntityId=80' in EIGHT_ON_ONE
# Trajectory #1 lists the groups the other way round.
REVERSED = SNAPSHOT.replace('groups={1,2}}', 'groups={2,1}}')
assert REVERSED != SNAPSHOT
# Group 1 lost its main factory and waits for a new one.
LOST_ROOT = SNAPSHOT.replace("{id=1,rootEntityId=10,rootBlueprintId='uel0001',rootTier='T1',status='running',",
                             "{id=1,rootEntityId=10,rootBlueprintId='uel0001',rootTier='T1',status='running',rootLost=true,")
assert LOST_ROOT != SNAPSHOT

# A route with points and a rally, so that the map has marks to take down.
MAP_SCENE = """
  selected={selectionFactory(10)}
  Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},
    snapshot={id=1,entityId=10,state='running',plans={},items={},catalogue={},
      route={{action='patrol',position={100,0,100}},{action='move',position={200,0,200}}},rally={120,0,120}},
    counters={{id=1,root={50,0,50},height=7,arrived=2,total=8}}})
  function frames(n,step)
    for i=1,n or 1 do
      for _,c in ipairs(controls) do if c.needsFrame and not c.destroyed then c:OnFrame(step or 1/30) end end
    end
  end
  frames(3,.4)
"""

# gamemain as the hook sees it: the flag, the original HideGameUI, CreateUI.
GAMEMAIN = """
  __active_mods={{uid='platoon_squad_generator_186',version=186,name='Platoon Squad Generator',location='/mod'}}
  gameUIHidden=false; gameParent=true
  hookCreated=nil; hideCalls={}
  function CreateUI(isReplay) end
  function HideGameUI(state)
    hideCalls[table.getn(hideCalls)+1]=tostring(state)
    if state=='on' and gameUIHidden then return end
    if gameParent then
      if gameUIHidden or state=='off' then gameUIHidden=false else gameUIHidden=true end
    end
  end
  local previousImport=import
  function import(path)
    if path=='/mod/lua/ui.lua' then
      return {Create=function(mod) hookCreated=mod end,SetGameplayVisible=SetGameplayVisible}
    end
    return previousImport(path)
  end
"""

# Inherited cases whose expectation is replaced on purpose by v186: none.  The
# v185 list still applies one level down (previous.load_tests applies it).
REPLACED = {}


class Fixture(previous.Fixture):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(SNAPSHOT)
        self.ui.runlua(FIND_STATE)
        self.ui.runlua(UNITS)

    def code(self):
        return text(self.ui.runlua("return tostring(psgState.columnHeader.code.text)"))

    def name(self):
        return text(self.ui.runlua("return tostring(psgState.columnHeader.name.text)"))

    def page(self):
        return text(self.ui.runlua("return tostring(psgState.columnPage.text)..'|'..tostring(psgState.columnPage.psgHidden)"))

    def column_rows(self):
        return [row for row in render.visible(self.ui) if row[0].startswith('trajectory_column')]

    def column_names(self):
        return [row[0] for row in self.column_rows()]

    def cell_colour(self, slot):
        return text(self.ui.runlua("return tostring(psgState.columnCells[%d].button.color)" % slot))

    def picked(self):
        return self.ui.runlua("return picked")

    def visible_names(self):
        return [row[0] for row in render.visible(self.ui)]


class TheCodeAndTheName(Fixture):
    def test_the_code_is_the_latin_letter_and_the_number_the_name_under_it(self):
        self.assertEqual(self.code(), 'A-1')
        self.assertEqual(self.name(), 'Альфа')
        title, body = self.hover('trajectory_column_head')
        self.assertEqual(title, 'Траектория Альфа A-1')
        self.assertIn('первая буква её латинского имени и номер', body)
        self.assertIn('Назначены', body, 'the hover says where groups are assigned')

    def test_the_code_follows_the_selected_trajectory_on_every_tab(self):
        self.select_trajectory(2)
        self.assertEqual(self.code(), 'B-2')
        self.assertEqual(self.name(), 'Бета')
        for tab in v184.TABS:
            render.click(self.ui, tab)
            self.assertEqual(self.code(), 'B-2', tab)
            self.assertIn('trajectory_column_head', self.visible_names(), tab)

    def test_the_english_panel_reads_the_same_code(self):
        self.ui.runlua("psgState.language='en'; psgState.Render()")
        self.assertEqual(self.code(), 'A-1')
        self.assertEqual(self.name(), 'Alpha')
        title, body = self.hover('trajectory_column_head')
        self.assertEqual(title, 'Trajectory Alpha A-1')
        self.assertIn('Assigned', body)
        title, _ = self.hover('trajectory_column_1')
        self.assertEqual(title, 'Adams [Alpha] | uel0001 [uel0001] #10 T1')

    def test_the_codes_of_the_later_letters(self):
        got = text(self.ui.runlua("""
          local out={}
          for _,id in ipairs({1,2,4,24,25,26,576,577,nil}) do out[table.getn(out)+1]=psgState.L.TrajectoryCode(id) end
          out[table.getn(out)+1]=psgState.L.TrajectoryCode('x')..'/'..psgState.L.TrajectoryCode(0)..'/'..psgState.L.TrajectoryCode(nil)
          return table.concat(out,'|')"""))
        self.assertEqual(got.split('|'), ['A-1', 'B-2', 'D-4', 'O-24', 'A-25', 'A-26', 'O-576', 'A-577', 'x/0/?'])

    def test_without_a_trajectory_a_dash_and_the_notice(self):
        self.ui.runlua(NO_TRAJECTORY)
        self.assertEqual(self.code(), '–')
        self.assertEqual(self.name(), '')
        self.assertEqual(self.column_names(), ['trajectory_column_head'])
        title, _ = self.hover('trajectory_column_head')
        self.assertEqual(title, 'Траектория')
        self.click('trajectory_column_head')
        self.assertEqual(self.last_notice(), 'Траекторий нет.')
        self.assertIsNone(self.picked())


class TheCellsAreTheMainFactories(Fixture):
    def test_the_cells_follow_the_order_of_the_trajectory(self):
        self.assertEqual(self.column_names(), ['trajectory_column_head', 'trajectory_column_1', 'trajectory_column_2'])
        self.click('trajectory_column_1')
        self.assertEqual(self.picked(), 10)
        self.click('trajectory_column_2')
        self.assertEqual(self.picked(), 20)
        self.ui.runlua(REVERSED)
        self.click('trajectory_column_1')
        self.assertEqual(self.picked(), 20, 'the trajectory lists Браун first now')
        self.click('trajectory_column_2')
        self.assertEqual(self.picked(), 10)

    def test_the_hover_names_the_group_and_its_main_factory(self):
        title, body = self.hover('trajectory_column_1')
        self.assertEqual(title, 'Адамс [Альфа] | uel0001 [uel0001] #10 T1')
        self.assertIn('Главные заводы групп выбранной траектории', body)
        title, _ = self.hover('trajectory_column_2')
        self.assertEqual(title, 'Браун [Альфа] | uab0102 [uab0102] #20 T1')
        # An empty cell still answers with the title of the column (the hover
        # scan of test_v138_text walks hidden controls too).
        title, body = self.hover('trajectory_column_3')
        self.assertEqual(title, 'Главный завод группы')
        self.assertNotEqual(body, '')

    def test_the_code_selects_every_main_factory_at_once(self):
        self.ui.runlua("function SelectUnits(units) pickedAll={} for i,u in ipairs(units) do pickedAll[i]=u:GetEntityId() end end")
        self.click('trajectory_column_head')
        self.assertEqual(text(self.ui.runlua("return table.concat(pickedAll,',')")), '10,20')
        self.ui.runlua("pickedAll=nil")
        self.select_trajectory(2)
        self.click('trajectory_column_head')
        self.assertIsNone(self.ui.runlua("return pickedAll"))
        self.assertEqual(self.last_notice(), 'У траектории Бета нет групп.')

    def test_a_vanished_group_has_no_cell(self):
        self.ui.runlua(VANISHED)
        self.assertEqual(self.column_names(), ['trajectory_column_head', 'trajectory_column_1', 'trajectory_column_2'])
        self.click('trajectory_column_2')
        self.assertEqual(self.picked(), 20)

    def test_a_group_on_another_trajectory_only_shows_there(self):
        self.ui.runlua(BROWN_ONLY)
        self.assertEqual(self.column_names(), ['trajectory_column_head', 'trajectory_column_1'])
        self.click('trajectory_column_1')
        self.assertEqual(self.picked(), 20)

    def test_a_lost_main_factory_is_a_yellow_frame_and_a_dead_one_a_notice(self):
        self.assertEqual(self.cell_colour(1), 'ff469eae')
        self.ui.runlua(LOST_ROOT)
        self.assertEqual(self.cell_colour(1), 'ffb58a1e')
        self.assertEqual(self.cell_colour(2), 'ff469eae')
        self.ui.runlua("""
          function GetUnitById(id)
            return {GetEntityId=function() return id end,IsDead=function() return id==10 end,GetArmy=function() return 1 end}
          end""")
        self.click('trajectory_column_1')
        self.assertIsNone(self.picked())
        self.assertEqual(self.last_notice(), 'Группа недоступна. Обновите список.')

    def test_more_than_six_groups_page_with_the_wheel(self):
        self.ui.runlua(EIGHT_ON_ONE)
        self.assertEqual(len(self.column_names()), 7)
        self.assertEqual(self.page(), '1–6 / 8|false')
        self.ui.runlua("psgState.columnCells[1].button.psgWheel(-1)")
        self.assertEqual(self.page(), '2–7 / 8|false')
        self.click('trajectory_column_1')
        self.assertEqual(self.picked(), 20)
        self.ui.runlua("psgState.columnCells[1].button.psgWheel(-1); psgState.columnCells[1].button.psgWheel(-1)")
        self.assertEqual(self.page(), '3–8 / 8|false', 'the last window ends on the last group')
        self.ui.runlua("psgState.columnCells[1].button.psgWheel(1)")
        self.assertEqual(self.page(), '2–7 / 8|false')
        # The offset belongs to the trajectory: another one starts at the top.
        self.select_trajectory(2)
        self.assertEqual(self.page(), '|true')
        self.select_trajectory(1)
        self.assertEqual(self.page(), '1–6 / 8|false')

    def test_the_column_is_a_viewer_and_sends_nothing(self):
        before = self.sent()
        self.click('trajectory_column_1')
        self.click('trajectory_column_head')
        self.ui.runlua("psgState.columnCells[1].button.psgWheel(-1)")
        self.assertEqual(self.sent(), before)
        # The assign button on «Назначены» is still the place that sends.
        self.open_assigned()
        self.click('trajectory_assign')
        self.assertEqual(self.sent(), before + 1)
        self.assertEqual(self.last_sent()[1], 'trajectory_assign')


class TheGeometryWithTwoColumns(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(SNAPSHOT)
        self.ui.runlua(FIND_STATE)

    def edges(self):
        got = text(self.ui.runlua(
            "return psgState.factoryStrip.Left()..'|'..psgState.factoryStrip.Right()..'|'"
            "..psgState.panel.Left()..'|'..psgState.panel.Right()..'|'"
            "..psgState.trajectoryColumn.Left()..'|'..psgState.trajectoryColumn.Right()..'|'"
            "..frame.Left()..'|'..frame.Right()"))
        return [int(v) for v in got.split('|')]

    def button(self):
        got = text(self.ui.runlua("for _,c in ipairs(controls) do if c.psgName=='auto_panel' then return c.Left()..'|'..c.Right() end end"))
        return [int(v) for v in got.split('|')]

    def move_button(self, expression):
        self.ui.runlua("""
          local b=(function() for _,c in ipairs(controls) do if c.psgName=='auto_panel' then return c end end end)()
          b.Left:Set(%s); psgState.Render()""" % expression)

    def test_the_default_place_holds_both_columns_between_the_edge_and_the_button(self):
        strip_left, strip_right, panel_left, panel_right, column_left, column_right, screen_left, screen_right = self.edges()
        button_left, _ = self.button()
        self.assertGreaterEqual(strip_left, screen_left)
        self.assertLess(strip_right, panel_left)
        self.assertLess(panel_right, column_left)
        self.assertLessEqual(column_right, button_left)
        self.assertLessEqual(column_right, screen_right)
        self.assertGreater(panel_left, 1000, 'test_tabbed_panel_above_world_and_inside_screen still holds')

    def test_the_button_at_the_left_edge_puts_the_column_right_of_the_panel(self):
        self.move_button('frame.Left()')
        strip_left, strip_right, panel_left, panel_right, column_left, column_right, screen_left, screen_right = self.edges()
        _, button_right = self.button()
        self.assertGreaterEqual(strip_left, button_right)
        self.assertLess(strip_right, panel_left)
        self.assertLess(panel_right, column_left)
        self.assertLessEqual(column_right, screen_right)

    def test_the_button_just_right_of_the_middle_keeps_the_column_off_the_button(self):
        self.move_button('frame.Left()+frame.Width()*0.5+10')
        strip_left, strip_right, panel_left, panel_right, column_left, column_right, screen_left, screen_right = self.edges()
        button_left, _ = self.button()
        self.assertGreaterEqual(strip_left, screen_left)
        self.assertLess(strip_right, panel_left)
        self.assertLess(panel_right, column_left)
        self.assertLessEqual(column_right, button_left)

    def test_the_column_never_leaves_the_screen_on_the_right(self):
        # A wide page with the button near the middle: the column is clamped
        # to the right edge of the screen.
        self.move_button('frame.Left()+frame.Width()*0.5-200')
        render.click(self.ui, 'overview')
        self.ui.runlua("psgState.managerWidth=660; psgState.Render()")
        *_, column_right, _, screen_right = self.edges()
        self.assertLessEqual(column_right, screen_right)

    def test_no_two_visible_controls_share_a_place_on_any_tab(self):
        for tab in v184.TABS:
            render.click(self.ui, tab)
            rows = render.visible(self.ui)
            self.assertIn('trajectory_column_head', [row[0] for row in rows], tab)
            self.assertEqual([], render.overlaps(rows), 'overlaps on the page %s' % tab)
        render.click(self.ui, 'trajectory')
        for sub in render.SUBTABS:
            render.click(self.ui, 'trajectory_sub_' + sub)
            rows = render.visible(self.ui)
            self.assertEqual([], render.overlaps(rows), 'overlaps on the sub-tab %s' % sub)


class TheCinematicHidesEverything(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(MAP_SCENE)
        self.ui.runlua(FIND_STATE)

    def visible(self):
        return [row[0] for row in render.visible(self.ui)]

    def map_labels(self):
        got = self.ui.runlua(
            "local out={} for _,c in ipairs(labels) do if not c.destroyed and not c.hidden and c.parent==frame then out[table.getn(out)+1]=tostring(c.text) end end return table.concat(out,',')")
        return sorted(name for name in text(got).split(',') if name)

    def state(self):
        # The stub control starts with hidden=nil: read it as a boolean.
        return text(self.ui.runlua("return tostring(psgState.gameplayHidden)..'|'..tostring(overlay.hidden==true)..'|'..tostring(buttons['Squad Manager'].hidden==true)"))

    def test_hidden_means_nothing_on_the_screen_and_nothing_under_the_mouse(self):
        self.assertIn('auto_panel', self.visible())
        self.ui.runlua("SetGameplayVisible(false)")
        self.assertEqual(self.visible(), [])
        self.assertEqual(self.state(), 'true|true|true')
        # A click where the button was reaches nothing of ours.
        self.ui.runlua("local b=buttons['Squad Manager']; click(b)")
        self.assertEqual(self.visible(), [])
        # Even a queued OnClick does not open the panel.
        self.ui.runlua("buttons['Squad Manager']:OnClick()")
        self.assertEqual(self.state(), 'true|true|true')

    def test_the_marks_and_the_counters_go_and_come_back(self):
        self.assertEqual(self.map_labels(), ['/8', '2', '[M2]', '[P1]', '[С#1]'])
        self.ui.runlua("SetGameplayVisible(false); frames(3,.4)")
        self.assertEqual(self.map_labels(), [])
        self.ui.runlua("SetGameplayVisible(true); frames(3,.4)")
        self.assertEqual(self.map_labels(), ['/8', '2', '[M2]', '[P1]', '[С#1]'])
        log = text(self.ui.runlua(
            "local out={} for _,m in ipairs(messages) do if string.find(m,'marker_state') or string.find(m,'gameplay_') then out[table.getn(out)+1]=m end end return table.concat(out,'\\n')"))
        self.assertEqual([line.split(' ')[1] for line in log.split('\n')],
                         ['marker_state', 'gameplay_hidden', 'marker_state', 'gameplay_shown', 'marker_state'])
        self.assertIn('marker_state mode=none', log)

    def test_a_sync_while_hidden_changes_nothing_on_the_screen(self):
        self.ui.runlua("SetGameplayVisible(false)")
        self.ui.runlua(MAP_SCENE.replace('arrived=2', 'arrived=3'))
        self.assertEqual(self.visible(), [])
        self.assertEqual(self.map_labels(), [])
        self.ui.runlua("SetGameplayVisible(true); frames(3,.4)")
        self.assertIn('auto_panel', self.visible())
        self.assertIn('3', self.map_labels(), 'the counters of the sync received while hidden')
        self.assertNotIn('2', self.map_labels())

    def test_the_panel_returns_only_if_it_was_open(self):
        self.assertEqual(self.state(), 'false|false|false')
        self.ui.runlua("SetGameplayVisible(false); SetGameplayVisible(true)")
        self.assertEqual(self.state(), 'false|false|false', 'open before, open after')
        self.assertIn('trajectory_column_head', self.visible())
        self.assertIn('factory_strip_group', self.visible())
        self.ui.runlua("buttons['Squad Manager']:OnClick()")
        self.assertEqual(self.state(), 'false|true|false')
        self.ui.runlua("SetGameplayVisible(false)")
        self.assertEqual(self.visible(), [])
        self.ui.runlua("SetGameplayVisible(true)")
        self.assertEqual(self.state(), 'false|true|false', 'closed before, closed after -- the button is back')
        self.assertEqual(self.visible(), ['auto_panel'])

    def test_the_calls_are_idempotent(self):
        self.ui.runlua("SetGameplayVisible(true); SetGameplayVisible(true)")
        self.assertEqual(self.state(), 'false|false|false')
        self.ui.runlua("SetGameplayVisible(false); SetGameplayVisible(false)")
        self.assertEqual(self.state(), 'true|true|true')
        self.ui.runlua("SetGameplayVisible(true)")
        self.assertEqual(self.state(), 'false|false|false')
        count = int(self.ui.runlua(
            "local n=0 for _,m in ipairs(messages) do if string.find(m,'gameplay_') then n=n+1 end end return n"))
        self.assertEqual(count, 2, 'one line per real change')

    def test_an_armed_point_mode_ends_and_the_map_is_the_games_again(self):
        self.ui.runlua(SNAPSHOT)
        render.click(self.ui, 'trajectory')
        render.click(self.ui, 'trajectory_sub_points')
        self.ui.runlua("""
          local icon=(function() for _,c in ipairs(controls) do if c.psgName=='trajectory_move' then return c end end end)()
          assert(icon,'the Move icon of the point mode')
          icon:OnClick()""")
        self.assertEqual(text(self.ui.runlua("return tostring(psgState.armed)")), 'trajectory_point_add')
        self.ui.runlua("SetGameplayVisible(false)")
        self.assertEqual(text(self.ui.runlua("return tostring(psgState.armed)..'|'..tostring(psgState.trajectoryPointMode)..'|'..tostring(psgState.dragPoint)")),
                         'false|false|false')
        # A map click during the cinematic goes to the game, untouched.
        before = int(self.ui.runlua("return stockEvents"))
        sent = int(self.ui.runlua("return table.getn(sent)"))
        self.ui.runlua("view:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseX=600,MouseY=700})")
        self.assertEqual(int(self.ui.runlua("return stockEvents")), before + 1)
        self.assertEqual(int(self.ui.runlua("return table.getn(sent)")), sent)
        self.ui.runlua("SetGameplayVisible(true)")
        self.assertEqual(text(self.ui.runlua("return tostring(psgState.armed)")), 'false', 'the mode is not re-armed')

    def test_a_grabbed_point_is_let_go(self):
        self.ui.runlua(SNAPSHOT)
        render.click(self.ui, 'trajectory')
        self.ui.runlua("psgState.dragPoint={id=1,index=1,revision=2}; psgState.confirmTrajectoryDelete={id=1,at=0}")
        self.ui.runlua("SetGameplayVisible(false)")
        self.assertEqual(text(self.ui.runlua("return tostring(psgState.dragPoint)..'|'..tostring(psgState.confirmTrajectoryDelete)")), 'false|false')


class TheHookFollowsTheGame(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(FIND_STATE)
        self.ui.runlua(GAMEMAIN)
        self.ui.lua.execute((NEWEST / 'hook/lua/ui/game/gamemain.lua').read_text(encoding='utf-8'))

    def state(self):
        return text(self.ui.runlua("return tostring(gameUIHidden)..'|'..tostring(psgState.gameplayHidden)..'|'..tostring(buttons['Squad Manager'].hidden==true)"))

    def test_nothing_happens_before_the_panel_exists_or_in_a_replay(self):
        self.ui.runlua("HideGameUI('on')")
        self.assertEqual(self.state(), 'true|false|false', 'the game is hidden, the hook has no panel yet')
        self.ui.runlua("HideGameUI('off')")
        self.ui.runlua("CreateUI(true)")
        self.assertIsNone(self.ui.runlua("return hookCreated"))
        self.ui.runlua("HideGameUI('on')")
        self.assertEqual(self.state(), 'true|false|false', 'a replay has no panel to hide')

    def test_the_start_of_a_match_and_a_cinematic(self):
        # CreateGameInterface: CreateUI, then HideGameUI('on') until the HUD animates in.
        self.ui.runlua("CreateUI(false)")
        self.assertEqual(self.ui.runlua("return hookCreated.version"), 186)
        self.ui.runlua("HideGameUI('on')")
        self.assertEqual(self.state(), 'true|true|true')
        self.ui.runlua("HideGameUI('off')")
        self.assertEqual(self.state(), 'false|false|false')
        # NISMode('on') -> HideGameUI('on'); NISMode('off') -> HideGameUI('off').
        self.ui.runlua("HideGameUI('on')")
        self.assertEqual(self.state(), 'true|true|true')
        self.ui.runlua("HideGameUI('on')", )
        self.assertEqual(self.state(), 'true|true|true', "'on' while hidden is the game's no-op")
        self.ui.runlua("HideGameUI('off')")
        self.assertEqual(self.state(), 'false|false|false')
        # The hotkey toggles without a state.
        self.ui.runlua("HideGameUI()")
        self.assertEqual(self.state(), 'true|true|true')
        self.ui.runlua("HideGameUI()")
        self.assertEqual(self.state(), 'false|false|false')
        self.assertEqual(text(self.ui.runlua("return table.concat(hideCalls,',')")), 'on,off,on,on,off,nil,nil',
                         'the original is called every time, with the state it was given')

    def test_the_hook_is_quiet_about_its_own_failure_once(self):
        self.ui.runlua("CreateUI(false)")
        self.ui.runlua("""
          local previousImport=import
          function import(path)
            if path=='/mod/lua/ui.lua' then return {SetGameplayVisible=function() error('boom') end} end
            return previousImport(path)
          end
          HideGameUI('on'); HideGameUI('off'); HideGameUI('on')""")
        warnings = text(self.ui.runlua(
            "local out={} for _,m in ipairs(messages) do if string.find(m,'ui_visibility_failed',1,true) then out[table.getn(out)+1]=m end end return table.concat(out,'\\n')"))
        self.assertEqual(len(warnings.split('\n')), 1)
        self.assertIn('boom', warnings)
        self.assertEqual(text(self.ui.runlua("return tostring(gameUIHidden)")), 'true', 'the game itself is untouched')


class OnV186(unittest.TestSuite):
    """The v185 render cases (and the v184/v182 ones under them), booted from the v186 overlay."""

    def run(self, result, debug=False):
        with patch.object(previous, 'NEWEST', NEWEST), patch.object(v184, 'NEWEST', NEWEST):
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v186_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertEqual(v184.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())


def load_tests(loader, tests, pattern):
    # previous.load_tests -> TestSuite([own185, OnV185([inner184])]) with the
    # v185 REPLACED list already applied one level down; v186 replaces nothing,
    # so the v185 suite is taken as it is (a second without_replaced pass would
    # also skip the re-worded v185 case, whose method name is on the list).
    inner = unittest.TestSuite([previous.load_tests(loader, tests, pattern)])
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    own = unittest.TestSuite()
    for case in (TheCodeAndTheName, TheCellsAreTheMainFactories, TheGeometryWithTwoColumns,
                 TheCinematicHidesEverything, TheHookFollowsTheGame):
        own.addTests(loader.loadTestsFromTestCase(case))
    return unittest.TestSuite([own, OnV186([inner])])


if __name__ == '__main__':
    unittest.main()
