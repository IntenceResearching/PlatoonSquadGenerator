"""Icon editor interactions and request correlation in mocked Maui, not FAF."""
from pathlib import Path
import importlib.util
import unittest
import test_playtest_integration as fixture

ROOT=Path(__file__).resolve().parents[1]


class IconEditorTests(unittest.TestCase):
    setUp=fixture.PlaytestUITests.setUp
    runlua=fixture.PlaytestUITests.runlua
    ev=fixture.PlaytestUITests.ev

    def prepare(self):
        self.runlua('''
          __blueprints={tank={BlueprintId='tank',CategoriesHash={TECH1=true}},
            bomber={BlueprintId='bomber',CategoriesHash={TECH2=true}},
            experimental={BlueprintId='experimental',CategoriesHash={EXPERIMENTAL=true}}}
          snapshot={id=1,revision=4,state='running',plans={},items={},catalogue={'tank','bomber','experimental'},route={}}
          Update({army=1,snapshot=snapshot}); buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick()
        ''')

    def test_left_add_right_subtract_and_count_on_icon(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick(); buttons['unit_slot_1']:OnClick()
          local button=buttons['unit_slot_1']; count=false
          for _,c in ipairs(labels) do if c.parent==button and c.text=='2' then count=c end end
          assert(count and count.noHit)
          button:HandleEvent({Type='ButtonPress',Modifiers={Right=true}})
          button:HandleEvent({Type='ButtonRelease',Modifiers={Right=true}})
          buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.plans[1].items[1].blueprint=='tank' and sent[1].Args.plans[1].items[1].count==1)
        ''')

    def test_unit_icon_uses_blueprint_id_not_display_icon_alias(self):
        self.runlua("""
          __blueprints={t3={BlueprintId='t3',CategoriesHash={TECH3=true},Display={IconName='t2'}}}
          Update({army=1,snapshot={id=1,revision=1,state='running',plans={},items={},catalogue={'t3'},route={}}})
          buttons['Составы']:OnClick(); buttons['T3']:OnClick()
          local found=false
          for _,c in ipairs(controls) do
            if c.parent==buttons['unit_slot_1'] and c.texture=='/icons/units/t3_icon.dds' then found=true end
          end
          assert(found)
        """)

    def test_tier_filter_changes_bound_slot_and_persists_other_counts(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick(); buttons['T2']:OnClick(); buttons['unit_slot_1']:OnClick()
          buttons['EXP']:OnClick(); buttons['unit_slot_1']:OnClick()
          buttons['Сохранить сквады']:OnClick()
          local items=sent[1].Args.plans[1].items
          assert(items[1].blueprint=='tank' and items[2].blueprint=='bomber' and items[3].blueprint=='experimental')
          assert(buttons['unit_slot_2'].hidden and buttons['unit_slot_2'].noHit)
        ''')

    def test_loading_saved_squad_populates_counts_and_repeats(self):
        self.runlua('''
          Update({army=1,snapshot={id=1,revision=4,state='running',plans={
            {items={{blueprint='tank',count=7}},repeats=3,formation='AttackFormation'},
            {items={{blueprint='tank',count=2}},repeats=1,formation='GrowthFormation'}},
            items={},catalogue={'tank'},route={}}})
          buttons['Составы']:OnClick(); lists[1]:OnClick(0)
          found=false
          for _,c in ipairs(labels) do if c.parent==buttons['unit_slot_1'] and c.text=='7' then found=true end end
          assert(found)
          buttons['Повтор +']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.plans[1].repeats==4 and sent[1].Args.plans[1].formation=='AttackFormation')
        ''')

    def test_action_icons_have_no_text_and_have_original_assets(self):
        self.prepare()
        self.runlua('''
          for _,name in ipairs({'Сохранить сквады','Удалить сквад'}) do
            assert(buttons[name].label.text=='' and buttons[name].label.hidden)
          end
          local found=0
          for _,c in ipairs(controls) do
            if c.texture and (string.find(c.texture,'save-disk.dds',1,true) or string.find(c.texture,'delete-skull.dds',1,true)) then found=found+1; assert(c.noHit) end
          end
          assert(found==2)
        ''')

    def test_paging_and_500_syncs_do_not_grow_control_pool(self):
        self.runlua('''
          local catalogue={}; for i=1,100 do catalogue[i]='unit' .. i end
          local data={army=1,snapshot={id=1,revision=4,state='running',plans={},items={},catalogue=catalogue,route={}}}
          Update(data); buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick()
          before=table.getn(controls)
          buttons['›']:OnClick(); buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.plans[1].items[1].blueprint=='unit19')
          for i=1,500 do Update(data) end
          assert(table.getn(controls)==before)
        ''')

    def test_late_save_ack_does_not_erase_newer_edits(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick(); request=sent[1].Args.requestId
          buttons['unit_slot_1']:OnClick()
          local saved={id=1,revision=5,state='running',plans={{items={{blueprint='tank',count=1}},repeats=1}},items={},catalogue={'tank'},route={}}
          Update({army=1,snapshot=saved,requestId=request,message={key='plans_saved'}})
          buttons['Сохранить сквады']:OnClick()
          assert(sent[2].Args.plans[1].items[1].count==2 and sent[2].Args.expectedRevision==5)
        ''')

    def test_duplicate_save_is_blocked_and_timeout_retains_draft(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1)
          overlay:OnFrame(5.1)
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==2 and sent[2].Args.plans[1].items[1].count==1)
        ''')

    def test_discard_requires_confirmation_and_never_sends_orders(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick(); buttons['Отменить правки']:OnClick()
          assert(table.getn(lists[1].rows)==1)
          overlay:OnFrame(0.5); buttons['Отменить правки']:OnClick(); assert(table.getn(lists[1].rows)==0)
          assert(table.getn(sent)==0)
        ''')

    def test_save_without_changes_does_not_restart_execution(self):
        self.runlua("buttons['Сохранить сквады']:OnClick(); assert(table.getn(sent)==0)")

    def test_assets_are_reproducible_argb_dds(self):
        import struct
        spec=importlib.util.spec_from_file_location('icons',ROOT/'tools/create_manager_icons.py')
        icons=importlib.util.module_from_spec(spec); spec.loader.exec_module(icons)
        for name in ['save-disk','delete-skull','repeat-minus','repeat-plus','cycle-list']:
            data=(icons.DEST/f'{name}.dds').read_bytes()
            self.assertEqual(data,icons.icon(name))
            self.assertEqual(data[:4],b'DDS ')
            self.assertEqual(struct.unpack_from('<II',data,12),(32,32))
            self.assertEqual(len(data),128+32*32*4)

    def test_service_echoes_save_request_id(self):
        import test_playtest_runtime
        runtime=test_playtest_runtime.PlaytestRuntimeTests(); runtime.setUp()
        runtime.lua.execute((ROOT/'mods/current/PlatoonSquadGenerator/lua/service.lua').read_text())
        runtime.runlua('''
          Request(Runtime,1,'configure',{root})
          Request(Runtime,1,'plans_save',{},nil,{requestId=71,plans={{items={{blueprint='tank',count=1}}}}})
          assert(Sync.SquadAssemblyPlaytest.armies[1].requestId==71)
          assert(Sync.SquadAssemblyPlaytest.armies[1].message.key=='plans_saved')
        ''')

    def test_late_ack_after_timeout_does_not_switch_back_to_old_group(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick(); old=sent[1].Args.requestId
          overlay:OnFrame(5.1)
          buttons['Отменить правки']:OnClick(); overlay:OnFrame(0.5); buttons['Отменить правки']:OnClick()
          Update({army=1,snapshot={id=2,revision=9,state='running',plans={},items={},catalogue={'bomber'},route={}}})
          buttons['+ Сквад']:OnClick(); buttons['unit_slot_1']:OnClick()
          Update({army=1,requestId=old,message={key='plans_saved'},snapshot={id=1,revision=5,state='running',plans={},items={},catalogue={'tank'},route={}}})
          buttons['Сохранить сквады']:OnClick()
          assert(sent[2].Args.groupId==2 and sent[2].Args.plans[1].items[1].blueprint=='bomber')
        ''')

    def test_dirty_editor_does_not_auto_follow_native_selection(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick()
          function GetSelectedUnits() return {{GetEntityId=function() return 999 end}} end
          overlay:OnFrame(1)
          assert(table.getn(sent)==0)
        ''')

    def test_revision_conflict_rebases_only_unchanged_plans(self):
        self.prepare()
        self.runlua('''
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick(); request=sent[1].Args.requestId
          Update({army=1,requestId=request,message={key='revision_conflict'},snapshot={id=1,revision=8,state='running',plans={},items={},catalogue={'tank'},route={}}})
          buttons['Сохранить сквады']:OnClick()
          assert(sent[2].Args.expectedRevision==8 and sent[2].Args.plans[1].items[1].count==1)
        ''')

    def test_revision_conflict_does_not_rebase_changed_plans(self):
        self.prepare()
        self.runlua("""
          buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick(); request=sent[1].Args.requestId
          Update({army=1,requestId=request,message={key='revision_conflict'},snapshot={id=1,revision=8,state='running',plans={{items={{blueprint='other',count=2}},repeats=1}},items={},catalogue={'tank'},route={}}})
          buttons['Сохранить сквады']:OnClick()
          assert(sent[2].Args.expectedRevision==4 and sent[2].Args.plans[1].items[1].count==1)
        """)

    def test_plan_cards_show_each_composition_and_badges(self):
        self.runlua("""
          Update({army=1,snapshot={id=1,revision=1,state='running',catalogue={'tank','scout'},route={},items={},plans={
            {items={{blueprint='tank',count=12}},repeats=1,formation='GrowthFormation'},
            {items={{blueprint='scout',count=3}},repeats=2,formation='GrowthFormation'}}}})
          buttons['Составы']:OnClick()
          local a,b=row('plan_card_1'),row('plan_card_2')
          assert(a and b and not a.hidden and not b.hidden)
          local foundTank,foundScout,found12,found3=false,false,false,false
          for _,c in ipairs(controls) do
            if c.texture=='/icons/units/tank_icon.dds' then foundTank=true end
            if c.texture=='/icons/units/scout_icon.dds' then foundScout=true end
            if c.text=='12' then found12=true end
            if c.text=='3' then found3=true end
          end
          assert(foundTank and foundScout and found12 and found3)
          click(b); buttons['Повтор +']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.plans[2].repeats==3)
        """)

    def test_reused_plan_slots_clear_old_icons_and_preserve_draft(self):
        self.runlua("""
          Update({army=1,snapshot={id=1,revision=1,state='running',catalogue={'tank','scout'},route={},items={},plans={
            {items={{blueprint='tank',count=20},{blueprint='scout',count=6}},repeats=1,formation='GrowthFormation'}}}})
          buttons['Составы']:OnClick()
          local card=row('plan_card_1'); oldIcon=false; oldCount=false
          for _,base in ipairs(controls) do if base.parent==card then
            for _,c in ipairs(controls) do if c.parent==base then
              if c.texture=='/icons/units/scout_icon.dds' then oldIcon=c end
              if c.text=='6' then oldCount=c end
            end end
          end end
          assert(oldIcon and oldCount)
          -- Remove the second type; its pooled controls retain no old data.
          buttons['unit_slot_2']:HandleEvent({Type='ButtonPress',Modifiers={Right=true}})
          buttons['unit_slot_2']:HandleEvent({Type='ButtonRelease',Modifiers={Right=true}})
          for i=1,5 do
            buttons['unit_slot_2']:HandleEvent({Type='ButtonPress',Modifiers={Right=true}})
            buttons['unit_slot_2']:HandleEvent({Type='ButtonRelease',Modifiers={Right=true}})
          end
          assert(oldIcon.color=='00000000' and oldCount.text=='' and oldIcon.hidden and oldCount.hidden)
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent[1].Args.plans[1].items)==1)
          assert(sent[1].Args.plans[1].items[1].blueprint=='tank' and sent[1].Args.plans[1].items[1].count==20)
        """)

    def test_repeated_production_click_sends_only_one_request_until_reply(self):
        self.runlua("""
          selected={selectionFactory(10)}
          Update({army=1,groups={{id=1,rootEntityId=10,status='running',factories={}}},snapshot={id=1,entityId=10,revision=1,state='running',plans={},items={},catalogue={},route={},production={enabled=true}}})
          buttons['Автопроизводство']:OnClick(); buttons['Автопроизводство']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='production_disable')
        """)

    def test_double_click_does_not_confirm_squad_deletion(self):
        self.prepare()
        self.runlua("""
          buttons['unit_slot_1']:OnClick()
          buttons['Удалить сквад']:OnClick(); buttons['Удалить сквад']:OnClick()
          assert(table.getn(sent)==0 and table.getn(lists[1].rows)==1)
          overlay:OnFrame(0.5); buttons['Удалить сквад']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='plans_delete')
        """)
