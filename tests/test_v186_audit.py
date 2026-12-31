"""Source checks for the v186 candidate: the trajectory column, nothing of ours in a cinematic.

The behaviour is checked on the Maui stubs in ``test_v186_render``; this module
reads the overlay itself and holds the rules that a mock cannot see:

1. the overlay identity (uid/version 186, the composition alias);
2. what differs from v185: the panel, its words, the manual, the identity --
   and one new file, ``hook/lua/ui/game/gamemain.lua`` (the first overlay of
   that hook since the v82 baseline); the sim (`runtime.lua`) differs in the
   alias line alone;
3. the engine's limits: FAF's 32-upvalue compiler limit on `Create` (E-21: the
   new helpers hang on `S`), Lua 5.0 compiles the panel, its words and the hook,
   the loop-variable copies (E-43), no `ipairs(f())` (E-45), no array mixes the
   library and index growth (E-47), the page layout is free of overlaps;
4. the hook: it keeps the v82 `CreateUI` behaviour word for word, wraps
   `HideGameUI` around the original, reads gamemain's own `gameUIHidden` after
   the original ran, never acts before the panel exists, and warns once;
5. the panel's own rules in the source: the worldview handler gives the map
   back to the game first thing while hidden, the map drawer and the counters
   paint nothing while hidden, the toggle refuses while hidden, the column only
   ever calls `SelectUnits` (never `Send`), the panel reserves room on both
   sides, `SetGameplayVisible` is a wrapped top-level entry;
6. the words: every new key in both languages and before the return, the code
   is a pure function of the id and the same under Lua 5.0, no version or log
   marker in a player text;
7. the manual tells the player about the column and the cinematic.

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

MOD186 = ROOT / 'experiments/rally-186/PlatoonSquadGenerator'
MOD185 = ROOT / 'experiments/rally-185/PlatoonSquadGenerator'
BASELINE = ROOT / 'mods/current/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')

NEW_KEYS = ('trajectory_column_head', 'tip_trajectory_column_head', 'trajectory_column',
            'tip_trajectory_column', 'trajectory_column_empty')


def read(mod, name):
    return (mod / name).read_text(encoding='utf-8')


class IdentityTests(unittest.TestCase):
    def test_the_overlay_is_v186(self):
        info = read(MOD186, 'mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_186"', info)
        self.assertIn('version = 186', info)
        self.assertIn("rawget(_G,'PSGComposition186')", read(MOD186, 'lua/runtime.lua'))
        self.assertNotIn('PSGComposition185', read(MOD186, 'lua/runtime.lua'))

    def test_what_differs_from_v185(self):
        changed, new = [], []
        for path in sorted(MOD186.rglob('*')):
            if path.is_file():
                other = MOD185 / path.relative_to(MOD186)
                if not other.exists():
                    new.append(str(path.relative_to(MOD186)))
                elif not filecmp.cmp(path, other, shallow=False):
                    changed.append(str(path.relative_to(MOD186)))
        self.assertEqual(changed, ['README.md', 'lua/localization.lua', 'lua/runtime.lua', 'lua/ui.lua', 'mod_info.lua'])
        self.assertEqual(new, ['hook/lua/ui/game/gamemain.lua'])
        for path in sorted(MOD185.rglob('*')):
            if path.is_file():
                self.assertTrue((MOD186 / path.relative_to(MOD185)).exists(), f'{path} is gone from v186')

    def test_the_sim_differs_in_the_alias_line_alone(self):
        before = read(MOD185, 'lua/runtime.lua').splitlines()
        after = read(MOD186, 'lua/runtime.lua').splitlines()
        self.assertEqual(len(before), len(after))
        diff = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(len(diff), 1, diff)
        self.assertEqual(diff[0][0].replace('185', '186'), diff[0][1])
        self.assertTrue(filecmp.cmp(MOD186 / 'lua/trajectory.lua', MOD185 / 'lua/trajectory.lua', shallow=False))

    def test_the_card_did_not_change_except_the_identity(self):
        before = read(MOD185, 'mod_info.lua').replace('185', '186')
        self.assertEqual(before, read(MOD186, 'mod_info.lua'))


class EngineLimitTests(unittest.TestCase):
    def test_create_stays_under_the_32_upvalue_limit(self):
        import check_lua51_upvalues as scanner
        self.assertEqual(scanner.check_file(MOD186 / 'lua/ui.lua'), [])
        ui = read(MOD186, 'lua/ui.lua')
        # The new helpers hang on S (already an upvalue of Create) and stand
        # before Create (M-7); the counters painter is shared by ApplyData and
        # SetGameplayVisible without a new upvalue.
        for name in ('S.TrajectoryCode=function(id) return S.L.TrajectoryCode(id) end',
                     'S.PaintCounters=function(counters,army)'):
            self.assertIn(name, ui, name)
            self.assertLess(ui.index(name), ui.index('function Create(metadata)'), name)
        self.assertNotIn('local function PaintCounters', ui)
        self.assertNotIn('local function TrajectoryCode', ui)

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_panel_its_words_and_the_hook_compile_under_lua_5_0(self):
        for name in ('lua/ui.lua', 'lua/localization.lua', 'hook/lua/ui/game/gamemain.lua'):
            script = ('local f,err=loadfile(%r); if not f then io.stderr:write(err); os.exit(1) end'
                      % str(MOD186 / name))
            result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + ': ' + result.stderr)

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_codes_are_the_same_under_lua_5_0(self):
        script = r"""
          local L=dofile(%r)
          local out={}
          for _,id in ipairs({1,2,4,24,25,26,576,577}) do out[table.getn(out)+1]=L.TrajectoryCode(id) end
          out[table.getn(out)+1]=L.TrajectoryCode(nil)..'/'..L.TrajectoryCode('x')..'/'..L.TrajectoryCode(0)..'/'..L.TrajectoryCode(1.5)
          out[table.getn(out)+1]=L.Text('trajectory_column_empty',{L.TrajectoryName(2,'ru')},'ru')
          io.write(table.concat(out,'|'))
        """ % str(MOD186 / 'lua/localization.lua')
        result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.split('|'), [
            'A-1', 'B-2', 'D-4', 'O-24', 'A-25', 'A-26', 'O-576', 'A-577', '?/x/0/1.5', 'У траектории Бета нет групп.'])

    def test_the_loop_variable_copies_and_the_array_rules_hold(self):
        import check_fa_ipairs_arguments as ipairs_scanner
        import check_fa_table_length as length_scanner
        import check_lua50_for_closures as closures
        self.assertEqual(closures.scan_path(MOD186 / 'lua/ui.lua'), [])
        for name in ('lua/ui.lua', 'lua/localization.lua', 'hook/lua/ui/game/gamemain.lua'):
            source = read(MOD186, name)
            self.assertEqual(ipairs_scanner.scan_text(source), [], name)
            self.assertEqual(length_scanner.scan_text(source), [], name)
        ui = read(MOD186, 'lua/ui.lua')
        # E-43: the cells read the copy made in their own iteration.
        self.assertIn("        local slot=index\n        local cell={}\n        cell.button=FlatRow(column,'trajectory_column_'..slot,", ui)

    def test_the_page_layout_has_no_overlaps(self):
        import check_ui_layout as layout
        self.assertEqual(layout.check(MOD186 / 'lua/ui.lua'), [])


class HookTests(unittest.TestCase):
    def setUp(self):
        self.hook = read(MOD186, 'hook/lua/ui/game/gamemain.lua')
        self.baseline = read(BASELINE, 'hook/lua/ui/game/gamemain.lua')

    def test_the_create_ui_behaviour_of_the_baseline_is_kept(self):
        for line in ("local previous=CreateUI", "function CreateUI(isReplay)", "previous(isReplay)",
                     "if isReplay then return end",
                     "string.find(mod.uid,'^platoon_squad_generator_%d+$')",
                     "local ok,err=pcall(function() import(mod.location .. '/lua/ui.lua').Create(mod) end)",
                     "WARN('[PSG_PLAYTEST] ui_failed: ' .. tostring(err))"):
            self.assertIn(line, self.baseline, line)
            self.assertIn(line, self.hook, line)
        self.assertNotIn('HideGameUI', self.baseline, 'v86..v185 shipped the baseline hook untouched')

    def test_hide_game_ui_is_wrapped_around_the_original(self):
        block = self.hook[self.hook.index('local previousHide=HideGameUI'):]
        self.assertIn('function HideGameUI(state)', block)
        self.assertLess(block.index('if previousHide then previousHide(state) end'), block.index('SetGameplayVisible('))
        self.assertIn("SetGameplayVisible(gameUIHidden~=true)", block)
        self.assertIn('if not created then return end', block)
        self.assertIn("if ok then created=true else WARN('[PSG_PLAYTEST] ui_failed: '", self.hook)
        self.assertIn("if not ok and not warned then", block)
        self.assertIn("WARN('[PSG_PLAYTEST] ui_visibility_failed: ' .. tostring(err))", block)
        # Nothing else of the game is touched: no NISMode, no gameUIHidden write.
        self.assertNotIn('function NISMode', self.hook)
        self.assertNotIn('gameUIHidden=', self.hook.replace('gameUIHidden~=', ''))
        self.assertEqual(self.hook.count('function HideGameUI'), 1)
        self.assertEqual(self.hook.count('function CreateUI'), 1)


class PanelSourceTests(unittest.TestCase):
    def setUp(self):
        self.ui = read(MOD186, 'lua/ui.lua')

    def test_the_map_is_the_games_first_thing_while_hidden(self):
        handler = self.ui[self.ui.index('            view.HandleEvent=function(self,event)\n'):]
        handler = handler[:handler.index("if S.armed=='trajectory_point_add' and event.Type=='KeyDown'")]
        self.assertIn('if S.gameplayHidden then return previous(self,event) end', handler)
        draw = self.ui[self.ui.index('local function DrawMap(changedOnly)'):self.ui.index('local function AllyRallies')]
        self.assertIn('    if S.gameplayHidden then\n        S.mapSignature=nil\n'
                      '        if layer.scene then D.Pcall(layer.Update,layer,nil,GetFocusArmy()) end\n'
                      '        return\n    end', draw)
        self.assertLess(draw.index('if S.gameplayHidden then'), draw.index('local started=false'))
        self.assertIn("data=S.gameplayHidden and {} or (counters or {})", self.ui)
        self.assertIn('    S.lastCounters=data.counters or {}\n    S.PaintCounters(S.lastCounters,army)\n', self.ui)

    def test_set_gameplay_visible_hides_everything_and_restores_what_was_open(self):
        block = self.ui[self.ui.index('S.SetGameplayVisible=function(visible)'):self.ui.index('local hiddenNow=false')]
        for line in ('if S.gameplayHidden==hide then return end',
                     'S.panelOpenBeforeHide=not S.panel:IsHidden()',
                     'S.armed=false; S.armedExtra=nil; S.dragPoint=false; S.swallowed=false',
                     'if S.LeaveTrajectoryPointMode then S.LeaveTrajectoryPointMode() end',
                     'if S.EndTrajectoryPointMode then S.Diagnostics.Pcall(S.EndTrajectoryPointMode) end',
                     'if S.CancelZoneDraw and (S.zoneDrag or zoneDrawArmed) then S.Diagnostics.Pcall(S.CancelZoneDraw) end',
                     'if S.Tooltip then S.Tooltip.DestroyMouseoverDisplay() end',
                     'TreeVisible(S.panel,false); TreeVisible(visibility,false)',
                     'TreeVisible(visibility,true)',
                     'if S.panelOpenBeforeHide then TreeVisible(S.panel,true) end',
                     'S.mapSignature=nil; DrawMap()',
                     'S.Diagnostics.Pcall(S.PaintCounters,S.lastCounters or {},S.dataArmy or GetFocusArmy())',
                     "LOG('[PSG_PLAYTEST_UI] gameplay_hidden panel_open='",
                     "LOG('[PSG_PLAYTEST_UI] gameplay_shown panel_open='"):
            self.assertIn(line, block, line)
        # The toggle refuses while hidden; the module entry is wrapped.
        self.assertIn("        if S.gameplayHidden then return end\n        S.armed=false; S.confirmIdleRetryGroup=false; S.Tooltip.DestroyMouseoverDisplay()", self.ui)
        self.assertIn('function SetGameplayVisible(visible)\n    if S.panel and S.SetGameplayVisible then S.SetGameplayVisible(visible and true or false) end\nend', self.ui)
        self.assertIn("SetGameplayVisible=D.Wrap('ui.SetGameplayVisible',SetGameplayVisible)", self.ui)
        # The game's flag is read once at creation, under pcall.
        start = self.ui[self.ui.index('local hiddenNow=false'):self.ui.index('if hiddenNow then S.SetGameplayVisible(false) end')]
        self.assertIn("local gamemain=import('/lua/ui/game/gamemain.lua')", start)
        self.assertIn('if gamemain.gameUIHidden==true then hiddenNow=true end', start)
        self.assertIn('if callable(gamemain.IsNISMode) and gamemain.IsNISMode()==true then hiddenNow=true end', start)
        # OnDestroy forgets the state like everything else.
        self.assertIn('S.gameplayHidden=false; S.panelOpenBeforeHide=false end', self.ui)

    def test_the_column_is_a_viewer(self):
        block = self.ui[self.ui.index('    local column=S.Group(S.panel); Size(column,STRIP.WIDTH,500)'):
                        self.ui.index('    local function TogglePower()')]
        self.assertEqual(block.count('SelectUnits('), 2, 'one cell, one head')
        for banned in ('Send(', 'SendTrajectory(', 'SendExperimental(', 'S.OpenGroup', 'ShowTab('):
            self.assertNotIn(banned, block, banned)
        self.assertIn("FlatRow(column,'trajectory_column_head',4,STRIP.HEADER_TOP,STRIP.WIDTH-8,STRIP.HEADER_HEIGHT,", block)
        self.assertIn("columnHead.code=RowText(columnHead,'',3,3,STRIP.WIDTH-14,11)", block)
        self.assertIn("columnHead.name=RowText(columnHead,'',3,17,STRIP.WIDTH-14,9)", block)
        self.assertIn("if not u or u:IsDead() or u:GetArmy()~=GetFocusArmy() then S.notice:SetText(T('group_unavailable')); return end", block)
        render = self.ui[self.ui.index('S.RenderTrajectoryColumn=function()'):self.ui.index('local function SendTrajectory(action,extra,point)')]
        self.assertIn("S.columnHeader.code:SetText(t and S.TrajectoryCode(t.id) or '–')", render)
        self.assertIn("S.columnHeader.name:SetText(t and S.TrajectoryName(t.id) or '')", render)
        self.assertIn('cell.button:SetSolidColor(g.rootLost and FUTURE_FRAME or STRIP.FRAME_ROOT)', render)
        self.assertIn('TreeVisible(column,not S.panel:IsHidden())', render)
        self.assertIn('S.ColumnTrajectory=function() return TrajectorySelected() end', self.ui)
        self.assertIn('S.Diagnostics.Pcall(S.RenderTrajectoryColumn)', self.ui)
        self.assertIn('if S.columnAccent then S.columnAccent:SetSolidColor(accent) end', self.ui)

    def test_the_panel_reserves_room_on_both_sides(self):
        self.assertIn('return math.max(frame.Left()+reserve,bx-S.panel.Width()-S.Layout.ScaleNumber(4)-reserve)', self.ui)
        self.assertIn('return visibility.Right()+S.Layout.ScaleNumber(4)+reserve', self.ui)
        self.assertIn('return math.min(S.panel.Right()+S.Layout.ScaleNumber(STRIP.GAP),frame.Right()-S.Layout.ScaleNumber(STRIP.WIDTH))', self.ui)


class WordsAndManualTests(unittest.TestCase):
    def test_every_new_key_is_in_both_languages_and_before_the_return(self):
        text = read(MOD186, 'lua/localization.lua')
        end = text.rindex('\nreturn L')
        for key in NEW_KEYS:
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
            self.assertLess(text.index(f'L.ru.{key}='), end, key)
        self.assertLess(text.index('function L.TrajectoryName('), text.index('function L.TrajectoryCode('), 'M-7')
        self.assertLess(text.index('function L.TrajectoryCode('), end)
        self.assertIn("return string.sub(L.TrajectoryName(whole,'en'),1,1)..'-'..tostring(whole)", text)

    def test_the_code_is_the_same_two_characters_in_both_languages(self):
        import fa_lua
        runtime = fa_lua.FaLuaRuntime()
        L = runtime.execute(read(MOD186, 'lua/localization.lua'))
        self.assertEqual([L.TrajectoryCode(i) for i in (1, 4, 24, 25, 577)], ['A-1', 'D-4', 'O-24', 'A-25', 'A-577'])
        self.assertEqual(L.TrajectoryCode(None), '?')
        self.assertEqual(L.TrajectoryCode('x'), 'x')
        self.assertEqual(L.TrajectoryName(4, 'ru'), 'Дельта')
        self.assertEqual(L.TrajectoryName(4, 'en'), 'Delta')
        for key in NEW_KEYS:
            ru, en = L['ru'][key], L['en'][key]
            self.assertTrue(ru and en, key)
            self.assertFalse(re.search(r'\bv\d{2,4}\b', ru + en), key)
            self.assertFalse(re.search(r'[А-Яа-яЁё]', en), key)
        self.assertIn('A-1 — Альфа', L['ru']['tip_trajectory_column_head'])
        self.assertIn('A-1 is Alpha', L['en']['tip_trajectory_column_head'])

    def test_the_manual_describes_the_column_and_the_cinematic(self):
        readme = read(MOD186, 'README.md')
        for phrase in ('**Колонка траектории справа от панели.**', '«A-1» это Альфа', 'основной завод, по порядку\nназначения',
                       'Колонка только показывает', '«Траектория» → «Назначены»',
                       '**Ролики и скрытый интерфейс.**', 'кнопка «Squad Manager»', 'панель с обеими колонками',
                       'нажать на них нельзя', 'панель — только если была открыта'):
            self.assertIn(phrase, readme, phrase)
        for gone in ('v186', 'v185', 'исправлен', 'fix', 'NIS', 'HideGameUI'):
            self.assertNotIn(gone, readme, gone)


if __name__ == '__main__':
    unittest.main()
