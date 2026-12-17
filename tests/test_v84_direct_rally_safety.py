"""Direct-rally policy, occupancy and expansion in isolated Lua mocks.

Screening is heuristic and these tests do not simulate engine pathing or Stop.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84DirectRallySafety(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          a=build(root,101); b=build(root,102)
          blocker=make(900,false); blocker.pos={50,0,50}; blocker.q={{commandType=25}}
          savedQueue=blocker.q; world={a,b,blocker}; queries={}
          function GetUnitsInRect(x1,z1,x2,z2)
            table.insert(queries,{tick=now,x=(x1+x2)/2,z=(z1+z2)/2})
            local result={}
            for _,u in ipairs(world) do
              local p=u.pos
              if p[1]>=x1 and p[1]<=x2 and p[3]>=z1 and p[3]<=z2 then table.insert(result,u) end
            end
            return result
          end
          function untouched()
            assert(blocker.q==savedQueue and blocker.q[1].commandType==25)
            for _,u in ipairs(cleared) do assert(u~=blocker) end
            for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=blocker) end end
          end
          function exactQuery(x,z)
            assert(table.getn(queries)>0)
            for _,q in ipairs(queries) do assert(math.abs(q.x-x)<0.0001 and math.abs(q.z-z)<0.0001) end
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_blocked_exact_rally_waits_without_detouring_then_recovers(self):
        self.runlua('''
          -- Structures still block; mobile neighbours are separately tested.
          blocker.structure=true; blocker.mobile=false
          -- A free square elsewhere is irrelevant to the direct-rally policy.
          now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==0 and not a.moveTo and not b.moveTo and not g.fault)
          exactQuery(50,50); untouched()
          for t=31,90 do now=t; rt:Tick() end
          assert(g.sent==0 and table.getn(calls)==0 and not a.moveTo and not b.moveTo)
          exactQuery(50,50); untouched()
          -- The external player moves their unit; no mod order is simulated.
          blocker.pos={90,0,90}; now=120; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and a.moveTo and b.moveTo)
          assert(calls[1][1]=='move' and table.getn(calls[1][2])==2)
          assert(a.moveTo[1]==50 and a.moveTo[3]==50); untouched()
          drive(a); drive(b); now=124; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)
          assert(table.getn(calls)==3 and calls[2][1]=='move' and calls[3][1]=='patrol')
          exactQuery(50,50); untouched()
        ''')

    def test_new_blocker_at_rally_prevents_dispatch_until_external_clearance(self):
        self.runlua('''
          blocker.structure=true; blocker.mobile=false
          blocker.pos={90,0,90}; now=30; rt:Tick()
          assert(a.moveTo and b.moveTo and table.getn(calls)==1 and g.sent==0)
          drive(a); drive(b); blocker.pos={50,0,50}; now=34; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and not g.fault); untouched()
          for t=35,90 do now=t; rt:Tick() end
          assert(g.sent==0 and table.getn(calls)==1); untouched()
          blocker.pos={90,0,90}; now=124; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==3 and not g.fault)
          exactQuery(50,50); untouched()
        ''')

    def test_expansion_allows_exact_rally_inside_new_rectangle(self):
        self.runlua('''
          root.pos={256.5,0,99.5}; root.rally={239.864,0,89.285}
          g.rally={239.864,0,89.285}; g.nativeRally={239.864,0,89.285}
          a.pos={266.5,0,99.5}; b.pos={267.5,0,99.5}; blocker.pos={400,0,400}
          ScenarioInfo.MapData={PlayableRect={245,80,270,110}}
          ScenarioInfo.PlayableArea={24,60,360,184}
          now=30; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==0 and table.getn(queries)==0 and not g.fault)
          ScenarioInfo.MapData.PlayableRect={24,60,360,184}
          now=60; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1 and a.moveTo and b.moveTo and not g.fault)
          assert(a.moveTo[1]==239.864 and a.moveTo[3]==89.285)
          assert(table.getn(calls[1][2])==2); exactQuery(239.864,89.285); untouched()
          drive(a); drive(b); now=64; rt:Tick()
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)
          assert(table.getn(calls)==3 and calls[2][3][1]==100 and calls[3][3][1]==120)
          exactQuery(239.864,89.285); untouched()
        ''')


if __name__ == '__main__':
    unittest.main()
