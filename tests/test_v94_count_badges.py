"""v94: the count badge over an icon exists only when it backs a number.

Player report: the dark square above the unit icon stayed visible with no
number on it, hiding the unit art (light icons especially). The badge now
follows its own text: no number, no badge.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-94/PlatoonSquadGenerator'
BADGE = 'cc0a0e14'


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class CountBadges(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def badges(self):
        # A hidden badge is painted fully transparent, so counting controls that
        # carry the badge colour counts exactly the visible ones.
        return int(self.ev('''(function()
            local n=0
            for _,c in ipairs(controls) do
              if c.color=='%s' and not c.hidden then n=n+1 end
            end
            return n
          end)()''' % BADGE))

    def test_no_badges_while_the_squad_is_empty(self):
        self.runlua("buttons['Составы']:OnClick(); selected={}; overlay:OnFrame(.4)")
        self.assertEqual(self.badges(), 0, 'empty squad must not show any count badge')

    def test_a_counted_unit_gets_a_visible_badge(self):
        self.runlua('''
          buttons['Составы']:OnClick()
          local s={id=1,entityId=10,revision=3,state='running',cycleList=true,
            retryIdleMoves=true,production={enabled=false},
            plans={{items={{blueprint='tank',count=3}},repeats=1,formation='GrowthFormation'}},
            planIndex=1,items={},catalogue={'tank','scout','engineer'},route={}}
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot=s})
          selected={}; overlay:OnFrame(.4)
        ''')
        # Exactly two: the catalogue cell of the counted unit and its icon on
        # the plan card. Every other icon keeps a clean, unobstructed picture.
        self.assertEqual(self.badges(), 2, 'only icons with a number carry a badge')


if __name__ == '__main__':
    unittest.main()
