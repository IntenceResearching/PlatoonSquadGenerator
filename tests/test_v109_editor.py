"""v109 editor save path: the draft group is authority, not the live selection.

Regression for playtest 28292236: the Squad Editor showed G#1 while the periodic
snapshot followed whatever unit was selected. `plans_save` was addressed to that
snapshot and additionally required the selection to be the group's factory, so a
valid draft was refused with "selection does not match the draft group".
"""
from pathlib import Path
from unittest.mock import patch
import unittest

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-109/PlatoonSquadGenerator'

GROUP_1 = ('{ {id=1,rootEntityId=10,status="running",factories={ {entityId=10},{entityId=11} }},'
           ' {id=2,rootEntityId=20,status="running",factories={ {entityId=20} }} }')

SNAPSHOT_1 = ("{id=1,entityId=10,state='running',revision=7,influenceMode='green',"
              "influenceRevision=1,items={},route={},plans={},catalogue={'tank'},"
              "production={enabled=false},total=0}")

SNAPSHOT_2 = ("{id=2,entityId=20,state='running',revision=3,influenceMode='green',"
              "influenceRevision=1,items={},route={},plans={},catalogue={'tank'},"
              "production={enabled=false},total=0}")


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua', 'lua/chain_diagnostics.lua',
                    'lua/perf.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class EditorSaveTests(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def open_editor(self, snapshot=SNAPSHOT_1):
        """Open G#1 in the Squad Editor and add one unit to the draft."""
        self.runlua('''
          Update({army=1,groups=%s,snapshot=%s})
          buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick()
          buttons['unit_slot_1']:OnClick()
        ''' % (GROUP_1, snapshot))

    def test_save_is_addressed_to_the_draft_group_not_to_the_live_snapshot(self):
        self.open_editor()
        self.runlua('''
          -- the player clicks another factory; the periodic snapshot moves to G#2
          selected={selectionFactory(20,1,'UEF')}
          Update({army=1,groups=%s,snapshot=%s})
          assert(table.getn(sent)==0)
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1,'the save was refused after the snapshot moved')
          assert(sent[1].Args.action=='plans_save')
          assert(sent[1].Args.groupId==1,'save addressed group '..tostring(sent[1].Args.groupId))
        ''' % (GROUP_1, SNAPSHOT_2))

    def test_no_group_snapshot_keeps_the_open_editor(self):
        self.open_editor()
        self.runlua('''
          -- clicking a unit that belongs to no group answers state='none'
          selected={}
          Update({army=1,groups=%s,
            snapshot={state='none',step='step_configure',route={},items={},autoScan='off',
              influenceMode='green',influenceRevision=2}})
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1,'a state=none snapshot stopped the save')
          assert(sent[1].Args.groupId==1,'save addressed group '..tostring(sent[1].Args.groupId))
        ''' % GROUP_1)

    def test_foreign_selection_is_logged_but_does_not_block_the_save(self):
        self.open_editor()
        self.runlua('''
          selected={selectionFactory(99,1,'UEF')}
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1,'a foreign selection blocked a valid save')
          assert(sent[1].Args.groupId==1)
          assert(sent[1].Args.editorEntityId==nil,'foreign entity was sent as provenance')
          local found=false
          for _,text in ipairs(messages) do
            if string.find(text,'selection_ignored',1,true) then found=true end
          end
          assert(found,'the ignored selection was not logged')
        ''')

    def test_matching_guard_selection_still_sends_provenance(self):
        self.open_editor()
        self.runlua('''
          selected={selectionFactory(11,1,'UEF')}   -- a Guard assistant of G#1
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1)
          assert(sent[1].Args.editorEntityId==11,'assistant provenance was dropped')
        ''')


if __name__ == '__main__':
    unittest.main()
