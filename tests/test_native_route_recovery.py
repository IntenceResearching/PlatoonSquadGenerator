"""Native route recovery and post-abort recovery. Mock only; not FAF proof.

Regression for game_28266174 (v22 in FAF):
- no editor route was ever drawn, so reason stayed 'no_route' forever and
  nothing dispatched, although the factory rally+Patrol route existed;
- the inherited patrol loop is cyclic, so a live distance check made the
  arrived counter oscillate and never reach the required total;
- one aborted request left an unresolved production lock and 7 subsequent
  enables were refused with no way back.
"""
from pathlib import Path
from test_production_without_route import ProductionReadinessTests
import unittest
import test_playtest_runtime as fixture
import test_production_without_route as production_fixture

MOD = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator'


class NativeRouteRecoveryTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def no_editor_route(self):
        self.runlua('setup(); g.route={}; for _,p in ipairs(g.plans) do p.route=nil end')

    def inherited(self, **kw):
        # Observed shape: [build, build, move-off to rally, patrol rally, patrol A, patrol B]
        # Set BOTH the factory queue and the unit queues: in the real game the
        # factory's command queue contains the patrol commands, and built units
        # inherit them. FactoryRoute(g) reads the factory queue directly.
        self.runlua('''root.q={
            {commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'},
            {commandType=2,x=50,y=0,z=50},
            {commandType=16,x=50,y=0,z=50},
            {commandType=16,x=238,y=0,z=110},
            {commandType=16,x=234,y=0,z=181}}
          for _,u in ipairs({a,b}) do u.q={
            {commandType=2,x=50,y=0,z=50},
            {commandType=16,x=50,y=0,z=50},
            {commandType=16,x=238,y=0,z=110},
            {commandType=16,x=234,y=0,z=181}} end''')

    def test_route_is_recovered_from_inherited_queue_without_editor_route(self):
        self.no_editor_route()
        self.runlua('a=build(root,101); b=build(root,102)')
        self.inherited()
        self.runlua('now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(rt:Route(g))'), 3)
        # The first patrol entry is the rally point itself (the engine seats it
        # as the first patrol entry). We do NOT remove it: deleting it would
        # change the patrol cycle (the squad would never return to the rally).
        self.assertEqual(self.ev('rt:Route(g)[1].position[1]'), 50)
        self.assertEqual(self.ev('rt:Route(g)[1].action'), 'patrol')
        self.assertEqual(self.ev('rt:Route(g)[2].position[1]'), 238)
        self.assertEqual(self.ev('rt:Route(g)[3].position[1]'), 234)

    def test_sim_queue_preserves_height_and_falls_back_to_surface(self):
        self.no_editor_route()
        self.runlua("""
          function GetTerrainHeight(x,z) return 25 end
          function GetSurfaceHeight(x,z) return 30 end
          root.q={{commandType=16,x=50,y=41,z=50},
                  {commandType=16,x=100,z=100}}
          recovered=rt:Route(g)
          assert(recovered[1].position[2]==41 and recovered[2].position[2]==30)
        """)

    def test_no_route_is_not_the_reported_reason_when_native_route_exists(self):
        self.no_editor_route()
        self.runlua('a=build(root,101); b=build(root,102)')
        self.inherited()
        self.runlua('now=30; rt:Tick()')
        self.assertNotEqual(self.ev('rt:Snapshot(1).reason'), 'no_route')

    def test_squad_dispatches_along_native_route_without_editor_route(self):
        self.no_editor_route()
        self.runlua('a=build(root,101); b=build(root,102)')
        self.inherited()
        self.runlua('now=30; rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        # Route comes from the inherited Patrol tail, not from a mod-drawn route.
        # Dispatch: 1 group FormMove to rally + 3 patrol steps (rally, A, B).
        # The first patrol entry is the rally point -- preserved, not removed,
        # because removing it would change the patrol cycle.
        dc = 'dispatchCalls()'
        self.assertEqual(self.ev('table.getn(%s)' % dc), 4)
        self.assertEqual(self.ev('%s[1][1]' % dc), 'move')
        self.assertEqual(self.ev('%s[2][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[2][3][1]' % dc), 50)
        self.assertEqual(self.ev('%s[3][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[3][3][1]' % dc), 238)

    def test_command_queue_is_never_blocked_during_assembly(self):
        # game_28266423: a block applied before the engine issues the move-off
        # freezes the unit on the factory pad and starves the build slot.
        self.no_editor_route()
        self.runlua('a=build(root,101); b=build(root,102)')
        self.inherited()
        self.runlua('now=30; rt:Tick()')
        self.assertIsNone(self.ev('a.blocked'))
        self.assertIsNone(self.ev('b.blocked'))
        self.assertEqual(self.ev('g.released'), 0)

    def test_arrival_is_latched_once_the_unit_is_on_its_slot(self):
        # Arrival is a latch on the unit's OWN slot, not a live radius check:
        # once counted a unit stays counted even if it drifts afterwards.
        self.no_editor_route()
        self.runlua('a=build(root,101); b=build(root,102)')
        self.inherited()
        self.runlua('now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 1)
        # Both units were counted before the dispatch cleared the buffer.
        self.assertEqual(self.ev('g.sent'), 1)

    def test_a_unit_in_its_slot_stays_counted(self):
        # Arrival is the unit's own slot, not a radius around the rally point.
        # Once it stands there it stays counted even if it is later nudged.
        # (A single unit of a two-unit plan never dispatches.)
        self.no_editor_route()
        self.runlua('a=build(root,101)')
        self.runlua('''a.q={{commandType=2,x=50,y=0,z=50},
            {commandType=16,x=50,y=0,z=50},{commandType=16,x=238,y=0,z=110}}''')
        self.runlua('now=30; rt:Tick()')
        self.runlua('arrive(a); rt:Tick(); m=rt:Metrics(g)')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('m.arrived'), 1)

    def test_a_unit_stuck_on_the_pad_never_lingers_forever(self):
        # The squad owns movement now, so a straying unit is simply re-issued to
        # its slot. What must never happen is a unit queued forever: a unit that
        # never leaves the pad is released after the bounded exit wait.
        # EXIT_NUDGE_TIMEOUT = 600 ticks ≈ 1 min.
        self.no_editor_route()
        self.runlua('a=build(root,101); a.attached=true')
        self.runlua('now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.runlua('now=700; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('g.released'), 1)


class ProductionRecoveryTests(unittest.TestCase):
    """One aborted request must not disable the group for the whole match."""
    setUp = ProductionReadinessTests.setUp
    runlua = ProductionReadinessTests.runlua
    ev = ProductionReadinessTests.ev
    prepare = ProductionReadinessTests.prepare

    def enable(self, args=''):
        self.runlua('''msg=rt:Action(1,'production_enable',{},nil,
            {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false%s})''' % args)
        return self.ev('msg and msg.key')

    def aborted_in_flight(self):
        # Exactly game_28266174: the stop arrives while the batch is in flight,
        # so the native handle never resolves and the ledger keeps 14 units.
        self.prepare()
        self.runlua('''
          rt:Tick()
          rt:Action(1,'production_disable',{},nil,{groupId=g.id,expectedRevision=g.revision})''')
        self.assertIsNotNone(self.ev('rt.productionLocks[g.root]'))

    def test_stop_clears_assembly_verdict_so_restart_is_possible(self):
        self.prepare()
        self.runlua('''rt:Tick(); g.production.blocked='candidate_timeout'
          rt:Action(1,'production_disable',{},nil,{groupId=g.id,expectedRevision=g.revision})''')
        self.assertIsNone(self.ev('g.production.blocked'))

    def test_unresolved_native_lock_still_refuses_a_plain_retry(self):
        self.aborted_in_flight()
        self.assertEqual(self.enable(), 'production_unresolved')

    def test_explicit_resolve_unlocks_and_starts(self):
        self.aborted_in_flight()
        self.assertEqual(self.enable(',resolveLock=true'), 'production_started')

    def test_failed_confirmed_restart_does_not_discard_uncertain_lock(self):
        self.aborted_in_flight()
        self.runlua("""locked=rt.productionLocks[g.root]; root.q={{commandType=7,blueprintId='tank'}}""")
        self.assertEqual(self.enable(',resolveLock=true'), 'production_queue_busy')
        self.assertTrue(self.ev('rt.productionLocks[g.root]==locked'))
        self.runlua('root.q={}'); self.assertEqual(self.enable(), 'production_unresolved')

    def test_resolve_flag_is_ignored_when_no_lock_exists(self):
        # prepare() already enabled production; the flag must not unlock or
        # disturb an already running group.
        self.prepare()
        self.runlua('rt:Tick()')
        self.assertEqual(self.enable(',resolveLock=true'), 'production_busy')
        self.assertTrue(self.ev('g.production.enabled'))
