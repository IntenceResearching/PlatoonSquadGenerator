"""07: no pause, arbitrary sequences, truthful overflow and command preservation."""
import unittest
import test_playtest_runtime as fixture

class SimplifiedAssemblyTests(unittest.TestCase):
    setUp=fixture.PlaytestRuntimeTests.setUp
    runlua=fixture.PlaytestRuntimeTests.runlua
    ev=fixture.PlaytestRuntimeTests.ev

    def save(self,plans,immediate=False):
        self.runlua("result=rt:Action(1,'plans_save',{},nil,{plans="+plans+",immediate="+str(immediate).lower()+"})")
        return self.ev('result.key')

    def test_power_running_factory_then_route_auto_starts_without_pause(self):
        self.runlua("""other=make(20,true); other.paused=false; other.rally={50,0,50}; template(other)
          rt:Action(1,'power',{other}); action('move',{}, {100,0,100})
          a=build(other,201); b=build(other,202); now=30; rt:Tick()
          if rt.current[1].sent==0 then
            assert(a.moveTo and b.moveTo and not other.paused)
            drive(a); drive(b); now=34; rt:Tick()
          end
          assert(rt.current[1].sent==1 and not rt.current[1].fault)
          local last=calls[table.getn(calls)]
          assert(last[1]=='move' and last[3][1]==100 and table.getn(last[2])==2 and last[2][1]==a and last[2][2]==b)
        """)
        self.assertFalse(self.ev('other.paused'))
        self.assertEqual(self.ev('rt.current[1].sent'),1)
        self.assertEqual(self.ev('table.getn(other.q)'),2)

    def test_live_edit_route_and_formation_needs_no_mod_pause(self):
        self.runlua("setup(); action('formation'); action('clear'); action('move',{}, {110,0,110})")
        self.assertFalse(self.ev('g.paused'))
        self.assertEqual(self.ev('g.formation'),'AttackFormation')
        self.assertEqual(self.ev('g.route[1].position[1]'),110)
        self.assertEqual(self.ev('table.getn(calls)'),0)

    def test_arbitrary_exact_composition_sequence_and_repeats(self):
        self.runlua('setup()')
        self.assertEqual(self.save("{{items={{blueprint='scout',count=1}},repeats=1,formation='GrowthFormation'},{items={{blueprint='tank',count=2},{blueprint='engineer',count=1}},repeats=2,formation='AttackFormation'}}"),'plans_saved')
        # Future-plan units keep their inherited queue while deferred; an
        # empty queue on deferred units may instead be a player's Stop.
        self.runlua("scout=build(root,201,'scout'); eng=build(root,202,'engineer'); a=build(root,203); b=build(root,204); now=30; arrive(scout); eng.pos={50,0,50}; a.pos={50,0,50}; b.pos={50,0,50}; rt:Tick()")
        self.assertEqual(self.ev('g.planIndex'),2)
        self.assertEqual(self.ev('g.sent'),1)
        self.runlua('now=230; rt:Tick()')
        self.assertEqual(self.ev('g.sent'),2)
        self.assertEqual(self.ev('g.planIndex'),2)
        self.assertEqual(self.ev('g.planRepeat'),2)
        self.assertEqual(self.ev('dispatchCalls()[2][4]'),'AttackFormation')
        self.runlua("c=build(root,205); d=build(root,206); e=build(root,207,'engineer'); now=430; arrive(c); arrive(d); arrive(e); rt:Tick()")
        self.assertEqual(self.ev('g.sent'),3)
        self.assertEqual(self.ev('g.planIndex'),1)

    def test_pending_changes_do_not_mutate_current_squad(self):
        self.runlua('setup(); a=build(root,201)')
        self.assertEqual(self.save("{{items={{blueprint='scout',count=3}},repeats=1}}"),'plans_pending')
        self.assertEqual(self.ev('g.required.tank'),2)
        self.runlua("b=build(root,202); future=build(root,203,'scout'); now=30; arrive(a); arrive(b); arrive(future); rt:Tick()")
        self.assertEqual(self.ev('g.required.scout'),3)
        self.assertEqual(self.ev('g.units[1].object.id'),203)
        self.assertIsNone(self.ev('g.pendingPlans'))

    def test_explicit_immediate_apply_releases_excluded_types_without_order(self):
        self.runlua('setup(); a=build(root,201)')
        self.assertEqual(self.save("{{items={{blueprint='scout',count=1}},repeats=1}}",True),'plans_saved')
        self.assertEqual(self.ev('g.released'),1)
        self.assertEqual(self.ev('table.getn(g.units)'),0)
        self.assertEqual(self.ev('table.getn(calls)'),0)
        self.assertEqual(self.ev('a.q[1].x'),50)

    def test_overflow_counts_all_arrived_but_not_as_substitute_for_missing_type(self):
        self.runlua('setup()')
        self.save("{{items={{blueprint='tank',count=7},{blueprint='engineer',count=1}},repeats=1}}")
        self.runlua("for i=1,11 do local u=build(root,200+i); arrive(u) end; now=30; rt:Tick(); s=rt:Snapshot(1)")
        self.assertEqual(self.ev('s.arrived'),11)
        self.assertEqual(self.ev('s.total'),8)
        self.assertEqual(self.ev('s.ready'),7)
        self.assertEqual(self.ev('s.reason'),'waiting_units')
        self.assertEqual(self.ev('s.missing[1].blueprint'),'engineer')
        self.assertEqual(self.ev('g.sent'),0)

    def test_numerator_resets_after_dispatch_and_retains_real_surplus(self):
        self.runlua('setup(); a=build(root,201); b=build(root,202); now=30; arrive(a); arrive(b); rt:Tick(); s=rt:Snapshot(1)')
        self.assertEqual(self.ev('s.arrived'),0)
        self.assertEqual(self.ev('s.total'),2)
        self.assertEqual(self.ev('s.sent'),1)

    def test_each_plan_can_use_own_route(self):
        self.runlua('setup()')
        self.save("{{items={{blueprint='tank',count=1}},repeats=1,route={{action='patrol',position={180,0,180}}}}}")
        self.runlua('''a=build(root,201); now=30; rt:Tick()
          if g.sent==0 then
            assert(a.moveTo and a.moveTo[1]==50 and table.getn(calls)==1)
            drive(a); now=34; rt:Tick()
          end
          assert(g.sent==1 and not g.fault)
          local last=calls[table.getn(calls)]
          assert(last[1]=='patrol' and last[3][1]==180 and last[3][3]==180 and last[2][1]==a)
        ''')
        self.assertEqual(self.ev('table.getn(dispatchCalls())'),1)
        self.assertEqual(self.ev('dispatchCalls()[1][1]'),'patrol')
        self.assertEqual(self.ev('dispatchCalls()[1][3][1]'),180)

    def test_validation_rejects_unbuildable_duplicates_fractions_and_empty(self):
        for plans in ["{}","{{items={}}}","{{items={{blueprint='enemy',count=1}}}}","{{items={{blueprint='tank',count=1.5}}}}","{{items={{blueprint='tank',count=1},{blueprint='tank',count=2}}}}","{{items={{blueprint='tank',count=513}}}}","{{items={{blueprint='tank',count=1}},repeats=0}}"]:
            with self.subTest(plans=plans):
                self.assertEqual(self.save(plans),'invalid_plan')
                self.assertEqual(self.ev('g.required.tank'),2)

    def test_multiple_factory_counters_and_focus_selection_never_enrol(self):
        self.runlua('setup(); other=make(20,true); template(other); rt:Configure(1,other); rt:Action(1,"focus",{root}); counters=rt:Counters(1)')
        self.assertEqual(self.ev('table.getn(counters)'),2)
        self.assertEqual(self.ev('rt.current[1].id'),1)
        self.runlua('foreign=make(30,true); rt:Action(1,"focus",{foreign})')
        self.assertEqual(self.ev('table.getn(rt.groups)'),2)

    def test_logs_include_wait_reason_per_type_and_overflow(self):
        self.runlua('setup(); action("toggle"); for i=1,5 do local u=build(root,200+i); arrive(u) end; now=30; rt:Tick(); rt:Counters(1); text=table.concat(logs,"\\n")')
        self.assertIn('count=5/2',self.ev('text'))
        self.assertIn('reason=paused',self.ev('text'))
        self.assertIn('blueprint=tank',self.ev('text'))
        self.assertIn('waiting_ticks=',self.ev('text'))

    def test_catalogue_and_payload_are_copies(self):
        self.runlua('s=rt:Snapshot(1); s.plans[1].items[1].count=999; s.catalogue[1]="evil"; t=rt:Snapshot(1)')
        self.assertEqual(self.ev('g.required.tank'),2)
        self.assertNotEqual(self.ev('t.catalogue[1]'),'evil')

    def test_sent_units_never_reclaimed_after_sequence_edits(self):
        self.runlua('setup(); a=build(root,201); b=build(root,202); now=30; arrive(a); arrive(b); rt:Tick()')
        self.save("{{items={{blueprint='tank',count=1}},repeats=1}}")
        self.runlua('rt:Tick(); rt:Tick()')
        self.assertEqual(self.ev('g.sent'),1)
        self.assertEqual(self.ev('table.getn(g.units)'),0)

    def test_setting_first_own_route_does_not_deadlock_pending_same_composition(self):
        self.runlua("action('rally',{}, {50,0,50}); a=build(root,201)")
        self.assertEqual(self.save("{{items={{blueprint='tank',count=2}},repeats=1,route={{action='move',position={140,0,140}}}}}"),'plans_saved')
        self.runlua('b=build(root,202); now=30; arrive(a); arrive(b); rt:Tick()')
        self.assertEqual(self.ev('g.sent'),1)

    def test_live_queue_difference_not_automatic_composition_change(self):
        self.runlua("root.q={{commandType=7,blueprintId='scout'}}; s=rt:Snapshot(1)")
        self.assertTrue(self.ev('s.queueDiff'))
        self.assertEqual(self.ev('g.required.tank'),2)

    def test_fault_power_switch_does_not_silently_resume_fault(self):
        self.runlua("rt:Fail(g,'factory_or_guard_changed'); result=rt:Action(1,'power',{root})")
        self.assertEqual(self.ev('result.key'),'fault')
        self.assertTrue(self.ev('g.paused'))

    def test_numeric_blueprint_registry_uses_canonical_ids_not_numeric_keys(self):
        self.runlua("""__blueprints={
            [3699]={BlueprintId='tank',CategoriesHash={MOBILE=true}},
            [3700]={BlueprintId='scout',CategoriesHash={MOBILE=true}},
            tank_alias={BlueprintId='tank',CategoriesHash={MOBILE=true}},
            [3701]={BlueprintId='missing',CategoriesHash={MOBILE=true}},
            [3702]={CategoriesHash={MOBILE=true}},
            prop='not a unit',
          }
          function root:CanBuild(bp)
            assert(type(bp)=='string','numeric key sent to engine')
            if bp=='missing' then error('Unknown unit blueprint id') end
            return bp=='tank' or bp=='scout'
          end
          list=rt:Catalogue(g)
          assert(table.getn(list)==2 and list[1]=='scout' and list[2]=='tank')
          result=rt:Action(1,'plans_save',{},nil,{plans={{items={{blueprint=list[2],count=3}},repeats=1}}})
          assert(result.key=='plans_saved' and g.required.tank==3)
        """)

    def test_invalid_engine_blueprint_cannot_fault_group_during_validation(self):
        self.runlua("""function root:CanBuild(bp) error('Unknown unit blueprint id') end
          result=rt:Action(1,'plans_save',{},nil,{plans={{items={{blueprint='bogus',count=1}},repeats=1}}})
          assert(result.key=='invalid_plan' and not g.fault)
          assert(not rt:Buildable(g,3699))
        """)

    def test_service_numeric_registry_publishes_catalogue_and_visible_error_on_failure(self):
        from test_playtest_runtime import MOD
        self.lua.execute((MOD/'lua/service.lua').read_text())
        self.runlua("""__blueprints={[3699]={BlueprintId='tank',CategoriesHash={MOBILE=true}}}
          local original=Runtime.New; local instance
          function Runtime.New() instance=original(); return instance end
          Request(Runtime,1,'power',{root})
          assert(Sync.SquadAssemblyPlaytest.armies[1].snapshot.catalogue[1]=='tank')
          -- A root GetBlueprint error may now be caught defensively. Inject a
          -- genuine publishing error to exercise the service's pcall branch.
          function instance:Snapshot() error('status probe') end
          Request(Runtime,1,'focus',{root})
          assert(Sync.SquadAssemblyPlaytest.armies[1].message.key=='status_unavailable')
          local found=false; for _,line in ipairs(logs) do
            if string.find(line,'status_failed',1,true) and string.find(line,'status probe',1,true) then found=true end
          end
          assert(found)
        """)

    def test_repeated_dispatch_has_fixed_buffer_and_linear_metrics_queries(self):
        self.runlua("""setup(); queries=0
          for batch=1,500 do
            local a=build(root,1000+batch*2); local b=build(root,1001+batch*2)
            now=batch*200; arrive(a); arrive(b); rt:Tick()
            assert(table.getn(g.units)==0 and g.sent==batch and not g.fault)
          end
          a=build(root,9001); b=build(root,9002); now=100030
          arrive(a); arrive(b); action('toggle'); rt:Tick()
          for _,u in ipairs({a,b}) do
            local old=u.GetCommandQueue
            u.GetCommandQueue=function(self) queries=queries+1; return old(self) end
          end
          local s=rt:Snapshot(1); local c=rt:Counters(1)
          assert(queries<=4 and s.arrived==2 and c[1].arrived==2)
          local old=rt.Snapshot; rt.Snapshot=function() error('expensive full snapshot called') end
          assert(table.getn(rt:Counters(1))==1); rt.Snapshot=old
        """)

    def test_invalid_and_transient_native_rally_cannot_release_buffer_every_tick(self):
        self.runlua("""setup(); a=build(root,201)
          root.rally={-1,0,-1}
          for i=1,50 do now=i*10; rt:Tick() end
          assert(table.getn(g.units)==1 and g.released==0)
          root.rally={80,0,80}
          for i=1,3 do now=now+10; rt:Tick() end
          assert(g.rally[1]==80 and g.released==1)
          for i=1,50 do now=now+10; rt:Tick() end
          assert(g.released==1)
        """)

    def test_metrics_scale_with_candidates_not_number_of_blueprint_types(self):
        self.runlua("""function root:CanBuild() return true end
          local items={}
          for i=1,32 do items[i]={blueprint='type' .. i,count=2} end
          assert(rt:Action(1,'plans_save',{},nil,{plans={{items=items,repeats=1}}}).key=='plans_saved')
          setup(); action('toggle')
          queries=0
          for i=1,32 do for j=1,2 do
            local u=build(root,1000+i*2+j,'type' .. i); arrive(u)
            local old=u.GetCommandQueue
            u.GetCommandQueue=function(self) queries=queries+1; return old(self) end
          end end
          now=30; rt:Tick(); queries=0
          local snapshot=rt:Snapshot(1); local counters=rt:Counters(1)
          assert(snapshot.arrived==64 and counters[1].arrived==64)
          assert(queries<=128,'more than two linear passes')
        """)

    def test_deleting_last_squad_is_explicit_and_releases_without_orders(self):
        self.runlua("""setup(); a=build(root,201)
          local before=table.getn(calls)
          result=rt:Action(1,'plans_delete',{},nil,{plans={}})
          assert(result.key=='plans_deleted' and table.getn(g.plans)==0)
          assert(table.getn(g.units)==0 and g.released==1 and table.getn(calls)==before)
          assert(a.q[1].x==50 and rt:Snapshot(1).reason=='step_template')
        """)

    def test_connection_recheck_preserves_configuration_and_never_issues_guard(self):
        self.runlua("""setup(); assistant=make(11,true); assistant.guard=root; action('bind',{assistant})
          assistant.guard=nil; rt:Tick(); assert(g.fault and g.faultFactory==11)
          local result=rt:Action(1,'repair',{})
          assert(result.key=='assistant_connection' and g.fault)
          assistant.guard=root; result=rt:Action(1,'repair',{})
          assert(result.key=='connection_restored' and not g.fault and not g.paused)
          assert(g.required.tank==2 and table.getn(g.route)==2 and table.getn(calls)==0)
        """)
