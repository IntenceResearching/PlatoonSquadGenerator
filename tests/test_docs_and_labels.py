"""Stop the player-facing text from describing features that were removed."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'mods/current/PlatoonSquadGenerator'


class LabelConsistencyTests(unittest.TestCase):
    def test_hints_do_not_name_removed_controls(self):
        # "Unit +" was a button; in v30 counts change by clicking a type icon.
        # A hint that still says "press Unit +" sends the player hunting for a
        # control that does not exist.
        text = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')
        offenders = []
        for number, line in enumerate(text.split('\n'), 1):
            if ('Юнит +' in line or 'Unit +' in line) and 'tip_' in line:
                offenders.append('%d: %s' % (number, line.strip()[:90]))
        self.assertEqual(offenders, [], 'hint references the removed Unit + control')

    def test_no_hint_claims_patrol_holding_is_missing(self):
        # The native route is followed now; wording that said "safe Patrol
        # holding is not ready" described an earlier implementation.
        text = (MOD / 'lua/localization.lua').read_text(encoding='utf-8')
        for phrase in ('удержание Patrol не готово', 'удержания', 'safe Patrol hold unavailable',
                       'safe interception is not available'):
            self.assertNotIn(phrase, text, 'stale wording about Patrol holding')

    def test_mod_readme_matches_the_current_version(self):
        version = re.search(r'version\s*=\s*(\d+)',
                            (MOD / 'mod_info.lua').read_text(encoding='utf-8')).group(1)
        header = (MOD / 'README.md').read_text(encoding='utf-8').split('\n')[0]
        self.assertIn(version, header, 'the mod README must state the shipped version')

    def test_removed_buttons_are_not_documented_as_present(self):
        # The movement pair and the diagnostics button are gone from the UI.
        readme = (MOD / 'README.md').read_text(encoding='utf-8')
        listed = re.search(r'## Чего в моде сознательно нет(.*?)##', readme, re.S)
        self.assertIsNotNone(listed, 'README must keep the "deliberately absent" section')
        ui = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        for dead in ("Button(page,'release'", "Button(page,'release_move'",
                     "Button(page,'route_diagnostics'"):
            self.assertNotIn(dead, ui, 'removed control is still created: ' + dead)


if __name__ == '__main__':
    unittest.main()
