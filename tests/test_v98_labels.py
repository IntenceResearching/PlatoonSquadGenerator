"""v98: the names the player asked for, and no icon on the list switch.

From the v97 screenshot: «Повтор» should read «Сбор отряда» (EN "AutoSquad"),
«Список» should read «Зациклить» (EN "Repeat"), and the little icon inside the
list switch is useless.
"""
from pathlib import Path
from unittest.mock import patch
import unittest
import test_playtest_integration as integration

ROOT = Path(__file__).resolve().parents[1]
OVERLAY = ROOT / 'experiments/rally-98/PlatoonSquadGenerator'

GROUPS = {'Автопроизводство': 'production_toggle',
          'Повтор Move': 'idle_retry_toggle',
          'Зацикливание': 'cycle_list'}
EDITOR = {'Сбор отряда': 'run_production',
          'Move-приказ': 'run_move',
          'Зациклить': 'run_cycle'}


class OverlayPaths:
    def __truediv__(self, name):
        if name in ('lua/ui.lua', 'lua/localization.lua'):
            return OVERLAY / name
        return ROOT / 'mods/current/PlatoonSquadGenerator' / name


class Labels(unittest.TestCase):
    def setUp(self):
        with patch.object(integration, 'MOD', OverlayPaths()):
            integration.PlaytestUITests.setUp(self)
    runlua = integration.PlaytestUITests.runlua
    ev = integration.PlaytestUITests.ev

    def render(self, production=True, cycle=True, retry=True):
        # Built in Lua: a Python dict does not survive field access in the mock.
        self.runlua("""
          Update({army=1,snapshot={id=1,state='running',retryIdleMoves=%s,cycleList=%s,
            production={enabled=%s},items={},route={},total=0}})
        """ % (str(retry).lower(), str(cycle).lower(), str(production).lower()))
        self.runlua('overlay:OnFrame(.5)')

    def label(self, key):
        return self.ev('tostring(buttons[%r].label and buttons[%r].label.text)' % (key, key))

    def test_old_words_are_gone(self):
        self.render()
        for key in ('Повтор', 'Список', 'Бесконечный повтор', 'Повтор списка'):
            self.assertIsNone(self.ev('buttons[%r]' % key), 'legacy label still registered: ' + key)

    def test_editor_row_shows_the_new_names_with_state(self):
        self.render()
        self.assertEqual(self.label('Сбор отряда'), 'Сбор: ВКЛ')
        self.assertEqual(self.label('Зациклить'), 'Зациклить: ВКЛ')
        self.assertEqual(self.label('Move-приказ'), 'Move: ВКЛ')
        self.render(production=False, cycle=False, retry=False)
        self.assertEqual(self.label('Сбор отряда'), 'Сбор: ВЫКЛ')
        self.assertEqual(self.label('Зациклить'), 'Зациклить: ВЫКЛ')

    def test_groups_switches_use_the_same_words(self):
        self.render()
        # The groups page is 344 wide, so its labels carry no state suffix; the
        # colour says it. The words must match the editor's.
        self.assertEqual(self.label('Автопроизводство'), 'Сбор отряда')
        self.assertEqual(self.label('Зацикливание'), 'Зациклить')
        self.assertEqual(self.label('Повтор Move'), 'Move')

    def test_no_state_suffix_is_ambiguous_text(self):
        self.render(production=False)
        # «Сбор: ВЫКЛ» must not read like the raw key or the old word.
        text = self.label('Сбор отряда')
        self.assertNotIn('Повтор', text)
        self.assertIn('Сбор', text)

    def test_list_switch_has_no_icon(self):
        self.runlua('''
          local function kids(c)
            local n=0
            for _,k in ipairs(controls) do if k.parent==c then n=n+1 end end
            return n
          end
          local cycle, move = buttons['Зацикливание'], buttons['Повтор Move']
          assert(cycle and move, 'switches missing')
          assert(kids(cycle)==kids(move), 'the list switch still carries an extra child (icon)')
        ''')


if __name__ == '__main__':
    unittest.main()
