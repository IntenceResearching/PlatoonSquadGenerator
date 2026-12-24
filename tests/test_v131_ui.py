"""v131: the panel. Maui is mocked; native layout still needs a game check."""
from pathlib import Path
from unittest.mock import patch
import unittest

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD131 = ROOT / 'experiments/rally-131/PlatoonSquadGenerator'


class Base(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua

    def setUp(self):
        with patch.object(integration, 'MOD', MOD131):
            integration.PlaytestUITests.setUp(self)


class AwaitingRowTests(Base):
    WAITS = '''
      function waiting(key,extra)
        local a={key=key,to='T3',helpers=0,units=7}; for k,v in pairs(extra or {}) do a[k]=v end
        Update({army=1,groups={{id=3,revision=7,rootLost=true,awaiting=a,rootEntityId=30,rootBlueprintId='factory',rootTier='T3',
            status='waiting',assistants=0,squads=1},{id=4,revision=2,rootEntityId=40,rootBlueprintId='factory',status='running',
            assistants=1,squads=1}},snapshot={id=1,state='running',plans={},items={},route={},catalogue={}}})
      end
    '''

    def test_both_buttons_are_only_in_a_waiting_row(self):
        self.runlua(self.WAITS + '''
          waiting('rebuild')
          assert(not row('group_assign_1').psgHidden and not row('group_remove_1').psgHidden)
          assert(row('group_assign_2').psgHidden and row('group_remove_2').psgHidden)
        ''')

    def test_remove_needs_two_separate_clicks(self):
        self.runlua(self.WAITS + '''
          waiting('rebuild'); local b=row('group_remove_1')
          b:OnClick(); overlay:OnFrame(0.1); b:OnClick(); assert(table.getn(sent)==0,'double click')
          overlay:OnFrame(1); b:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='disable' and sent[1].Args.groupId==3
            and sent[1].Args.expectedRevision==7)
          b:OnClick(); overlay:OnFrame(5); b:OnClick(); assert(table.getn(sent)==1,'an old question expires')
        ''')

    def test_assign_names_the_group_of_the_row(self):
        self.runlua(self.WAITS + '''
          waiting('released'); row('group_assign_1'):OnClick()
          assert(sent[1].Args.action=='assign_root' and sent[1].Args.groupId==3 and sent[1].Args.expectedRevision==7)
        ''')

    def test_every_reason_has_its_text(self):
        self.runlua(self.WAITS + '''
          local seen={}
          for _,key in ipairs({'choosing','scd','level','rebuild','released','transferred','gone'}) do
            waiting(key,{from='T1',missing='t3'})
            local text=nil
            for _,c in ipairs(controls or {}) do local t=c.text; if type(t)=='string' and string.find(t,'в отряде: 7',1,true) then text=t end end
            assert(text and not string.find(text,'awaiting_',1,true),key..' '..tostring(text)); assert(not seen[text],'same text'); seen[text]=true
            if key=='scd' then assert(string.find(text,'T1 → T3',1,true),text) end
          end
        ''')

    def test_an_open_waiting_group_sends_no_route_samples(self):
        self.runlua(self.WAITS + '''
          Update({army=1,groups={},snapshot={id=3,revision=7,rootLost=true,awaiting={key='rebuild',to='T3',units=2},state='waiting',
            entityId=30,plans={{items={{blueprint='tank',count=2}}}},items={},route={},catalogue={}}})
          for i=1,5 do overlay:OnFrame(1) end
          for _,m in ipairs(sent) do assert(m.Args.action~='native_route_observe') end
        ''')


if __name__ == '__main__':
    unittest.main()
