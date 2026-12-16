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
        """Dispatch is exactly: one group IssueFormMove near rally, then the
        factory route as Patrol/Move steps."""
        self.no_editor_route()
        self.runlua('''
          factoryRoute({{100,0,100},{200,0,200}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # First call: group FormMove near rally with ALL units.
        self.assertEqual(self.ev('%s[1][1]' % dc), 'move')
        self.assertEqual(self.ev('table.getn(%s[1][2])' % dc), 2)
        self.assertGreater(self.ev('%s[1][3][1]' % dc), 50)
        self.assertEqual(self.ev('%s[1][3][3]' % dc), 50)
        # Second call: patrol to first route point.
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        # Third call: patrol to second route point.
        self.assertEqual(self.ev('%s[3][1]' % dc), 'patrol')

    # --- Source unavailability: factory queue empty, baseline used ---

    def test_factory_queue_unreadable_falls_through_to_baseline(self):
        """When the factory queue cannot be read (nil: factory dead/captured
        or GetCommandQueue returns non-table), the mod falls back to the
        inherited unit baseline. This is the only time the baseline is used:
        a readable but empty factory queue means 'route deleted' (see
        test_full_route_deletion_no_dispatch_on_old_route)."""
        self.no_editor_route()
        self.runlua('''
          a=build(root,101); b=build(root,102)
          a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=238,y=0,z=110},{commandType=16,x=234,y=0,z=181}}
          b.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=238,y=0,z=110},{commandType=16,x=234,y=0,z=181}}
          root.GetCommandQueue=function() return nil end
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

    # --- Attack ground command ---

    def test_attack_ground_command_dispatched_as_formattack(self):
        """Attack (ground) commands in the factory route are dispatched as
        IssueFormAttack, preserving the position."""
        self.no_editor_route()
        self.runlua('''
          factoryAttack({{100,0,100},{200,0,200}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove to rally + 2 attack steps.
        self.assertEqual(self.ev('table.getn(%s)' % dc), 3)
        self.assertEqual(self.ev('%s[1][1]' % dc), 'move')
        self.assertEqual(self.ev('%s[2][1]' % dc), 'attack')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[3][1]' % dc), 'attack')
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 200)

    # --- AggressiveMove command ---

    def test_aggressive_move_dispatched_as_formaggressivemove(self):
        """AggressiveMove commands are dispatched as IssueFormAggressiveMove."""
        self.no_editor_route()
        self.runlua('''
          factoryAggro({{100,0,100}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        self.assertEqual(self.ev('table.getn(%s)' % dc), 2)
        self.assertEqual(self.ev('%s[1][1]' % dc), 'move')
        self.assertEqual(self.ev('%s[2][1]' % dc), 'aggressiveMove')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)

    # --- Entity-targeted attack skipped ---

    def test_entity_targeted_attack_skipped_not_converted(self):
        """Entity-targeted attack commands (order.target set) are SKIPPED, not
        silently converted to ground attack. Other route commands are preserved.
        The entity attack cannot be reproduced as a group order: the target
        entity may not exist for the squad."""
        self.no_editor_route()
        self.runlua('''
          root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'},
            {commandType=16,x=100,y=0,z=100},
            {commandType=10,x=200,y=0,z=200,target={id=999}},
            {commandType=16,x=300,y=0,z=300}}
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove + 2 patrol (100, 300). The entity attack at 200 is SKIPPED.
        self.assertEqual(self.ev('table.getn(%s)' % dc), 3)
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[3][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 300)

    def test_only_entity_targeted_commands_produce_empty_route(self):
        """If ALL route commands are entity-targeted, the route is empty and
        the squad waits (no dispatch on a route that cannot be reproduced)."""
        self.no_editor_route()
        self.runlua('''
          factoryAttackEntity({{100,0,100},{200,0,200}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'no_route')

    # --- Mixed route: Move, Patrol, Attack ---

    def test_mixed_route_preserves_order_and_types(self):
        """A route with mixed command types (Patrol, Attack, AggressiveMove)
        preserves order, coordinates and types."""
        self.no_editor_route()
        self.runlua('''
          root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'},
            {commandType=16,x=100,y=0,z=100},
            {commandType=10,x=200,y=0,z=200},
            {commandType=35,x=300,y=0,z=300}}
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove + patrol(100) + attack(200) + aggressiveMove(300)
        self.assertEqual(self.ev('table.getn(%s)' % dc), 4)
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[3][1]' % dc), 'attack')
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 200)
        self.assertEqual(self.ev('%s[4][1]' % dc), 'aggressiveMove')
        self.assertEqual(self.ev('%s[4][3][1]' % dc), 300)

    # --- Full deletion: all sources empty ---

    def test_full_deletion_all_sources_empty_squad_waits(self):
        """When the factory route is fully deleted AND the UI observation is
        stale AND baselines have no route commands, the squad waits.

        An empty factory sim queue alone does NOT prove deletion (FAF may store
        patrol outside the sim-side GetCommandQueue). Route deletion is only
        confirmed when ALL sources are empty: factory sim queue empty, UI
        observation stale or absent, and unit baselines have no route commands.
        """
        self.no_editor_route()
        # First batch: factory has route, dispatched normally.
        self.runlua('''
          factoryRoute({{100,0,100},{200,0,200}})
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        # Delete factory route. New units have NO patrol in their queue (the
        # factory no longer issues patrol to built units when it has none).
        # UI observation is stale (>120 ticks old).
        self.runlua('''
          factoryRouteClear()
          g.nativeObservation={status='ok',observedTick=0,receivedTick=0,
            route={{action='patrol',position={100,0,100}}}}
          c=build(root,103); d=build(root,104)
          -- New units have only the move-off command, no patrol tail.
          c.q={{commandType=2,x=50,y=0,z=50}}
          d.q={{commandType=2,x=50,y=0,z=50}}
          now=200; rt:Tick()
        ''')
        # No new dispatch: factory sim queue empty, UI observation stale
        # (age=200 > 120), baselines have no route commands.
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'no_route')

    # --- Unsupported command type skipped, not converted ---

    def test_unsupported_command_type_skipped_not_converted(self):
        """A command type not in the supported set (Move/Patrol/Attack/
        AggressiveMove) is SKIPPED, not silently converted to Move or Patrol.
        Build and Stop commands in the factory queue are ignored."""
        self.no_editor_route()
        self.runlua('''
          root.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'},
            {commandType=1},
            {commandType=16,x=100,y=0,z=100},
            {commandType=15,target={id=888}},
            {commandType=16,x=200,y=0,z=200}}
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove + patrol(100) + patrol(200). Stop(1) and Guard(15) skipped.
        self.assertEqual(self.ev('table.getn(%s)' % dc), 3)
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[3][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 200)

    # --- UI observation staleness ---

    def test_stale_ui_observation_not_used(self):
        """When the UI observation is stale (>120 ticks), it is NOT used. The
        mod falls through to the baseline (if the factory queue is unreadable)
        or waits (if no other source has a route)."""
        self.no_editor_route()
        self.runlua('''
          a=build(root,101); b=build(root,102)
          a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=238,y=0,z=110}}
          b.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=50,y=0,z=50},
               {commandType=16,x=238,y=0,z=110}}
          g.nativeObservation={status='ok',observedTick=0,receivedTick=0,
            route={{action='patrol',position={999,0,999}}}}
          root.GetCommandQueue=function() return nil end
          now=200; rt:Tick()
        ''')
        # UI obs stale (tick 0 vs now 200 = 200 > 120). Falls through to baseline.
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # Route from baseline (patrol at 50, 238), NOT from stale UI obs (999).
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 50)
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 238)

    # --- game_28270268 reproduction: sim queue empty, UI observation has route ---

    def test_sim_queue_empty_but_ui_observation_has_route_dispatches(self):
        """Reproduces game_28270268: the factory's sim-side GetCommandQueue()
        is readable but contains NO patrol commands (FAF stores factory patrol
        outside the sim-side command queue). The UI-side CaptureFactory reads
        13 commands / route=12 via GetUnitById (UserUnit). The UI observation
        is accepted (native_route_accepted route=12). Before the fix, the empty
        sim queue blocked the fallback to the UI observation, causing the squad
        to stay no_route with 16/16 ready. After the fix, the UI observation
        provides the route and the squad dispatches."""
        self.no_editor_route()
        # Factory sim queue: readable but has only build commands, NO patrol.
        # This is what the real FAF engine returns for a factory with a Patrol set.
        self.runlua('''
          factoryRouteClear()
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        # Squad assembled but no route from any source yet.
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('rt:Snapshot(1).reason'), 'no_route')
        # UI observation arrives with a route (simulating CaptureFactory reading
        # the factory queue from the UI side, which sees patrol commands the
        # sim-side GetCommandQueue does not).
        self.runlua('''
          g.nativeObservation={status='ok',observedTick=now,receivedTick=now,
            route={{action='patrol',position={100,0,100}},
                   {action='patrol',position={200,0,200}}}}
          rt:Tick()
        ''')
        # Now the UI observation provides the route. Squad dispatches.
        self.assertEqual(self.ev('g.sent'), 1)
        dc = 'dispatchCalls()'
        # FormMove to rally + 2 patrol steps from UI observation.
        self.assertEqual(self.ev('%s[1][1]' % dc), 'move')
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 100)
        self.assertEqual(self.ev('%s[3][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 200)

    def test_no_route_source_diagnostic_logged(self):
        """When no route source has a route, a diagnostic log line is emitted
        showing the state of each source. This makes a stuck squad traceable."""
        self.no_editor_route()
        self.runlua('''
          factoryRouteClear()
          a=build(root,101); b=build(root,102)
          now=30; rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 0)
        # The diagnostic should appear in logs.
        log_count = self.ev('table.getn(logs)')
        has_diag = False
        for i in range(1, log_count + 1):
            entry = self.ev('logs[%d]' % i)
            if entry and 'no_route_source' in str(entry):
                has_diag = True
                break
        self.assertTrue(has_diag, 'no_route_source diagnostic not logged')


if __name__ == '__main__':
    unittest.main()
