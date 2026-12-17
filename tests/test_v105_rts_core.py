"""RTS Core candidate: strict module globals and command hook isolation."""
from pathlib import Path
import unittest
from lupa import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-105/PlatoonSquadGenerator'

class CoreEngineHook(unittest.TestCase):
    def setUp(self):
        source = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        hook = source.split('local function InstallOrderHint()', 1)[1].split('\nfunction Create(metadata)', 1)[0]
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute('''
          table.getn = function(t) return #t end
          calls=0; hints=0
          cm=setmetatable({OnCommandIssued=function(c) calls=calls+1; return 42 end},
              {__index=function(t,k) error('nonexistent global: '..k) end,
               __newindex=function(t,k,v) error('cannot create global: '..k) end})
          function import(path) return cm end
          function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
          function SimCallback(data, selected) hints=hints+1; hint=data end
        ''')
        self.lua.execute('local function InstallOrderHint()' + hook + '\ninstall=InstallOrderHint')

    def test_strict_module_hook_once_and_forward(self):
        self.lua.execute('install(); install(); result=cm.OnCommandIssued({})')
        self.assertEqual(self.lua.eval('calls'), 1)
        self.assertEqual(self.lua.eval('hints'), 1)
        self.assertEqual(self.lua.eval('result'), 42)
        self.assertEqual(self.lua.eval('hint.Args.ids[1]'), '123')

    def test_failed_hint_does_not_block_order(self):
        self.lua.execute('install(); function GetSelectedUnits() error("missing") end; result=cm.OnCommandIssued({})')
        self.assertEqual(self.lua.eval('calls'), 1)
        self.assertEqual(self.lua.eval('result'), 42)
        self.assertEqual(self.lua.eval('hints'), 0)
