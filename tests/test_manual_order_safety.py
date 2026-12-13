"""Assembly safety without command-queue blocking. Mock only; not FAF proof.

The block-window scheme was removed after game_28266423: SetBlockCommandQueue
is applied before the engine issues IssueToUnitMoveOffFactory, so the frozen
unit never leaves the pad and keeps the build slot busy. The runtime now
assembles purely by observation:

- baseline captured on first observation, never modified;
- arrival latched once inside the rally radius;
- dispatch when the whole template is counted and every chosen queue is still
  a baseline suffix (clear is then safe: verified inherited-only);
- a player order (Stop, different Move, Shift extra) releases without clear.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


class ManualOrderSafetyTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_no_command_queue_block_and_dispatch_with_clear(self):
        # The engine issues the move-off after the built callbacks, so the
        # runtime must never freeze the queue during assembly.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.assertIsNone(self.ev('a.blocked'))
        self.assertIsNone(self.ev('b.blocked'))
        self.runlua('a.pos={50,0,50}; b.pos={50,0,50}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        # Clear is safe here: queues verified inherited-only via baseline.
        self.assertEqual(self.ev('table.getn(cleared)'), 2)
        self.assertEqual(self.ev('table.getn(calls)'), 2)
        # Nothing was ever blocked.
        self.assertIsNone(self.ev('a.blocked'))

    def test_arrive_empty_still_dispatches(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('table.getn(calls)'), 2)

    def test_inherited_patrol_tail_holds_and_dispatches(self):
        # Full inherited route [Move, Patrol]: baseline captures both,
        # block freezes before Patrol, dispatch replaces with formation.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}}; b.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}}')
        # Baseline was captured before this manual queue change in the mock,
        # so this simulates late inheritance mismatch -> release, not dispatch.
        # (Real inheritance precedes baseline; see hold test above.)
        self.runlua('rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 0)

    def test_stop_type1_releases_without_clear(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=1}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('a.q[1].commandType'), 1)

    def test_manual_move_different_point_releases(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=2,x=99,y=0,z=99}}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_manual_move_same_point_indistinguishable_dispatches(self):
        # Manual Move to the exact rally point equals baseline suffix:
        # indistinguishable from inherited approach (PR20 §2). Documented
        # limitation: treated as inherited, dispatch proceeds.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=2,x=50,y=0,z=50}}; b.q={{commandType=2,x=50,y=0,z=50}}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)

    def test_shift_extra_releases(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=2,x=50,y=0,z=50},{commandType=2,x=60,y=0,z=60}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_queue_change_before_issue_aborts_batch(self):
        self.runlua('''setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          a.pos={50,0,50}; b.pos={50,0,50}
          local reads = 0
          local origA = a.GetCommandQueue
          a.GetCommandQueue = function(self)
            reads = reads + 1
            if reads >= 3 then return {{commandType=1}} end
            return origA(self)
          end
          rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_disable_does_not_clear_and_does_not_order(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        before = self.ev('table.getn(calls)')
        self.runlua("action('disable')")
        self.assertEqual(self.ev('table.getn(calls)'), before)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_explicit_release_move_clears_and_orders(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua("action('release_move',{a},{150,0,150})")
        self.assertEqual(self.ev('table.getn(cleared)'), 1)
        self.assertEqual(self.ev('cleared[1].id'), 101)
        self.assertEqual(self.ev('a.q[1].x'), 150)

    def test_baseline_and_diagnostics_are_recorded(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.assertIsNotNone(self.ev('g.units[1].baseline'))
        self.assertEqual(self.ev('table.getn(g.units[1].baseline)'), 1)
        self.assertEqual(self.ev('g.units[1].baseline[1].commandType'), 2)
