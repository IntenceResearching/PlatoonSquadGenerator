"""v104 regression for the game Lua vararg syntax error in game_28282232."""
from pathlib import Path
import unittest
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-104/PlatoonSquadGenerator'


def extract_hook(source):
    # Include the private registry local when present; the function alone
    # would reference a nil global. Baseline has no registry line.
    if 'local orderHintInstalled' in source:
        start = source.index('local orderHintInstalled')
    else:
        start = source.index('local function InstallOrderHint()')
    end = source.index('\nfunction Create(metadata)', start)
    return source[start:end]


class UIHookTest(unittest.TestCase):
    def test_hook_has_no_unsupported_vararg_expression_and_forwards_command(self):
        source = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        hook = extract_hook(source)
        self.assertNotIn('...', hook)
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          table.getn = function(t) return #t end
          calls=0; callbacks=0
          cm={OnCommandIssued=function(cmd) calls=calls+1; received=cmd; return 42 end}
          function import(path) return cm end
          function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
          function SimCallback(data, selected) callbacks=callbacks+1; hint=data; flag=selected end
        ''')
        lua.execute(hook + '\ninstall = InstallOrderHint')
        lua.execute('install(); install(); cmd={}; result=cm.OnCommandIssued(cmd)')
        self.assertEqual(lua.eval('calls'), 1)
        self.assertTrue(lua.eval('received == cmd'))
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('hint.Args.ids[1]'), '123')
        self.assertEqual(lua.eval('hint.Args.action'), 'orderHint')
        self.assertTrue(lua.eval('flag'))

    def test_hint_error_does_not_break_original_order(self):
        source = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        hook = extract_hook(source)
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('cm={OnCommandIssued=function(c) return 17 end}; function import(p) return cm end; function GetSelectedUnits() error("failed") end')
        lua.execute(hook + '\ninstall = InstallOrderHint; install(); result=cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('result'), 17)
