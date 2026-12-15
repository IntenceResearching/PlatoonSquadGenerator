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
          buttons['Составы']:OnClick(); buttons['Внести шаблон']:OnClick(); lists[5]:OnClick(0)
          buttons['Добавить сквад']:OnClick(); assert(table.getn(sent)==0)
          buttons['Назад']:OnClick(); buttons['unit_slot_1']:OnClick(); buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.plans[1].items[1].blueprint=='tank')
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
          buttons['Составы']:OnClick(); buttons['Внести шаблон']:OnClick()
          -- The final two lists are template browser and preview.
          lists[5]:OnClick(0)
          buttons['Добавить сквад']:OnClick()
          assert(table.getn(sent)==0)
          buttons['Сохранить сквады']:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='plans_save')
          assert(sent[1].Args.plans[1].items[1].count==1)
          local p=sent[1].Args.plans[2]; assert(table.getn(p.items)==2 and p.items[1].count==7 and p.items[2].count==2)
        ''')
