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
        if not g.required[bp] then return end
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
function Methods:Configure(army, f)
    if not own(f, army) or not factory(f) or f:GetGuardedUnit() then
        return Msg('m01')
    end
    local prior = self.bindings[f]
    if prior and prior.group.enabled then
        self.current[army] = prior.group
        return Msg('opened',{prior.group.id})
    end
    if not f:IsPaused() then return Msg('m02') end
    local template = candidate(queue(f))
    if not template then return Msg('m03') end
    if self.nextId >= 256 then return Msg('m04') end
    self.nextId = self.nextId + 1
    local g = {id=self.nextId, army=army, root=f, enabled=true, paused=true,
        required={}, template=template, units={}, factories={}, route={},
        sent=0, released=0, skipped=0, formation='GrowthFormation'}
    for _, e in ipairs(template) do g.required[e.blueprint] = e.count end
    local native=f:GetRallyPoint()
    if native then g.rally=checkedPoint(native) end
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
    local n=0
    for _,entry in ipairs(g.template) do n=n+entry.count end
    return math.min(48,math.max(24,10+math.sqrt(n)*3))
end
function Methods:TickGroup(g)
    if not g.enabled or g.fault then return end
    for _, rec in ipairs(g.factories) do
        if not self:GuardValid(rec) then self:Fail(g, 'factory_or_guard_changed'); return end
    end
    if g.rally then
        local native=g.root:GetRallyPoint()
        if not native or distance(native,g.rally)>1 then self:Fail(g,'factory_rally_changed'); return end
    end
    local kept = {}
    for _, e in ipairs(g.units) do
        local u = e.object
        local keep = own(u, g.army) and u:GetFractionComplete() == 1
        if keep and g.rally then
            if e.phase=='exit' and GetGameTick()-e.tick>=20 and not u:IsUnitState('Attached')
                and distance(position(u),position(e.producer))>=36 and rallyQueue(u,g.rally) then
                e.phase='rally'; e.rally={g.rally[1],g.rally[2],g.rally[3]}
                self:Trace(g,'native_rally_tracking',u)
            elseif e.phase=='rally' and not rallyQueue(u,e.rally) then
                keep=false; g.released=g.released+1
                self:Trace(g,'external_queue_released',u)
            end
            if keep and GetGameTick()-e.tick>1800 and distance(position(u),g.rally)>self:Radius(g)^2 then
                keep=false; g.released=g.released+1
                self:Trace(g,'native_rally_timeout',u)
            end
        end
        if keep then table.insert(kept,e) end
    end
    g.units = kept
    if g.paused or not g.rally or size(g.route) == 0 then return end
    local counts, chosen, selected = {}, {}, {}
    for _, e in ipairs(g.units) do
        if e.phase == 'rally' and distance(position(e.object),g.rally) <= self:Radius(g)^2
            and rallyQueue(e.object,g.rally) and (counts[e.blueprint] or 0) < g.required[e.blueprint] then
            if not e.reportedReady then self:Trace(g,'ready_at_native_rally',e.object); e.reportedReady=true end
            counts[e.blueprint] = (counts[e.blueprint] or 0)+1
            table.insert(chosen,e.object); selected[e.object]=true
        end
    end
    if not g.lastReadiness or GetGameTick()-g.lastReadiness>=100 then
        g.lastReadiness=GetGameTick()
        local parts={}
        for _,t in ipairs(g.template) do table.insert(parts,t.blueprint .. ':' .. tostring(counts[t.blueprint] or 0) .. '/' .. tostring(t.count)) end
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' ready=' .. table.concat(parts,',') .. ' radius=' .. tostring(self:Radius(g)))
    end
    for bp, n in pairs(g.required) do if (counts[bp] or 0) < n then return end end
    -- Retire BEFORE native orders. On a partial error, never retry this batch.
    kept={}
    for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
    g.units=kept
    -- Only verified empty/native-rally queues were admitted. Retired before
    -- clearing the remaining approach so congestion cannot block departure.
    IssueClearCommands(chosen)
    for _, step in ipairs(g.route) do
        if step.action == 'patrol' then IssueFormPatrol(chosen,step.position,g.formation,0)
        else IssueFormMove(chosen,step.position,g.formation,0) end
    end
    g.sent = g.sent+1
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' submitted_batch=' .. tostring(g.sent)
        .. ' units=' .. tostring(size(chosen)))
end
function Methods:Tick()
    for _, g in ipairs(self.groups) do
        local ok, err = pcall(function() self:TickGroup(g) end)
        if not ok then self:Fail(g, tostring(err)) end
    end
end
function Methods:Action(army, action, units, point)
    if type(units) ~= 'table' then return Msg('m06') end
    if action == 'configure' then
        if size(units) ~= 1 then return Msg('m07') end
        return self:Configure(army,units[1])
    end
    local g = self.current[army]
    if not g or not g.enabled then return Msg('m08') end
    if action == 'disable' then
        g.enabled=false; g.units={}
        for _, rec in ipairs(g.factories) do rec.pending=nil end
        return Msg('m09')
    end
    if g.fault then return Msg('fault',{g.fault}) end
    if action == 'toggle' then
        if not g.rally then return Msg('m10') end
        if size(g.route)==0 then return Msg('m11') end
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
        if not g.paused then return Msg('m18') end
        local p=checkedPoint(point)
        if not p then return Msg('m19') end
        if action=='rally' then
            -- First rally can be supplied after production started: exit-phase
            -- candidates have received no orders from us. Do not relocate units
            -- already tracked at an established native rally.
            for _,e in ipairs(g.units) do
                if e.phase~='exit' then return Msg('m20') end
            end
            -- Native factory rally only: no extra Move to produced units.
            IssueClearFactoryCommands({g.root})
            IssueFactoryRallyPoint({g.root},p)
            g.rally=p
            self:Trace(g,'factory_rally_set',g.root)
        else
            if size(g.route)>=32 then return Msg('m21') end
            if action=='move' then
                for _,step in ipairs(g.route) do if step.action=='patrol' then return Msg('m22') end end
            end
            table.insert(g.route,{action=action,position=p})
        end
        return Msg('point_set',{action,p[1],p[3]})
    elseif action == 'clear' then
        if not g.paused then return Msg('m23') end
        g.route={}; return Msg('m24')
    elseif action == 'formation' then
        if not g.paused then return Msg('m25') end
        g.formation = g.formation=='GrowthFormation' and 'AttackFormation' or 'GrowthFormation'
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
function Methods:Snapshot(army)
    local g=self.current[army]
    if not g then return {state='none',step='step_configure',route={},items={}} end
    local step='step_running'
    if not g.enabled then step='step_configure'
    elseif g.fault then step='step_fault'
    elseif not g.rally then step='step_rally'
    elseif size(g.route)==0 then step='step_route'
    elseif g.paused then step='step_start' end
    local out={id=g.id,state=not g.enabled and 'off' or g.fault and 'fault' or g.paused and 'paused' or 'running',
        step=step, fault=g.fault, factories=size(g.factories),sent=g.sent,released=g.released,skipped=g.skipped,
        formation=g.formation,radius=self:Radius(g),route={},items={},rally=nil,waiting_exit=0,waiting_distance=0}
    if g.enabled then
        if g.rally then out.rally={g.rally[1],g.rally[2],g.rally[3]} end
        for _,r in ipairs(g.route) do table.insert(out.route,{action=r.action,position={r.position[1],r.position[2],r.position[3]}}) end
    end
    for _,t in ipairs(g.template) do
        local n,ready=0,0
        for _,e in ipairs(g.units) do
            if e.blueprint==t.blueprint then
                n=n+1
                if e.phase=='rally' and g.rally and distance(position(e.object),g.rally)<=out.radius^2
                    and rallyQueue(e.object,g.rally) then ready=ready+1 end
            end
        end
        table.insert(out.items,{blueprint=t.blueprint,count=n,required=t.count,ready=ready})
    end
    return out
end
function GetRuntime() return Runtime end
return Runtime
