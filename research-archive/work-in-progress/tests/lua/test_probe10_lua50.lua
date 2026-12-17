-- Run from the repository root with a standard Lua 5.0 interpreter.
-- Smoke test only; native FAF objects and network behavior are not emulated.
local logs = {}
LOG = function(line) table.insert(logs, line) end
categories = { FACTORY = 'factory', ALLUNITS = 'all' }
GetGameTick = function() return 0 end
IsGameOver = function() return false end
WaitTicks = function() error('end test loop') end
local function unit(id)
    local u = { id = id, callbacks = {} }
    function u:GetEntityId() return self.id end
    function u:GetArmy() return 1 end
    function u:GetBlueprint() return { BlueprintId = 'bp' } end
    function u:GetGuardedUnit() return self.guard end
    function u:GetFractionComplete() return 1 end
    function u:GetCommandQueue() return {} end
    function u:GetPosition() return { 0, 0, 0 } end
    function u:AddOnStartBuildCallback(fn) self.callbacks.start = fn end
    function u:AddOnUnitBuiltCallback(fn) self.callbacks.built = fn end
    function u:AddUnitCallback() end
    return u
end
local root = unit('0010')
local assistant = unit('11'); assistant.guard = root
local product = unit('00099')
ArmyBrains = { { Human = true, GetListOfUnits = function() return { root, assistant } end } }
dofile('mods/legacy/FactoryProbeAuto10/lua/sim/auto_probe.lua')
pcall(Run)
assert(assistant.callbacks.start and assistant.callbacks.built)
assistant.callbacks.start(assistant, product)
product.id = 99
assistant.callbacks.built(assistant, product)
local found = false
for _, line in ipairs(logs) do
    if string.find(line, 'event=built', 1, true) then
        assert(string.find(line, 'factory=11', 1, true))
        assert(string.find(line, 'unit=99', 1, true))
        assert(string.find(line, 'start_guard=10', 1, true))
        assert(string.find(line, 'same_object=true', 1, true))
        found = true
    end
end
assert(found)
print('Lua 5.0 string and numeric ID smoke test passed')
