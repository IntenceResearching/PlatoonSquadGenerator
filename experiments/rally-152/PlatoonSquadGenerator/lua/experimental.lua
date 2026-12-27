-- v142: which squad the experimental takes, and how many squads it leads.
-- The rules are the owner's, written down in docs/design/TRAJECTORY.md 11.1 and
-- 11.5.2; this file is the arithmetic behind them, with no orders and no state.
--
-- A candidate is plain data, prepared in the sim:
--
--   { id = <squad id>, sent = false, manual = false, explicit = false,
--     baseTier = 3,
--     aaTier = 0,                       -- 0 = no anti-air, else 1..3
--     heavy = { t3 = 2, t2 = 1, t1 = 0, score = <sum of unit weights> },
--     center = {x, y, z} }
--
-- `heavy.score` comes from heavy.lua (HP x ground DPS, x2 on T3, cheap
-- amphibious halved), so "heavy" here means the same thing it means there.
local Module = {}

Module.MAX_LEADS = 2

local function num(value, fallback)
    local n = tonumber(value)
    if type(n) ~= 'number' or n ~= n then return fallback end
    return n
end

local function tierOf(candidate, key)
    return num(candidate and candidate[key], 0)
end

local function heavyOf(candidate)
    return type(candidate) == 'table' and type(candidate.heavy) == 'table' and candidate.heavy or {}
end

-- Everything the owner asked for, in the order they asked for it (11.5.2):
--   1. the squad the player marked for the experimental;
--   2. a squad with anti-air, by the tier of that anti-air (T3 > T2 > T1);
--   3. otherwise by the heavy count, tier by tier (T3 > T2 > T1), the literal
--      `totalHEAVYcount: Т3>T2>T1` of the formula;
--   4. the weighted heavy score, then the base tier, then the lower id, so two
--      clients with the same state always pick the same squad.
-- Anti-air is a bonus, never a requirement (the owner's answer): a squad without
-- it simply sorts after one with it and is still eligible.
function Module.Compare(a, b)
    local ax, bx = a.explicit == true, b.explicit == true
    if ax ~= bx then return ax end
    local aa1, aa2 = tierOf(a, 'aaTier'), tierOf(b, 'aaTier')
    if aa1 ~= aa2 then return aa1 > aa2 end
    local ah, bh = heavyOf(a), heavyOf(b)
    for _, tier in ipairs({'t3', 't2', 't1'}) do
        local left, right = num(ah[tier], 0), num(bh[tier], 0)
        if left ~= right then return left > right end
    end
    local as, bs = num(ah.score, 0), num(bh.score, 0)
    if as ~= bs then return as > bs end
    local at, bt = tierOf(a, 'baseTier'), tierOf(b, 'baseTier')
    if at ~= bt then return at > bt end
    return num(a.id, 0) < num(b.id, 0)
end

-- Why this squad: one word for the log, as 11.5.2 asks
-- (`experimental_squad_pick squad=<id> reason=<explicit|aa3|aa2|aa1|heavy>`).
function Module.Reason(candidate)
    if candidate.explicit == true then return 'explicit' end
    local aa = tierOf(candidate, 'aaTier')
    if aa >= 1 then return 'aa' .. tostring(aa) end
    return 'heavy'
end

-- Squads that may still be taken: not sent, no manual order from the player
-- (11.5.3: an explicit mark never overrides the player's own order).
function Module.Eligible(candidates)
    local out = {}
    for index = 1, table.getn(candidates or {}) do
        local candidate = candidates[index]
        if type(candidate) == 'table' and candidate.sent ~= true and candidate.manual ~= true then
            out[table.getn(out) + 1] = candidate
        end
    end
    table.sort(out, Module.Compare)
    return out
end

-- The first pick, or nil when nothing may be taken.
function Module.Pick(candidates)
    local ranked = Module.Eligible(candidates)
    local first = ranked[1]
    if not first then return nil end
    return first, Module.Reason(first)
end

local function Distance(a, b)
    local dx = num(a[1], 0) - num(b[1], 0)
    local dy = num(a[2], 0) - num(b[2], 0)
    local dz = num(a[3], 0) - num(b[3], 0)
    return math.sqrt(dx * dx + dy * dy + dz * dz)
end

-- Two squads for one experimental (11.1): the closest ones, ties to the lower
-- id, and a squad that cannot walk this trajectory is passed over. When the
-- player marked one squad, that squad leads and the second is the closest to
-- *it*, not to the experimental (11.5.3), so the merged squad is not a thin line
-- across the whole map.
-- `fits(squad)` is the caller's passability check; nil means "everything fits".
function Module.Leads(experimental, squads, fits, limit)
    limit = num(limit, Module.MAX_LEADS)
    if limit < 1 then return {} end
    local center = type(experimental) == 'table' and experimental.center or nil
    if type(center) ~= 'table' then return {} end
    local candidates = {}
    for index = 1, table.getn(squads or {}) do
        local squad = squads[index]
        local ok = type(squad) == 'table' and squad.sent ~= true and type(squad.center) == 'table'
        if ok and fits then ok = fits(squad) and true or false end
        if ok then candidates[table.getn(candidates) + 1] = squad end
    end

    local chosen = {}
    local first = nil
    for index = 1, table.getn(candidates) do
        if candidates[index].explicit == true and not first then first = candidates[index] end
    end
    if first then
        chosen[1] = {squad = first, distance = Distance(center, first.center)}
        local pivot = first.center
        local rest = {}
        for index = 1, table.getn(candidates) do
            if candidates[index] ~= first then rest[table.getn(rest) + 1] = candidates[index] end
        end
        table.sort(rest, function(a, b)
            local da, db = Distance(pivot, a.center), Distance(pivot, b.center)
            if da ~= db then return da < db end
            return num(a.id, 0) < num(b.id, 0)
        end)
        for index = 1, table.getn(rest) do
            if table.getn(chosen) >= limit then break end
            chosen[table.getn(chosen) + 1] = {squad = rest[index], distance = Distance(pivot, rest[index].center)}
        end
        return chosen
    end

    table.sort(candidates, function(a, b)
        local da, db = Distance(center, a.center), Distance(center, b.center)
        if da ~= db then return da < db end
        return num(a.id, 0) < num(b.id)
    end)
    for index = 1, table.getn(candidates) do
        if table.getn(chosen) >= limit then break end
        chosen[table.getn(chosen) + 1] = {squad = candidates[index], distance = Distance(center, candidates[index].center)}
    end
    return chosen
end

-- 11.4: the experimental goes on top of the plan, never into it. The panel shows
-- the usual "N/M" for the ordinary units plus a separate mark for the
-- experimental, and the log records the sum so a game can be audited.
function Module.AbovePlan(planTotal, hasExperimental)
    local plan = math.floor(num(planTotal, 0) + 0.5)
    local extra = hasExperimental and 1 or 0
    return {plan = plan, extra = extra, total = plan + extra, marker = 'experimental_above_plan'}
end

function Module.GetExperimental()
    -- v150: registration. The mod is never told about an experimental: it looks for
-- them. `IsExperimental` answers from the blueprint alone (category EXPERIMENTAL),
-- and `Registry` keeps the list stable across scans: a unit keeps the tick it was
-- first seen on, and one that is missing now is reported instead of silently
-- staying in the list.
function Module.IsExperimental(blueprint)
    if type(blueprint) ~= 'table' then return false end
    local hash = blueprint.CategoriesHash
    if type(hash) == 'table' and hash.EXPERIMENTAL == true then return true end
    local categories = blueprint.Categories
    if type(categories) == 'table' then
        local index
        for index = 1, table.getn(categories) do
            if categories[index] == 'EXPERIMENTAL' then return true end
        end
    end
    return false
end

function Module.Registry(seen, previous, tick)
    local registry, lost = {}, {}
    previous = previous or {}
    local index
    for index = 1, table.getn(seen or {}) do
        local entry = seen[index]
        if entry and entry.id then
            local old = previous[entry.id]
            registry[entry.id] = {id = entry.id, blueprint = entry.blueprint,
                position = entry.position, since = old and old.since or tick,
                leads = old and old.leads or {}}
        end
    end
    for id, entry in pairs(previous) do
        if not registry[id] then lost[table.getn(lost) + 1] = entry end
    end
    return registry, lost
end

-- v151 (owner's rule): the experimental squad is initialised by ONE of two
-- conditions -- the experimental is idle, or it stands inside the player's zone.
-- Nothing is reserved for squads before such an experimental is identified: no
-- idle/inside experimental, no taking. The zone is our own, drawn like SCD's domain
-- (owner's reference: SCD v69, lua/sim/domain_visual_prototype.lua, a rectangle
-- taken from the shape and IsInsideBounds), but the shape is the player's choice.
Module.SHAPES = {circle = true, square = true}
Module.TAKE_MIN, Module.TAKE_MAX, Module.TAKE_DEFAULT = 1, 5, 2
Module.EXPERIMENTAL_MAX = 3

function Module.Zone(shape, x, z, radius)
    if not Module.SHAPES[shape] then shape = 'circle' end
    return {shape = shape, x = x, z = z, radius = radius}
end

-- Circle: distance from the centre. Square: the SCD way, a bounding rectangle.
function Module.Inside(zone, x, z, margin)
    if type(zone) ~= 'table' then return false end
    if type(x) ~= 'number' or type(z) ~= 'number' then return false end
    local radius = (zone.radius or 0) + (margin or 0)
    if zone.shape == 'square' then
        return math.abs(x - zone.x) <= radius and math.abs(z - zone.z) <= radius
    end
    local dx, dz = x - zone.x, z - zone.z
    return dx * dx + dz * dz <= radius * radius
end

-- One of the two conditions is enough; both are read, never assumed.
function Module.Qualifies(experimental, zone)
    if type(experimental) ~= 'table' then return false, 'none' end
    if experimental.idle == true then return true, 'idle' end
    local position = experimental.position
    if type(position) == 'table' and Module.Inside(zone, position[1], position[3]) then
        return true, 'zone'
    end
    return false, 'outside'
end

-- v152 (owner's clarification): the take is how many squads join the mass attack in
-- TOTAL, not per experimental -- "as if you selected three experimentals and a hundred
-- units, five squads of twenty, and ordered them all in one formation at once". The
-- experimentals are capped at three, so the biggest wave is three of them plus five
-- squads, and the squads are split between the leaders as evenly as the count allows.
function Module.Take(value)
    local take = tonumber(value)
    if take == nil then -- Who leads what, once the experimentals are identified. `experimentals` is the list
-- already filtered by Module.Qualifies; `squads` is the ready list in the order the
-- caller wants them taken. No identified experimental means no plan at all: squads are
-- never reserved for a leader that is not there, and the take is a total for the wave.
function Module.Plan(experimentals, squads, take)
    local leaders = {}
    local index
    for index = 1, table.getn(experimentals or {}) do
        if table.getn(leaders) >= Module.EXPERIMENTAL_MAX then break end
        leaders[table.getn(leaders) + 1] = experimentals[index]
    end
    if table.getn(leaders) == 0 then return nil, 'no_experimental' end
    local total = Module.Take(take)
    local picked = {}
    for index = 1, table.getn(squads or {}) do
        if table.getn(picked) >= total then break end
        picked[table.getn(picked) + 1] = squads[index]
    end
    if table.getn(picked) == 0 then return nil, 'no_squads' end
    -- Even split, the wave's first leaders get the remainder: 5 among 3 is 2, 2, 1.
    local split = {}
    local base = math.floor(table.getn(picked) / table.getn(leaders))
    local extra = table.getn(picked) - base * table.getn(leaders)
    for index = 1, table.getn(leaders) do
        split[leaders[index].id] = base + (index <= extra and 1 or 0)
    end
    return {leaders = leaders, squads = picked, split = split, take = total}
end

return Module.TAKE_DEFAULT end
    if take < Module.TAKE_MIN then take = Module.TAKE_MIN end
    if take > Module.TAKE_MAX then take = Module.TAKE_MAX end
    return math.floor(take)
end

-- Who leads what, once the experimentals are identified. `experimentals` is the list
-- already filtered by Module.Qualifies; `squads` is the ready list in the order the
-- caller wants them taken. No identified experimental means no plan at all: squads are
-- never reserved for a leader that is not there, and the take is a total for the wave.
function Module.Plan(experimentals, squads, take)
    local leaders = {}
    local index
    for index = 1, table.getn(experimentals or {}) do
        if table.getn(leaders) >= Module.EXPERIMENTAL_MAX then break end
        leaders[table.getn(leaders) + 1] = experimentals[index]
    end
    if table.getn(leaders) == 0 then return nil, 'no_experimental' end
    local total = Module.Take(take)
    local picked = {}
    for index = 1, table.getn(squads or {}) do
        if table.getn(picked) >= total then break end
        picked[table.getn(picked) + 1] = squads[index]
    end
    if table.getn(picked) == 0 then return nil, 'no_squads' end
    -- Even split, the wave's first leaders get the remainder: 5 among 3 is 2, 2, 1.
    local split = {}
    local base = math.floor(table.getn(picked) / table.getn(leaders))
    local extra = table.getn(picked) - base * table.getn(leaders)
    for index = 1, table.getn(leaders) do
        split[leaders[index].id] = base + (index <= extra and 1 or 0)
    end
    return {leaders = leaders, squads = picked, split = split, take = total}
end

return Module
end

-- v150: registration. The mod is never told about an experimental: it looks for
-- them. `IsExperimental` answers from the blueprint alone (category EXPERIMENTAL),
-- and `Registry` keeps the list stable across scans: a unit keeps the tick it was
-- first seen on, and one that is missing now is reported instead of silently
-- staying in the list.
function Module.IsExperimental(blueprint)
    if type(blueprint) ~= 'table' then return false end
    local hash = blueprint.CategoriesHash
    if type(hash) == 'table' and hash.EXPERIMENTAL == true then return true end
    local categories = blueprint.Categories
    if type(categories) == 'table' then
        local index
        for index = 1, table.getn(categories) do
            if categories[index] == 'EXPERIMENTAL' then return true end
        end
    end
    return false
end

function Module.Registry(seen, previous, tick)
    local registry, lost = {}, {}
    previous = previous or {}
    local index
    for index = 1, table.getn(seen or {}) do
        local entry = seen[index]
        if entry and entry.id then
            local old = previous[entry.id]
            registry[entry.id] = {id = entry.id, blueprint = entry.blueprint,
                position = entry.position, since = old and old.since or tick,
                leads = old and old.leads or {}}
        end
    end
    for id, entry in pairs(previous) do
        if not registry[id] then lost[table.getn(lost) + 1] = entry end
    end
    return registry, lost
end

-- v151 (owner's rule): the experimental squad is initialised by ONE of two
-- conditions -- the experimental is idle, or it stands inside the player's zone.
-- Nothing is reserved for squads before such an experimental is identified: no
-- idle/inside experimental, no taking. The zone is our own, drawn like SCD's domain
-- (owner's reference: SCD v69, lua/sim/domain_visual_prototype.lua, a rectangle
-- taken from the shape and IsInsideBounds), but the shape is the player's choice.
Module.SHAPES = {circle = true, square = true}
Module.TAKE_MIN, Module.TAKE_MAX, Module.TAKE_DEFAULT = 1, 5, 2
Module.EXPERIMENTAL_MAX = 3

function Module.Zone(shape, x, z, radius)
    if not Module.SHAPES[shape] then shape = 'circle' end
    return {shape = shape, x = x, z = z, radius = radius}
end

-- Circle: distance from the centre. Square: the SCD way, a bounding rectangle.
function Module.Inside(zone, x, z, margin)
    if type(zone) ~= 'table' then return false end
    if type(x) ~= 'number' or type(z) ~= 'number' then return false end
    local radius = (zone.radius or 0) + (margin or 0)
    if zone.shape == 'square' then
        return math.abs(x - zone.x) <= radius and math.abs(z - zone.z) <= radius
    end
    local dx, dz = x - zone.x, z - zone.z
    return dx * dx + dz * dz <= radius * radius
end

-- One of the two conditions is enough; both are read, never assumed.
function Module.Qualifies(experimental, zone)
    if type(experimental) ~= 'table' then return false, 'none' end
    if experimental.idle == true then return true, 'idle' end
    local position = experimental.position
    if type(position) == 'table' and Module.Inside(zone, position[1], position[3]) then
        return true, 'zone'
    end
    return false, 'outside'
end

-- v152 (owner's clarification): the take is how many squads join the mass attack in
-- TOTAL, not per experimental -- "as if you selected three experimentals and a hundred
-- units, five squads of twenty, and ordered them all in one formation at once". The
-- experimentals are capped at three, so the biggest wave is three of them plus five
-- squads, and the squads are split between the leaders as evenly as the count allows.
function Module.Take(value)
    local take = tonumber(value)
    if take == nil then -- Who leads what, once the experimentals are identified. `experimentals` is the list
-- already filtered by Module.Qualifies; `squads` is the ready list in the order the
-- caller wants them taken. No identified experimental means no plan at all: squads are
-- never reserved for a leader that is not there, and the take is a total for the wave.
function Module.Plan(experimentals, squads, take)
    local leaders = {}
    local index
    for index = 1, table.getn(experimentals or {}) do
        if table.getn(leaders) >= Module.EXPERIMENTAL_MAX then break end
        leaders[table.getn(leaders) + 1] = experimentals[index]
    end
    if table.getn(leaders) == 0 then return nil, 'no_experimental' end
    local total = Module.Take(take)
    local picked = {}
    for index = 1, table.getn(squads or {}) do
        if table.getn(picked) >= total then break end
        picked[table.getn(picked) + 1] = squads[index]
    end
    if table.getn(picked) == 0 then return nil, 'no_squads' end
    -- Even split, the wave's first leaders get the remainder: 5 among 3 is 2, 2, 1.
    local split = {}
    local base = math.floor(table.getn(picked) / table.getn(leaders))
    local extra = table.getn(picked) - base * table.getn(leaders)
    for index = 1, table.getn(leaders) do
        split[leaders[index].id] = base + (index <= extra and 1 or 0)
    end
    return {leaders = leaders, squads = picked, split = split, take = total}
end

return Module.TAKE_DEFAULT end
    if take < Module.TAKE_MIN then take = Module.TAKE_MIN end
    if take > Module.TAKE_MAX then take = Module.TAKE_MAX end
    return math.floor(take)
end

-- Who leads what, once the experimentals are identified. `experimentals` is the list
-- already filtered by Module.Qualifies; `squads` is the ready list in the order the
-- caller wants them taken. No identified experimental means no plan at all: squads are
-- never reserved for a leader that is not there, and the take is a total for the wave.
function Module.Plan(experimentals, squads, take)
    local leaders = {}
    local index
    for index = 1, table.getn(experimentals or {}) do
        if table.getn(leaders) >= Module.EXPERIMENTAL_MAX then break end
        leaders[table.getn(leaders) + 1] = experimentals[index]
    end
    if table.getn(leaders) == 0 then return nil, 'no_experimental' end
    local total = Module.Take(take)
    local picked = {}
    for index = 1, table.getn(squads or {}) do
        if table.getn(picked) >= total then break end
        picked[table.getn(picked) + 1] = squads[index]
    end
    if table.getn(picked) == 0 then return nil, 'no_squads' end
    -- Even split, the wave's first leaders get the remainder: 5 among 3 is 2, 2, 1.
    local split = {}
    local base = math.floor(table.getn(picked) / table.getn(leaders))
    local extra = table.getn(picked) - base * table.getn(leaders)
    for index = 1, table.getn(leaders) do
        split[leaders[index].id] = base + (index <= extra and 1 or 0)
    end
    return {leaders = leaders, squads = picked, split = split, take = total}
end

return Module
