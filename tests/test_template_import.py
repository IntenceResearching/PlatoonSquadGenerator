"""FAF template normalization and editor flow; mocked UI, not a game test."""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime
import test_playtest_integration as fixture

MOD=Path(__file__).resolve().parents[1]/'mods/current/PlatoonSquadGenerator'

class TemplateNormalizationTests(unittest.TestCase):
    def setUp(self):
        self.lua=LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().I=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.lua.execute('''
          bps={a={CategoriesHash={MOBILE=true}},b={CategoriesHash={MOBILE=true}},
               f={CategoriesHash={MOBILE=true,FACTORY=true}}}; cat={'a','b','f'}
        ''')
    def test_aggregates_without_mutating_template(self):
        self.lua.execute('''
          t={templateData={{id='a',count=3},{id='b',count=2},{id='a',count=4}}}
          p,err=I.Normalize(t,cat,bps)
          assert(not err and table.getn(p.items)==2 and p.items[1].count==7 and p.items[2].count==2)
          assert(t.templateData[1].count==3)
        ''')
    def test_rejects_invalid_and_over_limit_atomically(self):
        self.lua.execute('''
          for _,t in ipairs({{templateData={{id='a',count=0}}},
              {templateData={{id='f',count=1}}},{templateData={{id='missing',count=1}}},
              {templateData={{id='a',count=513}}},{templateData={{id='a',count=0/0}}}}) do
            local p=I.Normalize(t,cat,bps); assert(p==nil)
          end
        ''')

class TemplateEditorTests(unittest.TestCase):
    setUp=fixture.PlaytestUITests.setUp
    runlua=fixture.PlaytestUITests.runlua
    def test_invalid_template_never_changes_draft_or_sends_orders(self):
        self.lua.globals().templateModule=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.runlua("""
          origImport=import
          function import(path)
            if path=='/lua/ui/templates_factory.lua' then return {GetTemplates=function() return {{name='bad',templateData={{id='unavailable',count=3}}}} end} end
            if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
            return origImport(path)
          end
          __blueprints={tank={BlueprintId='tank',CategoriesHash={MOBILE=true,TECH1=true}}}
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue={'tank'},route={},items={},plans={}}})
          buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick(); lists[5]:OnClick(0)
          buttons['Добавить сквад']:OnClick(); assert(table.getn(sent)==0)
          buttons['Назад']:OnClick(); buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.plans[1].items[1].blueprint=='tank')
        """)

    def test_export_preview_then_explicit_save_preserves_draft_and_orders(self):
        self.lua.globals().templateModule=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.runlua("""
          origImport=import; exported={}
          function import(path)
            if path=='/lua/ui/templates_factory.lua' then return {
              GetTemplates=function() return nil end,
              CreateBuildTemplate=function(data) table.insert(exported,data) end} end
            if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
            return origImport(path)
          end
          __blueprints={tank={BlueprintId='tank',CategoriesHash={MOBILE=true,TECH1=true}}}
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue={'tank'},route={},items={},
            plans={{items={{blueprint='tank',count=3}},repeats=4,formation='AttackFormation'}}}})
          buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick(); lists[6]:OnClick(0)
          buttons['Экспорт в шаблон FAF']:OnClick(); assert(table.getn(exported)==0 and table.getn(sent)==0)
          overlay:OnFrame(.5); buttons['Экспорт в шаблон FAF']:OnClick(); assert(table.getn(exported)==1 and table.getn(sent)==0)
          assert(exported[1][1].id=='tank' and exported[1][1].count==3 and exported[1][1].repeats==nil)
          buttons['Назад']:OnClick(); buttons['Повтор +']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(sent[1].Args.plans[1].repeats==5 and sent[1].Args.plans[1].formation=='AttackFormation')
        """)

    def test_export_after_group_revision_changes_does_not_save(self):
        self.lua.globals().templateModule=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.runlua("""
          origImport=import; count=0
          function import(path)
            if path=='/lua/ui/templates_factory.lua' then return {GetTemplates=function() return {} end,CreateBuildTemplate=function() count=count+1 end} end
            if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
            return origImport(path)
          end
          __blueprints={tank={BlueprintId='tank',CategoriesHash={MOBILE=true,TECH1=true}}}
          snap={id=1,entityId=10,revision=1,state='running',catalogue={'tank'},route={},items={},
            plans={{items={{blueprint='tank',count=3}},repeats=1,formation='GrowthFormation'}}}
          Update({army=1,snapshot=snap}); buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick(); lists[6]:OnClick(0)
          buttons['Экспорт в шаблон FAF']:OnClick(); snap.revision=2; Update({army=1,snapshot=snap}); overlay:OnFrame(.5)
          buttons['Экспорт в шаблон FAF']:OnClick(); assert(count==0 and table.getn(sent)==0)
        """)

    def test_explicit_selection_export_not_current_editor_squad_and_shows_icon(self):
        self.lua.globals().templateModule=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.runlua("""
          origImport=import; exported={}
          function import(path)
            if path=='/lua/ui/templates_factory.lua' then return {GetTemplates=function() return {} end,
              CreateBuildTemplate=function(data) table.insert(exported,data) end} end
            if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
            return origImport(path)
          end
          __blueprints={tank={BlueprintId='tank',CategoriesHash={MOBILE=true}},scout={BlueprintId='scout',CategoriesHash={MOBILE=true}}}
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue={'tank','scout'},route={},items={},
            plans={{items={{blueprint='tank',count=3}},repeats=1,formation='GrowthFormation'},
                   {items={{blueprint='scout',count=2}},repeats=1,formation='GrowthFormation'}}}})
          buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick()
          buttons['Экспорт в шаблон FAF']:OnClick(); assert(table.getn(exported)==0); overlay:OnFrame(.5)
          lists[6]:OnClick(1)
          local found=false; for _,c in ipairs(controls) do if c.texture and string.find(c.texture,'scout_icon.dds',1,true) then found=true end end
          assert(found and string.sub(lists[6].rows[2],1,1)=='>')
          buttons['Экспорт в шаблон FAF']:OnClick(); overlay:OnFrame(.5); buttons['Экспорт в шаблон FAF']:OnClick()
          assert(table.getn(exported)==1 and exported[1][1].id=='scout' and exported[1][1].count==2 and table.getn(sent)==0)
        """)

    def test_duplicate_export_blocked_even_when_order_and_rows_differ(self):
        self.lua.globals().templateModule=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.runlua("""
          origImport=import; exported={}
          function import(path)
            if path=='/lua/ui/templates_factory.lua' then return {GetTemplates=function() return {
              {name='already',templateData={{id='scout',count=2},{id='tank',count=1},{id='tank',count=2}}}} end,
              CreateBuildTemplate=function(data) table.insert(exported,data) end} end
            if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
            return origImport(path)
          end
          __blueprints={tank={BlueprintId='tank',CategoriesHash={MOBILE=true}},scout={BlueprintId='scout',CategoriesHash={MOBILE=true}}}
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue={'tank','scout'},route={},items={},
            plans={{items={{blueprint='tank',count=3},{blueprint='scout',count=2}},repeats=4,formation='GrowthFormation'}}}})
          buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick(); lists[6]:OnClick(0)
          buttons['Экспорт в шаблон FAF']:OnClick(); overlay:OnFrame(.5); buttons['Экспорт в шаблон FAF']:OnClick()
          assert(table.getn(exported)==0 and table.getn(sent)==0)
          local found=false; for _,c in ipairs(labels) do if string.find(c.text or '', 'уже есть',1,true) then found=true end end
          assert(found)
        """)

    def test_same_template_can_be_added_as_separate_squads(self):
        self.lua.globals().templateModule=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.runlua("""
          origImport=import
          function import(path)
            if path=='/lua/ui/templates_factory.lua' then return {GetTemplates=function() return {{name='A',templateData={{id='tank',count=3}}}} end} end
            if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
            return origImport(path)
          end
          __blueprints={tank={BlueprintId='tank',CategoriesHash={MOBILE=true}}}
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue={'tank'},route={},items={},plans={}}})
          buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick(); lists[5]:OnClick(0); buttons['Добавить сквад']:OnClick()
          buttons['Шаблоны FAF']:OnClick(); lists[5]:OnClick(0); buttons['Добавить сквад']:OnClick()
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1 and table.getn(sent[1].Args.plans)==2)
          assert(sent[1].Args.plans[1].items[1].count==3 and sent[1].Args.plans[2].items[1].count==3)
          assert(sent[1].Args.plans[1].repeats==1 and sent[1].Args.plans[2].repeats==1)
        """)

    def test_import_creates_one_draft_without_sending_factory_orders(self):
        self.lua.globals().templateModule=self.lua.execute((MOD/'lua/template_import.lua').read_text())
        self.runlua('''
          origImport=import
          function import(path)
            if path=='/lua/ui/templates_factory.lua' then return {GetTemplates=function() return {{name='A',templateData={{id='tank',count=3},{id='scout',count=2},{id='tank',count=4}}}} end} end
            if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
            return origImport(path)
          end
          __blueprints={tank={BlueprintId='tank',CategoriesHash={MOBILE=true,TECH1=true}},scout={BlueprintId='scout',CategoriesHash={MOBILE=true,TECH1=true}}}
          Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue={'tank','scout'},route={},items={},plans={{items={{blueprint='tank',count=1}},repeats=1,formation='GrowthFormation'}}}})
          buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick()
          -- The final two lists are template browser and preview.
          lists[5]:OnClick(0)
          buttons['Добавить сквад']:OnClick()
          assert(table.getn(sent)==0)
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='plans_save')
          assert(sent[1].Args.plans[1].items[1].count==1)
          local p=sent[1].Args.plans[2]; assert(table.getn(p.items)==2 and p.items[1].count==7 and p.items[2].count==2)
        ''')

class StartupPanelTests(unittest.TestCase):
    fixture_initial_hidden=True
    setUp=fixture.PlaytestUITests.setUp
    runlua=fixture.PlaytestUITests.runlua
    def test_panel_starts_hidden_button_stays_active_and_below_menu(self):
        self.runlua("""
          local button=buttons['Squad Manager']
          assert(overlay.hidden and not button.hidden and button.needsFrame)
          assert(button.Depth()<100 and overlay.Depth()<100)
          button:OnClick(); assert(not overlay.hidden)
          button:OnClick(); assert(overlay.hidden)
        """)
    def test_hidden_panel_still_follows_factory(self):
        self.runlua("""
          selected={selectionFactory(10)}; buttons['Squad Manager']:OnFrame(.4)
          assert(table.getn(sent)>0 and sent[1].Args.action=='focus')
        """)

class ButtonPositionResolutionTests(unittest.TestCase):
    fixture_initial_hidden=True
    setUp=fixture.PlaytestUITests.setUp
    runlua=fixture.PlaytestUITests.runlua
    def test_position_is_inside_frame_and_uses_ui_scale(self):
        self.runlua("""local c=buttons['Squad Manager']
          assert(c.Left()>=frame.Left() and c.Right()<=frame.Right())
          assert(c.Top()>=frame.Top() and c.Bottom()<=frame.Bottom())
          assert(frame.Right()-c.Right()==math.floor(120*__testScale))
          assert(c.Top()-frame.Top()==math.floor(286*__testScale))
        """)

class ButtonPosition4KTests(ButtonPositionResolutionTests):
    fixture_width=3840
    fixture_height=2160
    fixture_scale=1.5

class ButtonPositionSmallTests(ButtonPositionResolutionTests):
    fixture_width=1024
    fixture_height=768
    fixture_scale=0.75

class ButtonPositionUltrawideTests(ButtonPositionResolutionTests):
    fixture_width=2560
    fixture_height=1080
    fixture_scale=1
