"""v89: one approach in flight per group, ring targets sized by the batch.

Game 28281071 issued 17 separate formation moves to the *same* rally
coordinate, one small batch at a time, while the previous batch was still
standing there. These tests pin the two v89 changes: the next batch waits for
the batch in flight, and it is aimed at a different point close to the rally.
They prove code paths only; the engine behaviour still needs a game log.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = (Path(__file__).resolve().parents[1]
           / 'experiments/rally-89/PlatoonSquadGenerator/lua/runtime.lua')


class V89ApproachBatches(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true))
          function GetUnitsInRect() return nil end
          agents={}
          for i=1,20 do
            agents[i]=build(root,1000+i); agents[i].pos={30,0,20+i}
          end
          function logContains(needle)
            for _,s in ipairs(logs) do
              if string.find(tostring(s),needle,1,true) then return true end
            end
            return false
          end
          function logCount(needle)
            local n=0
            for _,s in ipairs(logs) do
              if string.find(tostring(s),needle,1,true) then n=n+1 end
            end
            return n
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_next_batch_waits_while_a_batch_is_in_flight(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1, 'first batch must be issued')
          assert(table.getn(calls[1][2])==8, 'batch stays at STAGE_MAX_BATCH')
          assert(g.sent==0)
          local first=calls[1][3]
          -- The first batch has not moved yet: no second order may go out.
          now=33; rt:Tick()
          assert(table.getn(calls)==1, 'no second move while the batch is in flight')
          now=36; rt:Tick()
          assert(table.getn(calls)==1, 'still one move: units are standing on the target')
          assert(logCount('approach_in_flight')>=1)
          -- Only after the batch is on the spot does the next one start.
          for i=1,8 do drive(agents[i]) end
          now=39; rt:Tick()
          assert(table.getn(calls)==2, 'second batch issued after the first arrived')
          local second=calls[2][3]
          local dx,dz=second[1]-first[1],second[3]-first[3]
          local d=math.sqrt(dx*dx+dz*dz)
          assert(d>1, 'second batch must not reuse the first coordinate')
          assert(d<=36, 'ring point stays near the rally')
        ''')

    def test_ring_point_follows_batch_footprint_and_stays_near_rally(self):
        self.runlua('''
          now=30; rt:Tick()
          local p=calls[1][3]
          -- Effective rally: the mock sets it through the rally action.
          local rally=g.rally
          local dx,dz=p[1]-rally[1],p[3]-rally[3]
          local d=math.sqrt(dx*dx+dz*dz)
          -- stagingRadius for eight 2x2 tanks is ~8, so the ring is ~6.5 and is
          -- clamped into [APPROACH_SPREAD_MIN, APPROACH_SPREAD_MAX].
          assert(d>=6 and d<=18, 'ring distance '..tostring(d)..' outside 6..18')
          assert(g.stageCursor>=1)
        ''')

    def test_ring_point_beyond_the_map_falls_back_to_the_rally(self):
        self.runlua('''
          -- Rally close to the border: the diagonal ring point leaves the
          -- playable area (the centre itself is still accepted), so the batch
          -- must still get an order, on the rally itself.
          g.rally={500,0,500}
          now=30; rt:Tick()
          assert(table.getn(calls)==1)
          local p=calls[1][3]
          assert(p[1]==g.rally[1] and p[3]==g.rally[3],
            'expected fallback to the rally, got '..tostring(p[1])..','..tostring(p[3]))
        ''')

    def test_stage_none_reports_why_nothing_qualified(self):
        self.runlua('''
          -- Units still hold the inherited rally move, so nothing qualifies;
          -- the diagnostic must say so instead of looking like a hung mod.
          rt:StageFactoryExit(g)
          assert(table.getn(calls)==0)
          assert(logContains('stage_none'), 'missing stage_none diagnostic')
          -- Units that are still on the pad report the counters, not a hang.
          assert(logContains('queue_nonempty=0/0'))
          -- Bounded: the same diagnosis is not repeated within 100 ticks.
          now=31; rt:StageFactoryExit(g)
          assert(logCount('stage_none')==1)
          -- Held units with a foreign queue are counted in the same line.
          now=200
          local n=0
          for _,e in ipairs(g.units) do
            if n<3 then
              e.phase='held'; e.heldTick=190
              e.object.q={{commandType=2,x=1,y=0,z=1}}
              n=n+1
            end
          end
          rt:StageFactoryExit(g)
          assert(logContains('held=3 queue_nonempty=3/3'), 'held/queue counters wrong')
          assert(table.getn(calls)==0)
        ''')


if __name__ == '__main__':
    unittest.main()
