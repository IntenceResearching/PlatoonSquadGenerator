"""v143: the Trajectory tab in the panel.

What is checked here is the tab as a control surface, not the feature: the page
must exist, show what the sim says, and turn presses into the same `Send` calls
every other button makes -- with the trajectory id and its revision, so the sim
can refuse a stale press instead of guessing.

Mock only: Maui is stubbed, so this says nothing about how the tab looks in the
game. It does say that the player can reach every action, that each control has a
hover that explains it, and that nothing here issues an order (the page has no
order path at all -- the route itself is the next step).
All texts come from the shipped `localization.lua`.
"""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD143 = ROOT / 'experiments/rally-143/PlatoonSquadGenerator'

SNAPSHOT = '''local snap={id=1,entityId=10,revision=3,state='running',production={enabled=true},
  influenceMode='yellow',influenceRevision=2,controlOn=true,controlRevision=1,
  plans={},items={},route={},catalogue={},cycleList=true,
  trajectoryOn=%s,trajectoryRevision=%s,trajectories=%s}
Update({army=1,groups={},snapshot=snap})'''

OPEN_TAB = '''
local function byName(name)
  for _,c in ipairs(controls) do if c.psgName==name then return c end end
end
-- The tab button carries the tab key, not its label: the page's own switch is
-- labelled 'Траектория' too until the first Render renames it to ON/OFF.
byName('trajectory'):OnClick()
'''


class TrajectoryTabTests(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def setUp(self):
        with patch.object(integration, 'MOD', MOD143):
            integration.PlaytestUITests.setUp(self)
        self.runlua(OPEN_TAB)

    def update(self, on=False, revision=5, trajectories='{}'):
        self.runlua(SNAPSHOT % ('true' if on else 'false', revision, trajectories))

    def test_the_panel_has_four_tabs_and_the_new_one_opens(self):
        labels = self.runlua('''
          local out={}
          for _,c in ipairs(controls) do
            if c.psgName and c.psgWidth==82 then out[#out+1]=c.psgName end
          end
          table.sort(out); return out''')
        # Four tabs share the row; the three older ones only got narrower.
        self.assertEqual(sorted(labels.values()),
                         ['groups', 'overview', 'squads', 'trajectory'])

    def test_the_page_offers_every_action_the_model_has(self):
        names = self.runlua('''
          local out={}
          for _,c in ipairs(controls) do
            if c.psgName and string.find(c.psgName,'^trajectory_') then out[#out+1]=c.psgName end
          end
          table.sort(out); return out''')
        offered = set(names.values())
        for name in ('trajectory_toggle', 'trajectory_add', 'trajectory_delete',
                     'trajectory_prev', 'trajectory_next', 'trajectory_mode',
                     'trajectory_link', 'trajectory_air', 'trajectory_sea', 'trajectory_land',
                     'trajectory_sub_points', 'trajectory_sub_groups'):
            self.assertIn(name, offered, name)

    def test_every_control_on_the_page_has_a_hover_that_says_something(self):
        problems = self.runlua('''
          local bad={}
          for _,c in ipairs(controls) do
            local key=tostring(c.psgHelpKey or '')
            if c.psgName and (string.find(c.psgName,'^trajectory_')
                or key=='trajectory_point_list' or key=='trajectory_group_list') then
              tooltip=false
              c:HandleEvent({Type='MouseEnter'})
              local t=tooltip; tooltip=false
              if not t then bad[#bad+1]=key..' no hover'
              else
                local body=t.data.body or ''
                if body=='' or string.sub(body,1,4)=='tip_' then bad[#bad+1]=key..' body='..body end
                if (t.data.text or '')=='' then bad[#bad+1]=key..' empty title' end
              end
            end
          end
          return bad''')
        self.assertEqual(list(problems.values()), [])

    def test_the_switch_is_sent_with_the_army_revision(self):
        self.update(on=False, revision=5)
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory_toggle' then c:OnClick() end end")
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_toggle')
        self.assertEqual(self.ev('sent[1].Args.value'), True)
        self.assertEqual(self.ev('sent[1].Args.expectedTrajectoryRevision'), 5)

    def test_creating_a_trajectory_needs_no_selection(self):
        self.update()
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory_add' then c:OnClick() end end")
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_create')

    def test_deleting_needs_two_presses_in_a_row(self):
        self.update(trajectories="{{id=7,revision=2,points={},groups={},mode='precise',"
                                 "filter={land=true,sea=true,air=true}}}")
        click = ("for _,c in ipairs(controls) do if c.psgName=='trajectory_delete' "
                 "then c:OnClick() end end")
        self.runlua(click)
        self.assertEqual(self.ev('table.getn(sent)'), 0, 'one press must not delete')
        self.runlua(click)
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_delete')
        self.assertEqual(self.ev('sent[1].Args.id'), 7)
        self.assertEqual(self.ev('sent[1].Args.expectedTrajectoryRevision'), 5)

    def test_mode_and_filters_carry_the_id_and_the_trajectory_revision(self):
        self.update(trajectories="{{id=7,revision=4,points={},groups={},mode='precise',"
                                 "filter={land=true,sea=true,air=true}}}")
        click = lambda name: self.runlua(
            f"for _,c in ipairs(controls) do if c.psgName=='{name}' then c:OnClick() end end")
        click('trajectory_mode')
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_mode')
        self.assertEqual(self.ev('sent[1].Args.mode'), 'alternate')
        self.assertEqual(self.ev('sent[1].Args.id'), 7)
        self.assertEqual(self.ev('sent[1].Args.expectedRevision'), 4)
        click('trajectory_air')
        self.assertEqual(self.ev('sent[2].Args.action'), 'trajectory_filter')
        self.assertEqual(self.ev('sent[2].Args.kind'), 'air')
        self.assertEqual(self.ev('sent[2].Args.value'), False)
        self.assertEqual(self.ev('sent[2].Args.expectedRevision'), 4)

    def test_joining_picks_the_other_alternate_trajectory(self):
        self.update(trajectories="{{id=7,revision=4,points={},groups={},mode='alternate',"
                                 "filter={land=true,sea=true,air=true}},"
                                 "{id=8,revision=1,points={},groups={},mode='alternate',"
                                 "filter={land=true,sea=true,air=true}}}")
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory_link' "
                    "then c:OnClick() end end")
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_link')
        self.assertEqual(self.ev('sent[1].Args.otherId'), 8)
        self.assertEqual(self.ev('sent[1].Args.expectedRevision'), 4)

    def test_a_joined_trajectory_splits_without_naming_another(self):
        # A fresh panel: the button from the previous press still waits for its
        # answer, and a waiting button deliberately refuses a second press.
        self.update(trajectories="{{id=7,revision=5,points={},groups={},mode='alternate',link=8,"
                                 "filter={land=true,sea=true,air=true}},"
                                 "{id=8,revision=2,points={},groups={},mode='alternate',link=7,"
                                 "filter={land=true,sea=true,air=true}}}")
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory_link' "
                    "then c:OnClick() end end")
        self.assertEqual(self.ev('sent[1].Args.action'), 'trajectory_link')
        self.assertIsNone(self.ev('sent[1].Args.otherId'), 'split names no other trajectory')

    def test_joining_says_so_when_there_is_nothing_to_join(self):
        self.update(trajectories="{{id=7,revision=4,points={},groups={},mode='alternate',"
                                 "filter={land=true,sea=true,air=true}}}")
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory_link' then c:OnClick() end end")
        self.assertEqual(self.ev('table.getn(sent)'), 0, 'nothing to join, nothing to send')
        hint = self.runlua("return localization.Text('trajectory_link_none',nil,'ru')")
        self.assertTrue(str(hint).strip())

    def test_the_points_are_shown_in_the_players_order(self):
        self.update(trajectories="{{id=7,revision=4,groups={2,3},mode='precise',"
                                 "points={{100,0,200},{50,0,60}},"
                                 "filter={land=true,sea=true,air=true}}}")
        rows = self.runlua('''
          for _,c in ipairs(controls) do
            if c.psgHelpKey=='trajectory_point_list' then return c.rows end
          end''')
        rows = list(rows.values())
        self.assertEqual(len(rows), 2)
        self.assertIn('100', rows[0])
        self.assertIn('200', rows[0])
        self.assertIn('50', rows[1])
        self.assertIn('60', rows[1])

    def test_the_groups_sub_tab_shows_the_assigned_groups(self):
        self.update(trajectories="{{id=7,revision=4,groups={2,3},mode='precise',points={},"
                                 "filter={land=true,sea=true,air=true}}}")
        self.runlua("for _,c in ipairs(controls) do if c.psgName=='trajectory_sub_groups' "
                    "then c:OnClick() end end")
        rows = self.runlua('''
          for _,c in ipairs(controls) do
            if c.psgHelpKey=='trajectory_group_list' then return c.rows end
          end''')
        self.assertEqual(len(list(rows.values())), 2)

    def test_the_page_never_offers_to_issue_an_order(self):
        page = (MOD143 / 'lua/ui.lua').read_text(encoding='utf-8')
        block = page[page.index('-- v143: the Trajectory tab'):page.index('S.Render=function()')]
        for forbidden in ('Issue', 'GiveOrder', 'SetTarget', 'SetRally'):
            self.assertNotIn(forbidden, block, forbidden)

    def test_no_cached_key_reaches_the_player(self):
        # Every trajectory text the page can print exists in both languages.
        language = self.runlua('return localization')
        for key in ('trajectory_tab', 'trajectory_on', 'trajectory_off', 'trajectory_add',
                    'trajectory_delete', 'trajectory_delete_sure', 'trajectory_none',
                    'trajectory_row', 'trajectory_mode_precise', 'trajectory_mode_alternate',
                    'trajectory_link', 'trajectory_unlink', 'trajectory_link_none',
                    'trajectory_air_on', 'trajectory_air_off', 'trajectory_sea_on',
                    'trajectory_land_on', 'trajectory_sub_points', 'trajectory_sub_groups',
                    'trajectory_no_points', 'trajectory_point_row', 'trajectory_group_row',
                    'trajectory_groups_none', 'trajectory_hint', 'trajectory_point_list',
                    'trajectory_group_list', 'trajectory_ok', 'trajectory_invalid',
                    'trajectory_revision_conflict', 'trajectory_link_invalid',
                    'trajectory_link_chain'):
            for code in ('ru', 'en'):
                text = language['Text'](key, None, code)
                self.assertNotEqual(str(text), key, f'{code}: {key}')
                self.assertTrue(str(text).strip(), f'{code}: {key}')


if __name__ == '__main__':
    unittest.main()
