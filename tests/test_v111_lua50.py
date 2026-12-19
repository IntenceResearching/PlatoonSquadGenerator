"""v111: the game runs Lua 5.0, where `math.huge` does not exist.

game_28292730 (v110) proved it in the field:

    [PSG_PLAYTEST] group=1 fault=action_failed: path=...InfluenceQueueSnapshot
      cause=runtime.lua(341): attempt to perform arithmetic on field `huge' (a nil value)
    [PSG_PLAYTEST] group=1 count=0/25 ... reason=fault
    [PSG_PLAYTEST] group=1 production status=off

The guard `commandType==math.huge` was evaluated for every order in the factory
queue, so any non-empty queue faulted StartProduction and production never ran.
Lupa provides Lua 5.1, where `math.huge` exists, which is why every mock test of
v107-v110 passed: the test runtime is newer than the game runtime.  These tests
remove `math.huge` before running, exactly like the shipped engine.
"""
from pathlib import Path
import unittest
from lupa.lua51 import LuaRuntime

import test_playtest_runtime as fixture

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-111/PlatoonSquadGenerator'

LUA50_MATH = 'math.huge=nil'


class QueueSnapshotLua50Tests(unittest.TestCase):
    """A queue with a real order must not raise on a Lua 5.0 math table."""

    def setUp(self):
        old = fixture.MOD
        fixture.MOD = MOD
        try:
            fixture.PlaytestRuntimeTests.setUp(self)
        finally:
            fixture.MOD = old
        self.runlua('''
          setup(); root.q={}; root.paused=false; root.PSGNativeRepeat=false
          rt:SavePlans(g,{{items={{blueprint='tank',count=2}},repeats=1}},true)
          function root:GetNumBuildOrders()
            local n=0
            for _,c in ipairs(self.q) do if c.commandType==7 then n=n+1 end end
            return n
          end
        ''')

    def runlua(self, text): return self.lua.execute(text)

    def test_empty_queue_snapshot_is_readable_without_math_huge(self):
        self.runlua(LUA50_MATH)
        state = self.runlua('''
          local snapshot,reason,detail=rt:InfluenceQueueSnapshot(root)
          return tostring(snapshot~=nil)..'/'..tostring(reason)..'/'..tostring(detail)
        ''')
        self.assertEqual(state.split('/')[0], 'true', state)

    def test_queue_with_an_order_no_longer_faults_without_math_huge(self):
        # The field failure: this exact snapshot raised arithmetic on nil.
        self.runlua(LUA50_MATH)
        state = self.runlua('''
          table.insert(root.q,{commandType=7})
          local snapshot,reason,detail=rt:InfluenceQueueSnapshot(root)
          return tostring(snapshot~=nil)..'/'..tostring(reason)..'/'..tostring(detail)
        ''')
        self.assertEqual(state.split('/')[0], 'true', state)

    def test_production_enable_survives_a_non_empty_queue_without_math_huge(self):
        self.runlua(LUA50_MATH)
        key = self.runlua('''
          table.insert(root.q,{commandType=7})
          rt:Action(1,'influence_cycle',{},nil,
            {groupId=g.id,expectedRevision=g.revision,expectedInfluenceRevision=rt.influenceRevision})
          rt:Action(1,'influence_cycle',{},nil,
            {groupId=g.id,expectedRevision=g.revision,expectedInfluenceRevision=rt.influenceRevision})
          local r=rt:Action(1,'production_enable',{},nil,
            {groupId=g.id,expectedRevision=g.revision,nativeRepeat=false})
          return tostring(r and r.key)
        ''')
        self.assertNotEqual(key, 'production_queue_unknown', key)
        self.assertNotEqual(key, 'influence_queue_rejected', key)

    def test_non_finite_command_type_is_still_rejected(self):
        # The numeric bound replaced the infinity comparison; NaN and absurd
        # values must still be refused instead of being dispatched.
        state = self.runlua('''
          table.insert(root.q,{commandType=1e30})
          local snapshot,reason,detail=rt:InfluenceQueueSnapshot(root)
          return tostring(snapshot~=nil)..'/'..tostring(reason)
        ''')
        self.assertEqual(state.split('/')[1], 'command_value', state)
        state = self.runlua('''
          root.q={}; table.insert(root.q,{commandType=0/0})
          local snapshot,reason,detail=rt:InfluenceQueueSnapshot(root)
          return tostring(snapshot~=nil)..'/'..tostring(reason)
        ''')
        self.assertEqual(state.split('/')[1], 'command_value', state)


class OrderHintThrottleTests(unittest.TestCase):
    """740 of the 962 PSG lines in game_28292730 were the order-hint trio."""

    def setUp(self):
        source = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.hook = source.split('local function InstallOrderHint()', 1)[1].split(
            '\nfunction Create(metadata)', 1)[0]

    def make_lua(self, clock=True):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().PSGChainDiagnostics108 = lua.execute(
            (MOD / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        lua.globals().D = lua.globals().PSGChainDiagnostics108
        lua.execute('''
          table.getn=function(t) return #t end
          logs={}; callbacks=0; previousCalls=0
          function LOG(text) table.insert(logs,text) end
          function WARN(text) table.insert(logs,text) end
          function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
          function SimCallback(data,selected) callbacks=callbacks+1 end
          original=function(cmd) previousCalls=previousCalls+1; return 42 end
          cm={OnCommandIssued=original}
          function import(path) assert(path=='/lua/ui/game/commandmode.lua'); return cm end
          -- ui.lua defines this helper outside InstallOrderHint.
          function callable(value)
            local t=type(value); return t=='function' or t=='cfunction'
          end
        ''')
        if clock:
            lua.execute('clock=0; function GetGameTime() return clock end')
        lua.execute('local D=rawget(_G,"PSGChainDiagnostics108")\n'
                    'local function InstallOrderHint()' + self.hook + '\ninstall=InstallOrderHint')
        return lua

    def test_identical_repeats_collapse_to_one_line(self):
        lua = self.make_lua()
        lua.execute('''
          install()
          for i=1,5 do cm.OnCommandIssued({}) end
          function eventCount(event)
            local n=0
            for _,text in ipairs(logs) do
              if string.find(text,event,1,true) then n=n+1 end
            end
            return n
          end
          invoked=eventCount('order_hint_wrapper status=invoked')
          attempts=eventCount('order_hint_submit status=attempt')
        ''')
        self.assertEqual(lua.eval('previousCalls'), 5)
        self.assertEqual(lua.eval('callbacks'), 5)
        self.assertEqual(lua.eval('invoked'), 1)
        self.assertEqual(lua.eval('attempts'), 1)

    def test_suppressed_count_is_reported_after_the_window(self):
        lua = self.make_lua()
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          clock=31; cm.OnCommandIssued({})
          repeated=false
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked repeated=2',1,true) then
              repeated=true
            end
          end
        ''')
        self.assertTrue(lua.eval('repeated'), 'the suppressed count was never reported')
        self.assertEqual(lua.eval('previousCalls'), 4)

    def test_throttle_is_inert_without_a_clock(self):
        # Nothing may be hidden on a client where the clock cannot be read.
        lua = self.make_lua(clock=False)
        lua.execute('''
          install(); for i=1,3 do cm.OnCommandIssued({}) end
          invoked=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,true) then invoked=invoked+1 end
          end
        ''')
        self.assertEqual(lua.eval('invoked'), 3)

    def test_warnings_are_never_throttled(self):
        lua = self.make_lua()
        lua.execute('''
          install()
          function SimCallback() error('hint_submit_denied',0) end
          cm.OnCommandIssued({}); cm.OnCommandIssued({})
          failed=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_submit status=failed',1,true) then failed=failed+1 end
          end
        ''')
        self.assertEqual(lua.eval('failed'), 2)


class Lua50SourceGuards(unittest.TestCase):
    """5.1-only math fields must not creep back into the shipped overlay."""

    def test_code_does_not_use_math_huge(self):
        # Comments and the mod description may name the field; executable code
        # may not read it, because the game runtime does not provide it.
        paths = sorted(MOD.glob('lua/*.lua')) + sorted(MOD.glob('hook/lua/**/*.lua'))
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(file=str(path.relative_to(MOD))):
                code = '\n'.join(line.split('--', 1)[0]
                                 for line in path.read_text(encoding='utf-8').splitlines())
                self.assertNotIn('math.huge', code)

    def test_queue_guard_bounds_the_command_type_numerically(self):
        source = (MOD / 'lua/runtime.lua').read_text(encoding='utf-8')
        self.assertIn('commandType>4096', source)


if __name__ == '__main__':
    unittest.main()
