"""UI mock: selecting an observed blocker never issues a gameplay command."""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration


class OverlayPaths:
    def __truediv__(self, name):
        root = Path(__file__).resolve().parents[1]
        if name in ('lua/ui.lua', 'lua/localization.lua'):
            return root / 'experiments/rally-84/PlatoonSquadGenerator' / name
        return root / 'mods/current/PlatoonSquadGenerator' / name


class RallyBlockerUI(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua

    def test_selects_only_confirmed_owned_unit_without_sim_callback(self):
        self.runlua('''
          function GetUnitById(id) if id==103 then return selectionFactory(id) end end
          function SelectUnits(units) picked=units[1]:GetEntityId() end
          Update({army=1,snapshot={id=3,revision=7,tick=40,state='running',reason='dispatch_wait_member',
            rallyBlockers={tick=30,ids={103}},plans={},items={},route={},catalogue={}}})
          buttons['Сбор']:OnClick()
          local c=buttons['Выделить участника у rally']; assert(not c.hidden and not c.noHit)
          c:OnClick(); assert(picked==103 and table.getn(sent)==0)
        ''')

    def test_stale_wrong_owner_or_missing_unit_is_not_selected(self):
        for case in ('stale', 'foreign', 'missing', 'wrong_id', 'read_error', 'reason_changed'):
            with self.subTest(case=case):
                self.setUp()
                self.lua.globals().scenario=case
                self.runlua('''
                  function GetUnitById(id)
                    if scenario=='missing' then return nil end
                    if scenario=='read_error' then error('unavailable') end
                    return selectionFactory(scenario=='wrong_id' and id+1 or id,scenario=='foreign' and 2 or 1)
                  end
                  function SelectUnits() error('must not select') end
                  local age=scenario=='stale' and 40 or 10
                  Update({army=1,snapshot={id=3,revision=7,tick=50,state='running',reason=scenario=='reason_changed' and 'waiting_units' or 'dispatch_wait_member',
                    rallyBlockers={tick=50-age,ids={103}},plans={},items={},route={},catalogue={}}})
                  buttons['Сбор']:OnClick(); buttons['Выделить участника у rally']:OnClick()
                  assert(table.getn(sent)==0)
                ''')
