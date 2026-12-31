"""v189: the panel did not change -- the v188 render cases run on the v189 overlay.

v189 touches ``ui.lua`` in one place only: the lookup of the mod in
``__active_mods`` (the chain-diagnostics import at the top of the file) takes
the newest copy instead of the first match (Z0).  Nothing the panel draws or
sends changed, and ``localization.lua`` is byte for byte v188.
``test_v188_render`` pins ``NEWEST`` to rally-188 and its ``OnV188`` level
reads that pin at run time, so one redirect here runs the v188 cases and,
through them, the v187/v186/v185/v184/v182 ones against rally-189.
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v181_regression as v181
import test_v188_render as previous

ROOT = previous.ROOT
NEWEST = ROOT / 'experiments/rally-189/PlatoonSquadGenerator'
BEFORE = ROOT / 'experiments/rally-188/PlatoonSquadGenerator'

# Inherited cases whose expectation is replaced on purpose by v189: the v188 pin
# proof compared ``ui.lua`` byte for byte with v187; v189 changed the lookup at
# the top of the file (the diff is pinned by ThePinIsMoved below).
REPLACED = {
    ('test_v188_render', 'ThePinIsMoved', 'test_the_render_cases_read_the_v188_overlay'):
        'v189: ui.lua differs from v187/v188 in the __active_mods lookup (test_v189_render.ThePinIsMoved)',
}


class Replaced(v181.Replaced):
    def id(self):
        return (self.original.id() if self.original else unittest.TestCase.id(self)) + ' [replaced on v189]'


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


class OnV189(unittest.TestSuite):
    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'NEWEST', NEWEST))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ThePinIsMoved(unittest.TestCase):
    def test_the_render_cases_read_the_v189_overlay(self):
        self.assertEqual(previous.NEWEST, NEWEST)
        self.assertTrue((NEWEST / 'lua/ui.lua').is_file())
        import filecmp
        self.assertTrue(filecmp.cmp(NEWEST / 'lua/localization.lua', BEFORE / 'lua/localization.lua', shallow=False))

    def test_the_panel_differs_from_v188_in_the_lookup_alone(self):
        before = (BEFORE / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        after = (NEWEST / 'lua/ui.lua').read_text(encoding='utf-8').splitlines()
        kept = {line.strip() for line in after}
        removed = {line.strip() for line in before if line not in after}
        self.assertEqual(removed - kept, {
            'for _,mod in pairs(__active_mods or {}) do',
            "if type(mod)=='table' and type(mod.uid)=='string'",
            "and string.find(mod.uid,'^platoon_squad_generator_%d+$') then",
            'break'})
        inserted = [line.strip() for line in after if line not in before and not line.strip().startswith('--')]
        self.assertEqual(inserted, [
            'local mod,bestVersion,copies=nil,-1,0',
            'for _,candidate in pairs(__active_mods or {}) do',
            "if type(candidate)=='table' and type(candidate.uid)=='string' then",
            "local _,_,digits=string.find(candidate.uid,'^platoon_squad_generator_(%d+)$')",
            'local version=tonumber(digits)',
            'if version then',
            'copies=copies+1',
            'if version>bestVersion then mod,bestVersion=candidate,version end',
            'if mod then',
            "local module=import(mod.location .. '/lua/chain_diagnostics.lua')",
            "local get=rawget(module,'GetChainDiagnostics')",
            "if type(get)=='function' then D=get()",
            "elseif type(rawget(module,'Wrap'))=='function' then D=module end",
            "if type(D)=='table' then rawset(_G,'PSGChainDiagnostics108',D) end"])
        # The resolver sits before the first thing the panel defines; the panel is the v188 text.
        source = '\n'.join(after)
        self.assertLess(source.index('local mod,bestVersion,copies=nil,-1,0'), source.index('local S={'))
        first = [index for index, line in enumerate(after) if line.startswith('local S={')][0]
        self.assertEqual(after[first:], before[[index for index, line in enumerate(before) if line.startswith('local S={')][0]:])


def load_tests(loader, tests, pattern):
    inner = without_replaced(previous.load_tests(loader, tests, pattern))
    inner.addTests(loader.loadTestsFromTestCase(ThePinIsMoved))
    inner.addTests(loader.loadTestsFromTestCase(ReplacedCasesStillExist))
    return OnV189([inner])


if __name__ == '__main__':
    unittest.main()
