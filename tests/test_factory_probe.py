"""Unit-level mocks only; these do not emulate FAF engine or validate multiplayer."""
import unittest
from pathlib import Path

from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
PROBE = (ROOT / 'mods/legacy/FactoryProbe/lua/sim/factory_probe.lua').read_text()
HOOK = (ROOT / 'mods/legacy/FactoryProbe/hook/lua/SimCallbacks.lua').read_text()
UI_HOOK = (ROOT / 'mods/legacy/FactoryProbe/hook/lua/keymap/misckeyactions.lua').read_text()
KEY_REFRESH = (ROOT / 'mods/legacy/FactoryProbe/hook/lua/ui/game/gamemain.lua').read_text()

PRELUDE = r'''
logs = {}
LOG = function(s) table.insert(logs, s) end
WARN = function(s) table.insert(logs, s) end
categories = {FACTORY = 'FACTORY', ALLUNITS = 'ALLUNITS'}
function EntityCategoryContains(category, unit) return unit.factory ~= false end
function GetGameTick() return 42 end
function makeunit(id)
  local u = {EntityId = id, army = 1, callbacks = {}, Dead = false, queue = {}}
  function u:GetEntityId() return self.EntityId end
  function u:GetArmy() return self.army end
  function u:GetBlueprint() return {BlueprintId = 'factory_bp'} end
  function u:GetCommandQueue() return self.queue end
  function u:GetGuardedUnit() return self.guard end
  function u:IsPaused() return false end
  function u:IsUnitState(name) return true end
  function u:GetFractionComplete() return 1 end
  function u:AddOnStartBuildCallback(fn) self.callbacks.start = self.callbacks.start or {}; table.insert(self.callbacks.start, fn) end
  function u:AddOnUnitBuiltCallback(fn, category) self.callbacks.built = self.callbacks.built or {}; table.insert(self.callbacks.built, fn) end
  function u:AddUnitCallback(fn, name) self.callbacks[name] = self.callbacks[name] or {}; table.insert(self.callbacks[name], fn) end
  return u
end
function fire(u, kind, arg)
  for _, fn in ipairs(u.callbacks[kind] or {}) do fn(u, arg) end
end
'''

class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(PRELUDE)
        self.lua.execute(PROBE)

    def runlua(self, script):
        return self.lua.execute(script)

    def test_start_event_stop_and_no_duplicate_registration(self):
        self.runlua('u=makeunit(11); built=makeunit(12); Start({u}); Start({u}); fire(u,"start",built); Stop({u}); fire(u,"built",built)')
        self.assertEqual(self.lua.eval('table.getn(u.callbacks.start)'), 1)
        self.assertEqual(self.lua.eval('table.getn(u.callbacks.built)'), 1)
        lines = list(self.lua.globals().logs.values())
        self.assertEqual(sum('event=start_build_callback' in x for x in lines), 1)
        self.assertFalse(any('event=unit_built_callback' in x for x in lines))
        self.assertTrue(any('callbacks_remain_inactive=true' in x for x in lines))

    def test_queue_truncation_is_explicit(self):
        self.runlua('u=makeunit(1); for i=1,30 do u.queue[i]={commandType=7,blueprintId="bp"..i} end; Snapshot({u})')
        line = self.lua.globals().logs[1]
        self.assertIn('queue_n=30', line)
        self.assertIn('TRUNCATED', line)
        self.assertNotIn('bp25', line)
        self.assertIn('repeat=unknown', line)

    def test_missing_optional_entities_do_not_raise_inside_pcall(self):
        self.runlua('''
        oldpcall=pcall; errors=0
        pcall=function(fn, ...) local ok,value=oldpcall(fn,...); if not ok then errors=errors+1 end; return ok,value end
        u=makeunit(1); Snapshot({u})
        ''')
        self.assertEqual(self.lua.globals().errors, 0)
        line = self.lua.globals().logs[1]
        self.assertIn('guard=none', line)
        self.assertIn('current=none', line)
        self.assertIn('current_bp=none', line)

    def test_optional_read_error_is_reported_without_entity_access(self):
        self.runlua('u=makeunit(1); u.GetGuardedUnit=function() error("no guard api") end; Snapshot({u})')
        self.assertIn('guard=unavailable', self.lua.globals().logs[1])
        self.assertIn('current=none', self.lua.globals().logs[1])

    def test_failure_isolated_from_engine_callback(self):
        self.runlua('u=makeunit(1); Start({u}); LOG=function() error("broken log") end; fire(u,"start",makeunit(2))')

    def test_capture_and_army_change_disable_trace(self):
        self.runlua('u=makeunit(1); Start({u}); fire(u,"OnCaptured"); fire(u,"start",makeunit(2)); Start({u}); u.army=2; fire(u,"start",makeunit(2))')
        self.assertFalse(any('event=start_build_callback' in x for x in self.lua.globals().logs.values()))

    def test_start_reports_empty_ineligible_and_invalid_separately(self):
        self.runlua('Start({}); u=makeunit(1); u.factory=false; Start({u}); v=makeunit(2); v.GetArmy=function() return "bad" end; Start({v})')
        lines = list(self.lua.globals().logs.values())
        self.assertIn('secured=0 ineligible=0 invalid=0', lines[0])
        self.assertIn('secured=1 ineligible=1 invalid=0', lines[1])
        self.assertIn('secured=1 ineligible=0 invalid=1', lines[2])
        self.assertIn('invalid_army_type=string', lines[2])

    def test_start_accepts_string_diagnostic_id(self):
        self.runlua('u=makeunit(1); u.GetEntityId=function() return "2" end; Start({u}); fire(u,"start",makeunit(3)); Stop({u})')
        lines = list(self.lua.globals().logs.values())
        self.assertTrue(any('event=trace_start' in line and 'factory=2' in line for line in lines))
        self.assertTrue(any('event=start_build_callback' in line for line in lines))
        self.assertTrue(any('action=stop stopped=1' in line for line in lines))

    def test_no_artificial_cap_for_100_factories(self):
        self.runlua('us={}; for i=1,101 do us[i]=makeunit(i) end; Start(us)')
        self.assertIn('selected_factories=101', self.lua.globals().logs[102])
        self.assertEqual(self.lua.eval('table.getn(us[101].callbacks.start)'), 1)

    def test_callback_error_and_log_cap_counted(self):
        self.runlua('u=makeunit(1); Start({u}); for i=1,2002 do fire(u,"built",makeunit(2)) end; Stop({u})')
        line = self.lua.globals().logs[len(self.lua.globals().logs)]
        self.assertIn('written=2000', line)
        self.assertIn('dropped=3', line)

    def test_sim_hook_passes_secure_selection_and_survives_import_error(self):
        self.runlua('Callbacks={}; __active_mods={{uid="platoon_factory_probe_01",location="/mod"}}; SecureUnits=function(units) return {units[1]} end; import=function() return {Start=Start,Stop=Stop,Snapshot=Snapshot} end')
        self.runlua(HOOK)
        self.runlua('u=makeunit(1); v=makeunit(2); Callbacks.PlatoonProbeStart({}, {u,v})')
        self.assertEqual(self.lua.eval('u.callbacks.start ~= nil'), True)
        self.assertEqual(self.lua.eval('v.callbacks.start == nil'), True)
        self.runlua('import=function() error("failure") end')
        self.runlua(HOOK)
        self.runlua('Callbacks.PlatoonProbeStart({}, {u})')
        self.assertIn('callback_error', self.lua.globals().logs[len(self.lua.globals().logs)])

    def test_keymap_refresh_only_uses_existing_probe_bindings(self):
        self.runlua("""
        applied=nil
        IN_AddKeyMapTable=function(map) applied=map end
        import=function(path)
          if path == '/lua/keymap/keymapper.lua' then
            return {GetCurrentKeyMap=function() return {Num1='platoon_probe_start', Num2='platoon_probe_stop', X='other_action'} end}
          end
          return {keyActions={platoon_probe_start={action='start'}, platoon_probe_stop={action='stop'}, other_action={action='other'}}}
        end
        """)
        self.runlua(KEY_REFRESH)
        self.assertEqual(self.lua.eval('applied.Num1.action'), 'start')
        self.assertEqual(self.lua.eval('applied.Num2.action'), 'stop')
        self.assertTrue(self.lua.eval('applied.X == nil'))
        self.assertIn('bindings=2', self.lua.globals().logs[len(self.lua.globals().logs)])

    def test_keymap_refresh_handles_missing_actions_and_errors(self):
        self.runlua("IN_AddKeyMapTable=function() error('should not install') end; import=function() return {GetCurrentKeyMap=function() return {} end, keyActions={}} end")
        self.runlua(KEY_REFRESH)
        self.assertIn('bindings=0', self.lua.globals().logs[len(self.lua.globals().logs)])
        self.runlua("import=function() error('failed import') end")
        self.runlua(KEY_REFRESH)
        self.assertIn('keymap_refresh_error', self.lua.globals().logs[len(self.lua.globals().logs)])

    def test_ui_uses_selection_boolean(self):
        self.runlua('calls={}; SimCallback=function(data,flag) table.insert(calls,{data=data,flag=flag}) end')
        self.runlua(UI_HOOK)
        self.runlua('PlatoonProbeStart(); PlatoonProbeSnapshot(); PlatoonProbeStop()')
        self.assertTrue(self.lua.eval('calls[1].flag and calls[2].flag and calls[3].flag'))
        self.assertEqual(self.lua.eval('calls[2].data.Func'), 'PlatoonProbeSnapshot')

if __name__ == '__main__':
    unittest.main()
