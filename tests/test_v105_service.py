"""v105 per-army service authority and influence reply routing (sim mocks)."""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-105/PlatoonSquadGenerator'


class InfluenceServiceTests(unittest.TestCase):
    def setUp(self):
        with patch.object(fixture, 'MOD', MOD):
            fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.execute((MOD / 'lua/service.lua').read_text(encoding='utf-8'))

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def test_influence_reply_keeps_addressed_root_lost_tombstone(self):
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          local before=Sync.SquadAssemblyPlaytest.armies[1].snapshot
          local id,revision,influence=before.id,before.revision,before.influenceRevision
          root.Dead=true
          Request(Runtime,1,'influence_cycle',{},nil,{groupId=id,expectedRevision=revision,
            expectedInfluenceRevision=influence,requestId=41})
          local data=Sync.SquadAssemblyPlaytest.armies[1]
          assert(data.snapshot.id==id and data.snapshot.rootLost)
          assert(data.snapshot.influenceMode=='yellow')
          assert(data.message.key=='influence_yellow' and data.requestId==41)
          local reply=data.replies[table.getn(data.replies)]
          assert(reply.requestId==41 and reply.snapshot.id==id and reply.snapshot.rootLost)
        ''')

    def test_two_human_armies_are_independent_and_payload_cannot_choose_army(self):
        self.runlua('''
          ArmyBrains[2].Human=true; otherRoot=make(99,true,2)
          Request(Runtime,1,'configure',{root})
          Request(Runtime,2,'configure',{otherRoot})
          function cycle(army)
            local s=Sync.SquadAssemblyPlaytest.armies[army].snapshot
            Request(Runtime,army,'influence_cycle',{},nil,{groupId=s.id,
              expectedRevision=s.revision,expectedInfluenceRevision=s.influenceRevision,
              army=army==1 and 2 or 1}) -- deliberate spoof; source remains authoritative
          end
          cycle(1)
          assert(Sync.SquadAssemblyPlaytest.armies[1].snapshot.influenceMode=='yellow')
          assert(Sync.SquadAssemblyPlaytest.armies[2].snapshot.influenceMode=='green')
          cycle(2)
          assert(Sync.SquadAssemblyPlaytest.armies[1].snapshot.influenceMode=='yellow')
          assert(Sync.SquadAssemblyPlaytest.armies[2].snapshot.influenceMode=='yellow')
          cycle(2)
          assert(Sync.SquadAssemblyPlaytest.armies[1].snapshot.influenceMode=='yellow')
          assert(Sync.SquadAssemblyPlaytest.armies[2].snapshot.influenceMode=='red')
        ''')

    def test_recursive_error_path_crosses_service_and_runtime(self):
        self.runlua('''
          D=PSGChainDiagnostics105
          root=make(77,true)
          function root:GetArmy() error('service_chain_probe',0) end
          Request(Runtime,1,'configure',{root})
          assert(Sync.SquadAssemblyPlaytest.armies[1].message.key=='action_failed')
          local found=nil
          for _,text in ipairs(D.Errors) do
            local parsed=D.Parse(text)
            if parsed and string.find(parsed.cause,'service_chain_probe',1,true) then found=parsed end
          end
          assert(found,'missing annotated service/runtime error')
          assert(string.find(found.path,'service.Request',1,true))
          assert(string.find(found.path,'runtime.Methods.Action',1,true))
          assert(string.find(found.path,'runtime.Methods.Configure',1,true))
          assert(string.find(found.path,'runtime.own',1,true))
          assert(D.ActiveDepth()==0)
        ''')

    def test_tick_error_has_service_path_and_yield_still_works(self):
        self.runlua('''
          D=PSGChainDiagnostics105
          Request(Runtime,1,'configure',{root})
          function root:GetArmy() error('service_tick_probe',0) end
          co=coroutine.create(threads[1])
          assert(coroutine.resume(co))
          assert(coroutine.resume(co),'diagnostic pcall swallowed or broke WaitTicks')
          local found=nil
          for _,text in ipairs(D.Errors) do
            local parsed=D.Parse(text)
            if parsed and string.find(parsed.cause,'service_tick_probe',1,true)
                and string.find(parsed.path,'service.tick',1,true)
                and string.find(parsed.path,'runtime.Methods.Tick',1,true) then found=parsed end
          end
          assert(found,'missing service.tick -> runtime.Tick diagnostic path')
          assert(D.ActiveDepth()==0)
        ''')

    def test_unauthorized_army_gets_no_runtime_or_influence_reply(self):
        self.runlua('''
          ArmyBrains[2].Human=false
          Request(Runtime,2,'influence_cycle',{},nil,{expectedInfluenceRevision=0})
          assert(Sync.SquadAssemblyPlaytest==nil or Sync.SquadAssemblyPlaytest.armies[2]==nil)
        ''')


if __name__ == '__main__':
    unittest.main()
