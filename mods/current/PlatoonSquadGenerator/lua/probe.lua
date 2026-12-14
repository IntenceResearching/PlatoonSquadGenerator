-- Formation command probe. DIAGNOSTIC ONLY.
--
-- Purpose: settle one question that cannot be answered by reading FAF source -
-- what IsCommandDone(cmd) means for a GROUP formation order. This module never
-- touches the main runtime and never moves units the player did not hand it.
--
-- The probe deliberately does NOT clear commands: the inherited factory patrol
-- tail is left in place, because that tail is exactly what the real feature will
-- have to deal with.
--
-- Lua 5.0: no goto, no '%%', no compound assignment.

local Probe = {version = 5}

-- Every case logs these, nothing else, so two runs can be diffed directly.
local CASE_NAMES = {
    'flat',        -- group on open ground, nothing interferes
    'blocked',     -- an obstacle is placed in front of the group
    'stop',        -- one unit is stopped by the player mid-run
    'kill',        -- one unit is destroyed mid-run
    'unreachable', -- destination is water, group is land
}

local function num(v)
    if type(v) ~= 'number' or v ~= v then return 'nil' end
    return string.format('%.1f', v)
end

local function dist(a, b)
    local dx, dz = a[1] - b[1], a[3] - b[3]
    return math.sqrt(dx * dx + dz * dz)
end

local function queueSummary(u)
    local ok, q = pcall(function() return u:GetCommandQueue() end)
    if not ok or type(q) ~= 'table' then return 'queue=?', 0 end
    local head = 'none'
    if table.getn(q) > 0 and type(q[1]) == 'table' then
        head = tostring(q[1].commandType)
    end
    return head, table.getn(q)
end

-- One snapshot line per unit per sample. Every field is measured, none inferred.
local function sampleUnit(caseName, index, u, cmd, destination, origin)
    local ok, err = pcall(function()
        local head, count = queueSummary(u)
        local moving = 'nil'
        local okMove, mv = pcall(function() return u:IsMoving() end)
        if okMove then moving = tostring(mv) end
        local pos = u:GetPosition()
        local done = 'nil'
        if cmd then
            local okDone, d = pcall(function() return IsCommandDone(cmd) end)
            if okDone then done = tostring(d) else done = 'err' end
        end
        local dead = tostring(u.Dead == true)
        LOG(string.format(
            '[PSG_PROBE] case=%s tick=%d unit=%d done=%s moving=%s dead=%s head=%s n=%d d_origin=%s d_dest=%s',
            caseName, GetGameTick(), index, done, moving, dead, head, count,
            num(dist(pos, origin)), num(dist(pos, destination))))
    end)
    if not ok then
        LOG('[PSG_PROBE] case=' .. caseName .. ' sample_failed: ' .. tostring(err))
    end
end

-- When the UI does not hand us a destination, pick one automatically from the
-- group centre. 'flat'/'blocked'/'stop'/'kill' get a LAND point 80 m east; the
-- engine terrain functions are sim-side C calls, no map analyser is written.
-- 'unreachable' scans outward in 45-degree steps for the first point where
-- GetSurfaceHeight exceeds GetTerrainHeight (water). If none is found within
-- 200 m the case falls back to the land point and logs water_not_found so the
-- run is still useful (the command will simply succeed instead of failing).
local function terrainY(x, z)
    return math.max(GetTerrainHeight(x, z), GetSurfaceHeight(x, z))
end
local function autoDestination(origin, caseName)
    local cx, cz = origin[1], origin[3]
    if caseName == 'unreachable' then
        for r = 40, 200, 20 do
            for a = 0, 315, 45 do
                local rad = a * math.pi / 180
                local tx = cx + r * math.cos(rad)
                local tz = cz + r * math.sin(rad)
                local th = GetTerrainHeight(tx, tz)
                local sh = GetSurfaceHeight(tx, tz)
                if sh > th + 0.5 then
                    LOG(string.format('[PSG_PROBE] case=%s auto_dest water r=%d ang=%d', caseName, r, a))
                    return {tx, sh, tz}
                end
            end
        end
        LOG('[PSG_PROBE] case=' .. caseName .. ' water_not_found')
    end
    local tx, tz = cx + 80, cz
    LOG(string.format('[PSG_PROBE] case=%s auto_dest land x=%s z=%s', caseName, num(tx), num(tz)))
    return {tx, terrainY(tx, tz), tz}
end

-- Issue ONE group formation order for the whole set of units, then watch it.
-- 'Origin' is the group centre at issue time, kept so that 'no progress' can be
-- told apart from 'moved somewhere else' when a unit gets stuck.
function Probe.Run(caseName, units, destination, watchTicks)
    if not Probe.isKnownCase(caseName) then
        LOG('[PSG_PROBE] unknown_case=' .. tostring(caseName))
        return false
    end
    if type(units) ~= 'table' or table.getn(units) < 1 then
        LOG('[PSG_PROBE] case=' .. caseName .. ' no_units')
        return false
    end

    local origin = {0, 0, 0}
    for i = 1, table.getn(units) do
        local p = units[i]:GetPosition()
        origin[1], origin[2], origin[3] = origin[1] + p[1], origin[2] + p[2], origin[3] + p[3]
    end
    local n = table.getn(units)
    origin[1], origin[2], origin[3] = origin[1] / n, origin[2] / n, origin[3] / n

    if type(destination) ~= 'table' or type(destination[1]) ~= 'number' then
        destination = autoDestination(origin, caseName)
    end

    -- The single group order under test. Explicit formation, because NoFormation
    -- makes IssueFormMove a no-op (platoon.lua:4241).
    local cmd = IssueFormMove(units, destination, 'GrowthFormation', 0)

    LOG(string.format(
        '[PSG_PROBE] case=%s begin tick=%d units=%d cmd=%s dest=%s,%s,%s origin=%s,%s,%s',
        caseName, GetGameTick(), n, tostring(cmd ~= nil),
        num(destination[1]), num(destination[2]), num(destination[3]),
        num(origin[1]), num(origin[2]), num(origin[3])))

    local issued = GetGameTick()
    local interference = {logged = false}

    ForkThread(function()
        local elapsed = 0
        local lastDone = nil
        while elapsed < (watchTicks or 900) do
            WaitTicks(5)
            elapsed = elapsed + 5

            -- A player order is detectable as a change in queue head; record it
            -- once so the sample can explain a later 'stuck' reading.
            local alive = 0
            for i = 1, table.getn(units) do
                local u = units[i]
                if u and not u.Dead then
                    alive = alive + 1
                    sampleUnit(caseName, i, u, cmd, destination, origin)
                end
            end

            if not interference.logged and alive < table.getn(units) then
                interference.logged = true
                LOG(string.format('[PSG_PROBE] case=%s interference=dead tick=%d alive=%d',
                    caseName, GetGameTick(), alive))
            end

            local okDone, done = pcall(function() return IsCommandDone(cmd) end)
            if okDone and done ~= lastDone then
                lastDone = done
                LOG(string.format(
                    '[PSG_PROBE] case=%s done_changed tick=%d done=%s elapsed=%d alive=%d',
                    caseName, GetGameTick(), tostring(done), elapsed, alive))
            end
        end
        LOG(string.format('[PSG_PROBE] case=%s end tick=%d elapsed=%d',
            caseName, GetGameTick(), GetGameTick() - issued))
    end)
    return true
end

function Probe.isKnownCase(name)
    for i = 1, table.getn(CASE_NAMES) do
        if CASE_NAMES[i] == name then return true end
    end
    return false
end

-- FAF import() returns the module's ENVIRONMENT (the setfenv table), not the
-- return value. A 'local' table is invisible to the importer, so every other
-- module in this mod exposes a global accessor (GetRuntime, GetLocalization,
-- etc). Probe follows the same pattern: GetProbe is a global in the module env,
-- import(path).GetProbe() returns the table with Run/isKnownCase.
function GetProbe() return Probe end

return Probe
