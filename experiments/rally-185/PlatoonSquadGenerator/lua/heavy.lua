-- v141: how heavy a land unit is, computed from its blueprint instead of a hand
-- table. Researched in docs/research/HEAVY-WEIGHT-METRIC.md:
--
--   weight = Health x direct-fire ground damage, x2 on T3
--
-- which reproduces the owner's examples: Titan 360k below Percival 2.43M, the
-- Brick next to Percival, the Harbinger carrying Aeon on its own; artillery
-- scores zero (its damage sits in the Artillery category) and sniper bots stay
-- low because their 500-700 HP dominates their huge damage.
--
-- Two things the numbers alone do not give, and this file adds them:
--   * cheap amphibious/hover units count half, so an amphibious T2 tank ranks
--     below a normal one (the owner's example);
--   * a short OVERRIDES list wins over the computed value for the few blueprints
--     players argue about. Only those need the owner's approval.
--
-- The weight is only a number for the "squad for the experimental" pick. This
-- file issues no orders and changes no state.
local Module = {}

local floor = math.floor
local function num(value, fallback)
    local n = tonumber(value)
    if type(n) ~= 'number' or n ~= n then return fallback end
    return n
end

-- v162: the owner's answer of 2026-12-27 is "никаких блюпринтов" -- no weight is
-- pinned by hand and the formula decides everything. The table stays only as the
-- seam older suites use (they set it to prove the order of the two answers); in the
-- shipped file it is empty, and `tests/test_v162_owner_decisions.py` checks that.
Module.OVERRIDES = {}

-- v162: the owner settled this -- the 0.5 correction is T2 only (both ends are 2,
-- and a test pins them), so a T1 or T3 amphibian keeps its full weight.
Module.AMPHIBIOUS_HALF_FROM_TECH = 2
Module.AMPHIBIOUS_HALF_UNTIL_TECH = 2
Module.AMPHIBIOUS_CHEAP_MASS = 400
Module.TECH3_MULTIPLIER = 2

local function HashOf(blueprint)
    local hash = type(blueprint) == 'table' and blueprint.CategoriesHash
    return type(hash) == 'table' and hash or {}
end

-- Is this blueprint a front-line land unit at all?
function Module.Counts(blueprint)
    local hash = HashOf(blueprint)
    if hash.MOBILE ~= true then return false, 'not_mobile' end
    -- A SACU carries both tags; 'subcommander' is the more useful answer.
    if hash.SUBCOMMANDER == true then return false, 'subcommander' end
    if hash.ENGINEER == true then return false, 'engineer' end
    if hash.EXPERIMENTAL == true then return false, 'experimental' end
    if hash.LAND ~= true and hash.AMPHIBIOUS ~= true then return false, 'not_land' end
    return true
end

local function Tech(blueprint)
    local hash = HashOf(blueprint)
    for tech = 3, 1, -1 do
        if hash['TECH' .. tostring(tech)] == true then return tech end
    end
    return 1
end

-- Direct-fire damage per second against ground, summed over the unit's weapons.
-- RateOfFire is shots per second, MuzzleSalvoSize is rounds per salvo.
function Module.GroundDps(blueprint)
    local weapons = type(blueprint) == 'table' and blueprint.Weapon or nil
    if type(weapons) ~= 'table' then return 0 end
    local total = 0
    for index = 1, table.getn(weapons) do
        local weapon = weapons[index]
        if type(weapon) == 'table' and weapon.WeaponCategory == 'Direct Fire' then
            local restrict = weapon.TargetRestrictOnlyAllow
            local allow = type(restrict) == 'string' and string.upper(restrict) or ''
            local airOnly = string.find(allow, 'AIR') and not string.find(allow, 'LAND')
            if not airOnly then
                local damage = num(weapon.Damage, 0)
                local salvo = num(weapon.MuzzleSalvoSize, 1)
                local rate = num(weapon.RateOfFire, 0)
                total = total + damage * salvo * rate
            end
        end
    end
    return total
end

-- Returns weight, reason. `reason` is nil for the computed value and
-- 'override' / 'heavy_rank_missing' when something else decided it.
function Module.Weigh(blueprint, id)
    local override = type(id) == 'string' and Module.OVERRIDES[id] or nil
    if override then return override, 'override' end
    local counts, why = Module.Counts(blueprint)
    if not counts then return 0, why end
    local defense = type(blueprint) == 'table' and blueprint.Defense or nil
    local economy = type(blueprint) == 'table' and blueprint.Economy or nil
    local health = type(defense) == 'table' and num(defense.Health, 0) or 0
    local mass = type(economy) == 'table' and num(economy.BuildCostMass, 0) or 0
    local dps = Module.GroundDps(blueprint)
    if health <= 0 or dps <= 0 then return 0, 'heavy_rank_missing' end
    local weight = health * dps
    local tech = Tech(blueprint)
    if tech >= 3 then weight = weight * Module.TECH3_MULTIPLIER end
    local hash = HashOf(blueprint)
    local amphibious = hash.AMPHIBIOUS == true
        or (type(blueprint.Physics) == 'table' and blueprint.Physics.MotionType == 'RULEUMT_Hover')
    if amphibious and tech >= Module.AMPHIBIOUS_HALF_FROM_TECH
        and tech <= Module.AMPHIBIOUS_HALF_UNTIL_TECH
        and mass > 0 and mass <= Module.AMPHIBIOUS_CHEAP_MASS then
        weight = weight * 0.5
    end
    return floor(weight + 0.5), nil
end

-- v156: the anti-air tier of one blueprint, for the owner's formula
-- (`explicitSquad (AA units possibility Т3 > Т2 > Т1)`). Anti-air is a bonus,
-- never a requirement: a squad without it stays eligible and simply ranks after
-- one with it.
function Module.AaTier(blueprint)
    local hash = HashOf(blueprint)
    if hash.ANTIAIR ~= true then return 0 end
    return Tech(blueprint)
end

-- What a squad is worth for the pick: the best anti-air it carries and the
-- heavy count per tier plus the summed weight. `entries` is a list of
-- `{blueprint = <bp table>, id = <blueprintId for the overrides>}`.
-- One pass, no orders, no state.
function Module.Squad(entries)
    -- v157: `tier` is the highest TECH the counted units carry -- the number the
    -- owner means by "тир сквада" when an experimental waits for a better squad.
    local bundle = {aaTier = 0, tier = 0, heavy = {t3 = 0, t2 = 0, t1 = 0, score = 0}}
    for index = 1, table.getn(entries or {}) do
        local entry = entries[index]
        local blueprint = type(entry) == 'table' and entry.blueprint or nil
        local aa = Module.AaTier(blueprint)
        if aa > bundle.aaTier then bundle.aaTier = aa end
        local weight = Module.Weigh(blueprint, type(entry) == 'table' and entry.id or nil)
        if weight > 0 then
            bundle.heavy.score = bundle.heavy.score + weight
            local tech = Tech(blueprint)
            if tech > bundle.tier then bundle.tier = tech end
            local key = 't' .. tostring(tech)
            if bundle.heavy[key] then bundle.heavy[key] = bundle.heavy[key] + 1 end
        end
    end
    return bundle
end

-- Ranking helper for the squad-pick phase: bigger is better, ties by a stable
-- key so two clients choose the same squad.
function Module.Rank(entries)
    table.sort(entries, function(a, b)
        local aw, bw = a.weight or 0, b.weight or 0
        if aw ~= bw then return aw > bw end
        return (a.id or 0) < (b.id or 0)
    end)
    return entries
end

function Module.GetHeavy()
    return Module
end

-- FAF import() returns the module environment, not the table returned by this
-- file.  Keep the Module method above for direct harness loaders and expose the
-- accessor in that environment for runtime.lua.
function GetHeavy() return Module end

return Module
