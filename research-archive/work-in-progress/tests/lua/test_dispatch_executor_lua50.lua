-- Isolated Lua 5.0 check with mock units and mock order functions, not FAF.
local Core = dofile('mods/legacy/SquadAssembly/lua/squad_core.lua')
local Plan = dofile('mods/legacy/SquadAssembly/lua/dispatch_plan.lua')
local Exec = dofile('mods/legacy/SquadAssembly/lua/sim/dispatch_executor.lua')
local core = assert(Core.New({maxTrackedUnits=10,maxBufferedUnits=10}))
assert(core:Configure(10,1,{{blueprint='tank',count=1}}))
assert(core:OnStart(10,101,1,'tank',true))
assert(core:OnBuilt(10,101,1,'tank',1,true))
local plan = assert(Plan.New({101},{1,0,1},{{action='patrol',position={5,0,5}}},'GrowthFormation'))
local unit, calls = {}, 0
local backend = {resolve=function(id) if id==101 then return unit end end,
    validate=function(u,id) return u==unit and id==101 end,
    move=function() error('unexpected') end,
    patrol=function(units) assert(units[1]==unit); calls=calls+1 end}
local ok, reason = Exec.Dispatch(core,10,plan,{origin=true,authorized=true,ready=true,at_rally=true,orders_safe=true},backend,0)
assert(not ok and reason=='dispatch_unconfirmed_reconciliation_required')
assert(calls==1 and core.groups[10].state=='SUSPENDED' and plan.state=='UNCERTAIN')
print('Lua 5.0 mock dispatch executor smoke passed (no game)')
