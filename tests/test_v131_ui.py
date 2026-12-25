"""v131: the panel. Maui is mocked; native layout still needs a game check."""
from pathlib import Path
from unittest.mock import patch
import unittest

import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
MOD131 = ROOT / 'experiments/rally-131/PlatoonSquadGenerator'


class Base(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua

    def setUp(self):
        with patch.object(integration, 'MOD', MOD131):
            integration.PlaytestUITests.setUp(self)


class AwaitingRowTests(Base):
    WAITS = '''
      function waiting(key,extra)
        local a={key=key,to='T3',helpers=0,units=7}; for k,v in pairs(extra or {}) do a[k]=v end
        Update({army=1,groups={{id=3,revision=7,rootLost=true,awaiting=a,rootEntityId=30,rootBlueprintId='factory',rootTier='T3',
            status='waiting',assistants=0,squads=1},{id=4,revision=2,rootEntityId=40,rootBlueprintId='factory',status='running',
            assistants=1,squads=1}},snapshot={id=1,state='running',plans={},items={},route={},catalogue={}}})
      end
    '''

    def test_both_buttons_are_only_in_a_waiting_row(self):
        self.runlua(self.WAITS + '''
          waiting('rebuild')
          assert(not row('group_assign_1').psgHidden and not row('group_remove_1').psgHidden)
          assert(row('group_assign_2').psgHidden and row('group_remove_2').psgHidden)
        ''')

    def test_remove_needs_two_separate_clicks(self):
        self.runlua(self.WAITS + '''
          waiting('rebuild'); local b=row('group_remove_1')
          b:OnClick(); overlay:OnFrame(0.1); b:OnClick(); assert(table.getn(sent)==0,'double click')
          overlay:OnFrame(1); b:OnClick()
          assert(table.getn(sent)==1 and sent[1].Args.action=='disable' and sent[1].Args.groupId==3
            and sent[1].Args.expectedRevision==7)
          b:OnClick(); overlay:OnFrame(5); b:OnClick(); assert(table.getn(sent)==1,'an old question expires')
        ''')

    def test_assign_names_the_group_of_the_row(self):
        self.runlua(self.WAITS + '''
          waiting('released'); row('group_assign_1'):OnClick()
          assert(sent[1].Args.action=='assign_root' and sent[1].Args.groupId==3 and sent[1].Args.expectedRevision==7)
        ''')

    def test_every_reason_has_its_text(self):
        self.runlua(self.WAITS + '''
          local seen={}
          for _,key in ipairs({'choosing','scd','level','rebuild','released','transferred','gone'}) do
            waiting(key,{from='T1',missing='t3'})
            local text=nil
            for _,c in ipairs(controls or {}) do local t=c.text; if type(t)=='string' and string.find(t,'в отряде: 7',1,true) then text=t end end
            assert(text and not string.find(text,'awaiting_',1,true),key..' '..tostring(text)); assert(not seen[text],'same text'); seen[text]=true
            if key=='scd' then assert(string.find(text,'T1 → T3',1,true),text) end
          end
        ''')

    def test_an_open_waiting_group_sends_no_route_samples(self):
        self.runlua(self.WAITS + '''
          Update({army=1,groups={},snapshot={id=3,revision=7,rootLost=true,awaiting={key='rebuild',to='T3',units=2},state='waiting',
            entityId=30,plans={{items={{blueprint='tank',count=2}}}},items={},route={},catalogue={}}})
          for i=1,5 do overlay:OnFrame(1) end
          for _,m in ipairs(sent) do assert(m.Args.action~='native_route_observe') end
        ''')


class ProductionTextTests(Base):
    def test_the_unit_the_factory_cannot_build_is_named(self):
        self.runlua('''
          __blueprints={t3={BlueprintId='t3',Description='Percival',CategoriesHash={MOBILE=true}}}
          function show(production) Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue={},route={},items={},plans={},
            factories=1,sent=0,production=production}}) end
          function line() for _,l in ipairs(lists) do for _,text in ipairs(l.rows or {}) do
            if string.find(text,'завод сейчас не строит',1,true) then return text end end end return nil end
          show({enabled=true,status='blueprint_unavailable',unavailable='t3'})
          assert(string.find(line() or 'none',': Percival',1,true),line() or 'none')
          show({enabled=true,status='ready'}); assert(not line())
        ''')


class TemplateListTests(Base):
    """A2: FAF templates of other factions, layers and levels are not offered."""

    OPEN = '''
      origImport=import; exported={}
      function import(path)
        if path=='/lua/ui/templates_factory.lua' then return {CreateBuildTemplate=function(d) table.insert(exported,d) end,
          GetTemplates=function() local t={
            {name='aeon',templateData={{id='aeon_tank',count=3}}},
            {name='mine',templateData={{id='tank',count=3}}},
            {name='t2',templateData={{id='tank',count=3},{id='t2tank',count=1}}},
            {name='broken'},
            {name='air',templateData={{id='plane',count=1}}},
            {name='second',templateData={{id='scout',count=2},{id='tank',count=1}}}}
            if noBroken then table.remove(t,4) end
            return t end} end
        if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
        return origImport(path)
      end
      __blueprints={}
      for _,id in ipairs({'tank','scout','t2tank','aeon_tank','plane'}) do
        __blueprints[id]={BlueprintId=id,CategoriesHash={MOBILE=true}}
      end
      function open(catalogue)
        Update({army=1,snapshot={id=1,entityId=10,revision=1,state='running',catalogue=catalogue,route={},items={},
          plans={{items={{blueprint='tank',count=4}},repeats=1,formation='GrowthFormation'},
            {items={{blueprint='t2tank',count=3}},repeats=1,formation='GrowthFormation'}}}})
        buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick()
      end
      function shown(text) for _,c in ipairs(controls) do if type(c.text)=='string' and string.find(c.text,text,1,true) then return true end end end
    '''

    def setUp(self):
        super().setUp()
        base = ROOT / 'mods/current/PlatoonSquadGenerator/lua/template_import.lua'
        self.lua.globals().templateModule = self.lua.execute(base.read_text())

    def test_only_what_the_main_factory_builds_is_listed(self):
        self.runlua(self.OPEN + '''
          open({'tank','scout'}); local rows=lists[5].rows
          assert(table.getn(rows)==3 and string.find(rows[1],'mine') and string.find(rows[2],'broken')
            and string.find(rows[3],'second'),table.concat(rows,'|'))
          assert(shown('Скрыто шаблонов: 3'))
        ''')

    def test_a_row_opens_its_own_template(self):
        self.runlua(self.OPEN + '''
          open({'tank','scout'}); lists[5]:OnClick(2); buttons['Добавить']:OnClick()
          buttons['Сохранить сквады']:OnClick(); local plan=sent[1].Args.plans[3]
          assert(plan.items[1].blueprint=='scout' and plan.items[2].blueprint=='tank')
        '''.replace("buttons['Добавить']", "buttons[localization.Text('template_confirm',nil,'ru')]"))

    def test_a_broken_template_names_its_own_reason(self):
        self.runlua(self.OPEN + '''
          open({'tank','scout'}); lists[5]:OnClick(1); assert(shown('Некорректный или пустой шаблон.'))
          buttons[localization.Text('template_confirm',nil,'ru')]:OnClick(); assert(table.getn(sent)==0)
        ''')

    def test_nothing_fits(self):
        self.runlua(self.OPEN + '''
          noBroken=true; open({'sub'}); assert(table.getn(lists[5].rows)==1 and shown('Скрыто шаблонов: 5'))
          assert(shown('Нет шаблонов, которые строит этот завод.') or string.find(lists[5].rows[1],'Нет шаблонов'))
          lists[5]:OnClick(0); buttons[localization.Text('template_confirm',nil,'ru')]:OnClick(); assert(table.getn(sent)==0)
        ''')

    def test_a_squad_the_factory_cannot_build_is_not_exported(self):
        self.runlua(self.OPEN + '''
          noBroken=true; open({'tank'}); lists[6]:OnClick(1); local b=buttons['Экспорт в шаблон FAF']
          b:OnClick(); overlay:OnFrame(.5); b:OnClick(); assert(table.getn(exported)==0)
          lists[6]:OnClick(0); overlay:OnFrame(.5); b:OnClick(); overlay:OnFrame(.5); b:OnClick(); assert(table.getn(exported)==1)
        ''')


if __name__ == '__main__':
    unittest.main()
