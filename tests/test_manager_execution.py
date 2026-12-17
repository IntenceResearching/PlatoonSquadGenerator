"""Manager execution contract; native routing/production are NOT proved here."""
import unittest
import test_playtest_runtime as fixture


class ManagerExecutionTests(unittest.TestCase):
    setUp = fixture.PlaytestRuntimeTests.setUp
    runlua = fixture.PlaytestRuntimeTests.runlua
    ev = fixture.PlaytestRuntimeTests.ev

    def prepare(self):
        self.runlua('''
          setup()
          rt:SavePlans(g,{
            {items={{blueprint='tank',count=1}},repeats=2},
            {items={{blueprint='scout',count=1}},repeats=3}},true)
          function addressed(name,extra)
            extra=extra or {}; extra.groupId=g.id; extra.expectedRevision=g.revision
            return rt:Action(1,name,{},nil,extra)
          end
          function dispatch(bp,id)
            local u=build(root,id,bp); now=now+200; arrive(u); rt:Tick()
            return u
          end
        ''')

    def test_disabled_cycle_finishes_entire_list_not_current_ticket(self):
        self.prepare()
        self.runlua('''
          a=dispatch('tank',101)
          addressed('cycle_list',{value=false})
          b=dispatch('tank',102)
          assert(g.planIndex==2 and not g.completed)
          c=dispatch('scout',103); d=dispatch('scout',104); e=dispatch('scout',105)
          for i=1,100 do rt:Tick() end
        ''')
        self.assertEqual(self.ev('g.sent'), 5)
        self.assertTrue(self.ev('g.completed and g.paused'))
        self.assertEqual(self.ev('rt:Snapshot(1).state'), 'completed')
        self.assertEqual(self.ev('table.getn(g.plans)'), 2)
        self.runlua("f=build(root,106,'tank'); rt:Tick()")
        self.assertEqual(self.ev('table.getn(g.units)'), 0)

    def test_default_cycle_repeats_and_disabling_is_not_native_repeat(self):
        self.prepare()
        self.runlua("root.repeatQueue=true; for i=1,2 do dispatch('tank',100+i) end; for i=1,3 do dispatch('scout',110+i) end")
        self.assertTrue(self.ev('g.cycleList'))
        self.assertEqual(self.ev('g.planIndex'), 1)
        self.assertFalse(self.ev('g.completed'))
        self.assertTrue(self.ev('root.repeatQueue'))

    def test_restart_explicit_and_enabling_cycle_does_not_restart(self):
        self.prepare()
        self.runlua("addressed('cycle_list',{value=false}); for i=1,5 do rt:Advance(g) end; addressed('cycle_list',{value=true})")
        self.assertTrue(self.ev('g.completed'))
        self.runlua("addressed('sequence_restart')")
        self.assertFalse(self.ev('g.completed or g.paused'))
        self.assertEqual(self.ev('g.planIndex'), 1)
        self.assertEqual(self.ev('g.planRepeat'), 1)

    def test_stale_and_foreign_group_rejected_without_changing_focus(self):
        self.prepare()
        self.runlua('''
          old=g.revision; addressed('cycle_list',{value=false})
          result=rt:Action(1,'cycle_list',{},nil,{groupId=g.id,expectedRevision=old,value=true})
          other=make(30,true,2); rt:Configure(2,other)
          foreign=rt.current[2]
          bad=rt:Action(1,'group_open',{},nil,{groupId=foreign.id})
        ''')
        self.assertEqual(self.ev('result.key'), 'revision_conflict')
        self.assertEqual(self.ev('bad.key'), 'group_unavailable')
        self.assertFalse(self.ev('g.cycleList'))
        self.assertTrue(self.ev('rt.current[1]==g'))

    def test_addressed_operation_does_not_use_other_current_group(self):
        self.prepare()
        self.runlua('''
          other=make(30,true); rt:Configure(1,other); second=rt.current[1]
          result=addressed('cycle_list',{value=false})
        ''')
        self.assertFalse(self.ev('g.cycleList'))
        self.assertTrue(self.ev('second.cycleList and rt.current[1]==second'))

    def test_clear_retires_tracking_without_orders_or_factory_changes(self):
        self.prepare()
        self.runlua('''
          a=build(root,101); savedQueue=root.q; savedRally=root.rally
          savedUnitQueue=a.q; root.repeatQueue=true
          assistant=make(12,true); assistant.guard=root; rt:Install(g,assistant)
          pending=make(202,false); root:Event('start',pending)
          result=addressed('squads_clear')
          root:Event('built',pending)
        ''')
        self.assertEqual(self.ev('result.key'), 'squads_cleared')
        for value in ['table.getn(g.plans)', 'table.getn(g.route)', 'table.getn(g.units)',
                      'table.getn(calls)', 'table.getn(cleared)']:
            self.assertEqual(self.ev(value), 0, value)
        self.assertTrue(self.ev('g.enabled and root.q==savedQueue and root.rally==savedRally and root.repeatQueue'))
        self.assertTrue(self.ev('assistant.guard==root and a.q==savedUnitQueue'))
        self.assertEqual(self.ev('table.getn(g.factories)'), 2)

    def test_clear_does_not_change_dispatched_unit_orders(self):
        # 'squads_clear' retires tracking only: it must not issue new commands
        # and must not rewrite the orders of units already sent.
        self.prepare()
        self.runlua('''
          a=dispatch('tank',101); b=dispatch('tank',102)
          oldCalls=table.getn(calls); oldQa=a.q; oldQb=b.q
          addressed('squads_clear')
          assert(table.getn(calls)==oldCalls)
          assert(a.q==oldQa and b.q==oldQb)
          assert(table.getn(g.units)==0)
        ''')
        self.assertEqual(self.ev('g.sent'), 2)

    def test_registry_is_serializable_filtered_and_copy_isolated(self):
        self.prepare()
        self.runlua('''
          assistant=make(12,true); assistant.guard=root; rt:Install(g,assistant)
          other=make(30,true,2); rt:Configure(2,other)
          groups=rt:Groups(1); groups[1].factories[1].entityId=999
        ''')
        self.assertEqual(self.ev('table.getn(groups)'), 1)
        self.assertEqual(self.ev('groups[1].assistants'), 1)
        self.assertEqual(self.ev('rt:Groups(1)[1].factories[1].entityId'), 10)

    def test_invalid_flags_and_missing_revision_do_not_mutate(self):
        self.prepare()
        self.runlua("result=addressed('cycle_list',{value='false'}); result2=rt:Action(1,'squads_clear',{},nil,{groupId=g.id})")
        self.assertEqual(self.ev('result.key'), 'invalid_plan')
        self.assertEqual(self.ev('result2.key'), 'revision_conflict')
        self.assertTrue(self.ev('g.cycleList'))
        self.assertEqual(self.ev('table.getn(g.plans)'), 2)


class ManagerUITests(unittest.TestCase):
    import test_playtest_integration as integration
    setUp = integration.PlaytestUITests.setUp
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def test_group_click_selects_factory_and_waits_for_matching_ack(self):
        self.runlua('''
          function GetUnitById(id)
            return {IsDead=function() return false end,GetArmy=function() return 1 end,GetEntityId=function() return id end}
          end
          function SelectUnits(units) selectedFactory=units[1]:GetEntityId() end
          Update({army=1,groups={{id=3,rootEntityId=30,rootBlueprintId='factory',status='running',assistants=2,squads=4}},
            snapshot={id=1,state='running',plans={},items={},route={},catalogue={}}})
          row('group_slot_1'):OnClick()
          assert(selectedFactory==30 and sent[1].Args.action=='group_open' and sent[1].Args.groupId==3)
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1)
          Update({army=1,message={key='opened',args={3}},snapshot={id=3,revision=2,state='running',plans={},items={},route={},catalogue={}}})
          assert(row('group_slot_1').hidden)
        ''')

    def test_dead_factory_does_not_replace_selection_or_send(self):
        self.runlua('''
          function GetUnitById(id) return nil end
          function SelectUnits(units) error('must not select') end
          Update({army=1,groups={{id=3,rootEntityId=30,status='running',assistants=0,squads=0}}})
          row('group_slot_1'):OnClick()
          assert(table.getn(sent)==0)
        ''')

    def test_clear_requires_confirmation_and_sends_group_revision(self):
        self.runlua('''
          Update({army=1,snapshot={id=3,revision=7,state='running',plans={},items={},route={},catalogue={}}})
          buttons['Очистить все сквады']:OnClick(); assert(table.getn(sent)==0)
          overlay:OnFrame(0.5); buttons['Очистить все сквады']:OnClick()
          assert(sent[1].Args.action=='squads_clear' and sent[1].Args.groupId==3 and sent[1].Args.expectedRevision==7)
        ''')

    def test_cycle_toggle_sends_false_not_implicit_default(self):
        self.runlua('''
          selected={selectionFactory(30)}
          Update({army=1,groups={{id=3,rootEntityId=30,status='running',factories={}}},snapshot={id=3,entityId=30,revision=7,cycleList=true,state='running',plans={},items={},route={},catalogue={}}})
          buttons['Повтор списка']:OnClick()
          assert(sent[1].Args.action=='cycle_list' and sent[1].Args.value==false)
        ''')

    def test_production_button_reads_native_repeat_and_addresses_group(self):
        self.runlua('''
          function GetUnitById(id)
            return {GetEntityId=function() return id end,IsDead=function() return false end,GetArmy=function() return 1 end,IsRepeatQueue=function() return false end}
          end
          selected={selectionFactory(30)}
          Update({army=1,groups={{id=3,rootEntityId=30,status='running',factories={}}},snapshot={id=3,entityId=30,revision=7,state='running',plans={},items={},route={},catalogue={},production={enabled=false,status='off'}}})
          buttons['Автопроизводство']:OnClick()
          assert(sent[1].Args.action=='production_enable' and sent[1].Args.nativeRepeat==false and sent[1].Args.groupId==3)
        ''')

    def test_production_disable_does_not_need_unit_snapshot(self):
        self.runlua('''
          selected={selectionFactory(30)}
          Update({army=1,groups={{id=3,rootEntityId=30,status='running',factories={}}},snapshot={id=3,entityId=30,revision=7,state='running',plans={},items={},route={},catalogue={},production={enabled=true,status='waiting_native'}}})
          buttons['Автопроизводство']:OnClick()
          assert(sent[1].Args.action=='production_disable' and sent[1].Args.groupId==3)
        ''')

    def test_passive_route_observation_never_issues_orders(self):
        # The manual "Route snapshot" button is gone from the player UI, but the
        # read path it exercised still runs automatically once per second:
        # reading the native queue must never send a command or change state.
        self.runlua("""
          function GetUnitById(id)
            return {IsDead=function() return false end,GetArmy=function() return 1 end,
              GetCommandQueue=function() return {{commandType=16,ID=7,x=10,z=20}} end}
          end
          Update({army=1,snapshot={id=3,entityId=30,state='running',plans={},items={},route={},catalogue={},
            tick=5,revision=9,nativeRoute={status='waiting'}}})
          overlay:OnFrame(1.1)
          assert(table.getn(sent)==0)
        """)
