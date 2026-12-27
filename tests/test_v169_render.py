"""v169: панель обязана открываться и переключать вкладки без ошибок.

Жалоба владельца (снимок 2026-12-27): вкладка «Траектория» отвечала «Ошибка кнопки:
Траектория», а на панели оказались **все страницы сразу** — список групп, редактор
составов и «Траектория» друг на друге.

Причина: в v167 геометрия ячеек отрядов стала однострочной (чтобы `check_ui_layout.py`
видел прямоугольники), а подписи продолжали читать локальную `w`, которой больше не
было. `w` стала глобальной и равной nil, и вся страница падала на **создании**:
`attempt to perform arithmetic on global 'w'`. Сборка панели обрывалась, `S.Render` не
доопределялся до конца, поэтому видимыми остались все страницы.

Урок: чтение координат из текста не запускает код. Этот файл запускает: стенд
`test_playtest_integration` поднимает настоящий `ui.lua` на заглушках Maui.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_playtest_integration as integration  # noqa: E402

NEWEST = ROOT / 'experiments/rally-169/PlatoonSquadGenerator'
BROKEN = ROOT / 'experiments/rally-168/PlatoonSquadGenerator'

TABS = ('groups', 'overview', 'squads', 'trajectory')
SUBTABS = ('points', 'groups', 'zone', 'pick')


def boot(module):
    """Start the panel from `module/lua/ui.lua` on the Maui stubs."""

    class Boot(integration.PlaytestUITests):
        runTest = lambda self: None

    with patch.object(integration, 'MOD', module):
        instance = Boot('runTest')
        instance.setUp()
    return instance


class TheShippedPanelBuilds(unittest.TestCase):
    def setUp(self):
        self.ui = boot(NEWEST)

    def click(self, name):
        self.ui.runlua(
            "for _,c in ipairs(controls) do if c.psgName=='%s' then c:OnClick() end end" % name)

    def test_every_tab_opens(self):
        for tab in TABS:
            self.click(tab)          # a throw here fails the test with its own message

    def test_every_trajectory_subtab_opens(self):
        self.click('trajectory')
        for sub in SUBTABS:
            self.click('trajectory_sub_' + sub)

    def test_other_pages_are_hidden_again(self):
        """The symptom of the crash: every page visible at once."""
        self.click('trajectory')
        state = self.ui.runlua("""
          local out={}
          local function byName(name)
            for _,c in ipairs(controls) do if c.psgName==name then return c end end
          end
          local function byKey(key)
            for _,c in ipairs(controls) do if c.psgHelpKey==key then return c end end
          end
          local groups=byName('command_open')
          local points=byKey('trajectory_point_list')
          local strip=byKey('trajectory_pick_strip')
          out[#out+1]='groups_hidden='..tostring(groups and groups.hidden)
          out[#out+1]='points_hidden='..tostring(points and points.hidden)
          out[#out+1]='strip_hidden='..tostring(strip and strip.hidden)
          return table.concat(out,',')""")
        text = ','.join(state.values()) if isinstance(state, dict) else str(state)
        self.assertIn('groups_hidden=true', text, 'the group list of another page is hidden')
        self.assertIn('points_hidden=false', text, 'the active page is visible')
        # The picker belongs to its own sub-tab, and Points is the default one.
        self.assertIn('strip_hidden=true', text)

    def test_the_picker_rows_are_hidden_outside_their_sub_tab(self):
        self.click('trajectory')
        self.click('trajectory_sub_points')
        state = self.ui.runlua("""
          local out={}
          for _,c in ipairs(controls) do
            if c.psgHelpKey=='trajectory_pick_strip' then out[#out+1]=tostring(c.hidden) end
          end
          return table.concat(out,',')""")
        text = ','.join(state.values()) if isinstance(state, dict) else str(state)
        self.assertEqual('true', text, 'the picker strip is off while Points is active')


SNAPSHOT = """
  local snap={}
  snap.id=1; snap.entityId=10; snap.revision=3; snap.state='running'
  snap.production={enabled=true}
  snap.influenceMode='yellow'; snap.influenceRevision=2
  snap.controlOn=true; snap.controlRevision=1
  snap.plans={}; snap.items={}; snap.route={}; snap.catalogue={}; snap.cycleList=true
  snap.trajectoryOn=true; snap.trajectoryRevision=4
  snap.trajectories={{id=1,revision=2,mode='precise',points={{600,0,700}},
    filter={air=false,sea=false,land=true},groups={}}}
  snap.experimentals={}; snap.experimentalMerges={}; snap.sacu={joined=0,walking=0}
  snap.experimentalZone={shape='circle',radius=120,placed=true,x=600,z=700,
    revision=1,wave=true,take=2,formation='AttackFormation'}
  snap.experimentalSuggest={pick=7,spare={3,4,5},list={
    {id=7,kind='land',fits=true,squads={1,2},distance={10,20}},
    {id=8,kind='air',fits=false,squads={},distance={40,50}}}}
  Update({army=1,groups={},snapshot=snap})
"""


class ThePanelRendersWithData(unittest.TestCase):
    """The page is drawn, not just built: a filled snapshot goes through every sub-tab."""

    def setUp(self):
        self.ui = boot(NEWEST)
        self.ui.runlua(SNAPSHOT)
        self.click('trajectory')

    def click(self, name):
        self.ui.runlua(
            "for _,c in ipairs(controls) do if c.psgName=='%s' then c:OnClick() end end" % name)

    def test_every_subtab_renders_filled_data(self):
        for sub in SUBTABS:
            self.click('trajectory_sub_' + sub)

    def test_the_picker_fills_five_cells_and_the_strip(self):
        self.click('trajectory_sub_pick')
        state = self.ui.runlua("""
          local out={}
          local shown=0
          for _,c in ipairs(controls) do
            if c.psgName and string.find(c.psgName,'^experimental_squad_') then
              if not c.hidden then shown=shown+1 end
            end
          end
          local strip=nil
          for _,c in ipairs(controls) do if c.psgHelpKey=='trajectory_pick_strip' then strip=c end end
          out[#out+1]='cells='..shown
          out[#out+1]='rows='..tostring(strip and #(strip.rows or {}) or 0)
          return table.concat(out,',')""")
        text = ','.join(state.values()) if isinstance(state, dict) else str(state)
        self.assertIn('cells=5', text, 'two squads of the pick plus three spare cells')
        self.assertGreaterEqual(int(text.split('rows=')[1]), 1, 'the strip names the pick')


class TheCrashWouldBeCaught(unittest.TestCase):
    """"The guard has to fail on the build the player got."""

    def test_v168_builds_with_the_nil_cell_width(self):
        with self.assertRaises(Exception) as caught:
            boot(BROKEN)
        self.assertIn("arithmetic on global 'w'", str(caught.exception))


if __name__ == '__main__':
    unittest.main()
