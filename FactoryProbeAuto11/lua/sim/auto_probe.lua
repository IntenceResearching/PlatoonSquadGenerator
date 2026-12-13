-- Passive diagnostic; only discovers player factories, never orders units.
-- Local testing with one human army only; not a multiplayer safety claim.
local enabled = false
local active = setmetatable({}, { __mode = 'k' })
local marker = '__psgAuto11Registered'
local eventCount, sampleCount, errors = 0, 0, 0
local droppedEvents, missedCallbacks, missingSamples = 0, 0, 0
local EventLimit, SampleLimit, QueueLimit = 1200, 1800, 24
local BatchLimit, CallbackLimit, EndTick = 8, 4, 36000
local sampleTick, sampleTickCount = -1, 0

local function Safe(fn, fallback)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return fallback
end
local function Clean(value)
    local kind = type(value)
    if kind ~= 'string' and kind ~= 'number' and kind ~= 'boolean' then return 'unknown' end
    local result = string.gsub(tostring(value), '[^%w_%.%-]', '_')
    return result
end
local function Id(unit)
    if not unit then return 'none' end
    local v = Safe(function() return unit:GetEntityId() end, 'unknown')
    if type(v) == 'number' then
        if v ~= v or v < 0 or v > 9007199254740991 or math.floor(v) ~= v then return 'unknown' end
        v = string.format('%.0f', v)
    elseif type(v) ~= 'string' or not string.find(v, '^%d+$') then return 'unknown' end
    v = string.gsub(v, '^0+', '')
    if v == '' then v = '0' end
    return v
end
local function Bp(unit)
    if not unit then return 'none' end
    return Safe(function() return unit:GetBlueprint().BlueprintId end, 'unknown')
end
local function Guard(factory)
    local ok, unit = pcall(function() return factory:GetGuardedUnit() end)
    if not ok then return 'unknown' end
    return Id(unit)
end
local function FactorySnapshot(factory)
    local ok, q = pcall(function() return factory:GetCommandQueue() end)
    local count, queue = 'unknown', 'unknown'
    if ok and type(q) == 'table' then
        count = table.getn(q)
        local parts = {}
        for i = 1, math.min(count, QueueLimit) do
            local item = q[i]
            if type(item) ~= 'table' then table.insert(parts, 'invalid')
            else table.insert(parts, Clean(item.commandType) .. ':' .. Clean(item.blueprintId)) end
        end
        if count > QueueLimit then table.insert(parts, 'truncated') end
        if count == 0 then queue = 'empty' else queue = table.concat(parts, ',') end
    end
    local currentOk, current = pcall(function() return factory.UnitBeingBuilt end)
    local currentId, currentBp, fraction = 'unknown', 'unknown', 'unknown'
    if currentOk then
        currentId, currentBp = Id(current), Bp(current)
        if current then fraction = Safe(function() return current:GetFractionComplete() end, 'unknown')
        else fraction = 'none' end
    end
    return 'guard=' .. Clean(Guard(factory))
        .. ' paused=' .. Clean(Safe(function() return factory:IsPaused() end, 'unknown'))
        .. ' building=' .. Clean(Safe(function() return factory:IsUnitState('Building') end, 'unknown'))
        .. ' orders=' .. Clean(Safe(function() return factory:GetNumBuildOrders(categories.ALLUNITS) end, 'unknown'))
        .. ' current=' .. Clean(currentId) .. ' current_bp=' .. Clean(currentBp)
        .. ' current_fraction=' .. Clean(fraction)
        .. ' queue_n=' .. Clean(count) .. ' queue=' .. queue
end
local function Snapshot(factory, tick, phase, serial)
    if sampleCount >= SampleLimit then missingSamples = missingSamples + 1; return false end
    local ok, state = pcall(FactorySnapshot, factory)
    if not ok then errors = errors + 1; missingSamples = missingSamples + 1; return false end
    sampleCount = sampleCount + 1
    LOG('[PSG_AUTO11] sample tick=' .. Clean(tick) .. ' phase=' .. phase .. ' seq=' .. Clean(serial)
        .. ' factory=' .. Clean(Id(factory)) .. ' factory_bp=' .. Clean(Bp(factory)) .. ' ' .. state)
    return true
end
local function Event(kind, factory, unit)
    if not enabled or not active[factory] then return end
    local ok = pcall(function()
        if Safe(function() return factory:GetArmy() end, false) ~= active[factory] then
            active[factory] = nil; return
        end
        if eventCount >= EventLimit then droppedEvents = droppedEvents + 1; return end
        eventCount = eventCount + 1
        local serial, tick = eventCount, GetGameTick()
        local captured = 'not_applicable'
        if kind == 'start' or kind == 'built' then
            if tick ~= sampleTick then sampleTick, sampleTickCount = tick, 0 end
            if sampleTickCount >= CallbackLimit then missedCallbacks = missedCallbacks + 1; captured = 'tick_budget'
            else
                sampleTickCount = sampleTickCount + 1
                if Snapshot(factory, tick, 'callback', serial) then captured = 'captured'
                else missedCallbacks = missedCallbacks + 1; captured = 'unavailable' end
            end
        end
        local fraction = 'none'
        if unit then fraction = Safe(function() return unit:GetFractionComplete() end, 'unknown') end
        LOG('[PSG_AUTO11] event=' .. kind .. ' seq=' .. serial .. ' tick=' .. Clean(tick)
            .. ' factory=' .. Clean(Id(factory)) .. ' guard=' .. Clean(Guard(factory))
            .. ' unit=' .. Clean(Id(unit)) .. ' bp=' .. Clean(Bp(unit))
            .. ' fraction=' .. Clean(fraction) .. ' capture=' .. captured)
    end)
    if not ok then errors = errors + 1 end
end
local function OnStart(f, u) Event('start', f, u) end
local function OnBuilt(f, u) Event('built', f, u) end
local function OnFailed(f) Event('failed', f, nil) end
local function OnRemove(f) Event('removed', f, nil); active[f] = nil end
local function Register(f, army)
    if active[f] == army then return end
    local mark = f[marker]
    if not mark then mark = {}; f[marker] = mark end
    if not mark.start then f:AddOnStartBuildCallback(OnStart); mark.start = true end
    if not mark.built then f:AddOnUnitBuiltCallback(OnBuilt, categories.ALLUNITS); mark.built = true end
    if not mark.failed then f:AddUnitCallback(OnFailed, 'OnFailedToBuild'); mark.failed = true end
    if not mark.killed then f:AddUnitCallback(OnRemove, 'OnKilled'); mark.killed = true end
    if not mark.captured then f:AddUnitCallback(OnRemove, 'OnCaptured'); mark.captured = true end
    if not mark.given then f:AddUnitCallback(OnRemove, 'OnGiven'); mark.given = true end
    active[f] = army
    Event('registered', f, nil)
end
local function Discover(brain, army)
    local units = brain:GetListOfUnits(categories.FACTORY, false, false) or {}
    local known = {}
    for _, f in ipairs(units) do
        if not f.Dead and Safe(function() return f:GetArmy() end, false) == army then
            local ok = pcall(Register, f, army)
            if not ok then errors = errors + 1 end
            if active[f] == army then table.insert(known, f) end
        end
    end
    -- Only for diagnostic rotation. Unknown IDs may tie; this is never used
    -- for gameplay, and does not establish multiplayer determinism.
    table.sort(known, function(a,b) return Id(a) < Id(b) end)
    return known
end
function Run()
    local humans, brain, army = 0, nil, nil
    for index, candidate in pairs(ArmyBrains or {}) do
        if candidate.Human then humans = humans + 1; brain = candidate; army = index end
    end
    if humans ~= 1 then LOG('[PSG_AUTO11] disabled=expected_one_human humans=' .. Clean(humans)); return end
    enabled = true
    LOG('[PSG_AUTO11] started human_armies=1 batch=8 queue_limit=24 callback_per_tick=4')
    local lastDiscovery, lastWindow, lastStatus, cursor = -50, -200, 0, 1
    local known, windows = {}, {}
    while GetGameTick() < EndTick and not Safe(function() return IsGameOver() end, false) do
        local tick = GetGameTick()
        if tick - lastDiscovery >= 50 then
            local ok, value = pcall(Discover, brain, army)
            if ok then known = value else errors = errors + 1; known = {} end
            lastDiscovery = tick
        end
        if tick - lastWindow >= 200 then
            windows = {}; lastWindow = tick
            local n = table.getn(known)
            for i = 1, math.min(n, BatchLimit) do
                if cursor > n then cursor = 1 end
                table.insert(windows, { factory=known[cursor], last=-10 })
                cursor = cursor + 1
            end
        end
        for _, window in ipairs(windows) do
            local ok = pcall(function()
                local f = window.factory
                if tick - window.last >= 10 and not f.Dead and active[f] == army
                    and Safe(function() return f:GetArmy() end, false) == army then
                    Snapshot(f, tick, 'periodic', 'none'); window.last = tick
                end
            end)
            if not ok then errors = errors + 1 end
        end
        if tick - lastStatus >= 600 then
            LOG('[PSG_AUTO11] status tick=' .. Clean(tick) .. ' events=' .. eventCount
                .. ' samples=' .. sampleCount .. ' dropped_events=' .. droppedEvents
                .. ' missed_callbacks=' .. missedCallbacks .. ' missing_samples=' .. missingSamples .. ' errors=' .. errors)
            lastStatus = tick
        end
        WaitTicks(2)
    end
    enabled = false; windows = {}; known = {}; active = setmetatable({}, { __mode = 'k' })
    LOG('[PSG_AUTO11] finished reason=time_limit_or_game_over events=' .. eventCount
        .. ' samples=' .. sampleCount .. ' dropped_events=' .. droppedEvents
        .. ' missed_callbacks=' .. missedCallbacks .. ' missing_samples=' .. missingSamples .. ' errors=' .. errors)
end
