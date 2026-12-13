-- Passive queue preview, NOT dispatch or a record of ownership. Sim-side
-- authorization and input validation are mandatory before writing Sync.
local QueueLimit = 64 -- explicit UI/CPU safety budget, not assistant cap
local TypeLimit = 12 -- refuse rather than silently present an incomplete list

local function CheckHuman(army)
    if type(army) ~= 'number' or not ArmyBrains or not ArmyBrains[army] or not ArmyBrains[army].Human then
        return false
    end
    local humans = 0
    for _, brain in pairs(ArmyBrains) do if brain.Human then humans = humans + 1 end end
    return humans == 1
end
local function Reply(army, result)
    if type(army) ~= 'number' then return end
    result.army = army
    Sync.SquadAssemblyPreview = result
end

-- Called only with SecureUnits() and the engine command-source army. The UI
-- cannot pass an army number or arbitrary entity identifiers as arguments.
function Preview(core, units, army)
    if not CheckHuman(army) then return end
    if type(units) ~= 'table' or table.getn(units) ~= 1 then
        Reply(army, { status='select_one' }); return
    end
    local factory = units[1]
    local ok, eligible = pcall(function()
        return factory and not factory.Dead and factory:GetArmy() == army
            and EntityCategoryContains(categories.FACTORY, factory)
    end)
    if not ok or not eligible then Reply(army, { status='not_own_factory' }); return end
    local readOk, queue = pcall(function() return factory:GetCommandQueue() end)
    if not readOk or type(queue) ~= 'table' then Reply(army, { status='queue_unavailable' }); return end
    local n = table.getn(queue)
    if n > QueueLimit then Reply(army, { status='queue_too_long', limit=QueueLimit }); return end
    local candidate, why = core.CandidateFromQueue(queue)
    if not candidate then Reply(army, { status=why }); return end
    if table.getn(candidate) > TypeLimit then Reply(army, { status='too_many_types', limit=TypeLimit }); return end
    -- Reject unreasonably long blueprint strings rather than sending arbitrary
    -- UI payloads; the preview itself never acts on the type names.
    for _, item in ipairs(candidate) do
        if string.len(item.blueprint) > 64 then Reply(army, { status='invalid_blueprint' }); return end
    end
    local paused = 'unknown'
    local pauseOk, value = pcall(function() return factory:IsPaused() end)
    if pauseOk and type(value) == 'boolean' then paused = value and 'yes' or 'no' end
    local guarding = 'unknown'
    local guardOk, guarded = pcall(function() return factory:GetGuardedUnit() end)
    if guardOk then guarding = guarded and 'yes' or 'no' end
    Reply(army, { status='candidate', items=candidate, paused=paused, guarding=guarding, entries=n })
end
