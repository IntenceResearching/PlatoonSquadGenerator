"""v194: the panel is untouched -- the v193 render cases run on rally-194.

v194 is a sim change (the water reading of the trajectory model); ``ui.lua``,
``map_markers.lua``, ``factory_counters.lua`` and the UI hooks are byte for byte
those of v193.  ``localization.lua`` changes in one caption pair alone: the
point row's reason for a naval unit names the shallows with the dry land
(``trajectory_unfit_point_dry``), because a ship now needs the FAF naval depth.
No caption the render cases read changes, so every render case of v193 -- and
through it of v192 … v182 -- must pass unchanged against rally-194.
``test_v193_render`` pins ``NEWEST`` to rally-193 and its ``OnV193`` level
reads that pin at run time, so one redirect here is enough.

The v191, v192 and v193 pin proofs compared ``localization.lua`` with their
own predecessors (v191 pinned its wave lines, v192 and v193 found it
unchanged); v194 changed that file, so those three cases are replaced by
``ThePinIsMoved`` below, which pins the exact v194 diff against rally-193.
"""

import contextlib
import filecmp
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v193_render as previous

ROOT = previous.ROOT
NEWEST = ROOT / 'experiments/rally-194/PlatoonSquadGenerator'
BEFORE = ROOT / 'experiments/rally-193/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v194.
REPLACED = {
    ('test_v191_render', 'ThePinIsMoved', 'test_the_words_differ_from_v190_in_the_wave_lines_alone'):
        'v194: localization.lua differs from v190 in the naval point-row reason too (test_v194_render.ThePinIsMoved)',
    ('test_v192_render', 'ThePinIsMoved', 'test_the_render_cases_read_the_v192_overlay'):
        'v194: localization.lua differs from v191 in the naval point-row reason too (test_v194_render.ThePinIsMoved)',
    ('test_v193_render', 'ThePinIsMoved', 'test_the_render_cases_read_the_v193_overlay'):
        'v194: localization.lua differs from v192 in the naval point-row reason too (test_v194_render.ThePinIsMoved)',
}


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v194]'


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


class OnV194(unittest.TestSuite):
    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'NEWEST', NEWEST))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v194_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())
        for name in ('lua/ui.lua', 'hook/lua/ui/game/gamemain.lua', 'hook/lua/UserSync.lua',
                     'lua/map_markers.lua', 'lua/factory_counters.lua'):
            self.assertTrue(filecmp.cmp(NEWEST / name, BEFORE / name, shallow=False), name)

    def test_the_words_differ_from_v193_in_the_naval_point_row_reason_alone(self):
        before = (BEFORE / 'lua/localization.lua').read_text(encoding='utf-8').splitlines()
        after = (NEWEST / 'lua/localization.lua').read_text(encoding='utf-8').splitlines()
        removed = [line for line in before if line not in after]
        inserted = [line for line in after if line not in before and not line.strip().startswith('--')]
        self.assertEqual(removed, ["L.ru.trajectory_unfit_point_dry='суша для морских'; "
                                   "L.en.trajectory_unfit_point_dry='dry land for naval units'"])
        self.assertEqual(inserted, ["L.ru.trajectory_unfit_point_dry='суша или мелководье для морских'; "
                                    "L.en.trajectory_unfit_point_dry='dry land or shallows for naval units'"])

    def test_the_point_row_reads_the_new_reason(self):
        text = (NEWEST / 'lua/localization.lua').read_text(encoding='utf-8')
        ui = (NEWEST / 'lua/ui.lua').read_text(encoding='utf-8')
        self.assertIn("points[index]=T('trajectory_point_row_unfit',{points[index],T('trajectory_unfit_'..base)})", ui)
        for language, words in (('ru', 'суша или мелководье для морских'), ('en', 'dry land or shallows for naval units')):
            self.assertIn(f"L.{language}.trajectory_unfit_point_dry='{words}'", text)


def load_tests(loader, tests, pattern):
    inner = without_replaced(previous.load_tests(loader, tests, pattern))
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    inner.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV194([inner])


if __name__ == '__main__':
    unittest.main()
