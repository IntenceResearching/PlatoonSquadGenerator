"""Source checks for the v184 candidate: the factory column left of the panel.

The behaviour of the column is checked on the Maui stubs in
``test_v184_render``; this module reads the overlay itself and holds the rules
that a mock cannot see:

1. the overlay identity (uid/version 184, the composition alias);
2. only the panel, its words, the manual and the identity differ from v183 --
   the sim (`runtime.lua`) differs in the alias line alone;
3. the engine's limits: FAF's 32-upvalue compiler limit on `Create` (E-21,
   the column's constants are one table on `S`, not ten locals), Lua 5.0
   compiles the panel and its words, the pooled cells read a copy of the loop
   index (E-43, `tools/check_lua50_for_closures.py`), no `ipairs(f())` (E-45),
   no array mixes the library and index growth (E-47), and the page layout is
   still free of overlaps (`tools/check_ui_layout.py`);
4. the column's own rules in the source: a cell click is `SelectUnits` and
   nothing else, the column is drawn from `S.Render` on every tab, `OnDestroy`
   drops every reference, the «Группы» list of «Траектория» has the click
   that drives the column, and every new key is in both languages;
5. the manual tells the player about the column.

These remain mock/source checks: the column has not yet been seen in a FAF game.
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

MOD184 = ROOT / 'experiments/rally-184/PlatoonSquadGenerator'
MOD183 = ROOT / 'experiments/rally-183/PlatoonSquadGenerator'
LUA50 = os.environ.get('LUA50')

NEW_KEYS = ('factory_strip_group', 'factory_strip_group_title', 'tip_factory_strip_group',
            'factory_strip', 'tip_factory_strip', 'trajectory_group_row_detail')


def read(mod, name):
    return (mod / name).read_text(encoding='utf-8')


class IdentityTests(unittest.TestCase):
    def test_the_overlay_is_v184(self):
        info = read(MOD184, 'mod_info.lua')
        self.assertIn('uid = "platoon_squad_generator_184"', info)
        self.assertIn('version = 184', info)
        self.assertIn("rawget(_G,'PSGComposition184')", read(MOD184, 'lua/runtime.lua'))
        self.assertNotIn('PSGComposition183', read(MOD184, 'lua/runtime.lua'))

    def test_only_the_panel_its_words_the_manual_and_the_identity_differ_from_v183(self):
        changed = []
        for path in sorted(MOD184.rglob('*')):
            if path.is_file():
                other = MOD183 / path.relative_to(MOD184)
                self.assertTrue(other.exists(), f'{path} is new to v184')
                if not filecmp.cmp(path, other, shallow=False):
                    changed.append(str(path.relative_to(MOD184)))
        self.assertEqual(changed, ['README.md', 'lua/localization.lua', 'lua/runtime.lua', 'lua/ui.lua', 'mod_info.lua'])
        for path in sorted(MOD183.rglob('*')):
            if path.is_file():
                self.assertTrue((MOD184 / path.relative_to(MOD183)).exists(), f'{path} is gone from v184')

    def test_the_sim_differs_in_the_alias_line_alone(self):
        before = read(MOD183, 'lua/runtime.lua').splitlines()
        after = read(MOD184, 'lua/runtime.lua').splitlines()
        self.assertEqual(len(before), len(after))
        diff = [(a, b) for a, b in zip(before, after) if a != b]
        self.assertEqual(len(diff), 1, diff)
        self.assertEqual(diff[0][0].replace('183', '184'), diff[0][1])


class EngineLimitTests(unittest.TestCase):
    def test_create_stays_under_the_32_upvalue_limit(self):
        import check_lua51_upvalues as scanner
        self.assertEqual(scanner.check_file(MOD184 / 'lua/ui.lua'), [])
        ui = read(MOD184, 'lua/ui.lua')
        # The constants are one table on S (already an upvalue of Create), and
        # Create takes one local alias of it.
        self.assertIn("S.Strip={WIDTH=56,GAP=4,CELLS=6,CELL=44,STEP=48,HEADER_TOP=8,HEADER_HEIGHT=30,CELLS_TOP=46,", ui)
        self.assertIn("    FRAME_ROOT='ff469eae',FRAME_HELPER='ff273342'}", ui)
        self.assertIn('    local STRIP=S.Strip\n', ui)
        self.assertNotIn('local STRIP_WIDTH', ui)
        self.assertLess(ui.index('S.Strip={'), ui.index('function Create(metadata)'), 'M-7: constants before their users')

    @unittest.skipUnless(LUA50, 'LUA50 is not set')
    def test_the_panel_and_its_words_compile_under_lua_5_0(self):
        for name in ('lua/ui.lua', 'lua/localization.lua'):
            script = ('local f,err=loadfile(%r); if not f then io.stderr:write(err); os.exit(1) end'
                      % str(MOD184 / name))
            result = subprocess.run([LUA50, '-e', script], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, name + ': ' + result.stderr)

    def test_the_pooled_cells_read_a_copy_of_the_loop_index(self):
        import check_lua50_for_closures as scanner
        self.assertEqual(scanner.scan_path(MOD184 / 'lua/ui.lua'), [])
        ui = read(MOD184, 'lua/ui.lua')
        self.assertIn('    for index=1,STRIP.CELLS do\n'
                      '        -- E-43: the handlers read the copy made in their own iteration.\n'
                      '        local slot=index\n', ui)
        self.assertIn("cell.button=FlatRow(strip,'factory_strip_'..slot,6,STRIP.CELLS_TOP+(slot-1)*STRIP.STEP,STRIP.CELL,STRIP.CELL,function()", ui)
        self.assertIn('        S.stripCells[slot]=cell\n', ui)

    def test_the_array_and_ipairs_rules_hold(self):
        import check_fa_ipairs_arguments as ipairs_scanner
        import check_fa_table_length as length_scanner
        for name in ('lua/ui.lua', 'lua/localization.lua'):
            source = read(MOD184, name)
            self.assertEqual(ipairs_scanner.scan_text(source), [], name)
            self.assertEqual(length_scanner.scan_text(source), [], name)

    def test_the_page_layout_has_no_overlaps(self):
        import check_ui_layout as layout
        self.assertEqual(layout.check(MOD184 / 'lua/ui.lua'), [])


class ColumnSourceTests(unittest.TestCase):
    def setUp(self):
        self.ui = read(MOD184, 'lua/ui.lua')

    def test_a_cell_click_is_a_native_selection_and_nothing_else(self):
        cell = self.ui[self.ui.index("cell.button=FlatRow(strip,'factory_strip_'..slot"):self.ui.index("cell.button.psgName='factory_strip_'..slot")]
        self.assertIn("local u=f and ResolveEntity(f.entityId)", cell)
        self.assertIn("if not u or u:IsDead() or u:GetArmy()~=GetFocusArmy() then S.notice:SetText(T('group_unavailable')); return end", cell)
        self.assertIn('SelectUnits({u})', cell)
        for banned in ('Send(', 'SimCallback', 'IssueUnitCommand', 'IssueGuard', 'IssueBuildFactory', 'S.OpenGroup'):
            self.assertNotIn(banned, cell, banned)

    def test_the_column_is_drawn_from_render_on_every_tab(self):
        self.assertIn("        elseif S.tab=='experimental' then S.Diagnostics.Pcall(S.RenderExperimental) end\n"
                      "        -- v184: the factory column reads the tab and the chosen trajectory row above.\n"
                      "        S.Diagnostics.Pcall(S.RenderFactoryStrip)\n", self.ui)
        self.assertIn('    S.RenderFactoryStrip=function()\n', self.ui)
        self.assertIn('        TreeVisible(strip,not S.panel:IsHidden())\n', self.ui)
        # A Group under the panel: TreeVisible(S.panel, …) hides it with the panel.
        self.assertIn('    local strip=S.Group(S.panel); Size(strip,STRIP.WIDTH,500)\n', self.ui)
        self.assertIn('    strip.Left:Set(function() return S.panel.Left()-S.Layout.ScaleNumber(stripSpan) end)\n', self.ui)
        # The panel reserves the column's room on both sides of the button.
        self.assertIn('            return visibility.Right()+S.Layout.ScaleNumber(4)+reserve\n', self.ui)
        self.assertIn('        return math.max(frame.Left()+reserve,bx-S.panel.Width()-S.Layout.ScaleNumber(4))\n', self.ui)
        self.assertIn('        if S.stripAccent then S.stripAccent:SetSolidColor(accent) end\n', self.ui)

    def test_which_group_the_column_shows(self):
        self.assertIn("        if S.tab=='trajectory' and S.trajectorySub=='groups' then\n"
                      "            local chosen=S.TrajectoryGroupChoice(TrajectorySelected())\n", self.ui)
        self.assertIn('    S.TrajectoryGroupChoice=function(t)\n', self.ui)
        self.assertIn("        S.trajectoryGroupList.OnClick=function(self,row)\n", self.ui)
        self.assertIn("            S.trajectoryGroupPick={trajectory=t.id,groupId=groupId}\n", self.ui)
        self.assertIn("            local groupId=list[(tonumber(row) or 0)+1]\n", self.ui)
        self.assertIn("        if S.stripGroupId~=groupId then S.stripGroupId=groupId; S.stripOffset=0 end\n", self.ui)
        self.assertIn("        S.stripHeader.number:SetText(g and tostring(g.id) or '–')\n", self.ui)
        # The row of the list names the group's main factory and its count.
        self.assertIn("row=row..' · '..T('trajectory_group_row_detail',{tostring(g.rootTier or '?'),", self.ui)

    def test_the_wheel_slides_a_window_that_ends_on_the_last_factory(self):
        self.assertIn("            local last=math.max(0,table.getn(S.stripFactories or {})-STRIP.CELLS)\n", self.ui)
        self.assertIn("        S.stripOffset=math.max(0,math.min(math.max(0,total-STRIP.CELLS),S.stripOffset or 0))\n", self.ui)
        self.assertIn("        local more=total>STRIP.CELLS\n", self.ui)

    def test_on_destroy_drops_every_reference(self):
        destroy = [line for line in self.ui.splitlines() if line.strip().startswith('S.panel.OnDestroy=function()')]
        self.assertEqual(len(destroy), 1)
        for text in ('S.factoryStrip=nil', 'S.stripHeader=nil', 'S.stripCells={}', 'S.stripPage=nil',
                     'S.stripAccent=nil', 'S.stripFactories={}', 'S.stripGroupId=nil', 'S.stripOffset=0',
                     'S.trajectoryGroupPick=nil'):
            self.assertIn(text, destroy[0], text)

    def test_every_control_of_the_column_has_a_hover(self):
        self.assertIn("    Help(header,'factory_strip_group',function()\n", self.ui)
        self.assertIn("        Help(cell.button,'factory_strip',function()\n", self.ui)

    def test_the_layout_checker_is_not_fooled_by_the_caption(self):
        # `SetText(paged …)` once matched the checker's `Text(page` pattern and
        # broke it; the caption flag is named so that it cannot.
        self.assertNotIn('SetText(paged', self.ui)


class WordsAndManualTests(unittest.TestCase):
    def test_every_new_key_is_in_both_languages(self):
        text = read(MOD184, 'lua/localization.lua')
        for key in NEW_KEYS:
            self.assertEqual(len(re.findall(rf'L\.ru\.{key}=', text)), 1, key)
            self.assertEqual(len(re.findall(rf'L\.en\.{key}=', text)), 1, key)
        self.assertEqual(text.count("L.ru.tip_trajectory_group_list="), 1)
        self.assertIn('Клик по строке показывает заводы этой группы в колонке слева от панели.', text)
        self.assertIn('Клик выделяет завод на карте; колесо листает, если заводов больше шести.', text)
        self.assertLess(text.index("L.ru.factory_strip_group="), text.rindex('\nreturn L'))

    def test_the_manual_describes_the_column(self):
        readme = read(MOD184, 'README.md')
        self.assertIn('**Колонка заводов слева от панели.**', readme)
        for phrase in ('сверху номер группы', 'Клик по иконке выделяет', 'колесо мыши листает',
                       '«Траектория» →\n«Группы»', 'клик по номеру над колонкой открывает эту группу'):
            self.assertIn(phrase, readme, phrase)
        self.assertLess(readme.index('**Колонка заводов слева от панели.**'), readme.index('## 4. «Контроль»'))


if __name__ == '__main__':
    unittest.main()
