"""Mock checks for approach screening of surplus tracked members.

No inference is made about a player's Stop or authority to move an extra unit.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84ApproachQuotaSafety(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]; setup()
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1},{blueprint='scout',count=1}},repeats=1}},true))
          world={}; reads=0
          function GetUnitsInRect(x1,z1,x2,z2)
            reads=reads+1; local result={}
            for _,u in ipairs(world) do
              local p=u.pos
              if p[1]>=x1 and p[1]<=x2 and p[3]>=z1 and p[3]<=z2 then table.insert(result,u) end
            end
            return result
          end
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua

    def test_extra_at_rally_does_not_block_and_manual_order_is_preserved(self):
        self.runlua('''
          a=build(root,101,'tank'); extra=build(root,102,'tank'); s=build(root,103,'scout')
          a.pos={50,0,50}; extra.pos={50,0,50}; s.pos={30,0,20}; world={a,extra,s}
          now=30; rt:Tick()
          assert(reads>0 and g.sent==0 and s.moveTo and s.moveTo[1]==50 and table.getn(calls)==1)
          -- Player's command, not a move issued by the mod.
          extra.q={{commandType=2,x=90,z=90}}; extra.pos={90,0,90}
          now=31; rt:Tick(); assert(g.released==1 and extra.q[1].x==90)
          drive(s); now=34; rt:Tick()
          assert(g.sent==1 and extra.q[1].x==90)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=extra) end end
        ''')

    def test_empty_queue_extra_is_not_auto_moved_while_squad_proceeds(self):
        self.runlua('''
          a=build(root,101,'tank'); extra=build(root,102,'tank'); s=build(root,103,'scout')
          a.pos={50,0,50}; extra.pos={50,0,50}; world={a,extra,s}
          for _,e in ipairs(g.units) do
            if e.object==a or e.object==extra then
              e.departed=true; e.commanded=true; e.phase='held'; e.staged=true; e.object.q={}
            end
          end
          now=30; rt:Tick(); assert(reads>0 and s.moveTo and g.sent==0)
          assert(not extra.moveTo and table.getn(extra.q)==0)
          drive(s); now=34; rt:Tick()
          assert(g.sent==1 and not extra.moveTo and table.getn(extra.q)==0)
          for t=35,240 do now=t; rt:Tick() end
          assert(not extra.moveTo and table.getn(extra.q)==0)
          for _,u in ipairs(cleared) do assert(u~=extra) end
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=extra) end end
        ''')

    def test_nearest_ready_member_is_reserved_so_distant_excess_does_not_block(self):
        self.runlua('''
          far=build(root,101,'tank'); near=build(root,102,'tank'); s=build(root,103,'scout')
          far.pos={63,0,50}; near.pos={50,0,50}; world={far,near,s}
          for _,e in ipairs(g.units) do
            if e.object==far or e.object==near then
              e.departed=true; e.commanded=true; e.phase='held'; e.staged=true; e.arrivalRadius=15; e.object.q={}
            end
          end
          now=30; rt:Tick(); assert(reads>0 and s.moveTo and g.sent==0)
          drive(s); now=34; rt:Tick()
          assert(g.sent==1 and table.getn(g.units)==1 and g.units[1].object==far)
          for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=far) end end
        ''')

    def test_plan_reduction_during_approach_keeps_extra_without_reordering(self):
        self.runlua('''
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true))
          a=build(root,101,'tank'); extra=build(root,102,'tank'); world={a,extra}
          now=30; rt:Tick(); assert(a.moveTo and extra.moveTo and table.getn(calls)==1)
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1},{blueprint='scout',count=1}},repeats=1}},true))
          drive(a); drive(extra); now=34; rt:Tick()
          assert(g.sent==0 and table.getn(calls)==1)
          s=build(root,103,'scout'); table.insert(world,s)
          now=60; rt:Tick(); assert(s.moveTo and g.sent==0 and table.getn(calls)==2)
          extra.q={{commandType=2,x=90,z=90}}; extra.pos={90,0,90}
          now=61; rt:Tick(); assert(g.released==1 and extra.q[1].x==90)
          drive(s); now=64; rt:Tick(); assert(g.sent==1 and extra.q[1].x==90)
          for i=2,table.getn(calls) do for _,u in ipairs(calls[i][2]) do assert(u~=extra) end end
        ''')

    def test_reserved_arrived_and_approaching_members_do_not_block_next_batch(self):
        self.runlua('''
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=2},{blueprint='scout',count=1}},repeats=1}},true))
          a=build(root,101,'tank'); b=build(root,102,'tank'); world={a,b}
          now=30; rt:Tick(); assert(a.moveTo and b.moveTo and table.getn(calls)==1)
          drive(a); now=34; rt:Tick(); assert(g.units[1].staged and g.units[2].stage and g.sent==0)
          s=build(root,103,'scout'); table.insert(world,s)
          now=60; rt:Tick()
          assert(s.moveTo and g.units[2].stage and g.sent==0 and table.getn(calls)==2)
          drive(b); drive(s); now=64; rt:Tick()
          assert(g.sent==1 and table.getn(calls)==4)
        ''')

    def test_reserved_arrived_member_does_not_block_missing_type(self):
        self.runlua('''
          a=build(root,101,'tank'); s=build(root,102,'scout')
          a.pos={50,0,50}; world={a,s}
          now=30; rt:Tick()
          assert(reads>0 and s.moveTo and g.sent==0)
          drive(s); now=34; rt:Tick(); assert(g.sent==1)
        ''')


if __name__ == '__main__':
    unittest.main()
