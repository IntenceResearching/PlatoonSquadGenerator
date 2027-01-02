-- v141: the Trajectory tab's sim model. Points the player places, the modes that
-- decide who follows them, and the strict per-point passability check.
--
-- This file is deliberately additive: it owns one table per army and never
-- touches squads, factories or orders. Routing (which squad walks the points),
-- the panel and the in-world editor come in later versions; the protocol here is
-- what they will speak.
--
-- Rules taken from docs/design/TRAJECTORY.md:
--   * points 1..N, the player's order is the order of travel, never reordered;
--   * a squad starts at the NEAREST point and then cycles (section 3.4);
--   * modes: 'precise' (the assigned groups ignore the factory route) and
--     'alternate' (squads alternate between their rally and the trajectory);
--   * 'link' joins two alternate trajectories only, mutually, no chains;
--   * the filter turns land / sea / air units off; the strict rule is checked
--     per point, by movement type AND categories, and every disagreement is
--     written down instead of guessed.
-- Lua 5.0: no goto, no '#' on tables, no math.huge (see `finite`).
local Module = {}

Module.MAX_TRAJECTORIES = 16
Module.MAX_POINTS = 32
Module.MAX_GROUPS = 8
Module.MIN_POINT_SPACING = 1.5   -- metres; closer points are refused, not merged
Module.MODES = {precise = true, alternate = true}
Module.KINDS = {land = true, sea = true, air = true}

local floor = math.floor
local sqrt = math.sqrt
local size = function(t) return t and table.getn(t) or 0 end
local function Msg(key, args) return {key = key, args = args or {}} end
-- math.huge does not exist in the game's Lua 5.0 (v110 was lost to exactly that),
-- so the bounds are written as plain numbers.
local HUGE = 1e308
local function finite(value)
    return type(value) == 'number' and value == value and value < HUGE and value > -HUGE
end
local function wholeNumber(value)
    return finite(value) and value == floor(value)
end

function Module.New()
    -- v161 (3.2): `phases` is the alternation counter, keyed per pair
    -- «group <-> trajectory». It lives in the model, not on the group, so a rebuilt
    -- group does not restart the alternation at "own route" every time, and two
    -- clients that saw the same actions hold the same numbers.
    return {enabled = false, revision = 0, nextId = 1, list = {}, order = {}, phases = {}}
end

-- Every published field is a number, a string, a boolean or a table of them:
-- the snapshot crosses to the UI through Sync and must stay replay-neutral.
-- v165 (TRAJECTORY.md 5.1, "закрепление"): a point may be pinned to a unit -- the
-- engine's own word for it is `IssueFormAttack(units, target, formation)`, where the
-- target is a Unit. The pin lives on the point as its fourth element, so removing or
-- reordering points moves it with them and no index bookkeeping is needed.
local function CopyTarget(target)
    if type(target) ~= 'table' then return nil end
    if not wholeNumber(target.id) or target.id < 0 then return nil end
    return {id = target.id,
        army = wholeNumber(target.army) and target.army or -1,
        kind = target.kind == 'repair' and 'repair' or 'attack'}
end

local function CopyPoint(point)
    local copy = {point[1], point[2], point[3]}
    local target = CopyTarget(point[4])
    if target then copy[4] = target end
    -- Fifth slot is the ground waypoint type.  It is separate from the
    -- optional unit target in slot four: Attack can be a ground attack or a
    -- targeted attack, while Move and Patrol never need a unit pin.
    if point[5]=='move' or point[5]=='patrol' or point[5]=='attack' then
        copy[5]=point[5]
    end
    return copy
end

-- v161: the counters of one trajectory, as plain numbers keyed by group id.
function PhasesOf(state, trajectoryId)
    local out = {}
    if type(state) ~= 'table' or type(state.phases) ~= 'table' then return out end
    local prefix = tostring(trajectoryId) .. ':'
    for key, value in pairs(state.phases) do
        if type(key) == 'string' and string.sub(key, 1, string.len(prefix)) == prefix
            and finite(value) then
            out[tonumber(string.sub(key, string.len(prefix) + 1)) or key] = value
        end
    end
    return out
end

-- v164 (TRAJECTORY.md 12.2): does the route cross water? The sim knows the height,
-- the panel does not, and the answer has to be visible *before* squads are refused
-- -- otherwise "Sea: off" looks like a bug. Counted once per revision of the
-- trajectory, so a publish costs nothing while nothing changes.
--
-- The contract of `env.Terrain(x, z)`, here and in every check below: a number
-- that is negative where the point lies under water. v194: in FA that is the
-- terrain *relative to the water surface* (`GetTerrainHeight - GetSurfaceHeight`;
-- the heightmap itself is never negative, so the v147 reading "terrain below
-- zero" never saw a wet point -- game_28361825). The sim hands that source over
-- (runtime.lua trajectoryTerrain, Methods:TrajectoryTerrain below); a harness
-- may still hand a plain height with the same sign rule.
local function TerrainOf(env)
    local terrain = type(env) == 'table' and env.Terrain or nil
    local kind = type(terrain)
    if kind == 'function' or kind == 'cfunction' or kind == 'userdata' then return terrain end
    return nil
end

local function WaterCounts(t, terrain)
    if not terrain then return nil, nil end
    if t.waterRevision == t.revision and rawequal(t.waterTerrain, terrain) then
        return t.waterCount, t.dryCount
    end
    local wet, dry = 0, 0
    for index = 1, size(t.points) do
        local point = t.points[index]
        local ok, height = pcall(terrain, point[1], point[3])
        if ok and type(height) == 'number' then
            if height < 0 then wet = wet + 1 else dry = dry + 1 end
        end
    end
    t.waterRevision, t.waterTerrain = t.revision, terrain
    t.waterCount, t.dryCount = wet, dry
    return wet, dry
end

function Module.Snapshot(state, env)
    local list = {}
    if type(state) == 'table' then
        local order = state.order or {}
        for index = 1, size(order) do
            local t = state.list[order[index]]
            if t then
                local points = {}
                for i = 1, size(t.points) do points[i] = CopyPoint(t.points[i]) end
                local groups = {}
                for i = 1, size(t.groups) do groups[i] = t.groups[i] end
                local wet, dry = WaterCounts(t, TerrainOf(env))
                list[size(list) + 1] = {
                    id = t.id, revision = t.revision, name = t.name,
                    mode = t.mode, enabled = t.enabled == true,
                    points = points, groups = groups, link = t.link,
                    filter = {land = t.filter.land == true, sea = t.filter.sea == true,
                        air = t.filter.air == true},
                    phase = t.phase or 0,
                    phases = PhasesOf(state, t.id),
                    water = wet or 0, dry = dry or 0,
                }
            end
        end
    end
    -- The per-pair counters travel with the snapshot (3.2: "in the snapshot only for
    -- display"): the panel shows them, and the router reads them when a group has no
    -- bit of its own yet.
    local phases = {}
    if type(state) == 'table' and type(state.phases) == 'table' then
        for key, value in pairs(state.phases) do
            if finite(value) then phases[key] = value end
        end
    end
    local lost = nil
    if type(state) == 'table' and type(state.lost) == 'table' then
        lost = {reason = state.lost.reason, count = state.lost.count or 0,
            revision = state.lost.revision or 0}
    end
    return {on = type(state) == 'table' and state.enabled == true or false,
        revision = type(state) == 'table' and state.revision or 0, list = list,
        phases = phases, lost = lost}
end

local function Find(state, id)
    if not wholeNumber(id) then return nil end
    return state.list[id]
end

local function Bump(t)
    t.revision = (t.revision or 0) + 1
    return t.revision
end

local function Conflict(actual, expected)
    return Msg('trajectory_revision_conflict', {expected = expected, actual = actual})
end

-- v180 (ENGINE-RULES E-47, game_28342505): the engine's `table.getn` remembers a
-- length once `table.remove` has touched a table (Lua 5.0 `luaL_setn`), and a
-- later `list[size(list)+1] = x` is invisible to it.  v141..v179 took a deleted
-- trajectory out of `state.order` with table.remove; every trajectory created
-- afterwards was written to a slot the length no longer covered -- the snapshot
-- stayed empty, the switch answered `empty`, and the owner saw four "created"
-- replies and no trajectory.  The same mix broke `t.groups` after an unassign.
-- The lists here are grown by index, so they are shrunk by rebuilding, never
-- by table.remove.
local function Without(list, skip)
    local kept = {}
    for index = 1, size(list) do
        if index ~= skip then kept[size(kept) + 1] = list[index] end
    end
    return kept
end

local function NewTrajectory(state, name)
    local id = state.nextId
    state.nextId = id + 1
    local t = {
        id = id, revision = 0, name = name or ('trajectory ' .. tostring(id)),
        enabled = true, mode = 'precise', points = {}, groups = {}, link = nil,
        filter = {land = true, sea = true, air = true}, phase = 0,
    }
    state.list[id] = t
    state.order[size(state.order) + 1] = id
    return t
end

-- The nearest point is computed once per route issue (section 3.4): ties go to
-- the lower index so that two clients pick the same start.
function Module.NearestPoint(points, x, z)
    local best, bestIndex, bestDistance = nil, nil, nil
    for index = 1, size(points) do
        local point = points[index]
        local dx, dz = point[1] - x, point[3] - z
        local distance = dx * dx + dz * dz
        if bestDistance == nil or distance < bestDistance then
            best, bestIndex, bestDistance = point, index, distance
        end
    end
    if not best then return nil end
    return bestIndex, sqrt(bestDistance)
end

-- Cycle of point indexes starting at `first`: 2 -> 3 -> 1 -> 2 for three points.
function Module.Cycle(points, first)
    local count = size(points)
    local order = {}
    if count == 0 then return order end
    local start = wholeNumber(first) and first or 1
    if start < 1 or start > count then start = 1 end
    for step = 0, count - 1 do
        local index = start + step
        if index > count then index = index - count end
        order[size(order) + 1] = index
    end
    return order
end

-- A route that lies only on water: no dry point at all, so ground units cannot
-- walk any part of it. `env` is the same {Terrain, Radius} the passability check
-- uses (negative under water, see WaterCounts). An empty list is not water-only
-- -- there is nothing to walk.
function Module.WaterOnly(trajectory, env)
    if type(trajectory) ~= 'table' then return false end
    local points = trajectory.points
    if type(points) ~= 'table' or size(points) == 0 then return false end
    env = env or {}
    -- The engine, FAF and a harness each hand the height function over differently
    -- (function / cfunction / callable userdata); anything else is "no source".
    local terrain = type(env.Terrain)
    if terrain ~= 'function' and terrain ~= 'cfunction' and terrain ~= 'userdata' then
        return false
    end
    local index
    for index = 1, size(points) do
        local point = points[index]
        local height = env.Terrain(point[1], point[3])
        if type(height) == 'number' and height >= 0 then return false end
    end
    return true
end

-- Per-unit passability -------------------------------------------------------
-- v147: one trajectory, one route for the squad, but whether a unit can go
-- through the points is its own business. The owner's model is three states:
--
--   air                       -> anywhere, nothing to check;
--   amphibious / hover        -> land and water both;
--   water (naval)             -> water only;
--   everything else           -> land only, a wet point is a hard stop.
--
-- `entries` is a list of {unit = <anything>, blueprint = <bp table>}; the answer is
-- the units that can walk every point plus the ones that cannot, each with the
-- reason Module.Fits gave (`point_wet:2`, `point_dry:1`, `filter_sea`, ...).
-- The order of `fit` is the order of `entries`, so dispatch stays deterministic.
function Module.Select(trajectory, entries, env)
    local fit, excluded = {}, {}
    if type(trajectory) ~= 'table' or type(entries) ~= 'table' then return fit, excluded end
    local index
    for index = 1, size(entries) do
        local entry = entries[index]
        local unit = type(entry) == 'table' and entry.unit or nil
        local blueprint = type(entry) == 'table' and entry.blueprint or nil
        local ok, reason = Module.Fits(trajectory, blueprint, env or {})
        if ok then
            fit[size(fit) + 1] = unit
        else
            excluded[size(excluded) + 1] = {unit = unit, reason = reason}
        end
    end
    return fit, excluded
end

-- Routing --------------------------------------------------------------------
-- v146: the steps a group walks when a trajectory is assigned to it. The shape is
-- the sim's own route -- {action='move'|'patrol', position={x,y,z}} -- the one the
-- factory queue and the editor's waypoints already produce, so dispatch, formation
-- and correction need no new branch.
--
-- * the walk starts at the point nearest to the group (spec 3.4) and then follows
--   the order the player made;
-- * the last step is a patrol back to that first point: the loop closes and the
--   squad keeps walking it, as a factory patrol does;
-- * fewer than two points is not a route -- one point is a rally, not a path.
function Module.Steps(trajectory, x, z)
    if type(trajectory) ~= 'table' or trajectory.enabled ~= true then return nil end
    local points = trajectory.points
    if type(points) ~= 'table' or size(points) < 2 then return nil end
    local first = 1
    if type(x) == 'number' and type(z) == 'number' then
        first = Module.NearestPoint(points, x, z) or 1
    end
    local order = Module.Cycle(points, first)
    local steps = {}
    local index
    for index = 1, size(order) do
        local point = points[order[index]]
        local target = CopyTarget(point[4])
        local waypoint=point[5]=='patrol' and 'patrol' or point[5]=='attack' and 'attack' or 'move'
        local step = {action = waypoint, position = {point[1], point[2], point[3]}}
        if target then
            -- The engine takes a Unit here (`IssueFormAttack(units, target, ...)`),
            -- so the route asks for that exact unit; the runtime checks it is still
            -- alive before issuing and falls back to the point when it is not.
            step.action = target.kind == 'repair' and 'repair' or 'attack'
            step.target = target
        end
        steps[size(steps) + 1] = step
    end
    local back = points[order[1]]
    steps[size(steps) + 1] = {action = 'patrol', position = {back[1], back[2], back[3]}}
    return steps
end

-- v161 (TRAJECTORY.md 3.2): the alternation counter, per pair «group <-> trajectory».
-- The rules it has to keep, all of them from the specification:
--
--   * the pair, not the group alone and not the whole army: two groups on one
--     trajectory must not eat each other's phases;
--   * the counter is the model's, so a rebuilt group (a new rally, a finished
--     squad) does not start again from "own route";
--   * it survives a rebuild of the trajectory: `Advance` never resets it, and the
--     default is 0 only until the first dispatch;
--   * it is a number, not a bit, so two clients that saw the same actions read the
--     same value and the log can quote it.
function Module.PhaseKey(trajectoryId, groupId)
    return tostring(trajectoryId) .. ':' .. tostring(groupId)
end

function Module.Phase(state, trajectoryId, groupId)
    if type(state) ~= 'table' or type(state.phases) ~= 'table' then return 0 end
    local value = state.phases[Module.PhaseKey(trajectoryId, groupId)]
    if not finite(value) or value < 0 then return 0 end
    return math.floor(value)
end

-- One dispatch of this pair has gone out: the next one gets the other side.
-- Returns the new phase; the trajectory's own `phase` is the total over its pairs.
function Module.Advance(state, trajectoryId, groupId)
    if type(state) ~= 'table' then return nil end
    state.phases = state.phases or {}
    local key = Module.PhaseKey(trajectoryId, groupId)
    local phase = Module.Phase(state, trajectoryId, groupId) + 1
    state.phases[key] = phase
    local trajectory = type(state.list) == 'table' and state.list[trajectoryId] or nil
    if type(trajectory) == 'table' then
        trajectory.phase = (finite(trajectory.phase) and trajectory.phase or 0) + 1
    end
    return phase
end

-- The side of the alternation this dispatch uses: 0 -> the group's own route,
-- 1 -> the trajectory, 2 -> own, ... A group with no counter yet is on 0.
function Module.Turn(state, trajectoryId, groupId)
    return math.mod(Module.Phase(state, trajectoryId, groupId), 2) == 1
end

-- The trajectory this group points at right now (precise or alternate, enabled).
-- The router uses it, and so does the runtime when it has to advance the counter of
-- a dispatch that went by the group's own route.
function Module.Assigned(state, groupId)
    if type(state) ~= 'table' then return nil end
    local list = state.list or {}
    -- A snapshot carries `list` as an array and no `order`; the raw state carries
    -- `list` keyed by id plus `order`. Both have to answer, because the runtime asks
    -- the snapshot and the model asks the state.
    local order = state.order
    if type(order) ~= 'table' then
        order = {}
        for index = 1, size(list) do order[index] = index end
    end
    for index = 1, size(order) do
        local candidate = list[order[index]]
        if type(candidate) == 'table' and candidate.enabled == true then
            local groups = candidate.groups or {}
            for slot = 1, size(groups) do
                if groups[slot] == groupId then return candidate end
            end
        end
    end
    return nil
end

-- The trajectory that answers for this group and the steps it gives; nil means
-- "use the group's own route this time".
--
-- * 'precise': the assigned group always walks the trajectory;
-- * 'alternate': the group alternates between its own route and the trajectory,
--   one dispatch each -- `turn` is the group's alternation bit;
-- * a joined pair (link) alternates between the two trajectories instead: `turn`
--   picks which one, so a squad never mixes them inside one dispatch.
-- The per-unit passability check (Module.Fits) is not applied here: a route is
-- one list for the whole squad, and the unit that cannot walk a point is a
-- dispatch-time decision.
function Module.Route(state, groupId, x, z, turn)
    if type(state) ~= 'table' or state.on ~= true then return nil end
    local list = state.list or {}
    local index, found
    for index = 1, size(list) do
        local candidate = list[index]
        if type(candidate) == 'table' and candidate.enabled == true then
            local groups = candidate.groups or {}
            local slot
            for slot = 1, size(groups) do
                if groups[slot] == groupId then found = candidate end
            end
        end
    end
    if not found then return nil end
    -- v161: `turn` stays an explicit argument for the tests and for a caller that
    -- keeps its own bit; when it is absent the model's pair counter answers.
    if turn == nil then turn = Module.Turn(state, found.id, groupId) end
    local steps = Module.Steps(found, x, z)
    if found.mode == 'precise' then
        if steps then return steps, found end
        return nil
    end
    local joined
    if found.link then
        for index = 1, size(list) do
            local candidate = list[index]
            if type(candidate) == 'table' and candidate.id == found.link then joined = candidate end
        end
    end
    local joinedSteps = Module.Steps(joined, x, z)
    if turn == true then
        if steps then return steps, found end
        if joinedSteps then return joinedSteps, joined end
        return nil
    end
    if joinedSteps then return joinedSteps, joined end
    return nil
end

-- Passability ---------------------------------------------------------------
-- Two independent sources, as the specification demands: Physics.MotionType and
-- CategoriesHash. The answer is 'air' / 'water' / 'amphibious' / 'land', plus a
-- conflict flag when the two sources disagree (the caller logs it once).
-- v194: `RULEUMT_SurfacingSub` (a submarine, or a Seraphim destroyer --
-- game_28361825 logged `motion=none` for xss0201) is water as well.
local function HashOf(blueprint)
    local hash = type(blueprint) == 'table' and blueprint.CategoriesHash
    return type(hash) == 'table' and hash or {}
end

function Module.Class(blueprint)
    local hash = HashOf(blueprint)
    local physics = type(blueprint) == 'table' and blueprint.Physics or nil
    local motion = type(physics) == 'table' and physics.MotionType or nil
    local byCategories
    if hash.AIR == true or (hash.MOBILE == true and hash.BOMBER == true) then
        byCategories = 'air'
    elseif hash.AMPHIBIOUS == true then
        byCategories = 'amphibious'
    elseif hash.NAVAL == true then
        byCategories = 'water'
    elseif hash.LAND == true then
        byCategories = 'land'
    end
    local byMotion
    if motion == 'RULEUMT_Air' or motion == 'RULEUMT_Space' then byMotion = 'air'
    elseif motion == 'RULEUMT_Amphibious' or motion == 'RULEUMT_AmphibiousFloating'
        or motion == 'RULEUMT_Hover' then byMotion = 'amphibious'
    elseif motion == 'RULEUMT_Water' or motion == 'RULEUMT_SurfacingSub' then byMotion = 'water'
    elseif motion == 'RULEUMT_Land' then byMotion = 'land'
    end
    local conflict = byCategories ~= nil and byMotion ~= nil
        and byCategories ~= byMotion
        and not (byCategories == 'amphibious' or byMotion == 'amphibious')
    local final = byMotion or byCategories
    if byMotion and byCategories and (byCategories == 'amphibious' or byMotion == 'amphibious') then
        final = 'amphibious'
    end
    return final, conflict == true, byCategories, byMotion
end

-- v164 (owner's rule, 2026-12-27): "никаких блюпринтов -- в игре есть тэги под
-- конкретные возможности проходимости". The kind above is therefore *read* from
-- the engine and never guessed: `Categories` (AIR / AMPHIBIOUS / NAVAL / LAND) and
-- `Physics.MotionType` (RULEUMT_*) are the whole input, there is no blueprint id
-- anywhere in this file. `Tags` hands both sources back as one record, because a
-- verdict the player cannot check against his own blueprint is not a verdict.
function Module.Tags(blueprint)
    local kind, conflict, byCategories, byMotion = Module.Class(blueprint)
    return {kind = kind, conflict = conflict == true,
        categories = byCategories or 'none', motion = byMotion or 'none'}
end

-- The shoreline is sampled at the unit's own size, taken from the blueprint the
-- engine hands over (`Footprint`), not from a table in the mod: a hover tank on a
-- beach and a Percival on the same beach must not share a guess. One tile is the
-- floor -- a radius of zero means "the point only", which is what v147 did and
-- what let a coastal point pass a ground unit.
function Module.UnitRadius(blueprint)
    local footprint = type(blueprint) == 'table' and blueprint.Footprint or nil
    if type(footprint) ~= 'table' then return 1 end
    local sizeX, sizeZ = tonumber(footprint.SizeX), tonumber(footprint.SizeZ)
    if not sizeX or not sizeZ then return 1 end
    local half = math.max(sizeX, sizeZ) / 2
    if half < 1 then half = 1 end
    return half
end

local function FilterKey(kind)
    if kind == 'air' then return 'air' end
    if kind == 'water' then return 'sea' end
    return 'land'
end

-- env must provide Terrain(x, z) -> terrain relative to the water surface
-- (negative under water, see WaterCounts); `Radius` is only a floor over the
-- per-unit size from Module.UnitRadius. Sampling the neighbourhood is required: a
-- point on the shoreline is not a point on land.
local OFFSETS = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

-- v194: what a ship needs under the keel. FAF's nav mesh lets a naval unit into
-- water at least this deep (lua/sim/NavGenerator.lua, MinWaterDepthNaval = 1.5);
-- the shallows of a beach are dry land to it, although they are wet to a tank.
Module.MIN_NAVAL_DEPTH = 1.5

-- Is any sample of the point's square at or below `level` (0: under water at all,
-- -MIN_NAVAL_DEPTH: deep enough for a ship)?
local function Below(env, point, radius, level)
    if env.Terrain(point[1], point[3]) < level then return true end
    if not radius or radius <= 0 then return false end
    for index = 1, size(OFFSETS) do
        local offset = OFFSETS[index]
        if env.Terrain(point[1] + offset[1] * radius, point[3] + offset[2] * radius) < level then
            return true
        end
    end
    return false
end

local function Wet(env, point, radius)
    return Below(env, point, radius, 0)
end

local function Navigable(env, point, radius)
    -- `<` against -1.5 + epsilon keeps a depth of exactly 1.5 navigable, as in FAF.
    return Below(env, point, radius, -Module.MIN_NAVAL_DEPTH + 1e-9)
end

-- Returns ok, reason. The reason is a stable code so the log line stays cheap.
function Module.Fits(trajectory, blueprint, env)
    if type(trajectory) ~= 'table' or size(trajectory.points) == 0 then
        return false, 'no_points'
    end
    local kind, conflict = Module.Class(blueprint)
    if not kind then return false, 'unknown_type' end
    local filter = trajectory.filter or {}
    if filter[FilterKey(kind)] ~= true then return false, 'filter_' .. FilterKey(kind) end
    if kind == 'air' then return true, nil, conflict end
    -- v164: the radius comes from the unit, `env.Radius` is only a floor (a caller
    -- that knows the whole formation is wider than one unit may raise it).
    local radius = Module.UnitRadius(blueprint)
    local envRadius = type(env) == 'table' and tonumber(env.Radius) or nil
    if envRadius and envRadius > radius then radius = envRadius end
    for index = 1, size(trajectory.points) do
        local point = trajectory.points[index]
        if kind == 'amphibious' then
            -- Amphibious and hover units go anywhere.
        elseif kind == 'land' and Wet(env, point, radius) then
            return false, 'point_wet:' .. tostring(index), conflict
        elseif kind == 'water' and not Navigable(env, point, radius) then
            -- v194: wet is not enough for a ship -- the water has to be deep
            -- enough (MIN_NAVAL_DEPTH) somewhere in the point's square.
            return false, 'point_dry:' .. tostring(index), conflict
        end
    end
    return true, nil, conflict
end

-- Protocol ------------------------------------------------------------------
-- Point coordinates are stored with the height reported by the engine.  The
-- model is also used by harnesses and by clients without the terrain API; in
-- that case keep the old zero fallback (or the existing height on a move)
-- instead of inventing a native value.
local function PointHeight(x, z)
    local terrain = rawget(_G, 'GetTerrainHeight')
    local kind = type(terrain)
    if kind ~= 'function' and kind ~= 'cfunction' and kind ~= 'userdata' then
        return nil
    end
    local ok, height = pcall(terrain, x, z)
    if ok and finite(height) then return height end
    return nil
end

local function PointValid(state, t, x, z, skip)
    if not (finite(x) and finite(z)) then return false, 'coordinates' end
    for index = 1, size(t.points) do
        if index ~= skip then
            local point = t.points[index]
            local dx, dz = point[1] - x, point[3] - z
            if sqrt(dx * dx + dz * dz) < Module.MIN_POINT_SPACING then return false, 'spacing' end
        end
    end
    return true
end

local function Unlink(state, t)
    if not t.link then return end
    local other = state.list[t.link]
    if other and other.link == t.id then other.link = nil; Bump(other) end
    t.link = nil
end

function Module.Action(state, action, data)
    data = type(data) == 'table' and data or {}
    -- Army-level operations: toggle, create, delete.
    if action == 'trajectory_toggle' then
        if data.expectedTrajectoryRevision ~= nil
            and data.expectedTrajectoryRevision ~= state.revision then
            return Conflict(state.revision, data.expectedTrajectoryRevision)
        end
        local value = data.value
        if value == nil then value = not state.enabled end
        if type(value) ~= 'boolean' then return Msg('trajectory_invalid', {reason = 'value'}) end
        -- v175: the switch has nothing to turn on while the army has no
        -- trajectory (owner, 2026-12-28: "it can be switched on without a
        -- single one").  Switching off is always allowed.
        if value and size(state.order) == 0 then
            return Msg('trajectory_invalid', {reason = 'empty'})
        end
        state.enabled = value
        state.revision = state.revision + 1
        return Msg('trajectory_ok', {on = value, revision = state.revision})
    end
    if action == 'trajectory_create' then
        if data.expectedTrajectoryRevision ~= nil
            and data.expectedTrajectoryRevision ~= state.revision then
            return Conflict(state.revision, data.expectedTrajectoryRevision)
        end
        if size(state.order) >= Module.MAX_TRAJECTORIES then
            return Msg('trajectory_invalid', {reason = 'limit'})
        end
        local t = NewTrajectory(state, data.name)
        state.revision = state.revision + 1
        return Msg('trajectory_ok', {id = t.id, revision = state.revision})
    end
    if action == 'trajectory_delete' then
        if data.expectedTrajectoryRevision ~= nil
            and data.expectedTrajectoryRevision ~= state.revision then
            return Conflict(state.revision, data.expectedTrajectoryRevision)
        end
        local t = Find(state, data.id)
        if not t then return Msg('trajectory_invalid', {reason = 'id'}) end
        Unlink(state, t)
        state.list[t.id] = nil
        local order = {}
        for index = 1, size(state.order) do
            if state.order[index] ~= t.id then order[size(order) + 1] = state.order[index] end
        end
        state.order = order
        for _, other in pairs(state.list) do
            if other.link == t.id then other.link = nil; Bump(other) end
        end
        state.revision = state.revision + 1
        return Msg('trajectory_ok', {id = t.id, revision = state.revision})
    end
    -- Per-trajectory operations all address one id and one revision.
    local t = Find(state, data.id)
    if not t then return Msg('trajectory_invalid', {reason = 'id'}) end
    if data.expectedRevision ~= nil and data.expectedRevision ~= t.revision then
        return Conflict(t.revision, data.expectedRevision)
    end
    if action == 'trajectory_point_add' then
        if data.waypoint~=nil and data.waypoint~='move' and data.waypoint~='patrol'
            and data.waypoint~='attack' then
            return Msg('trajectory_invalid', {reason = 'waypoint'})
        end
        if size(t.points) >= Module.MAX_POINTS then
            return Msg('trajectory_invalid', {reason = 'points'})
        end
        local ok, reason = PointValid(state, t, data.x, data.z)
        if not ok then return Msg('trajectory_invalid', {reason = reason}) end
        local index = data.index
        if index == nil then index = size(t.points) + 1 end
        if not wholeNumber(index) or index < 1 or index > size(t.points) + 1 then
            return Msg('trajectory_invalid', {reason = 'index'})
        end
        local made = {data.x, PointHeight(data.x, data.z) or 0, data.z}
        local target = CopyTarget(data.target)
        if target then made[4] = target end
        if data.waypoint then made[5] = data.waypoint end
        table.insert(t.points, index, made)
        Bump(t)
        return Msg('trajectory_ok', {id = t.id, index = index, revision = t.revision})
    elseif action == 'trajectory_point_move' then
        if data.waypoint~=nil and data.waypoint~='move' and data.waypoint~='patrol'
            and data.waypoint~='attack' then
            return Msg('trajectory_invalid', {reason = 'waypoint'})
        end
        if not wholeNumber(data.index) or data.index < 1 or data.index > size(t.points) then
            return Msg('trajectory_invalid', {reason = 'index'})
        end
        -- The point being moved does not collide with itself.
        local ok, reason = PointValid(state, t, data.x, data.z, data.index)
        if not ok then return Msg('trajectory_invalid', {reason = reason}) end
        local point = t.points[data.index]
        point[1], point[2], point[3] = data.x,
            PointHeight(data.x, data.z) or point[2] or 0, data.z
        -- nil keeps the pin (a drag is not a repin), false releases it, a table
        -- repins to another unit.
        if data.target == false then point[4] = nil
        elseif data.target ~= nil then point[4] = CopyTarget(data.target) end
        if data.waypoint~=nil then point[5]=data.waypoint end
        Bump(t)
        return Msg('trajectory_ok', {id = t.id, index = data.index, revision = t.revision})
    elseif action == 'trajectory_point_remove' then
        if not wholeNumber(data.index) or data.index < 1 or data.index > size(t.points) then
            return Msg('trajectory_invalid', {reason = 'index'})
        end
        table.remove(t.points, data.index)
        Bump(t)
        return Msg('trajectory_ok', {id = t.id, revision = t.revision})
    elseif action == 'trajectory_mode' then
        if not Module.MODES[data.mode] then return Msg('trajectory_invalid', {reason = 'mode'}) end
        if data.mode == t.mode then return Msg('trajectory_ok', {id = t.id, mode = t.mode}) end
        if data.mode == 'precise' and t.link then Unlink(state, t) end
        t.mode = data.mode
        Bump(t)
        return Msg('trajectory_ok', {id = t.id, mode = t.mode, revision = t.revision})
    elseif action == 'trajectory_assign' then
        if not wholeNumber(data.groupId) then return Msg('trajectory_invalid', {reason = 'group'}) end
        local value = data.value
        if value == nil then value = true end
        if type(value) ~= 'boolean' then return Msg('trajectory_invalid', {reason = 'value'}) end
        local found = nil
        for index = 1, size(t.groups) do
            if t.groups[index] == data.groupId then found = index; break end
        end
        local switched = false
        if value and not found then
            if size(t.groups) >= Module.MAX_GROUPS then
                return Msg('trajectory_invalid', {reason = 'groups'})
            end
            t.groups[size(t.groups) + 1] = data.groupId
            -- v176 (game_28340317): the owner assigned two groups, joined two
            -- trajectories and never pressed the army switch; 28 squads went by
            -- their own route and the panel only said "Траектория ВЫКЛ" in a
            -- button label.  Assigning a group is the clearest intent there is,
            -- so it turns the switch on; switching off again stays explicit.
            if state.enabled ~= true then
                state.enabled = true
                state.revision = state.revision + 1
                switched = true
            end
        elseif not value and found then
            t.groups = Without(t.groups, found)
        end
        Bump(t)
        return Msg('trajectory_ok', {id = t.id, revision = t.revision,
            on = state.enabled == true, switchedOn = switched})
    elseif action == 'trajectory_link' then
        local otherId = data.otherId
        if otherId == nil then
            Unlink(state, t)
            Bump(t)
            return Msg('trajectory_ok', {id = t.id, revision = t.revision})
        end
        if not wholeNumber(otherId) or otherId == t.id then
            return Msg('trajectory_link_invalid', {reason = 'self'})
        end
        local other = Find(state, otherId)
        if not other then return Msg('trajectory_link_invalid', {reason = 'id'}) end
        if t.mode ~= 'alternate' or other.mode ~= 'alternate' then
            return Msg('trajectory_link_invalid', {reason = 'mode'})
        end
        -- Chains longer than two make alternation non-deterministic.
        if other.link and other.link ~= t.id and other.link ~= nil then
            return Msg('trajectory_link_chain', {})
        end
        if t.link and t.link ~= otherId then
            local previous = state.list[t.link]
            if previous and previous.link == t.id then previous.link = nil; Bump(previous) end
        end
        t.link = otherId
        other.link = t.id
        Bump(t); Bump(other)
        return Msg('trajectory_ok', {id = t.id, otherId = otherId, revision = t.revision})
    elseif action == 'trajectory_filter' then
        local kind = data.kind
        if not Module.KINDS[kind] then return Msg('trajectory_invalid', {reason = 'kind'}) end
        local value = data.value
        if value == nil then value = not (t.filter[kind] == true) end
        if type(value) ~= 'boolean' then return Msg('trajectory_invalid', {reason = 'value'}) end
        t.filter[kind] = value
        Bump(t)
        return Msg('trajectory_ok', {id = t.id, revision = t.revision})
    end
    return Msg('trajectory_invalid', {reason = 'action'})
end

local ATTACHED = false

function Module.Attach(Methods, H)
    if ATTACHED then return end
    ATTACHED = true
    local log = H and H.log or nil

    function Methods:TrajectoryState()
        if type(self.trajectoryState) ~= 'table' then
            self.trajectoryState = Module.AttachSession(Module.New(), self.army)
            local lost = self.trajectoryState.lost
            if type(lost) == 'table' and log then
                log(self, self.army, 'trajectory_lost reason=' .. tostring(lost.reason)
                    .. ' count=' .. tostring(lost.count or 0)
                    .. ' revision=' .. tostring(lost.revision or 0))
            end
        end
        return self.trajectoryState
    end

    function Methods:TrajectoryAction(army, action, data)
        local state = self:TrajectoryState()
        local message = Module.Action(state, action, data)
        -- v163: the player turning the tab back on is the confirmation section 8
        -- asks for; until then the loss stays on record.  v175: a lost model is
        -- empty and an empty model cannot be switched on, so the first new
        -- trajectory the player creates is the confirmation as well.
        if (action == 'trajectory_toggle' or action == 'trajectory_create')
            and type(state.lost) == 'table'
            and type(message) == 'table' and message.key == 'trajectory_ok' then
            Module.Confirm(state, self.army)
            if log then log(self, army, 'trajectory_restored reason=player_confirmed') end
        end
        Module.Sync(state, self.army)
        if log and type(message) == 'table' and message.key ~= 'trajectory_ok' then
            local reason = type(message.args) == 'table' and message.args.reason or nil
            log(self, army, 'trajectory_refused action=' .. tostring(action)
                .. ' key=' .. tostring(message.key) .. ' reason=' .. tostring(reason))
        end
        return message
    end

    -- v164: the terrain is read through the engine and handed to the snapshot only
    -- so the panel can say "water, Sea: off" before a squad is refused. No terrain
    -- function (a harness, another client) means no warning and no refusal change.
    -- v194: relative to the water surface when the engine offers one (the same
    -- rule as runtime.lua trajectoryTerrain); the terrain alone otherwise.
    function Methods:TrajectoryTerrain()
        if self.trajectoryTerrainEnv == nil then
            local terrain = rawget(_G, 'GetTerrainHeight')
            local surface = rawget(_G, 'GetSurfaceHeight')
            local kind = type(terrain)
            local surfaceKind = type(surface)
            if surfaceKind ~= 'function' and surfaceKind ~= 'cfunction' then surface = nil end
            if kind == 'function' or kind == 'cfunction' then
                self.trajectoryTerrainEnv = {Terrain = function(x, z)
                    local ok, height = pcall(terrain, x, z)
                    if not ok or type(height) ~= 'number' then return 0 end
                    if surface then
                        local got, level = pcall(surface, x, z)
                        if got and type(level) == 'number' and level > height then
                            return height - level
                        end
                    end
                    return height
                end}
            else
                self.trajectoryTerrainEnv = false
            end
        end
        return self.trajectoryTerrainEnv or nil
    end

    function Methods:TrajectorySnapshot()
        return Module.Snapshot(self:TrajectoryState(), self:TrajectoryTerrain())
    end

    -- The strict rule, exposed for the routing phase and its tests.
    function Methods:TrajectoryFits(trajectory, blueprint, env)
        return Module.Fits(trajectory, blueprint, env)
    end
end

-- Save/load (TRAJECTORY.md section 8): the trajectories and their counters have to
-- survive a load; if the state is lost, the tab says so (`trajectory_lost`) and
-- stays off until the player turns it on again -- it never guesses.
--
-- What can be checked from inside the mod is exactly one thing: whether the
-- scenario table already carries a marker from a session that had trajectories
-- while the model in front of us is empty. That combination is "the state was
-- lost", and the marker is written to `ScenarioInfo` after every action, because
-- the scenario table is what survives a load.
Module.SESSION_MARKER = 'PSGTrajectorySession'

local function scenario()
    local info = rawget(_G, 'ScenarioInfo')
    if type(info) == 'table' then return info end
    return nil
end

-- The marker is per army: two human armies load two runtimes, and one army's empty
-- model must not make the other army look lost.
local function markerSlot(army, create)
    local info = scenario()
    if not info then return nil end
    local root = rawget(info, Module.SESSION_MARKER)
    if type(root) ~= 'table' then
        if not create then return nil end
        root = {valid = true, byArmy = {}}
        info[Module.SESSION_MARKER] = root
    end
    local key = tostring(army or 0)
    local slot = type(root.byArmy) == 'table' and root.byArmy[key] or nil
    if type(slot) ~= 'table' then
        if not create then return nil end
        slot = {valid = true}
        root.byArmy = root.byArmy or {}
        root.byArmy[key] = slot
    end
    return slot
end

local function mark(state, army)
    local slot = markerSlot(army, true)
    if not slot then return end
    slot.valid = true
    slot.owner = state
    slot.count = size(state.order)
    slot.revision = state.revision
    slot.nextId = state.nextId
end

-- Called when the state is created: either the first session for this army (no
-- marker yet) or a load that lost the model while the scenario remembered
-- trajectories. The second case is `trajectory_lost`: the tab switches itself off
-- and waits for the player, it never guesses what the trajectories were.
function Module.AttachSession(state, army)
    if type(state) ~= 'table' then return state end
    local slot = markerSlot(army, false)
    if type(slot) == 'table' then
        if (slot.count or 0) > 0 and (slot.revision or 0) > 0 and size(state.order) == 0 then
            state.enabled = false
            state.lost = {reason = 'save_load', count = slot.count,
                revision = slot.revision}
        elseif slot.owner ~= nil and slot.owner ~= state and size(state.order) > 0 then
            -- A second module instance in one scenario: neither may trust the other.
            state.lost = {reason = 'second_instance', count = slot.count or 0,
                revision = slot.revision or 0}
        end
    end
    -- A lost state must not overwrite the evidence it was just derived from.
    if type(state.lost) ~= 'table' then mark(state, army) end
    return state
end

-- Called after every action: the marker follows the state, so the next load can
-- tell "empty" from "lost". A lost state is not written over the evidence until the
-- player confirms.
function Module.Sync(state, army)
    if type(state) ~= 'table' or type(state.lost) == 'table' then return end
    mark(state, army)
end

-- The player turned the tab on again: the loss is acknowledged and the marker
-- starts following the new state.
function Module.Confirm(state, army)
    if type(state) ~= 'table' or type(state.lost) ~= 'table' then return false end
    state.lost = nil
    mark(state, army)
    return true
end

-- v165: the target died (or vanished, or changed hands). The engine drops such an
-- order itself, and the point must go with it -- the owner's rule: "отслеживание
-- живучести, снятие при гибели". Called from the sim, so it has to answer with the
-- same message shape every other action does.
function Module.ReleasePin(state, trajectoryId, index, reason)
    local t = type(state) == 'table' and Find(state, trajectoryId) or nil
    if not t then return Msg('trajectory_invalid', {reason = 'id'}) end
    if not wholeNumber(index) or index < 1 or index > size(t.points) then
        return Msg('trajectory_invalid', {reason = 'index'})
    end
    local point = t.points[index]
    local target = CopyTarget(point[4])
    if not target then return Msg('trajectory_invalid', {reason = 'pin'}) end
    point[4] = nil
    Bump(t)
    return Msg('trajectory_pin_released', {id = t.id, index = index,
        target = target.id, reason = reason or 'dead', revision = t.revision})
end

function Module.GetTrajectory()
    return Module
end

-- FAF import() returns the module environment, not the table returned by this
-- file.  Keep the Module method above for direct harness loaders and expose the
-- accessor in that environment for runtime.lua.
function GetTrajectory() return Module end

return Module
