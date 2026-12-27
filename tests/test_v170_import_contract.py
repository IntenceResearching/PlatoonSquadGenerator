"""v170 regression: FAF import() must expose the runtime's module accessors.

The game log failed at ``runtime.lua(79)`` with a missing global ``GetTrajectory``.
A direct ``dofile``/Lupa load returns the table at the end of a Lua file, but FAF
``import()`` returns the module environment instead.  These tests execute the
real v170 sources in isolated environments with FAF's strict-globals behaviour;
they do not claim to be a native FAF playtest.
"""

from pathlib import Path
import unittest

from lupa.lua51 import LuaRuntime

import test_playtest_runtime as fixture


ROOT = Path(__file__).resolve().parents[1]
MOD = ROOT / 'experiments/rally-170/PlatoonSquadGenerator'
LOCATION = '/mods/platoonsquadgenerator'


def source_map():
    """Sources visible at the mod location, including the v82 probe in the ZIP."""
    sources = {
        f'{LOCATION}/{path.relative_to(MOD).as_posix()}': path.read_text(encoding='utf-8')
        for path in MOD.rglob('*.lua')
    }
    # probe.lua is inherited from the reviewed v82 baseline by the packager,
    # rather than stored in the v170 overlay directory.
    probe = ROOT / 'mods/current/PlatoonSquadGenerator/lua/probe.lua'
    if probe.exists():
        sources[f'{LOCATION}/lua/probe.lua'] = probe.read_text(encoding='utf-8')
    return sources


LOADER = r'''
local importCache = {}
function import(path)
    if path == '/lua/simutils.lua' then
        return {GetCurrentCommandSourceArmy=function() return source end}
    end
    if importCache[path] then return importCache[path] end
    local sourceText = sources[path]
    if not sourceText then error('missing test source '..tostring(path), 0) end
    -- This is FAF's contract: the chunk's return value is deliberately ignored.
    local env = setmetatable({__moduleinfo={name=path}}, {__index=_G})
    importCache[path] = env
    local chunk = assert(loadstring(sourceText, path))
    setfenv(chunk, env)
    local ok, err = pcall(chunk)
    if not ok then
        importCache[path] = nil
        error(err, 0)
    end
    return env
end
'''

STRICT_GLOBALS = r'''
setmetatable(_G, {__index=function(_, key)
    error('access to nonexistent global variable '..tostring(key), 2)
end})
'''

BASE_MOCKS = r'''
__active_mods={{uid='platoon_squad_generator_170', location=LOCATION}}
now=0; logs={}; Sync={}; ArmyBrains={{Human=true}}; source=1
categories={FACTORY='factory',MOBILE='mobile',LAND='land',AIR='air',NAVAL='naval',
    STRUCTURE='structure',ENGINEER='engineer',POD='pod',ALLUNITS='all'}
ScenarioInfo={size={512,512}}
function LOG(s) table.insert(logs,tostring(s)) end
WARN=LOG
function GetGameTick() return now end
function GetFocusArmy() return 1 end
function SessionIsReplay() return false end
function IsAlly(a,b) return a==b end
function EntityCategoryContains(cat,u) return u and u[cat]==true end
function GetTerrainHeight(x,z) return 0 end
function GetSurfaceHeight(x,z) return 0 end
function GetUnitsInRect() return nil end
function ForkThread(fn) return fn end
function WaitTicks(n) coroutine.yield(n) end
Callbacks={}
function SecureUnits(units) return units end
'''

# The fixture supplies the engine/unit mocks.  Discard its baseline singletons
# and exports before loading v170, so a cached table cannot hide an import bug.
RELOAD_V170 = r'''
__active_mods={{uid='platoon_squad_generator_170', location=LOCATION}}
for _,name in ipairs({
    'PSGChainDiagnostics108','PSGSuccession131','PSGComposition170',
    'PSGTrajectory152','PSGHeavy152','PSGSacu170','PSGExperimental170',
    'PSGFactoryBridge','PSGService136','GetRuntime','GetComposition',
    'GetSuccession','GetTrajectory','GetHeavy','GetExperimental','GetSacu',
    'GetChainDiagnostics','GetPerf','GetProbe','Request'}) do
    rawset(_G,name,nil)
end
Runtime=nil; rt=nil; g=nil; Request=nil
Callbacks={}; secureCalls=0; source=1; logs={}; Sync={}; now=0
function SecureUnits(units) secureCalls=secureCalls+1; return units end
''' + LOADER + STRICT_GLOBALS + r'''
runtimeEnv=import(LOCATION..'/lua/runtime.lua')
Runtime=runtimeEnv.GetRuntime()
serviceEnv=import(LOCATION..'/lua/service.lua')
Request=serviceEnv.Request
'''


def new_lua(strict=True):
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().sources = source_map()
    lua.globals().LOCATION = LOCATION
    lua.execute(BASE_MOCKS)
    lua.execute(LOADER)
    if strict:
        lua.execute(STRICT_GLOBALS)
    return lua


class FafImportAccessorTests(unittest.TestCase):
    def test_every_runtime_dependency_has_an_environment_accessor(self):
        for name, accessor, method in (
                ('trajectory', 'GetTrajectory', 'New'),
                ('heavy', 'GetHeavy', 'Weigh'),
                ('sacu', 'GetSacu', 'IsSac'),
                ('experimental', 'GetExperimental', 'Pick')):
            with self.subTest(module=name):
                lua = new_lua()
                lua.execute(f"env=import('{LOCATION}/lua/{name}.lua')")
                self.assertEqual(lua.eval(f'type(env.{accessor}())'), 'table')
                self.assertEqual(lua.eval(f'type(env.{accessor}().{method})'), 'function')

    def test_direct_harness_loaders_keep_their_module_accessors(self):
        for name, accessor in (
                ('trajectory', 'GetTrajectory'), ('heavy', 'GetHeavy'),
                ('sacu', 'GetSacu'), ('experimental', 'GetExperimental')):
            with self.subTest(module=name):
                lua = LuaRuntime(unpack_returned_tuples=True)
                module = lua.execute((MOD / f'lua/{name}.lua').read_text(encoding='utf-8'))
                same = lua.eval(f'function(m) return rawequal(m.{accessor}(),m) end')
                self.assertTrue(same(module))

    def test_runtime_imports_the_whole_dependency_chain(self):
        lua = new_lua()
        lua.execute(f"runtimeEnv=import('{LOCATION}/lua/runtime.lua')")
        self.assertEqual(lua.eval('type(runtimeEnv.GetRuntime())'), 'table')
        self.assertEqual(lua.eval('type(runtimeEnv.GetRuntime().New)'), 'function')


class FactoryCommandImportTests(unittest.TestCase):
    def test_hook_registers_and_answers_configure_and_power(self):
        # Reuse only the mock engine/world setup.  The actual v170 runtime,
        # service, dependencies and hook are then loaded through FAF import.
        fixture.PlaytestRuntimeTests.setUp(self)
        self.lua.globals().sources = source_map()
        self.lua.globals().LOCATION = LOCATION
        self.lua.execute(RELOAD_V170)
        self.lua.execute((MOD / 'hook/lua/SimCallbacks.lua').read_text(encoding='utf-8'))

        self.assertEqual(self.lua.eval('type(Callbacks.SquadAssemblyPlaytest)'), 'function')
        self.lua.execute('''
          root2=make(500,true); template(root2)
          Callbacks.SquadAssemblyPlaytest({action='configure',requestId=1},{root2})
        ''')
        self.assertEqual(self.lua.eval(
            'Sync.SquadAssemblyPlaytest.armies[1].message.key'), 'm05')
        self.assertEqual(self.lua.eval(
            'table.getn(Sync.SquadAssemblyPlaytest.armies[1].groups)'), 1)

        self.lua.execute(
            "Callbacks.SquadAssemblyPlaytest({action='power',requestId=2},{root2})")
        self.assertEqual(self.lua.eval(
            'Sync.SquadAssemblyPlaytest.armies[1].message.key'), 'paused')
        self.assertEqual(self.lua.eval(
            'Sync.SquadAssemblyPlaytest.armies[1].requestId'), 2)
        self.assertEqual(self.lua.eval('secureCalls'), 2)
        self.assertFalse(any('hook_initialization_failed' in str(message)
                             for message in self.lua.globals().logs.values()))


if __name__ == '__main__':
    unittest.main()
