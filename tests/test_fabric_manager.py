"""Fabric Manager controls tested in mocked Maui; not native rendering proof."""
import unittest
import test_playtest_integration as fixture


class FabricManagerTests(unittest.TestCase):
    setUp=fixture.PlaytestUITests.setUp
    runlua=fixture.PlaytestUITests.runlua
    ev=fixture.PlaytestUITests.ev

    def prepare(self,count=8):
        self.runlua('''
          __blueprints={factory={BlueprintId='factory',Description='Factory name',Display={IconName='override'}},
            expfactory={BlueprintId='expfactory',Description='Experimental name'}}
          factories={}
          for i=1,%d do factories[i]={entityId=10+i,blueprintId=i==2 and 'expfactory' or 'factory',
            tier=i==2 and 'EXP' or 'T2',kind=i==2 and 'air' or 'land',role=i==1 and 'root' or 'assistant',connected=i~=3} end
          snapshot={id=1,revision=4,state='running',plans={
            {items={{blueprint='tank',count=3}},repeats=2,formation='AttackFormation'},
            {items={{blueprint='scout',count=1}},repeats=4,formation='GrowthFormation'}},
            planIndex=1,sent=0,items={},catalogue={'tank','scout'},route={},factories=%d}
          Update({army=1,snapshot=snapshot,groups={{id=1,rootEntityId=11,rootBlueprintId='factory',status='running',assistants=%d,squads=2,factories=factories}}})
          buttons['Сбор']:OnClick()
        ''' % (count,count,max(0,count-1)))

    def test_separate_factory_icon_cells_and_saved_squad_rows(self):
        self.prepare()
        self.runlua('''
          assert(not row('factory_slot_1').hidden and not lists[3].hidden)
          assert(string.find(lists[3].rows[1],'3',1,true) and string.find(lists[3].rows[1],'2',1,true))
          local icon=false; local experimental=false; local disconnected=false
          for _,c in ipairs(controls) do
            if c.parent==row('factory_slot_1') and c.texture=='/icons/units/override_icon.dds' then icon=c end
            if c.text and string.find(c.text,'expfactory',1,true) then experimental=c end
            if c.text and string.find(c.text,'!',1,true) then disconnected=c end
          end
          assert(icon and icon.noHit and experimental and disconnected)
          assert(buttons['Редактор сквадов'].Top()>lists[3].Bottom())
        ''')

    def test_factory_click_only_selects_owned_live_unit(self):
        self.prepare()
        self.runlua('''
          function GetUnitById(id) return {GetEntityId=function() return id end,IsDead=function() return false end,GetArmy=function() return 1 end} end
          function SelectUnits(units) picked=units[1]:GetEntityId() end
          click(row('factory_slot_2'))
          assert(picked==12 and table.getn(sent)==0)
        ''')

    def test_dead_or_foreign_factory_is_not_selected(self):
        self.prepare()
        self.runlua('''
          function SelectUnits() error('must not select') end
          function GetUnitById(id) return {IsDead=function() return true end} end
          row('factory_slot_1'):OnClick()
          function GetUnitById(id) return {IsDead=function() return false end,GetArmy=function() return 2 end} end
          row('factory_slot_1'):OnClick()
          assert(table.getn(sent)==0)
        ''')

    def test_factory_paging_and_empty_slots_are_not_clickable(self):
        self.prepare()
        self.runlua('''
          buttons['Ф ›']:OnClick()
          assert(not row('factory_slot_1').hidden)
          assert(row('factory_slot_2').hidden and row('factory_slot_2').noHit)
          function GetUnitById(id) return {GetEntityId=function() return id end,IsDead=function() return false end,GetArmy=function() return 1 end} end
          function SelectUnits(units) picked=units[1]:GetEntityId() end
          click(row('factory_slot_1')); assert(picked==18)
          buttons['‹ Ф']:OnClick(); click(row('factory_slot_1')); assert(picked==11)
        ''')

    def test_saved_row_opens_exact_draft_without_sending(self):
        self.prepare()
        self.runlua('''
          lists[3]:OnClick(1)
          assert(lists[3].hidden and lists[1].hidden and not row('plan_card_1').hidden)
          buttons['Повтор +']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.plans[2].repeats==5 and sent[1].Args.plans[1].repeats==2)
        ''')

    def test_saved_rows_are_not_dirty_draft_and_cannot_replace_it(self):
        self.prepare()
        self.runlua('''
          buttons['Редактор сквадов']:OnClick(); buttons['unit_slot_1']:OnClick()
          buttons['Сбор']:OnClick(); lists[3]:OnClick(1)
          assert(not lists[3].hidden and string.find(lists[3].rows[1],'3',1,true))
          buttons['Редактор сквадов']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.plans[1].items[1].count==4)
        ''')

    def test_clear_at_bottom_preserves_draft_until_confirmation(self):
        self.prepare()
        self.runlua('''
          assert(not buttons['Очистить все сквады'].hidden)
          click(buttons['Очистить все сквады']); assert(table.getn(sent)==0)
          overlay:OnFrame(0.5); click(buttons['Очистить все сквады'])
          assert(sent[1].Args.action=='squads_clear' and sent[1].Args.groupId==1 and sent[1].Args.expectedRevision==4)
        ''')

    def test_500_changed_snapshots_do_not_allocate_new_controls(self):
        self.prepare()
        self.runlua('''
          before=table.getn(controls)
          for i=1,500 do
            snapshot.items={{blueprint='unit' .. i,required=i}}
            snapshot.plans[1].items[1].count=i
            Update({army=1,snapshot=snapshot})
          end
          assert(table.getn(controls)==before)
          buttons['Группы']:OnClick()
          for _,c in ipairs(controls) do if c.parent==row('factory_slot_1') then assert(c.hidden) end end
          assert(lists[3].hidden and lists[3].bar.hidden)
        ''')

    def test_compact_manager_and_editor_at_multiple_scales(self):
        for scale in (0.8,1,1.3):
            with self.subTest(scale=scale):
                self.fixture_width=480; self.fixture_scale=scale; self.setUp(); self.prepare()
                self.runlua('''
                  assert(row('factory_slot_3') and not row('factory_slot_4'))
                  assert(lists[3].Top()>row('factory_slot_2').Bottom())
                  assert(buttons['Редактор сквадов'].Top()>lists[3].Bottom())
                  assert(buttons['Очистить все сквады'].Right()<=overlay.Right())
                  assert(buttons['Редактор сквадов'].Right()<=buttons['Очистить все сквады'].Left())
                  buttons['Редактор сквадов']:OnClick()
                  assert(lists[1].hidden and not row('plan_card_1').hidden and overlay.Width()<=480)
                ''')

    def test_late_focus_snapshot_cannot_erase_dirty_group(self):
        self.prepare()
        self.runlua('''
          buttons['Редактор сквадов']:OnClick(); buttons['unit_slot_1']:OnClick()
          Update({army=1,snapshot={id=2,revision=20,state='running',plans={},items={},route={},catalogue={}}})
          buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.groupId==1 and sent[1].Args.expectedRevision==4 and sent[1].Args.plans[1].items[1].count==4)
        ''')

    def test_editor_save_carries_draft_revision_and_request_id(self):
        # The route tab's own save button is gone with the route editor, but the
        # guarantee it protected still must hold: a plan saved from the editor
        # carries the revision it was edited against plus a request id.
        self.prepare()
        self.runlua('''
          buttons['Редактор сквадов']:OnClick(); buttons['unit_slot_1']:OnClick()
          buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.groupId==1 and sent[1].Args.expectedRevision==4 and sent[1].Args.requestId)
        ''')

    def test_summary_shows_every_line_including_missing_types(self):
        # The overview built up to six lines but rendered only the first three,
        # and the missing-type lines - the only ones that explain a shortage -
        # were appended LAST, so they were always the ones cut off. The summary
        # is now a list (created last, so lists[4]).
        self.prepare()
        self.runlua("""
          Update({army=1,snapshot={id=1,state='running',plans={},items={},catalogue={},
            total=10, arrived=2, planIndex=1,
            missing={{blueprint='tank',count=7},{blueprint='scout',count=1}},
            production={status='waiting_dispatch_route'}, route={}}})
        """)
        count = self.ev('table.getn(lists[4].rows)')
        self.assertGreater(count, 3, 'summary must not be truncated to three lines')
        joined = ' | '.join(str(self.ev('lists[4].rows[%d]' % i)) for i in range(1, count + 1))
        self.assertIn('tank', joined, 'the missing blueprint must be named')
        self.assertIn('7', joined, 'the missing count must be visible')

    def test_factory_tooltip_uses_current_page_and_native_delay(self):
        self.prepare()
        self.runlua('''
          row('factory_slot_2'):HandleEvent({Type='MouseEnter'})
          assert(tooltip.delay==1.2 and string.find(tooltip.data.text,'expfactory',1,true))
          buttons['Ф ›']:OnClick()
          row('factory_slot_1'):HandleEvent({Type='MouseEnter'})
          assert(string.find(tooltip.data.text,'#18',1,true))
        ''')

    def test_shrinking_factory_list_clamps_page_and_hides_stale_slots(self):
        self.prepare()
        self.runlua('''
          buttons['Ф ›']:OnClick()
          Update({army=1,snapshot=snapshot,groups={{id=1,rootEntityId=11,rootBlueprintId='factory',status='running',assistants=0,squads=2,factories={factories[1]}}}})
          assert(row('factory_slot_2').hidden and row('factory_slot_2').noHit)
          function GetUnitById(id) return {GetEntityId=function() return id end,IsDead=function() return false end,GetArmy=function() return 1 end} end
          function SelectUnits(units) picked=units[1]:GetEntityId() end
          click(row('factory_slot_1')); assert(picked==11)
        ''')

    def test_manager_labels_and_tooltips_have_english_translations(self):
        self.runlua('''
          for _,key in ipairs({'saved_squads','saved_squad_row','open_editor','factory_disconnected','factories_previous','factories_next','tip_open_editor','tip_saved_squads','tip_factory_list','no_factories'}) do
            local en=localization.Text(key,nil,'en'); local ru=localization.Text(key,nil,'ru')
            assert(en~=key and ru~=key and en~=ru)
          end
        ''')


class AddressedSnapshotTests(unittest.TestCase):
    import test_playtest_runtime as runtime_fixture
    setUp=runtime_fixture.PlaytestRuntimeTests.setUp
    runlua=runtime_fixture.PlaytestRuntimeTests.runlua

    def test_save_ack_uses_addressed_group_not_new_native_focus(self):
        from pathlib import Path
        self.lua.execute((Path(__file__).resolve().parents[1]/'mods/current/PlatoonSquadGenerator/lua/service.lua').read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root}); first=Sync.SquadAssemblyPlaytest.armies[1].snapshot
          other=make(30,true); Request(Runtime,1,'configure',{other}); second=Sync.SquadAssemblyPlaytest.armies[1].snapshot
          Request(Runtime,1,'plans_save',{},nil,{groupId=first.id,expectedRevision=first.revision,requestId=91,
            plans={{items={{blueprint='tank',count=3}},repeats=2}}})
          assert(Sync.SquadAssemblyPlaytest.armies[1].requestId==91 and Sync.SquadAssemblyPlaytest.armies[1].snapshot.id==first.id)
          assert(Sync.SquadAssemblyPlaytest.armies[1].message.key=='plans_saved')
          Request(Runtime,1,'focus',{other})
          assert(Sync.SquadAssemblyPlaytest.armies[1].snapshot.id==second.id)
        ''')

    def test_addressed_snapshot_does_not_expose_foreign_or_missing_groups(self):
        self.runlua('''
          other=make(30,true,2); rt:Configure(2,other); foreign=rt.current[2]
          assert(rt:Snapshot(1,foreign.id).state=='none')
          assert(rt:Snapshot(1,999).state=='none')
          assert(rt:Snapshot(1,g.id).id==g.id and rt.current[1]==g)
        ''')
