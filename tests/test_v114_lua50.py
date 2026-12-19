"""v114: the order-hint throttle and perf clock must read a numeric engine clock.

game_28292730 (v110) showed the v111 throttle never fired: 182
`order_hint_wrapper status=invoked` lines and ZERO `repeated=` in any of the 14
collected logs.  The throttle read GetGameTime(), which the engine declares as
returning a formatted STRING (engine/User.lua:446), so `type(value)=='number'`
was never true and `now` stayed nil on every order.

The same log showed the perf clock was dead too:
`[PSG_PLAYTEST_UI] api types ... clock=nil,available=false` and
`[PSG_PERF] sim_init ... clock=nil,available=false`.  With clock==nil every
Perf.Add/Since is a no-op, so `[PSG_PERF] ui_work` had counters only and `sim`
had no `tick=` column: the lag question (O-4) still has no timing data.

These are mock/Lupa checks; they do not reproduce FAF/LuaPlus or prove the
game behaviour.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-114/PlatoonSquadGenerator'

CLOCK_BASE = '''
  table.getn=function(t) return #t end
  logs={}; callbacks=0; previousCalls=0
  function LOG(text) table.insert(logs,text) end
  function WARN(text) table.insert(logs,text) end
  function GetSelectedUnits() return {{GetEntityId=function() return 123 end}} end
  function SimCallback(data,selected) callbacks=callbacks+1 end
  original=function(cmd) previousCalls=previousCalls+1; return 42 end
  cm={OnCommandIssued=original}
  function import(path) assert(path=='/lua/ui/game/commandmode.lua'); return cm end
  function callable(value)
    local t=type(value); return t=='function' or t=='cfunction'
  end
'''


class OrderHintClockTests(unittest.TestCase):
    """The v111 throttle must collapse repeats using a real numeric clock."""

    def setUp(self):
        source = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        self.hook = source.split('local function InstallOrderHint()', 1)[1].split(
            '\nfunction Create(metadata)', 1)[0]

    def make_lua(self, clock_setup=''):
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.globals().PSGChainDiagnostics108 = lua.execute(
            (MOD / 'lua/chain_diagnostics.lua').read_text(encoding='utf-8'))
        lua.execute(CLOCK_BASE + clock_setup)
        lua.execute('local D=rawget(_G,"PSGChainDiagnostics108")\n'
                    'local function InstallOrderHint()' + self.hook + '\ninstall=InstallOrderHint')
        return lua

    @staticmethod
    def count_event(lua, event):
        script = (
            'local n=0\n'
            'for _,text in ipairs(logs) do\n'
            '  if string.find(text,' + repr(event) + ',1,true) then n=n+1 end\n'
            'end\n'
            'return n\n'
        )
        return lua.execute(script)

    def test_system_time_seconds_collapses_repeats(self):
        lua = self.make_lua('clock=0; function GetSystemTimeSeconds() return clock end')
        lua.execute('install()')
        for _ in range(5):
            lua.execute('cm.OnCommandIssued({})')
        self.assertEqual(lua.eval('previousCalls'), 5)
        self.assertEqual(lua.eval('callbacks'), 5)
        self.assertEqual(self.count_event(lua, 'order_hint_wrapper status=invoked'), 1)
        self.assertEqual(self.count_event(lua, 'order_hint_submit status=attempt'), 1)

    def test_suppressed_count_is_reported_after_the_window(self):
        lua = self.make_lua('clock=0; function GetSystemTimeSeconds() return clock end')
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          clock=31; cm.OnCommandIssued({})
          repeated=false
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked repeated=2',1,100) then
              repeated=true
            end
          end
        ''')
        self.assertTrue(lua.eval('repeated'), 'the suppressed count was never reported')
        self.assertEqual(lua.eval('previousCalls'), 4)

    def test_formatted_game_time_string_is_parsed_to_seconds(self):
        # engine/User.lua: GetGameTime returns "H:MM:SS"/"MM:SS", not a number.
        lua = self.make_lua('clock="0:00:05"; function GetGameTime() return clock end')
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          collapsed=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,100) then collapsed=collapsed+1 end
          end
          clock="0:00:36"; cm.OnCommandIssued({})
          repeated=false
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked repeated=2',1,100) then repeated=true end
          end
        ''')
        self.assertEqual(lua.eval('collapsed'), 1)
        self.assertTrue(lua.eval('repeated'))

    def test_numeric_game_time_still_works(self):
        # Minimal environments (and the v111 test mock) return a number here.
        lua = self.make_lua('clock=0; function GetGameTime() return clock end')
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          clock=31; cm.OnCommandIssued({})
          repeated=false
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked repeated=2',1,100) then repeated=true end
          end
        ''')
        self.assertTrue(lua.eval('repeated'))

    def test_numeric_engine_clock_wins_over_formatted_game_time(self):
        lua = self.make_lua('''
          clock=0
          function GetSystemTimeSeconds() return clock end
          function GetGameTime() return "0:00:01" end
        ''')
        lua.execute('''
          install(); for i=1,4 do cm.OnCommandIssued({}) end
          invoked=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,100) then invoked=invoked+1 end
          end
        ''')
        self.assertEqual(lua.eval('invoked'), 1)

    def test_current_time_is_used_when_system_time_seconds_is_absent(self):
        lua = self.make_lua('clock=0; function CurrentTime() return clock end')
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          invoked=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,100) then invoked=invoked+1 end
          end
        ''')
        self.assertEqual(lua.eval('invoked'), 1)

    def test_game_time_seconds_is_used_before_game_time(self):
        lua = self.make_lua('clock=0; function GetGameTimeSeconds() return clock end')
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          invoked=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,100) then invoked=invoked+1 end
          end
        ''')
        self.assertEqual(lua.eval('invoked'), 1)

    def test_throttle_is_inert_without_a_clock(self):
        # Nothing may be hidden on a client where the clock cannot be read.
        lua = self.make_lua()
        lua.execute('''
          install(); for i=1,3 do cm.OnCommandIssued({}) end
          invoked=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,100) then invoked=invoked+1 end
          end
        ''')
        self.assertEqual(lua.eval('invoked'), 3)

    def test_throwing_clock_falls_back_without_chain_errors(self):
        lua = self.make_lua('''
          clock=0
          function GetSystemTimeSeconds() error('clock_denied',0) end
          function GetGameTimeSeconds() return clock end
        ''')
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          invoked=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,100) then invoked=invoked+1 end
          end
        ''')
        self.assertEqual(lua.eval('invoked'), 1)
        self.assertEqual(lua.eval('PSGChainDiagnostics108.ErrorCount'), 0,
                         'a failing clock probe must not mint [PSG_CHAIN] error ids')

    def test_strict_globals_do_not_break_clock_reads(self):
        # FAF gives _G an __index that raises on a missing name; module reads
        # fall through to it.  rawget(_G, ...) must keep the hook working.
        lua = self.make_lua('''
          clock=0
          function GetSystemTimeSeconds() return clock end
          setmetatable(_G,{__index=function(_,key)
            error('access to nonexistent global '..tostring(key),2)
          end})
        ''')
        lua.execute('''
          install(); cm.OnCommandIssued({}); cm.OnCommandIssued({})
          invoked=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_wrapper status=invoked',1,100) then invoked=invoked+1 end
          end
        ''')
        self.assertEqual(lua.eval('invoked'), 1)

    def test_warnings_are_never_throttled(self):
        lua = self.make_lua('clock=0; function GetSystemTimeSeconds() return clock end')
        lua.execute('''
          install()
          function SimCallback() error('hint_submit_denied',0) end
          cm.OnCommandIssued({}); cm.OnCommandIssued({})
          failed=0
          for _,text in ipairs(logs) do
            if string.find(text,'order_hint_submit status=failed',1,100) then failed=failed+1 end
          end
        ''')
        self.assertEqual(lua.eval('failed'), 2)


class PerfClockTests(unittest.TestCase):
    """perf.lua must find a numeric clock even when os.clock is unavailable."""

    def load(self, setup, cfunction=False):
        lua = LuaRuntime(unpack_returned_tuples=True)
        type_shim = ''
        if cfunction:
            type_shim = '''
              realType=type
              type=function(v)
                local t=realType(v)
                if t=='function' then return 'cfunction' end
                return t
              end
            '''
        lua.execute('logs={} function LOG(text) table.insert(logs,text) end WARN=LOG\n'
                    + type_shim + setup)
        lua.globals().Perf = lua.execute((MOD / 'lua/perf.lua').read_text(encoding='utf-8'))
        return lua

    def test_os_clock_is_still_the_first_choice(self):
        lua = self.load('')
        self.assertTrue(lua.eval('Perf.available'))
        self.assertEqual(lua.eval('Perf.clockName'), 'os.clock')
        self.assertIsInstance(lua.eval('Perf.Now()'), float)

    def test_missing_os_falls_back_to_engine_wall_clock(self):
        lua = self.load('''
          os=nil; tick=100.5
          function GetSystemTimeSeconds() return tick end
        ''')
        self.assertTrue(lua.eval('Perf.available'), 'perf clock still unavailable')
        self.assertEqual(lua.eval('Perf.clockName'), 'GetSystemTimeSeconds')
        self.assertEqual(lua.eval('Perf.Now()'), 100.5)
        self.assertEqual(lua.execute('tick=101.25; return Perf.Since(100.5)'), 0.75)
        api = lua.eval('Perf.ApiTypes()')
        self.assertIn('available=true', api)
        self.assertIn('source=GetSystemTimeSeconds', api)

    def test_current_time_and_profile_clock_are_fallbacks(self):
        for name in ('CurrentTime', 'GetSystemTimeSecondsOnlyForProfileUse'):
            with self.subTest(clock=name):
                lua = self.load(f'os=nil; function {name}() return 7.5 end')
                self.assertTrue(lua.eval('Perf.available'))
                self.assertEqual(lua.eval('Perf.clockName'), name)
                self.assertEqual(lua.eval('Perf.Now()'), 7.5)

    def test_game_time_seconds_is_not_used_as_a_perf_clock(self):
        # Game time advances once per tick and pauses with the game: a Since()
        # inside one tick would always read 0.00 and hide the measured cost.
        lua = self.load('os=nil; function GetGameTimeSeconds() return 12 end')
        self.assertFalse(lua.eval('Perf.available'))
        self.assertIsNone(lua.eval('Perf.Now()'))
        self.assertIn('available=false', lua.eval('Perf.ApiTypes()'))

    def test_missing_clock_degrades_to_noop(self):
        lua = self.load('os=nil')
        lua.execute('''
          assert(Perf.available==false)
          assert(Perf.Now()==nil)
          assert(Perf.Since(nil)==nil)
          Perf.Add('tick',Perf.Since(Perf.Now()))
          Perf.Frame(Perf.Since(Perf.Now()) or 0)
          assert(Perf.Report('[PSG_PERF] noClock'))
          assert(not Perf.SlowFrame(Perf.Since(Perf.Now()) or 0))
        ''')

    def test_non_numeric_engine_clock_is_skipped(self):
        lua = self.load('os=nil; function GetSystemTimeSeconds() return "soon" end')
        self.assertFalse(lua.eval('Perf.available'))

    def test_cfunction_clock_is_accepted(self):
        lua = self.load('os=nil; tick=3; function GetSystemTimeSeconds() return tick end',
                        cfunction=True)
        self.assertTrue(lua.eval('Perf.available'))
        self.assertEqual(lua.eval('Perf.Now()'), 3)


class IconButtonGuardTests(unittest.TestCase):
    """IconButton must not pass an empty path to SetTexture (E-18/O-2)."""

    def make_lua(self):
        source = (MOD / 'lua/ui.lua').read_text(encoding='utf-8')
        body = source.split('local function IconButton(key,x,y,texture,fn)', 1)[1]
        body = body.split('\n    end\n', 1)[0]
        lua = LuaRuntime(unpack_returned_tuples=True)
        lua.execute('''
          sizeCalls=0; textures={}; disables=0
          function callable(v) local t=type(v); return t=='function' or t=='cfunction' end
          function Size(image,w,h) sizeCalls=sizeCalls+1 end
          function Place(image,parent,x,y) end
          function Button(page,key,x,y,w,fn)
            local label={SetText=function(self,t) self.text=t end}
            return {label=label}
          end
          page={}; depth=0
          S={Bitmap=function(parent)
            local image={Depth={Set=function(self,v) self.depth=v end},
              DisableHitTest=function(self) disables=disables+1 end,
              SetTexture=function(self,v) self.texture=v; table.insert(textures,v) end}
            return image
          end}
          metadata={location='/mod'}
          local function IconButton(key,x,y,texture,fn)''' + body + '''
          end
          _G.IconButtonTest=IconButton
        ''')
        return lua

    def test_module_texture_path_is_set(self):
        lua = self.make_lua()
        lua.execute("IconButtonTest('save','x',0,'save-disk',function() end)")
        self.assertEqual(lua.eval('textures[1]'), '/mod/textures/save-disk.dds')

    def test_empty_location_or_texture_never_reaches_set_texture(self):
        for location, texture in (('', 'save-disk'), ('/mod', '')):
            with self.subTest(location=location, texture=texture):
                lua = self.make_lua()
                lua.execute(f"textures={{}}; metadata.location={location!r}")
                lua.execute(f"IconButtonTest('save','x',0,{texture!r},function() end)")
                self.assertIsNone(lua.eval('textures[1]'))


@unittest.skipUnless(os.environ.get('LUA50'), 'set LUA50 to a stock Lua 5.0 executable')
class StockLua50ClockTests(unittest.TestCase):
    """The packaged v114 throttle and perf clock on stock Lua 5.0."""

    def run_lua(self, script):
        proc = subprocess.run([os.environ['LUA50'], '-'], input=script,
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + '\n' + proc.stderr)

    def archive_sources(self, names):
        with ZipFile(ROOT / 'releases/PlatoonSquadGenerator-114.zip') as archive:
            return {name: archive.read('PlatoonSquadGenerator/' + name).decode('utf-8')
                    for name in names}

    def test_order_hint_throttle_uses_system_time_seconds(self):
        sources = self.archive_sources({'lua/ui.lua', 'lua/chain_diagnostics.lua'})
        hook = sources['lua/ui.lua'].split('local function InstallOrderHint()', 1)[1].split(
            '\nfunction Create(metadata)', 1)[0]
        self.run_lua(
            "assert(_VERSION=='Lua 5.0' and string.match==nil and math.huge==nil)\n"
            "local D=(loadstring(" + repr(sources['lua/chain_diagnostics.lua']) + "))()\n"
            "table.getn=function(t) return #t end\n"
            "logs={}; previousCalls=0\n"
            "function LOG(t) table.insert(logs,t) end WARN=LOG\n"
            "function GetSelectedUnits() return {{GetEntityId=function() return 1 end}} end\n"
            "function SimCallback() end\n"
            "clock=0; function GetSystemTimeSeconds() return clock end\n"
            "function GetGameTime() return '0:00:0'..tostring(clock) end\n"
            "original=function() previousCalls=previousCalls+1; return 42 end\n"
            "cm={OnCommandIssued=original}\n"
            "function import() return cm end\n"
            "function callable(v) local t=type(v); return t=='function' or t=='cfunction' end\n"
            "local function InstallOrderHint()" + hook + "\n"
            "local install=InstallOrderHint\n"
            "install(); local count=0\n"
            "for i=1,4 do cm.OnCommandIssued({}) end\n"
            "for _,text in ipairs(logs) do\n"
            "  if string.find(text,'order_hint_wrapper status=invoked',1,true) then count=count+1 end\n"
            "end\n"
            "assert(count==1,'repeats were not collapsed: '..count)\n"
            "assert(cm.OnCommandIssued({})==42 and previousCalls==5)\n"
            "clock=31; cm.OnCommandIssued({})\n"
            "local repeated=false\n"
            "for _,text in ipairs(logs) do\n"
            "  if string.find(text,'order_hint_wrapper status=invoked repeated=4',1,true) then repeated=true end\n"
            "end\n"
            "assert(repeated,'suppressed count missing')\n"
        )

    def test_perf_clock_falls_back_without_os_clock(self):
        sources = self.archive_sources({'lua/perf.lua'})
        self.run_lua(
            "assert(_VERSION=='Lua 5.0' and os.clock~=nil)\n"
            "logs={} function LOG(t) table.insert(logs,t) end WARN=LOG\n"
            "os=nil\n"
            "tick=40.5\n"
            "function GetSystemTimeSeconds() return tick end\n"
            "local Perf=(loadstring(" + repr(sources['lua/perf.lua']) + "))()\n"
            "assert(Perf.available==true and Perf.clockName=='GetSystemTimeSeconds')\n"
            "assert(Perf.Now()==40.5)\n"
            "tick=41.25\n"
            "assert(Perf.Since(40.5)==0.75)\n"
            "assert(string.find(Perf.ApiTypes(),'source=GetSystemTimeSeconds',1,true))\n"
        )


if __name__ == '__main__':
    unittest.main()
