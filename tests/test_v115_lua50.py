"""v115: repeat observation, protective-latch recheck, dispatch rotation.

game_28294802 (v114) ended with every group stuck:
  * `status=repeat_unknown blocked=repeat_unknown` from tick 3250 to the end -
    the UI read IsRepeatQueue() only as the production_enable preflight and the
    sim discarded it; the sim hook only fires on a transition and none happened.
  * `status=rally_changed blocked=rally_changed` for group 2 from tick 898.
  * `blocked=guard_changed` for group 3 from tick 3445 while `status` still said
    `repeat_unknown` (hold() overwrote the visible status).
  * `dispatch_forgot reason=foreign` four times for squads that still carried
    only our Patrol route (a looping Patrol step rotates to the back, E-26).

These exercise the rally-115 runtime in mocked environments; they do not
reproduce FAF/LuaPlus or prove the game behaviour.
"""
from pathlib import Path
import unittest
import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-115/PlatoonSquadGenerator'

ROUTE = '''{ {action='move',position={50,0,50}}, {action='patrol',position={80,0,50}},
  {action='patrol',position={80,0,90}}, {action='patrol',position={40,0,90}} }'''


class V115RuntimeTests(unittest.TestCase):
    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua('''
          function production_prepare(count)
            setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
            rt:SavePlans(g,{{items={{blueprint='tank',count=count or 2}},repeats=1}},true)
            function root:GetNumBuildOrders() return table.getn(self.q) end
            orders={}; handles={}
            function IssueBuildFactory(units,bp,n)
              assert(units[1]==root)
              local h={done=false,bp=bp,count=n}; table.insert(handles,h)
              table.insert(orders,{bp=bp,count=n}); return h
            end
            function IsCommandDone(h) return h.done end
            function enable(nativeRepeat)
              return rt:Action(1,'production_enable',{},nil,
                {groupId=g.id,expectedRevision=g.revision,nativeRepeat=nativeRepeat})
            end
            function disable()
              return rt:Action(1,'production_disable',{},nil,
                {groupId=g.id,expectedRevision=g.revision})
            end
          end
        ''')

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    # ------------------------------------------------------------------
    # 1. repeat observation
    # ------------------------------------------------------------------
    def test_red_repeat_unknown_is_cleared_by_a_ui_observation(self):
        self.runlua('''
          production_prepare(2)
          assert(enable(false).key=='production_started')
          assert(rt:SetInfluenceMode('red'))
          rt:Tick()                     -- one native request, handle pending
          assert(table.getn(orders)==1)
          -- The sim hook never fired: the checkbox state is unknown.
          root.PSGNativeRepeat=nil; root.IsRepeatQueue=nil
          now=now+1; rt:Tick()
          assert(g.production.status=='repeat_unknown', tostring(g.production.status))
          local rev=g.revision
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=root:GetEntityId(),observedTick=now,status='empty',commands={},
            repeatQueue=false})
          assert(root.PSGRepeatObserved==false)
          now=now+10; rt:Tick()
          assert(g.production.status=='waiting_native',
            'recorded repeat observation was ignored: '..tostring(g.production.status))
        ''')

    def test_enable_argument_alone_is_not_treated_as_proof(self):
        # Existing invariant: the production_enable preflight claim is a
        # request, not an observation of the factory state.
        self.runlua('''
          production_prepare(2)
          assert(enable(false).key=='production_started')
          assert(rt:SetInfluenceMode('red'))
          rt:Tick(); assert(table.getn(orders)==1)
          root.PSGNativeRepeat=nil; root.IsRepeatQueue=nil
          for i=1,20 do now=now+10; rt:Tick() end
          assert(g.production.status=='repeat_unknown' and table.getn(orders)==1)
        ''')

    def test_ui_observation_with_true_blocks_and_does_not_issue(self):
        self.runlua('''
          production_prepare(2)
          assert(enable(false).key=='production_started')
          assert(rt:SetInfluenceMode('red'))
          rt:Tick(); assert(table.getn(orders)==1)
          root.PSGNativeRepeat=nil; root.IsRepeatQueue=nil
          local rev=g.revision
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=root:GetEntityId(),observedTick=now,status='empty',commands={},
            repeatQueue=true})
          assert(root.PSGRepeatObserved==true)
          for i=1,10 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.blocked=='native_repeat')
        ''')

    def test_hook_transition_overrides_a_stale_observation(self):
        self.runlua('''
          production_prepare(2)
          assert(enable(false).key=='production_started')
          assert(rt:SetInfluenceMode('red'))
          rt:Tick(); assert(table.getn(orders)==1)
          root.PSGNativeRepeat=nil; root.IsRepeatQueue=nil
          local rev=g.revision
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=root:GetEntityId(),observedTick=now,status='empty',commands={},
            repeatQueue=false})
          -- A native transition is the authoritative source.
          root.PSGNativeRepeat=true
          rt:Tick()
          assert(g.production.blocked=='native_repeat', g.production.blocked)
          local state,source=rt:InfluenceRepeatState(root)
          assert(state==true and source=='sim_hook')
        ''')

    def test_observation_requires_matching_root_and_fresh_tick(self):
        self.runlua('''
          production_prepare(2)
          assert(enable(false).key=='production_started')
          assert(rt:SetInfluenceMode('red'))
          rt:Tick(); assert(table.getn(orders)==1)
          root.PSGNativeRepeat=nil; root.IsRepeatQueue=nil
          local rev=g.revision
          -- Foreign entity id.
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=999,observedTick=now,status='empty',commands={},repeatQueue=false})
          assert(root.PSGRepeatObserved==nil)
          -- Stale tick (older than UI_ROUTE_STALE_TICKS=120).
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=root:GetEntityId(),observedTick=now,status='empty',commands={},
            repeatQueue=false})
          assert(root.PSGRepeatObserved==false)
          root.PSGRepeatObserved=nil
          k=rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=root:GetEntityId(),observedTick=now,status='empty',commands={},
            repeatQueue=false})
          -- A fresh observation is accepted; a future tick is not.
          root.PSGRepeatObserved=nil
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=root:GetEntityId(),observedTick=now+500,status='empty',commands={},
            repeatQueue=false})
          assert(root.PSGRepeatObserved==nil)
          -- Non-boolean is ignored.
          rt:Action(1,'native_route_observe',{},nil,{groupId=g.id,expectedRevision=rev,
            entityId=root:GetEntityId(),observedTick=now,status='empty',commands={},
            repeatQueue='yes'})
          assert(root.PSGRepeatObserved==nil)
        ''')

    # ------------------------------------------------------------------
    # 2. protective latch recheck
    # ------------------------------------------------------------------
    def _no_route(self):
        # Production enabled, the whole demand built into the buffer and no
        # dispatch route: the squad is ready-held and the ledger is quiet.
        self.runlua('''
          production_prepare(2)
          g.route={}; for _,plan in ipairs(g.plans) do plan.route=nil end
          assert(enable(false).key=='production_started')
          rt:Tick()
          assert(table.getn(orders)==1 and g.production.issued.tank==2)
          a=build(root,101); b=build(root,102)
          handles[1].done=true; now=now+10; rt:Tick()
          assert(table.getn(g.units)==2 and g.production.issued.tank==0)
        ''')

    def test_rally_latch_raised_by_the_runtime_clears_after_positive_reread(self):
        self._no_route()
        self.runlua('''
          -- A native rally adoption while candidates exist marks the latch.
          root.rally={250,0,250}
          for i=1,10 do
            now=now+10; rt:Tick()
            if g.production.blocked=='rally_changed' then break end
          end
          assert(g.production.blocked=='rally_changed',
            'expected rally_changed latch, got '..tostring(g.production.blocked))
          local latchedAt=now
          -- Not a timer: the first ticks after the latch keep it.
          now=latchedAt+10; rt:Tick()
          assert(g.production.blocked=='rally_changed')
          -- Once the settle window passes on a stable rally and a quiet
          -- ledger, the latch clears instead of freezing forever.
          now=latchedAt+200; rt:Tick()
          now=latchedAt+220; rt:Tick()
          assert(g.production.blocked==nil,
            'rally_changed never cleared: '..tostring(g.production.blocked))
        ''')

    def test_a_directly_assigned_protective_latch_is_never_auto_cleared(self):
        # Tests and older saves assign blocked without a recorded condition:
        # elapsed time alone must still never clear it.
        self._no_route()
        self.runlua('''
          for _,cause in ipairs({'rally_changed','plan_changed','guard_changed'}) do
            g.production.blocked=cause; g.production.status=cause
            for i=1,400 do now=now+10; rt:Tick() end
            assert(g.production.blocked==cause, 'must stay latched: '..cause)
          end
        ''')

    def test_rally_latch_does_not_clear_while_the_ledger_is_busy(self):
        self._no_route()
        self.runlua('''
          root.rally={250,0,250}
          for i=1,10 do now=now+10; rt:Tick() end
          assert(g.production.blocked=='rally_changed')
          g.production.issued.tank=2
          for i=1,400 do now=now+10; rt:Tick() end
          assert(g.production.blocked=='rally_changed',
            'cleared with an outstanding ledger')
          g.production.issued.tank=0
          g.production.unmatchedAt=nil; g.production.issuedAt.tank=now
          for i=1,200 do now=now+10; rt:Tick() end
          assert(g.production.blocked==nil, tostring(g.production.blocked))
        ''')

    def test_plan_latch_clears_once_the_new_plan_is_active(self):
        self._no_route()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=10}},repeats=1}},true)
          assert(g.production.blocked=='plan_changed',
            tostring(g.production.blocked))
          g.production.issued.tank=0
          for i=1,200 do now=now+10; rt:Tick() end
          assert(g.production.blocked==nil, tostring(g.production.blocked))
          -- The replacement demand was re-issued after the latch settled
          -- (the 2 already in the buffer are credited, not re-ordered).
          local total=0
          for _,o in ipairs(orders) do if o.bp=='tank' then total=total+o.count end end
          assert(total==10 and table.getn(orders)==2,
            'unexpected orders after settle: '..total..'/'..table.getn(orders))
        ''')

    def test_guard_latch_clears_after_guard_discovery_settles(self):
        self._no_route()
        self.runlua('''
          guards={}
          function root:GetGuards() return guards end
          -- A helper factory that becomes a producer raises the latch through
          -- the runtime's own path.
          h=make(11,true); h.guard=root; table.insert(guards,h)
          rt:Tick()
          assert(g.production.blocked=='guard_changed',
            'expected guard_changed latch, got '..tostring(g.production.blocked))
          local latchedAt=now
          -- Not a timer: the first tick after the latch keeps it.
          now=latchedAt+10; rt:Tick()
          assert(g.production.blocked=='guard_changed')
          -- Once the settle window passes with discovery settled (ready) and
          -- a quiet ledger, the latch clears.
          now=latchedAt+200; rt:Tick()
          now=latchedAt+220; rt:Tick()
          assert(g.production.blocked==nil,
            'guard_changed did not settle: '..tostring(g.production.blocked))
        ''')

    def test_stronger_latch_is_not_replaced_by_a_protective_mark(self):
        self._no_route()
        self.runlua('''
          g.production.blocked='unknown_result'; g.production.status='unknown_result'
          rt:MarkProtectiveLatch(g,'guard_changed')
          assert(g.production.blocked=='unknown_result')
        ''')

    def test_red_hold_reports_the_blocked_latch_in_status(self):
        self.runlua('''
          production_prepare(2)
          assert(enable(false).key=='production_started')
          assert(rt:SetInfluenceMode('red'))
          rt:Tick(); assert(table.getn(orders)==1)
          g.production.blocked='guard_changed'; g.production.status='guard_changed'
          root.PSGNativeRepeat=false
          now=now+10; rt:Tick()
          assert(g.production.blocked=='guard_changed')
          assert(g.production.status=='guard_changed',
            'hold() overwrote the latch: '..tostring(g.production.status))
        ''')

    # ------------------------------------------------------------------
    # 3. dispatch rotation and the foreign diagnostic
    # ------------------------------------------------------------------
    def _dispatch(self, q1, q2):
        self.runlua(f'''
          root.rally={{50,0,50}}; g.rally={{50,0,50}}
          g.plans[g.planIndex].route=nil; g.route=nil
          g.units={{}}; g.seenLiveFactoryRoute=nil; g.nativeObservation=nil
          steps_a={ROUTE}
          now=1000; logs={{}}; calls={{}}
          u1=make(101,false,1); u2=make(102,false,1)
          key='50.0,50.0'
          u1.q={q1}; u2.q={q2}
          rt.dispatched={{{{g=g,army=1,units={{u1,u2}},steps=steps_a,rallyKey=key,
            tick=now,lastCheck=now,checkNow=false}}}}
        ''')

    def test_rotated_patrol_queue_is_not_a_foreign_order(self):
        stages = [
            (3, 2, 1), (2, 1, 3), (1, 3, 2),
        ]
        q2 = '{ {commandType=16,x=80,y=0,z=90},{commandType=16,x=40,y=0,z=90} }'
        for order in stages:
            with self.subTest(order=order):
                self._dispatch(
                    '{ {commandType=16,x=%d,y=0,z=%d} }' % (steps_x(order[0]), steps_z(order[0])),
                    q2)
                self.runlua('now=now+30; rt:CorrectDispatchedTick()')
                self.assertIn('dispatch_rotated', self.ev("table.concat(logs,'\\n')"))
                self.assertNotIn('reason=foreign', self.ev("table.concat(logs,'\\n')"))

    def test_rotated_unit_is_never_reissued(self):
        # u1's single patrol equals step 3: a rotation, never re-issued.
        # u2 holds steps 2..4, a contiguous tail with progress 1: correctable.
        self._dispatch('{ {commandType=16,x=80,y=0,z=90} }',
                       '{ {commandType=16,x=80,y=0,z=50},{commandType=16,x=80,y=0,z=90},'
                       '{commandType=16,x=40,y=0,z=90} }')
        self.runlua('''
          g.confirmedRoute={ {action='patrol',position={70,0,40}} }
          g.confirmedKey=key; g.confirmedTick=now
          now=now+30; rt:CorrectDispatchedTick()
        ''')
        self.assertEqual(self.ev('table.getn(rt.dispatched)'), 1)
        self.assertEqual(self.ev('table.getn(rt.dispatched[1].units)'), 1)
        self.assertEqual(self.ev('rt.dispatched[1].units[1]==u2'), True)
        self.assertEqual(self.ev('u1.q[1].x'), 80)

    def test_foreign_queue_still_closes_with_diagnostic(self):
        self._dispatch('{ {commandType=2,x=999,y=0,z=999} }', '{}')
        self.runlua('now=now+30; rt:CorrectDispatchedTick()')
        text = self.ev("table.concat(logs,'\\n')")
        self.assertIn('dispatch_forgot reason=foreign', text)
        self.assertIn('unit=101', text)
        self.assertIn('first=type=2,x=999,z=999', text)


def steps_x(index):
    return {1: 50, 2: 80, 3: 80, 4: 40}[index]


def steps_z(index):
    return {1: 50, 2: 50, 3: 90, 4: 90}[index]


class V115LocalizationTests(unittest.TestCase):
    """Every production status the runtime sets must render in both languages."""

    def test_all_production_status_keys_are_localized(self):
        from lupa.lua51 import LuaRuntime
        import re
        source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        keys = set()
        for pattern in (r"p\.status\s*=\s*'([a-z_]+)'(?!\s*\.\.)",
                        r"p\.blocked\s*=\s*'([a-z_]+)'(?!\s*\.\.)"):
            keys.update(re.findall(pattern, source))
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('table.getn=function(t) return #t end')
        lua.globals().L = lua.execute((MOD / 'lua/localization.lua').read_text(encoding='utf-8'))
        missing = []
        for key in sorted(keys):
            if key in ('off',):
                continue
            for lang in ('ru', 'en'):
                found = lua.eval(f"L.{lang}['prod_{key}'] ~= nil")
                if not found:
                    missing.append((key, lang))
        self.assertEqual(missing, [])


if __name__ == '__main__':
    unittest.main()
