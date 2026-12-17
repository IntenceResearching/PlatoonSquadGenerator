"""Bounded per-runtime path probes and fail-closed batch issuance in mock Lua."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84BoundedPathChecks(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true))
          function GetUnitsInRect() return nil end
          agents={}; perTick={}; checked={}; valid={}; allowNinth=false
          for i=1,20 do
            local u=build(root,1000+i); agents[i]=u
            function u:CanPathTo(p)
              perTick[now]=(perTick[now] or 0)+1
              checked[self]=(checked[self] or 0)+1
              local result=(self.id~=1009 or allowNinth)
              valid[self]=result
              return result
            end
          end
          issued={}; unsafe={}; originalMove=IssueFormMove
          function IssueFormMove(units,p,f,a)
            for _,u in ipairs(units) do
              if not valid[u] then table.insert(unsafe,u) end
              issued[u]=(issued[u] or 0)+1
            end
            return originalMove(units,p,f,a)
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_partial_certificate_rechecks_only_member_moved_before_issue(self):
        # Current batching normally fits the 8-probe budget, so create a
        # partial certificate deliberately by lowering the available budget.
        # This exercises the retained pathProbe branch, not normal scheduling.
        self.runlua('''
          rt.StageFactoryExit=function() end; now=30; rt:Tick(); rt.StageFactoryExit=nil
          assert(table.getn(calls)==0 and g.stageNeeded)
          rt.pathBudget=1; now=31; rt:StageFactoryExit(g)
          assert(perTick[31]==1 and checked[agents[1]]==1 and table.getn(calls)==0)
          assert(g.pathChecks.rally and g.pathChecks.rally.checked[1])
          agents[1].pos={34,0,20}
          rt.pathBudget=8; now=32; rt:StageFactoryExit(g)
          assert(perTick[32]==8 and checked[agents[1]]==2)
          for i=2,8 do assert(checked[agents[i]]==1 and issued[agents[i]]==1) end
          assert(issued[agents[1]]==1 and table.getn(unsafe)==0)
          assert(table.getn(calls)==1 and table.getn(calls[1][2])==8 and not g.fault)
          allowNinth=true; now=35; rt:Tick(); now=38; rt:Tick()
          for _,u in ipairs(agents) do assert(checked[u] and issued[u]==1 and u.moveTo); drive(u) end
          now=42; rt:Tick(); assert(g.sent==1 and not g.fault and table.getn(unsafe)==0)
        ''')

    def test_unreachable_member_blocks_its_batch_until_rechecked(self):
        self.runlua('''
          now=30; rt:Tick()
          assert(perTick[30]==8 and table.getn(calls)==1 and table.getn(calls[1][2])==8)
          assert(g.sent==0 and not g.fault and table.getn(unsafe)==0)
          for i=1,8 do assert(checked[agents[i]]==1 and issued[agents[i]]==1) end
          for i=9,20 do assert(not checked[agents[i]] and not issued[agents[i]]) end
          now=33; rt:Tick()
          assert(perTick[33]==1 and checked[agents[9]]==1 and not valid[agents[9]])
          assert(table.getn(calls)==1 and not issued[agents[9]] and g.sent==0 and not g.fault)
          for i=10,20 do assert(not issued[agents[i]]) end
          allowNinth=true; now=36; rt:Tick()
          assert(perTick[36]==8 and checked[agents[9]]==2 and valid[agents[9]])
          assert(table.getn(calls)==2 and table.getn(calls[2][2])==8)
          now=39; rt:Tick()
          assert(perTick[39]==4 and table.getn(calls)==3 and table.getn(calls[3][2])==4)
          for _,u in ipairs(agents) do assert(valid[u] and issued[u]==1 and u.moveTo); drive(u) end
          assert(g.sent==0 and table.getn(unsafe)==0)
          now=42; rt:Tick()
          assert(g.sent==1 and table.getn(g.units)==0 and not g.fault and table.getn(unsafe)==0)
          for _,n in pairs(perTick) do assert(n>0 and n<=8) end
        ''')


if __name__ == '__main__':
    unittest.main()
