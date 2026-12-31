"""Source checks for the v185 candidate: names instead of numbers, the «Назначены» list.

The behaviour is checked on the Maui stubs in ``test_v185_render``; this module
reads the overlay itself and holds the rules that a mock cannot see:

1. the overlay identity (uid/version 185, the composition alias);
2. only the panel, its words, the manual and the identity differ from v184 --
   the sim (`runtime.lua`) differs in the alias line alone: the owner kept the
   sim's rule that a group may stand on several trajectories;
3. the engine's limits: FAF's 32-upvalue compiler limit on `Create` (E-21, the
   name helpers hang on `S`), Lua 5.0 compiles the panel and its words, the
   loop-variable copies (E-43), no `ipairs(f())` (E-45), no array mixes the
   library and index growth (E-47), and the page layout is free of overlaps;
4. the names themselves: pure functions of the id, the approved lists word for
   word (owner, 2026-12-28), 24 letters then 552 distinct pairs then laps, 26
   surnames then «Адамс-2», the fallbacks for a value that is not an id, the
   same words in every message a group is named in, ru and en the same words;
5. the panel's own rules in the source: the badge is the first switched-on
   trajectory that lists the group (the `Module.Assigned` reading), the list
   holds every group with the assigned ones first, the button acts on the
   chosen row and never opens the group, every new key is in both languages,
   no «G#» / «#%s» for a group is left in the panel's texts;
6. the manual tells the player about the names and the list.

These remain mock/source checks: the names have not yet been seen in a FAF game.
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

MOD185 = ROOT / 'experiments/rally-185/PlatoonSquadGenerator'
MOD184 = ROOT / 'experiments/rally-184/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')

NEW_KEYS = ('trajectory_group_row_on', 'trajectory_group_row_off', 'group_badge',
            'trajectory_assign_name', 'trajectory_unassign_name')
REWORDED_KEYS = ('trajectory_sub_groups', 'trajectory_sub_groups_short', 'tip_trajectory_sub_groups',
                 'trajectory_hint', 'trajectory_groups_hint', 'trajectory_groups_none',
                 'trajectory_assign', 'trajectory_unassign', 'tip_trajectory_assign',
                 'tip_trajectory_group_list', 'tip_factory_strip_group',
                 'trajectory_list_title', 'trajectory_list_linked')

# The owner approved these lists in this exact form (2026-12-28).
GREEK_RU = ['Альфа', 'Бета', 'Гамма', 'Дельта', 'Эпсилон', 'Дзета', 'Эта', 'Тета', 'Йота', 'Каппа', 'Лямбда', 'Мю',
            'Ню', 'Кси', 'Омикрон', 'Пи', 'Ро', 'Сигма', 'Тау', 'Ипсилон', 'Фи', 'Хи', 'Пси', 'Омега']
GREEK_EN = ['Alpha', 'Beta', 'Gamma', 'Delta', 'Epsilon', 'Zeta', 'Eta', 'Theta', 'Iota', 'Kappa', 'Lambda', 'Mu',
            'Nu', 'Xi', 'Omicron', 'Pi', 'Rho', 'Sigma', 'Tau', 'Upsilon', 'Phi', 'Chi', 'Psi', 'Omega']
SURNAMES_RU = ['Адамс', 'Браун', 'Кларк', 'Дэвис', 'Эванс', 'Форд', 'Грей', 'Хилл', 'Ирвин', 'Джонс', 'Кинг', 'Льюис',
               'Мур', 'Нэш', 'Оуэн', 'Прайс', 'Куинн', 'Рид', 'Смит', 'Тёрнер', 'Аптон', 'Вэнс', 'Уорд', 'Ксавье',
               'Янг', 'Зейн']
SURNAMES_EN = ['Adams', 'Brown', 'Clark', 'Davis', 'Evans', 'Ford', 'Grey', 'Hill', 'Irwin', 'Jones', 'King', 'Lewis',
               'Moore', 'Nash', 'Owen', 'Price', 'Quinn', 'Reed', 'Smith', 'Turner', 'Upton', 'Vance', 'Ward', 'Xavier',
               'Young', 'Zane']


def read(mod, name):
    return (mod / name).read_text(encoding='utf-8')


def localization(mod=MOD185):
    """The shipped dictionary module, loaded on the engine-length Lua 5.1 harness."""
    import fa_lua
    runtime = fa_lua.FaLuaRuntime()
    return runtime, runtime.execute(read(mod, 'lua/localization.lua'))


class IdentityTests(unittest.TestCase):
    def test_the_overlay_is_v185(self):
        info = read(MOD185, 'mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_185"', info)
        self.assertIn('version = 185', info)
        self.assertIn("rawget(_G,'PSGComposition185')", read(MOD185, 'lua/runtime.lua'))
        self.assertNotIn('PSGComposition184', read(MOD185, 'lua/runtime.lua'))

    def test_only_the_panel_its_words_the_manual_and_the_identity_differ_from_v184(self):
        changed = []
        for path in sorted(MOD185.rglob('*')):
            if path.is_file():
                other = MOD184 / path.relative_to(MOD185)
                self.assertTrue(other.exists(), f'{path} is new to v185')
                if not filecmp.cmp(path, other, shallow=False):
                    changed.append(str(path.relative_to(MOD185)))
        self.assertEqual(changed, ['README.md', 'lua/localization.lua', 'lua/runtime.lua', 'lua/ui.lua', 'mod_info.lua'])
        for path in sorted(MOD184.rglob('*')):
            if path.is_file():
                self.assertTrue((MOD185 / path.relative_to(MOD184)).exists(), f'{path} is gone from v185')

    def test_the_sim_differs_in_the_alias_line_alone(self):
        """Owner, 2026-12-28: the one-group-one-trajectory rule is NOT introduced."""
        before = read(MOD184, 'lua/runtime.lua').splitlines()
        after = read(MOD185, 'lua/runtime.lua').splitlines()
        self.assertEqual(len(before), len(after))
        diff = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(len(diff), 1, diff)
        self.assertEqual(diff[0][0].replace('184', '185'), diff[0][1])
        self.assertTrue(filecmp.cmp(MOD185 / 'lua/trajectory.lua', MOD184 / 'lua/trajectory.lua', shallow=False))


class EngineLimitTests(unittest.TestCase):
    def test_create_stays_under_the_32_upvalue_limit(self):
        import check_lua51_upvalues as scanner
        self.assertEqual(scanner.check_file(MOD185 / 'lua/ui.lua'), [])
        ui = read(MOD185, 'lua/ui.lua')
        # The name helpers hang on S (already an upvalue of Create) and stand
        # before Create (M-7).
        for name in ('S.TrajectoryName=function(id) return S.L.TrajectoryName(id,S.language) end',
                     'S.GroupName=function(id) return S.L.GroupName(id,S.language) end',
                     'S.GroupTrajectory=function(groupId)', 'S.GroupBadge=function(groupId)',
                     'S.WithBadge=function(caption,groupId)'):
            self.assertIn(name, ui, name)
            self.assertLess(ui.index(name), ui.index('function Create(metadata)'), name)
        self.assertNotIn('local function GroupName', ui)
        self.assertNotIn('local function TrajectoryName', ui)

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_panel_and_its_words_compile_under_lua_5_0(self):
        for name in ('lua/ui.lua', 'lua/localization.lua'):
            script = ('local f,err=loadfile(%r); if not f then io.stderr:write(err); os.exit(1) end'
                      % str(MOD185 / name))
            result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + ': ' + result.stderr)

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_names_are_the_same_under_lua_5_0(self):
        script = r"""
          local L=dofile(%r)
          local out={}
          for _,id in ipairs({1,24,25,26,576,577,27,53}) do
            out[table.getn(out)+1]=L.TrajectoryName(id,'ru')..'/'..L.GroupName(id,'en')
          end
          out[table.getn(out)+1]=L.GroupName(nil,'ru')..'/'..L.GroupName('x','ru')..'/'..L.GroupName(0,'en')..'/'..L.GroupName(1.5,'en')
          out[table.getn(out)+1]=L.Message({key='opened',args={2}},'ru')
          io.write(table.concat(out,'|'))
        """ % str(MOD185 / 'lua/localization.lua')
        result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split('|'), [
            'Альфа/Adams', 'Омега/Xavier', 'Альфа-Бета/Young', 'Альфа-Гамма/Zane', 'Омега-Пси/Davis-23',
            'Альфа-25/Evans-23', 'Альфа-Дельта/Adams-2', 'Бета-Эта/Adams-3',
            '?/x/0/1.5', 'Открыта группа Браун. Составы можно менять без выключения.'])

    def test_the_loop_variable_copies_and_the_array_rules_hold(self):
        import check_fa_ipairs_arguments as ipairs_scanner
        import check_fa_table_length as length_scanner
        import check_lua50_for_closures as closures
        self.assertEqual(closures.scan_path(MOD185 / 'lua/ui.lua'), [])
        for name in ('lua/ui.lua', 'lua/localization.lua'):
            source = read(MOD185, name)
            self.assertEqual(ipairs_scanner.scan_text(source), [], name)
            self.assertEqual(length_scanner.scan_text(source), [], name)
        ui = read(MOD185, 'lua/ui.lua')
        # E-45: the rows are taken into a local before ipairs.
        self.assertIn('        local entries=S.TrajectoryGroupRows(t)\n        for _,entry in ipairs(entries) do\n', ui)
        self.assertNotIn('ipairs(S.TrajectoryGroupRows(t))', ui)

    def test_the_page_layout_has_no_overlaps(self):
        import check_ui_layout as layout
        self.assertEqual(layout.check(MOD185 / 'lua/ui.lua'), [])
        ui = read(MOD185, 'lua/ui.lua')
        # The two sub-tab buttons end with the button under them (x 340).
        self.assertIn("Button(page,'trajectory_sub_points',222,238,46,", ui)
        self.assertIn("Button(page,'trajectory_sub_groups',272,238,68,", ui)
        self.assertIn("S.trajectoryAssignButton=Button(page,'trajectory_assign',220,286,120,", ui)


class NameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime, cls.L = localization()

    def words(self, language, kind):
        return list(self.L.names[language][kind].values())

    def test_the_approved_lists_word_for_word(self):
        self.assertEqual(self.words('ru', 'greek'), GREEK_RU)
        self.assertEqual(self.words('en', 'greek'), GREEK_EN)
        self.assertEqual(self.words('ru', 'surnames'), SURNAMES_RU)
        self.assertEqual(self.words('en', 'surnames'), SURNAMES_EN)
        self.assertEqual([w[0] for w in SURNAMES_EN], [chr(ord('A') + i) for i in range(26)], 'A to Z')

    def test_a_trajectory_is_a_letter_then_a_pair_then_a_lap(self):
        name = self.L.TrajectoryName
        self.assertEqual([name(i, 'ru') for i in range(1, 25)], GREEK_RU)
        self.assertEqual([name(i, 'en') for i in range(1, 25)], GREEK_EN)
        self.assertEqual(name(25, 'ru'), 'Альфа-Бета')
        self.assertEqual(name(25, 'en'), 'Alpha-Beta')
        self.assertEqual(name(48, 'ru'), 'Бета-Альфа')
        self.assertEqual(name(576, 'en'), 'Omega-Psi')
        pairs = [name(i, 'en') for i in range(25, 577)]
        self.assertEqual(len(set(pairs)), 552, 'every pair is distinct')
        self.assertTrue(all(p.split('-')[0] != p.split('-')[1] for p in pairs), 'no «Alpha-Alpha»')
        self.assertEqual(name(577, 'ru'), 'Альфа-25')
        self.assertEqual(name(577, 'en'), 'Alpha-25')

    def test_a_group_is_a_surname_then_a_lap(self):
        name = self.L.GroupName
        self.assertEqual([name(i, 'ru') for i in range(1, 27)], SURNAMES_RU)
        self.assertEqual([name(i, 'en') for i in range(1, 27)], SURNAMES_EN)
        self.assertEqual(name(27, 'ru'), 'Адамс-2')
        self.assertEqual(name(52, 'en'), 'Zane-2')
        self.assertEqual(name(53, 'en'), 'Adams-3')

    def test_a_value_that_is_not_an_id_is_shown_as_it_is(self):
        for fn in (self.L.TrajectoryName, self.L.GroupName):
            self.assertEqual(fn(None, 'ru'), '?')
            self.assertEqual(fn('x', 'en'), 'x')
            self.assertEqual(fn(0, 'ru'), '0')
            self.assertEqual(fn(-3, 'ru'), '-3')
            self.assertEqual(fn(1.5, 'en'), '1.5')
            self.assertEqual(fn('2', 'ru'), fn(2, 'ru'), 'a numeric string is the id')
        # Any language that is not Russian reads the English words.
        self.assertEqual(self.L.GroupName(1, 'us'), 'Adams')
        self.assertEqual(self.L.GroupName(1, None), 'Adams')
        self.assertEqual(self.L.GroupName(1, 'RU'), 'Адамс')

    def test_every_message_that_names_a_group_uses_the_name(self):
        message = self.L.Message
        table = self.runtime.table_from
        self.assertEqual(message(table({'key': 'opened', 'args': table([2])}), 'ru'),
                         'Открыта группа Браун. Составы можно менять без выключения.')
        self.assertEqual(message(table({'key': 'opened', 'args': table([2])}), 'en'),
                         'Opened group Brown. Edit compositions without disabling.')
        self.assertTrue(message(table({'key': 'configured_many', 'args': table([3, 2])}), 'en')
                        .startswith('Group Clark enabled: the main factory and 2 more'))
        self.assertEqual(message(table({'key': 'assigned', 'args': table([4])}), 'ru'),
                         'Завод назначен главным в группе Дэвис.')
        self.assertEqual(message(table({'key': 'assigned', 'args': table([4])}), 'en'),
                         'The factory is now the main one of group Davis.')
        # The summary line of «Сбор».
        summary = self.L.Summary(table({'id': 5, 'state': 'running', 'plans': table([]), 'items': table([])}), 'ru')
        self.assertIn('Группа Эванс:', str(summary))

    def test_ru_and_en_say_the_same_words(self):
        text = self.L.Text
        for key, ru, en in (('trajectory_sub_groups', 'Назначены', 'Assigned'),
                            ('trajectory_sub_groups_short', 'Назначены', 'Assigned'),
                            ('trajectory_sub_points_short', 'Точки', 'Points'),
                            ('trajectory_assign', 'Назначить', 'Assign'),
                            ('trajectory_unassign', 'Снять', 'Unassign'),
                            ('trajectory_assign_name', 'Назначить Браун', 'Assign Brown'),
                            ('trajectory_unassign_name', 'Снять Браун', 'Unassign Brown'),
                            ('trajectory_group_row_on', '[x] Браун', '[x] Brown'),
                            ('trajectory_group_row_off', '[ ] Браун', '[ ] Brown'),
                            ('group_badge', '[Альфа]', '[Alpha]'),
                            ('trajectory_list_title', 'Траектория Альфа', 'Trajectory Alpha'),
                            ('trajectory_list_linked', '<-> соединена с Альфа', '<-> joined with Alpha'),
                            ('factory_strip_group_title', 'Группа Браун', 'Group Brown')):
            for language, expected in (('ru', ru), ('en', en)):
                arg = 'Браун' if language == 'ru' else 'Brown'
                if key in ('group_badge', 'trajectory_list_title', 'trajectory_list_linked'):
                    arg = 'Альфа' if language == 'ru' else 'Alpha'
                args = self.runtime.table_from([arg]) if '%s' in str(self.L[language][key]) else None
                self.assertEqual(str(text(key, args, language)), expected, (key, language))


class PanelSourceTests(unittest.TestCase):
    def setUp(self):
        self.ui = read(MOD185, 'lua/ui.lua')

    def test_the_badge_is_the_first_switched_on_trajectory_that_lists_the_group(self):
        block = self.ui[self.ui.index('S.GroupTrajectory=function(groupId)'):self.ui.index('S.WithBadge=function')]
        self.assertIn("for _,t in ipairs((S.snapshot or {}).trajectories or {}) do\n        if t.enabled~=false then", block)
        self.assertIn('if tonumber(assigned)==wanted then return t end', block)
        self.assertIn("return t and T('group_badge',{S.TrajectoryName(t.id)}) or ''", block)

    def test_the_list_holds_every_group_assigned_first(self):
        block = self.ui[self.ui.index('S.TrajectoryGroupRows=function(t)'):self.ui.index('S.TrajectoryGroupChoice=function(t)')]
        self.assertIn('for _,groupId in ipairs(t and t.groups or {}) do', block)
        self.assertIn('rows[table.getn(rows)+1]={id=id,assigned=true,group=found}', block)
        self.assertIn('rows[table.getn(rows)+1]={id=id,assigned=false,group=g}', block)
        self.assertLess(block.index('assigned=true'), block.index('assigned=false'))
        render = self.ui[self.ui.index('        local entries=S.TrajectoryGroupRows(t)\n'):self.ui.index('        Rows(S.trajectoryGroupList,groups)\n')]
        self.assertIn("local row=T(entry.assigned and 'trajectory_group_row_on' or 'trajectory_group_row_off',{S.GroupName(entry.id)})", render)
        self.assertIn('if not entry.assigned then row=S.WithBadge(row,entry.id) end', render)
        self.assertIn("if table.getn(groups)==0 then groups[1]=T('no_groups') end", render)

    def test_the_button_acts_on_the_chosen_row_and_never_opens_the_group(self):
        block = self.ui[self.ui.index("S.trajectoryAssignButton=Button(page,'trajectory_assign'"):self.ui.index("        local page=S.pages.experimental")]
        self.assertIn("if not t then S.notice:SetText(T('trajectory_none')); return end", block)
        self.assertIn('local groupId,row=S.TrajectoryGroupChoice(t)', block)
        self.assertIn("if groupId==nil then S.notice:SetText(T('no_groups')); return end", block)
        self.assertIn("SendTrajectory('trajectory_assign',{id=t.id,groupId=groupId,value=not (entry and entry.assigned),", block)
        for banned in ('S.OpenGroup', 'SelectUnits', "Send('open'", 'group_open'):
            self.assertNotIn(banned, block, banned)
        # The caption and the hover title follow the chosen row.
        self.assertIn("caption=T(entry.assigned and 'trajectory_unassign_name' or 'trajectory_assign_name',{S.GroupName(groupId)})", self.ui)
        self.assertIn('S.trajectoryAssignButton.psgHelpTitle=caption', self.ui)
        self.assertIn('SubHidden(S.trajectoryAssignButton,pointsVisible or not t)', self.ui)

    def test_the_column_and_the_titles_read_names(self):
        self.assertIn("S.stripHeader.number:SetText(g and S.GroupName(g.id) or '–')", self.ui)
        self.assertIn("S.stripHeader.badge:SetText(g and S.GroupBadge(g.id) or '')", self.ui)
        self.assertIn("header.badge=RowText(header,'',3,17,STRIP.WIDTH-14,9)", self.ui)
        self.assertIn("title=title .. ' | ' .. S.WithBadge(S.GroupName(named),named) .. ' / F#' .. tostring(S.snapshot.entityId or '?')", self.ui)
        self.assertIn("cell.title:SetText(S.WithBadge(S.GroupName(g.id) .. ' | #' .. tostring(g.rootEntityId or '?')", self.ui)
        self.assertIn("local title=T('trajectory_list_title',{S.TrajectoryName(item.id)})", self.ui)
        self.assertIn("title=title..'  '..T('trajectory_list_linked',{S.TrajectoryName(t.id)})", self.ui)
        self.assertIn("named[table.getn(named)+1]=S.GroupName(groupId)", self.ui)
        for gone in ("' | G#' ..", "'Группа '..", "T('trajectory_group_row',", "tostring(g.id) or '–'"):
            self.assertNotIn(gone, self.ui, gone)

    def test_the_sim_still_gets_ids(self):
        self.assertIn("SendTrajectory('trajectory_assign',{id=t.id,groupId=groupId,", self.ui)
        self.assertIn("S.trajectoryGroupPick={trajectory=t.id,groupId=entry.id}", self.ui)
        self.assertNotIn("groupId=S.GroupName", self.ui)


class WordsAndManualTests(unittest.TestCase):
    def test_every_new_key_is_in_both_languages_and_before_the_return(self):
        text = read(MOD185, 'lua/localization.lua')
        end = text.rindex('\nreturn L')
        for key in NEW_KEYS + REWORDED_KEYS:
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
            self.assertLess(text.index(f'L.ru.{key}='), end, key)
        self.assertLess(text.index('L.names={'), text.index('function L.TrajectoryName('), 'M-7')
        self.assertLess(text.index('function L.GroupName('), end)

    def test_no_number_sign_is_left_for_a_group_or_a_trajectory(self):
        text = read(MOD185, 'lua/localization.lua')
        for gone in ("главным в группе #%s", "main one of group #%s", "'Траектория #%s'", "'Trajectory #%s'",
                     "соединена с #%s", "joined with #%s"):
            self.assertNotIn(gone, text, gone)
        self.assertIn("if message.key=='opened' or message.key=='configured_many' or message.key=='assigned' then args[1]=L.GroupName(args[1],language) end", text)
        self.assertIn("T('group',{L.GroupName(s.id,language),T('state_' .. s.state)})", text)

    def test_the_lists_live_outside_the_string_dictionaries(self):
        _, L = localization()
        for language in ('ru', 'en'):
            for key, value in L[language].items():
                self.assertIsInstance(value, str, (language, key))
        self.assertIsNotNone(L.names)

    def test_the_manual_describes_the_names_and_the_list(self):
        readme = read(MOD185, 'README.md')
        for phrase in ('**Имена вместо номеров.**', 'греческими буквами', 'английские фамилии', '«Адамс-2»',
                       'В `game.log`\nпо-прежнему пишутся номера', '«Браун [Альфа]»',
                       '**Колонка заводов слева от панели.**', 'сверху имя группы и под ним в скобках её траектория',
                       '**Группы на траектории.**', '«Назначить Кларк» или «Снять Браун»',
                       'выделение на карте не\n  меняется', '«Траектория» → «Назначены»'):
            self.assertIn(phrase, readme, phrase)
        for gone in ('«Группы» колонка', 'сверху номер группы', 'клик по номеру', 'G#'):
            self.assertNotIn(gone, readme, gone)

    def test_the_card_did_not_change_except_the_identity(self):
        before = read(MOD184, 'mod_info.lua').replace('184', '185')
        self.assertEqual(before, read(MOD185, 'mod_info.lua'))


if __name__ == '__main__':
    unittest.main()
