"""v102: units gather at the group rally even while the patrol route is missing.

game_28281947 (v101), group 2: five units left the ground factory around tick
1300-1400 but received their approach order only at tick 4482, when a route
became visible again. TickGroup returned at the route check before it set
stageNeeded, so StageFactoryExit never ran. The route must still gate dispatch
of a complete squad, and only that.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-102/PlatoonSquadGenerator/lua/runtime.lua'


class StageWithoutRoute(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')
        production.ManagerProductionTests.prepare(self)
        self.runlua('''
          root.rally={50,0,50}; g.rally={50,0,50}
          g.template={{blueprint='tank',count=5}}; g.required={tank=5}
          g.units={}; g.plans[g.planIndex].route={}; g.route={}
          g.seenLiveFactoryRoute=nil; g.nativeObservation=nil
          for i=1,5 do
            local u=make(100+i,false); u.pos={60+i,0,60}
            table.insert(g.units,{object=u,blueprint='tank',producer=root,
              phase='held',staged=false,tick=0,heldTick=0,lastTarget=nil})
          end
          now=10
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_held_units_are_sent_to_rally_without_a_route(self):
        self.assertEqual(self.ev('#rt:Route(g)'), 0)
        self.runlua('now=10; rt:Tick(); now=20; rt:Tick()')
        self.assertTrue(self.ev("#calls>0 and calls[#calls][1]=='move'"))
        self.assertIn('approach_issued', self.ev("table.concat(logs,'\\n')"))
        self.assertEqual(self.ev('#rt:Route(g)'), 0)

    def test_complete_squad_still_waits_for_the_route(self):
        self.runlua('''
          now=10; rt:Tick(); now=20; rt:Tick()
          for _,e in ipairs(g.units) do e.staged=true; e.phase='held'; e.stage=nil end
          for _,e in ipairs(g.units) do e.object.pos={50,0,50} end
          now=40; rt:Tick()
        ''')
        self.assertNotIn('route_submitted', self.ev("table.concat(logs,'\\n')"))


if __name__ == '__main__':
    unittest.main()
