"""Regression checks for the user's v19 screenshots, in mocked Maui."""
import unittest
import test_playtest_integration as fixture
import test_fabric_manager as fabric


class CompactRowTests(unittest.TestCase):
    setUp=fixture.PlaytestUITests.setUp
    runlua=fixture.PlaytestUITests.runlua
    ev=fixture.PlaytestUITests.ev

    def prepare(self,count=13):
        self.runlua('''
          groups={}
          for i=1,%d do groups[i]={id=i,rootEntityId=100+i,rootBlueprintId='urb0101',rootTier='T1',status='running',assistants=4,squads=1} end
          snapshot={id=1,revision=4,state='running',plans={},items={},catalogue={},route={}}
          Update({army=1,groups=groups,snapshot=snapshot})
        ''' % count)

    def test_group_icons_id_and_counts_are_split_into_visible_lines(self):
        self.prepare(1)
        self.runlua('''
          local r=row('group_slot_1'); local texts=0; local icon=false
          assert(r and r.Height()<=35 and not r.hidden and not r.label)
          for _,c in ipairs(controls) do if c.parent==r then
            assert(c.noHit)
            if c.texture=='/icons/units/urb0101_icon.dds' then icon=c end
            if c.text then
              texts=texts+1; assert(c.Depth()>r.Depth() and c.color=='ffd6e4ea')
              if string.find(c.text,'urb0101',1,true) then assert(string.find(c.text,'#101',1,true) and not string.find(c.text,'Фабрик',1,true)) end
              assert(c.Width()<=r.Width()-26)
            end
          end end
          assert(texts==2 and icon and icon.Depth()>r.Depth())
        ''')

    def test_group_click_is_native_selection_and_addressed_open(self):
        self.prepare(1)
        self.runlua('''
          function GetUnitById(id) return {IsDead=function() return false end,GetArmy=function() return 1 end,GetEntityId=function() return id end} end
          function SelectUnits(units) picked=units[1]:GetEntityId() end
          click(row('group_slot_1'))
          assert(picked==101 and sent[1].Args.action=='group_open' and sent[1].Args.groupId==1)
        ''')

    def test_group_page_and_wheel_rebind_pool_and_hide_empty_rows(self):
        self.prepare()
        self.runlua('''
          before=table.getn(controls)
          buttons['Г ›']:OnClick(); buttons['Г ›']:OnClick()
          assert(not row('group_slot_1').hidden and row('group_slot_2').hidden and row('group_slot_2').noHit)
          row('group_slot_1'):HandleEvent({Type='MouseEnter'})
          assert(string.find(tooltip.data.text,'#13',1,true))
          row('group_slot_1'):HandleEvent({Type='WheelRotation',WheelRotation=1})
          row('group_slot_1'):HandleEvent({Type='MouseEnter'})
          assert(string.find(tooltip.data.text,'#12',1,true) and table.getn(controls)==before)
        ''')

    def test_dirty_group_click_keeps_draft_and_sends_no_open(self):
        self.prepare(1)
        self.runlua('''
          snapshot.catalogue={'tank'}; Update({army=1,snapshot=snapshot})
          buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick(); buttons['unit_slot_1']:OnClick()
          buttons['Группы']:OnClick(); click(row('group_slot_1')); assert(table.getn(sent)==0)
        ''')

    def test_many_syncs_do_not_allocate_rows_or_leak_hidden_controls(self):
        self.prepare()
        self.runlua('''
          before=table.getn(controls)
          for i=1,300 do groups[1].assistants=i; Update({army=1,groups=groups,snapshot=snapshot}) end
          assert(table.getn(controls)==before)
          click(buttons['Squad Manager'])
          for _,c in ipairs(controls) do if c.parent==row('group_slot_1') then assert(c.hidden) end end
        ''')

    def test_factory_rows_are_short_flat_and_caption_depth_above_background(self):
        f=fabric.FabricManagerTests(); f.setUp(); f.prepare()
        f.runlua('''
          local r=row('factory_slot_1'); local title=false
          assert(not r.label and r.Height()<=24)
          for _,c in ipairs(controls) do if c.parent==r and c.text then title=c end end
          assert(title and title.Depth()>r.Depth() and string.find(title.text,'#11',1,true))
          assert(string.find(title.text,'factory',1,true) and string.find(title.text,'T2',1,true))
          assert(row('factory_slot_2').Top()-r.Top()<=24)
        ''')

    def test_standard_ru_group_strings_fit_mock_width_at_three_scales(self):
        for scale in (0.8,1,1.3):
            with self.subTest(scale=scale):
                self.fixture_scale=scale; self.setUp(); self.prepare(1)
                self.runlua('''
                  local r=row('group_slot_1')
                  for _,c in ipairs(controls) do if c.parent==r and c.text then
                    assert(c:GetStringAdvance(c.text)<=c.Width())
                  end end
                ''')

    def test_save_reply_in_passive_envelope_preserves_newer_edits(self):
        self.prepare(1)
        self.runlua('''
          snapshot.catalogue={'tank'}; Update({army=1,snapshot=snapshot})
          buttons['Составы']:OnClick(); buttons['+ Сквад']:OnClick(); buttons['unit_slot_1']:OnClick()
          buttons['Сохранить сквады']:OnClick(); request=sent[1].Args.requestId
          buttons['unit_slot_1']:OnClick()
          local saved={id=1,revision=5,state='running',plans={{items={{blueprint='tank',count=1}},repeats=1,formation='GrowthFormation'}},items={},catalogue={'tank'},route={}}
          Update({army=1,snapshot=saved,replies={{army=1,snapshot=saved,message={key='plans_saved'},requestId=request}}})
          buttons['Сохранить сквады']:OnClick()
          assert(sent[2].Args.expectedRevision==5 and sent[2].Args.plans[1].items[1].count==2)
        ''')


class DurableSaveReplyTests(unittest.TestCase):
    import test_playtest_runtime as runtime_fixture
    setUp=runtime_fixture.PlaytestRuntimeTests.setUp
    runlua=runtime_fixture.PlaytestRuntimeTests.runlua

    def test_passive_publish_cannot_erase_same_tick_save_ack(self):
        from pathlib import Path
        p=Path(__file__).resolve().parents[1]/'mods/current/PlatoonSquadGenerator/lua/service.lua'
        self.lua.execute(p.read_text())
        self.runlua('''
          Request(Runtime,1,'configure',{root}); snap=Sync.SquadAssemblyPlaytest.armies[1].snapshot
          Request(Runtime,1,'plans_save',{},nil,{groupId=snap.id,expectedRevision=snap.revision,requestId=7,plans={{items={{blueprint='tank',count=3}},repeats=1}}})
          Request(Runtime,1,'native_route_observe',{},nil,{groupId=snap.id,expectedRevision=0})
          assert(not Sync.SquadAssemblyPlaytest.armies[1].message)
          assert(Sync.SquadAssemblyPlaytest.armies[1].replies[1].requestId==7)
          assert(Sync.SquadAssemblyPlaytest.armies[1].replies[1].message.key=='plans_saved')
          now=10; Sync={}; Request(Runtime,1,'focus',{root})
          assert(table.getn(Sync.SquadAssemblyPlaytest.armies[1].replies)==1)
          assert(Sync.SquadAssemblyPlaytest.armies[1].replies[1].requestId==7)
        ''')
