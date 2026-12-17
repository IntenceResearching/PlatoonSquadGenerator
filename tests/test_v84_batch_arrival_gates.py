"""Direct rally mocks: submission and simulated arrival are distinct."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84BatchArrivalGates(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=3}},repeats=1}},true))
          function GetUnitsInRect() return nil end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_incomplete_batch_and_final_member_wait_for_observed_arrival(self):
        self.runlua('''
          a=build(root,101); b=build(root,102); now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and table.getn(calls[1][2])==2)
          assert(calls[1][2][1]==a and calls[1][2][2]==b)
          now=60; rt:Tick(); assert(g.sent==0 and table.getn(calls)==1)
          drive(a); drive(b); now=64; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and g.units[1].staged and g.units[2].staged)
          c=build(root,103); now=90; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==2 and calls[2][2][1]==c and table.getn(calls[2][2])==1)
          -- Position alone is insufficient while the issued Move remains queued.
          c.pos={c.moveTo[1],c.moveTo[2],c.moveTo[3]}; now=91; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==2 and table.getn(c.q)>0)
          drive(c); now=94; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0 and table.getn(calls)==4)
          for i=3,4 do
            assert(table.getn(calls[i][2])==3 and calls[i][2][1]==a and calls[i][2][2]==b and calls[i][2][3]==c)
          end
          assert(calls[3][1]=='move' and calls[3][3][1]==100)
          assert(calls[4][1]=='patrol' and calls[4][3][1]==120)
        ''')


if __name__ == '__main__': unittest.main()
