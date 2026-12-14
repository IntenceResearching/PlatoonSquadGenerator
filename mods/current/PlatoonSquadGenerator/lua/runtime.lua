-- Experimental gameplay implementation. Single-human sandbox only.
-- No world scans, ArmyPool, AI changes or control-group bindings.
local Runtime = {}
local function Msg(key,args) return {key=key,args=args or {}} end
local Methods = {}
Methods.__index = Methods
local function size(t) return table.getn(t) end
local function own(u, army) return u and not u.Dead and u:GetArmy() == army end
local function factory(u) return EntityCategoryContains(categories.FACTORY, u) end
local function mobile(u) return EntityCategoryContains(categories.MOBILE, u) and not factory(u) end
local function position(u)
    local p = u:GetPosition()
    return {p[1], p[2], p[3]}
end
local function distance(a, b) return (a[1]-b[1])^2 + (a[3]-b[3])^2 end
local function queue(u)
    local q = u:GetCommandQueue()
    if type(q) ~= 'table' then error('queue_unavailable') end
    return q
end
-- Block-window hold (user-approved, existing engine only): freeze the unit
-- on rally approach so the inherited Patrol tail cannot start, release
-- immediately on any manual intervention. Manual orders during the block
-- are delayed by at most one service tick until the diff releases the unit.
local function captureBaseline(u)
    local q = queue(u)
    local out = {}
    for i = 1, size(q) do
        local c = q[i]
        if type(c) ~= 'table' then return nil end
        table.insert(out, {commandType=c.commandType, x=c.x, y=c.y, z=c.z,
            blueprintId=c.blueprintId, targetId=c.targetId})
    end
    return out
end
-- A unit counts as "in position" only within this many metres of its slot.
-- distance() returns SQUARED distance, so the value is squared below.
--
-- TRACKING CONTRACT (do not change one of these two numbers alone):
--   a unit latches as arrived when it is within SLOT_TOLERANCE_M of its slot,
--   so two neighbouring slots only stay distinguishable while the spacing
--   between them is greater than 2 * SLOT_TOLERANCE_M. At 11 m spacing (the
--   v25-v31 value) the margin over 2 * 5 = 10 m was a single metre, while a
--   real vehicle is 1-2 m long: the squad read as a wide ring around a point
--   the player never picked. Both numbers are therefore lowered together below,
--   keeping SLOT_SPACING_M / SLOT_TOLERANCE_M >= 2.5.
local SLOT_TOLERANCE_M = 3
local SLOT_TOLERANCE = SLOT_TOLERANCE_M * SLOT_TOLERANCE_M
-- Distance between neighbouring slots on the same ring, equally the gap between
-- rings. Rings hold 6 * ring slots, so on the first ring each neighbour is
-- 2 * 8 * sin(pi/6) = 8 m away - the whole point of the pairing above is that
-- this stays well above 2 * SLOT_TOLERANCE_M = 6 m, so no two units can both
-- latch as "in position" on a slot they do not own.
-- A six-unit squad is one unit on the rally plus five on the first ring, i.e.
-- 16 m across instead of 22 m; sixteen units spans 32 m instead of 49 m.
-- The engine's own GrowthFormation grid is 5.5 m for a T1/T2 tank but it
-- positions the whole squad with one IssueFormMove and never tests arrival per
-- unit; the mod does, which is why it cannot go quite that tight.
local SLOT_SPACING_M = 8

local SLOT_GRID_COLS = 5
-- Width is fixed so that a slot's coordinate never depends on the squad size;
-- that is what makes a placed unit stay where it was told to go. The cost is
-- that a very large squad becomes a long column (80 units span 32 x 120 m)
-- instead of a square. Five columns keeps the common 12-24 unit squads close to
-- square and is the compromise chosen here.

-- Offset from the centre of a row/column block, in cells: 0,+1,-1,+2,-2,...
-- Written without a lookup table so it stays Lua 5.0 friendly.
local function centreOffset(index)
    local k = math.floor((index + 1) / 2)
    if math.mod(index, 2) == 1 then return k end
    return -k
end

-- Re-issue cadence for a unit that stopped short of its slot. Without a cooldown
-- the three allowed retries burned in three consecutive ticks and the unit was
-- accepted while still driving.
-- Upper bound on the number of slots LogGeometry will scan pairwise. 256 units
-- is already far beyond any squad the factory produces; the bound exists so an
-- abnormal buffer cannot stall a tick, and when it is hit the log says
-- gap=skipped rather than printing a number that is not the real minimum.
local LOG_GEOMETRY_MAX_UNITS = 256

local REISSUE_COOLDOWN_TICKS = 40
local MAX_REISSUES = 6
-- How long an unmatched build start may take to show up after its native
-- handle completes before the result is treated as genuinely unknown.
local UNMATCHED_GRACE_TICKS = 600
-- Upper bound on waiting for IsCommandDone. Generous: a real batch of builds can
-- take minutes, so this only catches a handle the engine never completes.
local NATIVE_HANDLE_TIMEOUT_TICKS = 30000
-- How long an issued build request may hold a deficit closed without any
-- observed build start. Generous: a queued build behind others can legitimately
-- take minutes, so this only catches requests the factory never picked up.
local ISSUE_EXPIRY_TICKS = 18000
local function queueClean(baseline, u)
    if type(baseline) ~= 'table' then return false end
    local q = queue(u)
    if size(q) > size(baseline) then return false end
    local offset = size(baseline) - size(q)
    for i = 1, size(q) do
        local c, b = q[i], baseline[offset + i]
        if type(c) ~= 'table' or type(b) ~= 'table' then return false end
        if c.commandType ~= b.commandType then return false end
        if type(c.x) ~= 'number' or type(b.x) ~= 'number'
            or math.abs(c.x - b.x) >= 0.5 then return false end
        if type(c.z) ~= 'number' or type(b.z) ~= 'number'
            or math.abs(c.z - b.z) >= 0.5 then return false end
        if c.blueprintId ~= b.blueprintId then return false end
        if c.targetId ~= b.targetId then return false end
    end
    return true
end
-- Two command-queue entries address the same place/entity.
local function isPatrolHead(head)
    return head == 16 or head == 18
end
local function sameCommand(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then return false end
    if a.commandType ~= b.commandType then return false end
    if type(a.x) ~= 'number' or type(b.x) ~= 'number'
        or math.abs(a.x - b.x) >= 0.5 then return false end
    if type(a.z) ~= 'number' or type(b.z) ~= 'number'
        or math.abs(a.z - b.z) >= 0.5 then return false end
    if a.blueprintId ~= b.blueprintId then return false end
    if a.targetId ~= b.targetId then return false end
    return true
end

-- True only when the live queue can be explained by a PLAYER order rather than
-- by the engine advancing through the inherited route.
--
-- Engine progression may consume the head (queue stays a baseline suffix) or,
-- for a looping Patrol, rotate it. Both leave only commands that were present
-- in the baseline. A player order introduces at least one command the baseline
-- never had (a Stop, a Move elsewhere, an Attack, a shift-queued extra), so the
-- test is: every live command must match a distinct baseline command.
-- An empty queue is the engine finishing the route, not a player order.
-- The squad drives units itself, so "our" command is the single move to the
-- unit's own rally slot. Anything else in the queue - or an empty queue - means
-- the unit either finished (which is fine, the slot is where it stops) or the
-- player intervened.
local function queueIsOurMove(q, slotPos)
    if size(q) == 0 then return true end
    if size(q) ~= 1 then return false end
    local c = q[1]
    if type(c) ~= 'table' then return false end
    if c.commandType ~= 2 and c.commandType ~= 4 then return false end
    if not slotPos or type(c.x) ~= 'number' or type(c.z) ~= 'number' then return false end
    return math.abs(c.x - slotPos[1]) < 0.5 and math.abs(c.z - slotPos[3]) < 0.5
end
local function playerOverride(baseline, u)
    if type(baseline) ~= 'table' then return false end
    local q = queue(u)
    if size(q) == 0 then return false end
    local used = {}
    for i = 1, size(q) do
        local c = q[i]
        local matched = false
        for j = 1, size(baseline) do
            if not used[j] and sameCommand(c, baseline[j]) then
                used[j] = true
                matched = true
                break
            end
        end
        if not matched then
            -- An unmatched Patrol is still a route command: the unit is simply
            -- circling a route the mod does not own (e.g. the player edited the
            -- factory patrol after this unit left). No player order, so do not
            -- release; let the arrival latch or the timeout decide.
            if not isPatrolHead(c.commandType) then return true end
        end
    end
    return false
end
-- Head of the live queue, or nil when the queue is empty/consumed.
-- Inheritance order is [move-off Move, rally Move?, Patrol tail...]; the tail
-- head means the approach is over and only the patrol remains.
local function queueHead(u)
    local q = queue(u)
    if size(q) == 0 then return nil end
    local c = q[1]
    if type(c) ~= 'table' then return false end
    return c.commandType
end
local function setBlocked(u, blocked)
    if not u or not u.SetBlockCommandQueue then return false end
    local ok = pcall(function() u:SetBlockCommandQueue(blocked) end)
    return ok
end
local function candidate(q)
    if type(q) ~= 'table' or size(q) == 0 or size(q) > 128 then return nil end
    local entries = 0
    for k in pairs(q) do
        if type(k) ~= 'number' or k < 1 or k > size(q) or math.floor(k) ~= k then return nil end
        entries = entries + 1
    end
    if entries ~= size(q) then return nil end
    local result, byType = {}, {}
    for _, c in ipairs(q) do
        if type(c) ~= 'table' or c.commandType ~= 7 or type(c.blueprintId) ~= 'string'
            or string.len(c.blueprintId) == 0 or string.len(c.blueprintId) > 64 then return nil end
        local entry = byType[c.blueprintId]
        if not entry then
            entry = {blueprint=c.blueprintId, count=0}
            byType[c.blueprintId] = entry
            table.insert(result, entry)
        end
        entry.count = entry.count + 1
    end
    if size(result)>12 then return nil end
    return result
end
local function checkedPoint(point)
    if type(point)~='table' or type(point[1])~='number' or type(point[3])~='number'
        or point[1]~=point[1] or point[3]~=point[3] then return nil end
    local bounds=ScenarioInfo and ScenarioInfo.size or {8192,8192}
    if point[1]<0 or point[3]<0 or point[1]>bounds[1] or point[3]>bounds[2] then return nil end
    return {point[1],math.max(GetTerrainHeight(point[1],point[3]),GetSurfaceHeight(point[1],point[3])),point[3]}
end
function Runtime.New()
    return setmetatable({groups={}, bindings={}, current={}, nextId=0, productionLocks={},
        seen=setmetatable({}, {__mode='k'})}, Methods)
end
function Methods:Trace(g,event,u)
    g.trace=(g.trace or 0)+1
    if g.trace>2000 then return end
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=' .. event
        .. ' unit=' .. tostring(u and u:GetEntityId() or 'none'))
end
function Methods:Fail(g, reason)
    if g.production then g.production.blocked='group_fault' end
    g.fault = reason
    g.paused = true
    WARN('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' fault=' .. tostring(reason))
end
function Methods:GuardValid(rec)
    local g, f = rec.group, rec.object
    if rec.retired or not g.enabled or not own(g.root, g.army) or not own(f, g.army) then return false end
    if g.root:GetGuardedUnit() ~= nil then return false end
    return rawequal(f, g.root) or rawequal(f:GetGuardedUnit(), g.root)
end
function Methods:Install(g, f, automatic)
    local prior = self.bindings[f]
    if prior and prior.group.enabled and not prior.retired then return false, 'factory_already_registered' end
    if not self:GuardValid({group=g,object=f}) then return false, 'direct_guard_required' end
    -- Rebind an existing watch instead of stacking native callbacks on rejoin.
    local rec=prior or {object=f}
    rec.group=g; rec.retired=false; rec.automatic=automatic==true
    rec.pending=nil; rec.collectPending=nil
    g.catalogue=nil
    self.bindings[f] = rec
    table.insert(g.factories, rec)
    if rec.watched then return true end
    rec.watched=true
    local function safe(fn)
        return function(a, b)
            local g=rec.group
            if rec.retired or not g.enabled or g.fault or self.bindings[f] ~= rec then return end
            local ok, err = pcall(function()
                if rec.automatic and not self:GuardValid(rec) then self:RetireHelper(g,rec); return end
                fn(a,b)
            end)
            if not ok then self:Fail(g, tostring(err)) end
        end
    end
    f:AddOnStartBuildCallback(safe(function(source, u)
        local g=rec.group
        if not rawequal(source, f) or not self:GuardValid(rec) then error('factory_changed') end
        if not own(u, g.army) then error('build_owner_unknown') end
        if rawequal(rec.pending,u) then return end
        rec.pending = u; rec.collectPending=true
        local p=g.production
        if p then
            local bp=u:GetBlueprint().BlueprintId
            if (p.issued[bp] or 0)>0 then
                p.issued[bp]=p.issued[bp]-1; p.active[u]=bp
                if p.retired then rec.collectPending=false end
            elseif p.enabled then p.blocked='unattributed_build' end
        end
        self:Trace(g,'start',u)
    end))
    f:AddOnUnitBuiltCallback(safe(function(source, u)
        local g=rec.group
        if not rawequal(source, f) or not self:GuardValid(rec) then error('factory_changed') end
        -- An in-progress build at enrollment was never observed: do not claim it.
        if not rec.pending then g.skipped = g.skipped + 1; return end
        if not rawequal(rec.pending, u) then error('build_pair_mismatch') end
        rec.pending = nil
        local collect=rec.collectPending~=false; rec.collectPending=nil
        local p=g.production
        if p and p.active[u] then
            p.active[u]=nil
            if not own(u,g.army) or u:GetFractionComplete()~=1 then p.blocked='build_cancelled' end
        end
        if not collect then g.skipped=g.skipped+1; return end
        if self.seen[u] then error('duplicate_built_object') end
        self.seen[u] = true
        if not own(u, g.army) or u:GetFractionComplete() ~= 1 or not mobile(u) then return end
        local bp = u:GetBlueprint().BlueprintId
        if not self:Wanted(g,bp) then return end
        if size(g.units) >= 512 then error('buffer_budget_512') end
        -- A slot is assigned ONCE, here, so the unit keeps the same destination
        -- for its whole stay in the buffer. Two earlier bugs shaped this:
        --   * re-deriving the index every tick made a unit taken over while the
        --     buffer was small land on index 1 - the rally itself - which put a
        --     whole squad on one coordinate (game_28266722);
        --   * a plain monotonic counter never gave indices back, so both the
        --     radius AND the "occupied places" grew for the whole match: by the
        --     eighth batch the ring was ~160 m wide (game_28266928).
        -- So: take the smallest index that is actually free RIGHT NOW. A slot
        -- is released the moment its unit leaves the buffer (dispatched, lost,
        -- released), and the next batch starts from slot 1 again.
        table.insert(g.units, {object=u, blueprint=bp, producer=f,
            phase='exit', tick=GetGameTick(), slot=self:FreeSlot(g)})
        self:Trace(g,'collected_waiting_exit',u)
    end), categories.ALLUNITS)
    local invalidate = safe(function(source)
        if not rawequal(source, f) then error('factory_identity_unknown') end
        if rec.automatic then self:RetireHelper(rec.group,rec); return end
        error('factory_lifecycle_changed')
    end)
    f:AddUnitCallback(safe(function()
        local g=rec.group
        if g.production and g.production.enabled then g.production.blocked='build_cancelled' end
    end), 'OnFailedToBuild')
    f:AddUnitCallback(invalidate, 'OnKilled')
    f:AddUnitCallback(invalidate, 'OnGiven')
    f:AddUnitCallback(invalidate, 'OnCaptured')
    return true
end
-- Auto-discovery is rooted ONLY at an explicitly registered factory.
-- No global unit scan or Guard orders; engineers are never enrolled.
function Methods:RetireHelper(g,rec)
    if rec.retired or rawequal(rec.object,g.root) then return end
    rec.retired=true; rec.pending=nil; rec.collectPending=false
    local kept={}
    for _,e in ipairs(g.units) do
        if rawequal(e.producer,rec.object) then g.released=g.released+1
        else table.insert(kept,e) end
    end
    g.units=kept
    for i=size(g.factories),1,-1 do if g.factories[i]==rec then table.remove(g.factories,i) end end
    g.catalogue=nil; g.revision=(g.revision or 0)+1
    if g.production and g.production.enabled then g.production.blocked='guard_changed' end
    if rec.object.Dead then self.bindings[rec.object]=nil end
end
function Methods:DiscoverHelpers(g)
    if not g.enabled or g.fault or not own(g.root,g.army) then return end
    if not g.root.GetGuards then g.discoveryStatus='unavailable'; return end
    if not g.guardSnapshot then
        local list=g.root:GetGuards()
        if type(list)~='table' then
            g.discoveryStatus='unavailable'
            if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
            return
        end
        g.guardSnapshot=list; g.guardCursor=1; g.guardConflict=false
    end
    -- One global discovery slot processes at most 16 entries per service tick.
    local count=0
    while count<16 and g.guardCursor<=size(g.guardSnapshot) do
        local f=g.guardSnapshot[g.guardCursor]; g.guardCursor=g.guardCursor+1; count=count+1
        if own(f,g.army) and factory(f) and not rawequal(f,g.root) and rawequal(f:GetGuardedUnit(),g.root) then
            local prior=self.bindings[f]
            if not prior or prior.retired or not prior.group.enabled then
                local ok=self:Install(g,f,true)
                if ok then
                    g.revision=(g.revision or 0)+1
                    if g.production and g.production.enabled then g.production.blocked='guard_changed' end
                else g.guardConflict=true end
            elseif prior.group~=g then g.guardConflict=true end
        end
    end
    if g.guardCursor>size(g.guardSnapshot) then
        g.guardSnapshot=nil; g.guardCursor=nil
        g.discoveryStatus=g.guardConflict and 'conflict' or 'ready'
    else g.discoveryStatus='scanning' end
end
-- Plans are arbitrary exact blueprint/count compositions, never role tags.
function Methods:Copy(value)
    if type(value)~='table' then return value end
    local out={}; for k,v in pairs(value) do out[k]=self:Copy(v) end; return out
end
function Methods:Wanted(g,bp)
    if g.completed then return false end
    for _,plans in ipairs({g.plans,g.pendingPlans or {}}) do
        for _,plan in ipairs(plans) do for _,item in ipairs(plan.items) do
            if item.blueprint==bp then return true end
        end end
    end
    return false
end
-- Native route recovery from an inherited queue. The engine copies the
-- factory rally queue onto every built unit, so the patrol tail of any tracked
-- unit is the authoritative native route. This needs no UI round-trip and no
-- editor route: the player sets rally/Patrol with stock commands only.
local function routeFromQueue(q, rally)
    -- The inherited queue is [move-off, rally approach, patrol tail...]. Only
    -- the patrol tail is the player's route; the approach is stock departure
    -- and must never be re-issued as a dispatch route.
    local start=nil
    for i=1,size(q) do
        local c=q[i]
        if type(c)=='table' and (c.commandType==16 or c.commandType==18) then start=i; break end
    end
    if not start then return {} end
    local route={}
    for i=start,size(q) do
        local c=q[i]
        if type(c)=='table' and type(c.x)=='number' and type(c.z)=='number' then
            local kind=c.commandType
            if kind==16 or kind==18 then
                table.insert(route,{action='patrol',position={c.x,0,c.z}})
            elseif kind==2 or kind==4 then
                table.insert(route,{action='move',position={c.x,0,c.z}})
            end
        end
    end
    -- The engine seats the rally point itself as the first patrol entry
    -- (observed in game_28266174: [Move rally, Patrol rally, Patrol A, ...]).
    -- Re-issuing it would only make the squad orbit the assembly point.
    local first=route[1]
    if first and rally and size(route)>1
        and math.abs(first.position[1]-rally[1])<0.5
        and math.abs(first.position[3]-rally[3])<0.5 then
        table.remove(route,1)
    end
    return route
end
function Methods:Route(g)
    local plan=g.plans[g.planIndex]
    local route = plan and plan.route or g.route
    if route and size(route)>0 then return route end
    -- Fall back to the native factory route, read from an inherited queue of a
    -- tracked unit (preferred: always fresh) or from the last UI observation.
    for _,e in ipairs(g.units) do
        if self:OwnedQueue(e.baseline) then
            local native=routeFromQueue(e.baseline, g.rally)
            if size(native)>0 then return native end
        end
    end
    local obs=g.nativeObservation
    if obs and obs.status=='ok' and size(obs.route)>0 then
        return obs.route
    end
    return route
end
-- An inherited baseline is "ours" when every entry is a route command.
function Methods:OwnedQueue(baseline)
    if type(baseline)~='table' or size(baseline)==0 then return false end
    for i=1,size(baseline) do
        local c=baseline[i]
        if type(c)~='table' then return false end
        local kind=c.commandType
        if kind~=2 and kind~=4 and kind~=16 and kind~=18 then return false end
    end
    return true
end
function Methods:Activate(g)
    local plan=g.plans[g.planIndex]
    g.template=plan and plan.items or {}; g.required={}
    for _,item in ipairs(g.template) do g.required[item.blueprint]=item.count end
    if plan then g.formation=plan.formation or 'GrowthFormation' end
end
function Methods:Advance(g)
    if g.pendingPlans then
        g.plans=g.pendingPlans; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    else
        g.planRepeat=g.planRepeat+1
        if g.planRepeat>(g.plans[g.planIndex].repeats or 1) then
            g.planRepeat=1
            if g.planIndex<size(g.plans) then g.planIndex=g.planIndex+1
            elseif g.cycleList==false then
                g.completed=true; g.paused=true
                g.released=g.released+size(g.units); g.units={}
            else g.planIndex=1 end
        end
    end
    self:Activate(g)
    local kept={}
    for _,e in ipairs(g.units) do
        if self:Wanted(g,e.blueprint) then table.insert(kept,e)
        else g.released=g.released+1 end
    end
    g.units=kept
end
-- Kept as a no-op tombstone: the runtime no longer blocks command queues.
-- SetBlockCommandQueue cannot be used here because the engine issues the
-- factory move-off after the built callbacks, so any block freezes the unit
-- on the pad and starves the build slot (game_28266423).
function Methods:UnblockAll(g) end
function Methods:Buildable(g,bp)
    if type(bp)~='string' or string.len(bp)==0 or string.len(bp)>64 then return false end
    for _,rec in ipairs(g.factories) do
        -- Invalid/mod-removed definitions must not abort the whole Sync.
        local ok,result=pcall(function() return rec.object:CanBuild(bp) end)
        if ok and result then return true end
    end
    return false
end
function Methods:SavePlans(g,plans,immediate)
    if type(plans)~='table' or size(plans)<1 or size(plans)>16 then return Msg('invalid_plan') end
    local clean={}
    for _,plan in ipairs(plans) do
        if type(plan)~='table' or type(plan.items)~='table' or size(plan.items)<1 or size(plan.items)>32 then return Msg('invalid_plan') end
        local n=plan.repeats or 1
        if type(n)~='number' or n~=math.floor(n) or n<1 or n>99 then return Msg('invalid_plan') end
        local out={items={},repeats=n,formation=plan.formation or 'GrowthFormation'}
        if out.formation~='GrowthFormation' and out.formation~='AttackFormation' then return Msg('invalid_plan') end
        local seen={}; local total=0
        for _,item in ipairs(plan.items) do
            if type(item)~='table' or type(item.blueprint)~='string' or seen[item.blueprint]
                or type(item.count)~='number' or item.count~=math.floor(item.count) or item.count<1 or item.count>512
                or not self:Buildable(g,item.blueprint) then return Msg('invalid_plan') end
            seen[item.blueprint]=true; total=total+item.count
            table.insert(out.items,{blueprint=item.blueprint,count=item.count})
        end
        if total>512 then return Msg('invalid_plan') end
        if plan.route then
            if type(plan.route)~='table' or size(plan.route)>32 then return Msg('invalid_plan') end
            out.route={}; local patrol=false
            for _,step in ipairs(plan.route) do
                if type(step)~='table' or (step.action~='move' and step.action~='patrol') then return Msg('invalid_plan') end
                if patrol and step.action=='move' then return Msg('invalid_plan') end
                patrol=patrol or step.action=='patrol'
                local p=checkedPoint(step.position); if not p then return Msg('invalid_plan') end
                table.insert(out.route,{action=step.action,position=p})
            end
        end
        table.insert(clean,out)
    end
    -- Supplying the first route for the unchanged current composition must not
    -- deadlock behind a dispatch that has no route yet.
    local first=clean[1]; local same=size(first.items)==size(g.template)
    for _,item in ipairs(first.items) do if g.required[item.blueprint]~=item.count then same=false end end
    if same and size(self:Route(g))==0 then immediate=true end
    -- Keep an in-progress composition stable; new sequence starts after dispatch.
    if not immediate and not g.completed and size(g.units)>0 and size(g.template)>0 then g.pendingPlans=clean; g.revision=(g.revision or 0)+1; return Msg('plans_pending') end
    if g.production and g.production.enabled and (g.production.issuedCalls or 0)>0 then g.production.blocked='plan_changed' end
    g.plans=clean; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    if g.completed then g.paused=false end
    g.completed=false; g.revision=(g.revision or 0)+1; self:Activate(g)
    local kept={}
    for _,e in ipairs(g.units) do
        if self:Wanted(g,e.blueprint) then table.insert(kept,e)
        else g.released=g.released+1 end
    end
    g.units=kept
    return Msg('plans_saved')
end
function Methods:Catalogue(g)
    if g.catalogue then return self:Copy(g.catalogue) end
    local list,seen={},{}
    -- FAF can index __blueprints numerically as well as by aliases. The key
    -- is not a unit ID. Prefer the definition's canonical BlueprintId.
    for key,definition in pairs(__blueprints or {}) do
        if type(definition)=='table' and definition.CategoriesHash and definition.CategoriesHash.MOBILE then
            local bp=definition.BlueprintId
            if type(bp)~='string' and type(key)=='string' then bp=key end
            if type(bp)=='string' and not seen[bp] then
                seen[bp]=true
                if self:Buildable(g,bp) then table.insert(list,bp) end
            end
        end
    end
    table.sort(list); g.catalogue=list
    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' catalogue_units=' .. size(list))
    return self:Copy(list)
end
function Methods:Configure(army, f)
    if not own(f, army) or not factory(f) or f:GetGuardedUnit() then
        return Msg('m01')
    end
    local prior = self.bindings[f]
    if prior and prior.group.enabled then
        self.current[army] = prior.group
        return Msg('opened',{prior.group.id})
    end
    local template = candidate(queue(f))
    template=template or {}
    if self.nextId >= 256 then return Msg('m04') end
    self.nextId = self.nextId + 1
    local g = {id=self.nextId, army=army, root=f, enabled=true, paused=false,
        required={}, template=template, units={}, factories={}, route={},
        sent=0, released=0, skipped=0, formation='GrowthFormation',
        cycleList=true, completed=false, revision=1}
    g.plans={}
    if size(template)>0 then g.plans={{items=template,repeats=1,formation=g.formation}} end
    g.planIndex=1; g.planRepeat=1
    for _, e in ipairs(template) do g.required[e.blueprint] = e.count end
    local native=f:GetRallyPoint()
    if native then g.rally=checkedPoint(native); g.nativeRally=self:Copy(g.rally) end
    table.insert(self.groups, g)
    self.current[army] = g
    local ok, why = self:Install(g, f)
    if not ok then g.enabled=false; return why end
    return Msg('m05')
end
-- A rally move is the only command this layer owns before dispatch. A different
-- observed queue releases the candidate instead of clearing player orders.
local function rallyQueue(u, p)
    local q = queue(u)
    if size(q) == 0 then return true end
    if size(q) ~= 1 then return false end
    local c = q[1]
    return type(c.x) == 'number' and type(c.z) == 'number'
        and math.abs(c.x-p[1]) < 0.5 and math.abs(c.z-p[3]) < 0.5
        and (c.commandType == 2 or c.commandType == 4)
end
function Methods:Radius(g)
    -- Report the radius the squad actually forms at, so the player-facing
    -- "Assembly radius" line cannot drift from the slots the units are driven
    -- to. The old formula (10 + sqrt(n) * 3, clamped to 24..48) was written for
    -- the size-dependent spacing that RallySlot no longer uses: it promised up
    -- to 48 m while the formation was 16-32 m across.
    local n = self:GridCapacity(g)
    -- No special case for n == 1: with the grid filling from the centre, slot 1
    -- IS the rally, so the loop below correctly reports 0. Returning early used
    -- to be needed when slot 1 sat at the edge of the row; now it would be the
    -- bug, because it would hide a non-zero radius if the layout ever changed.
    if n < 1 then return 0 end
    -- Furthest slot from the rally, taken from the slot geometry itself rather
    -- than from an assumed grid shape. A reviewed bug showed why: the reported
    -- extent used to be derived from a capacity-based shape that did not match
    -- where units were actually sent, so the line described a grid that might
    -- not exist. RallySlot is called without a rally point here (offsets are
    -- what matter), so this works before a rally has been placed.
    local cols = SLOT_GRID_COLS
    local worst = 0
    for i = 1, n do
        local idx = i - 1
        local row = math.floor(idx / cols)
        local col = math.mod(idx, cols)
        local x = centreOffset(col) * SLOT_SPACING_M
        local z = centreOffset(row) * SLOT_SPACING_M
        local d = math.sqrt(x * x + z * z)
        if d > worst then worst = d end
    end
    return worst
end
-- Rally assembly slots. Units are driven to the rally point by the mod itself,
-- so they must NOT all receive the same coordinate: the engine then stacks them
-- on one spot and the formation is lost. Each candidate gets its own offset on a
-- deterministic spiral around the rally point, ordered by entity id so a unit
-- keeps a stable slot for as long as it stays in the buffer.
-- Smallest slot index not held by any unit currently in the buffer.
--
-- Slots are addresses on rings around the rally, so their numeric value IS the
-- distance: index 1 is the rally point, and every extra index pushes the unit
-- further out. Reusing freed indices is therefore not cosmetic - it is what
-- keeps the assembly area (and the list of taken places) bounded instead of
-- growing for the whole match.
function Methods:FreeSlot(g, skip)
    local taken = {}
    for _, e in ipairs(g.units) do
        if type(e.slot) == 'number' and e ~= skip then taken[e.slot] = true end
    end
    local index = 1
    while taken[index] do index = index + 1 end
    return index
end
-- Square grid around the rally point, filled row by row from the top-left.
--
-- Rings were tried first and rejected on measurement: the tier sizes 6/12/18
-- mean the 20th unit needs a third tier at twice the radius, so a 20-unit squad
-- spanned 48 m while a 12-unit one spanned 32 m - the formation jumped a whole
-- step at 20 for no reason the player could see. A grid has no tiers: 20 units
-- fill 5x4 and cover 32x24 m, which is 1.5x more compact and grows smoothly.
--
-- The grid is centred on the rally, so its middle sits on the rally point.
--
-- TRACKING CONTRACT (unchanged): a unit latches as arrived within
-- SLOT_TOLERANCE_M of its own slot, so neighbours must stay more than
-- 2 * SLOT_TOLERANCE_M apart. Grid neighbours are exactly SLOT_SPACING_M
-- apart horizontally and vertically, and diagonal neighbours are
-- SLOT_SPACING_M * sqrt(2) apart - both above 2 * 3 = 6 m.
-- Grid geometry for a slot index.
--
-- CRITICAL PROPERTY: the coordinate of slot index i must depend on i and on
-- SLOT_GRID_COLS ONLY - never on how many slots the grid currently holds, and
-- never on the squad size, the template, or the buffer length.
--
-- v33 got this wrong and a review caught it. The grid was rebuilt around a
-- centre for whatever capacity happened to be current, so a slot assigned
-- early (capacity 2: slot 1 at the left of a 2x1 grid) and a slot assigned
-- later (capacity 3: slot 3 at the left of a 2x2 grid) landed 4 m apart while
-- each arrival tolerance is 3 m - overlapping arrival zones, which breaks the
-- tracking contract outright.
--
-- Filling row-major over a fixed column count and growing the grid outwards
-- from the middle row makes every index's coordinate permanent:
--   index 1..COLS  -> row 0 (centre), columns left to right
--   the next COLS  -> row +1, the next -> row -1, then +2, -2, ...
-- so earlier slots never move when the squad grows, and consecutive indices
-- stay exactly one cell apart. Minimum neighbour distance is therefore always
-- SLOT_SPACING_M, whatever the final size.
function Methods:GridColumns()
    return SLOT_GRID_COLS
end
-- Number of cells the current squad needs, for reporting only. This must never
-- feed back into slot coordinates.
function Methods:GridCapacity(g)
    local n = 0
    for _, entry in ipairs(g.template) do n = n + (entry.count or 0) end
    if size(g.units) > n then n = size(g.units) end
    for _, e in ipairs(g.units) do
        if type(e.slot) == 'number' and e.slot > n then n = e.slot end
    end
    if n < 1 then n = 1 end
    return n
end
function Methods:RallySlot(g, u, index)
    -- Both axes grow OUTWARDS FROM THE CENTRE: 0, +1, -1, +2, -2, ...
    --
    -- Row-major left-to-right filling was tried first and a review caught the
    -- consequence: slot 1 landed 16 m to the left of the rally (the left edge of
    -- a five-wide row), so a one-unit squad, or the first units of any squad,
    -- visibly stood off to one side of the point the player had placed. Growing
    -- from the centre puts slot 1 exactly ON the rally, which also makes the
    -- radius for a single unit 0 rather than a false 16 m.
    --
    -- The coordinate still depends on the index alone, so nothing moves when the
    -- squad grows, and every neighbour stays exactly SLOT_SPACING_M away.
    local cols = SLOT_GRID_COLS
    local i = index - 1
    if i < 0 then i = 0 end
    local row = math.floor(i / cols)
    local pos = math.mod(i, cols)
    local spacing = SLOT_SPACING_M
    local x = centreOffset(pos) * spacing
    local z = centreOffset(row) * spacing
    return {g.rally[1] + x, g.rally[2], g.rally[3] + z}
end
-- Report the formation as it actually is, not as a formula says it should be.
--
-- A review of v33 pointed out two separate problems with the old line:
--   1. cells/extent were derived from the CURRENT capacity, so after the buffer
--      grew the line described a grid that some units were not standing in;
--   2. the line sat behind the paused/no-rally/no-route early return, so it was
--      missing exactly when a stuck squad needed diagnosing.
-- Every number below is measured from the slotPos values actually issued to the
-- units in the buffer, so it cannot disagree with them.
function Methods:LogGeometry(g)
    if g.lastGeometry and GetGameTick() - g.lastGeometry < 100 then return end
    g.lastGeometry = GetGameTick()
    local n = 0
    local minX, maxX, minZ, maxZ = nil, nil, nil, nil
    local worst = 0
    for _, e in ipairs(g.units) do
        local p = e.slotPos
        if type(p) == 'table' and type(p[1]) == 'number' and type(p[3]) == 'number' then
            n = n + 1
            if not minX or p[1] < minX then minX = p[1] end
            if not maxX or p[1] > maxX then maxX = p[1] end
            if not minZ or p[3] < minZ then minZ = p[3] end
            if not maxZ or p[3] > maxZ then maxZ = p[3] end
            if g.rally then
                local dx, dz = p[1] - g.rally[1], p[3] - g.rally[3]
                local d = math.sqrt(dx * dx + dz * dz)
                if d > worst then worst = d end
            end
        end
    end
    -- Closest gap between two issued slots: the number the tracking contract is
    -- actually about.
    --
    -- This is an EXACT pairwise minimum, not an approximation. A bucketed
    -- neighbour scan was tried first because a review measured 130 816
    -- comparisons for a 512-unit buffer, but the same review then found the
    -- hole in it: a sparse buffer (two slots 16 m apart, the rest dispatched)
    -- has no neighbouring pair, so the scan reported gap=-1 while the real
    -- minimum was 16. A diagnostic that silently reports "unknown" is worse than
    -- a slow one, and claiming it was exact was overreach.
    --
    -- Measured on the mock: 18 ms for 512 units, 0.1 ms for 20. LogGeometry is
    -- rate-limited to one sample per 100 ticks per group, so the realistic cost
    -- is negligible; see LOG_GEOMETRY_MAX_UNITS for the bound that keeps a
    -- pathological buffer from stalling a tick.
    local gap = -1
    local gapExact = true
    local total = 0
    for _, e in ipairs(g.units) do
        local p = e.slotPos
        if type(p) == 'table' and type(p[1]) == 'number' and type(p[3]) == 'number' then
            total = total + 1
        end
    end
    if total > LOG_GEOMETRY_MAX_UNITS then
        -- Report the search as skipped instead of an approximate number that
        -- looks exact. The contract flag stays clear because nothing was found.
        gapExact = false
    else
        for i = 1, size(g.units) do
            local a = g.units[i].slotPos
            if type(a) == 'table' and type(a[1]) == 'number' then
                for j = i + 1, size(g.units) do
                    local b = g.units[j].slotPos
                    if type(b) == 'table' and type(b[1]) == 'number' then
                        local dx, dz = a[1] - b[1], a[3] - b[3]
                        local d = math.sqrt(dx * dx + dz * dz)
                        if gap < 0 or d < gap then gap = d end
                    end
                end
            end
        end
    end
    local extentW, extentH = 0, 0
    if n > 1 then extentW = maxX - minX; extentH = maxZ - minZ end
    -- "target=" is not decoration. Every number here describes the coordinates
    -- units were SENT to, not where they physically stand: gap=8 proves the
    -- intended places are one cell apart, it does not prove the squad is not
    -- bunched up in game. Stating that in the line stops the next reader from
    -- treating it as a measurement of the actual formation.
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id)
        .. ' formation target=slot slots=' .. tostring(n)
        .. ' layout=grid cols=' .. tostring(SLOT_GRID_COLS)
        .. ' extent=' .. tostring(extentW) .. 'x' .. tostring(extentH)
        .. ' radius=' .. tostring(worst)
        .. ' gap=' .. (gapExact and tostring(gap) or 'skipped')
        .. ' gap_exact=' .. tostring(gapExact)
        .. ' grip=' .. tostring(SLOT_SPACING_M)
        .. ' tol=' .. tostring(SLOT_TOLERANCE_M)
        .. (gap >= 0 and gap <= 2 * SLOT_TOLERANCE_M and ' CONTRACT_VIOLATION' or ''))
end
function Methods:TickGroup(g)
    if not g.enabled or g.fault then return end
    for i=size(g.factories),1,-1 do
        local rec=g.factories[i]
        if not self:GuardValid(rec) then
            if rec.automatic then self:RetireHelper(g,rec)
            else
                g.faultFactory=rec.object:GetEntityId(); g.faultRoot=rawequal(rec.object,g.root)
                self:Fail(g, 'factory_or_guard_changed'); return
            end
        end
    end
    local native=checkedPoint(g.root:GetRallyPoint())
    if native and (not g.nativeRally or distance(native,g.nativeRally)>1) then
        if g.nativeCandidate and distance(native,g.nativeCandidate)<=1 then g.nativeSamples=g.nativeSamples+1
        else g.nativeCandidate=native; g.nativeSamples=1 end
        -- Debounce engine roll-off/transient rally readings; never release the
        -- whole buffer for an invalid coordinate or every repeated poll.
        if g.nativeSamples>=3 then
            g.nativeRally=native; g.nativeCandidate=nil; g.nativeSamples=0
            if not g.rally or distance(native,g.rally)>1 then
                if size(g.units)>0 and g.production and g.production.enabled then g.production.blocked='rally_changed' end
                self:UnblockAll(g)
                g.released=g.released+size(g.units); g.units={}; g.rally=native
                self:Trace(g,'native_rally_adopted',g.root)
            end
        end
    else g.nativeCandidate=nil; g.nativeSamples=0 end

    -- HOW ASSEMBLY WORKS (v25 hybrid)
    --
    -- The factory rally and Patrol the player sets are METADATA for the mod: the
    -- rally marks where the squad gathers, the patrol tail marks where it goes.
    -- The mod does not wait for the engine to walk units through those points -
    -- that was pure guesswork ("when will they arrive?"). Instead it takes the
    -- units over as soon as they leave the pad and drives them to their own slot
    -- around the rally point.
    --
    -- Two hard rules come from earlier failures:
    --   1. Never freeze the queue (game_28266423: the block swallowed the
    --      engine's own IssueToUnitMoveOffFactory and units never left the pad).
    --   2. Never send every unit to the same coordinate (units stack, the
    --      formation is destroyed and the squad arrives as a blob).
    -- So each unit gets its own slot from RallySlot, and the slot is re-issued
    -- only when the unit has actually stopped and drifted away from it.

    -- Slots are assigned at collection time. A record that somehow lacks one
    -- (a group carried over from an earlier run) takes the smallest free index
    -- here, never a shared 1 and never an unbounded global counter.
    for _, e in ipairs(g.units) do
        if type(e.slot) ~= 'number' then e.slot = self:FreeSlot(g) end
    end

    local kept = {}
    for _, e in ipairs(g.units) do
        local u = e.object
        local keep = own(u, g.army) and u:GetFractionComplete() == 1
        if keep and g.rally then
            if e.baseline == nil then
                e.baseline = captureBaseline(u)
                if e.baseline then
                    self:Trace(g,'baseline_observed',u)
                end
            end
            local q = queue(u)
            local attached = u:IsUnitState('Attached') == true

            -- Phase 'exit': the engine is rolling the unit off the pad. Nothing
            -- to do but wait for the move-off to complete; touching the queue
            -- here is exactly what broke v23.
            if not e.departed then
                if not attached and GetGameTick() - e.tick >= 20
                    and distance(position(u), position(e.producer)) >= 36 then
                    e.departed = true
                elseif GetGameTick() - e.tick > 1800 then
                    -- The unit never rolled off the pad. Do not keep it forever:
                    -- releasing frees the budget for a fresh unit instead of
                    -- silently stalling the squad (game_28266423 lesson).
                    keep = false; g.released = g.released + 1
                    if g.production and g.production.enabled then g.production.blocked = 'candidate_stuck_exit' end
                    self:Trace(g,'exit_stuck_released',u)
                end
            end

            -- A real player order always wins and is checked BEFORE any
            -- assembly work: otherwise a Stop would be "repaired" by a slot
            -- re-issue and the player's command would be overwritten.
            -- Before takeover the unit still carries the engine's own route, so
            -- the baseline comparison decides; after takeover our single slot
            -- move is the only legitimate entry.
            local foreign = e.commanded and not queueIsOurMove(q, e.slotPos)
                or (not e.commanded and playerOverride(e.baseline, u))
            if foreign then
                keep = false; g.released = g.released + 1
                if g.production and g.production.enabled then g.production.blocked = 'candidate_released' end
                self:Trace(g,'external_queue_released',u)
            end

            if keep and e.departed then
                -- From now on the mod OWNS the movement. Everything the engine
                -- left in the queue (rally approach + patrol tail) is replaced
                -- by a single move to this unit's slot. The patrol is
                -- deliberately cancelled here: the squad must gather first and
                -- only then be sent along the route as one formation.
                if not e.commanded then
                    local slot = self:RallySlot(g, u, e.slot or 1)
                    if not e.slot then
                        -- Defensive: assignment above always sets a slot. If it
                        -- somehow did not, spread by entity id instead of
                        -- stacking every unit on the rally point.
                        local ok, id = pcall(function() return u:GetEntityId() end)
                        if ok and type(id) == 'number' and id == id then
                            slot = self:RallySlot(g, u, 2 + math.mod(math.floor(id), 11))
                        end
                    end
                    e.slotPos = slot
                    IssueClearCommands({u})
                    IssueFormMove({u}, slot, g.formation, 0)
                    e.commanded = true
                    e.takenOver = true
                    e.lastIssue = GetGameTick()
                    -- Re-read: the queue was sampled before we issued the move,
                    -- so without this the takeover would look like a foreign
                    -- order on the very same tick.
                    q = queue(u)
                    self:Trace(g,'squad_taken_over',u)

                else
                    -- Arrival is a POSITION test against this unit's own slot,
                    -- not a "did the engine happen to pass the rally" guess.
                    -- 100 = 10 m squared, generous enough for unit footprints.
                    -- The slot is unique per unit, so units cannot stack and the
                    -- formation survives the trip.
                    local here = e.slotPos and distance(position(u), e.slotPos) or 0
                    if not e.arrived and e.slotPos and here <= SLOT_TOLERANCE then
                        e.arrived = true
                        self:Trace(g,'squad_unit_in_position',u)
                    end
                    -- Stopped somewhere else (shoved by traffic, or the move ended
                    -- early): re-issue, but never more often than the cooldown.
                    -- Without the cooldown the retry budget burned in three ticks
                    -- and the unit was accepted while still metres off its slot.
                    local stopped = (size(q) == 0) or (type(q[1]) == 'table' and q[1].commandType == 1)
                    if not e.arrived and stopped and e.slotPos
                        and GetGameTick() - (e.lastIssue or 0) >= REISSUE_COOLDOWN_TICKS then
                        e.reissues = (e.reissues or 0) + 1
                        e.lastIssue = GetGameTick()
                        if e.reissues <= MAX_REISSUES then
                            IssueFormMove({u}, e.slotPos, g.formation, 0)
                            self:Trace(g,'squad_slot_reissued',u)
                        else
                            -- Accept after the full budget: a permanently stuck
                            -- unit must never deadlock the whole batch. Reported
                            -- separately so a real traffic problem stays visible.
                            e.arrived = true
                            self:Trace(g,'squad_slot_accepted',u)
                        end
                    end
                end
                if e.arrived then e.phase = 'rally' end
            end

        end
        if keep then table.insert(kept, e) end
    end
    g.units = kept
    -- Geometry is reported BEFORE the early returns below, so the line still
    -- appears when the squad is paused, has no rally or has no route yet. A
    -- review pointed out that the previous version only logged once everything
    -- else was already in place, which is exactly when nobody needs it.
    self:LogGeometry(g)
    local route=self:Route(g)
    if g.paused or not g.rally or size(route)==0 or size(g.template)==0 then return end
    local counts, chosen, selected = {}, {}, {}
    for _, e in ipairs(g.units) do
        -- The squad owns these units' movement, so the baseline suffix test no
        -- longer applies: what matters is that the unit reached its slot and has
        -- not been taken by the player (checked in the keep loop above).
        if e.phase == 'rally' and e.arrived
            and g.required[e.blueprint] and (counts[e.blueprint] or 0) < g.required[e.blueprint] then
            if not e.reportedReady then self:Trace(g,'ready_at_native_rally',e.object); e.reportedReady=true end
            counts[e.blueprint] = (counts[e.blueprint] or 0)+1
            table.insert(chosen,e.object); selected[e.object]=true
        end
    end
    if not g.lastReadiness or GetGameTick()-g.lastReadiness>=100 then
        g.lastReadiness=GetGameTick()
        local parts={}
        for _,t in ipairs(g.template) do table.insert(parts,t.blueprint .. ':' .. tostring(counts[t.blueprint] or 0) .. '/' .. tostring(t.count)) end
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' ready=' .. table.concat(parts,',')
            .. ' radius=' .. tostring(self:Radius(g)))
    end
    for bp, n in pairs(g.required) do if (counts[bp] or 0) < n then return end end
    -- No re-check needed: the keep loop above already released any unit whose
    -- queue was not ours. Skipping the check avoids reading the queue twice.

    -- Retire BEFORE native orders. On a partial error, never retry this batch.
    kept={}
    for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
    g.units=kept
    -- Chosen queues verified inherited-only (baseline suffix). Clear safe.
    IssueClearCommands(chosen)
    for _, step in ipairs(route) do
        if step.action == 'patrol' then IssueFormPatrol(chosen,step.position,g.formation,0)
        else IssueFormMove(chosen,step.position,g.formation,0) end
    end
    g.sent = g.sent+1
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' submitted_batch=' .. tostring(g.sent)
        .. ' units=' .. tostring(size(chosen)) .. ' template=' .. tostring(g.planIndex))
    self:Advance(g)
end
-- Production has one global work slot per service tick, regardless of groups.
-- Ledger reservations survive uncertain calls: no timer-based re-issuance.
function Methods:StartProduction(g,nativeRepeat,resolveLock)
    local old=g.production
    local lock=self.productionLocks[g.root]
    if lock then
        -- Locks outlive clear/disable/re-enrolment. An unknown issue cannot
        -- become a new deficit just because UI data was removed.
        local unresolved=lock.blocked~=nil
        for _,n in pairs(lock.issued) do if n>0 then unresolved=true end end
        for _ in pairs(lock.active) do unresolved=true end
        if lock.waiting then
            if not IsCommandDone or not IsCommandDone(lock.waiting) then unresolved=true end
        end
        if unresolved then
            -- The lock exists so an unknown native result is never re-ordered
            -- blindly. It must still be escapable by an explicit user decision,
            -- otherwise one aborted request disables the group for the match
            -- (game_28266174: 11 enable attempts, 7 refusals, no recovery).
            if not resolveLock then return Msg('production_unresolved') end
            self.productionLocks[g.root]=nil
        end
    end
    if old and old.enabled then return Msg('production_busy') end
    if g.root.PSGNativeRepeat~=nil then nativeRepeat=g.root.PSGNativeRepeat end
    if nativeRepeat~=false then return Msg('production_repeat') end
    if g.fault or g.completed or size(g.template)==0 then return Msg('production_not_ready') end
    if g.root.GetGuards and g.discoveryStatus~='ready' then return Msg('production_guard_waiting') end
    -- Enrol only an empty queue. Never clear/rewrite an existing player queue.
    for _,rec in ipairs(g.factories) do
        if not self:GuardValid(rec) or rec.pending then return Msg('production_queue_busy') end
        if not rec.object.GetNumBuildOrders then return Msg('production_queue_unknown') end
        local n=rec.object:GetNumBuildOrders(categories.ALLUNITS)
        if type(n)~='number' or n~=n or n<0 or n>64 then return Msg('production_queue_unknown') end
        if n>0 then return Msg('production_queue_busy') end
        local q=queue(rec.object)
        for _,c in ipairs(q) do
            if rawequal(rec.object,g.root) or c.commandType~=15 then return Msg('production_queue_busy') end
        end
    end
    for _,item in ipairs(g.template) do if not g.root:CanBuild(item.blueprint) then return Msg('invalid_plan') end end
    g.production={enabled=true,issued={},issuedAt={},active=setmetatable({}, {__mode='k'}),
        nativeRepeat=nativeRepeat,status='ready',issuedCalls=0}
    g.revision=g.revision+1
    return Msg('production_started')
end
-- A 'blocked' verdict is a LATCH: it stops issuing so an ambiguous native
-- result is never re-ordered blindly. But most causes describe a transient
-- condition (a player order, a rally edit, a guard scan), and once the condition
-- is gone the latch must clear - otherwise one event freezes production for the
-- rest of the match. That is exactly what game_28266541 showed: the group sat at
-- 'missing_blueprint=url0107' and never refilled.
--
-- Causes that must stay latched are the ones where re-issuing could duplicate a
-- native order of unknown fate: they need an explicit user decision.
-- Verdicts that must not clear themselves: re-ordering after these could
-- duplicate a native request whose fate is genuinely unknown.
-- 'unknown_result' is NOT here: it is re-evaluated every tick and clears as soon
-- as the ledger drains (see ProductionTick).
local STICKY = { unattributed_build=true, build_cancelled=true }
function Methods:ClearProductionBlock(g, cause)
    local p = g.production
    if not p or not p.blocked then return false end
    if p.blocked ~= cause then return false end
    if STICKY[cause] then return false end
    p.blocked = nil; p.status = 'ready'
    self:Trace(g, 'production_unblocked', g.root)
    return true
end
function Methods:ProductionTick(g)
    local p=g.production
    if not p or not p.enabled then return end
    if g.root.PSGNativeRepeat~=nil then p.nativeRepeat=g.root.PSGNativeRepeat end
    if not p.blocked and p.nativeRepeat~=false then p.blocked='native_repeat' end
    -- Re-evaluate transient latches every tick instead of freezing until the
    -- player disables and re-enables production (game_28266541).
    if p.blocked=='native_repeat' and p.nativeRepeat==false then
        self:ClearProductionBlock(g,'native_repeat')
    elseif p.blocked=='group_fault' and g.enabled and not g.fault and own(g.root,g.army) then
        self:ClearProductionBlock(g,'group_fault')
    elseif p.blocked=='build_lost' then
        p.blocked=nil; p.status='ready'   -- handled as a deficit below
    elseif p.blocked=='blueprint_unavailable' then
        local can=true
        for _,item in ipairs(g.template) do if not g.root:CanBuild(item.blueprint) then can=false end end
        if can then self:ClearProductionBlock(g,'blueprint_unavailable') end
    elseif p.blocked=='queue_conflict' or p.blocked=='queue_unknown' or p.blocked=='queue_budget' then
        -- The queue may simply have drained; the check below re-runs safely.
        p.blocked=nil; p.status='ready'
    elseif p.blocked=='unknown_result' then
        -- The latch stops RE-ORDERING an unknown native request. That protection
        -- is only needed while the outcome is still ambiguous. Once every issued
        -- unit is accounted for - matched to a build start, dispatched, or still
        -- alive in the buffer - there is nothing unknown left, and holding the
        -- latch merely freezes the group (game_28266722: 16/16 built, queue
        -- drained to {}, production stuck at unknown_result for 617 snapshots).
        --
        -- If NOTHING was accounted for, the original guarantee still applies:
        -- stay latched and never re-order blindly.
        local pending, accounted = 0, 0
        for _,n in pairs(p.issued) do pending = pending + (n > 0 and n or 0) end
        for _ in pairs(p.active) do accounted = accounted + 1 end
        accounted = accounted + size(g.units) + (g.sentCompleted or 0)
        if pending == 0 and not p.waiting and accounted > 0 then
            self:ClearProductionBlock(g,'unknown_result')
        end
    end
    -- Deliberately NOT auto-cleared: 'rally_changed', 'plan_changed',
    -- 'guard_changed'. Those fire when a disruption released buffered units, and
    -- their whole purpose is to stop a BLIND refill of what was just lost. They
    -- are escapable by the player (disable/enable, or the explicit unlock) but
    -- never by the mod itself.
    if p.blocked then p.status=p.blocked; return end
    if g.root.GetGuards and g.discoveryStatus~='ready' then
        if g.discoveryStatus=='conflict' or g.discoveryStatus=='unavailable' then p.blocked='guard_unknown'; p.status=p.blocked
        else p.status='waiting_guards' end
        return
    end
    if not g.enabled or g.fault or not own(g.root,g.army) then p.blocked='group_fault'; p.status=p.blocked; return end
    -- Demand production and dispatch readiness are independent. A native
    -- factory route need not be re-entered in the temporary mod route editor.
    if g.completed then p.status='list_completed'; return end
    if g.paused then p.status='group_paused'; return end
    if size(g.template)==0 then p.status='waiting_plan'; return end
    if g.root:IsPaused() then p.status='factory_paused'; return end
    if not IssueBuildFactory or not IsCommandDone then p.blocked='api_unavailable'; p.status=p.blocked; return end
    -- A native request whose build starts never showed up is an AMBIGUOUS
    -- result: stay latched (never re-order blindly) - but only while the window
    -- is still open. Measured from the tick the handle completed.
    if not p.blocked and p.unmatchedAt then
        local expired, stillPending = true, false
        for bp, n in pairs(p.issued) do
            if n > 0 then
                stillPending = true
                local since = p.unmatchedAt[bp]
                -- A blueprint with no recorded start time was never handed to
                -- the factory, so it ages from the request itself.
                if since == nil then since = p.issuedSince or GetGameTick(); p.unmatchedAt[bp] = since end
                if GetGameTick() - since < UNMATCHED_GRACE_TICKS then expired = false end
            end
        end
        if stillPending and expired then
            p.blocked='unknown_result'; p.status=p.blocked
        elseif not stillPending then
            p.unmatchedAt = nil
        end
    end
    if p.waiting then
        if not IsCommandDone(p.waiting) then
            -- IsCommandDone is engine state we do not control. If it never flips,
            -- production would wait forever with no visible cause (this is the
            -- only silent stall left in the loop). Bound it.
            local waited = GetGameTick() - (p.waitingSince or GetGameTick())
            if waited <= NATIVE_HANDLE_TIMEOUT_TICKS then
                p.status='waiting_native'; return
            end
            self:Trace(g,'production_handle_timeout',g.root)
            p.handleTimeout=(p.handleTimeout or 0)+1
            p.waiting=nil
        else
            p.waiting=nil
            -- A completed native handle does not prove all expected starts
            -- occurred. But the ledger keeps draining 'issued' as build starts
            -- arrive, so this must be judged against what is still unmatched -
            -- NOT latched the moment a single unit is missing. game_28266722:
            -- 16 ordered, all 16 built, 'issued' drained to {} and the group
            -- still sat at blocked=unknown_result forever because the check ran
            -- once, early, and its verdict was a one-way latch.
            -- Remember the tick: the grace window is measured from here, not
            -- per-pass (the handle is consumed on this pass, so a per-pass
            -- counter would only ever reach 1).
            for bp, n in pairs(p.issued) do
                if n > 0 and (p.unmatchedAt == nil or p.unmatchedAt[bp] == nil) then
                    p.unmatchedAt = p.unmatchedAt or {}; p.unmatchedAt[bp] = GetGameTick()
                end
            end
        end
    end
    local counts={}
    for _,e in ipairs(g.units) do counts[e.blueprint]=(counts[e.blueprint] or 0)+1 end
    -- A build that finished but the player never delivered is still a deficit:
    -- 'active' only holds units whose build has not completed yet. Dropping a
    -- dead/lost object here must not be an error either - it is a deficit.
    for u,bp in pairs(p.active) do
        if own(u,g.army) then counts[bp]=(counts[bp] or 0)+1
        else p.active[u]=nil; p.lost=(p.lost or 0)+1 end
    end
    -- Ordered != arrived. Keep counting an issued request only until it is
    -- attributed to a real build start (then it moves to 'active'), and give it
    -- a bounded window: if the factory never starts it, the deficit reopens
    -- instead of staying silently closed.
    local stale=false
    for bp,n in pairs(p.issued) do
        if n>0 then
            local since=p.issuedAt and p.issuedAt[bp] or 0
            if since>0 and GetGameTick()-since>ISSUE_EXPIRY_TICKS then
                self:Trace(g,'production_issue_expired',g.root)
                p.issued[bp]=0; stale=true
            else
                counts[bp]=(counts[bp] or 0)+n
            end
        end
    end
    if stale then p.status='ready' end
    local required={}
    -- Preflight the WHOLE composition before issuing any part of it.
    for _,item in ipairs(g.template) do
        if not g.root:CanBuild(item.blueprint) then p.blocked='blueprint_unavailable'; p.status=p.blocked; return end
        required[item.blueprint]=true
    end
    -- Root snapshot only. A native guard helper shares its root's build orders;
    -- sending the same deficit to each assistant would duplicate production.
    if not g.root.GetNumBuildOrders then p.blocked='queue_unknown'; p.status=p.blocked; return end
    local total=g.root:GetNumBuildOrders(categories.ALLUNITS)
    if type(total)~='number' or total~=total or total<0 or total>64 then p.blocked='queue_budget'; p.status=p.blocked; return end
    local q=queue(g.root)
    for _,c in ipairs(q) do
        if c.commandType~=7 or not required[c.blueprintId] then p.blocked='queue_conflict'; p.status=p.blocked; return end
    end
    -- Do not append into a nonempty queue, even a same-blueprint manual edit.
    -- Existing commitments are allowed to finish; unknown additions block issue.
    if size(q)>0 or total>0 then p.status='waiting_queue'; return end
    for _,item in ipairs(g.template) do
        local n=item.count-(counts[item.blueprint] or 0)
        if n>0 then
            n=math.min(n,64) -- bounded native batch; no unbounded list prefetch
            p.issued[item.blueprint]=(p.issued[item.blueprint] or 0)+n
            p.issuedAt=p.issuedAt or {}; p.issuedAt[item.blueprint]=GetGameTick()
            p.issuedSince=p.issuedSince or GetGameTick()
            p.issuedCalls=p.issuedCalls+1
            self.productionLocks[g.root]=p
            p.status='issuing'
            if p.issuedCalls<=256 then
                LOG('[PSG_PLAYTEST] group=' .. g.id .. ' event=production_request blueprint=' .. item.blueprint
                    .. ' count=' .. n .. ' plan=' .. g.planIndex .. ' repeat=' .. g.planRepeat)
            end
            local ok,handle=pcall(IssueBuildFactory,{g.root},item.blueprint,n)
            if not ok or not handle then p.blocked='unknown_result'; p.status=p.blocked; return end
            p.waiting=handle; p.waitingSince=GetGameTick(); p.status='waiting_native'; return
        end
    end
    p.status=not g.rally and 'waiting_rally' or size(self:Route(g))==0 and 'waiting_dispatch_route' or 'waiting_squad'
end
-- Passive sim-side scanner: explicit registered factories/current candidates
-- only. Scan BEFORE lifecycle dispatch so an inherited queue transition can be
-- recorded before that candidate is retired. No world query or Issue* calls.
local function scanScalar(v)
    if type(v)=='number' and v==v and math.abs(v)<1e12 then return tostring(v) end
    if type(v)=='string' then return string.sub(string.gsub(v,'[^%w_%-]','?'),1,48) end
    return '?'
end
function Methods:AutoScanState()
    if not self.autoScan then self.autoScan={enabled=true,samples=0,cache={},keys={},group=1,index=0} end
    return self.autoScan
end
function Methods:AutoScanObject(g,object,phase,producer,role)
    local scan=self:AutoScanState()
    if not own(object,g.army) then return end
    local id=object:GetEntityId()
    local key=tostring(g.id) .. ':' .. tostring(id)
    local lines={}; local signature='read_failed'
    local ok=pcall(function()
        local q=queue(object); local pos=position(object)
        local near=g.rally and distance(pos,g.rally)<=self:Radius(g)^2 or false
        local attached=object:IsUnitState('Attached')==true
        signature=phase .. ':' .. tostring(near) .. ':' .. tostring(attached) .. ':' .. size(q)
        local rallyInfo = ''
        if role == 'factory' then
            -- A mobile factory (Fatboy) can drive away from its rally point.
            -- GetRallyPoint returns a WORLD coordinate that does not follow the
            -- factory, so g.rally -- cached at Configure time -- stays at the
            -- first spawn while the factory moves. Logging the native rally
            -- reading, the factory's own distance to g.rally, and whether the
            -- factory is a STRUCTURE distinguishes "player re-set rally" from
            -- "factory drove off" without guessing.
            local okRP, rp = pcall(function() return object:GetRallyPoint() end)
            if okRP and type(rp) == 'table' and type(rp[1]) == 'number' and type(rp[3]) == 'number' then
                local drp = math.sqrt((rp[1]-pos[1])^2 + (rp[3]-pos[3])^2)
                rallyInfo = ' rally_x=' .. scanScalar(rp[1]) .. ' rally_z=' .. scanScalar(rp[3])
                    .. ' rally_to_factory=' .. scanScalar(drp)
            else
                rallyInfo = ' rally=none'
            end
            local okStr, isStr = pcall(function() return EntityCategoryContains(categories.STRUCTURE, object) end)
            rallyInfo = rallyInfo .. ' structure=' .. tostring(okStr and isStr or 'err')
            local dgr = g.rally and math.sqrt(distance(pos, g.rally)) or -1
            rallyInfo = rallyInfo .. ' factory_to_rally=' .. scanScalar(dgr)
        end
        -- Include rally fields in the signature so a changed GetRallyPoint is
        -- always logged even when near_rally stays true under a large radius.
        signature = signature .. rallyInfo
        table.insert(lines,'phase=' .. scanScalar(phase) .. ' role=' .. role .. ' producer=' .. scanScalar(producer)
            .. ' x=' .. scanScalar(pos[1]) .. ' z=' .. scanScalar(pos[3]) .. ' near_rally=' .. tostring(near)
            .. ' attached=' .. tostring(attached) .. ' count=' .. size(q) .. ' truncated=' .. tostring(size(q)>4)
            .. rallyInfo)
        for i=1,math.min(4,size(q)) do
            local c=q[i]
            local row='entry=' .. i .. ' malformed=true'
            if type(c)=='table' then
                row='entry=' .. i .. ' type=' .. scanScalar(c.commandType) .. ' blueprint=' .. scanScalar(c.blueprintId)
                    .. ' command_id=' .. scanScalar(c.ID) .. ' x=' .. scanScalar(c.x) .. ' z=' .. scanScalar(c.z)
            end
            signature=signature .. '|' .. row; table.insert(lines,row)
        end
    end)
    if not ok then signature='read_failed'; lines={'read_failed=true role=' .. role .. ' phase=' .. scanScalar(phase)} end
    local old=scan.cache[key]
    local tick=GetGameTick()
    if old and old.signature==signature and tick-old.tick<100 then return end
    if scan.samples>=1200 then
        if not scan.exhausted then LOG('[PSG_AUTO_SCAN] limit_reached samples=1200'); scan.exhausted=true end
        return
    end
    if not old then
        scan.cacheSlot=math.mod(scan.cacheSlot or 0,64)+1
        local evicted=scan.keys[scan.cacheSlot]; if evicted then scan.cache[evicted]=nil end
        scan.keys[scan.cacheSlot]=key
    end
    scan.cache[key]={signature=signature,tick=tick}; scan.samples=scan.samples+1
    for _,line in ipairs(lines) do
        LOG('[PSG_AUTO_SCAN] tick=' .. tick .. ' group=' .. g.id .. ' entity=' .. id .. ' source=sim ' .. line)
    end
end
function Methods:AutoScanTick()
    local scan=self:AutoScanState(); local tick=GetGameTick()
    if not scan.enabled or scan.exhausted or size(self.groups)==0 or (scan.lastTick and tick-scan.lastTick<10) then return end
    scan.lastTick=tick
    local visited={}; local reads=0
    -- Fixed traversal budget, including disabled/empty groups. The cursor
    -- survives ticks; large groups cannot starve behind the first eight units.
    for _=1,16 do
        if reads>=4 then break end
        if scan.group>size(self.groups) then scan.group=1; scan.index=0 end
        local g=self.groups[scan.group]
        local total=g.enabled and not g.fault and (size(g.factories)+size(g.units)) or 0
        scan.index=scan.index+1
        if scan.index>total then scan.group=scan.group+1; scan.index=0
        else
            local record=scan.index<=size(g.factories) and g.factories[scan.index] or g.units[scan.index-size(g.factories)]
            local object=record and record.object
            if object and not visited[object] then
                visited[object]=true; reads=reads+1
                local isFactory=scan.index<=size(g.factories)
                -- Failure in diagnostics must never fault/pause the game group.
                pcall(function() self:AutoScanObject(g,object,isFactory and 'factory' or record.phase,
                    not isFactory and record.producer and record.producer:GetEntityId() or g.root:GetEntityId(),isFactory and 'factory' or 'candidate') end)
            end
        end
    end
end
function Methods:Tick()
    self:AutoScanTick()
    for _, g in ipairs(self.groups) do
        local ok, err = pcall(function() self:TickGroup(g) end)
        if not ok then self:Fail(g, tostring(err)) end
    end
    for _=1,size(self.groups) do
        self.discoveryCursor=math.mod(self.discoveryCursor or 0,size(self.groups))+1
        local g=self.groups[self.discoveryCursor]
        if g.enabled and not g.fault then
            local ok=pcall(function() self:DiscoverHelpers(g) end)
            if not ok then
                g.discoveryStatus='unavailable'; g.guardSnapshot=nil; g.guardCursor=nil
                if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
            end
            break
        end
    end
    for _=1,size(self.groups) do
        self.productionCursor=math.mod(self.productionCursor or 0,size(self.groups))+1
        local g=self.groups[self.productionCursor]
        if g.production and g.production.enabled then
            local ok=pcall(function() self:ProductionTick(g) end)
            if not ok then g.production.blocked='unknown_result'; g.production.status='unknown_result' end
            break
        end
    end
end
-- Explicit group addressing prevents delayed UI operations hitting current[army].
function Methods:FindGroup(army,id)
    if type(id)~='number' or id~=math.floor(id) then return nil end
    for _,g in ipairs(self.groups) do
        if g.id==id and g.army==army and g.enabled and own(g.root,army) then return g end
    end
end
function Methods:ClearSquads(g)
    if g.production then g.production.enabled=false; g.production.status='off'; g.production.retired=true end
    g.plans={}; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    g.nativeObservation=nil
    g.route={}; g.completed=false
    self:UnblockAll(g)
    g.released=g.released+size(g.units); g.units={}
    for _,rec in ipairs(g.factories) do rec.collectPending=false end
    g.revision=(g.revision or 0)+1; self:Activate(g)
    -- No Issue*, pause, repeat or Guard calls: factory state belongs to player.
    return Msg('squads_cleared')
end
-- A validated observation is still not proof of inheritance/ownership of a
-- candidate's commands. Keep it separate from g.route and all Issue* paths.
function Methods:ObserveLog(g,outcome,why)
    local tick=GetGameTick()
    if g.lastObserveLog and tick-g.lastObserveLog<300 then return end
    g.lastObserveLog=tick
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=native_route_' .. tostring(outcome)
        .. ' reason=' .. tostring(why))
end
function Methods:ObserveNativeRoute(g,data)
    if g.fault or size(g.plans)==0 then return nil end
    local tick=GetGameTick()
    if self.lastNativeObservation and tick-self.lastNativeObservation<10 then return nil end
    self.lastNativeObservation=tick
    local reject
    if data.entityId~=g.root:GetEntityId() then reject='foreign_entity'
    elseif type(data.observedTick)~='number'
        or data.observedTick~=data.observedTick or data.observedTick~=math.floor(data.observedTick)
        or data.observedTick<0 or data.observedTick<tick-30 or data.observedTick>tick then reject='bad_tick'
    end
    if reject then self:ObserveLog(g,'rejected',reject); return nil end
    if g.nativeObservation and data.observedTick<=g.nativeObservation.observedTick then
        self:ObserveLog(g,'rejected','stale_sample'); return nil
    end
    local status=data.status
    if status~='ok' and status~='empty' and status~='unavailable' and status~='overflow' and status~='unsupported' and status~='invalid' then return nil end
    local commands=data.commands
    if type(commands)~='table' then return nil end
    local n=size(commands)
    if n>32 or (status~='ok' and n~=0) or (status=='ok' and n==0) then return nil end
    local entries=0
    for k in pairs(commands) do
        entries=entries+1
        if entries>32 or type(k)~='number' or k<1 or k>n or k~=math.floor(k) then return nil end
    end
    if entries~=n then return nil end
    local route={}; local ids={}
    for _,c in ipairs(commands) do
        if type(c)~='table' or (c.type~='Move' and c.type~='FormMove' and c.type~='Patrol' and c.type~='FormPatrol')
            or type(c.ID)~='number' or c.ID~=c.ID or c.ID<0 or c.ID>2147483647 or c.ID~=math.floor(c.ID) or ids[c.ID]
            or c.target or c.Target or c.entityId then return nil end
        local point=checkedPoint(c.position)
        if not point then return nil end
        ids[c.ID]=true
        table.insert(route,{action=(c.type=='Patrol' or c.type=='FormPatrol') and 'patrol' or 'move',position=point,commandId=c.ID,nativeType=c.type})
    end
    -- Do not let an empty/unsupported observation overwrite a previous 'ok'
    -- observation that had a route. The UI sends native_route_observe every
    -- frame; after the factory's patrol is consumed the queue reads empty, but
    -- the squad still needs the route that was there when it was assembled.
    -- (game_28269236: route=1 accepted, then status=unsupported overwrote it,
    -- squad stuck at 18/18 no_route for 1900+ ticks.)
    local prev=g.nativeObservation
    if prev and prev.status=='ok' and size(prev.route)>0
        and (status~='ok' or size(route)==0) then
        g.observeRejected=(g.observeRejected or 0)+1
        return nil
    end
    g.nativeObservation={status=status,entityId=data.entityId,sourceRevision=g.revision,observedTick=data.observedTick,receivedTick=tick,route=route}
    g.observeAccepted=(g.observeAccepted or 0)+1
    if not g.lastObserveLog or tick-g.lastObserveLog>=300 then
        g.lastObserveLog=tick
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=native_route_accepted status=' .. status
            .. ' commands=' .. tostring(n) .. ' route=' .. tostring(size(route))
            .. ' newTicks=' .. tostring(size(route)-size(g.nativeRouteUsed or {})))
        g.nativeRouteUsed=self:Copy(route)
    end
    -- No configuration revision bump: passive observations cannot conflict with
    -- an independent composition draft or restart production.
    return nil
end
function Methods:Action(army, action, units, point, data)
    data=data or {}
    if type(units) ~= 'table' then return Msg('m06') end
    if type(data)~='table' then return Msg('invalid_plan') end
    local addressed=nil
    if data.groupId~=nil then
        addressed=self:FindGroup(army,data.groupId)
        if not addressed then return Msg('group_unavailable') end
        if data.expectedRevision~=nil and data.expectedRevision~=addressed.revision then return Msg('revision_conflict') end
    end
    if (action=='plans_save' or action=='plans_delete') and data.editorEntityId~=nil then
        if not addressed or size(units)~=1 or not own(units[1],army)
            or units[1]:GetEntityId()~=data.editorEntityId then return Msg('editor_selection_mismatch') end
        local binding=self.bindings[units[1]]
        if not binding or binding.group~=addressed or not self:GuardValid(binding) then
            return Msg('editor_selection_mismatch')
        end
    end
    if action=='auto_scan' then
        if type(data.value)~='boolean' then return Msg('invalid_plan') end
        local scan=self:AutoScanState()
        if data.value then self.autoScan={enabled=true,samples=0,cache={},keys={},group=1,index=0}
        else scan.enabled=false; scan.cache={}; scan.keys={} end
        return Msg(data.value and 'auto_scan_started' or 'auto_scan_stopped')
    end
    if action=='native_route_observe' then
        if not addressed or data.expectedRevision~=addressed.revision then return nil end
        return self:ObserveNativeRoute(addressed,data)
    end
    if action=='group_open' then
        if not addressed then return Msg('group_unavailable') end
        self.current[army]=addressed; return Msg('opened',{addressed.id})
    end
    if action=='production_enable' or action=='production_disable' then
        if not addressed or data.expectedRevision==nil then return Msg('revision_conflict') end
        if action=='production_enable' then return self:StartProduction(addressed,data.nativeRepeat,data.resolveLock==true) end
        -- Stop new requests only. Never cancel native orders, but do not let a
        -- stale assembly/queue verdict survive an explicit stop: in
        -- game_28266174 a single candidate_timeout left the group permanently
        -- unable to restart (7x production_unresolved). Locks that guard an
        -- *uncertain native issue* stay; block reasons owned by assembly go.
        if addressed.production then
            addressed.production.enabled=false; addressed.production.status='off'
            -- Assembly verdicts are not uncertain native issues: they describe
            -- candidates that will never assemble, so an explicit stop clears
            -- them. Locks on issued/active/waiting stay, and so do verdicts
            -- about an unknown native result.
            local verdict=addressed.production.blocked
            if verdict=='candidate_timeout' or verdict=='candidate_released'
                or verdict=='rally_changed' or verdict=='plan_changed'
                or verdict=='build_cancelled' or verdict=='unattributed_build' then
                addressed.production.blocked=nil
            end
        end
        addressed.revision=addressed.revision+1
        return Msg('production_stopped')
    end
    if action=='cycle_list' or action=='squads_clear' or action=='sequence_restart' then
        if not addressed or data.expectedRevision==nil then return Msg('revision_conflict') end
        if action=='squads_clear' then return self:ClearSquads(addressed) end
        if action=='cycle_list' then
            if type(data.value)~='boolean' then return Msg('invalid_plan') end
            addressed.cycleList=data.value; addressed.revision=addressed.revision+1
            return Msg(data.value and 'cycle_enabled' or 'cycle_disabled')
        end
        if not addressed.completed or addressed.fault or size(addressed.plans)==0 then return Msg('restart_unavailable') end
        addressed.completed=false; addressed.paused=false; addressed.planIndex=1; addressed.planRepeat=1
        addressed.revision=addressed.revision+1; self:Activate(addressed)
        return Msg('started')
    end
    if action=='power' then
        if size(units)==1 and own(units[1],army) and factory(units[1]) then
            local rec=self.bindings[units[1]]
            if not rec or not rec.group.enabled then return self:Configure(army,units[1]) end
            self.current[army]=rec.group
        end
        local current=self.current[army]
        if not current or not current.enabled then return Msg('m07') end
        if current.fault then return Msg('fault',{current.fault}) end
        if current.completed then return Msg('restart_unavailable') end
        current.paused=not current.paused
        return Msg(current.paused and 'paused' or 'started')
    end
    if action=='focus' then
        if size(units)==1 and own(units[1],army) then
            local rec=self.bindings[units[1]]
            if rec and rec.group.enabled then self.current[army]=rec.group end
        end
        return nil
    end
    if action == 'configure' then
        if size(units) ~= 1 then return Msg('m07') end
        return self:Configure(army,units[1])
    end
    local g = addressed or self.current[army]
    if not g or not g.enabled then return Msg('m08') end
    if action == 'disable' then
        if g.production then g.production.enabled=false; g.production.status='off' end
        self:UnblockAll(g)
        g.enabled=false; g.units={}; g.nativeObservation=nil
        for _, rec in ipairs(g.factories) do rec.pending=nil end
        return Msg('m09')
    end
    if action=='repair' then
        for _,rec in ipairs(g.factories) do
            if not self:GuardValid(rec) then return Msg(rawequal(rec.object,g.root) and 'root_connection' or 'assistant_connection',{rec.object:GetEntityId(),g.root:GetEntityId()}) end
        end
        g.fault=nil; g.faultFactory=nil; g.paused=false
        for _,rec in ipairs(g.factories) do rec.pending=nil end
        return Msg('connection_restored')
    elseif action=='plans_delete' then
        -- This is an explicit deletion, not an empty saved composition.
        if type(data.plans)~='table' then return Msg('invalid_plan') end
        if size(data.plans)>0 then return self:SavePlans(g,data.plans,true) end
        g.plans={}; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
        self:UnblockAll(g)
        g.released=g.released+size(g.units); g.units={}; self:Activate(g)
        return Msg('plans_deleted')
    end
    if g.fault then return Msg('fault',{g.fault}) end
    if action=='plans_save' then return self:SavePlans(g,data.plans,data.immediate==true)
    elseif action=='queue_read' then
        local items=candidate(queue(g.root))
        if not items then return Msg('m03') end
        local plans=self:Copy(g.pendingPlans or g.plans)
        local index=tonumber(data.index) or 1
        if index<1 or index>size(plans)+1 or index~=math.floor(index) then return Msg('invalid_plan') end
        plans[index]={items=items,repeats=1,formation=g.formation}
        return self:SavePlans(g,plans)
    elseif action=='route_delete' then
        local route=g.route
        if type(data.index)=='number' and data.index>=1 and data.index<=size(route) and data.index==math.floor(data.index) then table.remove(route,data.index) end
        return Msg('m24')
    elseif action == 'toggle' then
        if g.completed then return Msg('restart_unavailable') end
        g.paused=not g.paused
        return Msg(g.paused and 'paused' or 'started')
    elseif action == 'bind' then
        if size(units)==0 then return Msg('m12') end
        -- Preflight all selections; including the root is harmless, while
        -- already-connected assistants are idempotent. Never issue Guard.
        local additions, already, seenFactories={},0,{}
        for _, f in ipairs(units) do
            if seenFactories[f] then return Msg('m13') end
            seenFactories[f]=true
            if not own(f,army) or not factory(f) then
                return Msg('m14')
            end
            if not rawequal(f,g.root) then
                local bound=self.bindings[f]
                if bound and bound.group.enabled and bound.group~=g then
                    return Msg('m15')
                end
                if not rawequal(f:GetGuardedUnit(),g.root) then
                    return Msg('m16')
                end
                if bound and bound.group.enabled then already=already+1
                else table.insert(additions,f) end
            end
        end
        if size(additions)==0 and already==0 then
            return Msg('m17')
        end
        for _, f in ipairs(additions) do
            local ok, why = self:Install(g,f)
            if not ok then error(why) end
        end
        return Msg('bound',{size(additions),already})
    elseif action == 'rally' or action == 'move' or action == 'patrol' then
        local p=checkedPoint(point)
        if not p then return Msg('m19') end
        if action=='rally' then
            -- First rally can be supplied after production started: exit-phase
            -- candidates have received no orders from us. Do not relocate units
            -- already tracked at an established native rally.
            -- Existing approaches retain their orders, but leave our buffer.
            if size(g.units)>0 and g.production and g.production.enabled then g.production.blocked='rally_changed' end
            self:UnblockAll(g)
            g.released=g.released+size(g.units); g.units={}
            -- Native factory rally only: no extra Move to produced units.
            IssueClearFactoryCommands({g.root})
            IssueFactoryRallyPoint({g.root},p)
            g.rally=p; g.nativeRally=self:Copy(p); g.nativeCandidate=nil; g.nativeSamples=0
            self:Trace(g,'factory_rally_set',g.root)
        else
            local route=g.route
            if data.plan then
                local plans=g.pendingPlans or g.plans
                local plan=plans[data.plan]
                if not plan then return Msg('invalid_plan') end
                plan.route=plan.route or {}; route=plan.route
            end
            if size(route)>=32 then return Msg('m21') end
            if action=='move' then
                for _,step in ipairs(route) do if step.action=='patrol' then return Msg('m22') end end
            end
            table.insert(route,{action=action,position=p})
        end
        return Msg('point_set',{action,p[1],p[3]})
    elseif action == 'clear' then
        g.route={}; return Msg('m24')
    elseif action == 'formation' then
        g.formation = data.value=='AttackFormation' and 'AttackFormation' or data.value=='GrowthFormation' and 'GrowthFormation' or (g.formation=='GrowthFormation' and 'AttackFormation' or 'GrowthFormation')
        local plans=g.pendingPlans or g.plans
        if plans[g.planIndex] then plans[g.planIndex].formation=g.formation end
        return Msg('formation_set',{g.formation})
    elseif action == 'release' or action == 'release_move' then
        local p=nil
        if action=='release_move' then
            p=checkedPoint(point)
            if not p then return Msg('m26') end
        end
        if size(units)==0 then return Msg('m27') end
        local selected, tracked={},{}
        for _, e in ipairs(g.units) do tracked[e.object]=true end
        for _, u in ipairs(units) do
            if not own(u,army) or not tracked[u] or selected[u] then return Msg('m28') end
            selected[u]=true
        end
        local kept={}
        for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
        g.units=kept; g.released=g.released+size(units)
        if action=='release_move' then
            -- The user explicitly requested replacing these selected units'
            -- orders. Retire before either call; never retry partial success.
            IssueClearCommands(units)
            IssueMove(units,p)
            return Msg('m29')
        end
        -- Do not clear the native rally order. The player can now give any stock order;
        -- these objects will never be reclaimed by this runtime.
        return Msg('released',{size(units)})
    end
    return Msg('m30')
end
function Methods:Metrics(g)
    local metrics={}; metrics.radius=self:Radius(g)
    metrics.total=0; metrics.arrived=0; metrics.ready=0; metrics.missing={}; metrics.waitTicks=0; metrics.tracked=size(g.units); metrics.pool={}
    for _,t in ipairs(g.template) do metrics.total=metrics.total+t.count end
    for _,e in ipairs(g.units) do
        metrics.waitTicks=math.max(metrics.waitTicks,GetGameTick()-e.tick)
        local pool=metrics.pool[e.blueprint] or {tracked=0,arrived=0,required=g.required[e.blueprint] or 0}
        metrics.pool[e.blueprint]=pool; pool.tracked=pool.tracked+1
        -- The squad drives the unit itself now, so its queue holds OUR slot
        -- move, not the inherited baseline. Requiring queueClean here made the
        -- counter stick at 0/N forever (the exact v24 symptom).
        if e.phase=='rally' and g.rally and e.arrived then
            metrics.arrived=metrics.arrived+1; pool.arrived=pool.arrived+1
        end
    end
    metrics.missing={}; metrics.items={}
    for _,t in ipairs(g.template) do
        local pool=metrics.pool[t.blueprint] or {tracked=0,arrived=0}
        metrics.ready=metrics.ready+math.min(pool.arrived,t.count)
        if pool.arrived<t.count then table.insert(metrics.missing,{blueprint=t.blueprint,count=t.count-pool.arrived}) end
        table.insert(metrics.items,{blueprint=t.blueprint,count=pool.tracked,required=t.count,ready=pool.arrived})
    end
    metrics.reason=g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or not g.rally and 'no_rally' or size(g.template)==0 and 'step_template' or size(self:Route(g))==0 and 'no_route' or metrics.ready<metrics.total and 'waiting_units' or 'dispatch_ready'
    return metrics
end
function Methods:Snapshot(army,groupId)
    local g=self.current[army]
    if groupId~=nil then g=self:FindGroup(army,groupId) end
    local scan=self:AutoScanState()
    local scanStatus=not scan.enabled and 'off' or scan.exhausted and 'limit' or 'on'
    if not g then return {state='none',step='step_configure',route={},items={},autoScan=scanStatus} end
    local step='step_running'
    if not g.enabled then step='step_configure'
    elseif g.fault then step='step_fault'
    elseif not g.rally then step='step_rally'
    elseif size(g.template)==0 then step='step_template'
    elseif size(self:Route(g))==0 then step='step_route'
    elseif g.paused then step='step_start' end
    local out={id=g.id,tick=GetGameTick(),autoScan=scanStatus,state=not g.enabled and 'off' or g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or 'running',
        discoveryStatus=g.discoveryStatus or 'waiting',
        production=g.production and {enabled=g.production.enabled,status=g.production.blocked or g.production.status,issuedCalls=g.production.issuedCalls} or {enabled=false,status='off'},
        revision=g.revision,cycleList=g.cycleList~=false,completed=g.completed==true,
        step=step, fault=g.fault, faultFactory=g.faultFactory, faultRoot=g.faultRoot, factories=size(g.factories),sent=g.sent,released=g.released,skipped=g.skipped,
        formation=g.formation,radius=self:Radius(g),route={},items={},rally=nil,waiting_exit=0,waiting_distance=0}
    out.nativeRoute={status='waiting',route={},canIntercept=false}
    if g.nativeObservation then
        out.nativeRoute=self:Copy(g.nativeObservation)
        out.nativeRoute.canIntercept=false
        if GetGameTick()-g.nativeObservation.observedTick>30 then out.nativeRoute.status='stale_observed' end
    end
    out.diagnosticUnits={}
    for _,e in ipairs(g.units) do
        if own(e.object,g.army) then
            table.insert(out.diagnosticUnits,{entityId=e.object:GetEntityId(),phase=e.phase})
            if size(out.diagnosticUnits)>=8 then break end
        end
    end
    out.sharedRoute=self:Copy(g.route)
    out.plans=self:Copy(g.pendingPlans or g.plans); out.pending=g.pendingPlans~=nil
    out.planIndex=g.planIndex; out.planRepeat=g.planRepeat
    out.catalogue=own(g.root,g.army) and self:Catalogue(g) or {}; out.root=own(g.root,g.army) and position(g.root) or {0,0,0}
    -- Guard g.root: after factory_lifecycle_changed the C object may be
    -- destroyed even though the group still exists. GetEntityId/GetBlueprint
    -- throw 'Game object has been destroyed' on a dead handle, which took down
    -- every status snapshot (game_28269179). own() checks Dead, but the engine
    -- can destroy the handle before Dead propagates; wrap in pcall.
    local okEid, eid = pcall(function() return g.root:GetEntityId() end)
    out.entityId = okEid and eid or 0
    local okBp, bp = pcall(function() return g.root:GetBlueprint() end)
    out.height = (okBp and bp and bp.SizeY or 5) + 2
    local metrics=self:Metrics(g)
    for key,value in pairs(metrics) do out[key]=value end
    if g.enabled then
        if g.rally then out.rally={g.rally[1],g.rally[2],g.rally[3]} end
        for _,r in ipairs(self:Route(g)) do table.insert(out.route,{action=r.action,position={r.position[1],r.position[2],r.position[3]}}) end
    end
    out.queueDiff=false
    if own(g.root,g.army) and size(g.plans)==1 then
        local live=candidate(queue(g.root))
        if live then
            out.queueDiff=size(live)~=size(g.template)
            for _,item in ipairs(live) do if g.required[item.blueprint]~=item.count then out.queueDiff=true end end
        end
    end
    out.reason=g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or not g.rally and 'no_rally' or size(g.template)==0 and 'step_template' or size(self:Route(g))==0 and 'no_route' or out.ready<out.total and 'waiting_units' or 'dispatch_ready'
    return out
end
function Methods:Groups(army)
    local out={}
    for _,g in ipairs(self.groups) do
        if g.army==army and g.enabled and own(g.root,army) then
            local factories={}
            for _,rec in ipairs(g.factories) do
                if own(rec.object,army) then
                    local bp=rec.object:GetBlueprint(); local hash=bp.CategoriesHash or {}
                    table.insert(factories,{entityId=rec.object:GetEntityId(),blueprintId=bp.BlueprintId,
                        role=rawequal(rec.object,g.root) and 'root' or 'assistant',
                        connected=self:GuardValid(rec),
                        tier=hash.EXPERIMENTAL and 'EXP' or hash.TECH3 and 'T3' or hash.TECH2 and 'T2' or 'T1',
                        kind=hash.AIR and 'air' or hash.NAVAL and 'naval' or 'land'})
                end
            end
            table.sort(factories,function(a,b) return a.entityId<b.entityId end)
            local okEid, eid = pcall(function() return g.root:GetEntityId() end)
            local okBp, bp = pcall(function() return g.root:GetBlueprint() end)
            if not okEid or not okBp or not bp then
                -- Root handle destroyed before Dead propagated; skip this group
                -- so the UI does not receive a stale entry that crashes it.
            else
                local hash = bp.CategoriesHash or {}
                table.insert(out,{id=g.id,revision=g.revision,rootEntityId=eid,
                    rootBlueprintId=bp.BlueprintId,factories=factories,
                rootTier=hash.EXPERIMENTAL and 'EXP'
                    or hash.TECH3 and 'T3'
                    or hash.TECH2 and 'T2' or 'T1',
                discoveryStatus=g.discoveryStatus or 'waiting',
                assistants=math.max(0,size(factories)-1),squads=size(g.pendingPlans or g.plans),
                cycleList=g.cycleList~=false,completed=g.completed==true,
                status=g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or 'running',
                planIndex=g.planIndex,planRepeat=g.planRepeat,sent=g.sent})
            end
        end
    end
    return out
end
function Methods:Counters(army)
    local counters={}
    for _,g in ipairs(self.groups) do
        if g.army==army and g.enabled and own(g.root,army) then
            local okEid, eid = pcall(function() return g.root:GetEntityId() end)
            local okBp, bp = pcall(function() return g.root:GetBlueprint() end)
            if not okEid or not okBp or not bp then
                -- Root handle destroyed before Dead propagated; skip silently.
            else
            local s=self:Metrics(g)
            s.id=g.id; s.entityId=eid
            local okPos, pos = pcall(function() return position(g.root) end)
            s.root = okPos and pos or {0,0,0}
            s.height=(bp.SizeY or 5)+2; s.planIndex=g.planIndex
            table.insert(counters,{id=s.id,entityId=s.entityId,root=s.root,height=s.height,arrived=s.arrived,total=s.total,planIndex=s.planIndex,reason=s.reason})
            if not g.lastCounter or GetGameTick()-g.lastCounter>=100 then
                g.lastCounter=GetGameTick()
                LOG('[PSG_PLAYTEST] group=' .. g.id .. ' count=' .. s.arrived .. '/' .. s.total .. ' ready=' .. s.ready .. ' tracked=' .. size(g.units) .. ' reason=' .. s.reason .. ' template=' .. g.planIndex .. ' waiting_ticks=' .. s.waitTicks)
                -- Production state must be visible: a silent stall here was
                -- invisible for two playtests in a row.
                if g.production and g.production.enabled then
                    local p = g.production
                    local issues = {}
                    for bp, n in pairs(p.issued) do if n > 0 then table.insert(issues, bp .. '=' .. tostring(n)) end end
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' production status=' .. tostring(p.status)
                        .. ' blocked=' .. tostring(p.blocked)
                        .. ' issued={' .. table.concat(issues, ',') .. '}'
                        .. ' waiting=' .. tostring(p.waiting ~= nil)
                        .. ' sent=' .. tostring(g.sent) .. ' planRepeat=' .. tostring(g.planRepeat))
                else
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' production status=off')
                end
                for bp,item in pairs(s.pool) do
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' blueprint=' .. bp .. ' tracked=' .. item.tracked .. ' arrived=' .. item.arrived .. ' required=' .. item.required .. ' missing=' .. math.max(0,item.required-item.arrived))
                end
                for _,item in ipairs(s.missing) do LOG('[PSG_PLAYTEST] group=' .. g.id .. ' missing_blueprint=' .. item.blueprint .. ' count=' .. item.count) end
            end
            end
        end
    end
    return counters
end
function GetRuntime() return Runtime end
return Runtime
