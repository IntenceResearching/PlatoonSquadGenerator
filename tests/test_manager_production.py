"""Autoproduction accounting with fake native handles. NOT native FAF proof."""
import unittest
import test_playtest_runtime as fixture


class ManagerProductionTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def prepare(self):
        self.runlua('''
          setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
          rt:SavePlans(g,{{items={{blueprint='tank',count=2},{blueprint='scout',count=1}},repeats=1}},true)
          function root:GetNumBuildOrders() return table.getn(self.q) end
          handles={}; orders={}
          function IssueBuildFactory(units,bp,n)
            assert(units[1]==root)
            local handle={done=false,bp=bp,count=n}; table.insert(handles,handle)
            table.insert(orders,{bp=bp,count=n}); return handle
          end
          function IsCommandDone(handle) return handle.done end
          function request(action,extra)
            extra=extra or {}; extra.groupId=g.id; extra.expectedRevision=g.revision
            return rt:Action(1,action,{},nil,extra)
          end
          assert(request('production_enable',{nativeRepeat=false}).key=='production_started')
        ''')

    def test_pending_handle_never_duplicates_demand(self):
        self.prepare()
        self.runlua('for i=1,500 do rt:Tick() end')
        self.assertEqual(self.ev('table.getn(orders)'), 1)
        self.assertEqual(self.ev('orders[1].count'), 2)
        self.assertEqual(self.ev("g.production.issued.tank"), 2)

    def test_reserved_to_active_and_tracked_without_double_counting(self):
        self.prepare()
        self.runlua('''
          rt:Tick()
          a=make(101,false); root:Event('start',a)
          assert(g.production.issued.tank==2 and g.production.active[a]=='tank')
          assert(g.production.observedCounts.tank==1 and g.production.issued.tank==2)
          root:Event('start',a)
          assert(g.production.issued.tank==2 and g.production.observedCounts.tank==1)
          root:Event('built',a)
          assert(not g.production.active[a] and table.getn(g.units)==1)
          b=build(root,102); handles[1].done=true
          rt:Tick(); assert(orders[2].bp=='scout' and orders[2].count==1)
          c=build(root,103,'scout'); handles[2].done=true
          for i=1,50 do rt:Tick() end
        ''')
        self.assertEqual(self.ev('table.getn(orders)'), 2)
        self.assertEqual(self.ev('g.production.issued.scout'), 1)

    def test_unknown_native_result_cannot_be_retried_by_toggle_or_reenrol(self):
        self.prepare()
        self.runlua('''
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); error('partial native issue') end
          rt:Tick(); request('production_disable')
          rejected=request('production_enable',{nativeRepeat=false})
          request('squads_clear')
          rt:Action(1,'disable',{},nil,{groupId=g.id})
          rt:Configure(1,root); g=rt.current[1]
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}}}},true)
          again=request('production_enable',{nativeRepeat=false})
          for i=1,500 do rt:Tick() end
        ''')
        self.assertEqual(self.ev('rejected.key'), 'production_unresolved')
        self.assertEqual(self.ev('again.key'), 'production_unresolved')
        self.assertEqual(self.ev('table.getn(orders)'), 1)

    def test_complete_handle_without_observed_starts_is_unknown_not_retry(self):
        # The guarantee: a native request whose builds never started must never be
        # re-ordered. Orders are issued one blueprint at a time, so a two-part
        # template legitimately produces two requests; what must NOT happen is a
        # THIRD one repeating the same unmet deficit.
        self.prepare()
        self.runlua('''
          rt:Tick()                      -- tank x2
          handles[1].done=true; rt:Tick() -- scout x1
          local afterBoth=table.getn(orders)
          handles[2].done=true
          for i=1,500 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==afterBoth, 'must not re-order an unknown result')
        ''')
        self.assertEqual(self.ev('g.production.blocked'), 'unknown_result')

    def test_ambiguous_two_remaining_builds_are_not_automatically_reordered(self):
        self.prepare()
        self.runlua("""
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(g.production.blocked=='unknown_result' and g.production.issued.tank==2)
          assert(g.production.uncertainIssued.tank==2 and not g.fault)
          for i=1,200 do now=now+10; rt:Tick() end
          -- The unknown tank obligation remains reserved, but this empty-queue
          -- mock still permits the independently confirmed scout deficit.
          assert(table.getn(orders)==2 and orders[2].bp=='scout')
          assert(g.production.issued.tank==2 and g.production.issued.scout==1)
          assert(g.production.uncertainIssued.scout==1 and not g.fault)
          -- Build callbacks have no order provenance; same-type builds cannot
          -- consume ambiguous reservations or silently release the duplicate guard.
          a=build(root,101); b=build(root,102); c=build(root,103,'scout')
          assert(g.production.issued.tank==2 and g.production.issued.scout==1)
          assert(g.production.uncertainIssued.tank==2 and g.production.uncertainIssued.scout==1)
        """)

    def test_nil_result_retains_blueprint_reservation_without_hidden_fault(self):
        self.prepare()
        self.runlua("""
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick()
          assert(g.production.blocked=='unknown_result')
          assert(g.production.issued.tank==2 and g.production.uncertainIssued.tank==2)
          assert(g.production.uncertainTypes.tank and not g.fault)
          assert(table.getn(orders)==1)
        """)

    def test_queue_decrements_before_start_and_built_do_not_spend_twice(self):
        self.prepare()
        self.runlua("""
          setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          function IssueBuildFactory(units,bp,n)
            table.insert(orders,{bp=bp,count=n})
            root.q={{commandType=7,blueprintId=bp},{commandType=7,blueprintId=bp}}
            return nil
          end
          rt:Tick()
          assert(g.production.issued.tank==2 and g.production.uncertainIssued.tank==2)
          candidate=make(911,false)
          table.remove(root.q,1) -- queue changes before start
          root:Event('start',candidate)
          table.remove(root.q,1) -- unrelated queue change before built
          root:Event('built',candidate)
          assert(g.production.issued.tank==2 and g.production.uncertainIssued.tank==2)
          for i=1,100 do now=now+10; rt:Tick() end
          assert(g.production.issued.tank==2 and table.getn(orders)==1)
          assert(g.production.blocked=='unknown_result' and not g.fault)
        """)

    def test_equal_visible_queue_counts_do_not_prove_nil_order_completion(self):
        self.prepare()
        self.runlua('''
          setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          function IssueBuildFactory(units,bp,n)
            table.insert(orders,{bp=bp,count=n})
            root.q={{commandType=7,blueprintId=bp},{commandType=7,blueprintId=bp}}
            return nil
          end
          rt:Tick()
          -- GetNumBuildOrders and GetCommandQueue agree in this mock, but that
          -- does not establish that the visible snapshot contains every native
          -- commitment. Same-type starts/builts cannot release this reservation.
          assert(root:GetNumBuildOrders(categories.ALLUNITS)==table.getn(root.q))
          a=build(root,921); b=build(root,922)
          assert(g.production.issued.tank==2 and g.production.uncertainIssued.tank==2)
          now=30; rt:Tick(); arrive(a); arrive(b)
          for i=1,100 do now=now+10; rt:Tick() end
          assert(g.sent==1 and g.production.issued.tank==2)
          assert(g.production.uncertainIssued.tank==2 and table.getn(orders)==1)
          assert(g.production.blocked=='unknown_result')
        ''')

    def test_two_batches_after_nil_or_handle_require_explicit_risk_confirmation(self):
        script = """
          setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          outcome='OUTCOME'
          function IssueBuildFactory(units,bp,n)
            table.insert(orders,{bp=bp,count=n})
            if outcome=='nil' then return nil end
            local h={done=false}; table.insert(handles,h); return h
          end
          rt:Tick()
          assert(table.getn(orders)==1 and g.production.issued.tank==2)
          first=build(root,930); second=build(root,931)
          if outcome=='handle' then handles[1].done=true; rt:Tick() end
          arrive(first); arrive(second)
          for i=1,150 do now=now+10; rt:Tick() end
          assert(g.sent==1 and table.getn(g.units)==0)
          assert(table.getn(orders)==1)
          assert(g.production.issued.tank==2 and g.production.uncertainIssued.tank==2)
          assert(g.production.blocked=='unknown_result')
          request('production_disable')
          risk=request('production_enable',{nativeRepeat=false,resolveLock=true})
          assert(risk.key=='production_started')
          rt:Tick()
          assert(table.getn(orders)==2 and orders[2].bp=='tank' and orders[2].count==2)
        """
        for outcome in ('nil', 'handle'):
            with self.subTest(outcome=outcome):
                self.setUp()
                self.prepare()
                self.runlua(script.replace('OUTCOME', outcome))

    def test_manual_dispatch_does_not_settle_unknown_nil_order_reservation(self):
        self.prepare()
        self.runlua("""
          setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(g.production.issued.tank==2 and g.production.uncertainIssued.tank==2)
          manualA=build(root,901); manualB=build(root,902); arrive(manualA); arrive(manualB)
          for i=1,200 do now=now+10; rt:Tick() end
          assert(g.sent==1 and table.getn(g.units)==0)
          assert(g.production.issued.tank==2 and g.production.uncertainIssued.tank==2)
          assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
          assert(not g.fault)
        """)

    def test_manual_build_cancellation_does_not_settle_unknown_order_reservation(self):
        self.prepare()
        self.runlua("""
          setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(g.production.issued.tank==1 and g.production.uncertainIssued.tank==1)
          manual=make(902,false); root:Event('start',manual)
          assert(g.production.active[manual]=='tank')
          root:Event('OnFailedToBuild')
          assert(not g.production.active[manual])
          for i=1,100 do now=now+10; rt:Tick() end
          assert(g.production.issued.tank==1 and g.production.uncertainIssued.tank==1)
          assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
          assert(not g.fault)
        """)

    def test_lost_unknown_unit_does_not_release_reservation_or_duplicate_request(self):
        self.prepare()
        self.runlua("""
          setup(); rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=1}},true)
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(g.production.issued.tank==1 and g.production.uncertainIssued.tank==1)
          unit=build(root,101); unit.pos={50,0,50}
          assert(table.getn(g.units)==1 and g.production.issued.tank==1)
          g.units[1].baseline={{commandType=2,x=50,y=0,z=50}}
          unit.q={{commandType=10,x=333,z=333}}
          for i=1,100 do now=now+10; rt:Tick() end
          assert(table.getn(g.units)==0)
          assert(g.production.issued.tank==1 and g.production.uncertainIssued.tank==1)
          assert(table.getn(orders)==1 and g.production.blocked=='unknown_result')
          assert(not g.fault)
        """)

    def test_same_type_candidate_from_non_nil_handle_does_not_spend_until_dispatch(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          rt:Tick(); assert(g.production.waiting and g.production.issued.tank==2)
          unit=build(root,121); unit.pos={50,0,50}
          assert(g.production.issued.tank==2 and g.production.observedCounts.tank==1)
          g.units[1].baseline={{commandType=2,x=50,y=0,z=50}}
          unit.q={{commandType=10,x=333,z=333}}
          rt:Tick(); assert(table.getn(g.units)==0)
          assert(g.production.issued.tank==2 and g.production.observedCounts.tank==1)
          assert(g.production.waiting and table.getn(orders)==1)
          handles[1].done=true
          for i=1,100 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.issued.tank==2)
          assert(not g.fault)
        ''')

    def test_18_of_20_and_19_of_20_keep_per_type_reservations_without_repeats(self):
        self.prepare()
        self.runlua('''
          rt:SavePlans(g,{{items={{blueprint='tank',count=20}},repeats=1}},true)
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); assert(table.getn(orders)==1 and orders[1].count==20)
          for i=1,18 do local u=build(root,200+i); u.pos={50,0,50} end
          assert(table.getn(g.units)==18 and g.production.issued.tank==20)
          assert(g.production.uncertainIssued.tank==20)
          for i=1,100 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.issued.tank==20)
          local last=build(root,219); last.pos={50,0,50}
          assert(table.getn(g.units)==19 and g.production.issued.tank==20)
          for i=1,100 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.issued.tank==20)
          -- Excluding a same-blueprint build is not proof that the unknown native
          -- order disappeared. Keep the full reservation; do not reorder.
          local victim=g.units[1].object; victim.q={{commandType=10,x=333,z=333}}
          local before=table.getn(cleared)
          for i=1,100 do now=now+10; rt:Tick() end
          assert(table.getn(orders)==1 and g.production.issued.tank==20)
          assert(victim.q[1].commandType==10 and table.getn(cleared)==before)
        ''')

    def test_native_handle_timeout_keeps_its_type_reserved_but_allows_other_type(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); assert(table.getn(orders)==1 and g.production.waiting)
          now=30010; rt:Tick()
          assert(g.production.blocked=='unknown_result')
          assert(g.production.issued.tank==2 and g.production.issued.scout==1)
          assert(g.production.uncertainIssued.tank==2)
          assert(table.getn(orders)==2 and orders[2].bp=='scout')
        ''')

    def test_confirmed_recovery_preserves_buffer_and_orders_only_deficit(self):
        self.prepare()
        self.runlua("""
          function IssueBuildFactory(units,bp,n) table.insert(orders,{bp=bp,count=n}); return nil end
          rt:Tick(); a=build(root,101); assert(table.getn(g.units)==1 and g.production.issued.tank==2)
          assert(g.production.uncertainIssued.tank==2)
          request('production_disable'); assert(request('production_enable',{nativeRepeat=false}).key=='production_unresolved')
          assert(request('production_enable',{nativeRepeat=false,resolveLock=true}).key=='production_started')
          assert(table.getn(g.units)==1 and g.units[1].object==a)
          now=now+10; rt:Tick()
          assert(table.getn(orders)==2 and orders[2].bp=='tank' and orders[2].count==1)
        """)

    def test_repeat_event_overrides_stale_false_ui_observation(self):
        self.prepare()
        self.runlua('root.PSGNativeRepeat=true; rt:Tick()')
        self.assertEqual(self.ev('g.production.status'), 'native_repeat')
        self.assertEqual(self.ev('table.getn(orders)'), 0)

    def test_nonempty_manual_queue_is_preserved_at_enable(self):
        self.prepare()
        self.runlua("request('production_disable'); template(root); saved=root.q; result=request('production_enable',{nativeRepeat=false})")
        self.assertEqual(self.ev('result.key'), 'production_queue_busy')
        self.assertTrue(self.ev('root.q==saved'))
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_clear_does_not_cancel_native_commitment_and_cannot_reset_lock(self):
        self.prepare()
        self.runlua("rt:Tick(); request('squads_clear'); for i=1,100 do rt:Tick() end; result=request('production_enable',{nativeRepeat=false})")
        self.assertEqual(self.ev('table.getn(orders)'), 1)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('result.key'), 'production_unresolved')

    def test_factory_pause_still_waits_but_missing_route_does_not_block_build(self):
        self.prepare()
        self.runlua('root.paused=true; rt:Tick(); assert(g.production.status=="factory_paused"); root.paused=false; g.route={}; rt:Tick()')
        self.assertEqual(self.ev('table.getn(orders)'), 1)
        self.assertEqual(self.ev('g.production.status'), 'waiting_native')

    def test_failure_without_pending_identity_keeps_unknown_reservation(self):
        self.prepare()
        self.runlua("rt:Tick(); root:Event('OnFailedToBuild'); for i=1,100 do rt:Tick() end")
        self.assertEqual(self.ev('g.production.blocked'), 'unknown_result')
        self.assertEqual(self.ev('g.production.issued.tank'), 2)
        self.assertEqual(self.ev('table.getn(orders)'), 1)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_global_scheduler_issues_at_most_one_call_per_tick(self):
        self.prepare()
        self.runlua('''
          for id=11,15 do
            local f=make(id,true); f.paused=false; f.PSGNativeRepeat=false; f.rally={50,0,50}
            function f:GetNumBuildOrders() return 0 end
            rt:Configure(1,f); local other=rt.current[1]
            rt:SavePlans(other,{{items={{blueprint='tank',count=1}}}},true)
            other.route={{action='patrol',position={100,0,100}}}
            rt:StartProduction(other,false)
          end
          function IssueBuildFactory(units,bp,n) table.insert(orders,{}); return {done=false} end
          rt:Tick()
        ''')
        self.assertEqual(self.ev('table.getn(orders)'), 1)

    def test_queue_budget_checked_before_materializing_snapshot(self):
        self.prepare()
        self.runlua('''
          function root:GetNumBuildOrders() return 10000 end
          function root:GetCommandQueue() error('large queue must not be materialized') end
          rt:Tick()
        ''')
        self.assertEqual(self.ev('g.production.status'), 'queue_budget')
        self.assertEqual(self.ev('table.getn(orders)'), 0)

    def test_repeat_hook_preserves_original_methods_and_observes_both_values(self):
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator/hook/lua/sim/Unit.lua'
        self.runlua('Unit={OnStartRepeatQueue=function(self) self.starts=(self.starts or 0)+1 end,OnStopRepeatQueue=function(self) self.stops=(self.stops or 0)+1 end}')
        self.lua.execute(path.read_text())
        self.runlua('Unit.OnStartRepeatQueue(root); assert(root.PSGNativeRepeat==true and root.starts==1); Unit.OnStopRepeatQueue(root)')
        self.assertFalse(self.ev('root.PSGNativeRepeat'))
        self.assertEqual(self.ev('root.stops'), 1)

    def test_upgrade_order_hook_observes_identity_before_delegated_callback(self):
        from pathlib import Path
        path = Path(__file__).resolve().parents[1] / 'mods/current/PlatoonSquadGenerator/hook/lua/sim/Unit.lua'
        self.runlua("""Unit={OnStartBuild=function(self,built,order)
          seen=self.PSGNativeUpgradeTarget; observedOrder=order; return 'native-result' end}""")
        self.lua.execute(path.read_text())
        self.runlua("""candidate=make(44,true); other=make(45,true)
          result=Unit.OnStartBuild(root,candidate,'Upgrade')
          assert(seen==candidate and observedOrder=='Upgrade' and result=='native-result')
          Unit.OnStartBuild(root,other,'MobileBuild'); assert(seen==nil and root.PSGNativeUpgradeTarget==nil)
        """)

    def test_unsupported_part_preflight_prevents_partial_order(self):
        self.prepare()
        self.runlua("function root:CanBuild(bp) return bp=='tank' end; rt:Tick()")
        self.assertEqual(self.ev('table.getn(orders)'), 0)
        self.assertEqual(self.ev('g.production.status'), 'blueprint_unavailable')

    def test_same_blueprint_manual_queue_is_not_appended_to(self):
        self.prepare()
        self.runlua("root.q={{commandType=7,blueprintId='tank'}}; for i=1,50 do rt:Tick() end")
        self.assertEqual(self.ev('table.getn(orders)'), 0)
        self.assertEqual(self.ev('g.production.status'), 'waiting_queue')

    def test_unknown_native_repeat_at_enable_is_not_assumed_false(self):
        self.prepare()
        self.runlua("request('production_disable'); root.PSGNativeRepeat=nil; result=request('production_enable')")
        self.assertEqual(self.ev('result.key'), 'production_repeat')

    def test_guard_assistants_do_not_receive_duplicate_production_orders(self):
        self.prepare()
        self.runlua("helper=make(11,true); helper.guard=root; rt:Install(g,helper); rt:Tick(); a=build(helper,101); b=build(root,102); handles[1].done=true; rt:Tick()")
        self.assertEqual(self.ev('table.getn(orders)'), 2)
        self.assertEqual(self.ev('orders[2].bp'), 'scout')
        self.assertEqual(self.ev('g.production.issued.tank'), 2)

    def test_disable_stops_issue_but_still_settles_existing_lifecycle(self):
        self.prepare()
        self.runlua("rt:Tick(); request('production_disable'); a=build(root,101); b=build(root,102); handles[1].done=true")
        self.assertEqual(self.ev('g.production.issued.tank'), 2)
        self.assertEqual(self.ev('g.production.observedCounts.tank'), 2)
        self.assertEqual(self.ev('next(g.production.active)'), None)
        self.assertEqual(self.ev('table.getn(orders)'), 1)

    def test_clear_keeps_ledger_settlement_but_rejects_old_partial_squad_unit(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); a=make(101,false); root:Event('start',a)
          request('squads_clear')
          rt:SavePlans(g,{{items={{blueprint='tank',count=1}}}},true)
          root:Event('built',a)
          assert(not g.production.active[a])
        ''')
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(orders)'), 1)

    def test_connected_manual_build_start_is_counted_once_not_frozen_as_unattributed(self):
        self.prepare()
        self.runlua('''
          manual=make(111,false); root:Event('start',manual)
          assert(g.production.active[manual]=='tank')
          assert(g.production.blocked==nil and (g.production.issued.tank or 0)==0)
          root:Event('built',manual)
          assert(not g.production.active[manual] and table.getn(g.units)==1)
          assert(g.production.blocked==nil)
        ''')
        self.assertEqual(self.ev('table.getn(orders)'), 0)

    def test_cancel_callback_does_not_spend_unattributed_same_blueprint_reservation(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); candidate=make(111,false); root:Event('start',candidate)
          assert(g.production.issued.tank==2 and g.production.active[candidate]=='tank')
          root:Event('OnFailedToBuild')
          assert(not g.production.active[candidate] and g.production.issued.tank==2)
          handles[1].done=true
          for i=1,100 do now=now+10; rt:Tick() end
          assert(g.production.issued.tank==2 and table.getn(orders)==2)
          assert(orders[2].bp=='scout') -- independent confirmed deficit may proceed
        ''')
        self.assertEqual(self.ev('orders[2].bp'), 'scout')

    def test_disabled_group_still_settles_exact_pending_callback_without_collection(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); pending=make(112,false); root:Event('start',pending)
          assert(g.production.active[pending]=='tank')
          rt:Action(1,'disable',{})
          root:Event('built',pending)
          assert(g.production.active[pending]==nil and table.getn(g.units)==0)
        ''')
        self.assertEqual(self.ev('table.getn(orders)'), 1)
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_dead_active_identity_is_pruned_even_after_group_disable(self):
        self.prepare()
        self.runlua('''
          rt:Tick(); doomed=make(113,false); root:Event('start',doomed)
          rt:Action(1,'disable',{}); doomed.Dead=true
          rt:Tick(); assert(g.production.active[doomed]==nil)
          assert(table.getn(g.production.activeOrder)==0)
        ''')
