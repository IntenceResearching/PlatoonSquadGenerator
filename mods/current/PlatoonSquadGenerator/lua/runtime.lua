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
-- Value snapshot of the inherited queue (type + coordinates + blueprint/target).
-- Captured on first observation, after engine inheritance (same tick as built).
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
-- Clean = current queue is a suffix of baseline (engine consumed a prefix).
-- Any extra entry (Shift) or different entry (plain replacement, Stop) is manual.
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
-- Best-effort block toggle. Returns true on success. Never throws.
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
    return setmetatable({groups={}, bindings={}, current={}, nextId=0,
        seen=setmetatable({}, {__mode='k'})}, Methods)
end
function Methods:Trace(g,event,u)
    g.trace=(g.trace or 0)+1
    if g.trace>2000 then return end
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=' .. event
        .. ' unit=' .. tostring(u and u:GetEntityId() or 'none'))
end
function Methods:Fail(g, reason)
    g.fault = reason
    g.paused = true
    WARN('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' fault=' .. tostring(reason))
end
function Methods:GuardValid(rec)
    local g, f = rec.group, rec.object
    if not g.enabled or not own(g.root, g.army) or not own(f, g.army) then return false end
    if g.root:GetGuardedUnit() ~= nil then return false end
    return rawequal(f, g.root) or rawequal(f:GetGuardedUnit(), g.root)
end
function Methods:Install(g, f)
    local prior = self.bindings[f]
    if prior and prior.group.enabled then return false, 'factory_already_registered' end
    local rec = {group=g, object=f}
    if not self:GuardValid(rec) then return false, 'direct_guard_required' end
    g.catalogue=nil
    self.bindings[f] = rec
    table.insert(g.factories, rec)
    local function safe(fn)
        return function(a, b)
            if not g.enabled or g.fault or self.bindings[f] ~= rec then return end
            local ok, err = pcall(fn, a, b)
            if not ok then self:Fail(g, tostring(err)) end
        end
    end
    f:AddOnStartBuildCallback(safe(function(source, u)
        if not rawequal(source, f) or not self:GuardValid(rec) then error('factory_changed') end
        if not own(u, g.army) then error('build_owner_unknown') end
        rec.pending = u
        self:Trace(g,'start',u)
    end))
    f:AddOnUnitBuiltCallback(safe(function(source, u)
        if not rawequal(source, f) or not self:GuardValid(rec) then error('factory_changed') end
        -- An in-progress build at enrollment was never observed: do not claim it.
        if not rec.pending then g.skipped = g.skipped + 1; return end
        if not rawequal(rec.pending, u) then error('build_pair_mismatch') end
        rec.pending = nil
        if self.seen[u] then error('duplicate_built_object') end
        self.seen[u] = true
        if not own(u, g.army) or u:GetFractionComplete() ~= 1 or not mobile(u) then return end
        local bp = u:GetBlueprint().BlueprintId
        if not self:Wanted(g,bp) then return end
        if size(g.units) >= 512 then error('buffer_budget_512') end
        table.insert(g.units, {object=u, blueprint=bp, producer=f,
            phase='exit', tick=GetGameTick()})
        self:Trace(g,'collected_waiting_exit',u)
    end), categories.ALLUNITS)
    local invalidate = safe(function(source)
        if not rawequal(source, f) then error('factory_identity_unknown') end
        error('factory_lifecycle_changed')
    end)
    f:AddUnitCallback(invalidate, 'OnKilled')
    f:AddUnitCallback(invalidate, 'OnGiven')
    f:AddUnitCallback(invalidate, 'OnCaptured')
    return true
end
-- Plans are arbitrary exact blueprint/count compositions, never role tags.
function Methods:Copy(value)
    if type(value)~='table' then return value end
    local out={}; for k,v in pairs(value) do out[k]=self:Copy(v) end; return out
end
function Methods:Wanted(g,bp)
    for _,plans in ipairs({g.plans,g.pendingPlans or {}}) do
        for _,plan in ipairs(plans) do for _,item in ipairs(plan.items) do
            if item.blueprint==bp then return true end
        end end
    end
    return false
end
function Methods:Route(g)
    local plan=g.plans[g.planIndex]
    return plan and plan.route or g.route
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
            g.planRepeat=1; g.planIndex=math.mod(g.planIndex,size(g.plans))+1
        end
    end
    self:Activate(g)
    local kept={}
    for _,e in ipairs(g.units) do
        if self:Wanted(g,e.blueprint) then table.insert(kept,e)
        else if e.blocked then setBlocked(e.object,false); e.blocked=false end g.released=g.released+1 end
    end
    g.units=kept
end
-- Unblock every held unit in the group (cleanup never clears queues).
function Methods:UnblockAll(g)
    for _,e in ipairs(g.units) do
        if e.blocked then setBlocked(e.object,false); e.blocked=false end
    end
end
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
    if not immediate and size(g.units)>0 and size(g.template)>0 then g.pendingPlans=clean; return Msg('plans_pending') end
    g.plans=clean; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1; self:Activate(g)
    local kept={}
    for _,e in ipairs(g.units) do
        if self:Wanted(g,e.blueprint) then table.insert(kept,e)
        else if e.blocked then setBlocked(e.object,false); e.blocked=false end g.released=g.released+1 end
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
        sent=0, released=0, skipped=0, formation='GrowthFormation'}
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
-- rallyQueue is a READ filter for phase tracking only: it never justifies
-- clearing or replacing a queue. Dispatch requires an EMPTY queue (see
-- queueEmpty below): a single Move to the rally point cannot be proven to be
-- the inherited approach rather than a manual order to the same point, so it
-- is awaited until consumed instead of cleared.
local function rallyQueue(u, p)
    local q = queue(u)
    if size(q) == 0 then return true end
    if size(q) ~= 1 then return false end
    local c = q[1]
    return type(c.x) == 'number' and type(c.z) == 'number'
        and math.abs(c.x-p[1]) < 0.5 and math.abs(c.z-p[3]) < 0.5
        and (c.commandType == 2 or c.commandType == 4)
end
-- Block-window hold (user-approved, existing engine only): freeze the unit
-- on rally approach so the inherited Patrol tail cannot start, release
-- immediately on any manual intervention. Manual orders during the block
-- are delayed by at most one service tick (10 ticks) until the diff releases
-- the unit. This is the ONLY existing-engine hold; without it units leak
-- via inherited Patrol. Baseline + per-tick suffix diff distinguishes
-- engine progression (prefix consumption) from manual replacement/addition.
local function queueEmpty(u)
    return size(queue(u)) == 0
end
-- Read-only queue signature for diagnostics (types + coordinates, bounded).
local function queueSignature(u)
    local q = queue(u)
    local parts = {}
    for i = 1, math.min(4, size(q)) do
        local c = q[i]
        if type(c) == 'table' then
            table.insert(parts, tostring(c.commandType) .. ':' .. tostring(c.x) .. ',' .. tostring(c.z))
        else
            table.insert(parts, 'malformed')
        end
    end
    return size(q) .. '[' .. table.concat(parts, '|') .. ']'
end
function Methods:Radius(g)
    local n=0
    for _,entry in ipairs(g.template) do n=n+entry.count end
    return math.min(48,math.max(24,10+math.sqrt(n)*3))
end
function Methods:TickGroup(g)
    if not g.enabled or g.fault then return end
    for _, rec in ipairs(g.factories) do
        if not self:GuardValid(rec) then
            g.faultFactory=rec.object:GetEntityId(); g.faultRoot=rawequal(rec.object,g.root)
            self:Fail(g, 'factory_or_guard_changed'); return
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
                self:UnblockAll(g)
                g.released=g.released+size(g.units); g.units={}; g.rally=native
                self:Trace(g,'native_rally_adopted',g.root)
            end
        end
    else g.nativeCandidate=nil; g.nativeSamples=0 end
    local radius=self:Radius(g)

    local kept = {}
    for _, e in ipairs(g.units) do
        local u = e.object
        local keep = own(u, g.army) and u:GetFractionComplete() == 1
        if keep and g.rally then
            -- Capture inherited baseline on first observation (inheritance is
            -- engine-side same tick as built, before this TickGroup).
            if e.baseline == nil then
                e.baseline = captureBaseline(u)
                e.blocked = false
                if e.baseline then
                    self:Trace(g,'baseline_observed',u)
                    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=baseline_observed unit=' .. tostring(u:GetEntityId()) .. ' queue=' .. queueSignature(u))
                end
            end
            if e.phase=='exit' and GetGameTick()-e.tick>=20 and not u:IsUnitState('Attached')
                and distance(position(u),position(e.producer))>=36
                and (rallyQueue(u,g.rally) or queueClean(e.baseline,u)) then
                e.phase='rally'; e.rally={g.rally[1],g.rally[2],g.rally[3]}
                self:Trace(g,'native_rally_tracking',u)
                -- Freeze on approach: inherited Patrol tail cannot start.
                -- Manual orders during block are delayed <=1 service tick.
                if not e.blocked and queueClean(e.baseline,u) then
                    if setBlocked(u,true) then
                        e.blocked=true
                        self:Trace(g,'hold_blocked',u)
                        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=hold_blocked unit=' .. tostring(u:GetEntityId()) .. ' queue=' .. queueSignature(u))
                    else
                        -- Cannot hold: release without touching queue.
                        keep=false; g.released=g.released+1
                        self:Trace(g,'hold_unavailable_released',u)
                    end
                elseif not e.blocked and not queueClean(e.baseline,u) then
                    keep=false; g.released=g.released+1
                    self:Trace(g,'external_queue_released',u)
                end
            elseif e.phase=='rally' then
                if e.blocked then
                    -- Per-tick diff: any non-suffix change is manual.
                    if not queueClean(e.baseline,u) then
                        setBlocked(u,false); e.blocked=false
                        keep=false; g.released=g.released+1
                        self:Trace(g,'manual_intervention_released',u)
                        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=manual_intervention_released unit=' .. tostring(u:GetEntityId()) .. ' queue=' .. queueSignature(u))
                    end
                elseif not rallyQueue(u,e.rally) then
                    keep=false; g.released=g.released+1
                    self:Trace(g,'external_queue_released',u)
                end
            end
            if keep and GetGameTick()-e.tick>1800 and distance(position(u),g.rally)>radius^2 then
                if e.blocked then setBlocked(u,false); e.blocked=false end
                keep=false; g.released=g.released+1
                self:Trace(g,'native_rally_timeout',u)
            end
            if keep then
                local sig = queueSignature(u)
                if e.lastQueueSig ~= sig then
                    e.lastQueueSig = sig
                    self:Trace(g,'queue_observed',u)
                    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=queue_observed unit=' .. tostring(u:GetEntityId()) .. ' phase=' .. tostring(e.phase) .. ' blocked=' .. tostring(e.blocked==true) .. ' queue=' .. sig)
                end
            end
        elseif not keep and e.blocked then
            setBlocked(u,false); e.blocked=false
        end
        if keep then table.insert(kept,e) end
    end
    g.units = kept
    local route=self:Route(g)
    if g.paused or not g.rally or size(route)==0 or size(g.template)==0 then return end
    local counts, chosen, selected = {}, {}, {}
    local waitingHold = 0
    for _, e in ipairs(g.units) do
        if e.phase == 'rally' and distance(position(e.object),g.rally) <= radius^2
            and g.required[e.blueprint] and (counts[e.blueprint] or 0) < g.required[e.blueprint] then
            if e.blocked and queueClean(e.baseline,e.object) then
                if not e.reportedReady then self:Trace(g,'ready_at_native_rally',e.object); e.reportedReady=true end
                counts[e.blueprint] = (counts[e.blueprint] or 0)+1
                table.insert(chosen,e.object); selected[e.object]=true
            else
                waitingHold = waitingHold + 1
            end
        end
    end
    if not g.lastReadiness or GetGameTick()-g.lastReadiness>=100 then
        g.lastReadiness=GetGameTick()
        local parts={}
        for _,t in ipairs(g.template) do table.insert(parts,t.blueprint .. ':' .. tostring(counts[t.blueprint] or 0) .. '/' .. tostring(t.count)) end
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' ready=' .. table.concat(parts,',') .. ' radius=' .. tostring(self:Radius(g)) .. ' waiting_hold=' .. tostring(waitingHold))
    end
    for bp, n in pairs(g.required) do if (counts[bp] or 0) < n then return end end
    -- Race guard: re-verify hold + cleanliness immediately before issuing.
    -- On manual race, unblock and release the offender, abort batch.
    for _, e in ipairs(g.units) do
        if selected[e.object] and not (e.blocked and queueClean(e.baseline,e.object)) then
            setBlocked(e.object,false); e.blocked=false
            local kept2={}
            for _, x in ipairs(g.units) do if x ~= e then table.insert(kept2,x) end end
            g.units=kept2; g.released=g.released+1
            self:Trace(g,'dispatch_aborted_queue_changed',e.object)
            return
        end
    end
    -- Unblock BEFORE clear/form so a partial native error cannot leak a block.
    -- Same-tick clear+form prevents inherited Patrol from starting.
    for _, u in ipairs(chosen) do setBlocked(u,false) end
    for _, e in ipairs(g.units) do if selected[e.object] then e.blocked=false end end
    -- Retire BEFORE native orders. On a partial error, never retry this batch.
    kept={}
    for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
    g.units=kept
    -- Chosen queues are verified inherited-only (baseline suffix). Clear is
    -- safe here: no manual orders present. Explicit release_move remains the
    -- only other clear path, by user request.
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
function Methods:Tick()
    for _, g in ipairs(self.groups) do
        local ok, err = pcall(function() self:TickGroup(g) end)
        if not ok then self:Fail(g, tostring(err)) end
    end
end
function Methods:Action(army, action, units, point, data)
    data=data or {}
    if type(units) ~= 'table' then return Msg('m06') end
    if action=='power' then
        if size(units)==1 and own(units[1],army) and factory(units[1]) then
            local rec=self.bindings[units[1]]
            if not rec or not rec.group.enabled then return self:Configure(army,units[1]) end
            self.current[army]=rec.group
        end
        local current=self.current[army]
        if not current or not current.enabled then return Msg('m07') end
        if current.fault then return Msg('fault',{current.fault}) end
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
    local g = self.current[army]
    if not g or not g.enabled then return Msg('m08') end
    if action == 'disable' then
        self:UnblockAll(g)
        g.enabled=false; g.units={}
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
        for _, e in ipairs(g.units) do
            if not selected[e.object] then table.insert(kept,e)
            elseif e.blocked then setBlocked(e.object,false); e.blocked=false end
        end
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
        if e.phase=='rally' and g.rally and distance(position(e.object),g.rally)<=metrics.radius^2 and e.blocked and queueClean(e.baseline,e.object) then metrics.arrived=metrics.arrived+1; pool.arrived=pool.arrived+1 end
    end
    metrics.missing={}; metrics.items={}
    for _,t in ipairs(g.template) do
        local pool=metrics.pool[t.blueprint] or {tracked=0,arrived=0}
        metrics.ready=metrics.ready+math.min(pool.arrived,t.count)
        if pool.arrived<t.count then table.insert(metrics.missing,{blueprint=t.blueprint,count=t.count-pool.arrived}) end
        table.insert(metrics.items,{blueprint=t.blueprint,count=pool.tracked,required=t.count,ready=pool.arrived})
    end
    metrics.reason=g.fault and 'fault' or g.paused and 'paused' or not g.rally and 'no_rally' or size(g.template)==0 and 'step_template' or size(self:Route(g))==0 and 'no_route' or metrics.ready<metrics.total and 'waiting_units' or 'dispatch_ready'
    return metrics
end
function Methods:Snapshot(army)
    local g=self.current[army]
    if not g then return {state='none',step='step_configure',route={},items={}} end
    local step='step_running'
    if not g.enabled then step='step_configure'
    elseif g.fault then step='step_fault'
    elseif not g.rally then step='step_rally'
    elseif size(g.template)==0 then step='step_template'
    elseif size(self:Route(g))==0 then step='step_route'
    elseif g.paused then step='step_start' end
    local out={id=g.id,state=not g.enabled and 'off' or g.fault and 'fault' or g.paused and 'paused' or 'running',
        step=step, fault=g.fault, faultFactory=g.faultFactory, faultRoot=g.faultRoot, factories=size(g.factories),sent=g.sent,released=g.released,skipped=g.skipped,
        formation=g.formation,radius=self:Radius(g),route={},items={},rally=nil,waiting_exit=0,waiting_distance=0}
    out.sharedRoute=self:Copy(g.route)
    out.plans=self:Copy(g.pendingPlans or g.plans); out.pending=g.pendingPlans~=nil
    out.planIndex=g.planIndex; out.planRepeat=g.planRepeat
    out.catalogue=own(g.root,g.army) and self:Catalogue(g) or {}; out.root=own(g.root,g.army) and position(g.root) or {0,0,0}
    out.entityId=g.root:GetEntityId(); out.height=(g.root:GetBlueprint().SizeY or 5)+2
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
    out.reason=g.fault and 'fault' or g.paused and 'paused' or not g.rally and 'no_rally' or size(g.template)==0 and 'step_template' or size(self:Route(g))==0 and 'no_route' or out.ready<out.total and 'waiting_units' or 'dispatch_ready'
    return out
end
function Methods:Counters(army)
    local counters={}
    for _,g in ipairs(self.groups) do
        if g.army==army and g.enabled and own(g.root,army) then
            local s=self:Metrics(g)
            s.id=g.id; s.entityId=g.root:GetEntityId(); s.root=position(g.root)
            s.height=(g.root:GetBlueprint().SizeY or 5)+2; s.planIndex=g.planIndex
            table.insert(counters,{id=s.id,entityId=s.entityId,root=s.root,height=s.height,arrived=s.arrived,total=s.total,planIndex=s.planIndex,reason=s.reason})
            if not g.lastCounter or GetGameTick()-g.lastCounter>=100 then
                g.lastCounter=GetGameTick()
                LOG('[PSG_PLAYTEST] group=' .. g.id .. ' count=' .. s.arrived .. '/' .. s.total .. ' ready=' .. s.ready .. ' tracked=' .. size(g.units) .. ' reason=' .. s.reason .. ' template=' .. g.planIndex .. ' waiting_ticks=' .. s.waitTicks)
                for bp,item in pairs(s.pool) do
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' blueprint=' .. bp .. ' tracked=' .. item.tracked .. ' arrived=' .. item.arrived .. ' required=' .. item.required .. ' missing=' .. math.max(0,item.required-item.arrived))
                end
                for _,item in ipairs(s.missing) do LOG('[PSG_PLAYTEST] group=' .. g.id .. ' missing_blueprint=' .. item.blueprint .. ' count=' .. item.count) end
            end
        end
    end
    return counters
end
function GetRuntime() return Runtime end
return Runtime
