"""v90: a batch member that cannot arrive is retried, not silently released.

Game 28281130: the third ordered squad never completed. Members of its second
and third approach batch were pushed aside by the already assembled squads,
timed out and were *released from tracking*, so `ready` stayed at 2/20 and the
squad was never counted. These tests pin the retry behaviour and its bound.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = (Path(__file__).resolve().parents[1]
           / 'experiments/rally-90/PlatoonSquadGenerator/lua/runtime.lua')


class V90StageRetries(unittest.TestCase):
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
          function matching(fnName)
            local n=0
            for _,e in ipairs(g.units) do if fnName(e) then n=n+1 end end
            return n
          end
          function stagedCount() return matching(function(e) return e.stage~=nil end) end
          function readyCount() return matching(function(e) return e.staged==true end) end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_timeout_requeues_the_unit_instead_of_releasing_it(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1 and stagedCount()==8)
          local first=calls[1][3]
          -- No movement at all: the 600-tick progress timeout must fire.
          now=700; rt:Tick()
          assert(logContains('approach_timeout'), 'timeout must be reported')
          assert(g.released==0, 'a timed out member must not be released')
          assert(logContains('stage_retry_queued'), 'unit must be queued for retry')
          -- The same members are eligible again and get a new point at once.
          assert(table.getn(calls)==2, 'retry batch must be issued')
          assert(stagedCount()==8, 'the retried batch is on its way')
          local second=calls[2][3]
          assert(math.abs(first[1]-second[1])>1 or math.abs(first[3]-second[3])>1,
            'retry must not reuse the crowded point')
          assert(g.released==0 and readyCount()==0)
        ''')

    def test_retry_limit_abandons_with_an_explicit_event(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1)
          -- Pretend this batch already burned its retry budget.
          for _,e in ipairs(g.units) do if e.stage then e.stageRetries=99 end end
          now=700; rt:Tick()
          assert(g.released==8, 'beyond the limit the members are released')
          assert(logContains('approach_abandoned'), 'release must be named, not silent')
          assert(not logContains('stage_retry_queued'))
        ''')

    def test_displaced_member_returns_to_the_waiting_pool(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(table.getn(calls)==1)
          for i=1,8 do drive(agents[i]) end
          now=33; rt:Tick()
          assert(readyCount()==8, 'driven units are counted as arrived')
          -- Another squad's formation shoves one member far from the rally.
          agents[1].pos={500,0,500}
          now=36; rt:Tick()
          assert(logContains('displaced_retry'), 'displaced member must be retried')
          assert(g.released==0, 'a pushed member must not be released')
          assert(readyCount()==7)
          assert(not agents[1].staged)
          -- Bounded: a member out of budget is released and named.
          for _,e in ipairs(g.units) do e.stageRetries=99 end
          agents[2].pos={500,0,500}
          now=39; rt:Tick()
          assert(logContains('displaced_release'), 'bounded release must be named')
          assert(g.released>0)
        ''')


if __name__ == '__main__':
    unittest.main()
