-- One-human test observer. No orders, state edits, or address serialization.
local Enabled = false
local Active = setmetatable({}, { __mode = "k" })
local Marker = "__psgAuto06Registered"
local LastSample = setmetatable({}, { __mode = "k" })
local EventLimit = 1500
local SampleLimit = 500
local QueueLimit = 24
local BatchLimit = 8
local EndTick = 36000 -- one hour of sim time, not wall clock
local eventCount, eventDropped = 0, 0
local sampleCount, sampleDropped, errors = 0, 0, 0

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
    LOG("[PSG_AUTO06] event=" .. kind .. " tick=" .. Clean(GetGameTick())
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
local function Matrix(left, right)
    local rows = {}
    for i, a in ipairs(left.entries) do
        local row = {}
        for j, b in ipairs(right.entries) do
            if a.valueType == "userdata" and b.valueType == "userdata" then
                row[j] = Eq(a.value, b.value)
            else
                row[j] = "-"
            end
        end
        rows[i] = table.concat(row)
    end
    if table.getn(rows) == 0 then return "empty" end
    return table.concat(rows, "/")
end
local function Describe(snapshot)
    local entries = {}
    for i, v in ipairs(snapshot.entries) do
        entries[i] = v.kind .. ":" .. v.bp .. ":" .. v.valueType
    end
    if table.getn(entries) == 0 then return "empty" end
    return table.concat(entries, ",")
end
local function Compare(factory, first, second, firstTick)
    if sampleCount >= SampleLimit then sampleDropped = sampleDropped + 1; return end
    local desc1, desc2 = Describe(first), Describe(second)
    local same, cross = Matrix(first, first), Matrix(first, second)
    local signature = first.count .. ";" .. second.count .. ";" .. desc1 .. ";" .. desc2 .. ";" .. same .. ";" .. cross
    local last = LastSample[factory]
    if last and last.signature == signature and GetGameTick() - last.tick < 600 then return end
    LastSample[factory] = { signature = signature, tick = GetGameTick() }
    LOG("[PSG_AUTO06] sample tick1=" .. Clean(firstTick) .. " tick2=" .. Clean(GetGameTick())
        .. " factory=" .. Clean(Id(factory)) .. " count1=" .. first.count .. " count2=" .. second.count
        .. " truncated1=" .. Clean(first.count > QueueLimit) .. " truncated2=" .. Clean(second.count > QueueLimit)
        .. " q1=" .. desc1 .. " q2=" .. desc2 .. " same1=" .. same .. " cross=" .. cross)
    sampleCount = sampleCount + 1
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
        LOG("[PSG_AUTO06] disabled=expected_one_human humans=" .. Clean(humans))
        return
    end
    Enabled = true
    LOG("[PSG_AUTO06] started human_armies=1 sample_batch=8 queue_limit=24 discovery_ticks=50 stop_tick=36000")
    local cursor, known, current, cycles = 1, {}, {}, 0
    while GetGameTick() < EndTick and not Safe(function() return IsGameOver() end, false) do
        local tick = GetGameTick()
        if math.mod(cycles, 5) == 0 then
            local ok, value = pcall(Discover, brain, army)
            if ok then known = value else errors = errors + 1; known = {} end
        end
        current = {}
        local count = table.getn(known)
        if count > 0 and sampleCount < SampleLimit then
            for i = 1, math.min(count, BatchLimit) do
                if cursor > count then cursor = 1 end
                local factory = known[cursor]
                cursor = cursor + 1
                if Active[factory] == army and not factory.Dead then
                    local ok, first = pcall(Snapshot, factory)
                    if ok and first and first.count > 0 then
                        table.insert(current, { factory = factory, snapshot = first, tick = tick })
                    elseif not ok then errors = errors + 1 end
                end
            end
        end
        WaitTicks(1)
        for _, item in ipairs(current) do
            if Active[item.factory] == army and not item.factory.Dead then
                local ok = pcall(function()
                    local second = Snapshot(item.factory)
                    if second then Compare(item.factory, item.snapshot, second, item.tick) end
                end)
                if not ok then errors = errors + 1 end
            end
        end
        -- Drop all retained queue values before the next cycle.
        current = {}
        cycles = cycles + 1
        if math.mod(cycles, 60) == 0 then
            LOG("[PSG_AUTO06] status tick=" .. Clean(GetGameTick()) .. " factories=" .. table.getn(known)
                .. " events=" .. eventCount .. " event_dropped=" .. eventDropped
                .. " samples=" .. sampleCount .. " sample_dropped=" .. sampleDropped .. " errors=" .. errors)
        end
        WaitTicks(9)
    end
    Enabled = false
    Active = setmetatable({}, { __mode = "k" })
    LastSample = setmetatable({}, { __mode = "k" })
    LOG("[PSG_AUTO06] finished reason=time_limit_or_game_over events=" .. eventCount .. " event_dropped=" .. eventDropped
        .. " samples=" .. sampleCount .. " sample_dropped=" .. sampleDropped .. " errors=" .. errors)
end
