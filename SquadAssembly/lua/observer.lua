-- Experimental callback bridge. No hook installs this module in FAF.
-- Never issues orders. Callback pairing and a guard snapshot are NOT proof of
-- uninterrupted guard membership, readiness, authority, or engine identity.
local Observer = {}
local Methods = {}
Methods.__index = Methods

local function Read(unit)
    if not unit or unit.Dead then return nil end
    local id = unit:GetEntityId()
    local owner = unit:GetArmy()
    local bp = unit:GetBlueprint()
    if type(bp) ~= 'table' or type(bp.BlueprintId) ~= 'string' then return nil end
    return { id = id, owner = owner, blueprint = bp.BlueprintId }
end

function Observer.New(core, allUnitsCategory, onCollected)
    if onCollected ~= nil and type(onCollected) ~= 'function' then return nil, 'invalid_arguments' end
    if type(core) ~= 'table' or allUnitsCategory == nil then return nil, 'invalid_arguments' end
    return setmetatable({ core = core, category = allUnitsCategory, factories = {},
        roots = {}, pending = {}, invalid = false, onCollected = onCollected }, Methods)
end

function Methods:Invalidate(reason)
    self.invalid = true
    self.core:InvalidateObservation(reason)
    return false, reason
end

function Methods:GuardValid(record)
    local root = self.roots[record.root]
    if not root then return false end
    local r, f = Read(root.object), Read(record.object)
    if not r or not f or r.id ~= record.root or r.owner ~= root.owner or
        f.id ~= record.id or f.owner ~= root.owner then return false end
    if not rawequal(self.factories[record.root].object, root.object) then return false end
    if not rawequal(record.object, root.object) then
        if not rawequal(record.object:GetGuardedUnit(), root.object) then return false end
    else
        if root.object:GetGuardedUnit() ~= nil then return false end
    end
    return true
end

-- The owner and the selected factory are assumed to have been authorized by
-- a future sim-side entry point. Never call this from an unchecked UI request.
function Methods:Configure(factory, owner, template)
    if self.invalid then return false, 'observation_invalid' end
    local ok, result, reason = pcall(function()
        local f = Read(factory)
        if not f or f.owner ~= owner or factory:GetGuardedUnit() ~= nil then return false, 'invalid_root' end
        if self.factories[f.id] or self.roots[f.id] then return false, 'factory_already_registered' end
        local accepted, why = self.core:Configure(f.id, owner, template)
        if not accepted then return false, why end
        self.roots[f.id] = { object = factory, owner = owner }
        local rec = { object = factory, id = f.id, root = f.id }
        self.factories[f.id] = rec
        return self:Install(rec)
    end)
    if not ok then return self:Invalidate('configure_error') end
    return result, reason
end

-- Only explicitly supplied, directly guarding factories are considered; no
-- world scan, automatic enrollment, chain traversal or guard orders are used.
function Methods:Bind(rootId, factory)
    if self.invalid then return false, 'observation_invalid' end
    local ok, result, reason = pcall(function()
        local root = self.roots[rootId]
        local f = Read(factory)
        if not root or not f or f.owner ~= root.owner then return false, 'invalid_factory' end
        local prior = self.factories[f.id]
        if prior then
            if not rawequal(prior.object, factory) then return self:Invalidate('factory_identity_ambiguous') end
            if prior.root == rootId then return true, 'already_registered' end
            self.core:InvalidateGroup(prior.root, 'factory_reassigned')
            self.core:InvalidateGroup(rootId, 'factory_reassigned')
            return false, 'factory_reassigned'
        end
        local rec = { object = factory, id = f.id, root = rootId }
        if not self:GuardValid(rec) then return false, 'guard_not_verified' end
        local accepted, why = self.core:BindFactory(rootId, f.id, f.owner)
        if not accepted then return false, why end
        self.factories[f.id] = rec
        return self:Install(rec)
    end)
    if not ok then return self:Invalidate('binding_error') end
    return result, reason
end

function Methods:Install(rec)
    -- Registration may partially succeed. In that case all observation is
    -- invalidated; stale callbacks are inert because self.invalid is set.
    local function event(kind, factory, unit)
        if self.invalid then return end
        local ok = pcall(function() self:Event(kind, rec, factory, unit) end)
        if not ok then self:Invalidate('callback_error') end
    end
    rec.object:AddOnStartBuildCallback(function(f, u) event('start', f, u) end)
    rec.object:AddOnUnitBuiltCallback(function(f, u) event('built', f, u) end, self.category)
    rec.object:AddUnitCallback(function(f) event('removed', f, nil) end, 'OnKilled')
    rec.object:AddUnitCallback(function(f) event('removed', f, nil) end, 'OnCaptured')
    rec.object:AddUnitCallback(function(f) event('removed', f, nil) end, 'OnGiven')
    rec.object:AddUnitCallback(function(f) event('failed', f, nil) end, 'OnFailedToBuild')
    return true, 'observing_not_ready'
end

function Methods:Event(kind, rec, factory, unit)
    if not rawequal(factory, rec.object) then return self:Invalidate('callback_factory_ambiguous') end
    if kind == 'removed' or kind == 'failed' then
        self.core:InvalidateGroup(rec.root, kind == 'removed' and 'factory_removed' or 'build_failed')
        return false, kind
    end
    if not self:GuardValid(rec) then
        self.core:InvalidateGroup(rec.root, 'factory_or_guard_changed')
        return false, 'factory_or_guard_changed'
    end
    local data = Read(unit)
    if not data then
        self.core:InvalidateGroup(rec.root, 'unit_unknown')
        return false, 'unit_unknown'
    end
    if kind == 'start' then
        local accepted, why = self.core:OnStart(rec.id, data.id, data.owner, data.blueprint, true)
        if accepted then self.pending[data.id] = { object = unit, factory = rec.id } end
        return accepted, why
    end
    if kind ~= 'built' then return self:Invalidate('unknown_callback') end
    local pending = self.pending[data.id]
    if not pending or not rawequal(pending.object, unit) or pending.factory ~= rec.id then
        self.core:InvalidateGroup(rec.root, 'unit_identity_unknown')
        -- The ID could also belong to a pending unit in another group.
        if pending and self.factories[pending.factory] then
            self.core:InvalidateGroup(self.factories[pending.factory].root, 'unit_identity_unknown')
        end
        return false, 'unit_identity_unknown'
    end
    local fraction = unit:GetFractionComplete()
    local accepted, why = self.core:OnBuilt(rec.id, data.id, data.owner, data.blueprint, fraction, true)
    if accepted then
        self.pending[data.id] = nil
        -- Give the orchestrator the *same* object that was paired at start.
        -- An exception is caught by the outer callback wrapper, invalidating
        -- observation instead of leaving an apparently complete tracking set.
        -- This notification does not establish roll-off or guard continuity.
        if why == 'collected_not_ready' then
            self:WatchCollected(rec.root, data.id, unit)
            if self.onCollected then
                self.onCollected(rec.root, data.id, unit, data.blueprint)
            end
        end
    end
    return accepted, why
end

-- Only bookkeeping: loss of a buffered candidate must cancel any outstanding
-- selection/release and leave the remaining units waiting for a replacement.
-- Keep the exact callback object; death/transfer may already have changed its
-- owner or made Read() unavailable. Never resolve an ID to a different object.
function Methods:WatchCollected(rootId, id, unit)
    local retired = false
    local function lost(object)
        if self.invalid or retired then return end
        local ok = pcall(function()
            if not rawequal(object, unit) then
                self:Invalidate('candidate_callback_ambiguous')
                return
            end
            local removed, why = self.core:RemoveUnit(rootId, id)
            if not removed and why ~= 'not_collected' then
                self:Invalidate('candidate_removal_failed')
                return
            end
            -- not_collected includes a candidate already released/committed.
            -- A late lifecycle notification must not affect its former group.
            retired = true
        end)
        if not ok then self:Invalidate('candidate_callback_error') end
    end
    -- Partial registration failure propagates to the outer event wrapper,
    -- making even already-installed callbacks inert through self.invalid.
    unit:AddUnitCallback(lost, 'OnKilled')
    unit:AddUnitCallback(lost, 'OnCaptured')
    unit:AddUnitCallback(lost, 'OnGiven')
end

-- Explicit audit is a snapshot, not a proof of guard continuity between audits.
function Methods:Audit(rootId)
    if self.invalid then return false, 'observation_invalid' end
    if not self.roots[rootId] then return false, 'invalid_root' end
    local ok, valid = pcall(function()
        for _, rec in pairs(self.factories) do
            if rec.root == rootId and not self:GuardValid(rec) then return false end
        end
        return true
    end)
    if not ok or not valid then
        self.core:InvalidateGroup(rootId, 'factory_or_guard_changed')
        return false, 'factory_or_guard_changed'
    end
    return true, 'snapshot_only'
end

-- FAF import exposes the module environment, not this chunk return value.
function GetObserver() return Observer end
return Observer
