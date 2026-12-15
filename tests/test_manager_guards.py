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
        self.assertEqual(self.ev('table.getn(factoryCalls)'), 2)  # setup only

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

    def test_removal_releases_only_that_factory_buffer_without_orders(self):
        self.prepare()
        self.runlua('''
          a=helper(11); rt:Tick(); unit=build(a,101); other=build(root,102)
          unitQueue=unit.q; a.guard=nil; rt:Tick()
        ''')
        self.assertFalse(self.ev('g.fault or false'))
        self.assertEqual(self.ev('table.getn(g.factories)'), 1)
        self.assertEqual(self.ev('g.units[1].object.id'), 102)
        self.assertEqual(self.ev('g.released'), 1)
        self.assertTrue(self.ev('unit.q==unitQueue'))
        self.assertEqual(self.ev('table.getn(cleared)'), 0)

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

    def test_graph_change_blocks_production_without_any_command(self):
        self.prepare()
        self.runlua('''
          g.production={enabled=true,issued={},active={},status='ready'}
          a=helper(11); rt:Tick()
        ''')
        self.assertEqual(self.ev('g.production.blocked'), 'guard_changed')
        self.assertEqual(self.ev('table.getn(cleared)'), 0)
        self.assertEqual(self.ev('table.getn(calls)'), 0)

    def test_dead_auto_helper_does_not_fault_root(self):
        self.prepare()
        self.runlua("a=helper(11); rt:Tick(); a.Dead=true; a:Event('OnKilled'); rt:Tick()")
        self.assertFalse(self.ev('g.fault or false'))
        self.assertEqual(self.ev('table.getn(g.factories)'), 1)
        self.assertTrue(self.ev('rt.bindings[a]==nil'))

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
