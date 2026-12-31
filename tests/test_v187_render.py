"""v187: marks on the templates page -- many FAF templates in, many squads out
(owner, 2026-12-30).

The owner's request after v186: on the templates page of the squad editor,
mark as many FAF build templates as wanted and add them all as squads with one
press; and the other way round -- mark several squads and write them all to
the FAF templates with one press.  The owner's decisions on the open points:

* a group holds up to 256 squads (the ceiling the panel applies to the FAF
  template list); the sim keeps the same ceiling;
* an export writes the template even when one with the same composition
  already exists -- the duplicate check is gone;
* a created template is named by its composition: the count and the game name
  of every type («8 Percival + 4 Titan»); a type without a game name
  contributes its count alone, and that never blocks the export;
* the import adds the marked templates to the end of the existing squads of
  the group (saving stays a separate step, as before).

What is checked here, on the Maui stubs of `test_playtest_integration` booted
from the v187 overlay:

1. the marks: a click sets «[x]», a second click clears it, a broken template
   («[!]») names its reason and takes no mark, «Все» marks every template the
   factory builds and «Снять» clears them, the buttons count the marks, the
   icon strip follows the newest mark;
2. the import: one press adds every marked template as its own squad at the
   end of the draft, selects the last one, issues no order, and the ceiling of
   256 refuses the batch as a whole;
3. the export: the first press announces the count, the second writes every
   marked squad in list order, names each after its composition through
   `RenameTemplate` right after `CreateBuildTemplate`, writes a composition
   that already exists, refuses a batch that would pass 256 templates, and
   cancels when the group or the draft changed between the two presses;
4. the catalogue: a sync keeps the valid marks and the icon page, drops a mark
   on a template the factory no longer builds, and a stale mark is never added;
5. the rows: with the engine's `ModifyItem` a toggle re-texts one row instead
   of rebuilding the list (the list keeps its scroll); the stub without it
   gets the rebuild;
6. the layout: no two visible controls overlap on the templates page, every
   new control has a hover in both languages, the English panel;
7. the v186, v185, v184 and v182 render modules re-run on the v187 overlay.

These remain mock checks: the marks have not yet been seen in a FAF game.
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))

import test_v170_render as render  # noqa: E402
import test_v184_render as v184  # noqa: E402
import test_v185_render as v185  # noqa: E402
import test_v186_render as previous  # noqa: E402

NEWEST = ROOT / 'experiments/rally-187/PlatoonSquadGenerator'
NORMALIZER = ROOT / 'mods/current/PlatoonSquadGenerator/lua/template_import.lua'

FIND_STATE = previous.FIND_STATE
CONTROL = previous.CONTROL
text = previous.text

# The FAF profile as templates_factory.lua hands it over, with the two calls
# the export makes.  `tank` has a game name, `scout` only a description,
# `t2tank` nothing at all.
SCENE = """
  origImport=import; exported={}; renamed={}
  templates={
    {name='(1)',templateData={{id='tank',count=3}}},
    {name='t2',templateData={{id='tank',count=3},{id='t2tank',count=1}}},
    {name='broken'},
    {name='air',templateData={{id='plane',count=1}}},
    {name='second',templateData={{id='scout',count=2},{id='tank',count=1}}}}
  withRename=true
  function import(path)
    if path=='/lua/ui/templates_factory.lua' then
      local native={GetTemplates=function() return templates end,
        CreateBuildTemplate=function(data)
          table.insert(exported,data)
          table.insert(templates,{name='('..(table.getn(templates)+1)..')',templateData=data})
        end}
      if withRename then
        native.RenameTemplate=function(id,name) table.insert(renamed,{id=id,name=name}); templates[id].name=name end
      end
      return native
    end
    if path=='/mod/lua/template_import.lua' then return {GetTemplateImport=function() return templateModule end} end
    return origImport(path)
  end
  __blueprints={}
  for _,id in ipairs({'tank','scout','t2tank','plane','u1','u2','u3','u4','u5','u6','u7','u8'}) do
    __blueprints[id]={BlueprintId=id,CategoriesHash={MOBILE=true}}
  end
  __blueprints.tank.General={UnitName='<LOC uel0303_name>Percival'}
  __blueprints.scout.Description='Land Scout'
  PLANS={{items={{blueprint='tank',count=8},{blueprint='t2tank',count=4}},repeats=1,formation='GrowthFormation'},
    {items={{blueprint='scout',count=2}},repeats=1,formation='GrowthFormation'},
    {items={{blueprint='tank',count=3}},repeats=2,formation='AttackFormation'}}
  revision=1
  function sync(catalogue,plans)
    Update({army=1,snapshot={id=1,entityId=10,revision=revision,state='running',catalogue=catalogue,route={},items={},
      plans=plans or PLANS}})
  end
  function open(catalogue,plans)
    sync(catalogue,plans)
    buttons['Составы']:OnClick(); buttons['Шаблоны FAF']:OnClick()
  end
  function templateRows() return table.concat(lists[5].rows,'|') end
  function squadRows() return table.concat(lists[6].rows,'|') end
  function label(name) for _,c in ipairs(controls) do if c.psgName==name then return c.label.text end end end
  function shown(needle) for _,c in ipairs(controls) do if type(c.text)=='string' and string.find(c.text,needle,1,true) then return true end end return false end
  notices={}
  local setText=psgState.notice.SetText
  psgState.notice.SetText=function(self,value) table.insert(notices,value); return setText(self,value) end
  function lastNotice() return tostring(notices[table.getn(notices)]) end
  function draftRows()
    local out={}
    for i,plan in ipairs(psgState.draft) do
      local parts={}
      for _,item in ipairs(plan.items) do table.insert(parts,item.blueprint..'x'..item.count) end
      table.insert(out,'#'..i..' '..table.concat(parts,'+'))
    end
    return table.concat(out,'|')
  end
  function exportedRows()
    local out={}
    for i,data in ipairs(exported) do
      local parts={}
      for _,item in ipairs(data) do table.insert(parts,item.id..'x'..item.count) end
      table.insert(out,table.concat(parts,'+'))
    end
    return table.concat(out,'|')
  end
  function renamedRows()
    local out={}
    for _,r in ipairs(renamed) do table.insert(out,r.id..'='..r.name) end
    return table.concat(out,'|')
  end
"""

CATALOGUE = "{'tank','scout'}"

# Inherited cases whose expectation is replaced on purpose by v187: none.  The
# v185 list still applies two levels down (previous.load_tests applies it).
REPLACED = {}


class Fixture(unittest.TestCase):
    def setUp(self):
        self.ui = render.boot(NEWEST)
        self.ui.lua.globals().templateModule = self.ui.lua.execute(NORMALIZER.read_text(encoding='utf-8'))
        self.ui.runlua(FIND_STATE)
        self.ui.runlua(SCENE)

    def lua(self, script):
        return text(self.ui.runlua(script))

    def open(self, catalogue=CATALOGUE, plans=None):
        self.ui.runlua('open(%s%s)' % (catalogue, ',' + plans if plans else ''))

    def template_rows(self):
        return self.lua('return templateRows()').split('|')

    def squad_rows(self):
        return self.lua('return squadRows()').split('|')

    def label(self, name):
        return self.lua("return tostring(label('%s'))" % name)

    def notice(self):
        return self.lua('return lastNotice()')

    def caption(self):
        return self.lua('return tostring(psgState.transferCaption.text)')

    def strip(self):
        return self.lua("""
          local out={}
          for _,icon in ipairs(psgState.transferIcons) do
            if icon.path then out[table.getn(out)+1]=string.gsub(tostring(icon.path),'^.*/','')..':'..tostring(icon.count.text) end
          end
          return table.concat(out,'|')""")

    def click_template(self, row):
        self.ui.runlua('lists[5]:OnClick(%d)' % row)

    def click_squad(self, row):
        self.ui.runlua('lists[6]:OnClick(%d)' % row)

    def press(self, name):
        render.click(self.ui, name)

    def export_twice(self):
        self.press('export_template')
        self.ui.runlua('overlay:OnFrame(.5)')
        self.press('export_template')

    def hover(self, name):
        got = self.ui.runlua("""
          local c=%s
          tooltip=nil; c:HandleEvent({Type='MouseEnter'})
          local shown=tooltip and tooltip.data or {}
          local out=tostring(shown.text)..'@@'..tostring(shown.body)
          c:HandleEvent({Type='MouseExit'})
          return out""" % (CONTROL % name))
        return text(got).split('@@')


class TheMarks(Fixture):
    def test_a_click_marks_a_row_and_a_second_click_clears_it(self):
        self.open()
        self.assertEqual(self.template_rows(), ['[ ] (1): 3 Percival', '[!] broken', '[ ] second: 2 Land Scout + 1 Percival'])
        self.assertTrue(self.lua("return tostring(shown('Скрыто шаблонов: 2'))") == 'true')
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 0')
        self.click_template(0)
        self.assertEqual(self.template_rows()[0], '[x] (1): 3 Percival')
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 1')
        self.assertEqual(self.caption(), 'Шаблон: (1)')
        self.assertEqual(self.strip(), 'tank_icon.dds:3')
        self.click_template(2)
        self.assertEqual(self.template_rows(), ['[x] (1): 3 Percival', '[!] broken', '[x] second: 2 Land Scout + 1 Percival'])
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 2')
        self.assertEqual(self.caption(), 'Шаблон: second', 'the strip follows the newest mark')
        self.assertEqual(self.strip(), 'scout_icon.dds:2|tank_icon.dds:1')
        self.click_template(2)
        self.assertEqual(self.template_rows()[2], '[ ] second: 2 Land Scout + 1 Percival')
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 1')
        self.assertEqual(self.caption(), 'Шаблон: (1)', 'the strip goes back to the mark that is left')
        self.click_template(0)
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 0')
        self.assertEqual(self.caption(), 'Отметьте шаблон или сквад — здесь появятся его юниты.')
        self.assertEqual(self.strip(), '')
        self.assertEqual(self.lua('return tostring(table.getn(sent))'), '0', 'no click of the page sends a command')

    def test_a_broken_template_names_its_reason_and_takes_no_mark(self):
        self.open()
        self.click_template(1)
        self.assertEqual(self.notice(), 'Некорректный или пустой шаблон.')
        self.assertEqual(self.template_rows()[1], '[!] broken')
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 0')
        self.press('template_confirm')
        self.assertEqual(self.notice(), 'Сначала отметьте хотя бы один шаблон.')
        self.assertEqual(self.lua('return tostring(table.getn(psgState.draft))..tostring(table.getn(sent))'), '30')

    def test_all_marks_what_the_factory_builds_and_none_clears_them(self):
        self.open()
        self.press('template_mark_all')
        self.assertEqual(self.template_rows(), ['[x] (1): 3 Percival', '[!] broken', '[x] second: 2 Land Scout + 1 Percival'])
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 2')
        self.assertEqual(self.caption(), 'Шаблон: second')
        self.press('template_mark_none')
        self.assertEqual(self.template_rows(), ['[ ] (1): 3 Percival', '[!] broken', '[ ] second: 2 Land Scout + 1 Percival'])
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 0')
        self.assertEqual(self.caption(), 'Отметьте шаблон или сквад — здесь появятся его юниты.')
        self.press('squad_mark_all')
        self.assertEqual(self.squad_rows(), ['[x] Сквад #1, юнитов 12: 8 Percival + 4 t2tank', '[x] Сквад #2, юнитов 2: 2 Land Scout',
                                             '[x] Сквад #3, юнитов 3: 3 Percival'])
        self.assertEqual(self.label('export_template'), 'Экспорт в шаблоны FAF: 3')
        self.assertEqual(self.caption(), 'Сквад #3: состав для экспорта')
        self.press('squad_mark_none')
        self.assertEqual(self.label('export_template'), 'Экспорт в шаблоны FAF: 0')
        self.assertEqual(self.squad_rows()[0], '[ ] Сквад #1, юнитов 12: 8 Percival + 4 t2tank')

    def test_the_two_lists_keep_their_marks_apart(self):
        self.open()
        self.click_template(0)
        self.click_squad(1)
        self.assertEqual(self.template_rows()[0], '[x] (1): 3 Percival', 'a squad mark does not clear a template mark')
        self.assertEqual(self.squad_rows()[1], '[x] Сквад #2, юнитов 2: 2 Land Scout')
        self.assertEqual(self.caption(), 'Сквад #2: состав для экспорта')
        self.assertEqual(self.strip(), 'scout_icon.dds:2')
        self.click_squad(1)
        self.assertEqual(self.caption(), 'Шаблон: (1)', 'the newest mark left is the template')

    def test_a_click_past_the_rows_changes_nothing(self):
        self.ui.runlua('table.remove(templates,3)')
        self.open("{'sub'}")
        self.assertEqual(self.template_rows(), ['Нет шаблонов, которые строит этот завод.'])
        self.click_template(0)
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 0')
        self.click_squad(7)
        self.assertEqual(self.label('export_template'), 'Экспорт в шаблоны FAF: 0')


class TheImport(Fixture):
    def test_one_press_adds_every_marked_template_as_its_own_squad_at_the_end(self):
        self.open()
        self.press('template_mark_all')
        self.press('template_confirm')
        self.assertEqual(self.lua('return psgState.tab'), 'squads')
        self.assertEqual(self.lua('return draftRows()'),
                         '#1 tankx8+t2tankx4|#2 scoutx2|#3 tankx3|#4 tankx3|#5 scoutx2+tankx1')
        self.assertEqual(self.lua('return tostring(psgState.planIndex)'), '5', 'the last added squad is the one in the editor')
        self.assertEqual(self.notice(), 'Добавлено сквадов: 2. Сохраните их отдельно; автопроизводство проверит главную фабрику.')
        self.assertEqual(self.lua('return tostring(table.getn(sent))'), '0', 'the import issues no order')
        self.ui.runlua("buttons['Сохранить сквады']:OnClick()")
        self.assertEqual(self.lua("return sent[1].Args.action..' '..table.getn(sent[1].Args.plans)"), 'plans_save 5')
        self.assertEqual(self.lua('return sent[1].Args.plans[5].items[1].blueprint..sent[1].Args.plans[5].items[1].count'
                                  ".. ' ' ..sent[1].Args.plans[5].repeats..' '..sent[1].Args.plans[5].formation"),
                         'scout2 1 GrowthFormation')

    def test_the_marks_are_gone_after_the_import_and_the_page_opens_clean(self):
        self.open()
        self.click_template(0)
        self.press('template_confirm')
        self.ui.runlua("buttons['Шаблоны FAF']:OnClick()")
        self.assertEqual(self.template_rows()[0], '[ ] (1): 3 Percival')
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 0')
        self.assertEqual(self.squad_rows()[3], '[ ] Сквад #4, юнитов 3: 3 Percival', 'the added squad is offered for export like any other')

    def test_the_ceiling_is_256_squads_and_the_batch_is_refused_as_a_whole(self):
        self.ui.runlua("""
          many={}
          for i=1,255 do many[i]={items={{blueprint='tank',count=1}},repeats=1,formation='GrowthFormation'} end
        """)
        self.open(plans='many')
        self.press('template_mark_all')
        self.press('template_confirm')
        self.assertEqual(self.notice(), 'Достигнут предел: 256 сквадов в группе.')
        self.assertEqual(self.lua('return tostring(table.getn(psgState.draft))..psgState.tab'), '255templates')
        self.click_template(2)
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 1')
        self.press('template_confirm')
        self.assertEqual(self.lua('return tostring(table.getn(psgState.draft))..psgState.tab'), '256squads')
        # The editor's own «+ Сквад» stops at the same ceiling.
        self.press('add_plan')
        self.assertEqual(self.lua('return tostring(table.getn(psgState.draft))'), '256')

    def test_a_change_of_the_group_between_marking_and_pressing_adds_nothing(self):
        self.open()
        self.click_template(0)
        self.ui.runlua('revision=2; sync(%s)' % CATALOGUE)
        self.press('template_confirm')
        self.assertEqual(self.notice(), 'Группа или черновик изменились. Откройте шаблоны заново.')
        self.assertEqual(self.lua('return tostring(table.getn(psgState.draft))'), '3')


class TheExport(Fixture):
    def test_marked_squads_go_out_in_one_confirmed_press_named_by_their_composition(self):
        self.open()
        self.click_squad(2)
        self.click_squad(0)
        self.assertEqual(self.label('export_template'), 'Экспорт в шаблоны FAF: 2')
        self.press('export_template')
        self.assertEqual(self.notice(), 'Будет создано шаблонов FAF: 2. Проверьте состав и нажмите экспорт ещё раз. Заказов не будет.')
        self.assertEqual(self.lua('return exportedRows()'), '', 'the first press writes nothing')
        self.ui.runlua('overlay:OnFrame(.5)')
        self.press('export_template')
        self.assertEqual(self.lua('return exportedRows()'), 'tankx8+t2tankx4|tankx3', 'list order, not click order')
        self.assertEqual(self.lua('return renamedRows()'), '6=8 Percival + 4|7=3 Percival',
                         'the name right after the creation; a type without a game name gives its count alone')
        self.assertEqual(self.notice(), 'Сохранено шаблонов FAF: 2. Черновики сквадов не изменены.')
        self.assertEqual(self.lua('return tostring(table.getn(sent))'), '0')
        self.assertEqual(self.lua('return draftRows()'), '#1 tankx8+t2tankx4|#2 scoutx2|#3 tankx3', 'the draft is untouched')
        self.assertEqual(self.label('export_template'), 'Экспорт в шаблоны FAF: 0', 'the marks are spent')
        # The new templates are offered back at once -- the one with t2tank
        # hidden like any template the factory cannot build yet.
        self.assertEqual(self.template_rows(), ['[ ] (1): 3 Percival', '[!] broken', '[ ] second: 2 Land Scout + 1 Percival',
                                                '[ ] 3 Percival: 3 Percival'])
        self.assertEqual(self.lua("return tostring(shown('Скрыто шаблонов: 3'))"), 'true')

    def test_the_same_composition_is_written_again(self):
        self.open()
        self.click_squad(2)      # 3 tank: the same as the profile's «(1)»
        self.export_twice()
        self.assertEqual(self.lua('return exportedRows()'), 'tankx3')
        self.assertEqual(self.notice(), 'Сохранено шаблонов FAF: 1. Черновики сквадов не изменены.')

    def test_a_squad_of_a_level_still_to_come_is_exported_too(self):
        self.open("{'tank'}")
        self.click_squad(0)      # 8 tank + 4 t2tank; the factory builds tank alone
        self.export_twice()
        self.assertEqual(self.lua('return exportedRows()'), 'tankx8+t2tankx4')

    def test_without_rename_the_template_keeps_the_native_name(self):
        self.ui.runlua('withRename=false')
        self.open()
        self.click_squad(1)
        self.export_twice()
        self.assertEqual(self.lua('return exportedRows()'), 'scoutx2')
        self.assertEqual(self.lua('return renamedRows()'), '')
        self.assertEqual(self.notice(), 'Сохранено шаблонов FAF: 1. Черновики сквадов не изменены.')

    def test_a_change_between_the_two_presses_cancels_the_export(self):
        self.open()
        self.click_squad(0)
        self.press('export_template')
        self.ui.runlua('revision=2; sync(%s)' % CATALOGUE)
        self.ui.runlua('overlay:OnFrame(.5)')
        self.press('export_template')
        self.assertEqual(self.lua('return exportedRows()'), '')
        self.assertEqual(self.notice(), 'Группа или черновик изменились. Откройте шаблоны заново.')
        # Another mark between the presses starts the confirmation over.
        self.ui.runlua('overlay:OnFrame(.5)')
        self.press('export_template')
        self.click_squad(1)
        self.ui.runlua('overlay:OnFrame(.5)')
        self.press('export_template')
        self.assertEqual(self.lua('return exportedRows()'), '')
        self.assertEqual(self.notice(), 'Будет создано шаблонов FAF: 2. Проверьте состав и нажмите экспорт ещё раз. Заказов не будет.')

    def test_a_batch_past_256_templates_is_refused(self):
        self.ui.runlua("""
          for i=table.getn(templates)+1,255 do templates[i]={name='('..i..')',templateData={{id='plane',count=1}}} end
        """)
        self.open()
        self.click_squad(0); self.click_squad(1)
        self.export_twice()
        self.assertEqual(self.lua('return exportedRows()'), '')
        self.assertEqual(self.notice(), 'Предел шаблонов FAF: 256. Снимите часть отметок.')
        self.click_squad(1)
        self.ui.runlua('overlay:OnFrame(.5)')
        self.export_twice()
        self.assertEqual(self.lua('return exportedRows()'), 'tankx8+t2tankx4')

    def test_without_a_mark_the_press_asks_for_one(self):
        self.open()
        self.press('export_template')
        self.assertEqual(self.notice(), 'Отметьте хотя бы один сквад во втором списке.')
        self.assertEqual(self.lua('return exportedRows()'), '')

    def test_a_failure_in_the_middle_reports_the_count(self):
        self.ui.runlua("""
          local previousImport=import
          function import(path)
            local module=previousImport(path)
            if path=='/lua/ui/templates_factory.lua' then
              local create=module.CreateBuildTemplate
              module.CreateBuildTemplate=function(data) if table.getn(exported)==1 then error('profile') end; return create(data) end
            end
            return module
          end
        """)
        self.open()
        self.press('squad_mark_all')
        self.export_twice()
        self.assertEqual(self.lua('return exportedRows()'), 'tankx8+t2tankx4')
        self.assertEqual(self.notice(), 'Сохранено шаблонов FAF: 1 из 3. Проверьте шаблоны FAF перед повтором.')


class TheCatalogue(Fixture):
    def test_a_sync_keeps_the_valid_marks_and_drops_the_stale_one(self):
        self.open()
        self.press('template_mark_all')
        self.click_squad(0)
        self.ui.runlua("revision=2; sync({'tank'})")
        self.assertEqual(self.template_rows(), ['[x] (1): 3 Percival', '[!] broken'], 'second is hidden and its mark is gone')
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 1')
        self.assertEqual(self.squad_rows()[0], '[x] Сквад #1, юнитов 12: 8 Percival + 4 t2tank', 'the squad mark stays')
        self.assertEqual(self.caption(), 'Сквад #1: состав для экспорта')
        self.ui.runlua("revision=3; sync({'tank','scout'})")
        self.assertEqual(self.template_rows(), ['[x] (1): 3 Percival', '[!] broken', '[ ] second: 2 Land Scout + 1 Percival'],
                         'back in the list, but not marked again')
        self.ui.runlua("revision=4; sync({'scout'})")
        self.assertEqual(self.template_rows(), ['[!] broken'], 'a broken template is listed whatever the catalogue')
        self.assertEqual(self.label('template_confirm'), 'Добавить сквады: 0')
        self.press('template_confirm')
        self.assertEqual(self.notice(), 'Сначала отметьте хотя бы один шаблон.')
        self.assertEqual(self.lua('return tostring(table.getn(sent))'), '0', 'a stale mark is never added')

    def test_the_strip_keeps_its_page_through_a_sync(self):
        self.ui.runlua("""
          templates[6]={name='big',templateData={{id='u1',count=1},{id='u2',count=2},{id='u3',count=3},{id='u4',count=4},
            {id='u5',count=5},{id='u6',count=6},{id='u7',count=7},{id='u8',count=8}}}
        """)
        self.open("{'tank','scout','u1','u2','u3','u4','u5','u6','u7','u8'}")
        self.click_template(3)
        self.assertEqual(self.caption(), 'Шаблон: big')
        self.assertEqual(self.lua('return tostring(psgState.transferPage.text)'), '1-6 / 8')
        self.press('template_icons_next')
        self.assertEqual(self.lua('return tostring(psgState.transferPage.text)'), '3-8 / 8')
        self.ui.runlua("revision=2; sync({'tank','scout','u1','u2','u3','u4','u5','u6','u7','u8'})")
        self.assertEqual(self.lua('return tostring(psgState.transferPage.text)'), '3-8 / 8', 'the page the player turned to')
        self.assertEqual(self.template_rows()[3], '[x] big: 1 u1 + 2 u2 + 3 u3 + 4 u4 + 5 u5 + 6 u6 + 7 u7 + 8 u8')
        self.click_template(0)
        self.assertEqual(self.lua('return tostring(psgState.transferPage.text)'), '1-1 / 1', 'a new source starts at the first page')

    def test_a_squad_that_left_the_draft_loses_its_mark(self):
        self.open()
        self.click_squad(2)
        self.ui.runlua("revision=2; sync(%s,{PLANS[1],PLANS[2]})" % CATALOGUE)
        self.assertEqual(len(self.squad_rows()), 2)
        self.assertEqual(self.label('export_template'), 'Экспорт в шаблоны FAF: 0')
        self.assertEqual(self.caption(), 'Отметьте шаблон или сквад — здесь появятся его юниты.')


class TheRowsKeepTheirPlace(Fixture):
    def test_with_modify_item_a_toggle_re_texts_one_row(self):
        self.open()
        self.ui.runlua("""
          local list=lists[5]; rebuilt=0; modified={}
          local deleteAll=list.DeleteAllItems
          list.DeleteAllItems=function(self) rebuilt=rebuilt+1; return deleteAll(self) end
          list.ModifyItem=function(self,index,value) table.insert(modified,index..'='..value); self.rows[index+1]=value end
        """)
        self.click_template(2)
        self.assertEqual(self.lua('return tostring(rebuilt)'), '0')
        self.assertEqual(self.lua("return table.concat(modified,'|')"), '2=[x] second: 2 Land Scout + 1 Percival')
        self.assertEqual(self.template_rows()[2], '[x] second: 2 Land Scout + 1 Percival')
        self.click_template(0)
        self.assertEqual(self.lua('return tostring(rebuilt)'), '0')
        self.assertEqual(self.template_rows(), ['[x] (1): 3 Percival', '[!] broken', '[x] second: 2 Land Scout + 1 Percival'])
        self.press('template_mark_none')
        self.assertEqual(self.lua('return tostring(rebuilt)'), '1', 'two rows changed: the list is rebuilt')
        self.assertEqual(self.template_rows(), ['[ ] (1): 3 Percival', '[!] broken', '[ ] second: 2 Land Scout + 1 Percival'])

    def test_without_modify_item_the_list_is_rebuilt_and_the_row_shown(self):
        self.open()
        self.ui.runlua("""
          local list=lists[5]; shownRows={}
          list.ShowItem=function(self,index) table.insert(shownRows,index) end
        """)
        self.click_template(2)
        self.assertEqual(self.template_rows()[2], '[x] second: 2 Land Scout + 1 Percival')
        self.assertEqual(self.lua("return table.concat(shownRows,'|')"), '2')


class TheLayout(Fixture):
    def test_no_two_visible_controls_overlap_on_the_templates_page(self):
        self.open()
        self.assertEqual(self.lua('return psgState.tab'), 'templates')
        self.assertEqual([], render.overlaps(render.visible(self.ui)))
        names = [row[0] for row in render.visible(self.ui)]
        for name in ('template_mark_all', 'template_mark_none', 'squad_mark_all', 'squad_mark_none',
                     'import_template', 'export_squad_list', 'template_back', 'template_confirm', 'export_template'):
            self.assertIn(name, names, name)

    def test_every_new_control_has_a_hover_in_both_languages(self):
        self.open()
        for name, title, body in (('template_mark_all', 'Все', 'Отметить все шаблоны, которые строит главная фабрика.'),
                                  ('template_mark_none', 'Снять', 'Снять отметки со всех шаблонов.'),
                                  ('squad_mark_all', 'Все', 'Отметить все сквады группы для экспорта.'),
                                  ('squad_mark_none', 'Снять', 'Снять отметки со всех сквадов.'),
                                  ('export_squad_list', 'Сквады для экспорта', 'Щелчок ставит или снимает отметку [x].')):
            got_title, got_body = self.hover(name)
            self.assertEqual(got_title, title, name)
            self.assertIn(body, got_body, name)
        self.ui.runlua("psgState.language='en'")
        got_title, got_body = self.hover('template_mark_all')
        self.assertEqual((got_title, got_body), ('All', 'Mark every template the main factory can build.'))
        _, got_body = self.hover('import_template')
        self.assertIn('A click sets or clears the [x] mark.', got_body)

    def test_the_english_panel(self):
        self.ui.runlua("psgState.language='en'")
        self.open()
        self.click_template(0)
        self.click_squad(1)
        self.assertEqual(self.label('template_confirm'), 'Add squads: 1')
        self.assertEqual(self.label('export_template'), 'Export to FAF templates: 1')
        self.assertEqual(self.squad_rows()[1], '[x] Squad #2, 2 units: 2 Land Scout')
        self.assertEqual(self.caption(), 'Squad #2: composition to export')
        self.press('template_confirm')
        self.assertEqual(self.notice(), 'Squads added: 1. Save separately; auto production validates the main factory.')


class OnV187(unittest.TestSuite):
    """The v186 render cases (and the v185/v184/v182 ones under them), booted from the v187 overlay."""

    def run(self, result, debug=False):
        with patch.object(previous, 'NEWEST', NEWEST), patch.object(v185, 'NEWEST', NEWEST), \
                patch.object(v184, 'NEWEST', NEWEST):
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v187_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertEqual(v185.NEWEST, NEWEST)
        self.assertEqual(v184.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())


def load_tests(loader, tests, pattern):
    # previous.load_tests -> TestSuite([own186, OnV186([inner185])]) with the
    # v185 REPLACED list already applied two levels down; v187 replaces
    # nothing, so the v186 suite is taken as it is.
    inner = unittest.TestSuite([previous.load_tests(loader, tests, pattern)])
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    own = unittest.TestSuite()
    for case in (TheMarks, TheImport, TheExport, TheCatalogue, TheRowsKeepTheirPlace, TheLayout):
        own.addTests(loader.loadTestsFromTestCase(case))
    return unittest.TestSuite([own, OnV187([inner])])


if __name__ == '__main__':
    unittest.main()
