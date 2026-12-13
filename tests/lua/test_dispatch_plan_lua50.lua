-- Standard Lua 5.0 only: this does not test FAF or engine orders.
local Plan = dofile('mods/legacy/SquadAssembly/lua/dispatch_plan.lua')
local plan = assert(Plan.New({'101','102'}, {1,0,2}, {
    {action='move', position={3,0,4}},
    {action='patrol', position={5,0,6}},
}, 'GrowthFormation'))
local token, payload = plan:Prepare({origin=true, authorized=true, ready=true, at_rally=true, orders_safe=true})
assert(token and payload.units[1] == '101' and payload.route[2].action == 'patrol')
assert(plan:Begin(token))
assert(not plan:Resolve(token, 'unknown'))
assert(plan.state == 'UNCERTAIN')
assert(not plan:Begin(token))
print('Lua 5.0 dispatch model smoke test passed (no gameplay orders)')
