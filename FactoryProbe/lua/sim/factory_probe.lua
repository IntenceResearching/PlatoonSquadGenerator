-- Opt-in, observational diagnostics only. No game orders or recurring threads.
local Active = setmetatable({}, { __mode = "k" })
local Written = 0
local Dropped = 0
local LogLimit = 2000
local QueueLimit = 24
local Marker = "__platoonFactoryProbe01"

local function Read(fn)
    local ok, value = pcall(fn)
    if ok and value ~= nil then return value end
    return "unavailable"
end

local function Id(unit)
    if not unit then return "none" end
    return Read(function() return unit:GetEntityId() end)
end

local function Blueprint(unit)
    if not unit then return "none" end
    return Read(function() return unit:GetBlueprint().BlueprintId end)
end

local function Clean(value)
    return string.gsub(tostring(value), "[^%w_%.%-]", "_")
end

local function Queue(unit)
    local ok, queue = pcall(function() return unit:GetCommandQueue() end)
    if not ok or type(queue) ~= "table" then return "unavailable", "unavailable" end
    local count = table.getn(queue)
    local parts = {}
    local limit = math.min(count, QueueLimit)
    for i = 1, limit do
        local order = queue[i]
        if type(order) == "table" then
            local kind = order.commandType or order.CommandType or order.type or "unknown"
            parts[i] = Clean(kind) .. ":" .. Clean(order.blueprintId or "-")
        else
            parts[i] = "invalid"
        end
    end
    if count > limit then table.insert(parts, "TRUNCATED") end
    if count == 0 then return 0, "empty" end
    return count, table.concat(parts, ",")
end

local function Emit(event, factory, built)
    if Written >= LogLimit then
        Dropped = Dropped + 1
        return
    end
    local queueCount, queue = Queue(factory)
    -- nil means no entity; never pass an error sentinel to entity methods.
    local currentOk, current = pcall(function() return factory.UnitBeingBuilt end)
    local guardOk, guard = pcall(function() return factory:GetGuardedUnit() end)
    local currentId, currentBp, guardId = "unavailable", "unavailable", "unavailable"
    if currentOk then
        currentId, currentBp = Id(current), Blueprint(current)
    end
    if guardOk then guardId = Id(guard) end
    local tick = Read(function() return GetGameTick() end)
    local fraction = "none"
    if built then fraction = Read(function() return built:GetFractionComplete() end) end
    local paused = Read(function() return factory:IsPaused() end)
    local building = Read(function() return factory:IsUnitState("Building") end)
    local army = Read(function() return factory:GetArmy() end)
    LOG("[PSG_PROBE] event=" .. Clean(event)
        .. " tick=" .. Clean(tick) .. " factory=" .. Clean(Id(factory))
        .. " army=" .. Clean(army) .. " factory_bp=" .. Clean(Blueprint(factory))
        .. " guard=" .. Clean(guardId) .. " building=" .. Clean(building)
        .. " paused=" .. Clean(paused) .. " current=" .. Clean(currentId)
        .. " current_bp=" .. Clean(currentBp)
        .. " built=" .. Clean(Id(built)) .. " built_bp=" .. Clean(Blueprint(built))
        .. " fraction=" .. Clean(fraction) .. " queue_n=" .. Clean(queueCount)
        .. " queue=" .. queue .. " repeat=unknown")
    Written = Written + 1
end

local function OnEvent(event, factory, built)
    -- Exceptions must not escape into FAF's construction callback.
    local ok, err = pcall(function()
        local entry = Active[factory]
        if not entry then return end
        local army = Read(function() return factory:GetArmy() end)
        if army ~= entry.army then
            Active[factory] = nil
            return
        end
        Emit(event, factory, built)
    end)
    if not ok then
        Dropped = Dropped + 1
        -- No repeated error logging from an engine callback.
    end
end

local function OnStart(factory, built) OnEvent("start_build_callback", factory, built) end
local function OnBuilt(factory, built) OnEvent("unit_built_callback", factory, built) end
local function OnFailed(factory) OnEvent("failed_build_callback", factory, nil) end
local function OnRemove(factory)
    pcall(function()
        if Active[factory] then
            Active[factory] = nil
        end
    end)
end

local function Eligible(unit)
    local ok, result = pcall(function()
        return not unit.Dead and EntityCategoryContains(categories.FACTORY, unit)
    end)
    return ok and result
end

function Start(units)
    local accepted, ineligible, invalid = 0, 0, 0
    local invalidArmyType = "none"
    local secured = table.getn(units or {})
    for _, factory in ipairs(units or {}) do
        if Eligible(factory) then
            -- Active is keyed by the entity itself, not by its displayed ID.
            -- Do not reject valid factories based on the type of a diagnostic ID.
            local army = Read(function() return factory:GetArmy() end)
            if type(army) == "number" then
                local marker = factory[Marker]
                if not marker then
                    marker = { start = false, built = false, failed = false, killed = false, captured = false, given = false }
                    factory[Marker] = marker
                end
                -- Remember each successful registration: retries must not duplicate callbacks.
                if not marker.start then
                    factory:AddOnStartBuildCallback(OnStart)
                    marker.start = true
                end
                if not marker.built then
                    factory:AddOnUnitBuiltCallback(OnBuilt, categories.ALLUNITS)
                    marker.built = true
                end
                if not marker.failed then
                    factory:AddUnitCallback(OnFailed, "OnFailedToBuild")
                    marker.failed = true
                end
                if not marker.killed then
                    factory:AddUnitCallback(OnRemove, "OnKilled")
                    marker.killed = true
                end
                if not marker.captured then
                    factory:AddUnitCallback(OnRemove, "OnCaptured")
                    marker.captured = true
                end
                if not marker.given then
                    factory:AddUnitCallback(OnRemove, "OnGiven")
                    marker.given = true
                end
                Active[factory] = { army = army }
                Emit("trace_start", factory, nil)
                accepted = accepted + 1
            else
                invalid = invalid + 1
                invalidArmyType = type(army)
            end
        else
            ineligible = ineligible + 1
        end
    end
    LOG("[PSG_PROBE] action=start selected_factories=" .. accepted
        .. " secured=" .. secured .. " ineligible=" .. ineligible .. " invalid=" .. invalid
        .. " invalid_army_type=" .. invalidArmyType
        .. " written=" .. Written .. " dropped=" .. Dropped)
end

function Snapshot(units)
    local accepted = 0
    for _, factory in ipairs(units or {}) do
        if Eligible(factory) then
            Emit("manual_snapshot", factory, nil)
            accepted = accepted + 1
        end
    end
    LOG("[PSG_PROBE] action=snapshot selected_factories=" .. accepted .. " written=" .. Written .. " dropped=" .. Dropped)
end

function Stop(units)
    local stopped = 0
    for _, factory in ipairs(units or {}) do
        if Active[factory] then
            Active[factory] = nil
            stopped = stopped + 1
        end
    end
    LOG("[PSG_PROBE] action=stop stopped=" .. stopped .. " written=" .. Written .. " dropped=" .. Dropped .. " callbacks_remain_inactive=true")
end
