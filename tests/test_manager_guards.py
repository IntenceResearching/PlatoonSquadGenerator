"""Bounded root-local Guard discovery; mocks do not prove native scheduling."""
import unittest
import test_playtest_runtime as fixture


class ManagerGuardTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def prepare(self):
        self.runlua('''
          setup(); guards={}; scans=0
          function root:GetGuards() scans=scans+1; return guards end
          function helper(id)
            local f=make(id,true); f.guard=root; table.insert(guards,f); return f
          end
        ''')

    def test_discovers_only_owned_direct_factory_guards(self):
        self.prepare()
        self.runlua('''
          a=helper(11); b=make(12,false); b.guard=root; table.insert(guards,b)
          c=make(13,true,2); c.guard=root; table.insert(guards,c)
          d=make(14,true); d.guard=a; table.insert(guards,d)
          rt:Tick(); unit=build(a,101)
        ''')
        self.assertEqual(self.ev('table.getn(g.factories)'), 2)
        self.assertEqual(self.ev('rt:Groups(1)[1].assistants'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertTrue(self.ev('rt.bindings[a].automatic'))
        self.assertEqual(self.ev('table.getn(factoryCalls)'), 1)  # set rally only; never clear queue

    def test_ambiguous_guards_are_not_registered_or_given_callbacks(self):
        self.prepare()
        self.runlua("""
          drone=helper(11); drone.engineer=true; drone.mobile=true; drone.structure=false
          pod=helper(12); pod.pod=true
          mobileFactory=helper(13); mobileFactory.mobile=true; mobileFactory.structure=false
          unclear=helper(14); unclear.structure=false
          normal=helper(15); rt:Tick()
        """)
        self.assertEqual(self.ev('table.getn(g.factories)'), 2)
        self.assertTrue(self.ev('rt.bindings[drone]==nil and rt.bindings[pod]==nil'))
        self.assertTrue(self.ev('rt.bindings[mobileFactory]==nil and rt.bindings[unclear]==nil'))
        self.assertTrue(self.ev('rt.bindings[normal]~=nil'))
        self.assertEqual(self.ev('table.getn(calls)'), 0)
        self.assertEqual(self.ev('g.guardRejectedCount'), 4)

    def test_explicit_mobile_factory_remains_supported(self):
        self.prepare()
        self.runlua("""
          f=make(22,true); f.mobile=true; f.structure=false
          rt:Configure(1,f); mobileGroup=rt.current[1]
        """)
        self.assertTrue(self.ev('mobileGroup.root==f'))

    def test_root_upgrade_transfers_group_and_lock_without_orders(self):
        self.prepare()
        self.runlua("""
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}}}},true)
          local old=root; successor=make(44,true); successor.fraction=0.1
          function old:IsUnitState(s) return s=='Upgrading' end
          rt.productionLocks[old]={issued={tank=1},active={}}
          old:Event('start',successor); assert(rt.bindings[old].upgradePending==successor)
          rt:Tick(); assert(g.root==old and not g.fault)
          successor.fraction=1; old:Event('built',successor)
          old.Dead=true; old:Event('OnKilled'); now=now+10; rt:Tick()
          assert(g.root==successor and rt.bindings[successor] and not rt.bindings[old])
          assert(rt.productionLocks[successor].issued.tank==1 and not rt.productionLocks[old])
          assert(g.plans[1].items[1].count==2 and not g.fault)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
          successor.guard=nil; unit=build(successor,101); assert(table.getn(g.units)==1)
        """)

    def test_upgrade_diagnostics_report_producer_pending_and_bounded_queue(self):
        self.prepare()
        self.runlua("""
          root.q={}; for i=1,7 do table.insert(root.q,{commandType=7,blueprintId='tank',ID=i}) end
          function root:GetNumBuildOrders() return 7 end
          unfinished=make(30,false); unfinished.fraction=0.5
          function root:GetFocusUnit() return unfinished end
          rt.bindings[root].pending=unfinished
          successor=make(44,true); root.PSGNativeUpgradeTarget=successor
          root:Event('start',successor)
          all=table.concat(logs,' | ')
          assert(string.find(all,'phase=upgrade_start factory=10 other=44 previous_pending=30',1,true))
          assert(string.find(all,'focus=30 focus_bp=tank fraction=0.5',1,true))
          assert(string.find(all,'queue_count=7 truncated=true',1,true))
          assert(not string.find(all,'entry=5',1,true))
          root:Event('built',successor); root.Dead=true; now=now+10; rt:Tick()
          assert(g.root==successor and not g.fault and table.getn(calls)==0)
        """)

    def test_upgrade_diagnostics_ignore_native_read_failures(self):
        self.prepare()
        self.runlua("""
          function root:GetNumBuildOrders() error('native failure') end
          function root:GetFocusUnit() error('native failure') end
          successor=make(44,true); root.PSGNativeUpgradeTarget=successor
          root:Event('start',successor); root:Event('built',successor); root.Dead=true
          now=now+10; rt:Tick(); assert(g.root==successor and not g.fault)
        """)

    def test_native_upgrade_flag_transfers_without_native_state_flag(self):
        self.prepare()
        self.runlua("""
          old=root; successor=make(44,true); successor.fraction=0.1
          old:Event('start',successor); successor.IsUpgrade=true
          now=now+10; rt:Tick(); successor.fraction=1
          old:Event('built',successor); old.Dead=true
          now=now+10; rt:Tick()
          assert(g.root==successor and rt.bindings[successor] and not g.fault)
        """)

    def test_observed_upgrade_order_handles_support_without_isupgrade(self):
        self.prepare()
        self.runlua("""
          old=root; successor=make(44,true); old.PSGNativeUpgradeTarget=successor
          old:Event('start',successor); old:Event('built',successor); old.Dead=true
          now=now+10; rt:Tick()
          assert(g.root==successor and rt.bindings[successor] and not g.fault)
        """)

    def test_unrelated_factory_is_not_accepted_by_stale_upgrade_target(self):
        self.prepare()
        self.runlua("""
          successor=make(44,true); root.PSGNativeUpgradeTarget=make(45,true)
          root:Event('start',successor); root:Event('built',successor)
          now=now+10; rt:Tick(); assert(g.root==root and not rt.bindings[successor])
        """)

    def test_guard_factory_upgrade_transfers_only_if_guard_preserved(self):
        self.prepare()
        self.runlua("""
          old=helper(11); rt:Tick(); successor=make(44,true); successor.guard=root
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          old.Dead=true; old:Event('OnKilled'); now=now+10; rt:Tick()
          assert(g.root==root and not rt.bindings[old] and rt.bindings[successor])
          assert(rt.bindings[successor].automatic and not g.fault)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        """)

    def test_simultaneous_root_and_helper_upgrades_transfer_root_first(self):
        self.prepare()
        self.runlua("""
          oldhelper=helper(11); rt:Tick(); oldroot=root
          newroot=make(44,true); newhelper=make(45,true)
          function oldroot:IsUnitState(s) return s=='Upgrading' end
          function oldhelper:IsUnitState(s) return s=='Upgrading' end
          oldroot:Event('start',newroot); oldhelper:Event('start',newhelper)
          oldhelper.guard=nil; newhelper.guard=newroot
          oldhelper:Event('built',newhelper); oldhelper.Dead=true
          now=now+10; rt:Tick()
          assert(g.root==oldroot and rt.bindings[oldhelper].upgradeWaiting and not g.fault)
          oldroot:Event('built',newroot); oldroot.Dead=true
          now=now+10; rt:Tick(); assert(g.root==newroot and not g.fault)
          now=now+10; rt:Tick(); assert(rt.bindings[newhelper] and not g.fault)
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        """)

    def test_helper_completion_after_guard_lost_does_not_fault_group(self):
        self.prepare()
        self.runlua("""
          old=helper(11); rt:Tick(); successor=make(44,true)
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old.guard=nil
          old:Event('built',successor); old.Dead=true; now=now+10; rt:Tick()
          assert(not g.fault and not rt.bindings[old] and not rt.bindings[successor])
          assert(table.getn(calls)==0 and table.getn(cleared)==0)
        """)

    def test_automatic_helper_successor_still_obeys_drone_filter(self):
        self.prepare()
        self.runlua("""
          old=helper(11); rt:Tick(); successor=make(44,true); successor.guard=root
          successor.mobile=true; successor.structure=false
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          old.Dead=true; now=now+10; rt:Tick()
          assert(not g.fault and not rt.bindings[successor] and not rt.bindings[old])
        """)

    def test_guard_successor_without_guard_is_not_attached(self):
        self.prepare()
        self.runlua("""
          old=helper(11); rt:Tick(); successor=make(44,true)
          function old:IsUnitState(s) return s=='Upgrading' end
          old:Event('start',successor); old:Event('built',successor)
          old.Dead=true; now=now+10; rt:Tick()
          assert(g.root==root and not rt.bindings[old] and not rt.bindings[successor])
          assert(not g.fault and table.getn(calls)==0)
        """)

    def test_cancelled_upgrade_keeps_root(self):
        self.prepare()
        self.runlua("""
          successor=make(44,true); successor.fraction=0.3
          root:Event('start',successor); root:Event('OnFailedToBuild')
          assert(g.root==root and not rt.bindings[root].upgradePending and not g.fault)
          unit=build(root,101); assert(table.getn(g.units)==1)
        """)

    def test_factory_result_without_native_upgrade_never_rebinds(self):
        self.prepare()
        self.runlua("""
          successor=make(44,true); root:Event('start',successor); root:Event('built',successor)
          now=now+10; rt:Tick()
          assert(g.root==root and rt.bindings[successor]==nil and (not g.pendingFactoryUpgrades or table.getn(g.pendingFactoryUpgrades)==0))
        """)

    def test_guard_removal_preserves_exact_known_members_without_orders(self):
        self.prepare()
        self.runlua('''
          a=helper(11); rt:Tick(); unit=build(a,101); other=build(root,102)
          unitQueue=unit.q; a.guard=nil; rt:Tick()
        ''')
        self.assertFalse(self.ev('g.fault or false'))
        self.assertEqual(self.ev('table.getn(g.factories)'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 2)
        self.assertEqual(self.ev('g.released'), 0)
        self.assertTrue(self.ev('unit.q==unitQueue'))
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_build_completion_after_guard_change_settles_and_allows_rebind(self):
        self.prepare()
        self.runlua('''
          a=helper(11); rt:Tick(); pending=make(113,false)
          a:Event('start',pending); assert(rt.bindings[a].pending==pending)
          a.guard=nil; pending.fraction=1; a:Event('built',pending)
          assert(not g.fault and rt.bindings[a].pending==nil)
          assert(rt.bindings[a].retired and table.getn(g.units)==1)
          assert(g.units[1].object==pending and table.getn(g.factories)==1)
          a.guard=root; rt:Tick()
          assert(rt.bindings[a] and not rt.bindings[a].retired)
          assert(table.getn(g.factories)==2 and table.getn(a.callbacks.built)==1)
        ''')
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

    def test_helper_rebind_waits_for_exact_inflight_build_callback(self):
        self.prepare()
        self.runlua('''
          helperFactory=helper(11); rt:Tick(); pending=make(112,false)
          helperFactory:Event('start',pending); helperFactory.guard=nil; rt:Tick()
          helperFactory.guard=root; rt:Tick()
          assert(rt.bindings[helperFactory].pending==pending)
          assert(table.getn(helperFactory.callbacks.built)==1)
          helperFactory:Event('built',pending)
          assert(table.getn(g.units)==1 and g.units[1].object==pending)
          rt:Tick(); assert(rt.bindings[helperFactory].pending==nil)
        ''')
        self.assertEqual(self.ev('table.getn(root.callbacks.start)'),1)
        self.assertEqual(self.ev('table.getn(cleared)'),0)

    def test_callback_race_after_guard_change_retires_before_collecting(self):
        self.prepare()
        self.runlua('a=helper(11); rt:Tick(); a.guard=nil; unit=build(a,101)')
        self.assertFalse(self.ev('g.fault or false'))
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertTrue(self.ev('rt.bindings[a].retired'))

    def test_rejoin_500_times_does_not_stack_callbacks_or_double_collect(self):
        self.prepare()
        self.runlua('''
          a=helper(11); rt:Tick()
          for i=1,500 do a.guard=nil; rt:Tick(); a.guard=root; rt:Tick() end
          unit=build(a,101)
        ''')
        self.assertEqual(self.ev('table.getn(a.callbacks.start)'), 1)
        self.assertEqual(self.ev('table.getn(a.callbacks.built)'), 1)
        self.assertEqual(self.ev('table.getn(a.callbacks.OnKilled)'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 1)
        self.assertFalse(self.ev('g.fault or false'))

    def test_callback_watch_can_move_to_a_different_registered_root(self):
        self.prepare()
        self.runlua('''
          a=helper(11); rt:Tick()
          root2=make(30,true); root2.rally={50,0,50}; rt:Configure(1,root2); g2=rt.current[1]
          rt:SavePlans(g2,{{items={{blueprint='tank',count=1}}}},true)
          function root2:GetGuards() return {a} end
          a.guard=root2
          for i=1,4 do rt:Tick() end
          unit=build(a,101)
        ''')
        self.assertEqual(self.ev('table.getn(g.factories)'), 1)
        self.assertEqual(self.ev('table.getn(g2.factories)'), 2)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)
        self.assertEqual(self.ev('table.getn(g2.units)'), 1)
        self.assertEqual(self.ev('table.getn(a.callbacks.start)'), 1)

    def test_preexisting_build_is_not_adopted_on_join(self):
        self.prepare()
        self.runlua('''
          a=helper(11); old=make(101,false); a:Event('start',old)
          rt:Tick(); a:Event('built',old)
        ''')
        self.assertEqual(self.ev('g.skipped'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_snapshot_processing_budget_and_cursor(self):
        self.prepare()
        self.runlua('for i=11,50 do helper(i) end; rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.factories)'), 17)
        self.assertEqual(self.ev('scans'), 1)
        self.assertEqual(self.ev('g.discoveryStatus'), 'scanning')
        self.runlua('rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.factories)'), 33)
        self.assertEqual(self.ev('scans'), 1)
        self.runlua('rt:Tick()')
        self.assertEqual(self.ev('table.getn(g.factories)'), 41)
        self.assertEqual(self.ev('g.discoveryStatus'), 'ready')
        self.assertTrue(self.ev('g.guardSnapshot==nil'))

    def test_global_budget_is_not_multiplied_by_group_count(self):
        self.prepare()
        self.runlua('''
          for id=30,35 do
            local f=make(id,true)
            function f:GetGuards() scans=scans+1; return {} end
            rt:Configure(1,f)
          end
          rt:Tick()
        ''')
        self.assertEqual(self.ev('scans'), 1)

    def test_repeated_snapshot_and_duplicate_guards_are_idempotent(self):
        self.prepare()
        self.runlua('a=helper(11); table.insert(guards,a); rt:Tick(); revision=g.revision; for i=1,500 do rt:Tick() end')
        self.assertEqual(self.ev('g.revision'), self.ev('revision'))
        self.assertEqual(self.ev('table.getn(g.factories)'), 2)
        self.assertEqual(self.ev('table.getn(a.callbacks.built)'), 1)

    def test_guard_snapshot_settles_before_recovery_without_member_loss(self):
        self.prepare()
        self.runlua('''
          g.production={enabled=true,issued={},active={},status='ready',nativeRepeat=false}
          a=helper(11); rt:Tick()
        ''')
        self.assertIsNone(self.ev('g.production.blocked'))
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_repeated_enable_disable_reuses_single_callback_watcher(self):
        self.runlua('''
          for i=1,200 do
            assert(rt:Action(1,'disable',{}).key=='m09')
            local message=rt:Configure(1,root)
            assert(message.key=='opened' or message.key=='m05')
          end
          activeGroup=rt.current[1]
          rt:SavePlans(activeGroup,{{items={{blueprint='tank',count=1}}}},true)
          assert(table.getn(root.callbacks.start)==1 and table.getn(root.callbacks.built)==1)
          tracked=build(root,777)
          assert(table.getn(activeGroup.units)==1 and activeGroup.units[1].object==tracked)
          assert(table.getn(root.callbacks.start)==1 and table.getn(root.callbacks.built)==1)
        ''')
        self.assertEqual(self.ev('table.getn(rt.groups)'), 201)

    def test_root_death_retires_member_references_but_keeps_unknown_lock(self):
        self.prepare()
        self.runlua('''
          unit=build(root,101); rt.productionLocks[root]={blocked='unknown_result',issued={tank=1},active={}}
          root.Dead=true; root:Event('OnKilled'); now=now+10; rt:Tick()
          assert(not g.enabled and table.getn(g.units)==0 and table.getn(g.factories)==0)
          assert(rt.productionLocks[root] and rt.productionLocks[root].issued.tank==1)
          assert(table.getn(cleared)==0 and table.getn(calls)==0)
        ''')

    def test_dead_auto_helper_does_not_fault_root(self):
        self.prepare()
        self.runlua("a=helper(11); rt:Tick(); a.Dead=true; a:Event('OnKilled'); rt:Tick()")
        self.assertFalse(self.ev('g.fault or false'))
        self.assertEqual(self.ev('table.getn(g.factories)'), 1)
        self.assertTrue(self.ev('rt.bindings[a]==nil'))

    def test_helper_death_preserves_exact_already_started_build_until_completion(self):
        self.prepare()
        self.runlua('''
          a=helper(11); rt:Tick(); pending=make(113,false); a:Event('start',pending)
          a.Dead=true; a:Event('OnKilled')
          assert(rt.bindings[a] and rt.bindings[a].pending==pending)
          pending.fraction=1; a:Event('built',pending)
          assert(table.getn(g.units)==1 and g.units[1].object==pending)
          assert(rt.bindings[a]==nil and not g.fault)
        ''')

    def test_reconfigure_main_reuses_watch_without_old_group_capture(self):
        self.prepare()
        self.runlua('''
          rt:Action(1,'disable',{})
          rt:Configure(1,root); current=rt.current[1]
          unit=build(root,101)
        ''')
        self.assertEqual(self.ev('table.getn(root.callbacks.start)'), 1)
        self.assertEqual(self.ev('table.getn(current.units)'), 1)
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_invalid_snapshot_blocks_new_production_and_reports_unavailable(self):
        self.prepare()
        self.runlua('''
          g.production={enabled=true,nativeRepeat=false,issued={},active={},status='ready'}
          function root:GetGuards() return nil end
          rt:Tick()
        ''')
        self.assertEqual(self.ev('g.discoveryStatus'), 'unavailable')
        self.assertEqual(self.ev('g.production.blocked'), 'guard_unknown')

    def test_scan_failure_is_not_rethrown_or_allowed_to_order(self):
        self.prepare()
        self.runlua('''
          g.production={enabled=true,nativeRepeat=false,issued={},active={},status='ready'}
          function root:GetGuards() error('native read failed') end
          rt:Tick()
        ''')
        self.assertFalse(self.ev('g.fault or false'))
        self.assertEqual(self.ev('g.production.blocked'), 'guard_unknown')

    def test_guard_checked_again_when_snapshot_entry_is_processed(self):
        self.prepare()
        self.runlua('''
          for i=11,30 do helper(i) end
          rt:Tick(); guards[20].guard=nil; rt:Tick()
        ''')
        self.assertEqual(self.ev('table.getn(g.factories)'), 20)
        self.assertTrue(self.ev('rt.bindings[guards[20]]==nil'))
