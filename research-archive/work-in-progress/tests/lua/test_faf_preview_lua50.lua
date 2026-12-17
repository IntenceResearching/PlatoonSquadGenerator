-- Simulate FAF import module environments under standard Lua 5.0.
-- It does not emulate the game, native entities, graphics or multiplayer.
local function loadmodule(path)
    local env = setmetatable({}, {__index=_G})
    local chunk = assert(loadfile(path))
    setfenv(chunk, env)
    chunk() -- FAF import keeps the environment, not the chunk's return value
    return env
end
local module = loadmodule('mods/legacy/SquadAssembly/lua/squad_core.lua')
assert(type(module.GetCore) == 'function')
local core = module.GetCore()
assert(type(core.CandidateFromQueue) == 'function')
local observerModule = loadmodule('mods/legacy/SquadAssembly/lua/observer.lua')
assert(type(observerModule.GetObserver) == 'function')
assert(type(observerModule.GetObserver().New) == 'function')
local planModule = loadmodule('mods/legacy/SquadAssembly/lua/dispatch_plan.lua')
assert(type(planModule.GetDispatchPlan) == 'function')
assert(type(planModule.GetDispatchPlan().New) == 'function')
local preview = loadmodule('mods/legacy/SquadAssembly/lua/sim/preview.lua')
Sync = {}; ArmyBrains = {{Human=true}}; categories = {FACTORY='factory'}
EntityCategoryContains = function(cat, u) return cat == 'factory' and u.factory end
local f = {factory=true}
function f:GetArmy() return 1 end
function f:GetCommandQueue() return {{commandType=7,blueprintId='uel0105'},{commandType=7,blueprintId='uel0101'},{commandType=7,blueprintId='uel0101'}} end
function f:IsPaused() return true end
function f:GetGuardedUnit() return nil end
preview.Preview(core, {f}, 1)
local r = Sync.SquadAssemblyPreview
assert(r and r.status == 'candidate' and r.army == 1 and r.entries == 3)
assert(r.items[1].blueprint == 'uel0105' and r.items[1].count == 1)
assert(r.items[2].blueprint == 'uel0101' and r.items[2].count == 2)
local ui = loadmodule('mods/legacy/SquadAssembly/lua/ui/preview.lua')
local text = ui.Format(r)
assert(type(text) == 'string' and string.find(text,'uel0101',1,true))
print('Lua 5.0 FAF-style module preview smoke test passed')
