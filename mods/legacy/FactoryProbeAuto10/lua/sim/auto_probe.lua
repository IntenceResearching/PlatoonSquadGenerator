-- Temporary passive one-human diagnostic. No gameplay commands or map search
-- for mobile units: watches only objects passed by factory callbacks.
local enabled = false
local active = setmetatable({}, { __mode = 'k' })
local marker = '__psgAuto10Registered'
local starts, startCount = {}, 0
local watches = {}
local events, samples, droppedStarts, droppedWatches, errors = 0, 0, 0, 0, 0
local droppedEvents, expiredStarts, nextWatch = 0, 0, 0
local EventLimit, SampleLimit, StartLimit, WatchLimit = 1200, 1800, 256, 48
local EndTick = 36000
local offsets = { 0, 2, 10, 30, 80 }

local function Safe(fn, fallback)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return fallback
end
local function Clean(value)
    local t = type(value)
    if t ~= 'number' and t ~= 'string' then return 'unknown' end
    local clean = string.gsub(tostring(value), '[^%w_%.%-]', '_')
    return clean
end
-- FAF has returned decimal string IDs in a real game; accept decimal strings
-- and safe integer numbers, normalizing to the same key without precision loss.
local function IdRead(unit)
    if not unit then return 'none', 'no_unit' end
    local ok, id = pcall(function() return unit:GetEntityId() end)
    if not ok then return 'unknown', 'read_error' end
    local status = type(id)
    if status == 'number' then
        if id ~= id or id < 0 or id > 9007199254740991 or math.floor(id) ~= id then return 'unknown', 'invalid_number' end
        id = string.format('%.0f', id)
    elseif status == 'string' then
        if not string.find(id, '^%d+$') then return 'unknown', 'invalid_string' end
        status = 'decimal_string'
    else
        return 'unknown', 'type_' .. status
    end
    id = string.gsub(id, '^0+', '')
    if id == '' then id = '0' end
    return id, status
end
local function Id(unit)
    local id = IdRead(unit)
    return id
end
local function Blueprint(unit)
    if not unit then return 'none' end
    return Safe(function() return unit:GetBlueprint().BlueprintId end, 'unknown')
end
local function Guard(factory)
    local ok, guard = pcall(function() return factory:GetGuardedUnit() end)
    if not ok then return 'unknown' end
    return Id(guard)
end
local function LogEvent(kind, factory, unit, extra)
    if events >= EventLimit then droppedEvents = droppedEvents + 1; return end
    events = events + 1
    LOG('[PSG_AUTO10] event=' .. kind .. ' tick=' .. Clean(GetGameTick())
        .. ' factory=' .. Clean(Id(factory)) .. ' guard=' .. Clean(Guard(factory))
        .. ' unit=' .. Clean(Id(unit)) .. ' bp=' .. Clean(Blueprint(unit)) .. ' ' .. extra)
end
local function Queue(unit)
    local ok, queue = pcall(function() return unit:GetCommandQueue() end)
    if not ok or type(queue) ~= 'table' then return 'unknown' end
    local n = table.getn(queue)
    local types = {}
    for i = 1, math.min(n, 8) do
        local item = queue[i]
        if type(item) ~= 'table' then table.insert(types, '?')
        else table.insert(types, Clean(item.commandType)) end
    end
    if n > 8 then table.insert(types, 'truncated') end
    if n == 0 then return 'empty' end
    return table.concat(types, ',')
end
local function Distance(unit, factory)
    local ok, result = pcall(function()
        local a, b = unit:GetPosition(), factory:GetPosition()
        local x, z = a[1] - b[1], a[3] - b[3]
        return math.floor(math.sqrt(x*x + z*z) * 10 + 0.5) / 10
    end)
    if not ok then return 'unknown' end
    return result
end
local function Sample(w, tick, phase)
    if samples >= SampleLimit then return end
    samples = samples + 1
    local u, f = w.unit, w.factory
    local alive = not Safe(function() return u.Dead == true end, true)
    local army = Safe(function() return u:GetArmy() end, 'unknown')
    LOG('[PSG_AUTO10] sample seq=' .. w.seq .. ' tick=' .. Clean(tick)
        .. ' age=' .. Clean(tick - w.tick) .. ' phase=' .. Clean(phase)
        .. ' factory=' .. Clean(Id(f)) .. ' unit=' .. Clean(Id(u))
        .. ' alive=' .. tostring(alive) .. ' army=' .. Clean(army)
        .. ' distance=' .. Clean(Distance(u, f)) .. ' queue=' .. Queue(u))
end
local function Emit(kind, factory, unit)
    if not enabled or not active[factory] then return end
    if Safe(function() return factory:GetArmy() end, false) ~= active[factory] then
        active[factory] = nil
        return
    end
    local id, idStatus = IdRead(unit)
    if kind == 'start' then
        local status = 'unavailable'
        if id ~= 'unknown' and id ~= 'none' then
            if starts[id] then status = 'duplicate'
            elseif startCount >= StartLimit then droppedStarts = droppedStarts + 1; status = 'budget'
            else
                starts[id] = {unit=unit, factory=factory, tick=GetGameTick(), guard=Guard(factory)}
                startCount = startCount + 1
                status = 'stored'
            end
        end
        LogEvent(kind, factory, unit, 'status=' .. status .. ' id_status=' .. idStatus)
    elseif kind == 'built' then
        local start = starts[id]
        local exact, equal, builder, startGuard, startTick = 'unknown', 'unknown', 'unknown', 'unknown', 'unknown'
        if start then
            exact = tostring(rawequal(start.unit, unit))
            equal = Safe(function() return tostring(start.unit == unit) end, 'error')
            builder = tostring(rawequal(start.factory, factory))
            startGuard, startTick = start.guard, start.tick
            starts[id] = nil; startCount = startCount - 1
        end
        local fraction = Safe(function() return unit:GetFractionComplete() end, 'unknown')
        local watch, watchSeq = 'not_started', 'none'
        if unit and table.getn(watches) < WatchLimit and samples < SampleLimit then
            nextWatch = nextWatch + 1
            watchSeq = nextWatch
            local w = {unit=unit, factory=factory, tick=GetGameTick(), seq=watchSeq, next=2}
            table.insert(watches, w)
            watch = 'started'
            -- Built callback can precede the engine's move-off and rally orders.
            Sample(w, GetGameTick(), 'callback')
        elseif unit then droppedWatches = droppedWatches + 1; watch = 'budget' end
        LogEvent(kind, factory, unit, 'start_tick=' .. Clean(startTick) .. ' start_guard=' .. Clean(startGuard)
            .. ' same_object=' .. exact .. ' equal=' .. equal .. ' same_builder=' .. builder
            .. ' fraction=' .. Clean(fraction) .. ' watch=' .. watch .. ' watch_seq=' .. Clean(watchSeq))
    else
        LogEvent(kind, factory, unit, 'status=observed')
    end
end
local function Event(kind, factory, unit)
    local ok = pcall(Emit, kind, factory, unit)
    if not ok then errors = errors + 1 end
end
local function OnStart(f, u) Event('start', f, u) end
local function OnBuilt(f, u) Event('built', f, u) end
local function OnFailed(f) Event('failed', f, nil) end
local function OnRemove(f)
    Event('removed', f, nil)
    active[f] = nil
end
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
    local _, idStatus = IdRead(f)
    LogEvent('registered', f, nil, 'status=observed id_status=' .. idStatus)
end
local function Discover(brain, army)
    local units = brain:GetListOfUnits(categories.FACTORY, false, false) or {}
    for _, f in ipairs(units) do
        if not f.Dead and Safe(function() return f:GetArmy() end, false) == army then
            local ok = pcall(Register, f, army)
            if not ok then errors = errors + 1 end
        end
    end
end
local function Update(tick)
    for i = table.getn(watches), 1, -1 do
        local w = watches[i]
        if tick - w.tick >= offsets[w.next] then
            Sample(w, tick, 'follow')
            -- Missed intervals are not fabricated or replayed.
            repeat w.next = w.next + 1 until not offsets[w.next] or tick - w.tick < offsets[w.next]
            if not offsets[w.next] then table.remove(watches, i) end
        end
    end
    -- Failed builds may never get a built callback. Bound lifetime as well as
    -- count; a very long build may intentionally lose its start observation.
    for id, start in pairs(starts) do
        if tick - start.tick >= 6000 or start.factory.Dead or start.unit.Dead then
            starts[id] = nil; startCount = startCount - 1; expiredStarts = expiredStarts + 1
        end
    end
end
function Run()
    local humans, brain, army = 0, nil, nil
    for index, candidate in pairs(ArmyBrains or {}) do
        if candidate.Human then humans = humans + 1; brain = candidate; army = index end
    end
    if humans ~= 1 then
        LOG('[PSG_AUTO10] disabled=expected_one_human humans=' .. Clean(humans))
        return
    end
    enabled = true
    LOG('[PSG_AUTO10] started human_armies=1 discovery_ticks=50 watch_limit=48 start_limit=256')
    local lastDiscovery, lastStatus = -50, 0
    while GetGameTick() < EndTick and not Safe(function() return IsGameOver() end, false) do
        local tick = GetGameTick()
        if tick - lastDiscovery >= 50 then
            if not pcall(Discover, brain, army) then errors = errors + 1 end
            lastDiscovery = tick
        end
        if not pcall(Update, tick) then errors = errors + 1 end
        if tick - lastStatus >= 600 then
            LOG('[PSG_AUTO10] status tick=' .. Clean(tick) .. ' events=' .. events .. ' samples=' .. samples
                .. ' starts=' .. startCount .. ' watches=' .. table.getn(watches)
                .. ' dropped_events=' .. droppedEvents .. ' expired_starts=' .. expiredStarts
                .. ' dropped_starts=' .. droppedStarts .. ' dropped_watches=' .. droppedWatches .. ' errors=' .. errors)
            lastStatus = tick
        end
        WaitTicks(2)
    end
    enabled = false
    starts = {}; watches = {}; startCount = 0
    active = setmetatable({}, { __mode = 'k' })
    LOG('[PSG_AUTO10] finished reason=time_limit_or_game_over events=' .. events .. ' samples=' .. samples
        .. ' dropped_events=' .. droppedEvents .. ' expired_starts=' .. expiredStarts
                .. ' dropped_starts=' .. droppedStarts .. ' dropped_watches=' .. droppedWatches .. ' errors=' .. errors)
end
