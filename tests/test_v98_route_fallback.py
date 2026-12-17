"""v98: a temporarily invisible factory route must not freeze dispatch.

game_28281570: group 1 lost its route at tick 23575 and logged reason=no_route
until the fault, with `no_route_source factory_queue=readable_empty
ui_observation=none baselines=2`. The factory queue read empty, the UI sample was
gone (the manager was collapsed) and the two inherited queues were refused by a
sticky "a live route was seen once" guard that had no way out.

A queue captured at or after the last live route belongs to a unit built while
that route existed, so it is current evidence, not a stale one.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture
import test_manager_production as production

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'experiments/rally-98/PlatoonSquadGenerator/lua/runtime.lua'


class RouteFallback(unittest.TestCase):
    def setUp(self):
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().Runtime = self.lua.execute(RUNTIME.read_text(encoding='utf-8'))
        self.lua.execute('rt=Runtime.New(); root=make(10,true); template(root); assert(rt:Configure(1,root)); g=rt.current[1]')
        production.ManagerProductionTests.prepare(self)
        self.runlua('''
          root.q={}; g.rally={x=50,y=0,z=50}
          -- No editor route: the group must rely on the native factory route,
          -- which is exactly the situation in the log.
          g.route={}; if g.plans[g.planIndex] then g.plans[g.planIndex].route={} end
          g.seenLiveFactoryRoute=true; g.lastLiveRouteTick=100
          a=build(root,101)
        ''')

    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_queue_captured_after_the_live_route_is_accepted(self):
        self.runlua('''
          g.units[1].baseline={{commandType=10,x=300,y=0,z=300}}
          g.units[1].baselineTick=200
          now=210
          local route=rt:Route(g)
          assert(table.getn(route)>0, 'a post-route unit queue must still give the route')
        ''')

    def test_older_queue_is_still_refused(self):
        self.runlua('''
          -- Captured before the last live route: the player may have changed it
          -- since, so reviving this route would dispatch in the wrong direction.
          g.units[1].baseline={{commandType=10,x=300,y=0,z=300}}
          g.units[1].baselineTick=50
          now=60
          local route=rt:Route(g)
          assert(table.getn(route)==0, 'a pre-route queue must not be resurrected')
        ''')

    def test_no_baseline_at_all_still_waits(self):
        self.runlua('''
          g.units[1].baseline=nil; g.units[1].baselineTick=nil
          now=210
          local route=rt:Route(g)
          assert(table.getn(route)==0, 'without evidence the group must keep waiting')
        ''')


if __name__ == '__main__':
    unittest.main()
