"""Search diagnostics in the overview; Maui is mocked, not game-tested."""
import unittest
from unittest.mock import patch
import test_playtest_integration as integration
from test_v84_idle_retry_optin import OverlayPaths


class RallySearchUITests(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
        self.runlua('''
          selected={selectionFactory(30)}
          snap={id=3,entityId=30,revision=7,state='running',plans={},items={},route={},catalogue={},
                factories=1,sent=0,production={enabled=true,status='idle_search_no_candidates'}}
          groups={{id=3,rootEntityId=30,status='running',factories={}}}
          function redraw() Update({army=1,groups=groups,snapshot=snap}) end
          function findSearch()
            for _,list in ipairs(lists) do
              for _,line in ipairs(list.rows or {}) do
                if string.find(line,'Поиск rally:',1,true) then return line end
              end
            end
            return nil
          end
        ''')
    runlua = integration.PlaytestUITests.runlua

    def test_search_radius_and_observed_count_update(self):
        self.runlua('''
          snap.rallySearch={status='searching',radius=17,found=1,total=3}
          redraw(); local line=findSearch()
          assert(line and string.find(line,'R=17',1,true) and string.find(line,'расширение',1,true))
          assert(string.find(line,'учтено в круге 1/3',1,true))
          local sawProduction=false
          for _,list in ipairs(lists) do for _,row in ipairs(list.rows or {}) do
            if string.find(row,'кандидаты не найдены',1,true) then sawProduction=true end
          end end
          assert(sawProduction)
          snap.rallySearch={status='capped',radius=60,found=2,total=3}
          redraw(); line=findSearch()
          assert(string.find(line,'предел радиуса',1,true) and string.find(line,'2/3',1,true))
          snap.rallySearch={status='found',radius=8,found=3,total=3}
          redraw(); assert(string.find(findSearch(),'учтённый состав в круге',1,true))
          assert(table.getn(sent)==0)
        ''')

    def test_waiting_unknown_malformed_and_inactive_do_not_report_stale_counts(self):
        self.runlua('''
          snap.rallySearch={status='waiting_first_arrival',radius=5,found=2,total=3}
          redraw(); local line=findSearch()
          assert(string.find(line,'ждём первого прибытия',1,true) and not string.find(line,'2/3',1,true))
          snap.rallySearch={status='bogus',radius=0/0,found=1,total=2}
          redraw(); line=findSearch()
          assert(string.find(line,'данные неизвестны',1,true) and string.find(line,'R=?',1,true))
          assert(not string.find(line,'1/2',1,true))
          snap.rallySearch=nil; redraw(); assert(string.find(findSearch(),'не запущен',1,true))
          snap.production.enabled=false; redraw(); assert(findSearch()==nil)
        ''')


if __name__ == '__main__': unittest.main()
