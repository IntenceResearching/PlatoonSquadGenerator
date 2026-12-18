"""v104 order-hint registry: strict commandmode regression suite.

Exercises the ACTUAL InstallOrderHint implementation extracted from
experiments/rally-104/PlatoonSquadGenerator/lua/ui.lua (never a copy).

Baseline defect: the v104 implementation reads and writes
commandmode.psgOrderHint. Under a strict module table that raises on
reads of nonexistent fields and on creation of unexpected fields,
installation fails at the psgOrderHint read. The candidate replaces the
public marker with a private registry keyed by the imported table:

    local orderHintInstalled = {}
    ...
    if orderHintInstalled[commandmode] then return end
    ...
    commandmode.OnCommandIssued = function(command) ... end
    orderHintInstalled[commandmode] = true

The registry commit happens only after successful handler assignment,
so a failed assignment leaves the module unmarked and retryable.

Harness: Lupa Lua 5.1 (behavioral model, NOT a FAF engine). PASS here
does not prove FAF in-game success.
"""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'experiments/rally-104/PlatoonSquadGenerator/lua/ui.lua'


def extract_impl(source):
    """Return the actual InstallOrderHint chunk (registry + function)."""
    if 'local orderHintInstalled' in source:
        start = source.index('local orderHintInstalled')
    else:
        start = source.index('local function InstallOrderHint()')
    end = source.index('\nfunction Create(metadata)', start)
    return source[start:end]


def load_impl(lua):
    source = UI.read_text(encoding='utf-8')
    lua.execute(extract_impl(source) + '\ninstall = InstallOrderHint')


STRICT_MOCK = '''
  table.getn = function(t) return #t end
  calls=0; received=nil
  local raw = { OnCommandIssued = function(cmd) calls=calls+1; received=cmd; return 42 end }
  cm = setmetatable({}, {
    __index = function(t,k)
      local v = raw[k]
      if v ~= nil then return v end
      error("strict read of nonexistent field: " .. tostring(k))
    end,
    __newindex = function(t,k,v)
      if k == "OnCommandIssued" and raw[k] ~= nil then raw[k] = v
      else error("strict write of unexpected field: " .. tostring(k)) end
    end,
  })
  rawCm = raw
  function import(path) return cm end
  callbacks=0; hint=nil; flag=nil
  function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
  function SimCallback(data, selected) callbacks=callbacks+1; hint=data; flag=selected end
'''

PLAIN_SETUP = '''
  table.getn = function(t) return #t end
  calls=0; received=nil
  cm={OnCommandIssued=function(cmd) calls=calls+1; received=cmd; return 42 end}
  function import(path) return cm end
  callbacks=0; hint=nil; flag=nil
  function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
  function SimCallback(data, selected) callbacks=callbacks+1; hint=data; flag=selected end
'''


class OrderHintStrictTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(PLAIN_SETUP)
        load_impl(self.lua)

    def ev(self, text):
        return self.lua.eval(text)

    def runlua(self, text):
        return self.lua.execute(text)

    # 1. Strict missing-field reads.
    def test_01_strict_missing_field_reads(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(STRICT_MOCK)
        load_impl(lua)
        lua.execute('install()')
        self.assertEqual(lua.eval('calls'), 0)
        lua.execute('result=cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('calls'), 1)
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('callbacks'), 1)

    # 2. Forbidden creation of new commandmode fields.
    def test_02_forbidden_creation_of_new_fields(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute(STRICT_MOCK)
        load_impl(lua)
        lua.execute('install()')
        # No new raw fields were created.
        self.assertEqual(lua.eval('rawget(rawCm, "psgOrderHint")'), None)
        # Reading the marker still raises (proves it was never created).
        with self.assertRaises(Exception):
            lua.execute('local _ = cm.psgOrderHint')
        # Handler was replaced via the allowed field.
        lua.execute('result=cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('callbacks'), 1)

    # 3. Successful installation.
    def test_03_successful_installation(self):
        self.runlua('original=cm.OnCommandIssued; install()')
        self.assertTrue(self.ev('cm.OnCommandIssued ~= original'))
        self.runlua('cmd={}; result=cm.OnCommandIssued(cmd)')
        self.assertEqual(self.ev('calls'), 1)
        self.assertTrue(self.ev('received == cmd'))
        self.assertEqual(self.ev('result'), 42)
        self.assertEqual(self.ev('callbacks'), 1)
        self.assertEqual(self.ev('hint.Args.action'), 'orderHint')
        self.assertEqual(self.ev('hint.Args.ids[1]'), '123')
        self.assertTrue(self.ev('flag'))

    # 4. Repeated installation without duplicate wrapping.
    def test_04_repeated_installation_without_duplicate_wrapping(self):
        self.runlua('install(); wrapped=cm.OnCommandIssued; install()')
        self.assertTrue(self.ev('cm.OnCommandIssued == wrapped'))
        self.runlua('result=cm.OnCommandIssued({})')
        self.assertEqual(self.ev('calls'), 1)
        self.assertEqual(self.ev('callbacks'), 1)
        self.assertEqual(self.ev('result'), 42)

    # 5. Existing third-party handler before PSG.
    def test_05_existing_third_party_handler_before_psg(self):
        self.runlua('''
          thirdCalls=0
          cm.OnCommandIssued=function(cmd) thirdCalls=thirdCalls+1; return 7 end
          install()
          result=cm.OnCommandIssued({})
        ''')
        self.assertEqual(self.ev('thirdCalls'), 1)
        self.assertEqual(self.ev('result'), 7)
        self.assertEqual(self.ev('callbacks'), 1)

    # 6. Third-party wrapper installed after PSG.
    def test_06_third_party_wrapper_after_psg(self):
        self.runlua('''
          install()
          psgWrapped=cm.OnCommandIssued
          thirdCalls=0
          cm.OnCommandIssued=function(cmd) thirdCalls=thirdCalls+1; return psgWrapped(cmd) end
          result=cm.OnCommandIssued({})
        ''')
        self.assertEqual(self.ev('thirdCalls'), 1)
        self.assertEqual(self.ev('calls'), 1)
        self.assertEqual(self.ev('callbacks'), 1)
        self.assertEqual(self.ev('result'), 42)

    # 7. Import failure.
    def test_07_import_failure(self):
        self.runlua('''
          original=cm.OnCommandIssued
          function import(path) error("import failed") end
          install()
        ''')
        self.assertTrue(self.ev('cm.OnCommandIssued == original'))
        self.assertEqual(self.ev('callbacks'), 0)

    # 8. Invalid imported module.
    def test_08_invalid_imported_module(self):
        for bad in ('nil', '42', '"text"', 'function() end'):
            with self.subTest(bad=bad):
                lua = LuaRuntime(unpack_returned_tuples=True)
                lua.execute(PLAIN_SETUP)
                load_impl(lua)
                lua.execute(f'original=cm.OnCommandIssued; function import(path) return {bad} end; install()')
                self.assertTrue(lua.eval('cm.OnCommandIssued == original'))
                self.assertEqual(lua.eval('callbacks'), 0)

    # 9. Missing or invalid OnCommandIssued.
    def test_09_missing_or_invalid_handler(self):
        for bad in ('{}', '{OnCommandIssued=42}', '{OnCommandIssued="x"}'):
            with self.subTest(bad=bad):
                lua = LuaRuntime(unpack_returned_tuples=True)
                lua.execute(PLAIN_SETUP)
                load_impl(lua)
                lua.execute(f'function import(path) return {bad} end; install()')
                self.assertEqual(lua.eval('callbacks'), 0)

    # 10. Failed handler assignment using a proxy-table mock.
    def test_10_failed_handler_assignment_proxy(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          table.getn = function(t) return #t end
          calls=0
          local raw = { OnCommandIssued = function(cmd) calls=calls+1; return 42 end }
          failNext = true
          cm = setmetatable({}, {
            __index = function(t,k) return raw[k] end,
            __newindex = function(t,k,v)
              if k == "OnCommandIssued" and failNext then failNext=false; error("assignment failed") end
              raw[k] = v
            end,
          })
          rawCm = raw
          function import(path) return cm end
          callbacks=0
          function GetSelectedUnits() return {} end
          function SimCallback(data, selected) callbacks=callbacks+1 end
        ''')
        load_impl(lua)
        with self.assertRaises(Exception):
            lua.execute('install()')
        # Handler is still the original; registry was not committed.
        lua.execute('result=cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('calls'), 1)
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('callbacks'), 0)

    # 11. Successful retry after failed assignment.
    def test_11_successful_retry_after_failed_assignment(self):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          table.getn = function(t) return #t end
          calls=0
          local raw = { OnCommandIssued = function(cmd) calls=calls+1; return 42 end }
          failNext = true
          cm = setmetatable({}, {
            __index = function(t,k) return raw[k] end,
            __newindex = function(t,k,v)
              if k == "OnCommandIssued" and failNext then failNext=false; error("assignment failed") end
              raw[k] = v
            end,
          })
          function import(path) return cm end
          callbacks=0
          function GetSelectedUnits() return {{GetEntityId=function() return 9 end}} end
          function SimCallback(data, selected) callbacks=callbacks+1; hint=data end
        ''')
        load_impl(lua)
        with self.assertRaises(Exception):
            lua.execute('install()')
        lua.execute('install(); result=cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('calls'), 1)
        self.assertEqual(lua.eval('result'), 42)
        self.assertEqual(lua.eval('callbacks'), 1)
        self.assertEqual(lua.eval('hint.Args.ids[1]'), '9')

    # 12. Correct callback action, IDs, and selected flag.
    def test_12_correct_callback_action_ids_and_selected_flag(self):
        self.runlua('''
          function GetSelectedUnits()
            return {{GetEntityId=function() return 11 end},
                    {GetEntityId=function() return 22 end}}
          end
          install(); result=cm.OnCommandIssued({})
        ''')
        self.assertEqual(self.ev('hint.Func'), 'SquadAssemblyPlaytest')
        self.assertEqual(self.ev('hint.Args.action'), 'orderHint')
        self.assertEqual(self.ev('hint.Args.ids[1]'), '11')
        self.assertEqual(self.ev('hint.Args.ids[2]'), '22')
        self.assertEqual(self.ev('table.getn(hint.Args.ids)'), 2)
        self.assertTrue(self.ev('flag'))

    # 13. Empty/nil selection.
    def test_13_empty_nil_selection(self):
        for sel in ('{}', 'nil'):
            with self.subTest(sel=sel):
                lua = LuaRuntime(unpack_returned_tuples=True)
                lua.execute(PLAIN_SETUP)
                load_impl(lua)
                lua.execute(f'function GetSelectedUnits() return {sel} end; install(); result=cm.OnCommandIssued({{}})')
                self.assertEqual(lua.eval('calls'), 1)
                self.assertEqual(lua.eval('result'), 42)
                self.assertEqual(lua.eval('callbacks'), 0)

    # 14. Selection larger than 64 units.
    def test_14_selection_larger_than_64_units(self):
        self.runlua('''
          function GetSelectedUnits()
            local out={}
            for i=1,100 do table.insert(out, {GetEntityId=function() return i end}) end
            return out
          end
          install(); result=cm.OnCommandIssued({})
        ''')
        self.assertEqual(self.ev('table.getn(hint.Args.ids)'), 64)
        self.assertEqual(self.ev('hint.Args.ids[1]'), '1')
        self.assertEqual(self.ev('hint.Args.ids[64]'), '64')
        self.assertEqual(self.ev('result'), 42)

    # 15. GetSelectedUnits failure.
    def test_15_getselectedunits_failure(self):
        self.runlua('''
          function GetSelectedUnits() error("selection failed") end
          install(); result=cm.OnCommandIssued({})
        ''')
        self.assertEqual(self.ev('calls'), 1)
        self.assertEqual(self.ev('result'), 42)
        self.assertEqual(self.ev('callbacks'), 0)

    # 16. SimCallback failure.
    def test_16_simcallback_failure(self):
        self.runlua('''
          function SimCallback(data, selected) error("sim failed") end
          install(); result=cm.OnCommandIssued({})
        ''')
        self.assertEqual(self.ev('calls'), 1)
        self.assertEqual(self.ev('result'), 42)

    # 17. Propagation of original-handler errors.
    def test_17_original_handler_errors_propagate(self):
        self.runlua('''
          cm.OnCommandIssued=function(cmd) error("original failed") end
          install()
        ''')
        with self.assertRaises(Exception):
            self.runlua('result=cm.OnCommandIssued({})')
        self.assertEqual(self.ev('callbacks'), 0)

    # 18. Original-handler false return value.
    def test_18_original_handler_false_return(self):
        self.runlua('''
          cm.OnCommandIssued=function(cmd) return false end
          install(); result=cm.OnCommandIssued({})
        ''')
        self.assertEqual(self.ev('result'), False)
        self.assertEqual(self.ev('callbacks'), 1)

    # 19. Distinct commandmode module instances.
    def test_19_distinct_commandmode_instances(self):
        self.runlua('''
          callsA=0; callsB=0
          cmA={OnCommandIssued=function(cmd) callsA=callsA+1; return "A" end}
          cmB={OnCommandIssued=function(cmd) callsB=callsB+1; return "B" end}
          current=cmA
          function import(path) return current end
          install()
          wrappedA=cmA.OnCommandIssued
          current=cmB
          install()
          wrappedB=cmB.OnCommandIssued
          resultA=cmA.OnCommandIssued({})
          resultB=cmB.OnCommandIssued({})
        ''')
        self.assertTrue(self.ev('wrappedA ~= wrappedB'))
        self.assertEqual(self.ev('callsA'), 1)
        self.assertEqual(self.ev('callsB'), 1)
        self.assertEqual(self.ev('resultA'), 'A')
        self.assertEqual(self.ev('resultB'), 'B')
        self.assertEqual(self.ev('callbacks'), 2)


if __name__ == '__main__':
    unittest.main()
