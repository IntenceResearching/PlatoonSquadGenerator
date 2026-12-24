"""v135: the panel. Maui is mocked; native layout still needs a game check."""
import unittest
from pathlib import Path
from unittest.mock import patch

import test_playtest_integration as integration
import test_v131_ui as ui131

ROOT = Path(__file__).resolve().parents[1]
MOD135 = ROOT / 'experiments/rally-135/PlatoonSquadGenerator'


class Base(unittest.TestCase):
    runlua = integration.PlaytestUITests.runlua

    def setUp(self):
        with patch.object(integration, 'MOD', MOD135):
            integration.PlaytestUITests.setUp(self)
        base = ROOT / 'mods/current/PlatoonSquadGenerator/lua/template_import.lua'
        self.lua.globals().templateModule = self.lua.execute(base.read_text())
        self.runlua(ui131.TemplateListTests.OPEN + '''
          for id,tier in pairs({tank='TECH1',scout='TECH1',t2tank='TECH2',plane='TECH1',aeon_tank='TECH1'}) do
            __blueprints[id].CategoriesHash[tier]=true; __blueprints[id].Description='Name of '..id
          end
          function group(snapshot,rows)
            snapshot.id=1; snapshot.entityId=10; snapshot.revision=1; snapshot.state=snapshot.state or 'running'
            for _,key in ipairs({'catalogue','route','items','plans'}) do snapshot[key]=snapshot[key] or {} end
            Update({army=1,groups=rows or {},snapshot=snapshot})
          end
          function line(text) for _,l in ipairs(lists) do for _,row in ipairs(l.rows or {}) do
            if type(row)=='string' and string.find(row,text,1,true) then return row end end end end
        ''')


class YellowUnitTests(Base):
    def test_units_of_the_next_levels_are_yellow_and_can_be_ordered(self):
        self.runlua('''
          group({catalogue={'scout','tank'},future={'t2tank'},plans={{items={{blueprint='tank',count=4}},repeats=1,formation='GrowthFormation'}}})
          buttons['Составы']:OnClick()
          local function frame(i)
            for _,c in ipairs(controls) do if c.parent==buttons['unit_slot_'..i] and FRAMES[c.color or ''] then return FRAMES[c.color] end end
          end
          local function icon(i)
            for _,c in ipairs(controls) do if c.parent==buttons['unit_slot_'..i] and c.texture then return c.texture end end
          end
          FRAMES={ff273342='plain',ff469eae='chosen',ffb58a1e='yellow',ffffc83d='yellow chosen'}
          assert(icon(3)=='/icons/units/t2tank_icon.dds','after the available ones: '..tostring(icon(3)))
          assert(frame(1)=='plain' and frame(2)=='chosen' and frame(3)=='yellow',tostring(frame(3)))
          buttons['unit_slot_3']:OnClick({}); assert(frame(3)=='yellow chosen',tostring(frame(3)))
          buttons['Сохранить сквады']:OnClick(); local plan=sent[table.getn(sent)].Args.plans[1]
          assert(plan.items[2].blueprint=='t2tank' and plan.items[2].count==1)
          -- the factory reached the level
          group({catalogue={'scout','t2tank','tank'},future={},plans={}}); assert(icon(2)=='/icons/units/t2tank_icon.dds')
          for i=1,3 do assert(not string.find(frame(i),'yellow'),i..' '..frame(i)) end
        ''')


class TemplateTests(Base):
    def test_a_squad_planned_ahead_is_exported_and_not_offered_back(self):
        self.runlua('''
          noBroken=true; open({'tank'}); lists[6]:OnClick(1); local b=buttons['Экспорт в шаблон FAF']
          b:OnClick(); overlay:OnFrame(.5); b:OnClick(); assert(table.getn(exported)==1 and exported[1][1].id=='t2tank' and exported[1][1].count==3)
          -- import still shows only what the factory builds: `mine`
          assert(table.getn(lists[5].rows)==1 and string.find(lists[5].rows[1],'mine'),table.concat(lists[5].rows,'|'))
          lists[5]:OnClick(0); buttons[localization.Text('template_confirm',nil,'ru')]:OnClick()
        ''')

    def test_open_template_list_follows_hq_catalogue_changes(self):
        self.runlua('''
          noBroken=true
          open({'tank','scout'})
          assert(table.getn(lists[5].rows)==2 and string.find(lists[5].rows[2],'second'))
          lists[5]:OnClick(0)
          assert(string.find(lists[5].rows[1],'> mine',1,true),table.concat(lists[5].rows,'|'))
          -- The templates page stays open while the HQ ledger changes.
          Update({army=1,snapshot={id=1,entityId=10,revision=2,state='running',
            catalogue={'tank'},future={},route={},items={},plans={}}})
          assert(table.getn(lists[5].rows)==1 and string.find(lists[5].rows[1],'> mine',1,true),
            table.concat(lists[5].rows,'|'))
          Update({army=1,snapshot={id=1,entityId=10,revision=3,state='running',
            catalogue={'tank','scout'},future={},route={},items={},plans={}}})
          assert(table.getn(lists[5].rows)==2 and string.find(lists[5].rows[2],'second'),
            table.concat(lists[5].rows,'|'))
          -- A still-valid selection survives; a selection that no longer fits
          -- is cleared instead of being confirmed against a stale preview.
          lists[5]:OnClick(0)
          Update({army=1,snapshot={id=1,entityId=10,revision=4,state='running',
            catalogue={'scout'},future={},route={},items={},plans={}}})
          assert(table.getn(lists[5].rows)==1 and string.find(lists[5].rows[1],'Нет шаблонов',1,true),
            table.concat(lists[5].rows,'|'))
          assert(not string.find(lists[5].rows[1],'>',1,true),table.concat(lists[5].rows,'|'))
          buttons[localization.Text('template_confirm',nil,'ru')]:OnClick()
          assert(table.getn(sent)==0,'stale template was inserted')
        ''')


class StatusTests(Base):
    def test_every_state_of_the_squad_has_its_line(self):
        self.runlua('''
          local production={enabled=true,status='ready'}
          group({fill={wait=false,filled='T3'},production=production}); assert(line('Нет T3: места заняты другими юнитами сквада.'))
          group({fill={wait=false,from=2,lacks='T2, T3'},production=production}); assert(line('Сквад #2 пропущен: нет T2, T3.') and not line('места заняты'))
          group({fill={wait=true,lacks='T3'},production={enabled=true,status='tier_wait'}})
          assert(line('Ни один сквад сейчас не собрать: нет T3.') and line('ни один сквад сейчас не собрать'))
          group({production={enabled=true,status='choosing_main'}}); assert(line('какой завод группы строит больше') and not line('Нет T3'))
        ''')

    def test_the_group_row_names_the_level_it_needs(self):
        self.runlua('''
          group({},{{id=1,revision=1,rootEntityId=10,rootBlueprintId='factory',rootTier='T2',status='running',assistants=0,squads=2,fill={wait=true,lacks='T3'}},
            {id=2,revision=1,rootEntityId=11,rootBlueprintId='factory',rootTier='T2',status='running',assistants=0,squads=1,fill={wait=false,filled='T3'}}})
          assert(shown('Нужен T3 | '),'row'); local n=0
          for _,c in ipairs(controls) do if type(c.text)=='string' and string.find(c.text,'Нужен T3',1,true) then n=n+1 end end; assert(n==1)
        ''')

    def test_both_languages_have_every_text(self):
        self.runlua('''
          for _,key in ipairs({'fill_filled','fill_skipped','fill_wait','fill_row_wait','prod_tier_wait','prod_choosing_main','unit_future'}) do
            for _,language in ipairs({'ru','us'}) do assert(localization.Text(key,nil,language)~=key,key..' '..language) end
          end
        ''')


if __name__ == '__main__':
    unittest.main()
