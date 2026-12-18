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

    def test_unauthorized_army_gets_no_runtime_or_influence_reply(self):
        self.runlua('''
          ArmyBrains[2].Human=false
          Request(Runtime,2,'influence_cycle',{},nil,{expectedInfluenceRevision=0})
          assert(Sync.SquadAssemblyPlaytest==nil or Sync.SquadAssemblyPlaytest.armies[2]==nil)
        ''')


if __name__ == '__main__':
    unittest.main()
