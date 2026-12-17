-- Standard Lua 5.0 smoke test. Does not emulate FAF, native objects or network.
local logs = {}
LOG = function(s) table.insert(logs,s) end
categories = { FACTORY='FACTORY', ALLUNITS='ALLUNITS' }
GetGameTick = function() return 0 end
IsGameOver = function() return false end
WaitTicks = function() error('end test loop') end
local f = {callbacks={},queue={{commandType=7,blueprintId='a'},{commandType=7,blueprintId='b'}}}
function f:GetEntityId() return '53' end
function f:GetArmy() return 1 end
function f:GetBlueprint() return {BlueprintId='factory'} end
function f:GetGuardedUnit() return nil end
function f:GetCommandQueue() return self.queue end
function f:IsPaused() return true end
function f:IsUnitState() return false end
function f:GetNumBuildOrders(c) assert(c=='ALLUNITS'); return 2 end
function f:AddOnStartBuildCallback(fn) self.callbacks.start=fn end
function f:AddOnUnitBuiltCallback(fn) self.callbacks.built=fn end
function f:AddUnitCallback() end
ArmyBrains={{Human=true,GetListOfUnits=function() return {f} end}}
dofile('mods/legacy/FactoryProbeAuto11/lua/sim/auto_probe.lua')
pcall(Run)
assert(f.callbacks.start)
f.callbacks.start(f,nil)
local periodic, callback = false, false
for _,line in ipairs(logs) do
    if string.find(line,'phase=periodic',1,true) then
        assert(string.find(line,'paused=true',1,true))
        assert(string.find(line,'orders=2',1,true))
        assert(string.find(line,'queue=7:a,7:b',1,true))
        periodic=true
    end
    if string.find(line,'phase=callback',1,true) then callback=true end
end
assert(periodic and callback)
print('Lua 5.0 factory queue probe smoke test passed')
