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
local function ParseTemplate(template)
    local size = DenseSize(template)
    if not size or size == 0 then return nil end
    local required, order = {}, {}
    for _, entry in ipairs(template) do
        if type(entry) ~= 'table' or type(entry.blueprint) ~= 'string' or entry.blueprint == ''
            or not ValidCount(entry.count) or required[entry.blueprint] then return nil end
        required[entry.blueprint] = entry.count
        table.insert(order, entry.blueprint)
    end
    return required, order
end

local function Suspend(group, reason)
    if group and group.state ~= 'SUSPENDED' then
        group.state = 'SUSPENDED'
        group.reason = reason
        group.selection = nil
        group.templateChange = nil
        group.release = nil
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


-- Compare only the blueprint counts of a *snapshot candidate* with a supplied
-- template. Repeat may rotate the queue, and the engine may temporarily expose
-- incomplete data; neither result proves whether the player edited the queue.
-- This helper is informational and deliberately does not change model state.
function Core.CompareQueueCandidate(template, queue)
    local required, order = ParseTemplate(template)
    if not required then return nil, 'invalid_template' end
    local candidate, why = Core.CandidateFromQueue(queue)
    if not candidate then return nil, why end
    local observed, observedOrder = ParseTemplate(candidate)
    if not observed then return nil, 'invalid_candidate' end
    for _, blueprint in ipairs(order) do
        if observed[blueprint] ~= required[blueprint] then return false, 'different_counts_not_proof' end
    end
    for _, blueprint in ipairs(observedOrder) do
        if observed[blueprint] ~= required[blueprint] then return false, 'different_counts_not_proof' end
    end
    return true, 'same_counts_not_proof'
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
    local required, order = ParseTemplate(template)
    if not required then return false, 'invalid_template' end
    local group = { root = root, owner = owner, state = 'COLLECTING', reason = nil, paused = false,
        required = required, blueprintOrder = order, units = {}, buffer = {}, buffered = 0 }
    self.groups[root] = group
    self.bindings[root] = { root = root, owner = owner }
    return true, 'configured'
end


-- Pause affects selection in this model only. Observed construction continues
-- to be recorded; this does NOT pause or resume a factory in the game.
function Methods:Pause(root)
    if self.invalid then return false, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_unavailable' end
    if group.paused then return true, 'already_paused' end
    group.selection = nil
    group.templateChange = nil
    group.release = nil
    group.paused = true
    return true, 'paused_model_only'
end

function Methods:Resume(root)
    if self.invalid then return false, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_unavailable' end
    if not group.paused then return true, 'already_running' end
    group.templateChange = nil
    group.release = nil
    group.paused = false
    return true, 'resumed_model_only'
end

-- Experimental policy, not a gameplay/UI contract. A preview records the
-- requested template and exact number of old candidates; callers must show
-- this summary before explicit confirmation. There are still no engine orders.
function Methods:PrepareTemplateChange(root, template)
    if self.invalid then return nil, nil, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return nil, nil, 'group_unavailable' end
    if not group.paused then return nil, nil, 'pause_required' end
    -- A new request supersedes any earlier preview, even when it is invalid.
    group.templateChange = nil
    group.release = nil
    local required, order = ParseTemplate(template)
    if not required then return nil, nil, 'invalid_template' end
    -- Only tests whether any tracked build is pending; no selection by order.
    for _, start in pairs(self.starts) do
        if start.root == root then return nil, nil, 'build_in_progress' end
    end
    local size = DenseSize(group.buffer)
    if not size or group.buffered ~= size or self.bufferedCount < size then
        Suspend(group, 'buffer_inconsistent')
        return nil, nil, 'buffer_inconsistent'
    end
    local token = {}
    group.templateChange = { token = token, required = required, order = order, size = size }
    return token, { releasedCount = size }, 'preview_model_only'
end

-- This commits only model state after an explicit affirmative confirmation;
-- the token becomes stale after observed changes. It cannot validate unseen
-- engine state or prove that the UI actually showed the summary.
function Methods:ApplyTemplateChange(root, token, confirmed)
    if self.invalid then return false, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_unavailable' end
    if not group.paused then return false, 'pause_required' end
    if confirmed ~= true then return false, 'confirmation_required' end
    local change = group.templateChange
    if not change or not rawequal(change.token, token) then return false, 'template_change_stale' end
    for _, start in pairs(self.starts) do
        if start.root == root then group.templateChange = nil; return false, 'template_change_stale' end
    end
    local size = DenseSize(group.buffer)
    if not size or size ~= change.size or group.buffered ~= size or self.bufferedCount < size then
        Suspend(group, 'buffer_inconsistent')
        return false, 'buffer_inconsistent'
    end
    local found = {}
    for _, entry in ipairs(group.buffer) do
        if type(entry) ~= 'table' or not ValidId(entry.id) or not entry.active
            or group.units[entry.id] ~= entry or found[entry.id] then
            Suspend(group, 'buffer_inconsistent')
            return false, 'buffer_inconsistent'
        end
        found[entry.id] = true
    end
    for id, entry in pairs(group.units) do
        if type(entry) ~= 'table' or not found[id] or entry.id ~= id or not entry.active then
            Suspend(group, 'buffer_inconsistent')
            return false, 'buffer_inconsistent'
        end
    end
    for _, entry in ipairs(group.buffer) do entry.active = false end
    group.required, group.blueprintOrder = change.required, change.order
    group.units, group.buffer, group.buffered, group.selection = {}, {}, 0, nil
    group.templateChange = nil
    self.bufferedCount = self.bufferedCount - size
    return true, 'replaced_model_only', size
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
    target.templateChange = nil
    target.release = nil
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
    group.templateChange = nil
    group.release = nil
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
    group.templateChange = nil
    group.release = nil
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
    group.templateChange = nil
    group.release = nil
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


-- Model a player's explicit wish to withdraw selected tracked units. Selection
-- must be dense, unambiguous and belong to this group; it is NOT permission to
-- issue an engine order, and no order/action is represented by this API.
function Methods:PrepareRelease(root, ids)
    if self.invalid then return nil, nil, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return nil, nil, 'group_unavailable' end
    -- A new manual attempt invalidates any competing model handoff or previous
    -- release, even if the proposed selection is ultimately rejected.
    group.selection, group.templateChange, group.release = nil, nil, nil
    local n = DenseSize(ids)
    if not n or n == 0 then return nil, nil, 'invalid_selection' end
    local entries, copy, seen = {}, {}, {}
    for _, id in ipairs(ids) do
        if not ValidId(id) or seen[id] then return nil, nil, 'invalid_selection' end
        local entry = group.units[id]
        if not entry or not entry.active then return nil, nil, 'unit_not_in_group' end
        seen[id] = true
        table.insert(entries, entry)
        table.insert(copy, id)
    end
    local token = {}
    group.release = { token=token, entries=entries }
    return token, copy, 'release_prepared_model_only'
end

function Methods:CancelRelease(root, token)
    if self.invalid then return false, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_unavailable' end
    if not group.release or not rawequal(group.release.token, token) then return false, 'release_stale' end
    group.release = nil
    return true, 'release_cancelled_no_orders'
end

-- Removes the selected model entries as a single bookkeeping update after
-- revalidation; actual engine operations can still partially succeed/fail.
-- A future integration must NOT use this as proof a manual order was issued.
function Methods:CommitRelease(root, token)
    if self.invalid then return false, 'observation_invalid' end
    local group = self.groups[root]
    if not group or group.state ~= 'COLLECTING' then return false, 'group_unavailable' end
    local release = group.release
    if not release or not rawequal(release.token, token) then return false, 'release_stale' end
    local n, bufferSize = DenseSize(release.entries), DenseSize(group.buffer)
    if not n or n == 0 or not bufferSize or group.buffered ~= bufferSize or self.bufferedCount < bufferSize then
        Suspend(group, 'release_inconsistent'); return false, 'release_inconsistent'
    end
    local selected, seen, seenBuffer, remaining, found = {}, {}, {}, {}, 0
    for _, entry in ipairs(release.entries) do
        if type(entry) ~= 'table' or not ValidId(entry.id) or not entry.active
            or group.units[entry.id] ~= entry or selected[entry.id] then
            Suspend(group, 'release_inconsistent'); return false, 'release_inconsistent'
        end
        selected[entry.id] = entry
    end
    for _, entry in ipairs(group.buffer) do
        if type(entry) ~= 'table' or not ValidId(entry.id) or not entry.active
            or group.units[entry.id] ~= entry or seenBuffer[entry.id] then
            Suspend(group, 'release_inconsistent'); return false, 'release_inconsistent'
        end
        seenBuffer[entry.id] = true
        if selected[entry.id] then
            if selected[entry.id] ~= entry or seen[entry.id] then
                Suspend(group, 'release_inconsistent'); return false, 'release_inconsistent'
            end
            seen[entry.id] = true; found = found + 1
        else
            table.insert(remaining, entry)
        end
    end
    if found ~= n then Suspend(group, 'release_inconsistent'); return false, 'release_inconsistent' end
    for id, entry in pairs(group.units) do
        if not seenBuffer[id] or type(entry) ~= 'table' or entry.id ~= id then
            Suspend(group, 'release_inconsistent'); return false, 'release_inconsistent'
        end
    end
    for _, entry in ipairs(release.entries) do entry.active=false; group.units[entry.id]=nil end
    group.buffer = remaining
    group.buffered = group.buffered - found
    self.bufferedCount = self.bufferedCount - found
    group.release, group.selection, group.templateChange = nil, nil, nil
    return true, 'released_model_only_no_orders'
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
    if group.paused then return nil, nil, 'group_paused' end
    if group.release then return nil, nil, 'release_pending' end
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
    if group.paused then return false, 'group_paused' end
    local selection = group.selection
    if not selection or not rawequal(selection.token, token) then return false, 'selection_stale' end
    local selectionSize, bufferSize = DenseSize(selection.entries), DenseSize(group.buffer)
    if not selectionSize or selectionSize == 0 or not bufferSize or group.buffered ~= bufferSize
        or self.bufferedCount < bufferSize then
        Suspend(group, 'selection_inconsistent')
        return false, 'selection_inconsistent'
    end
    local selected, actual = {}, {}
    for _, entry in ipairs(selection.entries) do
        if type(entry) ~= 'table' or not ValidId(entry.id) or not entry.active
            or group.units[entry.id] ~= entry or selected[entry.id]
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
    local remaining, found, seenBuffer, foundCount = {}, {}, {}, 0
    for _, entry in ipairs(group.buffer) do
        if type(entry) ~= 'table' or not ValidId(entry.id) or not entry.active
            or group.units[entry.id] ~= entry or seenBuffer[entry.id] then
            Suspend(group, 'selection_inconsistent')
            return false, 'selection_inconsistent'
        end
        seenBuffer[entry.id] = true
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
    for id, entry in pairs(group.units) do
        if not seenBuffer[id] or type(entry) ~= 'table' or entry.id ~= id then
            Suspend(group, 'selection_inconsistent')
            return false, 'selection_inconsistent'
        end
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

-- FAF import() returns a module environment rather than this return value.
function GetCore() return Core end

return Core
