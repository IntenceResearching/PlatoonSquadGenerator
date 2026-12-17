"""v101: every producer's units gather at the group's single rally area.

Evidence game_28281854 (v100): factory rallies of one group were 30-60 units
apart; units from each factory settled at their own rally and never formed one
squad. v101 approaches and judges arrival against the group rally for all
producers. A unit from a helper factory whose own rally is far away is sent to
the group area and counts there.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-101/PlatoonSquadGenerator/lua/runtime.lua'


class GroupRally(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')
        production.ManagerProductionTests.prepare(self)
        self.runlua('''
          root.rally={50,0,50}; g.rally={50,0,50}
          g.template={{blueprint='tank',count=20}}; g.required={tank=20}
          f2=make(11,true); f2.rally={77,0,50}; f2.pos={80,0,50}
          g.units={}
          function member(producer,x,z,staged)
            local u=make(#g.units+100,false)
            u.pos={x,0,z}
            table.insert(g.units,{object=u,blueprint='tank',producer=producer,
              phase='held',staged=staged,tick=0,heldTick=0,lastTarget={50,0,50}})
            return u
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_units_from_two_factories_count_at_the_group_rally(self):
        self.runlua('''
          for i=1,7 do member(root,50+i*0.3,50,true) end
          for i=1,13 do member(f2,50+i*0.3,50,true) end
          rt:TickGroup(g)
        ''')
        text = self.ev("table.concat(logs,'\\n')")
        self.assertIn('ready=tank:20/20', text)
        self.assertNotIn('displaced_release', text)

    def test_helper_batch_is_sent_to_the_group_rally_not_its_own(self):
        self.runlua('''
          g.factories={{object=f2,rallyMarker=true}}
          g.lastStageAttempt=nil; g.stageRetryAt=nil
          for i=1,3 do member(f2,80,50,false) end
          rt.pathBudget=8
          rt:StageFactoryExit(g)
          target=calls[#calls][3]
          tx,tz=target[1],target[3]
        ''')
        tx = self.ev('tx'); tz = self.ev('tz')
        self.assertLess(abs(tx - 50), 20)
        self.assertLess(abs(tz - 50), 20)
        self.assertNotIn('rally_src=producer', self.ev("table.concat(logs,'\\n')"))


if __name__ == '__main__':
    unittest.main()
