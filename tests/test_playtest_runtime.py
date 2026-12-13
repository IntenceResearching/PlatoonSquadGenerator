"""Playable build mocks: native FAF engine/UI behavior still needs game testing."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'PlatoonSquadGenerator'


class PlaytestRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().L = self.lua.execute((MOD / 'lua/localization.lua').read_text())
        self.lua.globals().Runtime = self.lua.execute((MOD / 'lua/runtime.lua').read_text())
        self.lua.execute('''
          now=0; calls={}; logs={}; Sync={}; threads={}
          categories={FACTORY='factory',MOBILE='mobile',ALLUNITS='all'}
          ArmyBrains={{Human=true},{Human=false}}
          ScenarioInfo={size={512,512}}
          function EntityCategoryContains(cat,u) return cat=='all' or u[cat]==true end
          function GetGameTick() return now end
          function GetTerrainHeight(x,z) return 0 end
          function GetSurfaceHeight(x,z) return 0 end
          function WARN(s) table.insert(logs,s) end
          LOG=WARN
          function ForkThread(fn) table.insert(threads,fn) end
          function WaitTicks(n) coroutine.yield(n) end
          function make(id,isfactory,army)
            local u={id=id,army=army or 1,factory=isfactory or false,mobile=not isfactory,
              pos={20,0,20},bp=isfactory and 'factory' or 'tank',callbacks={},paused=true,
              q={},fraction=1}
            function u:GetArmy() return self.army end
            function u:GetEntityId() return self.id end
            function u:GetBlueprint() return {BlueprintId=self.bp} end
            function u:GetGuardedUnit() return self.guard end
            function u:GetRallyPoint() return self.rally end
            function u:GetCommandQueue() return self.q end
            function u:GetPosition() return self.pos end
            function u:IsPaused() return self.paused end
            function u:GetFractionComplete() return self.fraction end
            function u:IsUnitState(s) return s=='Attached' and self.attached end
            function u:AddUnitCallback(fn,kind)
              self.callbacks[kind]=self.callbacks[kind] or {}
              table.insert(self.callbacks[kind],fn)
            end
            function u:AddOnStartBuildCallback(fn) self:AddUnitCallback(fn,'start') end
            function u:AddOnUnitBuiltCallback(fn,cat) assert(cat=='all'); self:AddUnitCallback(fn,'built') end
            function u:Event(kind,unit)
              for _,fn in ipairs(self.callbacks[kind] or {}) do fn(self,unit) end
            end
            return u
          end
          factoryCalls={}; cleared={}
          function IssueClearFactoryCommands(units) table.insert(factoryCalls,{'clear',units}) end
          function IssueFactoryRallyPoint(units,p)
            table.insert(factoryCalls,{'set',units,p})
            for _,u in ipairs(units) do u.rally={p[1],p[2],p[3]} end
          end
          function IssueClearCommands(units)
            for _,u in ipairs(units) do table.insert(cleared,u); u.q={} end
          end
          function IssueMove(units,p)
            table.insert(calls,{'rally',units,p})
            for _,u in ipairs(units) do u.q={{commandType=2,x=p[1],y=p[2],z=p[3]}} end
          end
          function IssueFormMove(units,p,f,a) table.insert(calls,{'move',units,p,f,a}) end
          function IssueFormPatrol(units,p,f,a) table.insert(calls,{'patrol',units,p,f,a}) end
          function template(f)
            f.q={{commandType=7,blueprintId='tank'},{commandType=7,blueprintId='tank'}}
          end
          rt=Runtime.New(); root=make(10,true); template(root)
          assert(rt:Configure(1,root)); g=rt.current[1]
          function action(name,units,p) return L.Message(rt:Action(1,name,units or {},p),'ru') end
          function setup()
            action('rally',{}, {50,0,50}); action('move',{}, {100,0,100})
            action('patrol',{}, {120,0,120}); action('toggle')
          end
          function build(f,id,bp)
            local u=make(id,false); u.bp=bp or 'tank'; u.pos={30,0,20}
            f:Event('start',u); f:Event('built',u)
            local rally=f.rally or (f.guard and f.guard.rally)
            if rally then u.q={{commandType=2,x=rally[1],y=rally[2],z=rally[3]}} end
            return u
          end
          function arrive(u) u.pos={50,0,50}; u.q={} end
        ''')

    def runlua(self, text): return self.lua.execute(text)
    def ev(self, text): return self.lua.eval(text)

    def test_full_cycle_two_batches_no_reclaim_or_repeat_changes(self):
        self.runlua('''
          setup(); a=build(root,101); b=build(root,102)
          now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick()
          rt:Tick(); c=build(root,103); d=build(root,104)
          now=60; rt:Tick(); arrive(c); arrive(d); rt:Tick(); rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 2)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 4)
        self.assertEqual(self.ev('calls[1][1]'), 'move')
        self.assertEqual(self.ev('calls[2][1]'), 'patrol')
        self.assertEqual(self.ev('calls[3][2][1].id'), 103)
        self.assertEqual(self.ev('table.getn(root.q)'), 2)
        self.assertTrue(self.ev('root.paused'))

    def test_incomplete_batch_waits(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick(); arrive(a); rt:Tick()')
        self.assertEqual(self.ev('g.sent'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_stock_exit_attached_distance_and_orders_not_replaced(self):
        self.runlua('setup(); a=build(root,101); a.attached=true; now=30; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.runlua('a.attached=false; a.pos=root.pos; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.runlua('a.pos={30,0,20}; a.q={{commandType=16}}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.runlua('a.q={}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_release_and_replacement_without_stopping_factory(self):
        self.runlua('''
          setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          action('release',{a}); arrive(a); arrive(b); rt:Tick()
          c=build(root,103); now=60; rt:Tick(); arrive(c); rt:Tick()
        ''')
        self.assertEqual(self.ev('g.sent'), 1)
        self.assertEqual(self.ev('calls[1][2][1].id'), 102)
        self.assertEqual(self.ev('calls[1][2][2].id'), 103)
        self.assertEqual(self.ev('g.released'), 1)

    def test_mixed_release_is_all_or_nothing(self):
        self.runlua("a=build(root,101); action('release',{a,make(999,false)})")
        self.assertEqual(self.ev('table.getn(g.units)'), 1)

    def test_death_or_transfer_removed_from_buffer(self):
        for field in ('a.Dead=true', 'a.army=2'):
            with self.subTest(field=field):
                self.setUp()
                self.runlua('a=build(root,101); ' + field + '; rt:Tick()')
                self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_assistant_explicit_binding_and_guard_loss(self):
        self.runlua("assistant=make(11,true); assistant.guard=root; action('bind',{assistant}); a=build(assistant,101)")
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.runlua('assistant.guard=nil; rt:Tick()')
        self.assertEqual(self.ev('g.fault'), 'factory_or_guard_changed')
        self.assertTrue(self.ev('g.paused'))

    def test_assistant_preflight_rejects_entire_mixed_selection(self):
        self.runlua("assistant=make(11,true); assistant.guard=root; bad=make(12,true); action('bind',{assistant,bad})")
        self.assertEqual(self.ev('table.getn(g.factories)'), 1)

    def test_initial_unpaired_build_skipped(self):
        self.runlua("a=make(101,false); root:Event('built',a)")
        self.assertEqual(self.ev('g.skipped'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_object_mismatch_stops_group(self):
        self.runlua("root:Event('start',make(101,false)); root:Event('built',make(101,false))")
        self.assertIn('build_pair_mismatch', self.ev('g.fault'))

    def test_pause_tracks_without_new_orders_then_resume(self):
        self.runlua("setup(); action('toggle'); a=build(root,101); now=30; rt:Tick()")
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.runlua("action('toggle'); rt:Tick()")
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_disable_callbacks_inert_and_reconfigure_no_old_units(self):
        self.runlua("setup(); a=build(root,101); action('disable'); b=build(root,102); template(root); rt:Configure(1,root); c=build(root,103)")
        self.assertFalse(self.ev('g.enabled'))
        self.assertEqual(self.ev('table.getn(rt.current[1].units)'), 1)
        self.assertEqual(self.ev('rt.current[1].units[1].object.id'), 103)

    def test_native_partial_error_never_retried(self):
        self.runlua('''
          setup(); a=build(root,101); b=build(root,102); now=30; rt:Tick()
          arrive(a); arrive(b)
          IssueFormPatrol=function() error('native_failure') end
          rt:Tick(); rt:Tick()
        ''')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertIn('native_failure', self.ev('g.fault'))
        self.assertEqual(self.ev('table.getn(calls)'), 1)

    def test_external_orders_during_rally_release_not_overwritten(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick(); a.q={{commandType=10,x=99,z=99}}; rt:Tick()')
        self.assertEqual(self.ev('g.released'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('a.q[1].commandType'), 10)

    def test_stuck_rally_expires_without_retry(self):
        self.runlua('setup(); a=build(root,101); now=30; rt:Tick(); now=1900; rt:Tick()')
        self.assertEqual(self.ev('g.released'), 1)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_outside_template_ignored(self):
        self.runlua("a=build(root,101,'other')")
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_fault_in_one_group_does_not_stop_other(self):
        self.runlua('''
          setup(); other=make(20,true); template(other); rt:Configure(1,other); setup()
          a=build(other,201); b=build(other,202); root.Dead=true
          now=30; rt:Tick(); arrive(a); arrive(b); rt:Tick()
        ''')
        self.assertIsNotNone(self.ev('g.fault'))
        self.assertEqual(self.ev('rt.current[1].sent'), 1)

    def test_reopen_group_keeps_configuration(self):
        self.runlua('setup(); rt:Configure(1,root)')
        self.assertEqual(self.ev('table.getn(rt.groups)'), 1)
        self.assertEqual(self.ev('table.getn(g.route)'), 2)

    def test_bad_snapshot_and_nonpaused_factory_not_enrolled(self):
        for change in ('f.paused=false', 'f.q={}', 'f.q={{commandType=10}}', "f.q[4]={commandType=7,blueprintId='tank'}"):
            with self.subTest(change=change):
                self.runlua('f=make(30,true); template(f); ' + change + '; rt:Configure(1,f)')
                self.assertEqual(self.ev('table.getn(rt.groups)'), 1)

    def test_point_validation_and_paused_route_edit(self):
        self.runlua("action('rally',{}, {-1,0,0}); action('move',{}, {0/0,0,10})")
        self.assertIsNone(self.ev('g.rally'))
        self.assertEqual(self.ev('table.getn(g.route)'), 0)
        self.runlua("setup(); action('clear'); action('rally',{}, {90,0,90})")
        self.assertEqual(self.ev('g.rally[1]'), 50)
        self.assertEqual(self.ev('table.getn(g.route)'), 2)

    def test_formation_switch_and_move_before_patrol(self):
        self.runlua("action('formation'); action('patrol',{}, {90,0,90}); action('move',{}, {100,0,100})")
        self.assertEqual(self.ev('g.formation'), 'AttackFormation')
        self.assertEqual(self.ev('table.getn(g.route)'), 1)

    def test_service_authority_never_from_ui_army(self):
        self.lua.execute((MOD / 'lua/service.lua').read_text())
        self.runlua("Request(Runtime,2,'configure',{root}); Request(Runtime,-1,'configure',{root})")
        self.assertEqual(self.ev('table.getn(threads)'), 0)
        self.runlua("ArmyBrains[2].Human=true; Request(Runtime,1,'configure',{root})")
        self.assertEqual(self.ev('table.getn(threads)'), 0)
        self.runlua("ArmyBrains[2].Human=false; Request(Runtime,1,'configure',{root})")
        self.assertEqual(self.ev('table.getn(threads)'), 1)
        self.assertEqual(self.ev('Sync.SquadAssemblyPlaytest.army'), 1)

    def test_lua50_style_environment_exports(self):
        self.runlua('''
          function module(source)
            local env=setmetatable({}, {__index=_G})
            local chunk=assert(loadstring(source)); setfenv(chunk,env); chunk(); return env
          end
        ''')
        env = self.lua.globals().module((MOD / 'lua/runtime.lua').read_text())
        self.assertIsNotNone(env.GetRuntime)

    def test_status_contains_progress_and_counters(self):
        self.runlua('setup(); a=build(root,101)')
        text = self.ev("L.Summary(rt:Snapshot(1),'ru')")
        self.assertIn('tank: 1/2', text)
        self.assertIn('РАБОТА', text)


    def test_game_28262988_late_first_rally_can_finish_configuration(self):
        self.runlua("""
          action('patrol',{}, {100,0,100}); action('patrol',{}, {120,0,120})
          message=action('toggle'); assert(g.paused)
          produced={}
          for i=1,5 do produced[i]=build(root,100+i) end
          rallyMessage=action('rally',{}, {50,0,50})
          assert(g.rally and table.getn(g.units)==5)
          action('toggle'); now=30; rt:Tick()
          for _,u in ipairs(produced) do arrive(u) end
          rt:Tick(); rt:Tick()
        """)
        self.assertIn('Не задана точка сбора',self.ev('message'))
        self.assertEqual(self.ev('g.sent'),2)
        self.assertEqual(self.ev('table.getn(g.units)'),1)

    def test_missing_step_reports_rally_and_route_separately(self):
        self.assertIn('Rally фабрики',self.ev("L.Text(rt:Snapshot(1).step,nil,'ru')"))
        self.runlua("action('rally',{}, {50,0,50})")
        self.assertIn('маршрут пуст',self.ev("action('toggle')"))
        self.assertIn('Move/Patrol',self.ev("L.Text(rt:Snapshot(1).step,nil,'ru')"))
        self.runlua("action('patrol',{}, {100,0,100})")
        self.assertIn('Готово к запуску',self.ev("L.Text(rt:Snapshot(1).step,nil,'ru')"))

    def test_existing_rally_with_unit_already_sent_there_cannot_relocate(self):
        self.runlua("setup(); a=build(root,101); now=30; rt:Tick(); action('toggle'); action('rally',{}, {80,0,80})")
        self.assertEqual(self.ev('g.rally[1]'),50)
        self.assertEqual(self.ev('a.q[1].x'),50)

    def test_bind_root_and_assistant_then_repeat_is_idempotent(self):
        self.runlua("a=make(11,true); a.guard=root; action('bind',{root,a}); action('bind',{a})")
        self.assertEqual(self.ev('table.getn(g.factories)'),2)
        self.assertIsNone(self.ev('g.fault'))

    def test_bind_reports_root_only_and_missing_guard(self):
        self.assertIn('только главная',self.ev("action('bind',{root})"))
        self.runlua('a=make(11,true)')
        self.assertIn('обычный Guard',self.ev("action('bind',{a})"))
        self.assertEqual(self.ev('table.getn(g.factories)'),1)
