"""Air/ground occupancy contract in the v84 mock, not engine collision proof."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84AirOccupancyTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          world={}; reads=0
          function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; local result={}
            for _,u in ipairs(world) do
              local p=u.pos
              if p[1]>=x1 and p[1]<=x2 and p[3]>=z1 and p[3]<=z2 then table.insert(result,u) end
            end
            return result
          end
          a=build(root,101); b=build(root,102)
          obstacle=make(900,false); obstacle.pos={50,0,50}
          obstacle.q={{commandType=25}}; originalQueue=obstacle.q
          function untouched()
            assert(obstacle.q==originalQueue and obstacle.q[1].commandType==25)
            for _,u in ipairs(cleared) do assert(u~=obstacle) end
            for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=obstacle) end end
          end
          function airSquad() a.air=true; a.land=false; b.air=true; b.land=false end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_air_approaches_and_dispatches_over_ground_mobile(self):
        self.runlua('''
          airSquad(); world={a,b,obstacle}
          now=30; rt:Tick()
          assert(reads>0 and not g.fault and g.sent==0)
          assert(a.moveTo and b.moveTo and table.getn(calls)==1)
          assert(calls[1][1]=='move' and table.getn(calls[1][2])==2)
          assert(calls[1][3][1]==50 and calls[1][3][3]==50)
          untouched(); drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)
          assert(table.getn(calls)==3 and calls[2][1]=='move' and calls[3][1]=='patrol')
          assert(calls[2][3][1]==100 and calls[3][3][1]==120)
          untouched()
        ''')

    def test_ground_mobile_does_not_block_and_is_not_commanded(self):
        self.runlua('''
          world={a,b,obstacle}; now=30; rt:Tick()
          assert(reads>0 and g.sent==0 and not g.fault and table.getn(calls)==1)
          assert(a.moveTo and b.moveTo); untouched()
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(calls)==3); untouched()
        ''')

    def test_structure_blocks_air_squad_until_removed(self):
        self.runlua('''
          airSquad(); obstacle.mobile=false; obstacle.land=false; obstacle.structure=true
          world={a,b,obstacle}; now=30; rt:Tick()
          assert(reads>0 and g.sent==0 and not g.fault and table.getn(calls)==0)
          assert(not a.moveTo and not b.moveTo); untouched()
          obstacle.pos={90,0,90}; now=60; rt:Tick()
          assert(a.moveTo and b.moveTo and g.sent==0); untouched()
          drive(a); drive(b); now=64; rt:Tick()
          assert(g.sent==1 and not g.fault); untouched()
        ''')

    def test_air_mobile_entering_during_approach_is_not_commanded(self):
        self.runlua('''
          airSquad(); world={a,b}; now=30; rt:Tick()
          assert(reads>0 and a.moveTo and b.moveTo and table.getn(calls)==1)
          obstacle.air=true; obstacle.land=false; table.insert(world,obstacle)
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==3 and not g.fault); untouched()
        ''')

    def test_air_mobile_does_not_block_air_squad_and_is_not_commanded(self):
        self.runlua('''
          airSquad(); obstacle.air=true; obstacle.land=false; world={a,b,obstacle}
          now=30; rt:Tick()
          assert(reads>0 and g.sent==0 and not g.fault and table.getn(calls)==1)
          assert(a.moveTo and b.moveTo); untouched()
          drive(a); drive(b); now=34; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(calls)==3); untouched()
        ''')


if __name__ == '__main__':
    unittest.main()
