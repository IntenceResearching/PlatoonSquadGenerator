"""Retired ledger tests: owner changes are observations, not order provenance."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84RetiredProductionTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')

    runlua = fixture.PlaytestRuntimeTests.runlua
    prepare = production.ManagerProductionTests.prepare

    def test_transferred_active_object_is_removed_from_retired_lock(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); a=make(101,false); a.fraction=0.5; root:Event('start',a)
          handles[1].done=true; old=g.production
          assert(old.active[a]=='tank' and old.issued.tank==0)
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          template(root); assert(rt:Configure(1,root).key=='m05'); g=rt.current[1]; root.q={}
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          a.army=2; a.Dead=nil
          assert(request('production_enable',{nativeRepeat=false}).key=='production_started')
          assert(not old.active[a] and table.getn(orders)==1)
        ''')

    def test_ledger_without_original_army_does_not_infer_transfer(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); a=make(101,false); a.fraction=0.5; root:Event('start',a); handles[1].done=true
          old=g.production; old.army=nil
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          template(root); assert(rt:Configure(1,root).key=='m05'); g=rt.current[1]; root.q={}
          a.army=2; a.Dead=nil
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(old.active[a]=='tank' and table.getn(orders)==1)
        ''')

    def test_unknown_owner_in_retired_lock_remains_unresolved(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); a=make(101,false); a.fraction=0.5; root:Event('start',a); handles[1].done=true
          old=g.production; assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          template(root); assert(rt:Configure(1,root).key=='m05'); g=rt.current[1]; root.q={}
          function a:GetArmy() error('unavailable') end; a.Dead=nil
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(old.active[a]=='tank' and table.getn(orders)==1)
        ''')


if __name__ == '__main__':
    unittest.main()
