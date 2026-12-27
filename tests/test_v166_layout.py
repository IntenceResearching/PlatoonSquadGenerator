"""v166: the panel's rows must not be drawn on top of each other.

The player's screenshots from v165 showed the Trajectory page as a pile of
overlapping captions ("ужато"): the hint line was drawn at y=132, straight over
the four sub-tab buttons; the "add point" row at y=320 sat on the zone sweep row
at y=308; and the zone merge row at y=344 reached past the notice block, which
starts at panel y=458 and never moves.

This file holds the checker that finds such pairs by reading ui.lua
(`tools/check_ui_layout.py`) plus the few structural facts a rectangle cannot
express: which rows belong to which sub-tab, and that button captions are fitted
to their buttons instead of spilling over the neighbour.
"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))

import check_ui_layout as layout  # noqa: E402

NEWEST = ROOT / 'experiments/rally-166/PlatoonSquadGenerator'
PREVIOUS = ROOT / 'experiments/rally-165/PlatoonSquadGenerator'
UI = NEWEST / 'lua/ui.lua'


class NewestPanelHasNoOverlaps(unittest.TestCase):
    def test_no_overlapping_rows(self):
        problems = layout.check(UI)
        self.assertEqual(problems, [], 'overlapping controls: %r' % (problems,))

    def test_checker_reads_the_whole_panel(self):
        # A checker that parses nothing also reports nothing: make sure the pages
        # and their controls are actually found.
        source = UI.read_text(encoding='utf-8')
        pages = {name for name, _ in layout.page_blocks(source)}
        self.assertIn('trajectory', pages)
        self.assertIn('squads', pages)
        trajectory = dict(layout.page_blocks(source))['trajectory']
        self.assertGreater(len(layout.rects(trajectory)), 25)


class TheOldLayoutIsCaught(unittest.TestCase):
    """The checker must keep failing on v165: that is what makes it a guard."""

    def setUp(self):
        self.problems = layout.check(PREVIOUS / 'lua/ui.lua')

    def test_v165_reported(self):
        self.assertGreater(len(self.problems), 5)

    def test_v165_hint_over_subtabs(self):
        pairs = {(p[1], p[2]) for p in self.problems if len(p) == 4}
        self.assertIn(('trajectory_sub_points', 'trajectoryHint'), pairs)

    def test_v165_point_row_over_zone_row(self):
        pairs = {(p[1], p[2]) for p in self.problems}
        self.assertIn(('trajectory_zone_clear', 'trajectory_point'), pairs)

    def test_v165_rows_reach_the_notice(self):
        pages = {p for p in self.problems if p[2] == 'below_notice'}
        self.assertTrue(pages)


class RowsBelongToSubTabs(unittest.TestCase):
    def setUp(self):
        self.source = UI.read_text(encoding='utf-8')

    def test_zone_rows_are_claimed_by_the_zone_subtab(self):
        self.assertIn('S.trajectorySubControls={', self.source)
        self.assertIn('zone={S.trajectoryZoneButtons.shape', self.source)

    def test_point_rows_are_claimed_by_the_points_subtab(self):
        self.assertIn('points={S.trajectoryPointButton,S.trajectoryPointRemoveButton}', self.source)

    def test_render_hides_the_rows_of_other_subtabs(self):
        self.assertIn("SubVisible(subGroups.points,S.trajectorySub=='points')", self.source)
        self.assertIn("SubVisible(subGroups.zone,S.trajectorySub=='zone')", self.source)

    def test_hidden_rows_do_not_take_clicks(self):
        # An invisible button that still hit-tests is worse than an overlapping one.
        self.assertIn('if visible then control:EnableHitTest() else control:DisableHitTest() end',
                      self.source)


class CaptionsFitTheirButtons(unittest.TestCase):
    def setUp(self):
        self.source = UI.read_text(encoding='utf-8')

    def test_label_font_is_fitted(self):
        self.assertIn('local function FitLabel(c)', self.source)
        self.assertIn('label:GetStringAdvance(text)', self.source)

    def test_every_later_caption_is_fitted_too(self):
        # Labels are re-texted in place (`button.label:SetText(T('trajectory_on'))`),
        # so fitting only at creation would miss most captions.
        self.assertIn('c.label.SetText=function(self,text)', self.source)

    def test_texts_that_can_grow_declare_their_width(self):
        for name in ('S.trajectoryHint', 'S.trajectorySelection', 'S.groupPage'):
            self.assertIn('SetWidth(%s,' % name, self.source)


if __name__ == '__main__':
    unittest.main()
