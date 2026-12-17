"""Manager displays the actual root-check stage, without claiming a cause."""
import unittest
from unittest.mock import patch
import test_playtest_integration as integration
from test_v84_idle_retry_optin import OverlayPaths


class RootCheckUITests(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua

    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
        self.runlua('''
          g={id=3,revision=7,rootLost=true,status='fault',rootEntityId=30,
             rootBlueprintId='factory',assistants=0,squads=0}
          s={id=3,revision=7,rootLost=true,state='fault',entityId=0,
             plans={},items={},route={},catalogue={},factories=0,sent=0,
             production={enabled=true,status='root_check_wait'}}
          function draw() Update({army=1,groups={g},snapshot=s}) end
          function hasRow(text)
            for _,list in ipairs(lists) do for _,value in ipairs(list.rows or {}) do
              if string.find(value,text,1,true) then return true end
            end end
            return false
          end
          function hasLabel(text)
            for _,c in ipairs(controls) do
              if type(c.text)=='string' and string.find(c.text,text,1,true) then return true end
            end
            return false
          end
        ''')

    def test_each_stage_is_translated_in_manager_and_summary(self):
        cases = {
            'object_missing': 'Объект завода: отсутствует',
            'dead_read_error': 'не удалось прочитать состояние жизни',
            'dead_confirmed': 'подтверждено уничтожение',
            'dead_unknown': 'неизвестный формат состояния жизни',
            'owner_read_error': 'Армия завода: ошибка чтения',
            'owner_unknown': 'Армия завода: неизвестный формат',
            'owner_changed': 'Армия завода: владелец изменился',
            'id_read_error': 'ID завода: ошибка чтения',
            'id_type': 'ID завода: неподдерживаемый формат',
            'blueprint_read_error': 'Blueprint завода: ошибка чтения',
            'blueprint_type': 'Blueprint завода: неподдерживаемый формат',
        }
        for reason, text in cases.items():
            with self.subTest(reason=reason):
                self.lua.globals().reason = reason
                self.lua.globals().expected = text
                self.runlua('''
                  g.rootCheckReason=reason; s.rootCheckReason=reason
                  g.rootCheckDetail='string'; s.rootCheckDetail='string'; draw()
                  assert(hasRow(expected) and hasLabel(expected))
                  assert(hasRow('новые приказы приостановлены'))
                  assert(hasRow('заявки сохранены') and table.getn(sent)==0)
                ''')

    def test_guard_fault_shows_recorded_stage_instead_of_generic_error(self):
        self.runlua('''
          g.rootLost=false; g.fault='factory_or_guard_changed'; g.guardCheckReason='root_guarding'
          s.rootLost=false; s.fault='factory_or_guard_changed'; s.guardCheckReason='root_guarding'
          s.faultRoot=true; s.faultFactory=30; s.entityId=30; draw()
          assert(hasRow('главный завод защищает другой объект'))
          assert(hasLabel('главный завод защищает другой объект'))
          assert(table.getn(sent)==0)
        ''')

    def test_unknown_failure_does_not_claim_owner_changed_or_destroyed(self):
        self.runlua('''
          g.rootCheckReason='new_reason'; s.rootCheckReason='new_reason'; draw()
          assert(hasRow('причина неизвестна'))
          assert(not hasRow('подтверждено уничтожение') and not hasRow('владелец изменился'))
        ''')


if __name__ == '__main__': unittest.main()
