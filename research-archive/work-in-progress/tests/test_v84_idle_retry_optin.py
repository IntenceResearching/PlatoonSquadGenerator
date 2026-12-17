"""Opt-in exit-nudge safety; these mocks are not a game or Stop detector."""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_runtime as fixture
import test_playtest_integration as integration

ROOT=Path(__file__).resolve().parents[1]
OVERLAY=ROOT/'experiments/rally-84/PlatoonSquadGenerator'
BASE=ROOT/'mods/current/PlatoonSquadGenerator'


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua','lua/localization.lua'):
            return OVERLAY/name
        return BASE/name


class IdleRetryRuntimeTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime=self.lua.execute((OVERLAY/'lua/runtime.lua').read_text())
        self.runlua('''
          rt=Runtime.New(); root=make(10,true); template(root); rt:Configure(1,root)
          g=rt.current[1]; setup(); a=build(root,101)
          a.pos={22,0,20}; a.idle=true; a.q={}
          function retry(value,revision)
            return rt:Action(1,'idle_retry_set',{},nil,{groupId=g.id,expectedRevision=revision or g.revision,value=value})
          end
        ''')
    runlua=fixture.PlaytestRuntimeTests.runlua

    def test_default_disabled_and_timeout_does_not_prove_stuck(self):
        self.runlua('''
          assert(rt:Snapshot(1).retryIdleMoves==false)
          now=30; rt:Tick(); now=80; rt:Tick(); now=700; rt:Tick()
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
          assert(table.getn(g.units)==1 and g.released==0 and not g.fault)
        ''')

    def test_enable_retry_disable_and_no_cancellation(self):
        self.runlua('''
          assert(retry(true).key=='idle_retry_enabled' and rt:Snapshot(1).retryIdleMoves)
          now=30; rt:Tick(); assert(table.getn(calls)==1 and a.q[1].x==50)
          a.q={}; now=80; rt:Tick(); assert(table.getn(calls)==2)
          local old=a.q; assert(retry(false).key=='idle_retry_disabled')
          assert(a.q==old and table.getn(cleared)==0)
          a.q={}; now=130; rt:Tick(); assert(table.getn(calls)==2)
          now=700; rt:Tick(); assert(table.getn(g.units)==1 and g.released==0)
        ''')

    def test_group_revision_ownership_boolean_and_new_group_defaults(self):
        self.runlua('''
          local old=g.revision
          assert(retry('true').key=='invalid_plan' and not g.retryIdleMoves)
          assert(rt:Action(1,'idle_retry_set',{},nil,{groupId=g.id,value=true}).key=='revision_conflict')
          assert(retry(true,old-1).key=='revision_conflict' and not g.retryIdleMoves)
          assert(rt:Action(2,'idle_retry_set',{},nil,{groupId=g.id,expectedRevision=old,value=true}).key=='group_unavailable')
          assert(retry(true).key=='idle_retry_enabled' and g.revision==old+1)
          rt:Action(1,'disable',{},nil,{groupId=g.id}); rt:Configure(1,root); g=rt.current[1]
          assert(not g.retryIdleMoves)
        ''')

    def test_no_nudge_when_paused_attached_or_foreign_order(self):
        self.runlua('''
          retry(true); g.paused=true; now=30; rt:Tick(); assert(table.getn(calls)==0)
          g.paused=false; a.attached=true; now=40; rt:Tick(); assert(table.getn(calls)==0)
          a.attached=false; a.q={{commandType=10,x=123,z=123}}; now=50; rt:Tick()
          assert(table.getn(calls)==0 and a.q[1].commandType==10 and g.released==1)
        ''')


class IdleRetryUITests(unittest.TestCase):
    def setUp(self):
        with patch.object(integration,'MOD',OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua=integration.PlaytestUITests.runlua

    def test_confirmation_is_separate_and_disable_is_explicit(self):
        self.runlua('''
          selected={selectionFactory(30)}
          Update({army=1,groups={{id=3,rootEntityId=30,status='running',factories={}}},
            snapshot={id=3,entityId=30,revision=7,state='running',retryIdleMoves=false,plans={},items={},route={},catalogue={}}})
          buttons['Повтор Move']:OnClick(); assert(table.getn(sent)==0)
          overlay:OnFrame(0.5); sent={}; buttons['Повтор Move']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='idle_retry_set'
              and sent[1].Args.groupId==3 and sent[1].Args.expectedRevision==7 and sent[1].Args.value==true)
          Update({army=1,snapshot={id=3,entityId=30,revision=8,state='running',retryIdleMoves=true,plans={},items={},route={},catalogue={}}})
          overlay:OnFrame(0.5); buttons['Повтор Move']:OnClick()
          assert(table.getn(sent)==2 and sent[2].Args.value==false and sent[2].Args.expectedRevision==8)
        ''')

    def test_confirmation_expires_and_revision_change_rearms_warning(self):
        self.runlua('''
          selected={selectionFactory(30)}
          local groups={{id=3,rootEntityId=30,status='running',factories={}}}
          local function snap(rev) return {id=3,entityId=30,revision=rev,state='running',retryIdleMoves=false,plans={},items={},route={},catalogue={}} end
          Update({army=1,groups=groups,snapshot=snap(7)})
          buttons['Повтор Move']:OnClick(); overlay:OnFrame(11); sent={}
          buttons['Повтор Move']:OnClick(); assert(table.getn(sent)==0)
          Update({army=1,snapshot=snap(8)}); overlay:OnFrame(0.5); sent={}
          buttons['Повтор Move']:OnClick(); assert(table.getn(sent)==0)
          overlay:OnFrame(0.5); sent={}; buttons['Повтор Move']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.expectedRevision==8 and sent[1].Args.value==true)
        ''')

    def test_changing_tab_cancels_confirmation(self):
        self.runlua('''
          selected={selectionFactory(30)}
          Update({army=1,groups={{id=3,rootEntityId=30,status='running',factories={}}},
            snapshot={id=3,entityId=30,revision=7,state='running',retryIdleMoves=false,plans={},items={},route={},catalogue={}}})
          buttons['Повтор Move']:OnClick(); assert(table.getn(sent)==0)
          buttons['Сбор']:OnClick(); buttons['Группы']:OnClick(); overlay:OnFrame(0.5)
          sent={}; buttons['Повтор Move']:OnClick(); assert(table.getn(sent)==0)
        ''')


if __name__=='__main__': unittest.main()
