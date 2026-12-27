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

function Module.GetSacu()
    return Module
end

-- FAF import() returns the module environment, not the table returned by this
-- file.  Keep the Module method for direct harness loaders and expose the
-- accessor in that environment for runtime.lua.
function GetSacu() return Module end

return Module
