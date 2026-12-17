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
        # Model both factory and inherited unit queues with a patrol tail.
        # FactoryRoute(g) reads the live factory queue first; a real FAF sim
        # queue may be empty even when UI or unit queues expose a route.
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
        self.runlua('''now=30; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and b.moveTo and table.getn(calls)==1)
            assert(calls[1][1]=='move' and calls[1][3][1]==50 and calls[1][3][3]==50)
            now=31; rt:Tick(); assert(g.sent==0 and table.getn(calls)==1)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)
          for _,c in ipairs(calls) do assert(table.getn(c[2])==2 and c[2][1]==a and c[2][2]==b) end''')
        self.assertEqual(self.ev('g.sent'), 1)
        # The live factory queue contains the native Patrol tail; it is not a
        # mod-drawn route. Both queues happen to contain the same tail here.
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
        self.assertEqual(self.ev('%s[3][3][3]' % dc), 110)
        self.assertEqual(self.ev('%s[4][1]' % dc), 'patrol')
        self.assertEqual(self.ev('%s[4][3][1]' % dc), 234)
        self.assertEqual(self.ev('%s[4][3][3]' % dc), 181)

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
        # v84 latches observed arrival across small local drift; a severe
        # displacement is separately tested as release, not a permanent latch.
        self.no_editor_route()
        self.runlua('a=build(root,101); b=build(root,102)')
        self.inherited()
        self.runlua('''now=30; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and b.moveTo and table.getn(calls)==1)
            drive(a); now=34; rt:Tick()
            assert(g.sent==0 and g.units[1].staged and not g.units[2].staged)
            local n=table.getn(calls)
            -- A small displacement does not make an observed arrival oscillate.
            a.pos={55,0,50}; now=35; rt:Tick()
            assert(g.sent==0 and g.units[1].staged and g.released==0 and table.getn(calls)==n)
            drive(b); now=38; rt:Tick()
          end
          assert(g.sent==1 and not g.fault and table.getn(g.units)==0)''')
        self.assertEqual(self.ev('g.sent'), 1)

    def test_a_unit_in_its_slot_stays_counted(self):
        # One arrived member of a two-unit plan remains counted without
        # dispatch; v84 requires a completed approach, not just an empty queue.
        self.no_editor_route()
        self.runlua('a=build(root,101)')
        self.runlua('''a.q={{commandType=2,x=50,y=0,z=50},
            {commandType=16,x=50,y=0,z=50},{commandType=16,x=238,y=0,z=110}}''')
        self.runlua('''now=30; rt:Tick()
          if a.moveTo then
            assert(g.sent==0 and rt:Metrics(g).arrived==0 and table.getn(calls)==1)
            drive(a); now=34; rt:Tick()
            assert(g.units[1].staged and not g.fault)
          else
            arrive(a); rt:Tick()
          end
          m=rt:Metrics(g); assert(g.sent==0 and m.arrived==1)
          local n=table.getn(calls); a.pos={55,0,50}; now=35; rt:Tick()
          assert(g.sent==0 and rt:Metrics(g).arrived==1 and table.getn(calls)==n)
        ''')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('m.arrived'), 1)

    def test_a_unit_stuck_on_the_pad_never_lingers_forever(self):
        # v82 releases after the exit timeout. v84 retains the attached unit:
        # elapsed time alone does not satisfy its agreed stuck criteria.
        self.no_editor_route()
        self.runlua('a=build(root,101); a.attached=true')
        self.runlua('now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.runlua('now=700; rt:Tick()')
        if self.ev('g.retryIdleMoves~=nil'):
            self.assertEqual(self.ev('table.getn(g.units)'), 1)
            self.assertEqual(self.ev('g.released'), 0)
        else:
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
