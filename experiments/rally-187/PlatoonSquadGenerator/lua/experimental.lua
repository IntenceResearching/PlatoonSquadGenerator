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
-- v172: Module.Order is defined before Distance; declare it here so the
-- distance tie-break resolves a local instead of a nil global.
local Distance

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

-- v156: the player's mark, "this squad is for the experimental" (11.5). One at
    -- a time: marking a second squad moves the mark, and marking the marked one
    -- again takes it away (the owner's "explicitSquad" is one squad, not a list).
function Module.MarkValue(squad, current)
    if squad == nil then return nil end
    if current ~= nil and Module.SameId and Module.SameId(current, squad) then return nil end
    return squad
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

-- v156: the order candidates are taken in, with distance as the tie-break the
-- arithmetic cannot supply. `Compare` answers "which is worth more"; this asks
-- "which comes first from here", so two squads the formula cannot tell apart are
-- decided by distance -- "the two nearest" of 11.1 stays the behaviour when there
-- is nothing else to go by -- and only then by the lower id.
function Module.Order(candidates, from)
    local list = {}
    for index = 1, table.getn(candidates or {}) do list[table.getn(list) + 1] = candidates[index] end
    local origin = type(from) == 'table' and from or nil
    table.sort(list, function(a, b)
        if Module.Compare(a, b) then return true end
        if Module.Compare(b, a) then return false end
        if origin and type(a.center) == 'table' and type(b.center) == 'table' then
            local da, db = Distance(origin, a.center), Distance(origin, b.center)
            if da ~= db then return da < db end
        end
        return num(a.id, 0) < num(b.id, 0)
    end)
    return list
end

-- The first pick, or nil when nothing may be taken.
function Module.Pick(candidates)
    local ranked = Module.Eligible(candidates)
    local first = ranked[1]
    if not first then return nil end
    return first, Module.Reason(first)
end

Distance=function(a, b)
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
    -- v154: a registry entry carries `position`, a candidate carries `center`;
    -- the search starts from whichever of the two the caller has.
    local center = type(experimental) == 'table' and (experimental.center or experimental.position) or nil
    if type(center) ~= 'table' then return {} end
    local candidates = {}
    for index = 1, table.getn(squads or {}) do
        local squad = squads[index]
        -- v156: a squad the player ordered by hand is not taken (11.5.3), the
        -- same rule the mark follows.
        local ok = type(squad) == 'table' and squad.sent ~= true
            and squad.manual ~= true and type(squad.center) == 'table'
        if ok and fits then ok = fits(squad) and true or false end
        if ok then candidates[table.getn(candidates) + 1] = squad end
    end

    -- v156: the first squad is the one the owner's formula prefers (a marked
    -- squad, then anti-air by tier, then the heavy count), and the rest are the
    -- nearest to it. Until v156 this was "the two nearest", which ignored the
    -- mark and the weights the model had been computing since v142.
    local ordered = Module.Order(candidates, center)
    local first = ordered[1]
    local chosen = {}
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
-- v153: this file used to carry a second, dead copy of everything below
-- `GetExperimental` -- a bad v150 patch defined the same functions twice, one
-- copy nested inside the stub, and the result parsed and passed every test, so
-- nobody saw it. There is one copy now. The registry also keeps the two flags
-- the identification rule reads (`idle`, `queueEmpty`), and the zone knows its
-- own SCD-style rectangle and the player's radius limits.

-- v150: registration. The mod is never told about an experimental: it looks for
-- them. `IsExperimental` answers from the blueprint alone (category EXPERIMENTAL),
-- and `Registry` keeps the list stable across scans: a unit keeps the tick it was
-- first seen on, and one that is missing now is reported instead of silently
-- staying in the list.
-- v175 (game_28338422, tick 325): three `xab1401` (Paragon) were registered as
-- experimentals and stood "idle" in the registry -- a building carries the
-- EXPERIMENTAL category too (Paragon, Mavor, Salvation, Yolona Oss, Novax).
-- A structure cannot lead a wave, so it is not an experimental here.
function Module.IsExperimental(blueprint)
    if type(blueprint) ~= 'table' then return false end
    local hash = blueprint.CategoriesHash
    if type(hash) == 'table' then
        if hash.STRUCTURE == true then return false end
        if hash.EXPERIMENTAL == true then return true end
    end
    local categories = blueprint.Categories
    if type(categories) == 'table' then
        local index, marked = nil, false
        for index = 1, table.getn(categories) do
            if categories[index] == 'STRUCTURE' then return false end
            if categories[index] == 'EXPERIMENTAL' then marked = true end
        end
        return marked
    end
    return false
end

-- v153: the registry carries what the identification rule needs. A leader's own
-- squad list (`leads`) survives a rescan, as it did in v150.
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
                idle = entry.idle == true, queueEmpty = entry.queueEmpty == true,
                -- v155: the movement type travels with the entry, so the picker
                -- does not need the blueprint again.
                kind = entry.kind or (old and old.kind) or 'land',
                -- v160: whether the sweep's area held it, and which area that was.
                inArea = entry.inArea == true,
                area = entry.area or (old and old.area) or 'none',
                distance = entry.areaDistance or (old and old.distance) or 0,
                leads = old and old.leads or {}}
        end
    end
    for id, entry in pairs(previous) do
        if not registry[id] then lost[table.getn(lost) + 1] = entry end
    end
    -- `pairs` promises no order: two clients must still report the same list.
    table.sort(lost, function(a, b) return Module.IdOrder(a.id, b.id) end)
    return registry, lost
end

-- Entity ids are numbers in the game and strings in some harnesses; the order
-- has to be the same on both machines either way (SCR: GetListOfUnits promises
-- no order at all, so every list of ours is sorted).
-- v154: `IdOrder` sorts and never says "equal"; a merge needs that answer, so
-- the two directions are compared once here instead of at every call site.
function Module.SameId(a, b)
    if a == nil or b == nil then return false end
    return Module.IdOrder(a, b) == false and Module.IdOrder(b, a) == false
end

function Module.IdOrder(a, b)
    local x, y = tonumber(a), tonumber(b)
    if x ~= nil and y ~= nil then
        if x ~= y then return x < y end
        return false
    end
    if x ~= nil then return true end
    if y ~= nil then return false end
    return tostring(a) < tostring(b)
end

-- v151 (owner's rule): the experimental squad is initialised by ONE of two
-- conditions -- the experimental is idle, or it stands inside the player's zone.
-- Nothing is reserved for squads before such an experimental is identified: no
-- idle/inside experimental, no taking. The zone is our own, drawn like SCD's domain
-- (owner's reference: SCD v69, lua/sim/domain_visual_prototype.lua, a rectangle
-- taken from the shape and IsInsideBounds), but the shape is the player's choice.
Module.SHAPES = {circle = true, square = true, rectangle = true}
Module.TAKE_MIN, Module.TAKE_MAX, Module.TAKE_DEFAULT = 1, 5, 2
Module.EXPERIMENTAL_MAX = 3
-- v153: the zone the player draws. A radius in map units, clamped: the numbers
-- are ours, the shape and the rectangle are the SCD technique.
Module.ZONE_MIN, Module.ZONE_MAX, Module.ZONE_DEFAULT, Module.ZONE_STEP = 20, 600, 120, 20

function Module.Zone(shape, x, z, radius)
    if not Module.SHAPES[shape] then shape = 'circle' end
    return {shape = shape, x = x, z = z, radius = radius}
end

-- v172: SCD-style drawing produces a rectangle with two opposite corners, not
-- a centre plus a radius.  Keep the arithmetic in the model so the UI and the
-- sim cannot disagree about the area.  The rectangle is deliberately allowed to
-- be smaller than the old radius controls: a drawn domain is bounded by its two
-- corners, and the caller rejects degenerate rectangles.
function Module.Rectangle(x1, z1, x2, z2)
    x1, z1, x2, z2 = tonumber(x1), tonumber(z1), tonumber(x2), tonumber(z2)
    if not x1 or not z1 or not x2 or not z2
        or x1 ~= x1 or z1 ~= z1 or x2 ~= x2 or z2 ~= z2
        or x1 < -1e308 or x1 > 1e308 or x2 < -1e308 or x2 > 1e308
        or z1 < -1e308 or z1 > 1e308 or z2 < -1e308 or z2 > 1e308 then
        return nil, 'position'
    end
    local minX, maxX = math.min(x1, x2), math.max(x1, x2)
    local minZ, maxZ = math.min(z1, z2), math.max(z1, z2)
    local width, height = maxX - minX, maxZ - minZ
    if width < 1 or height < 1 then return nil, 'size' end
    return {shape = 'rectangle', x = (minX + maxX) * 0.5, z = (minZ + maxZ) * 0.5,
        radius = math.max(width, height) * 0.5,
        minX = minX, maxX = maxX, minZ = minZ, maxZ = maxZ,
        width = width, height = height}
end

function Module.Radius(value)
    local radius = tonumber(value)
    if radius == nil or radius ~= radius then return Module.ZONE_DEFAULT end
    radius = math.floor(radius + 0.5)
    if radius < Module.ZONE_MIN then return Module.ZONE_MIN end
    if radius > Module.ZONE_MAX then return Module.ZONE_MAX end
    return radius
end

-- Circle: distance from the centre. Square: the SCD way, a bounding rectangle.
function Module.Inside(zone, x, z, margin)
    if type(zone) ~= 'table' then return false end
    if type(x) ~= 'number' or type(z) ~= 'number' then return false end
    local radius = (zone.radius or 0) + (margin or 0)
    if zone.shape == 'rectangle' then
        local minX, maxX = tonumber(zone.minX), tonumber(zone.maxX)
        local minZ, maxZ = tonumber(zone.minZ), tonumber(zone.maxZ)
        if minX and maxX and minZ and maxZ then
            margin = tonumber(margin) or 0
            return x >= minX - margin and x <= maxX + margin
                and z >= minZ - margin and z <= maxZ + margin
        end
        -- A rectangle from an older snapshot still has a centre and radius.
        return math.abs(x - zone.x) <= radius and math.abs(z - zone.z) <= radius
    end
    if zone.shape == 'square' then
        return math.abs(x - zone.x) <= radius and math.abs(z - zone.z) <= radius
    end
    local dx, dz = x - zone.x, z - zone.z
    return dx * dx + dz * dz <= radius * radius
end

-- v153: the cheap filter, taken from SCD (`IsInsideBounds`, domain_visual_prototype
-- :2882-2891): a rectangle around the shape, tested before any blueprint is read.
-- It only saves work -- the exact shape still decides, so the rectangle never
-- widens the answer. A zone the player has not placed has no rectangle at all.
function Module.Bounds(zone, margin)
    if type(zone) ~= 'table' then return nil end
    if zone.placed == false then return nil end
    local margin = tonumber(margin) or 0
    if zone.shape == 'rectangle' then
        local minX, maxX = tonumber(zone.minX), tonumber(zone.maxX)
        local minZ, maxZ = tonumber(zone.minZ), tonumber(zone.maxZ)
        if minX and maxX and minZ and maxZ then
            return {minX - margin, minZ - margin, maxX + margin, maxZ + margin}
        end
    end
    local radius = (tonumber(zone.radius) or 0) + margin
    local x, z = tonumber(zone.x), tonumber(zone.z)
    if radius <= 0 or x == nil or z == nil or x ~= x or z ~= z then return nil end
    return {x - radius, z - radius, x + radius, z + radius}
end

function Module.IsInsideBounds(bounds, x, z)
    if type(bounds) ~= 'table' then return false end
    if type(x) ~= 'number' or type(z) ~= 'number' then return false end
    if x ~= x or z ~= z then return false end
    return x >= bounds[1] and x <= bounds[3] and z >= bounds[2] and z <= bounds[4]
end

-- v160 (TRAJECTORY.md 11.3): the area the sweep walks, as the owner asked for it --
-- not the whole map and not SCD's drawn domain. An anchor is the first point of a
-- squad's own trajectory route or, while it has none, its rally; the player's
-- placed zone wins over all of them because it is the only shape he chose himself.
--
-- The numbers are ours: the SCD technique is the cheap rectangle before the
-- blueprint read (`Bounds`/`IsInsideBounds`), not these radii.
Module.SCAN_RADIUS_MIN, Module.SCAN_RADIUS_MAX, Module.SCAN_RADIUS_DEFAULT = 80, 3000, 400
Module.SCAN_RADIUS_STEP = 20
-- One pass per this many ticks. The design note said 300; measured against the
-- panel, a newly built experimental must show up while the player is still looking
-- at it, so the shipped default is 30 ticks (~3 s in game) and it stays a constant
-- of the model rather than a number inside the scan loop.
Module.SCAN_PERIOD_DEFAULT = 30
Module.SCAN_MARGIN = 8

-- A radius in map units, clamped, the same way the zone radius is.
function Module.ScanRadius(value)
    local radius = tonumber(value)
    if radius == nil or radius ~= radius then return Module.SCAN_RADIUS_DEFAULT end
    radius = math.floor(radius + 0.5)
    if radius < Module.SCAN_RADIUS_MIN then return Module.SCAN_RADIUS_MIN end
    if radius > Module.SCAN_RADIUS_MAX then return Module.SCAN_RADIUS_MAX end
    return radius
end

-- An anchor's source decides which word the log gets; `zone` outranks
-- `trajectory`, which outranks `rally` when two anchors share a centre.
local SOURCE_RANK = {zone = 1, trajectory = 2, rally = 3}

-- `pairs` order is not promised and `GetListOfUnits` promises none at all, so the
-- areas are sorted by centre: two clients sweep the same list in the same order.
function Module.Areas(anchors, radius)
    local r = Module.ScanRadius(radius)
    local list, index = {}, {}
    for position = 1, table.getn(type(anchors) == 'table' and anchors or {}) do
        local anchor = anchors[position]
        local x, z = tonumber(anchor and anchor.x), tonumber(anchor and anchor.z)
        if x ~= nil and z ~= nil and x == x and z == z then
            local source = anchor.source
            if SOURCE_RANK[source] == nil then source = 'rally' end
            local key = string.format('%.0f:%.0f', x, z)
            local seat = index[key]
            if seat == nil then
                index[key] = table.getn(list) + 1
                list[table.getn(list) + 1] = {shape = 'circle', x = x, z = z,
                    radius = r, source = source}
            elseif SOURCE_RANK[source] < SOURCE_RANK[list[seat].source] then
                list[seat].source = source
            end
        end
    end
    table.sort(list, function(a, b)
        if a.x ~= b.x then return a.x < b.x end
        if a.z ~= b.z then return a.z < b.z end
        return SOURCE_RANK[a.source] < SOURCE_RANK[b.source]
    end)
    return list
end

-- v162 (owner's answer, 2026-12-27): anti-air is **one squad for the whole group**,
-- not one per experimental and not one per picked squad. In his words: «на всю
-- группу один сквад с ПВО, будь то 1 экспа или 3, в одном скваде (3 экспы и 5
-- отрядов)». So the wave's order promotes exactly one squad -- the best anti-air
-- tier, then the heavier one, then the lower id -- and everything after it is
-- ordered by weight. Anti-air is still a priority and never a requirement: no
-- anti-air at all leaves the order as it is.
--
-- `squads` are plain candidates (`id`, `explicit`, `aaTier`, `heavy`), the same
-- shape `Compare` reads. The answer is a new list, sorted; the input is untouched.

-- 11.5.2 items 3-4 without the anti-air step. Everything that is not the one
-- promoted squad is ordered by this, so a second squad with anti-air gains nothing
-- from carrying it -- which is exactly what the owner asked for.
local function heavyOrder(a, b)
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
function Module.GroupOrder(squads)
    local ordered, aaOnes = {}, {}
    local list = type(squads) == 'table' and squads or {}
    local index
    for index = 1, table.getn(list) do
        ordered[table.getn(ordered) + 1] = list[index]
        if tierOf(list[index], 'aaTier') > 0 then
            aaOnes[table.getn(aaOnes) + 1] = list[index]
        end
    end
    -- The player's mark is his choice and outranks anti-air, exactly as it does in
    -- `Compare`; the counter below is about anti-air only.
    local marked = nil
    for index = 1, table.getn(ordered) do
        if ordered[index].explicit == true and marked == nil then marked = ordered[index] end
    end
    local best = nil
    for index = 1, table.getn(aaOnes) do
        local candidate = aaOnes[index]
        if marked == nil or candidate ~= marked then
            if best == nil or Module.Compare(candidate, best) then best = candidate end
        end
    end
    if best == nil then
        return ordered, {count = table.getn(aaOnes), tier = 0, id = nil}
    end
    -- The list is built rather than sorted by a comparator that has to special-case
    -- two squads: the mark first, the one anti-air squad second, the rest by weight.
    -- `Compare` is a total order (it ends with the id), so the sort is stable.
    local rest = {}
    for index = 1, table.getn(ordered) do
        local candidate = ordered[index]
        if candidate ~= marked and candidate ~= best then
            rest[table.getn(rest) + 1] = candidate
        end
    end
    table.sort(rest, function(a, b) return heavyOrder(a, b) end)
    local out = {}
    if marked then out[table.getn(out) + 1] = marked end
    if best then out[table.getn(out) + 1] = best end
    for index = 1, table.getn(rest) do out[table.getn(out) + 1] = rest[index] end
    return out, {count = table.getn(aaOnes), tier = tierOf(best, 'aaTier'), id = best.id}
end

-- Which area holds the point, and whose word that is. The rule uses `Inside`, so
-- a circle stays a circle and a square stays the SCD rectangle.
function Module.InArea(areas, x, z)
    if type(areas) ~= 'table' then return false, 'none' end
    for position = 1, table.getn(areas) do
        local area = areas[position]
        if Module.Inside(area, x, z) then return true, area.source or 'area' end
    end
    return false, 'none'
end

-- Distance to the nearest area centre, 0 when there is none: the log line needs a
-- number, and it has to be the same number on both clients.
function Module.AreaDistance(areas, x, z)
    local best = -1
    if type(areas) ~= 'table' or type(x) ~= 'number' or type(z) ~= 'number' then return 0 end
    for position = 1, table.getn(areas) do
        local area = areas[position]
        local dx, dz = x - area.x, z - area.z
        local distance = dx * dx + dz * dz
        if best < 0 or distance < best then best = distance end
    end
    if best < 0 then return 0 end
    return math.sqrt(best)
end

-- One of the two conditions is enough; both are read, never assumed.
function Module.Qualifies(experimental, zone)
    if type(experimental) ~= 'table' then return false, 'none' end
    if experimental.idle == true then return true, 'idle' end
    local position = experimental.position
    if type(position) == 'table' and Module.Inside(zone, position[1], position[3]) then
        return true, 'zone'
    end
    -- v160: an experimental standing inside the swept area is identified the same
    -- way, and the word says which area held it (`trajectory`, `rally` or `zone`).
    if experimental.inArea == true then return true, experimental.area or 'area' end
    return false, 'outside'
end

-- v153: every registered experimental that is identified right now, as plain
-- data and in id order. The rule itself lives in `Qualifies` and nowhere else.
function Module.Qualified(registry, zone)
    local list = {}
    for _, entry in pairs(registry or {}) do
        local ok, why = Module.Qualifies(entry, zone)
        if ok then
            list[table.getn(list) + 1] = {id = entry.id, blueprint = entry.blueprint,
                position = entry.position, idle = entry.idle == true,
                kind = entry.kind or 'land', reason = why}
        end
    end
    table.sort(list, function(a, b) return Module.IdOrder(a.id, b.id) end)
    return list
end

-- v152 (owner's clarification): the take is how many squads join the mass attack in
-- TOTAL, not per experimental -- "as if you selected three experimentals and a hundred
-- units, five squads of twenty, and ordered them all in one formation at once". The
-- experimentals are capped at three, so the biggest wave is three of them plus five
-- squads, and the squads are split between the leaders as evenly as the count allows.
function Module.Take(value)
    local take = tonumber(value)
    if take == nil then return Module.TAKE_DEFAULT end
    if take < Module.TAKE_MIN then take = Module.TAKE_MIN end
    if take > Module.TAKE_MAX then take = Module.TAKE_MAX end
    return math.floor(take)
end

-- Who leads what, once the experimentals are identified. `experimentals` is the list
-- already filtered by Module.Qualifies; `squads` is the ready list in the order the
-- caller wants them taken. No identified experimental means no plan at all: squads are
-- never reserved for a leader that is not there, and the take is a total for the wave.
function Module.Plan(experimentals, squads, take, formation)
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
    return {leaders = leaders, squads = picked, split = split, take = total,
        formation = Module.Formation(formation)}
end

-- v153: the counter the panel shows next to the registered experimentals -- how
-- many were identified, how many lead the wave, how many squads are in it and how
-- big the wave may be. `reason` is filled by the caller with the plan's own word,
-- so the panel never invents one.
function Module.Counter(qualified, plan, take)
    local identified = table.getn(qualified or {})
    local leaders = plan and table.getn(plan.leaders or {}) or 0
    local squads = plan and table.getn(plan.squads or {}) or 0
    return {identified = identified, leaders = leaders, squads = squads,
        take = Module.Take(take), max = Module.EXPERIMENTAL_MAX}
end

-- v154: the merge of two squads under one experimental (docs/design/TRAJECTORY.md
-- 11.1). The record is plain data and the caller owns the state:
--
--   { lead = <experimental id>, squads = {a, b}, distance = {dA, dB},
--     state = 'merging' | 'led', since = <tick> }
--
-- Nothing here issues an order. The player presses the button; the model only
-- says which two squads that would be and whether the answer is allowed.
Module.MERGED_MAX = 2
Module.MERGE_STATES = {merging = true, led = true}
-- 11.1: the only words a merge can end with.
Module.SPLIT_REASONS = {dead = true, manual = true, disabled = true, unreachable = true}
-- 11.2: the same two formations the squad editor writes, wide front first. The
-- owner's words are `wide` and `column`; the engine wants its own names.
Module.FORMATIONS = {wide = 'AttackFormation', column = 'GrowthFormation'}
Module.FORMATION_DEFAULT = 'AttackFormation'

-- Engine formation for a player's choice. A missing value is the wide front --
-- "by default", as the owner softened it -- and an unknown one is not guessed at
-- silently: it also lands on the wide front, and the caller logs the word it got.
function Module.Formation(value)
    if Module.FORMATIONS[value] then return Module.FORMATIONS[value] end
    for _, engine in pairs(Module.FORMATIONS) do
        if value == engine then return engine end
    end
    return Module.FORMATION_DEFAULT
end

-- Squad id -> the experimental that leads it, for the "one experimental per
-- squad" rule of 11.1 (`experimental_invalid reason=stack`).
function Module.MergeIndex(merges)
    local index = {}
    for _, record in pairs(merges or {}) do
        if type(record) == 'table' then
            for _, id in ipairs(record.squads or {}) do index[id] = record.lead end
        end
    end
    return index
end

-- The two nearest squads: `Leads` in the model already holds that rule (ties to
-- the lower id, a squad that cannot walk the route passed over), so the merge
-- does not restate it. What is added here is the permission check.
function Module.Merge(experimental, chosen, tick, taken)
    if type(experimental) ~= 'table' or experimental.id == nil then return nil, 'lead' end
    local squads, distance = {}, {}
    for index = 1, table.getn(chosen or {}) do
        if table.getn(squads) >= Module.MERGED_MAX then break end
        local item = chosen[index]
        local squad = type(item) == 'table' and (item.squad or item) or nil
        if type(squad) == 'table' and squad.id ~= nil then
            -- 11.1: one experimental per squad. A squad already led by another
            -- one makes the whole merge a refusal, not a partial answer.
            local owner = type(taken) == 'table' and taken[squad.id] or nil
            if owner ~= nil and not Module.SameId(owner, experimental.id) then
                return nil, 'stack'
            end
            local duplicate = false
            for _, kept in ipairs(squads) do
                if Module.SameId(kept, squad.id) then duplicate = true end
            end
            if duplicate then return nil, 'same' end
            squads[table.getn(squads) + 1] = squad.id
            local d = type(item) == 'table' and tonumber(item.distance) or nil
            distance[table.getn(distance) + 1] = d or 0
        end
    end
    if table.getn(squads) < Module.MERGED_MAX then return nil, 'squads' end
    return {lead = experimental.id, squads = squads, distance = distance,
        state = 'merging', since = tonumber(tick) or 0}
end

-- How a merge is spelled in a signature or a panel row: `lead=12 squads=3,7`.
function Module.MergeWord(record)
    if type(record) ~= 'table' then return '' end
    local ids = {}
    for _, id in ipairs(record.squads or {}) do ids[table.getn(ids) + 1] = tostring(id) end
    return 'lead=' .. tostring(record.lead) .. ' squads=' .. table.concat(ids, ',')
end

-- Ending a merge. The reason is one of the four of 11.1; anything else is the
-- player's own hand (`manual`), never a word invented on the spot.
function Module.Split(record, reason)
    reason = Module.SPLIT_REASONS[reason] and reason or 'manual'
    return {lead = type(record) == 'table' and record.lead or nil,
        squads = type(record) == 'table' and record.squads or {},
        reason = reason, word = Module.MergeWord(record), marker = 'experimental_split'}
end

-- v155 (owner's rule): when more experimentals are identified than the wave can
-- take, the player picks one, and the list of what can be picked is ours. The
-- owner's order is by movement type: amphibious, air, naval, strictly-land, and a
-- mixture last. The order is not a preference to be frozen at the first scan: as
-- another experimental turns up, the list and the default pick move with it.
Module.KINDS = {'amph', 'air', 'naval', 'land', 'mixed'}
Module.KIND_ORDER = {amph = 1, air = 2, naval = 3, land = 4, mixed = 5}

-- One experimental's movement type, from the blueprint alone (CategoriesHash).
-- Air and naval first: an amphibious experimental also carries LAND, and a
-- naval one may too, so the specific word has to win.
function Module.Kind(blueprint)
    if type(blueprint) ~= 'table' then return 'land' end
    local hash = blueprint.CategoriesHash
    if type(hash) ~= 'table' then return 'land' end
    if hash.AIR == true then return 'air' end
    if hash.NAVAL == true then return 'naval' end
    if hash.AMPHIBIOUS == true then return 'amph' end
    return 'land'
end

function Module.KindWord(kind)
    if Module.KIND_ORDER[kind] then return kind end
    return 'land'
end

-- The type of a set of experimentals: the shared word, or `mixed`. Two of the
-- same type are still that type -- "mixture" is about disagreement, not count.
function Module.Class(experimentals)
    local members, kind = {}, nil
    for index = 1, table.getn(experimentals or {}) do
        local entry = experimentals[index]
        if type(entry) == 'table' then
            members[table.getn(members) + 1] = entry.id
            local word = Module.KindWord(entry.kind)
            if kind == nil then kind = word elseif kind ~= word then kind = 'mixed' end
        end
    end
    if table.getn(members) == 0 then return {kind = 'land', members = members, empty = true} end
    return {kind = kind or 'land', members = members}
end

-- What the picker offers: one entry per identified experimental, in the owner's
-- order, each with the two squads the merge would take right now. A `mixed`
-- entry cannot happen for one experimental (it is a property of a set); it is
-- kept in the order table so a set-level row sorts with the same rule.
function Module.Suggest(qualified, squads, fits)
    local suggestions = {}
    for index = 1, table.getn(qualified or {}) do
        local entry = qualified[index]
        if type(entry) == 'table' and entry.id ~= nil then
            local chosen = {}
            if type(Module.Leads) == 'function' then
                chosen = Module.Leads(entry, squads, fits, Module.MERGED_MAX)
            end
            local ids, distances = {}, {}
            for _, item in ipairs(chosen) do
                ids[table.getn(ids) + 1] = item.squad.id
                distances[table.getn(distances) + 1] = item.distance or 0
            end
            suggestions[table.getn(suggestions) + 1] = {id = entry.id,
                kind = Module.KindWord(entry.kind), squads = ids, distance = distances,
                fits = table.getn(ids) >= Module.MERGED_MAX,
                idle = entry.idle == true, reason = entry.reason}
        end
    end
    table.sort(suggestions, function(a, b)
        local ka, kb = Module.KIND_ORDER[a.kind] or 9, Module.KIND_ORDER[b.kind] or 9
        if ka ~= kb then return ka < kb end
        -- Two that can be merged come before two that cannot.
        if (a.fits == true) ~= (b.fits == true) then return a.fits == true end
        return Module.IdOrder(a.id, b.id)
    end)
    return suggestions
end

-- v157, the owner's micro-rule of 2026-12-27: "пусть экспы ждут тир сквада повыше
-- в районе двух сквадов от целевого" -- one squad is being built, the next is on
-- its way, and the third is the one worth waiting for when its tier is higher than
-- the pair on offer. So the pair is held back when, within the next
-- `WAIT_WINDOW` squads of the order, one is strictly better in tier than the best
-- of the chosen two. Two readings of "выше в тотале" are possible, so the switch
-- is here: `WAIT_BY_TOTAL` compares the summed tier of the squad instead of the
-- highest one. The owner's doctor (default) is the highest-tier reading.
Module.WAIT_WINDOW = 2
Module.WAIT_BY_TOTAL = false

local function squadTier(squad)
    if type(squad) ~= 'table' then return 0 end
    if Module.WAIT_BY_TOTAL then return num(squad.tierTotal, 0) end
    return num(squad.tier, 0)
end

-- `pair` is the two squads about to be taken, `ahead` the next candidates in the
-- same order. Returns the squad worth waiting for, or nil.
function Module.Wait(pair, ahead, window)
    window = num(window, Module.WAIT_WINDOW)
    if window < 1 then return nil end
    local best = 0
    for index = 1, table.getn(pair or {}) do
        local tier = squadTier(pair[index])
        if tier > best then best = tier end
    end
    if best <= 0 then return nil end
    local wait = nil
    for index = 1, table.getn(ahead or {}) do
        if index > window then break end
        local candidate = ahead[index]
        if type(candidate) == 'table' and squadTier(candidate) > best then
            if wait == nil or squadTier(candidate) > squadTier(wait) then wait = candidate end
        end
    end
    return wait
end

-- The default pick: the first of the list. It is not "whatever came first in the
-- registry" -- it is the best type available right now, so the answer changes
-- when a better experimental appears.
function Module.Suggested(suggestions)
    local first = (suggestions or {})[1]
    if not first then return nil, 'no_experimental' end
    return first, nil
end

-- v177 (owner's design, 2026-12-29, after game_28340317): the wave is the
-- experimental plus ALL of its squads, and the squads are held for it.
--
--   * A full squad whose group stands under a wave is not sent by its own route:
--     it waits at the rally (`experimental_hold`) while the factory builds the
--     next squad of the queue.  When `take` squads stand there, the wave leaves
--     with all of them and the experimental at once.
--   * Who goes with whom is decided by the type of movement: a land squad with a
--     land experimental, an air squad with an air one, a naval squad with a naval
--     one; an amphibious experimental walks with land squads (and with naval ones
--     when there are no land squads).  A mixture -- a Cybran Soul Ripper over
--     land or naval squads -- is allowed only when the player has strictly no
--     factory of the experimental's own type.
--
-- Everything here is plain data in, plain data out; the runtime holds and sends.
Module.SQUAD_KINDS = {'air', 'naval', 'land'}

-- The type of a squad from the types of its units (`Kind` of each blueprint):
-- all air is `air`, all naval is `naval`, everything else walks -- hover and
-- amphibious units come from land factories and go with the land squads.
function Module.SquadKind(kinds)
    local air, naval, other = 0, 0, 0
    for index = 1, table.getn(kinds or {}) do
        local word = kinds[index]
        if word == 'air' then air = air + 1
        elseif word == 'naval' then naval = naval + 1
        else other = other + 1 end
    end
    if air > 0 and naval == 0 and other == 0 then return 'air' end
    if naval > 0 and air == 0 and other == 0 then return 'naval' end
    return 'land'
end

-- The squad types an experimental of `leaderKind` leads, the preferred first:
-- an amphibious one walks with the land squads and takes naval ones only when
-- there are no land squads to take.
Module.LEADS = {air = {'air'}, naval = {'naval'}, land = {'land'}, amph = {'land', 'naval'}, mixed = {}}

function Module.Preference(leaderKind)
    return Module.LEADS[Module.KindWord(leaderKind)] or {}
end

-- May an experimental of `leaderKind` lead a squad of `squadKind`?
function Module.Compatible(leaderKind, squadKind)
    local preference = Module.Preference(leaderKind)
    for index = 1, table.getn(preference) do
        if preference[index] == squadKind then return true end
    end
    return false
end

-- A mixture is allowed for a leader whose own type no factory of the player
-- produces: `factories` is the set of squad types the running groups make.
function Module.MixAllowed(leaderKind, factories)
    for _, squadKind in ipairs(Module.SQUAD_KINDS) do
        if (factories or {})[squadKind] == true and Module.Compatible(leaderKind, squadKind) then
            return false
        end
    end
    return true
end

-- Should a full squad of `squadKind` be held for the wave? True when one of the
-- identified experimentals may lead it: by type, or as a mixture when the
-- player has no factory of that experimental's type at all.
function Module.Holds(leaders, squadKind, factories)
    if table.getn(leaders or {}) == 0 then return false, 'no_experimental' end
    local mixedBy = nil
    for index = 1, table.getn(leaders) do
        local leader = leaders[index]
        local kind = Module.KindWord(type(leader) == 'table' and leader.kind or nil)
        if Module.Compatible(kind, squadKind) then return true, kind, false end
        if mixedBy == nil and Module.MixAllowed(kind, factories) then mixedBy = kind end
    end
    if mixedBy ~= nil then return true, mixedBy, true end
    return false, 'kind'
end

-- The leaders and the squads of one wave.  `squads` are the held squads in the
-- order the caller wants them taken, each with its `kind`.  Leaders are grouped
-- by type in the owner's order (amphibious, air, naval, land); the first type
-- that has `take` squads of its own goes, otherwise the type with the most
-- squads is reported so the wait can say how many it has.  A type with no squad
-- of its own and no factory of its own takes any squads (`mixed`).
function Module.Match(leaders, squads, factories, take)
    local total = Module.Take(take)
    local byKind, order = {}, {}
    for index = 1, table.getn(leaders or {}) do
        local leader = leaders[index]
        if type(leader) == 'table' then
            local kind = Module.KindWord(leader.kind)
            if not byKind[kind] then byKind[kind] = {}; order[table.getn(order) + 1] = kind end
            byKind[kind][table.getn(byKind[kind]) + 1] = leader
        end
    end
    if table.getn(order) == 0 then return nil, 'no_experimental' end
    table.sort(order, function(a, b)
        return (Module.KIND_ORDER[a] or 9) < (Module.KIND_ORDER[b] or 9)
    end)
    local best = nil
    for position = 1, table.getn(order) do
        local kind = order[position]
        local own = {}
        -- The preferred squad type first (an amphibious leader: land, then naval),
        -- the caller's order inside each type.
        local preference = Module.Preference(kind)
        for step = 1, table.getn(preference) do
            for index = 1, table.getn(squads or {}) do
                local squad = squads[index]
                if type(squad) == 'table' and (squad.kind or 'land') == preference[step] then
                    own[table.getn(own) + 1] = squad
                end
            end
        end
        local mixed = false
        if table.getn(own) == 0 and Module.MixAllowed(kind, factories) then
            for index = 1, table.getn(squads or {}) do
                if type(squads[index]) == 'table' then own[table.getn(own) + 1] = squads[index] end
            end
            mixed = table.getn(own) > 0
        end
        local candidate = {kind = kind, leaders = byKind[kind], squads = own, mixed = mixed,
            held = table.getn(own), take = total}
        if candidate.held >= total then return candidate end
        if best == nil or candidate.held > best.held then best = candidate end
    end
    return best
end

-- v178 (owner's design, 2026-12-29): the rally must not fill up with held
-- squads.  When TWO held squads stand at one rally (a pair -- the unit the
-- merges and the panel already think in) and the wave still needs more, the
-- pair goes in formation to a point near its experimental and waits there;
-- the wave takes it from wherever it is -- standing there or still on the way
-- ("перехват").  Two rallies count as ONE when their rally rings touch.
--
-- The yardstick for "one rally" (the owner's choice, 2026-12-29) is the mod's
-- own ring around a rally point as the player sees it at the zoom of the
-- commander spawn (`gamemain.lua` `UIZoomTo(avatars, 1)`: the engine frames
-- the commander with `kBoxMargin = 20` world units, so the camera stands well
-- under 80 world units away).  `map_markers.lua` draws that ring with the
-- radius `mark * 1.6`, where `mark = max(1.2, min(5, zoom * 0.015))` -- 1.2 at
-- that zoom -- so the ring's radius is 1.92 world units and two rings touch
-- when their centres are 3.84 apart: 4.  (The engine's own rally marker,
-- `UICommandGraph.cpp`, is a circle of radius 1 at that zoom; it would give 2.
-- The mod's base pick-up circle, RALLY_SCAN_BASE_RADIUS = 5, would give 10.)
-- In game_28341001 the owner's three air rallies stood within 1.2 of each
-- other and the land rallies 14..21 apart: one site and four separate ones.
Module.RALLY_SITE_RADIUS = 4
Module.FORWARD_PAIR = 2
-- Where a pair waits: this many world units from the experimental, on the
-- side it came from, and the next pair the same distance further back.
Module.FORWARD_STANDOFF = 24
Module.FORWARD_SPREAD = 14
-- A rally this close to the experimental is "near it" already; nothing to send.
Module.FORWARD_MIN_DISTANCE = 60
-- A queued Move whose target is this close to the pair's point is our own
-- forward order, not a player's (the formation may spread the per-unit
-- targets around the point; a wide formation of two squads is tens of units).
Module.FORWARD_TOLERANCE = 40

local function flatDistance(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then return nil end
    local ax, az = tonumber(a[1]), tonumber(a[3])
    local bx, bz = tonumber(b[1]), tonumber(b[3])
    if ax == nil or az == nil or bx == nil or bz == nil then return nil end
    local dx, dz = ax - bx, az - bz
    return math.sqrt(dx * dx + dz * dz)
end
Module.FlatDistance = flatDistance

-- Are two rally points one rally?  Their markers touch or overlap.
function Module.SameSite(a, b, radius)
    local d = flatDistance(a, b)
    if d == nil then return false end
    return d <= (radius or Module.RALLY_SITE_RADIUS)
end

-- The rally sites of a list of held squads (each with `center`, its group's
-- rally): squads whose rallies are one rally share a site.  The first squad of
-- a site gives the anchor; the order of the squads is kept inside a site.
function Module.Sites(squads, radius)
    local sites = {}
    for index = 1, table.getn(squads or {}) do
        local squad = squads[index]
        if type(squad) == 'table' and type(squad.center) == 'table' then
            local found = nil
            for s = 1, table.getn(sites) do
                if Module.SameSite(sites[s].anchor, squad.center, radius) then found = sites[s]; break end
            end
            if not found then
                found = {anchor = {squad.center[1], squad.center[2] or 0, squad.center[3]}, squads = {}}
                sites[table.getn(sites) + 1] = found
            end
            found.squads[table.getn(found.squads) + 1] = squad
        end
    end
    return sites
end

-- The pairs to send towards the experimental now: at every site, the squads
-- not yet forwarded, oldest first, in whole pairs; nothing when the wave is
-- about to leave anyway (`held >= take`) or when there is no experimental to
-- go to.  Each result names its site anchor, so the runtime can aim the pair
-- from the rally's side of the experimental.
function Module.ForwardPairs(squads, held, take, radius)
    local total = Module.Take(take)
    if (held or 0) >= total then return {} end
    local sets = {}
    local sites = Module.Sites(squads, radius)
    for s = 1, table.getn(sites) do
        local site = sites[s]
        local waiting = {}
        for index = 1, table.getn(site.squads) do
            local squad = site.squads[index]
            if squad.forward == nil then waiting[table.getn(waiting) + 1] = squad end
        end
        table.sort(waiting, function(a, b)
            if (a.tick or 0) ~= (b.tick or 0) then return (a.tick or 0) < (b.tick or 0) end
            return (a.batch or 0) < (b.batch or 0)
        end)
        local index = 1
        while index + Module.FORWARD_PAIR - 1 <= table.getn(waiting) do
            local pair = {anchor = site.anchor, squads = {}}
            for step = 0, Module.FORWARD_PAIR - 1 do
                pair.squads[step + 1] = waiting[index + step]
            end
            sets[table.getn(sets) + 1] = pair
            index = index + Module.FORWARD_PAIR
        end
    end
    return sets
end

-- The point a pair waits at: FORWARD_STANDOFF from the experimental towards
-- the rally it came from, every further pair FORWARD_SPREAD behind the one
-- before.  nil when the rally is already near the experimental.
function Module.ForwardPoint(leader, anchor, order)
    local d = flatDistance(leader, anchor)
    if d == nil or d <= Module.FORWARD_MIN_DISTANCE then return nil, 'near' end
    local dx, dz = (anchor[1] - leader[1]) / d, (anchor[3] - leader[3]) / d
    local back = Module.FORWARD_STANDOFF + ((order or 1) - 1) * Module.FORWARD_SPREAD
    if back >= d then back = d * 0.5 end
    return {leader[1] + dx * back, 0, leader[3] + dz * back}
end

-- Is this queued command the pair's own forward order?  One Move or FormMove
-- aimed within FORWARD_TOLERANCE of the point.
function Module.IsForwardOrder(command, point)
    if type(command) ~= 'table' or type(point) ~= 'table' then return false end
    if command.commandType ~= 2 and command.commandType ~= 4 then return false end
    if type(command.x) ~= 'number' or type(command.z) ~= 'number' then return false end
    local d = flatDistance({command.x, 0, command.z}, point)
    return d ~= nil and d <= Module.FORWARD_TOLERANCE
end

function Module.GetExperimental()
    return Module
end

-- FAF import() returns the module environment, not the table returned by this
-- file.  Keep the Module method above for direct harness loaders and expose the
-- accessor in that environment for runtime.lua.
function GetExperimental() return Module end

return Module
