-- One-human test observer. No orders, state edits, or address serialization.
local Enabled = false
local Active = setmetatable({}, { __mode = "k" })
local Marker = "__psgAuto07Registered"
local EventLimit = 1500
local SampleLimit = 1500
local QueueLimit = 24
local BatchLimit = 8
local EndTick = 36000 -- one hour of sim time, not wall clock
local eventCount, eventDropped = 0, 0
local sampleCount, errors = 0, 0
local nextWindow = 0

local function Safe(fn, fallback)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return fallback
end
local function Clean(v)
    return string.gsub(tostring(v), "[^%w_%.%-]", "_")
end
local function Id(u)
    if not u then return "none" end
    return Safe(function() return u:GetEntityId() end, "unknown")
end
local function Blueprint(u)
    if not u then return "none" end
    return Safe(function() return u:GetBlueprint().BlueprintId end, "unknown")
end
local function EmitEvent(kind, factory, built)
    if not Enabled or not Active[factory] then return end
    if Safe(function() return factory:GetArmy() end, false) ~= Active[factory] then
        Active[factory] = nil
        return
    end
    if eventCount >= EventLimit then eventDropped = eventDropped + 1; return end
    local guard = Safe(function() return factory:GetGuardedUnit() end, false)
    local fraction = "none"
    if built then fraction = Safe(function() return built:GetFractionComplete() end, "unknown") end
    LOG("[PSG_AUTO07] event=" .. kind .. " tick=" .. Clean(GetGameTick())
        .. " factory=" .. Clean(Id(factory)) .. " factory_bp=" .. Clean(Blueprint(factory))
        .. " guard=" .. Clean(Id(guard)) .. " built=" .. Clean(Id(built))
        .. " built_bp=" .. Clean(Blueprint(built)) .. " fraction=" .. Clean(fraction))
    eventCount = eventCount + 1
end
local function Event(kind, factory, built)
    local ok = pcall(EmitEvent, kind, factory, built)
    if not ok then errors = errors + 1 end
end
local function OnStart(factory, built) Event("start", factory, built) end
local function OnBuilt(factory, built) Event("built", factory, built) end
local function OnFailed(factory) Event("failed", factory, nil) end
local function OnRemove(factory) Active[factory] = nil end
local function Register(factory, army)
    if Active[factory] == army then return end
    local marker = factory[Marker]
    if not marker then
        marker = { start = false, built = false, failed = false, killed = false, captured = false, given = false }
        factory[Marker] = marker
    end
    if not marker.start then factory:AddOnStartBuildCallback(OnStart); marker.start = true end
    if not marker.built then factory:AddOnUnitBuiltCallback(OnBuilt, categories.ALLUNITS); marker.built = true end
    if not marker.failed then factory:AddUnitCallback(OnFailed, "OnFailedToBuild"); marker.failed = true end
    if not marker.killed then factory:AddUnitCallback(OnRemove, "OnKilled"); marker.killed = true end
    if not marker.captured then factory:AddUnitCallback(OnRemove, "OnCaptured"); marker.captured = true end
    if not marker.given then factory:AddUnitCallback(OnRemove, "OnGiven"); marker.given = true end
    Active[factory] = army
    Event("registered", factory, nil)
end
local function Snapshot(factory)
    local q = factory:GetCommandQueue()
    if type(q) ~= "table" then return nil end
    local n = table.getn(q)
    local result = { count = n, entries = {} }
    for i = 1, math.min(n, QueueLimit) do
        local entry = q[i]
        if type(entry) == "table" then
            result.entries[i] = { kind = Clean(entry.commandType or "unknown"),
                bp = Clean(entry.blueprintId or "none"), value = entry._c_object,
                valueType = type(entry._c_object) }
        else
            result.entries[i] = { kind = "invalid", bp = "none", valueType = "missing_entry" }
        end
    end
    return result
end
-- All equality comparisons are guarded. Only the matrix of booleans is logged;
-- userdata (or any reference type) is never converted to a string.
local function Eq(a, b)
    local ok, equal = pcall(function() return a == b end)
    if not ok then return "E" end
    if equal then return "1" end
    return "0"
end
-- IDs are local to one short factory window and assigned only by unambiguous
-- equality with the previous observed snapshot. They are not engine IDs.
local function Sample(window, snapshot, tick)
    local old = window.previous or {}
    local entries = snapshot.entries
    local candidates, reverse, ambiguous = {}, {}, {}
    local failed = false
    if snapshot.count > QueueLimit then
        window.previous = {}
        window.nextId = window.nextId + 1
        local signature = "truncated:" .. snapshot.count
        if signature ~= window.signature or tick - window.lastLog >= 100 then
            LOG("[PSG_AUTO07] sample tick=" .. tick .. " factory=" .. Clean(Id(window.factory))
                .. " window=" .. window.id .. " count=" .. snapshot.count .. " state=truncated_reset")
            sampleCount = sampleCount + 1
            window.signature, window.lastLog = signature, tick
        end
        return
    end
    for i, entry in ipairs(entries) do
        candidates[i] = {}
        if entry.valueType == "userdata" then
            -- Ensure two simultaneously present equal values cannot get distinct IDs.
            for j = 1, i - 1 do
                if entries[j].valueType == "userdata" then
                    local eq = Eq(entry.value, entries[j].value)
                    if eq == "E" then failed = true
                    elseif eq == "1" then ambiguous[i] = true; ambiguous[j] = true end
                end
            end
            for j, prior in ipairs(old) do
                if prior.value then
                    local eq = Eq(entry.value, prior.value)
                    if eq == "E" then failed = true
                    elseif eq == "1" then
                        table.insert(candidates[i], j)
                        reverse[j] = (reverse[j] or 0) + 1
                    end
                end
            end
        end
    end
    if failed then
        errors = errors + 1
        window.previous = {}
        window.signature = false
        LOG("[PSG_AUTO07] sample_error tick=" .. tick .. " factory=" .. Clean(Id(window.factory))
            .. " window=" .. window.id .. " reason=equality_reset")
        sampleCount = sampleCount + 1
        return
    end
    local now, parts = {}, {}
    for i, entry in ipairs(entries) do
        local token = "-"
        if entry.valueType == "userdata" then
            local n = table.getn(candidates[i])
            if ambiguous[i] or n > 1 or (n == 1 and reverse[candidates[i][1]] > 1) then
                token = "amb"
            elseif n == 1 then
                token = old[candidates[i][1]].token
            else
                window.nextId = window.nextId + 1
                token = tostring(window.nextId)
            end
            -- Ambiguous values are not retained as candidates for the next sample.
            if token ~= "amb" then now[i] = {value=entry.value, token=token} else now[i] = {} end
        else
            now[i] = {}
        end
        local typ = entry.valueType
        if typ == "userdata" then typ = "ud" end
        parts[i] = entry.kind .. ":" .. entry.bp .. ":" .. typ .. ":" .. token
    end
    -- Drop missing values immediately. Reappearance gets a new local ID.
    window.previous = now
    local description = "empty"
    if table.getn(parts) > 0 then description = table.concat(parts, ",") end
    local signature = snapshot.count .. ";" .. description
    if signature ~= window.signature or tick - window.lastLog >= 100 then
        LOG("[PSG_AUTO07] sample tick=" .. tick .. " factory=" .. Clean(Id(window.factory))
            .. " window=" .. window.id .. " count=" .. snapshot.count .. " queue=" .. description)
        sampleCount = sampleCount + 1
        window.signature, window.lastLog = signature, tick
    end
end
local function Discover(brain, army)
    local units = brain:GetListOfUnits(categories.FACTORY, false, false) or {}
    local eligible = {}
    for _, factory in ipairs(units) do
        if not factory.Dead and Safe(function() return factory:GetArmy() end, false) == army then
            local ok = pcall(Register, factory, army)
            if not ok then errors = errors + 1 end
            table.insert(eligible, factory)
        end
    end
    -- Sorting IDs makes the rotation independent of engine list ordering.
    table.sort(eligible, function(a, b) return tostring(Id(a)) < tostring(Id(b)) end)
    return eligible
end
function Run()
    local humans, brain, army = 0, nil, nil
    for index, candidate in pairs(ArmyBrains or {}) do
        if candidate.Human then humans = humans + 1; brain = candidate; army = index end
    end
    if humans ~= 1 then
        LOG("[PSG_AUTO07] disabled=expected_one_human humans=" .. Clean(humans))
        return
    end
    Enabled = true
    LOG("[PSG_AUTO07] started human_armies=1 batch=8 queue_limit=24 discovery_ticks=50 window_ticks=200 stop_tick=36000")
    local cursor, known, windows, cycles = 1, {}, {}, 0
    local limitLogged = false
    while GetGameTick() < EndTick and not Safe(function() return IsGameOver() end, false) do
        local tick = GetGameTick()
        if math.mod(cycles, 5) == 0 then
            local ok, value = pcall(Discover, brain, army)
            if ok then known = value else errors = errors + 1; known = {} end
        end
        if math.mod(cycles, 20) == 0 then
            -- Dropping windows releases every retained userdata reference.
            windows = {}
            local count = table.getn(known)
            if count > 0 and sampleCount < SampleLimit then
                for i = 1, math.min(count, BatchLimit) do
                    if cursor > count then cursor = 1 end
                    nextWindow = nextWindow + 1
                    table.insert(windows, { factory=known[cursor], id=nextWindow, previous={},
                        nextId=0, signature=false, lastLog=-1000 })
                    cursor = cursor + 1
                end
            end
        end
        if sampleCount >= SampleLimit then
            windows = {}
            if not limitLogged then
                LOG("[PSG_AUTO07] samples_stopped reason=limit tick=" .. Clean(tick))
                limitLogged = true
            end
        end
        for _, window in ipairs(windows) do
            local f = window.factory
            if sampleCount < SampleLimit and Active[f] == army and not f.Dead
                and Safe(function() return f:GetArmy() end, false) == army then
                local ok = pcall(function()
                    local snapshot = Snapshot(f)
                    if snapshot then Sample(window, snapshot, tick)
                    else
                        window.previous = {}; window.signature = false
                        errors = errors + 1
                    end
                end)
                if not ok then
                    window.previous = {}; window.signature = false
                    errors = errors + 1
                end
            else
                window.previous = {}
            end
        end
        cycles = cycles + 1
        if math.mod(cycles, 60) == 0 then
            LOG("[PSG_AUTO07] status tick=" .. Clean(tick) .. " factories=" .. table.getn(known)
                .. " events=" .. eventCount .. " event_dropped=" .. eventDropped
                .. " samples=" .. sampleCount .. " errors=" .. errors)
        end
        WaitTicks(10)
    end
    windows = {}
    Enabled = false
    Active = setmetatable({}, { __mode = "k" })
    LOG("[PSG_AUTO07] finished reason=time_limit_or_game_over events=" .. eventCount .. " event_dropped=" .. eventDropped
        .. " samples=" .. sampleCount .. " errors=" .. errors)
end
