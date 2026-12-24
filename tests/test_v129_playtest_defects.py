"""Defects seen in the v129 game logs; v130 still had all of them, v131 is checked here.

Report: docs/playtests/analysis-v129-28310673-28311373-28312040.md

Each `expectedFailure` test states the wanted behaviour and still fails on the build under
test. When a later build fixes the defect, point MOD at that build and drop the decorator:
an "unexpected success" means the defect is gone. Tests without it were failures on v130. Every such test has a passing
control next to it, so the scenario itself is known to be valid.

The world is a mock: it checks the mod's decisions, not the engine.
"""
import struct
import unittest
from unittest.mock import patch

import test_playtest_runtime as fixture
import test_v108_perf as v108
import test_v129_surplus as v129
import test_v130_ring as v130

MOD = v130.ROOT / 'experiments/rally-131/PlatoonSquadGenerator'


def lua_float(value):
    """The game's Lua keeps numbers in single precision (`typedef float lua_Number`)."""
    return int(struct.unpack('f', struct.pack('f', value))[0])


def command_ids(source, first, count):
    """Engine command ids are `source << 24 | counter`; this is what Lua sees of them."""
    return [lua_float((source << 24) | (first + i)) for i in range(count)]


# What the panel sends once a second: the factory's queue as the UI reads it.
SAMPLE = '''
  function observe()
    local commands={{type='Move',ID=%d,position={root.rally[1],0,root.rally[3]}}}
    for i,id in ipairs({%s}) do table.insert(commands,{type='Patrol',ID=id,position={100+i*5,0,100}}) end
    return rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=g.revision,
      entityId=root.id,observedTick=now,status='ok',commands=commands})
  end
'''

# 28312040, army 4 group 1: a complete squad stands at the rally, the player
# moves the rally and sets a new route in the open panel.
FULL_SQUAD_RALLY_MOVED = '''
  g.route={} -- the shared fixture has an editor route, the players had none
  step(10); for i=1,10 do build(60,200,patrol()) end
  step(10); root.rally={root.rally[1]+30,0,root.rally[3]}
  for i=1,20 do step(10) end -- the inherited queues are older than 120 ticks now
  assert(g.sent==0 and table.getn(g.units)==10 and g.rally[1]==root.rally[1],'the rally moved under a full squad')
  assert(table.getn(rt:Route(g))==0,'the old route is gone')
  function gather(n) for i=1,n do observe(); step(10); arriveOrders() end end
'''


class Base(unittest.TestCase):
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        v129.boot(self, MOD)


class CommandIdTests(Base):
    """The route sample of every player except the first command source is lost."""

    def sample(self, source, points=9):
        ids = command_ids(source, 100, points + 1)
        self.runlua(SAMPLE % (ids[0], ','.join(map(str, ids[1:]))))

    def test_precision_model(self):
        self.assertEqual(len(set(command_ids(0, 100, 10))), 10)
        for source in (1, 2, 3):
            self.assertLess(len(set(command_ids(source, 100, 10))), 10)

    def test_control_first_source_is_accepted(self):
        self.sample(0)
        self.runlua('step(10); observe(); assert(g.nativeObservation and table.getn(g.nativeObservation.route)==9)')

    @unittest.expectedFailure
    def test_second_source_is_accepted(self):
        self.sample(1)
        self.runlua('step(10); observe(); assert(g.nativeObservation and table.getn(g.nativeObservation.route)==9)')

    @unittest.expectedFailure
    def test_a_dropped_sample_says_why(self):
        self.sample(1)
        self.runlua('''
          step(10); observe()
          assert(logHas('event=observe_received') and logHas('accepted=true'))
          assert(logHas('event=native_route_accepted') or logHas('event=native_route_rejected'))
        ''')

    def test_control_full_squad_leaves_for_the_first_source(self):
        self.sample(0)
        self.runlua(FULL_SQUAD_RALLY_MOVED)
        self.runlua('gather(20)')
        self.assertEqual(self.ev('g.sent'), 1)

    @unittest.expectedFailure
    def test_full_squad_leaves_for_the_second_source(self):
        self.sample(1)
        self.runlua(FULL_SQUAD_RALLY_MOVED)
        self.runlua('gather(1200)')  # 12000 ticks, as in the log
        self.assertEqual(self.ev('g.sent'), 1)


# 28310673 and 28311373: a waiting aircraft opens fire by itself.
WAITING = '''
  step(10); for i=1,5 do build(60,40,patrol()) end
  run(6); assert(table.getn(g.units)==5 and g.production.blocked==nil)
  u=built[1]
'''


class AutoAttackTests(Base):
    """An attack order the aircraft gave itself is read as the player's order."""

    def test_control_player_order_releases(self):
        self.runlua(WAITING)
        self.runlua("u.q={{commandType=2,x=300,y=0,z=300}}; step(10); assert(not tracked(u))")

    @unittest.expectedFailure
    def test_own_attack_does_not_release(self):
        self.runlua(WAITING)
        # No order hint: the player did not command anything.
        self.runlua('''
          u.q={{commandType=10,x=90,y=0,z=90,target={}}}; step(10)
          assert(tracked(u),'released')
          assert(g.production.blocked==nil,tostring(g.production.blocked))
        ''')


class GuardTests(unittest.TestCase):
    """28311373, army 4 groups 3, 6, 7 and 8."""
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        old, fixture.MOD = fixture.MOD, MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua('''
          setup(); guards={}; guards2={}
          function root:GetGuards() return guards end
          root2=make(30,true); root2.rally={50,0,50}; rt:Configure(1,root2); g2=rt.current[1]
          function root2:GetGuards() return guards2 end
          function steps(n) for i=1,n do now=now+10; rt:Tick() end end
          g2.production={enabled=true,nativeRepeat=false,issued={},active={},activeProducer={},
            handlelessPending={},issuedAt={},status='ready',issuedCalls=0}
          helper=make(11,true); helper.guard=root; table.insert(guards,helper); steps(4)
          assert(rt.bindings[helper].group==g)
          function reassign() helper.guard=root2; guards={}; table.insert(guards2,helper) end
        ''')

    def test_control_helper_moves_between_live_groups(self):
        self.runlua('''
          reassign(); steps(200)
          assert(rt.bindings[helper].group==g2 and g2.discoveryStatus=='ready')
        ''')

    # v131: the group is not in a fault, it waits for its factory. The helper cannot build
    # the plan, so it does not lead the group, and the player may use it elsewhere.
    LOSE_ROOT = '''
      g.plans={{items={{blueprint='tank',count=2}},repeats=1}}
      function helper:CanBuild() return false end
      root.Dead=true; root:Event('OnKilled'); steps(2); assert(not g.root and g.awaiting and not g.fault)
    '''

    def test_a_lost_group_gives_its_helper_away(self):
        self.runlua(self.LOSE_ROOT + 'reassign(); steps(300)')
        self.assertEqual(self.ev('g2.discoveryStatus'), 'ready')
        self.assertTrue(self.ev('rt.bindings[helper].group==g2'))

    def test_guard_unknown_ends_with_the_conflict(self):
        self.runlua(self.LOSE_ROOT + '''
          reassign(); g2.discoveryStatus='conflict'; g2.production.blocked='guard_unknown'; steps(10)
          rt.current[1]=g; rt:Action(1,'disable',{}); steps(500)
        ''')
        self.assertEqual(self.ev('g2.discoveryStatus'), 'ready')
        self.assertIsNone(self.ev('g2.production.blocked'))

    def test_guard_changed_ends_when_the_queue_is_empty(self):
        self.runlua('''
          for _,f in ipairs({root,root2,helper}) do f.GetNumBuildOrders=function() return 0 end end
          g2.production.issued={tank=1}; g2.production.handlelessPending={tank=1}; root2.q={}
          reassign(); steps(1000)
        ''')
        self.assertIsNone(self.ev('g2.production.blocked'))

    # 28311373, army 1 group 2: active=6 for 16 minutes with a single factory.
    BUILDING = '''
      g.production={enabled=true,nativeRepeat=false,issued={tank=1},active={},activeProducer={},
        handlelessPending={},issuedAt={},status='ready',issuedCalls=0}
      unit=make(501,false); helper:Event('start',unit); assert(g.production.active[unit])
    '''

    def test_control_helper_finishes_and_leaves(self):
        self.runlua(self.BUILDING)
        self.runlua("helper:Event('built',unit); reassign(); steps(200)")
        self.assertIsNone(self.ev('g.production.active[unit]'))
        self.assertIsNone(self.ev('g.production.blocked'))

    def test_unit_of_a_helper_that_left_is_not_active_forever(self):
        self.runlua(self.BUILDING)
        self.runlua("reassign(); steps(5); helper:Event('built',unit); steps(1000)")
        self.assertIsNone(self.ev('g.production.active[unit]'))
        self.assertIsNone(self.ev('g.production.blocked'))

    # The UI sends the revision it saw when the draft was opened; a helper that
    # joins meanwhile bumps it. 28311373: revision_conflict, then the player
    # pressed production four times for a group without plans.
    SAVE = '''
      function save(expected)
        return rt:Action(1,'plans_save',{},nil,{groupId=g2.id,expectedRevision=expected,
          plans={{items={{blueprint='tank',count=2}},repeats=1}}}).key
      end
      draft=g2.revision
    '''

    def test_control_plan_is_saved(self):
        self.runlua(self.SAVE + 'steps(4)')
        self.assertEqual(self.ev('save(draft)'), 'plans_saved')

    def test_plan_is_saved_when_a_helper_joined_meanwhile(self):
        self.runlua(self.SAVE + '''
          late=make(12,true); late.guard=root2; table.insert(guards2,late); steps(4)
          assert(rt.bindings[late] and rt.bindings[late].group==g2)
        ''')
        self.assertEqual(self.ev('save(draft)'), 'plans_saved')


class CatalogueTests(unittest.TestCase):
    """A plan the main factory cannot build stops with blueprint_unavailable.

    28311373, army 4 group 5 stopped that way on ura0303. Whether it got there by
    one of these two paths is not proven; both lead to the same block.
    """
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def setUp(self):
        GuardTests.setUp(self)
        self.runlua('''
          root_builds={scout=true,tank=true}; helper_builds={scout=true,tank=true}
          function root:CanBuild(bp) return root_builds[bp]==true end
          function helper:CanBuild(bp) return helper_builds[bp]==true end
          for _,rec in ipairs(g.factories) do rec.canBuildCache=nil end
          root.paused=false; root.q={}; orders=0
          function root:GetNumBuildOrders() return orders end
          function IsCommandDone() return true end
          function IssueBuildFactory(units,bp,n) orders=orders+n end
          function save()
            return rt:Action(1,'plans_save',{},nil,{groupId=g.id,expectedRevision=g.revision,
              plans={{items={{blueprint='tank',count=2}},repeats=1}}}).key
          end
          function produce()
            g.rally={50,0,50}
            g.production={enabled=true,nativeRepeat=false,issued={},active={},activeProducer={},
              handlelessPending={},issuedAt={},status='ready',issuedCalls=0}
            steps(4); return g.production.blocked
          end
        ''')

    def test_control_plan_of_the_main_factory_is_built(self):
        self.assertEqual(self.ev('save()'), 'plans_saved')
        self.runlua('produce()')
        self.assertEqual(self.ev('orders'), 2)

    def test_control_unbuildable_plan_blocks_production(self):
        self.assertEqual(self.ev('save()'), 'plans_saved')
        self.runlua('root_builds.tank=nil')
        self.assertEqual(self.ev('produce()'), 'blueprint_unavailable')
        self.assertEqual(self.ev('orders'), 0)

    @unittest.expectedFailure
    def test_plan_only_a_helper_can_build_is_refused(self):
        self.runlua('root_builds.tank=nil')
        self.assertNotEqual(self.ev('save()'), 'plans_saved')

    # FAF recalculates what a support factory builds when an HQ is lost.
    @unittest.expectedFailure
    def test_plan_is_refused_after_the_hq_is_lost(self):
        self.assertEqual(self.ev('save()'), 'plans_saved')
        self.runlua('root_builds.tank=nil; helper_builds.tank=nil; steps(100)')
        self.assertNotEqual(self.ev('save()'), 'plans_saved')


class PublishTests(unittest.TestCase):
    """The panel learns about a change within one service window (10 ticks).

    Not from the game logs: found by reading `service.lua`. `signatureOf` stops at depth 4,
    so `snapshot.production.*` and every field of a group row are compared as `{...}`. A
    change there waits for the 30-tick heartbeat, although the build was meant to publish
    content changes at once (`test_v108_perf.py`).
    """

    def published_after(self, change):
        with patch.object(v108, 'MOD', MOD), patch.object(fixture, 'MOD', MOD):
            case = v108.ServicePublishTests('test_heartbeat_republishes_a_fresh_tick')
            case.setUp()
            case.runlua('local New=Runtime.New; Runtime.New=function() rt0=New(); return rt0 end')
            case.settle()
        case.runlua('''
          open=rt0.groups[1]
          local second=make(30,true); second.rally={50,0,50}
          rt0:Configure(1,second); closed=rt0.groups[2]; rt0.current[1]=open
          open.production={enabled=true,status='waiting_queue',issuedCalls=0,issued={},active={},
            activeProducer={},handlelessPending={},issuedAt={}}
          function nextPublish()
            local last=Sync.SquadAssemblyPlaytest
            while rawequal(Sync.SquadAssemblyPlaytest,last) do now=now+10; assert(coroutine.resume(co)) end
          end
          for i=1,3 do nextPublish() end -- start right after a publish
          from=now
        ''')
        case.runlua(change)
        case.runlua('nextPublish(); took=now-from')
        return case.lua.globals().took

    def test_control_top_level_field(self):
        self.assertEqual(self.published_after('open.paused=not open.paused'), 10)

    @unittest.expectedFailure
    def test_production_status_of_the_open_group(self):
        self.assertEqual(self.published_after("open.production.blocked='unknown_result'"), 10)

    @unittest.expectedFailure
    def test_row_of_another_group(self):
        self.assertEqual(self.published_after('closed.sent=closed.sent+1'), 10)


if __name__ == '__main__':
    unittest.main()
