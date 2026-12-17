"""Command executor tests use mock functions, not the FAF engine."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime
ROOT=Path(__file__).resolve().parents[1]/'mods/legacy/SquadAssembly/lua'
class ExecutorTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        for name,path in [('Core','squad_core.lua'),('Plan','dispatch_plan.lua'),('Exec','sim/dispatch_executor.lua')]:
            self.lua.globals()[name]=self.lua.execute((ROOT/path).read_text())
        self.lua.execute('''
          core=assert(Core.New({maxTrackedUnits=100,maxBufferedUnits=100}))
          assert(core:Configure(10,1,{{blueprint='tank',count=2}}))
          for _,id in ipairs({101,102}) do assert(core:OnStart(10,id,1,'tank',true)); assert(core:OnBuilt(10,id,1,'tank',1,true)) end
          plan=assert(Plan.New({101,102},{1,0,1},{{action='move',position={5,0,5}},{action='patrol',position={8,0,8}}},'GrowthFormation'))
          evidence={origin=true,authorized=true,ready=true,at_rally=true,orders_safe=true}
          objects={[101]={id=101},[102]={id=102}}; calls={}
          backend={resolve=function(id) return objects[id] end, validate=function(unit,id) return unit.id==id end,
            move=function(units,pos,formation,angle) table.insert(calls,{'move',units,pos,formation,angle}) end,
            patrol=function(units,pos,formation,angle) table.insert(calls,{'patrol',units,pos,formation,angle}) end}
        ''')
    def runlua(self,s): return self.lua.execute(s)
    def ev(self,s): return self.lua.eval(s)
    def dispatch(self): return self.ev('Exec.Dispatch(core,10,plan,evidence,backend,0)')
    def test_one_order_per_waypoint_and_no_retry_after_unknown(self):
        self.assertEqual(self.dispatch(),(False,'dispatch_unconfirmed_reconciliation_required'))
        self.assertEqual(self.ev('table.getn(calls)'),2)
        self.assertEqual(self.ev('calls[1][1]'),'move'); self.assertEqual(self.ev('calls[2][1]'),'patrol')
        self.assertEqual(self.ev('calls[1][2][1].id'),101);self.assertEqual(self.ev('calls[1][2][2].id'),102)
        self.assertEqual(self.ev('plan.state'),'UNCERTAIN');self.assertEqual(self.ev('core.groups[10].state'),'SUSPENDED')
        self.assertEqual(self.ev('core.bufferedCount'),0)
        self.dispatch();self.assertEqual(self.ev('table.getn(calls)'),2)
    def test_preflight_failure_never_sends_or_consumes(self):
        self.runlua('backend.validate=function(u,id) return id~=102 end')
        self.assertEqual(self.dispatch(),(False,'preflight_failed_no_orders'))
        self.assertEqual(self.ev('table.getn(calls)'),0);self.assertEqual(self.ev('core.bufferedCount'),2)
        self.assertEqual(self.ev('plan.state'),'WAITING')
    def test_lookup_exception_never_sends(self):
        self.runlua("backend.resolve=function(id) error('bad') end")
        self.assertEqual(self.dispatch(),(False,'preflight_failed_no_orders'))
        self.assertEqual(self.ev('core.bufferedCount'),2)
    def test_unmatched_ids_and_duplicate_object_refused(self):
        self.runlua('objects[102]=objects[101]; backend.validate=function() return true end')
        self.assertEqual(self.dispatch(),(False,'preflight_failed_no_orders'))
        self.assertEqual(self.ev('table.getn(calls)'),0)
    def test_wrong_order_of_selected_ids_refused(self):
        self.runlua('plan.units={102,101}')
        self.assertEqual(self.dispatch(),(False,'preflight_failed_no_orders'))
        self.assertEqual(self.ev('table.getn(calls)'),0)
    def test_partial_error_suspends_no_retry(self):
        self.runlua("backend.patrol=function() error('engine error') end")
        self.assertEqual(self.dispatch(),(False,'dispatch_error_reconciliation_required'))
        self.assertEqual(self.ev('table.getn(calls)'),1)
        self.assertEqual(self.ev('core.groups[10].state'),'SUSPENDED')
        self.dispatch();self.assertEqual(self.ev('table.getn(calls)'),1)
    def test_missing_evidence_does_not_send(self):
        self.runlua('evidence.orders_safe=false')
        self.assertEqual(self.dispatch(),(False,'evidence_incomplete'))
        self.assertEqual(self.ev('core.bufferedCount'),2);self.assertEqual(self.ev('table.getn(calls)'),0)
    def test_engine_binding_preserves_arguments_and_accepts_nil_patrol(self):
        self.runlua("IssueFormMove=function(u,p,f,a) table.insert(calls,{'native_move',u,p,f,a}) end; IssueFormPatrol=function(u,p,f,a) table.insert(calls,{'native_patrol',u,p,f,a}) end; backend=Exec.FormationBackend(backend.resolve,backend.validate)")
        self.assertEqual(self.dispatch(),(False,'dispatch_unconfirmed_reconciliation_required'))
        self.assertEqual(self.ev('calls[2][1]'),'native_patrol')
        self.assertEqual(self.ev('calls[2][3][1]'),8)

if __name__=='__main__': unittest.main()
