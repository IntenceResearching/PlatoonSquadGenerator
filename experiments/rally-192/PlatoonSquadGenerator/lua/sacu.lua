-- v157: a lone SACU joins the nearest squad instead of standing as a squad of
-- its own (docs/design/TRAJECTORY.md 10). The owner's rule of 2026-12-26:
--
--   * a SACU is a unit whose blueprint carries SUBCOMMANDER -- combat engineers
--     and mini-ACUs of every race (UAL0301 is the checked example);
--   * one SACU alone walks into the nearest registered squad of the same army
--     that has a free place in its formation;
--   * two or more SACUs are a squad of their own and this rule does not apply;
--   * the walk is gentle: no teleport and no re-ordering of anyone's route, the
--     SACU goes to the target on its own feet and only then counts as a member;
--   * a squad sent away, of another army, whose route the SACU could not walk, or
--     with no free place is not a target;
--   * the player's own order is never overruled.
--
-- This file is arithmetic: who counts, which squad, and the word for the log. The
-- runtime does the walking and the bookkeeping.
local Module = {}

local function num(value, fallback)
    local n = tonumber(value)
    if type(n) ~= 'number' or n ~= n then return fallback end
    return n
end

-- How close the SACU has to be to count as arrived, in game units.
Module.JOIN_RADIUS = 40

local function HashOf(blueprint)
    local hash = type(blueprint) == 'table' and blueprint.CategoriesHash
    return type(hash) == 'table' and hash or {}
end

-- A SACU, by the only stable sign there is: the category.
function Module.IsSac(blueprint)
    local hash = HashOf(blueprint)
    if hash.SUBCOMMANDER == true then return true end
    local categories = type(blueprint) == 'table' and blueprint.Categories
    if type(categories) == 'table' then
        for index = 1, table.getn(categories) do
            if categories[index] == 'SUBCOMMANDER' then return true end
        end
    end
    return false
end

-- How many SACUs are in this list of `{blueprint = <bp table>}` entries.
function Module.Count(entries)
    local total = 0
    for index = 1, table.getn(entries or {}) do
        local entry = entries[index]
        if type(entry) == 'table' and Module.IsSac(entry.blueprint) then total = total + 1 end
    end
    return total
end

-- The rule of the lone SACU: exactly one unit, and that unit is a SACU. Two or
-- more are a squad of their own (the owner said so plainly).
function Module.Alone(entries)
    if table.getn(entries or {}) ~= 1 then return false, 'count' end
    local entry = entries[1]
    if type(entry) ~= 'table' or not Module.IsSac(entry.blueprint) then return false, 'not_sacu' end
    return true
end

local function Distance(a, b)
    local dx = num(a[1], 0) - num(b[1], 0)
    local dz = num(a[3], 0) - num(b[3], 0)
    return math.sqrt(dx * dx + dz * dz)
end

-- Which squad a lone SACU joins. `candidates` is prepared by the runtime:
--
--   { id, center = {x,y,z}, free = <places left>, sent, manual, army }
--
-- `fits(candidate)` is the caller's route check (the v147 passability model, the
-- same one the merge uses); nil means "everything fits". The nearest acceptable
-- squad wins, ties to the lower id, so two clients with the same state agree.
function Module.Choose(candidates, from, fits)
    local best, bestDistance = nil, nil
    for index = 1, table.getn(candidates or {}) do
        local candidate = candidates[index]
        local ok = type(candidate) == 'table' and candidate.sent ~= true
            and candidate.manual ~= true and num(candidate.free, 0) > 0
            and type(candidate.center) == 'table' and type(from) == 'table'
        if ok and fits then ok = fits(candidate) and true or false end
        if ok then
            local distance = Distance(from, candidate.center)
            if best == nil or distance < bestDistance
                or (distance == bestDistance and num(candidate.id, 0) < num(best.id, 0)) then
                best, bestDistance = candidate, distance
            end
        end
    end
    if not best then return nil, 'no_target' end
    return {target = best.id, distance = bestDistance,
        center = {best.center[1], best.center[2] or 0, best.center[3]},
        slot = num(best.free, 0)}, nil
end

-- Why a lone SACU did not join anybody, one word for the log.
function Module.Reason(word)
    for _,known in ipairs({'count', 'not_sacu', 'no_target', 'joined', 'arrived', 'walking',
        'manual', 'route'}) do
        if word == known then return word end
    end
    return 'unknown'
end

-- v191 (owner, 2026-12-31): «пусть САКУ объединяет два отряда, только T3,
-- по той же схеме, что и ударный отряд с экспой». The lone SACU no longer walks
-- into a neighbour (v190): it stands at its rally as the LEADER of a wave --
-- the scheme of the experimental (v177) -- and leaves with the wave's squads
-- in one formation along their route. The arithmetic of that rule:
--
--   * a lone SACU is a squad that is ONE unit by plan and that unit is a SACU
--     (`Leader`); two by plan are a squad of their own, as in v157;
--   * the squads a SACU leads are land squads (`WAVE_KIND`);
--   * "only T3": the tier of a squad is the highest TECH among its units
--     (`SquadTier`), and the wave holds only squads of the highest tier the
--     player's running groups build (`Bar`): with T3 factories that is T3 and
--     nothing below. A plan of one unit (the SACU gate itself) sets no bar.
--     An army with no T3 squads at all gets waves of its best tier instead of
--     a SACU that waits for ever; the strict reading is `WAVE_TIER_MIN=3`.
Module.WAVE_KIND = 'land'
Module.WAVE_TIER_MIN = 0
Module.SQUAD_MIN_UNITS = 2

-- The tier of one blueprint: the highest TECH category it carries. A SACU or a
-- commander is T3 whatever its categories say; anything else without a TECH
-- category is T1 (the engine's own default for a unit without one).
function Module.Tier(blueprint)
    local hash = HashOf(blueprint)
    if hash.SUBCOMMANDER == true or hash.COMMAND == true then return 3 end
    for tech = 3, 1, -1 do
        if hash['TECH' .. tostring(tech)] == true then return tech end
    end
    return 1
end

-- The tier of a squad: the highest tier among its blueprints (a list of
-- blueprint tables); 0 for an empty list.
function Module.SquadTier(blueprints)
    local best = 0
    for index = 1, table.getn(blueprints or {}) do
        local tier = Module.Tier(blueprints[index])
        if tier > best then best = tier end
    end
    return best
end

-- The bar of a wave: the highest tier among the squads the running groups
-- build. `plans` is a list of `{tier = <SquadTier of the plan>, units = <units
-- of the plan>}`; a plan of fewer than SQUAD_MIN_UNITS units is a lone unit,
-- not a squad, and sets no bar. Never below WAVE_TIER_MIN.
function Module.Bar(plans)
    local bar = num(Module.WAVE_TIER_MIN, 0)
    for index = 1, table.getn(plans or {}) do
        local plan = plans[index]
        if type(plan) == 'table' and num(plan.units, 0) >= Module.SQUAD_MIN_UNITS
            and num(plan.tier, 0) > bar then
            bar = num(plan.tier, 0)
        end
    end
    return bar
end

-- Is a squad of this tier below the bar (not held for the wave)?
function Module.Below(tier, bar)
    return num(tier, 0) < num(bar, 0)
end

-- The leader rule: a squad that is one unit by plan (`planTotal`) and whose one
-- unit is a SACU. Returns true, or false and the word for the log.
function Module.Leader(entries, planTotal)
    if num(planTotal, 0) ~= 1 then return false, 'plan' end
    return Module.Alone(entries)
end

function Module.GetSacu()
    return Module
end

-- FAF import() returns the module environment, not the table returned by this
-- file.  Keep the Module method for direct harness loaders and expose the
-- accessor in that environment for runtime.lua.
function GetSacu() return Module end

return Module
