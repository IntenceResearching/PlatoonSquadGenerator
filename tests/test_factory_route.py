"""Actual factory Patrol route for un-dispatched squads.

The squad's route must match the factory's CURRENT Patrol while the squad is
assembling. At dispatch time the mod captures the live route and queues it
after the group IssueFormMove. Route changes (add/move/remove) take effect
even one tick before dispatch. Already-dispatched squads are never redirected.

Sources checked (freshness):
  - Factory live command queue (sim, zero latency): PRIMARY.
  - UI observation (~1s via frame polling + sync): backup.
  - Inherited unit baseline (snapshot at rollout): last resort, stale.

The nativeRouteCache is for post-dispatch Snapshot reporting only; it never
overrides fresh data.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


class FactoryRouteTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def no_editor_route(self):
        self.runlua('setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end')

    # --- Source priority: factory queue overrides baseline ---

    def test_factory_queue_is_primary_source_over_baseline(self):
        """The factory's live command queue (zero latency) takes priority over
        the inherited unit baseline (snapshot at rollout)."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{180,0,180},{190,0,190}})
          a=build(root,101); b=build(root,102)
          a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=100,y=0,z=100},{commandType=16,x=110,y=0,z=110}}
          b.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=100,y=0,z=100},{commandType=16,x=110,y=0,z=110}}
          now=30; rt:Tick()
        ''')
        # Factory queue has patrol to {180,190}; baseline has patrol to {100,110}.
        # Factory queue must win (fresher).
        self.assertEqual(self.ev('table.getn(rt:Route(g))'), 2)
        self.assertEqual(self.ev('rt:Route(g)[1].position[1]'), 180)
        self.assertEqual(self.ev('rt:Route(g)[2].position[1]'), 190)

    # --- Route changes immediately before dispatch ---

    def test_route_change_one_tick_before_dispatch(self):
        """Adding a patrol point one tick before dispatch is reflected in the
        dispatched route."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100}})
          a=build(root,101)
          now=30; rt:Tick()
        ''')
        # One unit, incomplete squad -- not dispatched yet.
        self.assertEqual(self.ev('g.sent'), 0)
        # Add a second unit and change the factory route.
        self.runlua('''
          b=build(root,102)
          factoryRoute({{100,0,100},{200,0,200}})
          now=60; rt:Tick()
        ''')
        # Squad complete, dispatched with the CHANGED route (2 points).
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove to rally + 2 patrol steps.
        self.assertEqual(self.ev('table.getn(%s)' % dc), 3)
        self.assertEqual(self.ev('%s[1][1]' % dc), 'move')
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[3][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 200)

    def test_route_point_removed_before_dispatch(self):
        """Removing a patrol point before dispatch is reflected."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100},{200,0,200},{300,0,300}})
          a=build(root,101)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 0)
        # Remove the last point (change to 2-point route).
        self.runlua('''
          b=build(root,102)
          factoryRoute({{100,0,100},{200,0,200}})
          now=60; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        self.assertEqual(self.ev('table.getn(%s)' % dc), 3)
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 200)

    # --- Full route deletion ---

    def test_full_route_deletion_no_dispatch_on_old_route(self):
        """When the factory patrol is fully deleted, the squad does NOT dispatch
        on the old route. It waits for a route."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100},{200,0,200}})
          a=build(root,101)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 0)
        # Delete the route and add the second unit.
        self.runlua('''
          factoryRouteClear()
          b=build(root,102)
          now=60; rt:Tick()
        ''')
        # Squad complete but route is empty -> no dispatch.
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'no_route')

    # --- Two consecutive squads with route change between dispatches ---

    def test_two_squads_route_change_between_dispatches(self):
        """The first squad dispatches on route A; the route changes to B; the
        second squad dispatches on route B, not A."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100},{110,0,110}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 110)
        # Change route to B.
        self.runlua('''
          factoryRoute({{200,0,200},{210,0,210}})
          c=build(root,103); d=build(root,104)
          now=60; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 2)
        # Second dispatch uses route B.
        # Batch 1: [1]=FormMove, [2]=patrol 100, [3]=patrol 110.
        # Batch 2: [4]=FormMove, [5]=patrol 200, [6]=patrol 210.
        self.assertEqual(self.ev('%s[5][3][1]' % dc), 200)
        self.assertEqual(self.ev('%s[6][3][1]' % dc), 210)

    # --- Already-dispatched squad orders unchanged ---

    def test_dispatched_squad_orders_not_redirected(self):
        """After dispatch, changing the factory route does not redirect the
        already-dispatched squad. The mod does not re-issue orders to
        dispatched units."""
        self.runlua('''
          setup(); a=build(root,101); b=build(root,102)
          a.pos={50,0,50}; b.pos={60,0,60}; now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        calls_before = self.ev('table.getn(%s)' % dc)
        # Change the editor route (simulates factory route change).
        self.runlua("action('move',{}, {999,0,999}); now=60; rt:Tick()")
        # No new dispatch calls for the already-sent squad.
        self.assertEqual(self.ev('table.getn(%s)' % dc), calls_before)
        self.assertEqual(self.ev('g.sent'), 1)

    # --- Patrol point order and coordinates preserved ---

    def test_patrol_point_order_and_coordinates_preserved(self):
        """The dispatched route preserves the factory's patrol point order and
        coordinates exactly."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100},{200,0,200},{300,0,300},{400,0,400}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove to rally + 4 patrol steps.
        self.assertEqual(self.ev('table.getn(%s)' % dc), 5)
        expected = [100, 200, 300, 400]
        for i, x in enumerate(expected):
            idx = i + 2  # dispatchCalls()[1] is FormMove, [2..5] are patrol
            self.assertEqual(self.ev('%s[%d][3][1]' % (dc, idx)), x, f'point {i}')
            self.assertEqual(self.ev('%s[%d][1]' % (dc, idx)), 'patrol')

    # --- Correct sequence: one group FormMove, then route ---

    def test_sequence_one_group_formmove_then_route(self):
        """Dispatch is exactly: one group IssueFormMove to rally, then the
        factory route as Patrol/Move steps."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100},{200,0,200}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # First call: group FormMove to rally with ALL units.
        self.assertEqual(self.ev('%s[1][1]' % dc), 'move')
        self.assertEqual(self.ev('table.getn(%s[1][2])' % dc), 2)
        self.assertEqual(self.ev('%s[1][3][1]' % dc), 50)
        self.assertEqual(self.ev('%s[1][3][3]' % dc), 50)
        # Second call: patrol to first route point.
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        # Third call: patrol to second route point.
        self.assertEqual(self.ev('%s[3][1]' % dc), 'patrol')

    # --- Source unavailability: factory queue empty, baseline used ---

    def test_factory_queue_empty_falls_through_to_baseline(self):
        """When the factory's command queue has no patrol commands (but is
        readable), the mod falls through to the inherited unit baseline.
        This handles engine builds where the factory stores patrol outside
        its command queue."""
        self.no_editor_route()
        self.runlua('''
          factoryRouteClear()
          a=build(root,101); b=build(root,102)
          a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=238,y=0,z=110},{commandType=16,x=234,y=0,z=181}}
          b.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=238,y=0,z=110},{commandType=16,x=234,y=0,z=181}}
          now=30; rt:Tick()
        ''')
        # Route from baseline (3 points: rally, 238, 234).
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 50)
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 238)
        self.assertEqual(self.ev('%s[4][3][1]' % dc), 234)

    # --- nativeRouteCache does not override fresh data ---

    def test_cache_does_not_override_fresh_factory_route(self):
        """The nativeRouteCache from a previous dispatch does not override the
        factory's current route for the next batch."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        # Cache now holds route {100}. Change factory route to {200}.
        self.runlua('''
          factoryRoute({{200,0,200}})
          c=build(root,103); d=build(root,104)
          now=60; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 2)
        dc = 'dispatchCalls()'
        # Second batch uses {200}, NOT cached {100}.
        # Batch 1: [1]=FormMove rally, [2]=patrol 100.
        # Batch 2: [3]=FormMove rally, [4]=patrol 200.
        self.assertEqual(self.ev('%s[4][3][1]' % dc), 200)

    def test_cache_does_not_override_deleted_route(self):
        """When the route is deleted, the cache from the previous dispatch is
        NOT used. The squad waits."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        # Delete the route and build the next batch.
        self.runlua('''
          factoryRouteClear()
          c=build(root,103); d=build(root,104)
          now=60; rt:Tick()
        ''')
        # No dispatch: route deleted, cache not used.
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'no_route')

    # --- First patrol point at rally not removed ---

    def test_first_patrol_point_at_rally_preserved(self):
        """The first patrol entry (which the engine seats at the rally point)
        is NOT removed. Removing it would change the patrol cycle."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{50,0,50},{100,0,100},{200,0,200}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove to rally + 3 patrol steps (rally, 100, 200).
        self.assertEqual(self.ev('table.getn(%s)' % dc), 4)
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 50)
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[4][3][1]' % dc), 200)

    # --- Post-dispatch route reporting via cache ---

    def test_post_dispatch_route_reported_via_cache(self):
        """After dispatch, Route(g) and Snapshot still report the route the
        squad was sent along (via the cache), even though g.units is empty."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100},{200,0,200}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        # Route still reported via cache.
        self.assertEqual(self.ev('table.getn(rt:Route(g))'), 2)
        self.assertNotEqual(self.ev('rt:Snapshot(1).reason'), 'no_route')


if __name__ == '__main__':
    unittest.main()
