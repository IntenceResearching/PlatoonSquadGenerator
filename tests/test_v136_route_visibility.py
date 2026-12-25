"""v136: opt-in route publication and the map's strategic-zoom fallback.

These are Lua model tests. They do not establish that a particular FAF build
renders WorldMesh LODs as expected; that still requires a game playtest.
"""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD136 = ROOT / 'experiments/rally-136/PlatoonSquadGenerator'


class RoutePublicationTests(unittest.TestCase):
    def setUp(self):
        with patch.object(fixture, 'MOD', MOD136):
            fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.execute((MOD136 / 'lua/service.lua').read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root})
          Request(Runtime,1,'rally',{}, {50,0,50})
          Request(Runtime,1,'move',{}, {100,0,100})
          Request(Runtime,1,'patrol',{}, {120,0,120})
          Request(Runtime,1,'power',{},nil,{groupId=1,expectedRevision=1})
        ''')

    def runlua(self, text):
        return self.lua.execute(text)

    def test_default_payload_has_rally_but_no_route(self):
        self.runlua('''
          local row=Sync.SquadAssemblyPlaytest.armies[1].groups[1]
          assert(row and row.rally and row.route==nil)
          assert(Sync.SquadAssemblyPlaytest.armies[1].mapVisibility==false)
        ''')

    def test_visibility_callback_is_consent_only_and_fail_closed(self):
        self.runlua('''
          local callsBefore=table.getn(calls); local factoryBefore=table.getn(factoryCalls)
          Request(Runtime,1,'map_visibility',{},nil,{value='true'})
          assert(Sync.SquadAssemblyPlaytest.armies[1].mapVisibility==false)
          assert(Sync.SquadAssemblyPlaytest.armies[1].groups[1].route==nil)
          Request(Runtime,1,'map_visibility',{},nil,{value=true})
          local army=Sync.SquadAssemblyPlaytest.armies[1]
          assert(army.mapVisibility==true and army.groups[1].route[1].action=='move')
          assert(army.groups[1].route[1].position[1]==100)
          Request(Runtime,1,'map_visibility',{},nil,{value=false})
          army=Sync.SquadAssemblyPlaytest.armies[1]
          assert(army.mapVisibility==false and army.groups[1].route==nil)
          assert(table.getn(calls)==callsBefore and table.getn(factoryCalls)==factoryBefore,
            'visibility changed a unit or factory order')
        ''')

    def test_unauthorized_army_cannot_publish_a_route(self):
        self.runlua('''
          ArmyBrains[2].Human=false
          Request(Runtime,2,'map_visibility',{},nil,{value=true})
          assert(Sync.SquadAssemblyPlaytest.armies[2]==nil)
          assert(Sync.SquadAssemblyPlaytest.armies[1].groups[1].route==nil)
        ''')

    def test_revocation_drops_stale_replies_and_targeted_enable_is_rejected(self):
        self.runlua('''
          psgTestAllies[1]={[2]=true}
          Request(Runtime,1,'map_visibility',{},nil,{value=true})
          Request(Runtime,1,'rally',{}, {55,0,55},{requestId=77})
          local army=Sync.SquadAssemblyPlaytest.armies[1]
          assert(table.getn(army.replies)>0 and army.replies[1].groups[1].route)
          Request(Runtime,1,'map_visibility',{},nil,{value=false})
          army=Sync.SquadAssemblyPlaytest.armies[1]
          assert(table.getn(army.replies)==0 and army.groups[1].route==nil,
            'a stale reply survived revocation')
          ArmyBrains[2].Human=true
          local root2=make(20,true,2); Request(Runtime,2,'configure',{root2})
          Request(Runtime,2,'map_visibility',{},nil,{value=true})
          assert(Sync.SquadAssemblyPlaytest.armies[2].mapVisibility==true)
          Request(Runtime,1,'map_visibility',{},nil,{value=true,army=2,revoke=true})
          assert(Sync.SquadAssemblyPlaytest.armies[2].mapVisibility==true,
            'targeted callback enabled another army')
          Request(Runtime,1,'map_visibility',{},nil,{value=false,army=2,revoke=true})
          assert(Sync.SquadAssemblyPlaytest.armies[2].mapVisibility==false)
          assert(Sync.SquadAssemblyPlaytest.armies[2].groups[1].route==nil)
        ''')

    def test_human_loss_revokes_sharing_and_fails_the_group(self):
        self.runlua('''
          psgTestAllies[1]={[2]=true}
          ArmyBrains[2].Human=true
          local root2=make(20,true,2)
          Request(Runtime,2,'configure',{root2})
          Request(Runtime,1,'map_visibility',{},nil,{value=true})
          Request(Runtime,2,'map_visibility',{},nil,{value=true})
          ArmyBrains[1].Human=false
          local co=coroutine.create(threads[1]); assert(coroutine.resume(co)); now=10
          assert(coroutine.resume(co))
          local lost=Sync.SquadAssemblyPlaytest.armies[1]
          assert(lost and lost.mapVisibility==false)
          assert(lost.groups and lost.groups[1] and lost.groups[1].route==nil)
          assert(lost.groups[1].status=='fault' and lost.groups[1].fault=='human_army_changed')
          assert(lost.snapshot.fault=='human_army_changed')
          local other=Sync.SquadAssemblyPlaytest.armies[2]
          assert(other and other.mapVisibility==true)
        ''')

    def test_route_rows_contain_only_public_map_fields(self):
        self.runlua('''
          local rt2=Runtime.New()
          assert(rt2:Configure(1,root))
          local group=rt2.current[1]
          group.rally={50,0,50}; group.enabled=true
          group.route={{action='move',position={100,0,100},secret='not-for-map'}}
          local plain=rt2:Groups(1)[1]
          assert(plain.route==nil)
          local shared=rt2:Groups(1,true)[1]
          assert(shared.route and shared.route[1].action=='move')
          assert(shared.route[1].secret==nil and shared.route[1].position[1]==100)
        ''')

    def test_local_projection_hides_opponents_and_sanitizes_allies(self):
        self.runlua('''
          psgTestAllies[1]={[2]=true}; psgTestAllies[2]={[1]=true}
          ArmyBrains[2].Human=true; ArmyBrains[3]={Human=true}
          root2=make(20,true,2); template(root2)
          root3=make(30,true,3); template(root3)
          Request(Runtime,2,'configure',{root2})
          Request(Runtime,3,'configure',{root3})
          Request(Runtime,2,'rally',{}, {70,0,70})
          Request(Runtime,2,'move',{}, {80,0,80})
          Request(Runtime,2,'map_visibility',{},nil,{value=true})
          local p=Sync.SquadAssemblyPlaytest
          assert(p.armies[1] and p.armies[1].snapshot)
          assert(p.armies[2] and p.armies[2].groups[1])
          assert(p.armies[2].snapshot==nil and p.armies[2].replies==nil and p.armies[2].acks==nil)
          assert(p.armies[2].groups[1].rally[1]==70)
          assert(p.armies[2].groups[1].route[1].position[1]==80)
          assert(p.armies[2].groups[1].factories==nil and p.armies[2].groups[1].planIndex==nil)
          assert(p.armies[3]==nil,'an opponent row reached the local payload')
          PSGService136.NoteFocusArmyChanged(2,1)
          p=Sync.SquadAssemblyPlaytest
          assert(p.armies[2].snapshot and p.armies[1].snapshot==nil and p.armies[3]==nil)
          PSGService136.NoteFocusArmyChanged(3,2)
          p=Sync.SquadAssemblyPlaytest
          assert(p.armies[3].snapshot and p.armies[1]==nil and p.armies[2]==nil)
        ''')

    def test_view_only_focus_preserves_pending_requests_and_forces_refresh(self):
        self.runlua('''
          -- The diagnostic wrapper keeps the raw service function in its `fn`
          -- upvalue. Use it only in this mock to observe the pending state that
          -- a real focus callback can encounter between Request and Publish.
          local function rawFn(fn)
            local i=1
            while true do
              local name,value=debug.getupvalue(fn,i)
              assert(name,'missing diagnostic fn')
              if name=='fn' then return value end
              i=i+1
            end
          end
          local function findUpvalue(fn,wanted)
            local i=1
            while true do
              local name,value=debug.getupvalue(fn,i)
              assert(name,'missing upvalue '..wanted)
              if name==wanted then return value end
              i=i+1
            end
          end
          local rawRequest=rawFn(Request)
          local publish=findUpvalue(rawRequest,'Publish')
          local runtimes=findUpvalue(rawRequest,'runtimes')
          local oldMessage=Sync.SquadAssemblyPlaytest.armies[1].message
          runtimes[1].message={key='pending_test',args={}}
          runtimes[1].requestId=88
          PSGService136.NoteFocusArmyChanged(1,1)
          assert(runtimes[1].message and runtimes[1].requestId==88,
            'view refresh cleared pending request state')
          assert(Sync.SquadAssemblyPlaytest.armies[1].message==oldMessage,
            'view refresh used a fresh canonical payload')
          now=10
          publish()
          assert(Sync.SquadAssemblyPlaytest.tick==10)
          assert(Sync.SquadAssemblyPlaytest.armies[1].message.key=='pending_test')
          assert(Sync.SquadAssemblyPlaytest.armies[1].requestId==88)

          ArmyBrains[2].Human=true
          local root2=make(20,true,2); template(root2)
          Request(Runtime,2,'configure',{root2})
          PSGService136.NoteFocusArmyChanged(2,1)
          assert(Sync.SquadAssemblyPlaytest.armies[2]
            and Sync.SquadAssemblyPlaytest.armies[1]==nil)
          local provisional=Sync.SquadAssemblyPlaytest
          now=11
          publish()
          assert(Sync.SquadAssemblyPlaytest~=provisional,
            'focus change did not force the next canonical publish')
          assert(Sync.SquadAssemblyPlaytest.tick==11)
          assert(Sync.SquadAssemblyPlaytest.armies[2])
        ''')

    def test_observer_replay_and_unknown_focus_are_fail_closed(self):
        self.runlua('''
          PSGService136.NoteFocusArmyChanged(-1,1)
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies)==0)
          replay=true
          PSGService136.NoteFocusArmyChanged(1,-1)
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies)==0)
          replay=false
          local nativeReplay=SessionIsReplay
          SessionIsReplay=function() error('probe unavailable') end
          PSGService136.NoteFocusArmyChanged(1,-1)
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies)==0,
            'an unavailable replay probe must not broadcast')
          SessionIsReplay=nativeReplay
          PSGService136.NoteFocusArmyChanged(nil,1)
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies)==0)
          PSGService136.NoteFocusArmyChanged(1,-1)
          assert(Sync.SquadAssemblyPlaytest.armies[1])
        ''')

    def test_sim_sync_hook_forwards_once_and_updates_the_projection(self):
        self.runlua('''
          nativeFocusCalls=0
          function NoteFocusArmyChanged(new,old) nativeFocusCalls=nativeFocusCalls+1 end
        ''')
        self.lua.execute((MOD136 / 'hook/lua/SimSync.lua').read_text())
        self.runlua('''
          NoteFocusArmyChanged(-1,1)
          assert(nativeFocusCalls==1)
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies)==0)
          NoteFocusArmyChanged(1,-1)
          assert(nativeFocusCalls==2,'the hook wrapped the native function twice')
          assert(Sync.SquadAssemblyPlaytest.armies[1])
        ''')


if __name__ == '__main__':
    unittest.main()
