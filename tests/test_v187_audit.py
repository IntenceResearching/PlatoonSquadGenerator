"""Source checks for the v187 candidate: marks on the templates page, 256 squads per group.

The behaviour is checked on the Maui stubs in ``test_v187_render``; this module
reads the overlay itself and holds the rules that a mock cannot see:

1. the overlay identity (uid/version 187, the composition alias);
2. what differs from v186: the panel, its words, the manual, the identity --
   and the sim in two places only: the alias line and the ``MAX_PLANS``
   ceiling of ``SavePlans``; no new file, the normalizer stays the v82 one;
3. the engine's limits: FAF's 32-upvalue compiler limit on `Create` (E-21: the
   new helpers hang on `S`), Lua 5.0 compiles the panel and its words, the
   loop-variable copy in the export loop (E-43), no `ipairs(f())` (E-45), the
   marks are maps and no array mixes the library and index growth (E-47), the
   page layout is free of overlaps;
4. the sim's ceiling in the v131 factory world: 256 squads are saved, 257 are
   refused as a whole and leave the saved 256 in place, the snapshot carries
   all 256;
5. the panel's own rules in the source: the ceiling is one field read in the
   three places that add a squad, the export reads the fresh profile and
   renames right after it creates (0-based `ModifyItem`, `RenameTemplate`
   behind `callable`), the duplicate check is gone, the two-press confirmation
   stays, every new entry hangs on `S`;
6. the words: every new key in both languages and before the return, the
   same number of `%s` in both languages, no version or log marker in a
   player text, the row and the notices format the same under Lua 5.0;
7. the manual tells the player about the marks, the names and the limits.

These remain mock/source checks: nothing of this has yet been seen in a FAF game.
"""

import filecmp
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))

import fa_lua  # noqa: E402
import test_v181_audit as audit  # noqa: E402

MOD187 = ROOT / 'experiments/rally-187/PlatoonSquadGenerator'
MOD186 = ROOT / 'experiments/rally-186/PlatoonSquadGenerator'
BASELINE = ROOT / 'mods/current/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')

NEW_KEYS = ('template_confirm_count', 'export_template_count', 'template_mark_all', 'tip_template_mark_all',
            'template_mark_none', 'tip_template_mark_none', 'squad_mark_all', 'tip_squad_mark_all',
            'squad_mark_none', 'tip_squad_mark_none', 'export_squad_list', 'tip_export_squad_list',
            'export_limit', 'export_partial')
CHANGED_KEYS = ('template_confirm', 'template_full', 'template_select', 'template_ready', 'tip_import_template',
                'tip_template_confirm', 'template_choose_native', 'template_choose_squad', 'template_choose_preview',
                'template_squad_row', 'template_select_squad', 'export_confirm', 'export_done', 'tip_export_template')
GONE_KEYS = ('export_duplicate', 'template_bad_existing')


def read(mod, name):
    return (mod / name).read_text(encoding='utf-8')


class IdentityTests(unittest.TestCase):
    def test_the_overlay_is_v187(self):
        info = read(MOD187, 'mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_187"', info)
        self.assertIn('version = 187', info)
        self.assertIn("rawget(_G,'PSGComposition187')", read(MOD187, 'lua/runtime.lua'))
        self.assertNotIn('PSGComposition186', read(MOD187, 'lua/runtime.lua'))

    def test_what_differs_from_v186(self):
        changed, new = [], []
        for path in sorted(MOD187.rglob('*')):
            if path.is_file():
                other = MOD186 / path.relative_to(MOD187)
                if not other.exists():
                    new.append(str(path.relative_to(MOD187)))
                elif not filecmp.cmp(path, other, shallow=False):
                    changed.append(str(path.relative_to(MOD187)))
        self.assertEqual(changed, ['README.md', 'lua/localization.lua', 'lua/runtime.lua', 'lua/ui.lua', 'mod_info.lua'])
        self.assertEqual(new, [])
        for path in sorted(MOD186.rglob('*')):
            if path.is_file():
                self.assertTrue((MOD187 / path.relative_to(MOD186)).exists(), f'{path} is gone from v187')
        # The normalizer is not part of the overlay: the archive takes the v82 one.
        self.assertFalse((MOD187 / 'lua/template_import.lua').exists())
        self.assertTrue((BASELINE / 'lua/template_import.lua').is_file())

    def test_the_sim_differs_in_the_alias_line_and_the_ceiling_alone(self):
        before = read(MOD186, 'lua/runtime.lua').splitlines()
        after = read(MOD187, 'lua/runtime.lua').splitlines()
        removed = [line for line in before if line not in after]
        inserted = [line for line in after if line not in before]
        self.assertEqual(removed, [
            "local COMPOSITION=rawget(_G,'PSGComposition186')",
            "    if type(plans)~='table' or size(plans)<1 or size(plans)>16 then return Msg('invalid_plan') end"])
        self.assertEqual([line for line in inserted if not line.startswith('-- ')], [
            "local COMPOSITION=rawget(_G,'PSGComposition187')",
            'local MAX_PLANS=256',
            "    if type(plans)~='table' or size(plans)<1 or size(plans)>MAX_PLANS then return Msg('invalid_plan') end"])
        comments = [line for line in inserted if line.startswith('-- ')]
        self.assertEqual(len(comments), 4, comments)
        self.assertTrue(comments[0].startswith('-- v187: a group holds as many squads'), comments[0])
        # M-7: the constant stands right above the method that reads it.
        self.assertIn('local MAX_PLANS=256\nfunction Methods:SavePlans(g,plans,immediate)\n', read(MOD187, 'lua/runtime.lua'))
        for name in ('lua/trajectory.lua', 'lua/service.lua', 'lua/composition.lua', 'lua/succession.lua',
                     'hook/lua/SimCallbacks.lua', 'hook/lua/SimSync.lua', 'hook/lua/ui/game/gamemain.lua'):
            self.assertTrue(filecmp.cmp(MOD187 / name, MOD186 / name, shallow=False), name)

    def test_the_card_did_not_change_except_the_identity(self):
        before = read(MOD186, 'mod_info.lua').replace('186', '187')
        self.assertEqual(before, read(MOD187, 'mod_info.lua'))


class EngineLimitTests(unittest.TestCase):
    def test_create_stays_under_the_32_upvalue_limit(self):
        import check_lua51_upvalues as scanner
        self.assertEqual(scanner.check_file(MOD187 / 'lua/ui.lua'), [])
        ui = read(MOD187, 'lua/ui.lua')
        # Every new entry hangs on S (already an upvalue of Create): no new
        # local of Create, no new top-level function.
        for name in ('MarkedIndices', 'NewestMark', 'UnitGameName', 'CompositionLabel', 'UpdateRows', 'PruneMarks',
                     'ShowTransfer', 'SyncTransfer', 'IndexTemplates', 'ToggleTemplateMark', 'ToggleSquadMark',
                     'MarkTemplates', 'MarkSquads', 'MarkButton'):
            self.assertIn(f'    S.{name}=function(', ui, name)
            self.assertNotIn(f'local function {name}', ui, name)
            self.assertNotIn(f'\nfunction {name}', ui, name)
        self.assertEqual(ui.count('\nfunction '), read(MOD186, 'lua/ui.lua').count('\nfunction '),
                         'no new top-level function (each one must be wrapped in D.Wrap)')

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_panel_and_its_words_compile_under_lua_5_0(self):
        for name in ('lua/ui.lua', 'lua/localization.lua', 'lua/runtime.lua'):
            script = ('local f,err=loadfile(%r); if not f then io.stderr:write(err); os.exit(1) end'
                      % str(MOD187 / name))
            result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + ': ' + result.stderr)

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_rows_and_the_notices_format_the_same_under_lua_5_0(self):
        script = r"""
          local L=dofile(%r)
          local out={}
          out[table.getn(out)+1]=L.Text('template_squad_row',{1,12,'8 Percival + 4'},'ru')
          out[table.getn(out)+1]=L.Text('template_squad_row',{2,3,'3 Percival'},'en')
          out[table.getn(out)+1]=L.Text('template_confirm_count',{12},'ru')
          out[table.getn(out)+1]=L.Text('export_template_count',{0},'en')
          out[table.getn(out)+1]=L.Text('export_partial',{1,3},'ru')
          out[table.getn(out)+1]=L.Text('template_ready',{2},'en')
          io.write(table.concat(out,'|'))
        """ % str(MOD187 / 'lua/localization.lua')
        result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split('|'), [
            'Сквад #1, юнитов 12: 8 Percival + 4', 'Squad #2, 3 units: 3 Percival', 'Добавить сквады: 12',
            'Export to FAF templates: 0', 'Сохранено шаблонов FAF: 1 из 3. Проверьте шаблоны FAF перед повтором.',
            'Squads added: 2. Save separately; auto production validates the main factory.'])

    def test_the_loop_variable_copies_and_the_array_rules_hold(self):
        import check_fa_ipairs_arguments as ipairs_scanner
        import check_fa_table_length as length_scanner
        import check_lua50_for_closures as closures
        self.assertEqual(closures.scan_path(MOD187 / 'lua/ui.lua'), [])
        for name in ('lua/ui.lua', 'lua/localization.lua', 'lua/runtime.lua'):
            source = read(MOD187, name)
            self.assertEqual(ipairs_scanner.scan_text(source), [], name)
            self.assertEqual(length_scanner.scan_text(source), [], name)
        ui = read(MOD187, 'lua/ui.lua')
        # E-43: the export closure reads the copy made in its own iteration.
        self.assertIn('        for _,entry in ipairs(batch) do\n            local current=entry\n'
                      '            local ok=S.Diagnostics.Pcall(function()\n', ui)
        # E-45: the marked lists are locals before ipairs reads them.
        self.assertNotIn('ipairs(S.MarkedIndices(', ui)
        # E-47: the marks are maps keyed by index -- cleared by nil or replaced
        # whole, never table.remove'd.
        for name in ('S.templateMarks', 'S.exportMarks'):
            self.assertNotIn(f'table.remove({name}', ui, name)
            self.assertNotIn(f'table.insert({name}', ui, name)
        self.assertIn('for index,order in pairs(S.templateMarks) do if (S.templatePlans or {})[index] then kept[index]=order end end', ui)
        self.assertIn('for index,order in pairs(S.exportMarks) do if S.draft[index] then kept[index]=order end end', ui)

    def test_the_page_layout_has_no_overlaps(self):
        import check_ui_layout as layout
        self.assertEqual(layout.check(MOD187 / 'lua/ui.lua'), [])


class SimCeilingCase(audit.ModelCase):
    """The v131 factory world on the v187 sim."""

    def setUp(self):
        self.semantics = fa_lua.engine_length_semantics()
        self.semantics.__enter__()
        audit.boot_model(self, mod=MOD187)

    def test_256_squads_are_saved_and_257_are_refused_as_a_whole(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'tank',1)
          many={}
          for i=1,256 do many[i]={items={{blueprint='tank',count=i}},repeats=1} end
          local r=rt:SavePlans(g,many,true); assert(r.key=='plans_saved',r.key)
          assert(table.getn(g.plans)==256,'saved '..table.getn(g.plans))
          assert(g.plans[256].items[1].count==256)
          rt.current[1]=g
          local s=rt:Snapshot(1); assert(table.getn(s.plans)==256,'snapshot '..table.getn(s.plans))
          many[257]={items={{blueprint='tank',count=1}},repeats=1}
          r=rt:SavePlans(g,many,true); assert(r.key=='invalid_plan',r.key)
          assert(table.getn(g.plans)==256,'the saved squads stay: '..table.getn(g.plans))
          assert(rt:SavePlans(g,{},true).key=='invalid_plan')
        ''')

    def test_the_other_limits_of_a_squad_did_not_move(self):
        self.runlua('''
          main=fac(100,200,200,3); g=group(main,'tank',1)
          local types={}
          for i=1,33 do types[i]={blueprint='tank',count=1} end
          assert(rt:SavePlans(g,{{items=types,repeats=1}},true).key=='invalid_plan','33 types')
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=100}},true).key=='invalid_plan','100 repeats')
          assert(rt:SavePlans(g,{{items={{blueprint='tank',count=1}},repeats=99}},true).key=='plans_saved','99 repeats')
        ''')


class PanelSourceTests(unittest.TestCase):
    def setUp(self):
        self.ui = read(MOD187, 'lua/ui.lua')

    def test_the_ceiling_is_one_field_read_wherever_a_squad_is_added(self):
        self.assertIn('    maxPlans=256,\n', self.ui)
        self.assertEqual(self.ui.count('S.maxPlans'), 3, 'add_plan_first, add_plan, template_confirm')
        self.assertNotIn('table.getn(S.draft)>=16', self.ui)
        self.assertNotIn('>=16 then S.notice', self.ui)

    def test_the_export_reads_the_fresh_profile_writes_and_names_in_that_order(self):
        handler = self.ui[self.ui.index("S.exportButton=Button(S.pages.templates,'export_template'"):]
        handler = handler[:handler.index('    -- One renderer for every run switch.')]
        order = [handler.index(needle) for needle in (
            "if table.getn(marked)==0 then S.notice:SetText(T('template_select_squad')); return end",
            "if not S.exportPending then",
            "S.notice:SetText(T('export_confirm',{table.getn(batch)})); return",
            "local pending=S.exportPending; S.exportPending=nil",
            "if not same then S.notice:SetText(T('template_context')); return end",
            "import('/lua/ui/templates_factory.lua').GetTemplates()",
            "if table.getn(existing or {})+table.getn(batch)>256 then S.notice:SetText(T('export_limit')); return end",
            "native.CreateBuildTemplate(current.data)",
            "if current.name~='' and callable(native.RenameTemplate) then",
            "local id=type(all)=='table' and table.getn(all) or 0",
            "if id>0 then native.RenameTemplate(id,current.name) end",
            "if written==table.getn(batch) then S.notice:SetText(T('export_done',{written}))",
            "elseif written==0 then S.notice:SetText(T('export_unknown'))",
            "else S.notice:SetText(T('export_partial',{written,table.getn(batch)})) end",
            "if written>0 then S.OpenTemplates() end")]
        self.assertEqual(order, sorted(order))
        self.assertNotIn('SameComposition', self.ui)
        self.assertNotIn('export_duplicate', self.ui)
        # The debounce of the export button is kept: a double click is not a confirmation.
        self.assertIn("key=='export_template' or key=='idle_retry_toggle' then", self.ui)

    def test_the_import_adds_the_batch_whole_or_not_at_all(self):
        handler = self.ui[self.ui.index("S.templateConfirmButton=Button(S.pages.templates,'template_confirm'"):]
        handler = handler[:handler.index("S.exportButton=Button(")]
        order = [handler.index(needle) for needle in (
            "if table.getn(marked)==0 then S.notice:SetText(T('template_select')); return end",
            "S.notice:SetText(T('template_context')); return",
            "if table.getn(S.draft)+table.getn(marked)>S.maxPlans then S.notice:SetText(T('template_full')); return end",
            "if not current or not Equal(current,S.templatePlans[i]) then S.notice:SetText(T('template_context')); return end",
            "table.insert(plans,Copy(current))",
            "for _,plan in ipairs(plans) do table.insert(S.draft,plan) end",
            "S.planIndex=table.getn(S.draft)",
            "Changed(); ShowTab('squads'); S.notice:SetText(T('template_ready',{table.getn(plans)}))")]
        self.assertEqual(order, sorted(order))
        self.assertNotIn('Send(', handler, 'the import issues no order')

    def test_the_rows_are_re_texted_in_place_with_the_engines_zero_based_modify_item(self):
        self.assertIn("local ok=pcall(function() list:ModifyItem(at-1,rows[at]) end)", self.ui)
        self.assertIn("if focusRow and callable(list.ShowItem) then pcall(function() list:ShowItem(focusRow) end) end", self.ui)
        self.assertIn("S.templateList.psgRows=nil; S.templatePreview.psgRows=nil", self.ui, 'a reopened page rebuilds both lists')

    def test_a_sync_keeps_the_icon_page_of_the_same_source(self):
        self.assertIn("local sameSource=previous and source and previous.kind==source.kind and previous.index==source.index", self.ui)
        self.assertIn("if not sameSource then S.transferIconOffset=0 end", self.ui)
        self.assertIn("if S.tab=='templates' and S.RefreshTemplates then S.RefreshTemplates() end", self.ui)

    def test_the_mark_buttons_are_flat_rows_with_a_hover(self):
        self.assertIn("local c=FlatRow(S.pages.templates,key,x,y,52,16,fn)", self.ui)
        self.assertIn("c.label=RowText(c,T(key),3,1,48,10); c.label.Depth:Set(depth+8)\n        Help(c,key)", self.ui)
        for key in ('template_mark_all', 'template_mark_none', 'squad_mark_all', 'squad_mark_none'):
            self.assertEqual(self.ui.count(f"S.MarkButton('{key}'"), 1, key)


class WordsAndManualTests(unittest.TestCase):
    def test_every_new_key_is_in_both_languages_and_before_the_return(self):
        text = read(MOD187, 'lua/localization.lua')
        end = text.rindex('\nreturn L')
        for key in NEW_KEYS + CHANGED_KEYS:
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
            self.assertLess(text.index(f'L.ru.{key}='), end, key)
        for key in GONE_KEYS:
            self.assertNotIn(f'.{key}=', text, key)

    def test_the_words_agree_between_the_languages(self):
        runtime = fa_lua.FaLuaRuntime()
        L = runtime.execute(read(MOD187, 'lua/localization.lua'))
        for key in NEW_KEYS + CHANGED_KEYS:
            ru, en = L['ru'][key], L['en'][key]
            self.assertTrue(ru and en, key)
            self.assertEqual(ru.count('%s'), en.count('%s'), key)
            self.assertFalse(re.search(r'\bv\d{2,4}\b', ru + en), key)
            self.assertFalse(re.search(r'[А-Яа-яЁё]', en), key)
            self.assertNotIn('[PSG', ru + en, key)
        self.assertEqual(L.Text('template_squad_row', runtime.table(1, 12, '8 Percival + 4'), 'ru'),
                         'Сквад #1, юнитов 12: 8 Percival + 4')
        self.assertEqual(L.Text('template_confirm_count', runtime.table(3), 'en'), 'Add squads: 3')
        self.assertEqual(L.Text('export_confirm', runtime.table(2), 'ru'),
                         'Будет создано шаблонов FAF: 2. Проверьте состав и нажмите экспорт ещё раз. Заказов не будет.')
        self.assertIn('[x]', L['ru']['tip_import_template'])
        self.assertIn('[!]', L['ru']['tip_import_template'])
        self.assertIn('[x]', L['en']['tip_export_squad_list'])

    def test_the_manual_describes_the_marks_the_names_and_the_limits(self):
        readme = read(MOD187, 'README.md')
        for phrase in ('**Шаблоны FAF и сквады.**', 'ставит или снимает отметку «[x]»', 'кнопки «Все» и «Снять»',
                       'Шаблон с ошибкой помечен «[!]»', '«Добавить сквады: N»', 'отдельным сквадом в конец списка',
                       '«Экспорт в\nшаблоны FAF: N»', 'после второго нажатия', '«8 Percival + 4 Titan»',
                       'у типа без игрового имени остаётся одно\nчисло', 'Одинаковый состав\nможно записать повторно',
                       '- **Пределы.** В группе до 256 сквадов', 'шаблонов FAF в профиле — до 256'):
            self.assertIn(phrase, readme, phrase)
        for gone in ('v187', 'v186', 'исправлен', 'fix', 'RenameTemplate', 'ModifyItem'):
            self.assertNotIn(gone, readme, gone)


if __name__ == '__main__':
    unittest.main()
