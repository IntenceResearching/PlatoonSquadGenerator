"""v193: the panel changed in what it sends alone -- the v192 render cases run on rally-193.

v193 touches ``ui.lua`` in one respect: every request names the army the panel
looks at (``S.WithFocusArmy`` adds ``focusArmy`` in ``Send``, the order hint,
the share, the revoke and the view; the send line names it as ``army=``).  No
caption, row, colour or layout changes, so every render case of v192 -- and
through it of v191 … v182 -- must pass unchanged against rally-193.
``test_v192_render`` pins ``NEWEST`` to rally-192 and its ``OnV192`` level
reads that pin at run time, so one redirect here is enough.

The pin proofs of v192 compared ``map_markers.lua``/``factory_counters.lua``
with rally-191 (they are unchanged since, and still hold) and pinned the
exact ``ui.lua`` diff against rally-191; v193 changed ``ui.lua`` again, so
that one case is replaced by ``ThePinIsMoved`` below, which pins the v193
diff in turn.
"""

import contextlib
import filecmp
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v192_render as previous

ROOT = previous.ROOT
NEWEST = ROOT / 'experiments/rally-193/PlatoonSquadGenerator'
BEFORE = ROOT / 'experiments/rally-192/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v193.
REPLACED = {
    ('test_v192_render', 'ThePinIsMoved', 'test_the_panel_differs_from_v191_in_the_ledger_alone'):
        'v193: ui.lua differs from v191 in the focus army of every request too (test_v193_render.ThePinIsMoved)',
}


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v193]'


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


class OnV193(unittest.TestSuite):
    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'NEWEST', NEWEST))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v193_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())
        for name in ('lua/localization.lua', 'hook/lua/ui/game/gamemain.lua', 'hook/lua/UserSync.lua',
                     'lua/map_markers.lua', 'lua/factory_counters.lua'):
            self.assertTrue(filecmp.cmp(NEWEST / name, BEFORE / name, shallow=False), name)

    def test_the_panel_differs_from_v192_in_the_focus_army_alone(self):
        """Every line v193 removed from ui.lua is a request site re-inserted with the army beside it."""
        before = (BEFORE / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        after = (NEWEST / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        removed = [line for line in before if line not in after]
        inserted = [line for line in after if line not in before and not line.strip().startswith('--')]
        # Send, the order hint, the share, the revoke, the view, and the send line.
        self.assertEqual(len(removed), 6, removed)
        for line in removed:
            self.assertTrue('Args={action=' in line or 'local args=' in line or "send action='" in line, line)
        joined = '\n'.join(inserted)
        # (`local army=GetFocusArmy()` is a line v192 already had elsewhere, so it is not "inserted".)
        for name in ('S.WithFocusArmy=function(args)',
                     "if type(army)=='number' and army>=1 and army==math.floor(army) then args.focusArmy=army end",
                     'local args=S.WithFocusArmy(extra or {})', "S.WithFocusArmy({action='orderHint',ids=ids})",
                     "S.WithFocusArmy({action='map_visibility',value=S.shareRoutes==true})",
                     "S.WithFocusArmy({action='map_visibility',value=false,army=target,revoke=true})",
                     "S.WithFocusArmy({action='route_view',value=value})", "' army=' .. tostring(args.focusArmy)"):
            self.assertIn(name, joined, name)
        for line in inserted:
            self.assertTrue('WithFocusArmy' in line or 'focusArmy' in line or line.strip() in ('end', 'return args'), line)
        # No new caption: the words of the panel are those of v192.
        self.assertFalse([line for line in inserted if "T('" in line], 'a new caption')
        for name in ('CreateText', 'CreateButton', 'Bitmap(', 'Group(', 'SetNeedsFrameUpdate'):
            self.assertNotIn(name, joined, name)


def load_tests(loader, tests, pattern):
    inner = without_replaced(previous.load_tests(loader, tests, pattern))
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    inner.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV193([inner])


if __name__ == '__main__':
    unittest.main()
