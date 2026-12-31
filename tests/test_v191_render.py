"""v191: the panel changed in the strike-squad tab alone -- the v190 render cases run on rally-191.

v191 touches ``ui.lua`` in the zone rows of the strike-squad page (the SACU row
reads ``leaders``/``waves`` instead of ``joined``/``walking``, and a row names
the tier bar while the wave is on) and ``localization.lua`` in the words of the
wave (the SACU is a leader beside the experimental).  ``test_v190_render``
pins ``NEWEST`` to rally-190 and its ``OnV190`` level reads that pin at run
time, so one redirect here runs the v190 cases and, through them, the
v189/v188/v187/v186/v185/v184/v182 ones against rally-191.

The pin proofs of v189 and v190 compared ``ui.lua``/``localization.lua`` byte
for byte with their predecessors; v191 changed both files, so those three
cases are replaced by ``ThePinIsMoved`` below, which pins the exact diff.
"""

import contextlib
import filecmp
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v190_render as previous

ROOT = previous.ROOT
NEWEST = ROOT / 'experiments/rally-191/PlatoonSquadGenerator'
BEFORE = ROOT / 'experiments/rally-190/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v191.
REPLACED = {
    ('test_v190_render', 'ThePinIsMoved', 'test_the_render_cases_read_the_v190_overlay'):
        'v191: ui.lua and localization.lua differ from v189/v190 in the zone rows and the wave words (test_v191_render.ThePinIsMoved)',
    ('test_v189_render', 'ThePinIsMoved', 'test_the_render_cases_read_the_v189_overlay'):
        'v191: localization.lua differs from v188 in the wave words (test_v191_render.ThePinIsMoved)',
    ('test_v189_render', 'ThePinIsMoved', 'test_the_panel_differs_from_v188_in_the_lookup_alone'):
        'v191: ui.lua differs from v188 in the zone rows too (test_v191_render.ThePinIsMoved)',
}


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v191]'


def replaced(test):
    name = test._testMethodName
    for cls in type(test).__mro__:
        reason = REPLACED.get((cls.__module__, cls.__name__, name))
        if reason and name in vars(cls):
            return reason
    return None


def without_replaced(suite):
    children = []
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            children.append(without_replaced(test))
        elif isinstance(test, v181.Replaced):
            children.append(test)
        else:
            reason = replaced(test)
            children.append(Replaced(test, reason) if reason else test)
    return type(suite)([*children])


class ReplacedCasesStillExist(unittest.TestCase):
    """Every REPLACED entry names a case that is still in the older modules."""

    def test_every_replaced_case_exists(self):
        import importlib
        for module_name, class_name, test_name in REPLACED:
            module = importlib.import_module(module_name)
            cls = getattr(module, class_name)
            self.assertIn(test_name, vars(cls), f'{module_name}.{class_name}.{test_name} is gone')


class OnV191(unittest.TestSuite):
    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'NEWEST', NEWEST))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v191_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())
        for name in ('lua/map_markers.lua', 'hook/lua/ui/game/gamemain.lua'):
            self.assertTrue(filecmp.cmp(NEWEST / name, BEFORE / name, shallow=False), name)

    def test_the_panel_differs_from_v190_in_the_zone_rows_alone(self):
        before = (BEFORE / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        after = (NEWEST / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        kept = {line.strip() for line in after}
        removed = {line.strip() for line in before if line not in after}
        self.assertEqual(removed - kept, {
            'if (sacu.joined or 0)+(sacu.walking or 0)>0 then',
            "{tostring(sacu.joined or 0),tostring(sacu.walking or 0)})"})
        inserted = [line.strip() for line in after if line not in before and not line.strip().startswith('--')]
        self.assertEqual(inserted, [
            'if zone.wave~=false and (tonumber(sacu.bar) or 0)>0 then',
            "zoneRows[table.getn(zoneRows)+1]=T('trajectory_wave_bar',{tostring(sacu.bar)})",
            'if (sacu.leaders or 0)+(sacu.waves or 0)>0 then',
            '{tostring(sacu.leaders or 0),tostring(sacu.waves or 0)})'])
        # The rows stand where the v157 SACU row stood: after the wave state, before the experimentals.
        source = '\n'.join(after)
        self.assertLess(source.index('zoneRows[table.getn(zoneRows)+1]=WaveStateText()'),
                        source.index("T('trajectory_wave_bar',{tostring(sacu.bar)})"))
        self.assertLess(source.index("T('trajectory_wave_bar',{tostring(sacu.bar)})"),
                        source.index("T('trajectory_experimental_row',{index,"))

    def test_the_words_differ_from_v190_in_the_wave_lines_alone(self):
        before = (BEFORE / 'lua/localization.lua').read_text(encoding='utf-8').splitlines()
        after = (NEWEST / 'lua/localization.lua').read_text(encoding='utf-8').splitlines()
        removed = sorted(line.split('=', 1)[0] for line in before if line not in after and not line.startswith('--'))
        inserted = sorted(line.split('=', 1)[0] for line in after if line not in before and not line.startswith('--'))
        self.assertEqual(removed, ['L.en.trajectory_sacu_row', 'L.en.trajectory_wave_no_experimental',
                                   'L.en.trajectory_wave_no_squads', 'L.en.trajectory_wave_squads_forming',
                                   'L.ru.trajectory_sacu_row', 'L.ru.trajectory_wave_no_experimental',
                                   'L.ru.trajectory_wave_no_squads', 'L.ru.trajectory_wave_squads_forming'])
        self.assertEqual(inserted, removed[:1] + ['L.en.trajectory_wave_bar'] + removed[1:5]
                         + ['L.ru.trajectory_wave_bar'] + removed[5:])


def load_tests(loader, tests, pattern):
    inner = without_replaced(previous.load_tests(loader, tests, pattern))
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    inner.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV191([inner])


if __name__ == '__main__':
    unittest.main()
