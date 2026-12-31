"""v185: names instead of numbers and the «Назначены» list (owner, 2026-12-28).

The owner's reading of the v184 panel: «Группа 1», «Траектория #2» and «G#1»
mean nothing at a glance, and a group could be put on a trajectory only by
opening it first -- which also changed the player's selection on the map.  The
decisions of 2026-12-28:

* a trajectory is called by a Greek letter (Альфа, Бета, … Омега, then pairs),
  a factory group by an English surname (Адамс, Браун, … Зейн, then «Адамс-2»);
  the panel shows names only, `game.log` keeps the ids;
* variant B: the «Назначены» sub-tab of «Траектория» lists EVERY group of the
  army, «[x]» for the ones on the selected trajectory first; a click on a row
  chooses the group (the column on the left follows), the button under the
  list -- «Назначить Браун» / «Снять Браун» -- assigns or unassigns that row;
* the sim keeps its rule that a group may stand on several trajectories; the
  badge after a name -- «Браун [Альфа]» -- is the first switched-on trajectory
  that lists the group, the same reading as `Module.Assigned`;
* ru and en say the same words.

What is checked here, on the Maui stubs of `test_playtest_integration` booted
from the v185 overlay:

1. the column on the left: the name on top, the badge under it, a dash and no
   badge without a group, a free group without a badge;
2. the «Назначены» list: every group, assigned rows first, the main factory and
   the count, the badge of a free group that follows another trajectory, a
   group a trajectory still lists after it vanished, the no-group row;
3. the click on a row drives the column exactly as in v184 (the v184 cases
   re-written with names);
4. the button: its caption names the chosen row and the direction, the click
   sends `trajectory_assign` for that row with `value` = the opposite of its
   mark and selects nothing, it hides on «Точки» and without a trajectory;
5. the names everywhere else: the trajectory rows and their hover, the panel
   title «Траектория | Адамс [Альфа] / F#10», the group cells, the «Назначены»
   sub-tab caption, the English panel with the same words, and no «Группа N»,
   «Траектория #N» or «G#» left in any text of the panel;
6. the v184 and v182 render modules re-run on the v185 overlay with the ten
   cases whose words changed replaced by the ones here (``REPLACED``).

These remain mock checks: the names have not yet been seen in a FAF game.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_v170_render as render  # noqa: E402
import test_v181_regression as v181  # noqa: E402
import test_v182_render as v182  # noqa: E402
import test_v184_render as previous  # noqa: E402

NEWEST = ROOT / 'experiments/rally-185/PlatoonSquadGenerator'

SNAPSHOT = previous.SNAPSHOT
EIGHT = previous.EIGHT
UNITS = previous.UNITS
FIND_STATE = previous.FIND_STATE
CONTROL = previous.CONTROL
text = previous.text
names = previous.names

# Trajectory #1 lists group 2 alone: the list must put «Браун» first.
BROWN_ONLY = SNAPSHOT.replace('groups={1,2}}', 'groups={2}}')
assert BROWN_ONLY != SNAPSHOT
# Trajectory #1 still lists a group 3 that the army no longer has.
VANISHED = SNAPSHOT.replace('groups={1,2}}', 'groups={1,3,2}}')
assert VANISHED != SNAPSHOT
# No trajectory at all.
NO_TRAJECTORY = SNAPSHOT.replace("snap.trajectoryOn=true", "snap.trajectoryOn=false")
NO_TRAJECTORY = NO_TRAJECTORY[:NO_TRAJECTORY.index('snap.trajectories={')] + 'snap.trajectories={}\n' + \
    NO_TRAJECTORY[NO_TRAJECTORY.index('snap.experimentals='):]
assert 'snap.trajectories={}' in NO_TRAJECTORY and "groups={1,2}" not in NO_TRAJECTORY
# No group at all (the trajectories stay).
NO_GROUPS = (SNAPSHOT.replace('Update({army=1,groups={{id=1', 'Update({army=1,groups={},unused={{id=1')
             .replace('groups={1,2}}', 'groups={}}'))
assert NO_GROUPS != SNAPSHOT and 'groups={1,2}' not in NO_GROUPS

# Inherited render cases whose expectation is replaced on purpose by v185:
# (module, class, test) -> the case that holds the current rule.
REPLACED = {
    ('test_v184_render', 'TheNumberAndTheCells', 'test_the_number_is_the_open_group_and_the_cells_are_its_factories_in_order'):
        'v185: the column is headed by the name «Адамс», not «1» (TheColumnNamesTheGroup)',
    ('test_v184_render', 'TheTrajectoryGroupsListDrivesTheColumn', 'test_the_rows_name_the_main_factory_and_the_count'):
        'v185: the list holds every group with its mark and name (TheAssignedList)',
    ('test_v184_render', 'TheTrajectoryGroupsListDrivesTheColumn', 'test_the_column_follows_the_open_group_until_a_row_is_clicked'):
        'v185: the same case with names (TheListDrivesTheColumn)',
    ('test_v184_render', 'TheTrajectoryGroupsListDrivesTheColumn', 'test_the_chosen_row_stays_lit_across_a_refill'):
        'v185: the same case with names (TheListDrivesTheColumn)',
    ('test_v184_render', 'TheTrajectoryGroupsListDrivesTheColumn', 'test_the_pick_belongs_to_its_trajectory'):
        'v185: a trajectory without groups lists them all as free (TheListDrivesTheColumn)',
    ('test_v184_render', 'TheTrajectoryGroupsListDrivesTheColumn', 'test_the_column_is_the_open_group_again_on_another_tab'):
        'v185: the same case with names (TheListDrivesTheColumn)',
    ('test_v184_render', 'MoreThanSixFactories', 'test_the_offset_resets_with_the_group_and_the_caption_hides_at_six_or_fewer'):
        'v185: the same case with names (MoreThanSixFactoriesNamed)',
    ('test_v184_render', 'EveryControlOfTheColumnHasAHover', 'test_the_number_names_the_group'):
        'v185: the hover says «Группа Адамс [Альфа]» (TheColumnNamesTheGroup)',
    ('test_v182_render', 'TheListAfterTheOwnersSequence', 'test_the_four_new_trajectories_are_drawn_and_the_newest_is_selected'):
        'v185: the rows read «Траектория Бета» … «Траектория Эпсилон» (TheOwnersSequenceNamed)',
    ('test_v182_render', 'TheTrajectoryRowsHaveAHoverAndStillAnswer', 'test_every_row_names_its_trajectory_on_hover'):
        'v185: the hover says «Траектория Альфа» (TheNamesEverywhereElse)',
}


class Fixture(previous.ColumnFixture):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.runlua(SNAPSHOT)
        self.ui.runlua(FIND_STATE)
        self.ui.runlua(UNITS)

    def badge(self):
        return text(self.ui.runlua("return tostring(psgState.stripHeader.badge.text)"))

    def title(self):
        return text(self.ui.runlua("return tostring(psgState.title.text)"))

    def rows(self):
        return text(self.ui.runlua("return psgState.trajectoryGroupList.psgSignature")).split('\n')

    def selection(self):
        return self.ui.runlua("return psgState.trajectoryGroupList.selectedRow")

    def button(self):
        got = self.ui.runlua("return tostring(psgState.trajectoryAssignButton.label.text)..'|'"
                             "..tostring(psgState.trajectoryAssignButton.psgHidden)")
        return text(got).split('|')

    def trajectory_rows(self):
        got = self.ui.runlua("""
          local out={}
          for i,r in ipairs(psgState.trajectoryRows) do
            if r.title.text~='' then out[table.getn(out)+1]=tostring(r.title.text)..'@@'..tostring(r.detail.text) end
          end
          return table.concat(out,'\\n')""")
        return [line.split('@@') for line in text(got).split('\n')]

    def last_sent(self):
        got = self.ui.runlua("""
          local s=sent[table.getn(sent)]
          return tostring(s.Func)..'|'..tostring(s.Args.action)..'|'..tostring(s.Args.id)..'|'
            ..tostring(s.Args.groupId)..'|'..tostring(s.Args.value)..'|'..tostring(s.Args.expectedRevision)""")
        return text(got).split('|')

    def open_assigned(self):
        render.click(self.ui, 'trajectory')
        render.click(self.ui, 'trajectory_sub_groups')

    def select_trajectory(self, index):
        render.click(self.ui, 'trajectory_sub_points')
        render.click(self.ui, 'trajectory_row_%d' % index)
        render.click(self.ui, 'trajectory_sub_groups')


class TheColumnNamesTheGroup(Fixture):
    def test_the_name_on_top_and_the_badge_under_it(self):
        self.assertEqual(self.header(), 'Адамс')
        self.assertEqual(self.badge(), '[Альфа]')
        # The cells are the v184 ones: the main factory, a helper, a helper
        # with a lost link, then three empty cells.
        got = self.ui.runlua("""
          local out={}
          for i,cell in ipairs(psgState.stripCells) do
            out[i]=tostring(cell.factory and cell.factory.entityId)..':'..tostring(cell.button.hidden)
          end
          return table.concat(out,' ')""")
        self.assertEqual(text(got), '10:false 11:false 12:false nil:true nil:true nil:true')

    def test_the_badge_is_the_first_switched_on_trajectory_that_lists_the_group(self):
        # Trajectory #1 is switched off: group 1 is listed only by a dead route.
        self.ui.runlua(SNAPSHOT.replace("{id=1,revision=2,mode='alternate',link=2,",
                                        "{id=1,revision=2,enabled=false,mode='alternate',link=2,"))
        self.assertEqual(self.header(), 'Адамс')
        self.assertEqual(self.badge(), '')
        # Listed by #2 as well: the first one in snapshot order names the badge.
        self.ui.runlua(SNAPSHOT.replace("filter={air=true,sea=true,land=true},groups={}}",
                                        "filter={air=true,sea=true,land=true},groups={1}}"))
        self.assertEqual(self.badge(), '[Альфа]')
        self.ui.runlua(SNAPSHOT.replace("{id=1,revision=2,mode='alternate',link=2,",
                                        "{id=1,revision=2,enabled=false,mode='alternate',link=2,")
                       .replace("filter={air=true,sea=true,land=true},groups={}}",
                                "filter={air=true,sea=true,land=true},groups={1}}"))
        self.assertEqual(self.badge(), '[Бета]')

    def test_a_free_group_has_no_badge(self):
        self.ui.runlua(BROWN_ONLY)
        self.open_assigned()
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")   # the free «Адамс»
        self.assertEqual(self.header(), 'Адамс')
        self.assertEqual(self.badge(), '')

    def test_no_group_shows_a_dash_and_no_badge(self):
        self.ui.runlua(NO_GROUPS)
        self.assertEqual(self.header(), '–')
        self.assertEqual(self.badge(), '')
        self.assertEqual(names(self.ui), ['factory_strip_group'])

    def test_the_hover_names_the_group_and_its_trajectory(self):
        title, body = self.hover('factory_strip_group')
        self.assertEqual(title, 'Группа Адамс [Альфа]')
        self.assertIn('Имя группы', body)
        self.assertIn('траектория, по которой она идёт', body)
        self.assertNotIn('tip_', body)
        self.ui.runlua(NO_GROUPS)
        title, _ = self.hover('factory_strip_group')
        self.assertEqual(title, 'Группа')

    def test_the_badge_fits_the_column(self):
        # The stub gives every control the same height, so the test reads the
        # offsets: a font-11 line is about 14 px tall, the badge starts below it
        # and its font-9 line ends inside the 30 px header.
        got = self.ui.runlua("local h=psgState.stripHeader; local L=psgState.Layout"
                             " return tostring(h.badge.Right()<=psgState.factoryStrip.Right())"
                             "..'|'..tostring(h.badge.Top()-h.number.Top()>=L.ScaleNumber(14))"
                             "..'|'..tostring(h.badge.Top()+L.ScaleNumber(12)<=h.Top()+L.ScaleNumber(30))"
                             "..'|'..tostring(h.badge.Left()==h.number.Left())")
        self.assertEqual(text(got), 'true|true|true|true')


class TheAssignedList(Fixture):
    def setUp(self):
        super().setUp()
        self.open_assigned()

    def test_every_group_of_the_army_is_listed_assigned_first(self):
        self.assertEqual(self.rows(), ['[x] Адамс · T1 #10 · заводов: 3', '[x] Браун · T1 #20 · заводов: 1'])
        self.ui.runlua(BROWN_ONLY)
        self.assertEqual(self.rows(), ['[x] Браун · T1 #20 · заводов: 1', '[ ] Адамс · T1 #10 · заводов: 3'])

    def test_a_free_group_names_the_trajectory_it_already_follows(self):
        self.select_trajectory(2)
        self.assertEqual(self.rows(), ['[ ] Адамс · T1 #10 · заводов: 3 [Альфа]',
                                       '[ ] Браун · T1 #20 · заводов: 1 [Альфа]'])
        # The same group on both trajectories: «[x]» here, no badge.
        self.ui.runlua(SNAPSHOT.replace("filter={air=true,sea=true,land=true},groups={}}",
                                        "filter={air=true,sea=true,land=true},groups={2}}"))
        self.assertEqual(self.rows(), ['[x] Браун · T1 #20 · заводов: 1',
                                       '[ ] Адамс · T1 #10 · заводов: 3 [Альфа]'])

    def test_a_group_the_trajectory_still_lists_after_it_vanished(self):
        self.ui.runlua(VANISHED)
        self.assertEqual(self.rows(), ['[x] Адамс · T1 #10 · заводов: 3', '[x] Кларк',
                                       '[x] Браун · T1 #20 · заводов: 1'])
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.button(), ['Снять Кларк', 'false'])
        self.assertEqual(self.header(), '–', 'no factories to show for a vanished group')
        render.click(self.ui, 'trajectory_assign')
        self.assertEqual(self.last_sent()[1:5], ['trajectory_assign', '1', '3', 'false'])

    def test_no_group_at_all(self):
        self.ui.runlua(NO_GROUPS)
        self.assertEqual(self.rows(), ['Нет зарегистрированных групп'])
        self.assertEqual(self.button(), ['Назначить', 'false'])
        render.click(self.ui, 'trajectory_assign')
        self.assertEqual(self.sent(), 0)
        self.assertEqual(self.last_notice(), 'Нет зарегистрированных групп')

    def test_the_sub_tab_and_the_list_have_their_hovers(self):
        title, body = self.hover('trajectory_sub_groups')
        self.assertEqual(title, 'Назначены')
        self.assertIn('[x] — назначена этой траектории', body)
        self.assertNotIn('tip_', body)
        hint = text(self.ui.runlua("return tostring(psgState.trajectoryHint.text)"))
        self.assertIn('[x] — группа идёт по этой траектории', hint)
        self.assertIn('кнопка справа назначает или снимает', hint)


class TheListDrivesTheColumn(Fixture):
    """The v184 cases of `TheTrajectoryGroupsListDrivesTheColumn`, with names."""

    def setUp(self):
        super().setUp()
        self.open_assigned()

    def test_the_column_follows_the_open_group_until_a_row_is_clicked(self):
        self.assertEqual(self.header(), 'Адамс')
        self.assertEqual(len(names(self.ui)), 4)
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.header(), 'Браун')
        self.assertEqual(names(self.ui), ['factory_strip_group', 'factory_strip_1'])
        self.click('factory_strip_1')
        self.assertEqual(self.ui.runlua("return picked"), 20, 'the cell is the factory of the clicked row')
        self.assertEqual(self.sent(), 0)

    def test_the_chosen_row_stays_lit_across_a_refill(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.selection(), 1)
        self.ui.runlua(SNAPSHOT.replace('snap.revision=3', 'snap.revision=4'))
        self.assertEqual(self.selection(), 1, 'the pick survives a sync')
        self.assertEqual(self.header(), 'Браун')

    def test_the_lit_row_follows_the_group_when_the_order_changes(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")   # Браун, second row
        self.ui.runlua(BROWN_ONLY)                                   # Браун is now the first row
        self.assertEqual(self.selection(), 0)
        self.assertEqual(self.header(), 'Браун')

    def test_the_pick_belongs_to_its_trajectory(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.select_trajectory(2)
        # Trajectory #2 lists no group: every row is free and the column
        # falls back to the open group.
        self.assertEqual([row[:9] for row in self.rows()], ['[ ] Адамс', '[ ] Браун'])
        self.assertEqual(self.header(), 'Адамс')
        self.assertEqual(self.selection(), 0)
        self.select_trajectory(1)
        self.assertEqual(self.header(), 'Браун', 'back on Альфа the pick is remembered')
        self.assertEqual(self.selection(), 1)

    def test_the_column_is_the_open_group_again_on_another_tab(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.header(), 'Браун')
        render.click(self.ui, 'groups')
        self.assertEqual(self.header(), 'Адамс')
        render.click(self.ui, 'trajectory')
        render.click(self.ui, 'trajectory_sub_points')
        self.assertEqual(self.header(), 'Адамс', 'only the Assigned sub-tab follows the list')
        render.click(self.ui, 'trajectory_sub_groups')
        self.assertEqual(self.header(), 'Браун')

    def test_a_click_on_the_name_opens_that_group(self):
        self.click('factory_strip_group')
        self.assertEqual(self.sent(), 0, 'the open group needs no opening')
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.click('factory_strip_group')
        self.assertEqual(self.sent(), 1)
        got = self.ui.runlua("local s=sent[1]; return tostring(s.Func)..'|'..tostring(s.Args.action)..'|'..tostring(s.Args.groupId or s.Args.id)")
        self.assertEqual(text(got).split('|'), ['SquadAssemblyPlaytest', 'group_open', '2'],
                         'the sim still gets the id')


class MoreThanSixFactoriesNamed(Fixture):
    def test_the_offset_resets_with_the_group_and_the_caption_hides_at_six_or_fewer(self):
        self.ui.runlua(EIGHT)
        self.ui.runlua("local c=%s; c:HandleEvent({Type='WheelRotation',WheelRotation=-1})" % (CONTROL % 'factory_strip_1'))
        self.assertEqual(self.ui.runlua("return psgState.stripOffset"), 1)
        self.open_assigned()
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.header(), 'Браун')
        self.assertEqual(self.ui.runlua("return psgState.stripOffset"), 0)
        caption = text(self.ui.runlua("return tostring(psgState.stripPage.text)..'|'..tostring(psgState.stripPage.hidden)"))
        self.assertEqual(caption, '|true')
        self.assertEqual(names(self.ui), ['factory_strip_group', 'factory_strip_1'])


class TheAssignButton(Fixture):
    def setUp(self):
        super().setUp()
        self.open_assigned()

    def test_the_caption_names_the_chosen_row_and_the_direction(self):
        self.assertEqual(self.button(), ['Снять Адамс', 'false'], 'the open group is on Альфа')
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.button(), ['Снять Браун', 'false'])
        self.select_trajectory(2)
        self.assertEqual(self.button(), ['Назначить Адамс', 'false'], 'Бета lists nobody: the open group, free')
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.button(), ['Назначить Браун', 'false'])

    def test_unassign_sends_the_chosen_row_and_selects_nothing(self):
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        render.click(self.ui, 'trajectory_assign')
        self.assertEqual(self.sent(), 1)
        self.assertEqual(self.last_sent(), ['SquadAssemblyPlaytest', 'trajectory_assign', '1', '2', 'false', '2'])
        self.assertIsNone(self.ui.runlua("return picked"), "the player's selection is not touched")
        self.assertEqual(self.ui.runlua("return psgState.snapshot.id"), 1, 'the open group is still Адамс')

    def test_assign_sends_value_true_for_a_free_row(self):
        self.select_trajectory(2)
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        render.click(self.ui, 'trajectory_assign')
        self.assertEqual(self.last_sent(), ['SquadAssemblyPlaytest', 'trajectory_assign', '2', '2', 'true', '3'])
        # A second press before the sim answered is refused (v176 guard).
        render.click(self.ui, 'trajectory_assign')
        self.assertEqual(self.sent(), 1)
        self.assertEqual(self.last_notice(), 'Команда отправлена, ждём ответа игры.')

    def test_the_default_row_is_the_open_group(self):
        render.click(self.ui, 'trajectory_assign')
        self.assertEqual(self.last_sent()[1:5], ['trajectory_assign', '1', '1', 'false'])

    def test_the_button_hides_on_points_and_without_a_trajectory(self):
        render.click(self.ui, 'trajectory_sub_points')
        self.assertEqual(self.button()[1], 'true')
        self.assertNotIn('trajectory_assign', [row[0] for row in render.visible(self.ui)])
        render.click(self.ui, 'trajectory_sub_groups')
        self.assertEqual(self.button()[1], 'false')
        self.ui.runlua(NO_TRAJECTORY)
        self.assertEqual(self.button()[1], 'true')
        self.assertEqual(self.rows(), ['Траекторий нет: назначать группы некуда.'])
        self.assertEqual(self.header(), 'Адамс', 'the column falls back to the open group')

    def test_the_button_has_a_hover_and_does_not_overlap_the_list(self):
        title, body = self.hover('trajectory_assign')
        self.assertEqual(title, 'Снять Адамс')
        self.assertIn('Назначить выбранной траектории группу', body)
        self.assertNotIn('tip_', body)
        self.assertEqual([], render.overlaps(render.visible(self.ui)))

    def test_the_sub_tab_buttons_keep_the_right_edge_of_the_page(self):
        rows = {row[0]: row for row in render.visible(self.ui)}
        points, groups, button = rows['trajectory_sub_points'], rows['trajectory_sub_groups'], rows['trajectory_assign']
        self.assertLess(points[2], groups[1], 'Точки stands left of Назначены')
        self.assertLessEqual(groups[2], button[2], 'Назначены ends with the button under it')
        self.assertEqual(points[3], groups[3])


class TheOwnersSequenceNamed(v182.TheListAfterTheOwnersSequence):
    """game_28342505 on v185: the four new trajectories are «Бета» … «Эпсилон»."""

    def setUp(self):
        with patch.object(v182, 'NEWEST', NEWEST):
            super().setUp()

    def test_the_four_new_trajectories_are_drawn_and_the_newest_is_selected(self):
        self.assertEqual(self.titles(), ['Траектория Бета', 'Траектория Гамма', 'Траектория Дельта', 'Траектория Эпсилон'])
        self.assertEqual(self.ui.runlua('return psgState.trajectoryIndex'), 4, 'the newest one is selected')
        self.assertIsNone(self.ui.runlua('return psgState.trajectorySelectNew'))
        rows = render.visible(self.ui)
        self.assertGreater(len(rows), 5)
        self.assertEqual([], render.overlaps(rows))
        for sub in v182.SUBTABS:
            render.click(self.ui, 'trajectory_sub_' + sub)
            self.assertEqual([], render.overlaps(render.visible(self.ui)), sub)


class TheNamesEverywhereElse(Fixture):
    def test_the_trajectory_rows_and_their_hover(self):
        render.click(self.ui, 'trajectory')
        rows = self.trajectory_rows()
        self.assertEqual(rows[0][0], 'Траектория Альфа')
        self.assertEqual(rows[1][0], 'Траектория Бета  <-> соединена с Альфа')
        self.assertTrue(rows[0][1].endswith(' | Адамс, Браун'), rows[0][1])
        self.assertFalse(rows[1][1].endswith('|'), rows[1][1])
        for index, expected in ((1, 'Траектория Альфа'), (2, 'Траектория Бета')):
            title, body = self.hover('trajectory_row_%d' % index)
            self.assertEqual(title, expected)
            self.assertIn('Клик: выбрать траекторию', body)

    def test_the_panel_title_and_the_group_cells(self):
        self.assertEqual(self.title(), 'Squad Manager')
        render.click(self.ui, 'trajectory')
        self.assertEqual(self.title(), 'Траектория | Адамс [Альфа] / F#10')
        render.click(self.ui, 'overview')
        self.assertEqual(self.title(), 'Fabric Manager | Адамс [Альфа] / F#10')
        self.ui.runlua(BROWN_ONLY)
        self.assertEqual(self.title(), 'Fabric Manager | Адамс / F#10', 'a free group has no badge')
        render.click(self.ui, 'groups')
        got = self.ui.runlua("return tostring(psgState.groupCells[1].title.text)..'@@'..tostring(psgState.groupCells[2].title.text)")
        self.assertEqual(text(got).split('@@'), ['Адамс | #10 uel0001 T1', 'Браун | #20 uab0102 T1 [Альфа]'])

    def test_the_english_panel_says_the_same_words(self):
        self.ui.runlua("psgState.language='en'; psgState.Render()")
        self.assertEqual(self.header(), 'Adams')
        self.assertEqual(self.badge(), '[Alpha]')
        self.open_assigned()
        self.assertEqual(self.rows(), ['[x] Adams · T1 #10 · factories: 3', '[x] Brown · T1 #20 · factories: 1'])
        self.assertEqual(self.button(), ['Unassign Adams', 'false'])
        self.ui.runlua("psgState.trajectoryGroupList:OnClick(1)")
        self.assertEqual(self.button(), ['Unassign Brown', 'false'])
        self.select_trajectory(2)
        self.assertEqual(self.button(), ['Assign Adams', 'false'])
        self.assertEqual(self.title(), 'Trajectory | Adams [Alpha] / F#10')
        self.assertEqual([row[0] for row in self.trajectory_rows()][:2],
                         ['Trajectory Alpha  <-> joined with Beta', 'Trajectory Beta'])
        # Button captions are set once, at creation, from the game's language;
        # the English caption is read from the dictionary.
        sub = text(self.ui.runlua("return psgState.L.Text('trajectory_sub_groups_short',nil,'en')..'|'"
                                  "..psgState.L.Text('trajectory_sub_groups',nil,'en')..'|'"
                                  "..psgState.L.Text('trajectory_sub_points_short',nil,'en')"))
        self.assertEqual(sub, 'Assigned|Assigned|Points')
        title, _ = self.hover('factory_strip_group')
        self.assertEqual(title, 'Group Adams [Alpha]')

    def test_no_number_reaches_the_player(self):
        for tab in previous.TABS:
            render.click(self.ui, tab)
            if tab == 'trajectory':
                render.click(self.ui, 'trajectory_sub_groups')
            got = text(self.ui.runlua("""
              local out={}
              local function walk(c)
                if type(c)~='table' then return end
                if type(c.text)=='string' then out[table.getn(out)+1]=c.text end
                if type(c.label)=='table' and type(c.label.text)=='string' then out[table.getn(out)+1]=c.label.text end
                if type(c.psgSignature)=='string' then out[table.getn(out)+1]=c.psgSignature end
              end
              for _,c in ipairs(controls) do walk(c) end
              walk(psgState.title); walk(psgState.stripHeader.number)
              for _,cell in ipairs(psgState.groupCells) do walk(cell.title) end
              for _,r in ipairs(psgState.trajectoryRows or {}) do walk(r.title); walk(r.detail) end
              walk(psgState.trajectoryGroupList)
              return table.concat(out,'\\n')"""))
            self.assertNotEqual(got, '', tab)
            for banned in ('Группа 1', 'Группа 2', 'Траектория #', 'G#', 'Group 1'):
                self.assertNotIn(banned, got, '%s on the tab %s' % (banned, tab))


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v185]'


def replaced(test):
    name = test._testMethodName
    for cls in type(test).__mro__:
        reason = REPLACED.get((cls.__module__, cls.__name__, name))
        if reason and name in vars(cls):
            return reason
    return None


def without_replaced(suite):
    children = []
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            children.append(without_replaced(test))
        else:
            reason = replaced(test)
            children.append(Replaced(test, reason) if reason else test)
    return type(suite)([*children])


class ReplacedCasesStillExist(unittest.TestCase):
    """Every REPLACED entry names a case that is still in the older modules."""

    def test_every_replaced_case_exists(self):
        import importlib
        for module_name, class_name, test_name in REPLACED:
            module = importlib.import_module(module_name)
            cls = getattr(module, class_name)
            self.assertIn(test_name, vars(cls), (module_name, class_name, test_name))

    def test_the_replacements_are_in_this_module(self):
        here = sys.modules[__name__]
        for reason in REPLACED.values():
            name = reason[reason.rindex('(') + 1:-1]
            self.assertTrue(hasattr(here, name), reason)


class OnV185(unittest.TestSuite):
    """The v184 render cases (and the v182 ones they wrap), booted from v185."""

    def run(self, result, debug=False):
        with patch.object(previous, 'NEWEST', NEWEST):
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v185_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())


def load_tests(loader, tests, pattern):
    # previous.load_tests -> TestSuite([own184, OnV184([inner182])]); OnV184.run
    # reads previous.NEWEST when it runs, so the v182 pin lands on v185 too.
    inherited = without_replaced(previous.load_tests(loader, tests, pattern))
    inherited.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    own = unittest.TestSuite()
    for case in (TheColumnNamesTheGroup, TheAssignedList, TheListDrivesTheColumn, MoreThanSixFactoriesNamed,
                 TheAssignButton, TheNamesEverywhereElse, ReplacedCasesStillExist):
        own.addTests(loader.loadTestsFromTestCase(case))
    # One case of the v182 class, re-worded; its other cases run unchanged
    # inside OnV185 below.
    own.addTest(TheOwnersSequenceNamed('test_the_four_new_trajectories_are_drawn_and_the_newest_is_selected'))
    return unittest.TestSuite([own, OnV185([inherited])])


if __name__ == '__main__':
    unittest.main()
