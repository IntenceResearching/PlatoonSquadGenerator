"""v173 visible layout and flat ItemList slider regressions.

These are mock/Lupa checks.  They exercise the real panel and the old playtest
list mock, plus a native-like ItemList double; neither is a native FAF playtest.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import test_v170_render as render
import test_v172_panel as panel


ROOT = Path(__file__).resolve().parents[1]
MOD173 = ROOT / 'experiments/rally-173/PlatoonSquadGenerator'
sys.path.insert(0, str(ROOT / 'tools'))
import check_ui_layout as layout  # noqa: E402


TRAJECTORY_SNAPSHOT = """
  local s=v172Snapshot()
  local points={}
  for i=1,8 do points[i]={100+i*10,0,200+i*10,false,'move'} end
  s.trajectories={{id=7,revision=4,points=points,groups={},mode='precise'}}
  layoutSnapshot=s
  Update({army=1,groups={},snapshot=s})
  psgControl('trajectory'):OnClick()
"""


class V173LayoutTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD173):
            self.harness = panel._ui_harness()
        self.lua = self.harness.lua

    def runlua(self, text):
        return self.lua.execute(text)

    def ev(self, text):
        # Lupa.eval accepts an expression; the layout probes below are small
        # statement blocks with an explicit return value.
        if '\n' in text and 'return ' in text:
            text = '(function() ' + text + ' end)()'
        return self.lua.eval(text)

    def load_trajectory(self):
        self.runlua(TRAJECTORY_SNAPSHOT)

    def test_four_squad_cells_are_two_by_two_with_two_spares(self):
        self.runlua('''
          local s=v172Snapshot()
          s.experimentalSuggest={pick=11,list={
            {id=11,kind='air',squads={2,3},distance={10,20},fits=true}},
            spare={5,6,7}}
          Update({army=1,groups={},snapshot=s})
          psgControl('experimental'):OnClick()
        ''')
        self.assertEqual(self.ev('''
          local n=0
          for _,c in ipairs(controls) do
            if c.psgName and string.find(c.psgName,'^experimental_squad_') and not c.hidden then n=n+1 end
          end
          return n
        '''), 4)
        self.assertIsNone(self.ev("psgControl('experimental_squad_5')"))
        self.assertEqual(self.ev('''
          local function title(button)
            for _,c in ipairs(controls) do
              if c.parent==button and type(c.text)=='string'
                and string.find(c.text,'^#') then return c.text end
            end
            return ''
          end
          return title(psgControl('experimental_squad_3'))..'|'
            ..title(psgControl('experimental_squad_4'))
        '''), '#5|#6')
        self.assertTrue(self.ev('''
          local a=psgControl('experimental_squad_1')
          local b=psgControl('experimental_squad_2')
          local c=psgControl('experimental_squad_3')
          local d=psgControl('experimental_squad_4')
          return a and b and c and d and a:Right()<=b:Left()
            and a:Bottom()<=c:Top() and c:Right()<=d:Left()
            and a:Width()==b:Width() and c:Width()==d:Width()
        '''))
        self.assertEqual([], render.overlaps(render.visible(self.harness)))

    def test_every_page_and_subtab_with_filled_snapshot_has_no_visible_overlap(self):
        self.runlua(TRAJECTORY_SNAPSHOT)
        self.runlua('''
          local s=layoutSnapshot
          s.experimentalSuggest={pick=11,list={
            {id=11,kind='air',squads={2,3},distance={10,20},fits=true}},
            spare={5,6,7}}
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=s})
        ''')
        for tab in ('groups', 'overview', 'squads', 'trajectory', 'experimental'):
            with self.subTest(tab=tab):
                render.click(self.harness, tab)
                rows = render.visible(self.harness)
                self.assertGreater(len(rows), 5)
                self.assertEqual([], render.overlaps(rows), tab)
        render.click(self.harness, 'trajectory')
        for subtab in ('points', 'groups'):
            with self.subTest(subtab=subtab):
                render.click(self.harness, 'trajectory_sub_' + subtab)
                rows = render.visible(self.harness)
                self.assertGreater(len(rows), 5)
                self.assertEqual([], render.overlaps(rows), subtab)

    def test_flat_slider_preserves_old_mock_list_api_and_fallback(self):
        self.load_trajectory()
        self.runlua('''
          local l=psgControl('trajectory_point_list')
          local t=psgControl('trajectory_point_list_slider')
          assert(l and l.rows and l.psgName=='trajectory_point_list'
            and l.psgHelpKey=='trajectory_point_list')
          assert(table.getn(l.rows)==8 and l.psgRowCount==8)
          assert(t and t.psgSlider and t.psgList==l and t.thumb)
          assert(not t.hidden and not t.thumb.hidden)
          assert(l.bar.hidden and l.arrow.hidden,'native chrome was resurrected')
          assert(l:Right()<=t:Left(),'flat track overlaps the ItemList rectangle')
          l:ScrollLines('Vert',1)
          assert(l.psgScrollTop==1,'old mock line scrolling regressed')
          l:ScrollSetTop('Vert',999)
          assert(l.psgScrollTop==5,'old mock maximum was not clamped')
          l:ScrollSetTop('Vert',-10)
          assert(l.psgScrollTop==0)
        ''')

    def test_native_like_itemlist_uses_row_scrolling_api(self):
        self.load_trajectory()
        self.runlua('''
          local l=psgControl('trajectory_point_list')
          function l:GetItemCount() return table.getn(self.rows) end
          function l:GetRowHeight() return 16 end
          function l:GetScrollValues() return 0,0,0,0 end
          function l:ScrollToBottom()
            self.bottomCalls=(self.bottomCalls or 0)+1
            self.nativeTop=math.max(0,table.getn(self.rows)-2)
          end
          function l:ShowItem(index)
            self.shownItem=index; self.nativeTop=index
          end
          l:ScrollLines('Vert',1)
          assert(l.psgScrollTop==1 and l.shownItem==1 and l.bottomCalls==1,
            'native-like line scrolling did not use ShowItem')
          l:ScrollPages('Vert',1)
          assert(l.psgScrollTop==3 and l.shownItem==3)
          l:ScrollSetTop('Vert',999)
          assert(l.psgScrollTop==6 and l.shownItem==6,'native-like maximum was not clamped')
          l:ScrollSetTop('Vert',-5)
          assert(l.psgScrollTop==0 and l.shownItem==0)
          assert(table.getn(l.rows)==8 and l.psgName=='trajectory_point_list'
            and l.psgHelpKey=='trajectory_point_list')
          l:HandleEvent({Type='WheelRotation',WheelRotation=-1})
          assert(l.psgScrollTop==1 and l.shownItem==1,
            'native-like wheel scrolling did not use ShowItem')
        ''')

    def test_wheel_track_paging_and_drag_repaint_slider(self):
        self.load_trajectory()
        self.runlua('''
          local l=psgControl('trajectory_point_list')
          local t=psgControl('trajectory_point_list_slider')
          assert(l:HandleEvent({Type='WheelRotation',WheelRotation=-1}))
          assert(l.psgScrollTop==1 and t.psgThumbTop>0,
            'list wheel did not move the flat thumb')
          t:HandleEvent({Type='WheelRotation',WheelRotation=1})
          assert(l.psgScrollTop==0 and t.psgThumbTop==0,
            'track wheel did not move back to the top')
          t:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseY=t.Bottom()+1})
          assert(l.psgScrollTop==3,'track press below the thumb did not page down')
          t:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseY=t.Top()-1})
          assert(l.psgScrollTop==0,'track press above the thumb did not page up')
          t:HandleEvent({Type='ButtonPress',Modifiers={Left=true},MouseY=t.thumb.Top()+1})
          assert(postedDragger,'thumb press did not post a dragger')
          postedDragger:OnMove(nil,t.Left()+2,t.Top()+t.Height()-2)
          assert(l.psgScrollTop==5 and t.psgThumbTop==37,
            'thumb drag did not clamp to the last row and repaint')
          postedDragger.Destroy=function(self) self.destroyed=true end
          postedDragger:OnRelease(postedDragger)
          assert(postedDragger.destroyed,'dragger was not released')
        ''')

    def test_hidden_subtab_and_closed_panel_do_not_repaint_slider(self):
        self.load_trajectory()
        self.runlua("psgControl('trajectory_sub_groups'):OnClick()")
        self.assertTrue(self.ev("psgControl('trajectory_point_list_slider').hidden"))
        self.assertTrue(self.ev("psgControl('trajectory_point_list_slider').thumb.hidden"))
        self.runlua("psgControl('trajectory_sub_points'):OnClick()")
        self.assertFalse(self.ev("psgControl('trajectory_point_list_slider').hidden"))
        self.runlua('''
          psgControl('auto_panel'):OnClick()
          Update({army=1,groups={},snapshot=layoutSnapshot})
        ''')
        self.assertTrue(self.ev("psgControl('trajectory_point_list').hidden"))
        self.assertTrue(self.ev("psgControl('trajectory_point_list_slider').hidden"))
        self.assertTrue(self.ev("psgControl('trajectory_point_list_slider').thumb.hidden"))
        self.runlua("psgControl('auto_panel'):OnClick()")
        self.assertFalse(self.ev("psgControl('trajectory_point_list_slider').hidden"))


class V173StaticLayoutTests(unittest.TestCase):
    def test_standalone_checker_accepts_the_current_panel(self):
        self.assertEqual([], layout.check(MOD173 / 'lua/ui.lua'))

    def test_waypoint_pool_does_not_invent_a_fourth_button(self):
        source = (MOD173 / 'lua/ui.lua').read_text(encoding='utf-8')
        block = dict(layout.page_blocks(source))['trajectory']
        buttons = [control for control in layout.rects(block)
                   if control['name'].startswith('button#')]
        self.assertEqual(3, len(buttons), buttons)


class V173SpareRuntimeTests(unittest.TestCase):
    def setUp(self):
        with patch.object(panel, 'MOD172', MOD173):
            self.harness = panel._runtime_harness()
        self.lua = self.harness.lua

    def test_sim_offers_exactly_two_spares(self):
        self.lua.execute('''
          rt.ExperimentalQualified=function()
            return {{id=11,kind='air',position={0,0,0}}}
          end
          rt.WaveSquads=function()
            return {
              {id=2,center={10,0,10},tier=1,aaTier=0,heavy={score=1}},
              {id=3,center={20,0,20},tier=1,aaTier=0,heavy={score=1}},
              {id=4,center={30,0,30},tier=1,aaTier=0,heavy={score=1}},
              {id=5,center={40,0,40},tier=1,aaTier=0,heavy={score=1}},
              {id=6,center={50,0,50},tier=1,aaTier=0,heavy={score=1}}}
          end
          rt.SquadFitsMerge=function() return true end
          local list,pick,reason,qualified,spare=rt:ExperimentalSuggest()
          assert(pick and table.getn(pick.squads)==2)
          assert(table.getn(spare)==2,'the sim must offer two, not three, spares')
          assert(spare[1]~=spare[2])
          for _,id in ipairs(pick.squads) do
            assert(spare[1]~=id and spare[2]~=id,'a picked squad was offered again')
          end
        ''')


if __name__ == '__main__':
    unittest.main()
