"""Player-order safety for the hybrid assembly model. Mock only; not FAF proof.

Two schemes were already rejected in game:
- SetBlockCommandQueue (v23) froze the engine's own move-off, so units never
  left the factory pad and the build slot stayed busy (game_28266423);
- passively waiting for units to walk through the rally point (v24) never
  worked: the inherited Patrol is a loop that only grazes the rally radius,
  so units circled away and timed out (game_28266541).

The hybrid model used now: the factory rally and Patrol are METADATA. As soon as
a unit clears the pad the squad takes it over, clears the inherited queue (which
cancels the Patrol) and drives it to its OWN slot around the rally point, so
units never stack and the formation survives. When the whole template is
assembled, the squad is dispatched once along the factory Patrol route.

Guarantees checked here:
- the stock departure is never touched;
- assembly never sends two units to the same coordinate;
- a real player order (Stop, a move elsewhere, a shift-queued extra) releases
  the unit without clearing its queue.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


class ManualOrderSafetyTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_stock_departure_is_never_blocked(self):
        # The engine issues the move-off after the built callbacks, so the
        # command queue must never be frozen. Clearing after the unit is already
        # clear of the pad is fine - that is the takeover, not a departure block.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.assertIsNone(self.ev('a.blocked'))
        self.assertIsNone(self.ev('b.blocked'))
        self.assertEqual(self.ev('table.getn(g.units)'), 2)   # buffered, not stuck

    def test_each_unit_gets_its_own_slot_not_the_rally_coordinate(self):
        # The core rule of the hybrid model: units must not be sent to one point.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        # Slot 1 IS the rally point by design; every other unit must be offset.
        first = (self.ev('g.units[1].slotPos[1]'), self.ev('g.units[1].slotPos[3]'))
        second = (self.ev('g.units[2].slotPos[1]'), self.ev('g.units[2].slotPos[3]'))
        self.assertNotEqual(first, second)
        self.assertGreater(abs(second[0] - 50) + abs(second[1] - 50), 1)

    def test_patrol_is_cancelled_during_assembly_and_reissued_on_dispatch(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        # Takeover clears the inherited queue: the Patrol is cancelled here.
        self.assertEqual(self.ev('table.getn(cleared)'), 2)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 0)
        self.runlua('arrive(a); arrive(b); rt:Tick()')
        # ...and the factory route is issued again once the squad is complete.
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('dispatchCalls()[2][1]'), 'patrol')

    def test_arrive_empty_still_dispatches(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('table.getn(dispatchCalls())'), 2)

    def test_inherited_patrol_tail_is_replaced_not_followed(self):
        # A unit carrying the full inherited [Move, Patrol] route must still be
        # assembled: the squad owns movement, so the tail is discarded.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}}')
        self.runlua('rt:Tick()')
        self.assertIsNotNone(self.ev('g.units[1].slotPos'))
        self.assertEqual(self.ev('g.units[1].commandType'), None)

    def test_stop_type1_releases_without_clear(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=1}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        # The queue was cleared once at takeover; the player's Stop (which
        # arrived afterwards) is untouched.
        self.assertEqual(self.ev('a.q[1].commandType'), 1)

    def test_manual_move_different_point_releases(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=2,x=99,y=0,z=99}}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)

    def test_shift_extra_releases(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=2,x=50,y=0,z=50},{commandType=2,x=60,y=0,z=60}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_disable_does_not_clear_and_does_not_order(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        before = self.ev('table.getn(calls)')
        self.runlua("action('disable')")
        self.assertEqual(self.ev('table.getn(calls)'), before)

    def test_explicit_release_move_clears_and_orders(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua("action('release_move',{a},{150,0,150})")
        self.assertEqual(self.ev('cleared[1].id'), 101)
        self.assertEqual(self.ev('a.q[1].x'), 150)

    def test_baseline_and_diagnostics_are_recorded(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.assertIsNotNone(self.ev('g.units[1].baseline'))
        self.assertEqual(self.ev('table.getn(g.units[1].baseline)'), 1)
        self.assertEqual(self.ev('g.units[1].baseline[1].commandType'), 2)
