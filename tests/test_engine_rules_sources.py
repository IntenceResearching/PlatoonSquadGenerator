"""Правила E-41…E-46 должны оставаться привязанными к исходникам движка и логам.

Проверки здесь статические: они не запускают Lua и не требуют игры. Цель —
не дать правилу «движок это стоковая 5.0» вернуться в документацию и не дать
исследовательской записке потерять ссылки на источники.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / 'docs' / 'ENGINE-RULES.md'
RESEARCH = ROOT / 'docs' / 'research' / 'FAF-LUA-ENGINE.md'
GUARD = ROOT / 'tests' / 'test_lua50_compatibility.py'


class EngineRuleSourcesTests(unittest.TestCase):
    def test_rule_42_exists_and_names_the_engine(self):
        text = RULES.read_text(encoding='utf-8')
        self.assertIn('| E-42 |', text)
        card = text.split('### E-42.', 1)
        self.assertEqual(len(card), 2, 'E-42 должен иметь отдельную карточку')
        card = card[1].split('### ', 1)[0]
        for needle in ('LuaPlus', '5.01', '1081'):
            self.assertIn(needle, card)

    def test_rule_42_distinguishes_comment_from_length(self):
        text = RULES.read_text(encoding='utf-8')
        card = text.split('### E-42.', 1)[1].split('### ', 1)[0]
        self.assertIn('комментарий до конца строки', card)
        self.assertIn('XOR', card)
        self.assertIn('math.pow', card)

    def test_rule_41_points_to_the_engine_sources(self):
        text = RULES.read_text(encoding='utf-8')
        card = text.split('### E-41.', 1)
        self.assertEqual(len(card), 2, 'E-41 должен иметь отдельную карточку')
        card = card[1].split('### ', 1)[0]
        self.assertIn('FAForever/lua-lang', card)
        self.assertIn('engine/Library.lua', card)

    def test_rule_43_is_tied_to_the_game_log_and_the_guard(self):
        text = RULES.read_text(encoding='utf-8')
        self.assertIn('| E-43 |', text)
        card = text.split('### E-43.', 1)
        self.assertEqual(len(card), 2, 'E-43 должен иметь отдельную карточку')
        card = card[1].split('### ', 1)[0]
        for needle in ('game_28338422', 'tools/check_lua50_for_closures.py',
                       'FAForever/lua-lang', 'lparser.c'):
            self.assertIn(needle, card)
        row = [line for line in text.splitlines() if line.startswith('| E-43 |')]
        self.assertEqual(len(row), 1)
        self.assertIn('| **A** |', row[0], 'E-43 подтверждено игровым логом')

    def test_rule_44_points_to_the_fa_callers(self):
        text = RULES.read_text(encoding='utf-8')
        self.assertIn('| E-44 |', text)
        card = text.split('### E-44.', 1)
        self.assertEqual(len(card), 2, 'E-44 должен иметь отдельную карточку')
        card = card[1].split('### ', 1)[0]
        for needle in ('engine/Sim.lua', 'ScenarioFramework.lua', 'ScenarioUtilities.lua',
                       'SimUtils.lua', 'game_28338422', 'pickupTarget', 'A-src'):
            self.assertIn(needle, card)
        self.assertIn('GetUnitsInRect', card)

    def test_rule_45_is_tied_to_the_engine_ipairs_the_log_and_the_guard(self):
        text = RULES.read_text(encoding='utf-8')
        self.assertIn('| E-45 |', text)
        card = text.split('### E-45.', 1)
        self.assertEqual(len(card), 2, 'E-45 должен иметь отдельную карточку')
        card = card[1].split('### ', 1)[0]
        for needle in ('game_28340317', 'luaB_ipairs', 'Draiget/scfa-re',
                       'loop over', 'tools/check_fa_ipairs_arguments.py',
                       'tests/test_v176_audit.py', 'WaveSquads'):
            self.assertIn(needle, card)
        row = [line for line in text.splitlines() if line.startswith('| E-45 |')]
        self.assertEqual(len(row), 1)
        self.assertIn('A-src', row[0], 'E-45: исходники движка плюс игровой лог')
        guard = GUARD.read_text(encoding='utf-8')
        self.assertIn('def test_no_ipairs_receives_a_call_that_may_return_several_values', guard)

    def test_rule_46_is_tied_to_the_ui_hook_sources_the_log_and_the_owner(self):
        text = RULES.read_text(encoding='utf-8')
        self.assertIn('| E-46 |', text)
        card = text.split('### E-46.', 1)
        self.assertEqual(len(card), 2, 'E-46 должен иметь отдельную карточку')
        card = card[1].split('### ', 1)[0]
        for needle in ('game_28341001', 'UI_OnCommandIssued', 'BuildUserScriptCommandObject',
                       'Draiget/scfa-re', 'commandmode.lua', 'CommandType', 'command.Units',
                       'was=type=10', 'order_hint_submit', 'kind=nil'):
            self.assertIn(needle, card)
        row = [line for line in text.splitlines() if line.startswith('| E-46 |')]
        self.assertEqual(len(row), 1)
        # game_28342505 (v179) showed the engine's CommandType/Units in the log.
        self.assertIn('**A**', row[0], 'E-46: реконструкция движка плюс два игровых лога')
        self.assertIn('game_28342505', row[0])
        self.assertIn('game_28342505', card)
        self.assertIn('| M-7 |', text, 'правило о порядке объявления локальных констант')

    def test_rule_47_is_tied_to_lua50_the_engine_the_binary_run_the_log_and_the_guard(self):
        text = RULES.read_text(encoding='utf-8')
        self.assertIn('| E-47 |', text)
        card = text.split('### E-47.', 1)
        self.assertEqual(len(card), 2, 'E-47 должен иметь отдельную карточку')
        card = card[1].split('### ', 1)[0]
        for needle in ('game_28342505', 'luaL_setn', 'luaL_getn', 'getsizes', 'lauxlib.c',
                       'Draiget/scfa-re', 'LuaObjectVm.inl', 'LuaObjectStringLib.inl',
                       'LuaTableRemove', 'LuaTableLibTests.cpp', 'state.order', 't.groups',
                       'waveSquads', 'reason=empty', 'tests/fa_lua.py', 'FaLuaRuntime',
                       'tests/test_v180_audit.py', 'tests/test_v180_regression.py',
                       'tools/check_fa_table_length.py', 'одна таблица — один механизм'):
            self.assertIn(needle, card, needle)
        row = [line for line in text.splitlines() if line.startswith('| E-47 |')]
        self.assertEqual(len(row), 1)
        self.assertIn('**A**', row[0], 'E-47: исходники 5.0, реконструкция, стоковый прогон и лог согласны')
        guard = GUARD.read_text(encoding='utf-8')
        self.assertIn('def test_no_array_mixes_table_remove_with_growth_by_index', guard)
        self.assertIn('check_fa_table_length', guard)

    def test_research_note_cites_source_lines(self):
        text = re.sub(r'\s+', ' ', RESEARCH.read_text(encoding='utf-8'))
        for needle in ('llex.c:351', 'lparser.c:651', 'lparser.c:768',
                       'engine/Library.lua', 'string.match', 'build number 1081'):
            self.assertIn(needle, text)
        self.assertIn('Игрового замера', text)

    def test_guard_bans_engine_only_syntax(self):
        text = GUARD.read_text(encoding='utf-8')
        self.assertIn('def test_no_luaplus_only_syntax', text)
        for label in ('xor/pow ^', 'bitwise &', 'bitwise |', 'shift <<',
                      'shift >>', 'inequality !=', 'continue', 'hex literal'):
            self.assertIn(label, text)

    def test_no_claim_that_the_game_is_stock_lua_50(self):
        for path in (RULES, RESEARCH):
            text = path.read_text(encoding='utf-8')
            self.assertIsNone(
                re.search(r'движок\s*(?:—|-|это)?\s*стоков\w*\s+Lua\s*5\.0', text,
                          re.IGNORECASE),
                f'{path} не должен называть движок стоковой 5.0')


if __name__ == '__main__':
    unittest.main()
