-- Experimental order-handoff state machine. This file is NOT wired to FAF.
-- All evidence and results below are assertions by the caller, not verified
-- engine state. Never use this as authority to issue real gameplay orders.
local Plan = {}
local Methods = {}
Methods.__index = Methods
local function Dense(t)
    if type(t) ~= 'table' then return nil end
    local n = table.getn(t)
    local seen = 0
    for k, _ in pairs(t) do
        if type(k) ~= 'number' or k ~= math.floor(k) or k < 1 or k > n then return nil end
        seen = seen + 1
    end
    if seen ~= n then return nil end
    return n
end
local function Id(id)
    return (type(id) == 'string' and id ~= '') or
        (type(id) == 'number' and id == id and id > 0 and id == math.floor(id))
end
local function Number(n)
    return type(n) == 'number' and n == n and n > -1000000 and n < 1000000
end
local function Point(p)
    return Dense(p) == 3 and Number(p[1]) and Number(p[2]) and Number(p[3])
end
local function CopyPoint(p) return {p[1], p[2], p[3]} end

-- Configuration is copied; unsupported actions or malformed input are refused.
-- Limits bound this experimental payload, not the number of factories.
function Plan.New(ids, rally, route, formation)
    local n, r = Dense(ids), Dense(route)
    if not n or n < 1 or n > 1000 or not r or r < 1 or r > 100 or not Point(rally)
        or type(formation) ~= 'string' or formation == '' or string.len(formation) > 64 then
        return nil, 'invalid_plan'
    end
    local units, unique, steps = {}, {}, {}
    for _, id in ipairs(ids) do
        if not Id(id) or unique[id] then return nil, 'invalid_units' end
        unique[id] = true; table.insert(units, id)
    end
    for _, step in ipairs(route) do
        if type(step) ~= 'table' or (step.action ~= 'move' and step.action ~= 'patrol')
            or not Point(step.position) then return nil, 'invalid_route' end
        table.insert(steps, { action=step.action, position=CopyPoint(step.position) })
    end
    return setmetatable({ state='WAITING', units=units, rally=CopyPoint(rally),
        route=steps, formation=formation, token=nil }, Methods), 'model_only'
end

-- Caller-supplied attestations must ALL be exact true. They are not proof of
-- provenance, roll-off, ownership, pathing, command source or authorization.
function Methods:Prepare(evidence)
    if self.state ~= 'WAITING' then return nil, nil, 'not_waiting' end
    if type(evidence) ~= 'table' or evidence.origin ~= true or evidence.authorized ~= true
        or evidence.ready ~= true or evidence.at_rally ~= true or evidence.orders_safe ~= true then
        return nil, nil, 'evidence_incomplete'
    end
    local token, payload = {}, { units={}, route={}, formation=self.formation }
    for _, id in ipairs(self.units) do table.insert(payload.units, id) end
    for _, step in ipairs(self.route) do
        table.insert(payload.route, { action=step.action, position=CopyPoint(step.position) })
    end
    self.token, self.state = token, 'PREPARED'
    return token, payload, 'prepared_model_only'
end
function Methods:Cancel(token)
    if self.state ~= 'PREPARED' or not rawequal(self.token, token) then return false, 'stale' end
    self.state, self.token = 'WAITING', nil
    return true, 'cancelled_no_orders'
end
-- A caller must mark the operation in flight BEFORE touching the engine.
-- After that, even an exception or lost response cannot permit automatic retry.
function Methods:Begin(token)
    if self.state ~= 'PREPARED' or not rawequal(self.token, token) then return false, 'stale' end
    self.state = 'IN_FLIGHT'
    return true, 'in_flight_no_orders'
end
function Methods:Resolve(token, result)
    if self.state ~= 'IN_FLIGHT' or not rawequal(self.token, token) then return false, 'stale' end
    self.token = nil
    if result == 'accepted_all' then
        self.state = 'RELEASED'
        return true, 'released_model_only'
    end
    -- Partial success, errors, invalid outcomes and unknown results all need
    -- external reconciliation; no retry or gameplay cleanup is performed here.
    self.state = 'UNCERTAIN'
    return false, 'manual_reconciliation_required'
end
function GetDispatchPlan() return Plan end
return Plan
