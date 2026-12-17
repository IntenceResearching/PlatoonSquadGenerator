"""v103: correction window for dispatched squads, confirmed-route keeping and order hints.

Evidence: game_28282026 (v102). A complete air squad (10/10) waited about 6200
ticks on no_route because the UI route sample aged out; the route was accepted
only at tick 9197. v103 keeps the last UI-confirmed route while the rally is the
same, sends with it, and corrects units still inside the window if the factory
route changes. Foreign orders, a moved rally and leaving the window forget the
squad as before. Order hints from the UI only mark records for an immediate check.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-103/PlatoonSquadGenerator/lua/runtime.lua'

ROUTE_A = '''{ {action='move',position={50,0,50}}, {action='patrol',position={80,0,50}},
  {action='patrol',position={80,0,90}}, {action='patrol',position={40,0,90}} }'''
ROUTE_B = '''{ {action='move',position={50,0,50}}, {action='patrol',position={70,0,40}},
  {action='patrol',position={70,0,100}}, {action='patrol',position={30,0,100}} }'''


class DispatchCorrection(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')
        production.ManagerProductionTests.prepare(self)
        self.runlua(f'''
          root.rally={{50,0,50}}; g.rally={{50,0,50}}
          g.plans[g.planIndex].route={{}}; g.route={{}}
          g.units={{}}; g.seenLiveFactoryRoute=nil; g.nativeObservation=nil
          steps_a={ROUTE_A}; steps_b={ROUTE_B}
          now=1000; calls={{}}; logs={{}}
          u1=make(101,false,1); u2=make(102,false,1)
          u1.pos={{55,0,55}}; u2.pos={{56,0,55}}
          key='50.0,50.0'
        ''')

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def dispatch(self, progress1, progress2, steps='steps_a'):
        self.runlua(f'''
          function queueFrom(st,p) local q={{}}; for i=p+1,table.getn(st) do table.insert(q,{{commandType=2,x=st[i].position[1],y=0,z=st[i].position[3]}}) end; return q end
          u1.q=queueFrom({steps},{progress1}); u2.q=queueFrom({steps},{progress2})
          rt.dispatched={{{{g=g,army=1,units={{u1,u2}},steps={steps},rallyKey=key,tick=now,lastCheck=now,checkNow=false}}}}
        ''')

    def test_confirmed_route_is_kept_while_the_rally_is_unchanged(self):
        self.runlua('''
          g.seenLiveFactoryRoute=true; g.lastLiveRouteTick=0
          g.confirmedRoute=steps_a; g.confirmedKey=key; g.confirmedTick=0
          now=5000
        ''')
        self.assertEqual(self.ev('table.getn(rt:Route(g))'), 4)
        self.assertEqual(self.ev('table.getn(rt:Route(g))'), 4)

    def test_moved_rally_clears_the_confirmed_route(self):
        self.runlua('''
          g.seenLiveFactoryRoute=true; g.lastLiveRouteTick=0
          g.confirmedRoute=steps_a; g.confirmedKey=key; g.confirmedTick=0
          g.rally={60,0,50}; now=5000
        ''')
        self.assertEqual(self.ev('table.getn(rt:Route(g))'), 0)
        self.assertIsNone(self.ev('g.confirmedRoute'))

    def test_changed_route_is_reissued_to_units_inside_the_window(self):
        self.dispatch(1, 0)
        self.runlua('''
          g.confirmedRoute=steps_b; g.confirmedKey=key; g.confirmedTick=now
          now=now+30; rt:CorrectDispatchedTick()
        ''')
        self.assertTrue(self.ev("table.getn(calls)>0"))
        self.assertEqual(self.ev("rt.dispatched and table.getn(rt.dispatched) or 0"), 1)
        self.assertEqual(self.ev("rt.dispatched[1].steps[2].position[1]"), 70)
        self.assertIn('dispatch_corrected', self.ev("table.concat(logs,'\\n')"))

    def test_unit_past_two_points_keeps_its_route(self):
        self.dispatch(1, 2)
        self.runlua('''
          g.confirmedRoute=steps_b; g.confirmedKey=key; g.confirmedTick=now
          now=now+30; rt:CorrectDispatchedTick()
        ''')
        self.assertEqual(self.ev("table.getn(rt.dispatched[1].units)"), 1)
        self.assertEqual(self.ev("rt.dispatched[1].units[1]==u1"), True)
        self.assertEqual(self.ev("u2.q[1].x"), 80)

    def test_foreign_command_forgets_the_squad(self):
        self.dispatch(1, 0)
        self.runlua('''
          u2.q={{commandType=2,x=999,y=0,z=999}}
          now=now+30; rt:CorrectDispatchedTick()
        ''')
        self.assertEqual(self.ev('table.getn(rt.dispatched)'), 0)
        self.assertIn('reason=foreign', self.ev("table.concat(logs,'\\n')"))

    def test_leaving_the_window_forgets_the_squad(self):
        self.dispatch(2, 3)
        self.runlua('''
          g.confirmedRoute=steps_b; g.confirmedKey=key; g.confirmedTick=now
          now=now+30; rt:CorrectDispatchedTick()
        ''')
        self.assertEqual(self.ev('table.getn(rt.dispatched)'), 0)
        self.assertIn('reason=window_passed', self.ev("table.concat(logs,'\\n')"))

    def test_moved_rally_forgets_the_squad(self):
        self.dispatch(0, 0)
        self.runlua('g.rally={60,0,50}; now=now+30; rt:CorrectDispatchedTick()')
        self.assertEqual(self.ev('table.getn(rt.dispatched)'), 0)
        self.assertIn('reason=rally_moved', self.ev("table.concat(logs,'\\n')"))

    def test_checks_respect_the_cadence(self):
        self.dispatch(1, 0)
        self.runlua('g.confirmedRoute=steps_b; g.confirmedKey=key; g.confirmedTick=now; now=now+10; rt:CorrectDispatchedTick()')
        self.assertEqual(self.ev('rt.dispatched[1].lastCheck'), 1000)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_at_most_two_checks_per_tick(self):
        self.runlua('''
          rt.dispatched={}
          for i=1,3 do
            local x=make(200+i,false,1); x.q={}
            for _,s in ipairs(steps_a) do table.insert(x.q,{commandType=2,x=s.position[1],y=0,z=s.position[3]}) end
            table.insert(rt.dispatched,{g=g,army=1,units={x},steps=steps_a,rallyKey=key,tick=now,lastCheck=now-100,checkNow=false})
          end
          now=now+30; rt:CorrectDispatchedTick()
        ''')
        self.assertEqual(self.ev('rt.dispatched[1].lastCheck+0'), 1030)
        checked = self.ev("(rt.dispatched[1].checkNow==false and 1 or 0)+(rt.dispatched[2] and rt.dispatched[2].lastCheck==1030 and 1 or 0)+(rt.dispatched[3] and rt.dispatched[3].lastCheck==1030 and 1 or 0)")
        self.assertEqual(checked, 2)

    def test_order_hint_marks_only_matching_records_for_a_check(self):
        self.dispatch(0, 0)
        self.runlua("rt:OrderHint(2,{'101'})")
        self.assertEqual(self.ev('rt.dispatched[1].checkNow'), False)
        self.runlua("rt:OrderHint(1,{'999'})")
        self.assertEqual(self.ev('rt.dispatched[1].checkNow'), False)
        self.runlua("rt:OrderHint(1,{'101'}); now=now+1; rt:CorrectDispatchedTick()")
        self.assertEqual(self.ev('rt.dispatched[1].lastCheck'), 1001)


if __name__ == '__main__':
    unittest.main()


class OrderHintWiring(unittest.TestCase):
    """The UI hook and the sim callback branch are present; they run only in FAF."""

    def test_ui_reports_orders_as_hints_only(self):
        ui = (ROOT / 'experiments/rally-103/PlatoonSquadGenerator/lua/ui.lua').read_text(encoding='utf-8')
        self.assertIn("import,'/lua/ui/game/commandmode.lua'", ui.replace(' ', ''))
        self.assertIn("action='orderHint'", ui)
        self.assertIn('InstallOrderHint()', ui)

    def test_sim_routes_hints_before_the_generic_service(self):
        hook = (ROOT / 'experiments/rally-103/PlatoonSquadGenerator/hook/lua/SimCallbacks.lua').read_text(encoding='utf-8')
        self.assertLess(hook.index("data.action=='orderHint'"), hook.index('service.Request(Runtime'))
        self.assertIn('Runtime:OrderHint(', hook)


class RouteKeptOnOldPackage(unittest.TestCase):
    def test_v102_would_refuse_the_route_after_it_ages_out(self):
        # Sanity for the new test: the v102 runtime has no confirmed-route memory.
        text = (ROOT / 'experiments/rally-102/PlatoonSquadGenerator/lua/runtime.lua').read_text(encoding='utf-8')
        self.assertNotIn('confirmedRoute', text)
