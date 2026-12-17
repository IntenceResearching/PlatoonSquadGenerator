"""Passive native route pipeline. None of these tests prove safe interception."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime
import test_playtest_runtime as runtime_fixture
import test_playtest_integration as ui_fixture

MOD=Path(__file__).resolve().parents[1]/'mods/current/PlatoonSquadGenerator'


class NativeCaptureTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().D=self.lua.execute((MOD/'lua/route_diagnostics.lua').read_text())
        self.lua.execute('''
          reads=0; source={{type='Move',ID=1,position={10,0,20}},{type='Patrol',ID=2,position={30,0,40}}}
          unit={IsDead=function() return false end,GetArmy=function() return 1 end,
            GetCommandQueue=function() reads=reads+1; return source end}
          function resolve(id) assert(id==10); return unit end
          function capture() return D.CaptureFactory({entityId=10,tick=50},1,resolve) end
        ''')

    def test_capture_copies_plain_values_without_command_objects(self):
        self.lua.execute('''
          source[1]._c_object={secret=true}
          out=capture(); assert(out.status=='ok' and out.entityId==10 and out.observedTick==50)
          assert(out.commands[1]~=source[1] and out.commands[1]._c_object==nil)
          out.commands[1].position[1]=99; assert(source[1].position[1]==10 and reads==1)
        ''')

    def test_foreign_missing_and_dead_factories_are_not_read(self):
        self.lua.execute('''
          unit.GetArmy=function() return 2 end; assert(capture().status=='unavailable')
          unit.GetArmy=function() return 1 end; unit.IsDead=function() return true end; assert(capture().status=='unavailable')
          unit=nil; assert(capture().status=='unavailable' and reads==0)
        ''')

    def test_empty_overflow_and_unsupported_are_not_partial_routes(self):
        self.lua.execute('''
          source={}; assert(capture().status=='empty')
          for i=1,33 do source[i]={type='Patrol',ID=i,position={10,0,20}} end
          out=capture(); assert(out.status=='overflow' and table.getn(out.commands)==0)
          -- Unsupported types (Build, Stop) are skipped, not rejected. When ALL
          -- commands are unsupported, the captured route is empty.
          source={{type='Build',ID=1,position={10,0,20}},{type='Stop',ID=2}}
          out=capture(); assert(out.status=='empty' and table.getn(out.commands)==0)
        ''')

    def test_malformed_ids_coordinates_targets_and_sparse_tables(self):
        for change in ("source[1].ID=0/0", "source[1].ID=1.5", "source[1].position[1]=math.huge", "source[1].position[3]=0/0", "source[1].position=nil", "source.extra=true", "source={[2]=source[1]}"):
            with self.subTest(change=change):
                self.setUp(); self.lua.execute(change+"; out=capture(); assert(out.status~='ok' and table.getn(out.commands)==0)")

    def test_entity_targeted_commands_are_skipped_not_rejected(self):
        # Entity-targeted commands (attack-entity, guard) are SKIPPED individually.
        # They do not cause the whole observation to be rejected, and they do not
        # appear in the captured commands.
        self.lua.execute('''
          source={{type='Patrol',ID=1,target=99,position={10,0,20}},
                  {type='Patrol',ID=2,position={30,0,40}}}
          out=capture(); assert(out.status=='ok' and table.getn(out.commands)==1)
          assert(out.commands[1].ID==2)
        ''')

    def test_capture_preserves_native_height_and_missing_height(self):
        self.lua.execute("""
          source={{type='Patrol',ID=1,position={10,43,20}},
                  {type='Patrol',ID=2,position={30,nil,40}}}
          out=capture(); assert(out.commands[1].position[2]==43)
          assert(out.commands[2].position[2]==nil)
        """)

    def test_getter_errors_are_bounded_unavailable_results(self):
        self.lua.execute("unit.GetCommandQueue=function() error('native error') end; assert(capture().status=='unavailable')")


class NativeObservationTests(unittest.TestCase):
    setUp=runtime_fixture.PlaytestRuntimeTests.setUp
    runlua=runtime_fixture.PlaytestRuntimeTests.runlua

    def prepare(self):
        self.runlua('''
          now=50
          function sample(extra)
            local data={groupId=g.id,expectedRevision=g.revision,entityId=root.id,observedTick=now,status='ok',
              commands={{type='Patrol',ID=11,position={50,999,50}},{type='Patrol',ID=12,position={100,999,100}}}}
            for k,v in pairs(extra or {}) do data[k]=v end
            return data
          end
          function observe(data) return rt:Action(1,'native_route_observe',{},nil,data or sample()) end
        ''')

    def test_validated_preview_preserves_live_configuration_and_all_orders(self):
        self.prepare()
        self.runlua('''
          oldRevision=g.revision; oldRoute=g.route; oldRally=root.rally; oldQueue=root.q
          data=sample(); observe(data); data.commands[1].position[1]=1
          out=rt:Snapshot(1).nativeRoute
          assert(out.status=='ok' and not out.canIntercept and out.route[1].position[1]==50 and out.route[1].position[2]==999)
          assert(out.route[2].action=='patrol' and out.route[2].commandId==12)
          assert(g.revision==oldRevision and g.route==oldRoute and root.rally==oldRally and root.q==oldQueue)
          assert(table.getn(calls)==0 and table.getn(factoryCalls)==0 and table.getn(cleared)==0)
          out.route[1].position[1]=2; assert(rt:Snapshot(1).nativeRoute.route[1].position[1]==50)
        ''')

    def test_native_height_and_missing_height_fallback(self):
        self.prepare()
        self.runlua("""
          function GetTerrainHeight(x,z) return 25 end
          function GetSurfaceHeight(x,z) return 30 end
          data=sample(); data.commands[1].position={50,42,50}
          data.commands[2].position={100,nil,100}; observe(data)
          assert(g.nativeObservation.route[1].position[2]==42)
          assert(g.nativeObservation.route[2].position[2]==30)
        """)

    def test_wrong_group_revision_root_and_foreign_source_rejected(self):
        self.prepare()
        self.runlua('''
          assert(observe(sample({groupId=999})).key=='group_unavailable')
          assert(observe(sample({expectedRevision=g.revision+1})).key=='revision_conflict')
          observe(sample({entityId=999})); assert(not g.nativeObservation)
          now=60; rt:Action(2,'native_route_observe',{},nil,sample()); assert(not g.nativeObservation)
        ''')

    def test_stale_future_nan_and_negative_timestamps_rejected(self):
        self.prepare()
        self.runlua('''
          -- UI_ROUTE_STALE_TICKS=120: at now=150 a tick of 0 is stale (0<30),
          -- 151 is future, NaN/-1/non-integer/infinity are always bad.
          now=150
          for _,tick in ipairs({0,151,0/0,-1,149.5,math.huge}) do
            rt.lastNativeObservation=nil; observe(sample({observedTick=tick})); assert(not g.nativeObservation)
          end
        ''')

    def test_observation_within_wide_sync_window_accepted(self):
        # v54: UI_ROUTE_STALE_TICKS=120 (was 30). A UI observation whose
        # observedTick lags the current sim tick by more than 30 but less than
        # 120 ticks must still be accepted — the sim→UI sync delay can make
        # snapshot.tick significantly behind GetGameTick(). This is the
        # scenario that produced ui_observation=none in game_28270502.
        self.prepare()
        self.runlua('''
          now=100
          rt.lastNativeObservation=nil; observe(sample({observedTick=70}))
          assert(g.nativeObservation and g.nativeObservation.status=='ok')
        ''')

    def test_malformed_payloads_rejected_without_partial_commit(self):
        self.prepare()
        self.runlua('''
          local cases={
            {status='guess'}, {commands='bad'}, {commands={}},
            {commands={{type='Build',ID=1,position={10,0,10}}}},
            {commands={{type='Patrol',ID=1,target=99,position={10,0,10}}}},
            {commands={{type='Patrol',ID=0/0,position={10,0,10}}}},
            {commands={{type='Patrol',ID=1.5,position={10,0,10}}}},
            {commands={{type='Patrol',ID=1,position={513,0,10}}}},
            {commands={{type='Patrol',ID=1,position={10,0,math.huge}}}},
            {commands={{type='Patrol',ID=1,position={10,0,10}},{type='Patrol',ID=1,position={20,0,20}}}},
            {status='empty',commands={{type='Move',ID=1,position={10,0,10}}}}}
          for _,bad in ipairs(cases) do rt.lastNativeObservation=nil; observe(sample(bad)); assert(not g.nativeObservation) end
          local q={}; for i=1,33 do q[i]={type='Patrol',ID=i,position={10,0,20}} end
          rt.lastNativeObservation=nil; observe(sample({commands=q})); assert(not g.nativeObservation)
          q={[2]={type='Move',ID=1,position={10,0,20}}}
          rt.lastNativeObservation=nil; observe(sample({commands=q})); assert(not g.nativeObservation)
        ''')

    def test_global_budget_and_reordered_samples(self):
        self.prepare()
        self.runlua('''
          observe(); first=g.nativeObservation
          other=make(20,true); rt:Configure(1,other); second=rt.current[1]
          rt:Action(1,'native_route_observe',{},nil,sample({groupId=second.id,expectedRevision=second.revision,entityId=20}))
          assert(not second.nativeObservation)
          -- An empty/unsupported observation must NOT overwrite a previous 'ok'
          -- observation that has a route. The factory's patrol is consumed by
          -- production between observations; the squad still needs the route
          -- that was there when assembly started (game_28269236).
          now=60; observe(sample({observedTick=50,status='empty',commands={}})); assert(g.nativeObservation==first)
          now=70; observe(sample({status='unsupported',commands={}})); assert(g.nativeObservation==first)
          -- A new 'ok' observation with a different route DOES replace.
          now=80; observe(sample({observedTick=75,commands={{type='Patrol',ID=99,position={200,0,200}}}})); assert(g.nativeObservation~=first and g.nativeObservation.status=='ok')
        ''')

    def test_snapshot_expires_and_clearing_removes_observation_without_orders(self):
        self.prepare()
        self.runlua('''
          observe(); now=81; out=rt:Snapshot(1).nativeRoute
          assert(out.status=='stale_observed' and not out.canIntercept)
          rt:Action(1,'squads_clear',{},nil,{groupId=g.id,expectedRevision=g.revision})
          assert(not g.nativeObservation and table.getn(calls)==0 and table.getn(cleared)==0)
        ''')

    def test_service_suppresses_passive_messages_and_keeps_request_log_quiet(self):
        self.lua.execute((MOD/'lua/service.lua').read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root}); before=table.getn(logs)
          Request(Runtime,1,'native_route_observe',{},nil,{groupId=999,expectedRevision=1})
          assert(not Sync.SquadAssemblyPlaytest.armies[1].message and table.getn(logs)==before)
        ''')

    def test_observation_failure_does_not_fault_or_pause_gameplay(self):
        self.lua.execute((MOD/'lua/service.lua').read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root}); first=Sync.SquadAssemblyPlaytest.armies[1].snapshot
          local original=Runtime.New
          -- Runtime methods are shared; only this passive path fails.
          local methods=getmetatable(rt)
          function methods:ObserveNativeRoute() error('read failed') end
          Request(Runtime,1,'native_route_observe',{},nil,{groupId=first.id,expectedRevision=first.revision})
          assert(not Sync.SquadAssemblyPlaytest.armies[1].message)
          assert(Sync.SquadAssemblyPlaytest.armies[1].snapshot.state=='running')
        ''')


class RoutePanelUITests(unittest.TestCase):
    """The route tab must show the route the mod actually follows."""

    setUp = ui_fixture.PlaytestUITests.setUp
    runlua = ui_fixture.PlaytestUITests.runlua
    ev = ui_fixture.PlaytestUITests.ev

    def test_every_route_tab_key_exists_in_both_dictionaries(self):
        # v28 added these two keys to the UI but not to the dictionary, so the
        # player saw the raw key name instead of a label. Any key used by the
        # route tab must exist in RU and EN.
        for key in ('route_from_factory', 'route_readonly_hint'):
            for lang in ('ru', 'en'):
                value = self.ev("localization.%s['%s']" % (lang, key))
                self.assertTrue(value, '%s missing from %s dictionary' % (key, lang))
                self.assertNotIn(key, value, 'player would see the raw key')

    def test_an_empty_shared_route_does_not_hide_the_real_route(self):
        # sharedRoute is the raw g.route, often empty; the real route is s.route
        # (from the native Patrol). An empty table is TRUE in Lua, so
        # `sharedRoute or route` picked the empty one and the list rendered blank
        # even with a live Patrol on the factory.
        self.runlua("""
          Update({army=1,groups={},snapshot={id=1,state='on',revision=1,items={},plans={},catalogue={},
            sharedRoute={}, route={{action='Patrol',position={100,0,100}}}}})
          assert(buttons['Маршрут']==nil) -- route tab intentionally removed
        """)
        # The waypoint row must actually be rendered, not just the list created.
        signature = self.ev('S_pointSignature()') if False else self.ev(
            '(function() for _,l in pairs(lists) do if l.psgSignature and l.psgSignature~=\'\' then return l.psgSignature end end return \'\' end)()')
        self.assertIn('100.0', str(signature), 'route row must render with the Patrol coordinates')


class NativeObservationUITests(unittest.TestCase):
    setUp=ui_fixture.PlaytestUITests.setUp
    runlua=ui_fixture.PlaytestUITests.runlua

    def prepare(self):
        self.runlua('''
          reads=0
          function GetUnitById(id)
            assert(id==10)
            return {GetEntityId=function() return id end,IsDead=function() return false end,GetArmy=function() return 1 end,
              GetCommandQueue=function() reads=reads+1; return {{type='Move',ID=1,position={10,0,20}},{type='Patrol',ID=2,position={30,0,40}}} end}
          end
          snapshot={id=1,tick=50,entityId=10,revision=4,state='running',items={},catalogue={'tank'},route={},
            plans={{items={{blueprint='tank',count=2}},repeats=1,formation='GrowthFormation'}}}
          Update({army=1,snapshot=snapshot})
        ''')

    def test_automatic_read_is_bounded_and_does_not_require_a_click(self):
        self.prepare()
        self.runlua('''
          for i=1,100 do overlay:OnFrame(.01) end
          assert(reads==1 and table.getn(sent)==1)
          local args=sent[1].Args
          assert(args.action=='native_route_observe' and args.groupId==1 and args.entityId==10 and args.expectedRevision==4 and args.observedTick==50)
          assert(args.commands[2].type=='Patrol' and not args.requestId)
        ''')

    def test_dirty_hidden_or_armed_ui_does_not_poll_or_disarm(self):
        self.prepare()
        self.runlua('''
          buttons['Составы']:OnClick(); buttons['unit_slot_1']:OnClick(); overlay:OnFrame(2)
          assert(reads==0 and table.getn(sent)==0)
          buttons['Отменить правки']:OnClick(); buttons['Отменить правки']:OnClick()
          click(buttons['Squad Manager']); overlay:OnFrame(2); assert(reads==0)
          -- A world click with nothing armed must reach the game untouched.
          view:HandleEvent({Type='ButtonPress',Modifiers={Left=true}})
          assert(table.getn(sent)==0)
        ''')

