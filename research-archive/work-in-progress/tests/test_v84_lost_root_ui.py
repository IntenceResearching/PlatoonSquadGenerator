"""Mock UI checks for read-only removal of v84 groups with a lost root."""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration


class OverlayPaths:
    def __truediv__(self, name):
        root = Path(__file__).resolve().parents[1]
        if name == 'lua/ui.lua':
            return root / 'experiments/rally-84/PlatoonSquadGenerator' / name
        return root / 'mods/current/PlatoonSquadGenerator' / name


class V84LostRootUITests(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua

    def test_lost_group_open_does_not_select_or_follow_other_factory_then_can_remove(self):
        self.runlua('''
          selected={selectionFactory(90)}
          function GetUnitById(id) error('must not look up a lost root') end
          function SelectUnits() error('must not change selection') end
          Update({army=1,groups={{id=3,revision=7,rootLost=true,rootEntityId=30,
              rootBlueprintId='factory',status='fault',assistants=0,squads=1}},
              snapshot={id=1,state='running',plans={},items={},route={},catalogue={}}})
          row('group_slot_1'):OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='group_open' and sent[1].Args.groupId==3)
          Update({army=1,message={key='opened',args={3}},snapshot={id=3,revision=7,rootLost=true,
              state='fault',entityId=0,plans={},items={},route={},catalogue={}}})
          overlay:OnFrame(1); assert(table.getn(sent)==1 and selected[1]:GetEntityId()==90)
          buttons['Группы']:OnClick()
          buttons['Удалить текущую группу']:OnClick(); assert(table.getn(sent)==1)
          overlay:OnFrame(0.5)
          buttons['Удалить текущую группу']:OnClick()
          assert(table.getn(sent)==2 and sent[2].Args.action=='disable'
              and sent[2].Args.groupId==3 and sent[2].Args.expectedRevision==7)
        ''')

    def test_unexpected_missing_live_root_remains_non_selectable(self):
        self.runlua('''
          function GetUnitById(id) return nil end
          function SelectUnits() error('must not select') end
          Update({army=1,groups={{id=3,rootEntityId=30,status='running',assistants=0,squads=0}}})
          row('group_slot_1'):OnClick(); assert(table.getn(sent)==0)
        ''')
