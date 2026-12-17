"""v96: the editor must not carry a second copy of the power switch.

The player's screenshot of v95 showed «Автособрать ВКЛ» twice on one screen:
once in the editor header, once in the row I added under the formation buttons.
The header already is the «Автосбор Отрядов» switch, so the row only repeats
production, Move and the list repeat.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-96/PlatoonSquadGenerator'


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class EditorRow(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def test_power_switch_exists_once_on_the_editor(self):
        self.runlua('''
          buttons['Составы']:OnClick()
          local page=buttons['Move-приказ'].parent
          -- The header switch is the only power control; the row must not add
          -- a copy (the player photographed two on one screen). The header
          -- lives on the panel, so it is simply not inside the editor page.
          local header=0
          for name in pairs(buttons) do
            if string.find(name,'Автоотряд',1,true) then header=header+1 end
          end
          assert(header==1, 'expected one power switch in the registry, got '..header)
          local row=buttons['Move-приказ'].Top()
          for name,c in pairs(buttons) do
            if c.parent==page and c.Top()==row then
              assert(not string.find(name,'Автоотряд',1,true),
                'power duplicated inside the editor row: '..name)
            end
          end
        ''')

    def test_row_holds_production_move_and_list_repeat(self):
        self.runlua('''
          buttons['Составы']:OnClick()
          local move=buttons['Move-приказ']
          local page=move.parent
          local row=move.Top()
          local n=0
          for _,c in ipairs(controls) do
            if c.parent==page and c.Top()==row and c.Width()>0 then n=n+1 end
          end
          assert(n==3, 'the editor row must hold three switches, got '..n)
          for _,c in ipairs(controls) do
            if c.parent==page and c.Top()==row and c.Width()>0 then
              assert(c.Right()<=page.Right()+1, 'switch wider than the editor page')
              assert(c.Bottom()<=page.Bottom()+1, 'switch below the editor page')
            end
          end
        ''')

    def test_groups_page_keeps_its_three_switches(self):
        self.runlua('''
          local names={'Автопроизводство','Повтор Move','Повтор списка'}
          for _,name in ipairs(names) do
            local c=buttons[name]
            assert(c, 'missing groups switch '..name)
            assert(c.Right()<=c.parent.Right()+1, name..' outside the groups page')
          end
          -- Groups never had a power switch: the header carries it.
          for _,c in ipairs(controls) do
            assert(not (c.parent==buttons['Автопроизводство'].parent and c.label and c.label.text
              and string.find(c.label.text,'Автособр',1,true)),
              'the groups page must not grow a power switch')
          end
        ''')


if __name__ == '__main__':
    unittest.main()
