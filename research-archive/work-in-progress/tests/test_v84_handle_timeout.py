"""Unknown native-handle outcomes must not be turned into repeat orders."""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

RUNTIME = Path(__file__).resolve().parents[1] / 'experiments/rally-84/PlatoonSquadGenerator/lua/runtime.lua'


class V84HandleTimeoutTests(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')

    runlua = fixture.PlaytestRuntimeTests.runlua
    prepare = production.ManagerProductionTests.prepare

    def test_timeout_retains_unknown_handle_and_never_reorders(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); assert(table.getn(orders)==1 and g.production.waiting==handles[1])
          a=build(root,101); assert(g.production.issued.tank==0); a.Dead=true
          now=30001; rt:Tick()
          assert(table.getn(orders)==1 and g.production.waiting==handles[1])
          for t=30010,30500,10 do now=t; rt:Tick() end
          assert(table.getn(orders)==1 and not g.fault)
          request('production_disable')
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(table.getn(orders)==1)
        ''')

    def test_timed_out_handle_survives_disable_reconfigure_and_gc(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); a=build(root,101); a.Dead=true
          now=30001; rt:Tick(); assert(g.production.waiting==handles[1] and table.getn(orders)==1)
          local old=handles[1]; local weak=setmetatable({old},{__mode='v'})
          assert(rt:Action(1,'disable',{},nil,{groupId=g.id}).key=='m09')
          old=nil; handles={}; collectgarbage('collect'); collectgarbage('collect')
          assert(weak[1] and rt.productionLocks[root].waiting==weak[1])
          template(root); assert(rt:Configure(1,root).key=='m05'); g=rt.current[1]; root.q={}
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(table.getn(orders)==1)
          weak[1].done=true
          assert(request('production_enable',{nativeRepeat=false}).key=='production_started')
          now=30010; rt:Tick(); assert(table.getn(orders)==2 and orders[2].count==1)
        ''')

    def test_late_handle_completion_recovers_without_duplicate_before_proof(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          rt:Tick(); a=build(root,101); a.Dead=true
          now=30001; rt:Tick(); assert(table.getn(orders)==1 and g.production.waiting==handles[1])
          handles[1].done=true; now=30010; rt:Tick()
          assert(table.getn(orders)==2 and orders[2].bp=='tank' and orders[2].count==1)
        ''')


if __name__ == '__main__':
    unittest.main()
