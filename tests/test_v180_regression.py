"""Run the inherited v179 regression chain against the v180 overlay.

v180 adds one thing to the chain: it runs under the engine's table-length
semantics (ENGINE-RULES E-47, `tests/fa_lua.py`).  Every test module that
imported lupa's plain ``LuaRuntime`` by name gets ``FaLuaRuntime`` for the
duration of the suite, so a `table.remove` followed by growth by index fails
here the way it failed in game_28342505, instead of passing on Lua 5.1.
"""

import contextlib
import unittest
from unittest.mock import patch

import fa_lua
import test_v179_regression as previous

ROOT = previous.ROOT
MOD180 = ROOT / 'experiments/rally-180/PlatoonSquadGenerator'


class OnV180(unittest.TestSuite):
    """The v179 suite, with its overlay reference redirected to v180."""

    def run(self, result, debug=False):
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(previous, 'MOD179', MOD180))
            stack.enter_context(fa_lua.engine_length_semantics())
            return super().run(result, debug)


class ChainRunsUnderEngineSemantics(unittest.TestCase):
    """The shim really is in place while the chain runs (the guard is not vacuous)."""

    def test_the_runtime_bound_by_the_chain_modules_is_the_engine_one(self):
        # The playtest fixture is the root of every runtime harness in the chain.
        import test_playtest_runtime as fixture
        self.assertIs(fixture.LuaRuntime, fa_lua.FaLuaRuntime)
        lua = fixture.LuaRuntime(unpack_returned_tuples=True)
        self.assertTrue(lua.eval('PSG_FA_TABLE_LENGTH_SHIM'))
        self.assertEqual(lua.execute('local t={1}; table.remove(t,1); t[table.getn(t)+1]=2; return table.getn(t)'), 0)

    def test_no_module_imported_during_the_chain_still_binds_the_plain_runtime(self):
        # These checks run last: every module the chain imported lazily is loaded
        # by now, and none of them may have slipped past the patch.
        self.assertEqual([module.__name__ for module in fa_lua.modules_binding_lua_runtime()], [])


def load_tests(loader, tests, pattern):
    suite = previous.load_tests(loader, tests, pattern)
    suite.addTests(loader.loadTestsFromTestCase(ChainRunsUnderEngineSemantics))
    return OnV180(suite)


if __name__ == '__main__':
    unittest.main()
