"""Deterministic mock load probes, not native-query cost or game fairness proofs."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84QueryLoad(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('''
          function setupLoad(n,shared)
            contenders={}; reads={}; badCalls=0
            local common=shared and Runtime.New() or nil
            function GetUnitsInRect(x1,z1,x2,z2)
              reads[now]=(reads[now] or 0)+1
              return nil
            end
            for i=1,n do
              local x=40+math.mod(i-1,16)*28
              local z=40+math.floor((i-1)/16)*28
              local r=common or Runtime.New(); local f=make(1000+i,true); template(f)
              f.pos={x-25,0,z}; f.rally={x,0,z}
              assert(r:Configure(1,f)); local group=r.current[1]
              assert(r:SavePlans(group,{{items={{blueprint='tank',count=1}},repeats=1}},true))
              group.rally={x,0,z}; group.nativeRally={x,0,z}
              group.route={{action='patrol',position={500,0,500}}}
              local u=build(f,10000+i); u.pos={x-15,0,z}
              contenders[i]={runtime=r,group=group,unit=u}
            end
          end
          function loadTick(t)
            now=t; local seen={}
            for _,e in ipairs(contenders) do
              if not seen[e.runtime] then seen[e.runtime]=true; e.runtime:Tick() end
            end
            local completed=0
            for _,e in ipairs(contenders) do
              if e.unit.moveTo and not e.arrived then
                e.approached=t; drive(e.unit); e.arrived=t
              end
              if e.group.sent>0 and not e.submitted then e.submitted=t end
              if e.submitted then completed=completed+1 end
            end
            return completed
          end
          function runLoad(last)
            for t=30,last do
              if loadTick(t)==table.getn(contenders) then return t end
            end
          end
        ''')

    def test_disjoint_1_8_12_64_256_runtime_groups_make_progress(self):
        for count in (1, 8, 12, 64, 256):
            with self.subTest(groups=count):
                self.setUp()
                self.lua.execute(f'setupLoad({count}); runLoad(1000)')
                self.lua.execute('''
                  local total=0
                  for _,n in pairs(reads) do assert(n>0 and n<=8); total=total+n end
                  assert(total>=2*table.getn(contenders))
                  for _,e in ipairs(contenders) do
                    assert(e.approached and e.arrived and e.submitted and e.group.sent==1 and not e.group.fault)
                  end
                ''')

    def test_fixed_order_workload_is_repeatable_with_fresh_lua_module(self):
        snapshots=[]
        for _ in range(2):
            self.setUp()
            self.lua.execute('setupLoad(64); finish=runLoad(1000)')
            snapshots.append(self.lua.eval('''function()
              local parts={}
              for _,e in ipairs(contenders) do
                table.insert(parts,tostring(e.approached)..':'..tostring(e.submitted))
              end
              for tick=30,finish do table.insert(parts,tostring(reads[tick] or 0)) end
              return table.concat(parts,',')
            end''')())
        self.assertEqual(snapshots[0], snapshots[1])

    def test_disjoint_groups_in_one_runtime_make_progress(self):
        for count in (1, 8, 12, 64, 256):
            with self.subTest(groups=count):
                self.setUp()
                self.lua.execute(f'setupLoad({count},true); finish=runLoad(3000)')
                self.lua.execute('''
                  assert(finish and finish<=3000)
                  local total=0; for _,n in pairs(reads) do assert(n>0 and n<=8); total=total+n end
                  assert(total>=2*table.getn(contenders))
                  for _,e in ipairs(contenders) do
                    assert(e.approached and e.submitted and e.group.sent==1 and not e.group.fault)
                  end
                ''')

    def test_same_rally_departures_allow_all_twelve_to_submit_without_reclaim(self):
        self.lua.execute('''
          setupLoad(12)
          for i,e in ipairs(contenders) do
            local f=e.group.root; f.pos={200+i*2,0,200}; f.rally={80,0,80}
            e.unit.pos={210+i*2,0,200}; e.group.rally={80,0,80}; e.group.nativeRally={80,0,80}
          end
          function GetUnitsInRect(x1,z1,x2,z2)
            reads[now]=(reads[now] or 0)+1
            local found={}
            for _,e in ipairs(contenders) do
              local p=e.unit.pos
              if p[1]>=x1 and p[1]<=x2 and p[3]>=z1 and p[3]<=z2 then table.insert(found,e.unit) end
            end
            return found
          end
          for t=30,2000 do
            -- Mock a departing unit leaving after its route was submitted.
            -- This is artificial motion, not an engine pathing simulation.
            for _,e in ipairs(contenders) do
              if e.submitted and not e.movedOff then
                e.unit.pos={400,0,400}; e.unit.q={{commandType=10,x=333,z=444}}; e.movedOff=true
              end
            end
            if loadTick(t)==table.getn(contenders) then break end
          end
          local total=0; for _,n in pairs(reads) do assert(n>0 and n<=8); total=total+n end
          assert(total>=24)
          for _,e in ipairs(contenders) do
            assert(e.approached and e.submitted and e.group.sent==1 and not e.group.fault)
          end
          now=now+1
          for _,e in ipairs(contenders) do
            if not e.movedOff then e.unit.pos={400,0,400}; e.unit.q={{commandType=10,x=333,z=444}}; e.movedOff=true end
          end
          for t=now,now+30 do
            now=t; for _,e in ipairs(contenders) do e.runtime:Tick() end
          end
          for _,e in ipairs(contenders) do
            assert(e.unit.q[1].commandType==10 and e.unit.q[1].x==333 and e.group.sent==1)
          end
        ''')

    def test_temporarily_blocked_1_8_12_64_256_groups_recover(self):
        for count in (1, 8, 12, 64, 256):
            with self.subTest(groups=count):
                self.setUp()
                # A structure remains a blocker; mobile neighbours no longer do.
                self.lua.execute(f'''setupLoad({count}); blocker=make(900,true); blocker.q={{{{commandType=25}}}}
                  function GetUnitsInRect(x1,z1,x2,z2)
                    reads[now]=(reads[now] or 0)+1
                    if now<60 then return {{blocker}} end
                    return nil
                  end
                  runLoad(59)
                  local checked=0; for _,n in pairs(reads) do assert(n>0 and n<=8); checked=checked+n end
                  assert(checked>0 and table.getn(calls)==0 and blocker.q[1].commandType==25)
                  for _,e in ipairs(contenders) do assert(not e.approached and e.group.sent==0) end
                ''')
                # runLoad starts at 30; use a second explicit loop to keep time monotonic.
                self.lua.execute('''
                  for t=60,1100 do
                    if loadTick(t)==table.getn(contenders) then break end
                  end
                  local total=0; for _,n in pairs(reads) do assert(n>0 and n<=8); total=total+n end
                  assert(total>=2*table.getn(contenders))
                  for _,e in ipairs(contenders) do
                    assert(e.approached and e.approached>=60 and e.submitted and e.group.sent==1 and not e.group.fault)
                  end
                  assert(blocker.q[1].commandType==25)
                  for _,c in ipairs(calls) do for _,u in ipairs(c[2]) do assert(u~=blocker) end end
                ''')


if __name__ == '__main__':
    unittest.main()
