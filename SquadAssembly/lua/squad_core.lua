-- Experimental pure bookkeeping model; not a FAF hook and never issues orders.
-- The caller MUST validate permissions and origin in sim. This module cannot
-- establish Guard history, engine identity, physical readiness or user intent.
local Core = {}
local Methods = {}
Methods.__index = Methods

local function ValidId(value)
    if type(value) == 'string' then return value ~= '' end
    return type(value) == 'number' and value == value and value >= 0 and value - value == 0 and math.floor(value) == value
end
local function ValidCount(value)
    return type(value) == 'number' and value == value and value > 0 and value - value == 0 and math.floor(value) == value
end
local function DenseSize(value)
    if type(value) ~= 'table' then return nil end
    local size = table.getn(value)
    local actual = 0
    for key in pairs(value) do
        if type(key) ~= 'number' or key < 1 or key ~= key or math.floor(key) ~= key or key > size then return nil end
        actual = actual + 1
    end
    if actual ~= size then return nil end
    return size
end
local function Suspend(group, reason)
    if group and group.state ~= 'SUSPENDED' then
        group.state = 'SUSPENDED'
        group.reason = reason
        group.selection = nil
    end
end

-- Builds a *candidate* template, not a proof that a live repeat queue is full.
-- Only plain, sequential, individually represented BuildFactory entries are
-- accepted. Unsupported/missing data fail closed instead of being dropped.
function Core.CandidateFromQueue(queue)
    if type(queue) ~= 'table' then return nil, 'queue_unavailable' end
    local size = DenseSize(queue)
    if not size then return nil, 'unsupported_queue_shape' end
    if size == 0 then return nil, 'queue_empty' end
    local list, index = {}, {}
    for i = 1, size do
        local entry = queue[i]
        if type(entry) ~= 'table' or entry.commandType ~= 7 or type(entry.blueprintId) ~= 'string' or entry.blueprintId == '' then
            return nil, 'unsupported_queue_entry'
        end
        local pos = index[entry.blueprintId]
        if pos then list[pos].count = list[pos].count + 1
        else
            table.insert(list, { blueprint = entry.blueprintId, count = 1 })
            index[entry.blueprintId] = table.getn(list)
        end
    end
    return list, 'candidate_requires_confirmation'
end

-- Limits are explicit memory budgets, never a cap on assistants or on team size.
-- Overflow invalidates observation; a new observation session is required.
function Core.New(limits)
    if type(limits) ~= 'table' or not ValidCount(limits.maxTrackedUnits) or not ValidCount(limits.maxBufferedUnits) then
        return nil, 'invalid_limits'
    end
    return setmetatable({ groups = {}, bindings = {}, starts = {}, seen = {},
        trackedCount = 0, bufferedCount = 0, sequence = 0,
        limits = { maxTrackedUnits = limits.maxTrackedUnits, maxBufferedUnits = limits.maxBufferedUnits },
        invalid = false }, Methods)
end

function Methods:Configure(root, owner, template)
    if self.invalid then return false, 'observation_invalid' end
    local size = DenseSize(template)
    if not ValidId(root) or not ValidId(owner) or not size or size == 0 then
        return false, 'invalid_configuration'
    end
    if self.groups[root] or self.bindings[root] then return false, 'root_busy' end
    local required, order = {}, {}
    for _, entry in ipairs(template) do
        if type(entry) ~= 'table' or type(entry.blueprint) ~= 'string' or entry.blueprint == '' or not ValidCount(entry.count) or required[entry.blueprint] then
            return false, 'invalid_template'
        end
        required[entry.blueprint] = entry.count
        table.insert(order, entry.blueprint)
    end
    local group = { root = root, owner = owner, state = 'COLLECTING', reason = nil,
        required = required, blueprintOrder = order, units = {}, buffer = {}, buffered = 0 }
    self.groups[root] = group
    self.bindings[root] = { root = root, owner = owner }
    return true, 'configured'
end

-- Binding is an input from a future trusted sim adapter; no map scan, no Guard
-- command or permission decision is performed here. A reassignment invalidates
-- both groups rather than silently migrating production.
function Methods:BindFactory(root, factory, owner)
    if self.invalid then return false, 'observation_invalid' end
    local target = self.groups[root]
    if not target or not ValidId(factory) or owner ~= target.owner then return false, 'invalid_binding' end
    if target.state ~= 'COLLECTING' then return false, 'group_suspended' end
    local prior = self.bindings[factory]
    if prior then
        if prior.root == root and prior.owner == owner then return true, 'already_bound' end
        Suspend(self.groups[prior.root], 'factory_reassigned')
        Suspend(target, 'factory_reassigned')
        return false, 'factory_reassigned'
    end
    if self.groups[factory] then return false, 'factory_is_other_root' end
    target.selection = nil
    self.bindings[factory] = { root = root, owner = owner }
    return true, 'bound'
end

function Methods:InvalidateGroup(root, reason)
    local group = self.groups[root]
    if not group or type(reason) ~= 'string' or reason == '' then return false, 'invalid_group' end
    Suspend(group, reason)
    return true, 'suspended'
end

function Methods:InvalidateObservation(reason)
    if type(reason) ~= 'string' or reason == '' then return false, 'invalid_reason' end
    self.invalid = reason
    -- Iteration is used only to set the same suspended state, not for selection.
    for _, group in pairs(self.groups) do Suspend(group, reason) end
    return true, 'observation_invalid'
end

-- `originVerified` is an explicit attestation supplied by the adapter, NOT proof
-- of engine provenance; the adapter must itself be validated before game use.
function Methods:OnStart(factory, unit, owner, blueprint, originVerified)
    if self.invalid then return false, 'observation_invalid' end
    local binding = self.bindings[factory]
    if not binding then return false, 'factory_not_bound' end
    local group = self.groups[binding.root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_suspended' end
    if originVerified ~= true or owner ~= binding.owner or not ValidId(unit) or type(blueprint) ~= 'string' or blueprint == '' then
        Suspend(group, 'origin_unknown')
        return false, 'origin_unknown'
    end
    local existing = self.starts[unit] or self.seen[unit]
    if existing then
        -- An ID seen again may be a delayed duplicate OR a reused ID. Do not
        -- guess; the adapter must handle a verified duplicate before calling us.
        Suspend(group, 'identity_ambiguous')
        Suspend(self.groups[existing.root], 'identity_ambiguous')
        return false, 'identity_ambiguous'
    end
    if self.trackedCount >= self.limits.maxTrackedUnits then
        self:InvalidateObservation('tracked_budget_exceeded')
        return false, 'tracked_budget_exceeded'
    end
    group.selection = nil
    self.sequence = self.sequence + 1
    self.trackedCount = self.trackedCount + 1
    self.starts[unit] = { factory = factory, root = binding.root, owner = owner, blueprint = blueprint, seq = self.sequence }
    return true, 'started'
end

function Methods:OnBuilt(factory, unit, owner, blueprint, fraction, originVerified)
    if self.invalid then return false, 'observation_invalid' end
    local binding = self.bindings[factory]
    local start = self.starts[unit]
    local group = start and self.groups[start.root] or (binding and self.groups[binding.root])
    if not group then return false, 'factory_or_start_unknown' end
    -- A completion attributed to another group is ambiguous even when the
    -- original group was already suspended. Do not let the other continue.
    if start and binding and start.root ~= binding.root then
        Suspend(group, 'origin_unknown')
        Suspend(self.groups[binding.root], 'origin_unknown')
        return false, 'origin_unknown'
    end
    if group.state ~= 'COLLECTING' then return false, 'group_suspended' end
    group.selection = nil
    if not start or not binding or binding.root ~= start.root or factory ~= start.factory or
        owner ~= start.owner or blueprint ~= start.blueprint or originVerified ~= true then
        Suspend(group, 'origin_unknown')
        if binding then Suspend(self.groups[binding.root], 'origin_unknown') end
        return false, 'origin_unknown'
    end
    if type(fraction) ~= 'number' or fraction ~= fraction or fraction < 0 or fraction > 1 then
        Suspend(group, 'completion_unknown')
        return false, 'completion_unknown'
    end
    if fraction == 1 and group.required[blueprint] and self.bufferedCount >= self.limits.maxBufferedUnits then
        self:InvalidateObservation('buffer_budget_exceeded')
        return false, 'buffer_budget_exceeded'
    end
    self.starts[unit] = nil
    self.seen[unit] = start -- preserve the tombstone, including unneeded units
    if fraction < 1 then return true, 'incomplete_not_collected' end
    if not group.required[blueprint] then return true, 'outside_template_not_collected' end
    self.sequence = self.sequence + 1
    local entry = { id = unit, factory = factory, blueprint = blueprint, seq = self.sequence, active = true }
    group.units[unit] = entry
    table.insert(group.buffer, entry)
    group.buffered = group.buffered + 1
    self.bufferedCount = self.bufferedCount + 1
    return true, 'collected_not_ready'
end

-- Idempotent duplicate completions are intentionally not assumed safe: the
-- caller must distinguish genuine duplicates from a reused entity ID.
function Methods:RemoveUnit(root, unit)
    local group = self.groups[root]
    if not group then return false, 'invalid_group' end
    local entry = group.units[unit]
    if not entry then return false, 'not_collected' end
    group.selection = nil
    entry.active = false
    for i = 1, table.getn(group.buffer) do
        if group.buffer[i] == entry then
            table.remove(group.buffer, i)
            break
        end
    end
    group.units[unit] = nil
    group.buffered = group.buffered - 1
    self.bufferedCount = self.bufferedCount - 1
    return true, 'removed_without_orders'
end

-- Returns candidate IDs in completion order only. It does not mark the set as
-- physically ready, send orders, reserve it, or enable dispatch.
function Methods:Preview(root)
    if self.invalid then return nil, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return nil, 'group_unavailable' end
    local needed = {}
    for _, bp in ipairs(group.blueprintOrder) do needed[bp] = group.required[bp] end
    local result = {}
    for _, entry in ipairs(group.buffer) do
        if entry.active and needed[entry.blueprint] and needed[entry.blueprint] > 0 then
            table.insert(result, entry.id)
            needed[entry.blueprint] = needed[entry.blueprint] - 1
        end
    end
    for _, bp in ipairs(group.blueprintOrder) do
        if needed[bp] > 0 then return nil, 'composition_incomplete' end
    end
    return result, 'composition_only_not_ready'
end

-- A bookkeeping-only transaction. The opaque token is valid for this model,
-- this group and this selection only. No readiness or authorization is implied.
function Methods:ReserveSelection(root)
    if self.invalid then return nil, nil, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return nil, nil, 'group_unavailable' end
    if group.selection then return nil, nil, 'selection_pending' end
    local ids, reason = self:Preview(root)
    if not ids then return nil, nil, reason end
    local token, entries = {}, {}
    for _, id in ipairs(ids) do
        local entry = group.units[id]
        if not entry or not entry.active then
            Suspend(group, 'selection_inconsistent')
            return nil, nil, 'selection_inconsistent'
        end
        table.insert(entries, entry)
    end
    group.selection = { token = token, entries = entries }
    return token, ids, 'reserved_model_only'
end

function Methods:CancelSelection(root, token)
    if self.invalid then return false, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_unavailable' end
    if not group.selection or not rawequal(group.selection.token, token) then return false, 'selection_stale' end
    group.selection = nil
    return true, 'cancelled_without_orders'
end

-- Simulates a successful handoff by removing exactly the selected entries
-- from bookkeeping. This is NOT a dispatch, an authorization, a live validity
-- check or an atomic transaction with the engine. No gameplay orders are made.
function Methods:CommitSelection(root, token)
    if self.invalid then return false, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_unavailable' end
    local selection = group.selection
    if not selection or not rawequal(selection.token, token) then return false, 'selection_stale' end
    local selectionSize, bufferSize = DenseSize(selection.entries), DenseSize(group.buffer)
    if not selectionSize or selectionSize == 0 or not bufferSize or group.buffered ~= bufferSize
        or self.bufferedCount < selectionSize then
        Suspend(group, 'selection_inconsistent')
        return false, 'selection_inconsistent'
    end
    local selected, actual = {}, {}
    for _, entry in ipairs(selection.entries) do
        if not entry.active or group.units[entry.id] ~= entry or selected[entry.id]
            or not group.required[entry.blueprint] then
            Suspend(group, 'selection_inconsistent')
            return false, 'selection_inconsistent'
        end
        selected[entry.id] = entry
        actual[entry.blueprint] = (actual[entry.blueprint] or 0) + 1
    end
    for _, blueprint in ipairs(group.blueprintOrder) do
        if actual[blueprint] ~= group.required[blueprint] then
            Suspend(group, 'selection_inconsistent')
            return false, 'selection_inconsistent'
        end
    end
    -- Validate full buffer membership before mutating anything, including the
    -- absence of duplicate references. Never silently accept partial state.
    local remaining, found, foundCount = {}, {}, 0
    for _, entry in ipairs(group.buffer) do
        if selected[entry.id] then
            if selected[entry.id] ~= entry or found[entry.id] then
                Suspend(group, 'selection_inconsistent')
                return false, 'selection_inconsistent'
            end
            found[entry.id] = true
            foundCount = foundCount + 1
        else
            table.insert(remaining, entry)
        end
    end
    if foundCount ~= selectionSize then
        Suspend(group, 'selection_inconsistent')
        return false, 'selection_inconsistent'
    end
    for _, entry in ipairs(selection.entries) do
        entry.active = false
        group.units[entry.id] = nil
    end
    group.buffer = remaining
    group.buffered = group.buffered - foundCount
    self.bufferedCount = self.bufferedCount - foundCount
    group.selection = nil
    return true, 'committed_model_only_no_orders'
end

return Core
