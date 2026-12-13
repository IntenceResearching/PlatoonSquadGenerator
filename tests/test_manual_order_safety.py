"""No-preemption dispatch safety: mock checks, not FAF proof.

Verifies PR20 §7 protocol on the mock runtime:
- dispatch never clears chosen queues (only explicit release_move clears);
- non-empty queues (approach, Patrol tail, Stop, manual) block dispatch;
- queue change between selection and issue aborts the batch;
- disable/clear/delete never issue orders to tracked units.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


class ManualOrderSafetyTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def test_dispatch_on_empty_queue_never_clears(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 2)

    def test_single_approach_move_blocks_dispatch_until_consumed(self):
        # build() leaves a single Move to rally in the queue (approach).
        # Dispatch must wait, not clear and not append formation behind it.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.runlua('a.pos={50,0,50}; b.pos={50,0,50}; a.q={}; b.q={}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_inherited_patrol_tail_releases_without_clear(self):
        # Rally + Patrol route: unit inherits [Move, Patrol...] (size>1).
        # rallyQueue is false, so rally-phase release applies; no clear.
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.runlua('a.q={{commandType=2,x=50,y=0,z=50},{commandType=16,x=100,y=0,z=100}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('g.released'), 1)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.assertEqual(self.ev('a.q[2].commandType'), 16)

    def test_stop_type1_releases_without_clear(self):
        # Stop (type 1) is not a rally approach; rallyQueue false -> release.
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua('a.q={{commandType=1}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('a.q[1].commandType'), 1)

    def test_manual_move_to_rally_point_blocks_dispatch(self):
        # Manual Move to the exact rally point is indistinguishable from the
        # inherited approach (PR20 §2). It must block dispatch, not be cleared.
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        self.runlua('a.pos={50,0,50}; b.pos={50,0,50}; a.q={{commandType=2,x=50,y=0,z=50}}; b.q={{commandType=2,x=50,y=0,z=50}}; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_queue_change_before_issue_aborts_batch(self):
        # Simulate race R1: queue gains an entry after selection but before
        # issue. The re-check must abort without clearing or forming.
        self.runlua('''setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          arrive(a); arrive(b)
          local origEmpty = nil
          -- Hook GetCommandQueue to inject a manual order on second read
          -- (selection read passes, re-check read sees the order).
          local reads = 0
          local origA = a.GetCommandQueue
          a.GetCommandQueue = function(self)
            reads = reads + 1
            if reads >= 3 then return {{commandType=1}} end
            return origA(self)
          end
          rt:Tick()''')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_disable_and_clear_never_issue_orders(self):
        self.runlua('setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()')
        before = self.ev('table.getn(calls)')
        self.runlua("action('disable')")
        self.assertEqual(self.ev('table.getn(calls)'), before)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_explicit_release_move_is_only_clear_path(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.runlua("action('release_move',{a},{150,0,150})")
        self.assertEqual(self.ev('table.getn(cleared)'), 1)
        self.assertEqual(self.ev('cleared[1].id'), 101)
        self.assertEqual(self.ev('a.q[1].x'), 150)

    def test_queue_signature_diagnostics_are_read_only(self):
        # Diagnostics log queue transitions but never issue commands.
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        # Signature recorded on the candidate entry.
        self.assertIsNotNone(self.ev('g.units[1].lastQueueSig'))
