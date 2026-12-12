-- One-human test observer. No orders, state edits, or address serialization.
local Enabled = false
local Active = setmetatable({}, { __mode = "k" })
local Marker = "__psgAuto08Registered"
local EventLimit = 1500
local SampleLimit = 1500
local QueueLimit = 24
local BatchLimit = 8
local EndTick = 36000 -- one hour of sim time, not wall clock
local eventCount, eventDropped = 0, 0
local sampleCount, errors = 0, 0
local nextWindow = 0
local eventSerial, captureMissed, followMissed = 0, 0, 0
local currentWindows = {}
local captureTick, captureUsed = -1, 0
local MaxCapturesPerTick = 4
local CaptureEvent -- assigned after Snapshot/Sample are defined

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
    eventSerial = eventSerial + 1
    local serial = eventSerial
    if eventCount >= EventLimit then eventDropped = eventDropped + 1; return end
    local guard = Safe(function() return factory:GetGuardedUnit() end, false)
    local fraction = "none"
    if built then fraction = Safe(function() return built:GetFractionComplete() end, "unknown") end
    local capture = "not_applicable"
    if kind == "start" or kind == "built" or kind == "failed" then
        capture = CaptureEvent(factory, serial)
        if capture ~= "captured" then captureMissed = captureMissed + 1 end
    end
    LOG("[PSG_AUTO08] event=" .. kind .. " seq=" .. serial .. " tick=" .. Clean(GetGameTick())
        .. " factory=" .. Clean(Id(factory)) .. " factory_bp=" .. Clean(Blueprint(factory))
        .. " guard=" .. Clean(Id(guard)) .. " built=" .. Clean(Id(built))
        .. " built_bp=" .. Clean(Blueprint(built)) .. " fraction=" .. Clean(fraction) .. " capture=" .. capture)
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
local function Sample(window, snapshot, tick, phase, seq)
    local priorTick = window.observedTick or "none"
    local priorQueue = window.description or "unknown"
    local old = window.previous or {}
    local entries = snapshot.entries
    local candidates, reverse, ambiguous = {}, {}, {}
    local failed = false
    if snapshot.count > QueueLimit then
        window.previous = {}
        window.nextId = window.nextId + 1
        local signature = "truncated:" .. snapshot.count
        if phase ~= "periodic" or signature ~= window.signature or tick - window.lastLog >= 100 then
            LOG("[PSG_AUTO08] sample phase=" .. phase .. " seq=" .. seq .. " prior_tick=" .. priorTick .. " tick=" .. tick .. " factory=" .. Clean(Id(window.factory))
                .. " window=" .. window.id .. " count=" .. snapshot.count .. " state=truncated_reset")
            sampleCount = sampleCount + 1
            window.signature, window.lastLog = signature, tick
        end
        window.observedTick, window.description = nil, nil
        return "truncated"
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
        window.observedTick, window.description = nil, nil
        LOG("[PSG_AUTO08] sample_error phase=" .. phase .. " seq=" .. seq .. " tick=" .. tick .. " factory=" .. Clean(Id(window.factory))
            .. " window=" .. window.id .. " reason=equality_reset")
        sampleCount = sampleCount + 1
        return false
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
    if phase ~= "periodic" or signature ~= window.signature or tick - window.lastLog >= 100 then
        LOG("[PSG_AUTO08] sample phase=" .. phase .. " seq=" .. seq .. " prior_tick=" .. priorTick .. " prior_queue=" .. priorQueue .. " tick=" .. tick .. " factory=" .. Clean(Id(window.factory))
            .. " window=" .. window.id .. " count=" .. snapshot.count .. " queue=" .. description)
        sampleCount = sampleCount + 1
        window.signature, window.lastLog = signature, tick
    end
    window.observedTick, window.description = tick, description
    return true
end
local function ReadSample(window, tick, phase, seq)
    local ok, result = pcall(function()
        local snapshot = Snapshot(window.factory)
        if not snapshot then error("queue_unavailable") end
        return Sample(window, snapshot, tick, phase, seq)
    end)
    if not ok then
        window.previous = {}; window.signature = false
        window.observedTick, window.description = nil, nil
        errors = errors + 1
        if sampleCount < SampleLimit then
            LOG("[PSG_AUTO08] sample_error phase=" .. phase .. " seq=" .. seq .. " tick=" .. tick
                .. " factory=" .. Clean(Id(window.factory)) .. " window=" .. window.id .. " reason=read_reset")
            sampleCount = sampleCount + 1
        end
        return false
    end
    return result
end
-- Guard chain is bounded only as a safety measure against cycles/corruption,
-- not as a limit on the number of assistants. Unknown chains are not guessed.
local function Root(factory)
    local seen, node = {}, factory
    for i = 1, 32 do
        if seen[node] then return nil, "guard_cycle" end
        seen[node] = true
        local ok, guard = pcall(function() return node:GetGuardedUnit() end)
        if not ok then return nil, "guard_error" end
        if not guard then return node, "ok" end
        if not Active[guard] or Active[guard] ~= Active[factory] then return nil, "guard_untracked" end
        node = guard
    end
    return nil, "guard_depth"
end
CaptureEvent = function(factory, serial)
    local tick = GetGameTick()
    if captureTick ~= tick then captureTick = tick; captureUsed = 0 end
    if sampleCount >= SampleLimit then return "sample_limit" end
    local root, why = Root(factory)
    if not root then return why end
    local window = currentWindows[root]
    if not window or root.Dead or not Active[root] then return "root_unwindowed" end
    if captureUsed >= MaxCapturesPerTick then return "tick_budget" end
    captureUsed = captureUsed + 1
    local captured = ReadSample(window, tick, "callback", tostring(serial))
    if captured == "truncated" then return "truncated" end
    if not captured then return "read_error" end
    if table.getn(window.pending) < 8 then
        table.insert(window.pending, tostring(serial))
        window.pendingTick = tick
    else
        followMissed = followMissed + 1
        return "captured_no_follow"
    end
    return "captured"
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
        LOG("[PSG_AUTO08] disabled=expected_one_human humans=" .. Clean(humans))
        return
    end
    Enabled = true
    LOG("[PSG_AUTO08] started human_armies=1 batch=8 queue_limit=24 discovery_ticks=50 window_ticks=200 capture_per_tick=4 stop_tick=36000")
    local cursor, known, windows = 1, {}, {}
    local lastDiscovery, windowStart, lastStatus = -50, -200, 0
    local limitLogged = false
    while GetGameTick() < EndTick and not Safe(function() return IsGameOver() end, false) do
        local tick = GetGameTick()
        if tick - lastDiscovery >= 50 then
            local ok, value = pcall(Discover, brain, army)
            if ok then known = value else errors = errors + 1; known = {} end
            lastDiscovery = tick
        end
        if tick - windowStart >= 200 then
            for _, previous in ipairs(windows) do
                followMissed = followMissed + table.getn(previous.pending)
            end
            windows = {}; currentWindows = {}; windowStart = tick
            local count = table.getn(known)
            if count > 0 and sampleCount < SampleLimit then
                for i = 1, math.min(count, BatchLimit) do
                    if cursor > count then cursor = 1 end
                    nextWindow = nextWindow + 1
                    local w = { factory=known[cursor], id=nextWindow, previous={}, pending={},
                        pendingTick=-1, nextId=0, signature=false, lastLog=-1000, lastPeriodic=-1000 }
                    table.insert(windows, w); currentWindows[w.factory] = w
                    cursor = cursor + 1
                end
            end
        end
        if sampleCount >= SampleLimit then
            for _, w in ipairs(windows) do followMissed = followMissed + table.getn(w.pending) end
            windows = {}; currentWindows = {}
            if not limitLogged then
                LOG("[PSG_AUTO08] samples_stopped reason=limit tick=" .. Clean(tick))
                limitLogged = true
            end
        end
        for _, window in ipairs(windows) do
            local f = window.factory
            if sampleCount < SampleLimit and Active[f] == army and not f.Dead
                and Safe(function() return f:GetArmy() end, false) == army then
                if table.getn(window.pending) > 0 and tick > window.pendingTick then
                    local seqs = table.concat(window.pending, ",")
                    window.pending = {}; window.pendingTick = -1
                    ReadSample(window, tick, "follow", seqs)
                    window.lastPeriodic = tick
                elseif tick - window.lastPeriodic >= 10 then
                    ReadSample(window, tick, "periodic", "none")
                    window.lastPeriodic = tick
                end
            else
                followMissed = followMissed + table.getn(window.pending)
                window.pending = {}; window.previous = {}; currentWindows[f] = nil
                window.observedTick, window.description = nil, nil
            end
        end
        if tick - lastStatus >= 600 then
            LOG("[PSG_AUTO08] status tick=" .. Clean(tick) .. " factories=" .. table.getn(known)
                .. " events=" .. eventCount .. " event_dropped=" .. eventDropped
                .. " samples=" .. sampleCount .. " capture_missed=" .. captureMissed
                .. " follow_missed=" .. followMissed .. " errors=" .. errors)
            lastStatus = tick
        end
        WaitTicks(2) -- scheduling cadence; actual timestamps are recorded, never assumed
    end
    for _, w in ipairs(windows) do followMissed = followMissed + table.getn(w.pending) end
    windows = {}; currentWindows = {}
    Enabled = false
    Active = setmetatable({}, { __mode = "k" })
    LOG("[PSG_AUTO08] finished reason=time_limit_or_game_over events=" .. eventCount .. " event_dropped=" .. eventDropped
        .. " samples=" .. sampleCount .. " capture_missed=" .. captureMissed .. " follow_missed=" .. followMissed .. " errors=" .. errors)
end
