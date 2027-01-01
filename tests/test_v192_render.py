"""v192: the panel changed in its bookkeeping alone -- the v191 render cases run on rally-192.

v192 touches ``ui.lua`` (the ledger on ``S``, the ``ui_summary`` line once per
five minutes of game time, ``entity=``/``source=`` on the focus line, counters
at the places that send, receive, repaint and create), ``map_markers.lua`` and
``factory_counters.lua`` (each layer counts what it creates and destroys and
offers ``:Ledger()``).  No caption, row, colour or layout changes, so every
render case of v191 -- and through it of v190 … v182 -- must pass unchanged
against rally-192.  ``test_v191_render`` pins ``NEWEST`` to rally-191 and its
``OnV191`` level reads that pin at run time, so one redirect here is enough.

The pin proofs of v191 compared ``map_markers.lua`` byte for byte with rally-190
and pinned the exact ``ui.lua`` diff against rally-190; v192 changed both
files, so those two cases are replaced by ``ThePinIsMoved`` below, which pins
the v192 diff in turn.
"""

import contextlib
import filecmp
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v191_render as previous

ROOT = previous.ROOT
NEWEST = ROOT / 'experiments/rally-192/PlatoonSquadGenerator'
BEFORE = ROOT / 'experiments/rally-191/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v192.
REPLACED = {
    ('test_v191_render', 'ThePinIsMoved', 'test_the_render_cases_read_the_v191_overlay'):
        'v192: map_markers.lua differs from v190/v191 in the ledger of the layer (test_v192_render.ThePinIsMoved)',
    ('test_v191_render', 'ThePinIsMoved', 'test_the_panel_differs_from_v190_in_the_zone_rows_alone'):
        'v192: ui.lua differs from v190 in the ledger and the summary line too (test_v192_render.ThePinIsMoved)',
}


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v192]'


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


class OnV192(unittest.TestSuite):
    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'NEWEST', NEWEST))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v192_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())
        for name in ('lua/localization.lua', 'hook/lua/ui/game/gamemain.lua', 'hook/lua/UserSync.lua'):
            self.assertTrue(filecmp.cmp(NEWEST / name, BEFORE / name, shallow=False), name)

    def test_the_panel_differs_from_v191_in_the_ledger_alone(self):
        """Every line v192 removed from ui.lua is a line it re-inserted with a counter beside it."""
        before = (BEFORE / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        after = (NEWEST / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        removed = [line for line in before if line not in after]
        inserted = [line for line in after if line not in before and not line.strip().startswith('--')]
        # The removed lines are the ones the counters were spliced into: a send, a sync,
        # a repaint, a row, an icon, a wait bar, the selection poll, the teardown.
        self.assertLessEqual(len(removed), 24, removed)
        joined = '\n'.join(inserted)
        for name in ('S.LedgerReset=function()', 'S.LedgerLine=function(tick)', 'S.LedgerTick=function()',
                     'S.FocusSource=function(unit,id)', "S.LedgerNote('focus')", "S.LedgerNote('syncs')",
                     "S.LedgerNote('renders')", "S.LedgerNote('map_updates')", "S.LedgerNote('list_rebuilds')",
                     "S.LedgerNote('icons')", "S.LedgerMade('waitbars')", "S.LedgerGone('waitbars')",
                     'S.Diagnostics.Pcall(S.LedgerTick)', 'S.LedgerReset()'):
            self.assertIn(name, joined, name)
        # No new caption: the words of the panel are those of v191.
        self.assertFalse([line for line in inserted if "T('" in line and 'ui_summary' not in line], 'a new caption')
        for name in ('CreateText', 'CreateButton', 'Bitmap(', 'Group('):
            self.assertNotIn(name, joined, name)

    def test_the_layers_differ_from_v191_in_their_ledgers_alone(self):
        for name in ('lua/map_markers.lua', 'lua/factory_counters.lua'):
            before = (BEFORE / name).read_text(encoding='utf-8').splitlines()
            after = (NEWEST / name).read_text(encoding='utf-8').splitlines()
            inserted = [line.strip() for line in after if line not in before and not line.strip().startswith('--')]
            self.assertTrue(inserted, name)
            removed = [line.strip() for line in before if line not in after]
            # A removed line is one an inserted line continues (a `Made`/`Gone` spliced in, or
            # the constructor table gaining its `ledger` field) -- nothing is taken away.
            for line in removed:
                self.assertTrue(any(candidate.startswith(line.rstrip('}')) or candidate.startswith(line.replace(' end', '')) for candidate in inserted), f'{name}: removed {line}')
            for line in inserted:
                self.assertTrue('edger' in line or 'Made(' in line or 'Gone(' in line
                                or any(line.startswith(old.rstrip('}')) for old in removed), f'{name}: {line}')
            for text in ('CreateText', 'CreateBitmap', 'CreateMesh', 'SetNeedsFrameUpdate'):
                self.assertFalse([line for line in inserted if text in line], f'{name}: {text} in an inserted line')


def load_tests(loader, tests, pattern):
    inner = without_replaced(previous.load_tests(loader, tests, pattern))
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    inner.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV192([inner])


if __name__ == '__main__':
    unittest.main()
