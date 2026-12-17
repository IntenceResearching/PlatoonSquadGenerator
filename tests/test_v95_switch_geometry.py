"""v95: the switches stay inside the manager and never print raw keys.

The player's screenshots of v93 showed two real defects: the groups-page width
was ignored when placing the list-repeat switch (it hung over the map) and a
snapshot without a group printed the localization key itself ("production",
"idle_retry"). These checks pin geometry and labels, because the mock cannot
draw the real thing but does model control bounds.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-95/PlatoonSquadGenerator'


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class SwitchGeometry(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    GROUPS = "'Повтор списка'"

    def test_groups_switches_stay_inside_the_page(self):
        self.runlua('''
          local names={'Автопроизводство','Повтор Move','Повтор списка'}
          for _,name in ipairs(names) do
            local c=buttons[name]
            assert(c, 'missing switch '..name)
            assert(c.parent, 'switch without parent '..name)
            assert(c.Right()<=c.parent.Right()+1,
              name..' hangs outside the page: '..c.Right()..' > '..c.parent.Right())
            assert(c.Left()>=c.parent.Left()-1, name..' starts left of the page')
            assert(c.Top()>=c.parent.Top()-1, name..' starts above the page')
          end
        ''')

    def test_no_raw_localization_keys_on_screen(self):
        self.runlua('''
          -- A snapshot without a group used to render the raw stem as text.
          Update({army=1,snapshot={state='none',step='step_configure',route={},items={}}})
          selected={}; overlay:OnFrame(.4)
          local names={'Автопроизводство','Повтор Move','Повтор списка'}
          for _,name in ipairs(names) do
            local c=buttons[name]
            local text=c.label and c.label.text or ''
            assert(text~='production' and text~='idle_retry' and text~='cycle_list',
              'raw key on screen: '..text)
            assert(text~='', name..' lost its label without a group')
          end
        ''')

    def test_editor_row_has_four_switches_sized_to_the_page(self):
        self.runlua('''
          buttons['Составы']:OnClick()
          local move=buttons['Move-приказ']
          assert(move, 'missing editor switch')
          local page=move.parent
          local row=move.Top()
          local n=0
          for _,c in ipairs(controls) do
            if c.parent==page and c.Top()==row and c.Width()>0 then n=n+1 end
          end
          assert(n==4, 'the editor row must hold four switches, got '..n)
          for _,c in ipairs(controls) do
            if c.parent==page and c.Top()==row and c.Width()>0 then
              assert(c.Right()<=page.Right()+1, 'switch wider than the editor page')
              assert(c.Bottom()<=page.Bottom()+1, 'switch below the editor page')
            end
          end
        ''')

    def test_narrow_window_keeps_the_switches_on_the_groups_page_only(self):
        self.fixture_width = 600
        self.setUp()
        self.runlua('''
          assert(buttons['Автопроизводство'] and buttons['Повтор Move'] and buttons['Повтор списка'])
          local c=buttons['Повтор списка']
          assert(c.Right()<=c.parent.Right()+1, 'narrow groups switch outside the page')
        ''')

    def test_message_block_is_back_at_the_bottom(self):
        self.runlua('''
          for _,c in ipairs(controls) do
            assert(c.color~='ee0a0e14', 'the message overlay must be gone')
          end
          -- The first message is written at the bottom block, below the pages.
          local found=false
          for _,c in ipairs(controls) do
            if c.text and string.find(c.text,'фабрику',1,true) then found=true end
          end
          assert(found, 'startup message must still be shown')
        ''')


if __name__ == '__main__':
    unittest.main()
