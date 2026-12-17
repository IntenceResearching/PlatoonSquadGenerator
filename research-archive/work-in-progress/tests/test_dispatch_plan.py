"""Isolated transaction model; none of these tests run FAF or issue orders."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

class DispatchPlanTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().Plan=self.lua.execute((Path(__file__).resolve().parents[1]/'mods/legacy/SquadAssembly/lua/dispatch_plan.lua').read_text())
        self.lua.execute('''ids={1,2}; rally={10,0,20}; route={{action='move',position={30,0,40}},{action='patrol',position={50,0,60}}};
        evidence={origin=true,authorized=true,ready=true,at_rally=true,orders_safe=true};
        p=assert(Plan.New(ids,rally,route,'GrowthFormation'))''')
    def runlua(self,s): return self.lua.execute(s)
    def ev(self,s): return self.lua.eval(s)
    def test_refuses_each_missing_evidence(self):
        for key in ('origin','authorized','ready','at_rally','orders_safe'):
            self.runlua('evidence.'+key+'=false')
            self.assertEqual(self.ev('select(3,p:Prepare(evidence))'),'evidence_incomplete')
            self.runlua('evidence.'+key+'=true')
        self.assertEqual(self.ev('p.state'),'WAITING')
    def test_copy_does_not_allow_mutating_plan(self):
        self.runlua("ids[1]=9; route[1].position[1]=999; t,out=p:Prepare(evidence); out.units[1]=8; out.route[1].position[1]=888")
        self.assertEqual(self.ev('p.units[1]'),1)
        self.assertEqual(self.ev('p.route[1].position[1]'),30)
    def test_full_resolution_cannot_be_replayed(self):
        self.runlua('t,out=p:Prepare(evidence)')
        self.assertEqual(self.ev('p:Begin(t)'),(True,'in_flight_no_orders'))
        self.assertEqual(self.ev("p:Resolve(t,'accepted_all')"),(True,'released_model_only'))
        self.assertEqual(self.ev('p:Begin(t)'),(False,'stale'))
        self.assertEqual(self.ev('select(3,p:Prepare(evidence))'),'not_waiting')
    def test_unknown_and_partial_are_not_retried(self):
        for outcome in ('unknown','partial','error','anything'):
            self.runlua('p=assert(Plan.New(ids,rally,route,"x")); t=p:Prepare(evidence); assert(p:Begin(t))')
            self.assertEqual(self.ev("p:Resolve(t,'"+outcome+"')"),(False,'manual_reconciliation_required'))
            self.assertEqual(self.ev('p.state'),'UNCERTAIN')
            self.assertEqual(self.ev('select(3,p:Prepare(evidence))'),'not_waiting')
    def test_lost_response_stays_in_flight(self):
        self.runlua('t=p:Prepare(evidence); assert(p:Begin(t))')
        self.assertEqual(self.ev('p:Cancel(t)'),(False,'stale'))
        self.assertEqual(self.ev('select(3,p:Prepare(evidence))'),'not_waiting')
    def test_cancel_before_begin_releases_reservation(self):
        self.runlua('t=p:Prepare(evidence)')
        self.assertEqual(self.ev('p:Cancel(t)'),(True,'cancelled_no_orders'))
        self.assertEqual(self.ev('p:Begin(t)'),(False,'stale'))
        self.assertEqual(self.ev('select(3,p:Prepare(evidence))'),'prepared_model_only')
    def test_rejects_invalid_units_routes_and_coordinates(self):
        for args in ("{1,1},rally,route,'x'", "{},rally,route,'x'", "{[1]=1,[3]=2},rally,route,'x'", "ids,{0/0,0,0},route,'x'", "ids,rally,{{action='attack',position={1,2,3}}},'x'", "ids,rally,{},'x'"):
            result=self.ev('Plan.New('+args+')')
            self.assertIsNone(result[0],args)

if __name__=='__main__': unittest.main()
