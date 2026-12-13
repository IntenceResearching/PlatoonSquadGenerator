-- Experimental SIM-side route executor. NOT installed by the preview hook.
-- It never scans for units. The caller must provide a trusted exact-id lookup,
-- full authorization, continuous membership / identity tracking, roll-off and
-- manual-order safety. None of those guarantees is established by this file.
-- Issuing a Lua command without an exception is NOT proof of game acceptance.
local Executor = {}

-- Inputs: core selection transaction, a Plan object, and a backend containing
-- resolve(id), validate(unit,id), move(units,pos,formation,angle), patrol(...).
-- `validate` must return true only after all provenance/permission/readiness
-- checks. There must be no yield between validation and command invocation.
-- Commands append; this layer deliberately never clears existing orders.
function Executor.Dispatch(core, root, plan, evidence, backend, angle)
    if type(core) ~= 'table' or type(plan) ~= 'table' or type(backend) ~= 'table'
        or type(backend.resolve) ~= 'function' or type(backend.validate) ~= 'function'
        or type(backend.move) ~= 'function' or type(backend.patrol) ~= 'function'
        or type(angle) ~= 'number' or angle ~= angle or angle < -360 or angle > 360 then
        return false, 'invalid_executor_input'
    end
    local reservation, ids, reason = core:ReserveSelection(root)
    if not reservation then return false, reason end
    local token, payload, why = plan:Prepare(evidence)
    if not token then core:CancelSelection(root, reservation); return false, why end
    local units, seenObjects = {}, {}
    local ok, valid = pcall(function()
        if table.getn(ids) ~= table.getn(payload.units) then return false end
        for i, id in ipairs(ids) do
            if payload.units[i] ~= id then return false end
            local unit = backend.resolve(id)
            if not unit or seenObjects[unit] or backend.validate(unit, id) ~= true then return false end
            seenObjects[unit] = true
            table.insert(units, unit)
        end
        return true
    end)
    if not ok or not valid then
        plan:Cancel(token); core:CancelSelection(root, reservation)
        return false, 'preflight_failed_no_orders'
    end
    -- Consume model selection before touching engine, preventing replay even if
    -- engine behavior is partial or uncertain. This is not engine atomicity.
    local committed, commitWhy = core:CommitSelection(root, reservation)
    if not committed then plan:Cancel(token); return false, commitWhy end
    local begun = plan:Begin(token)
    if not begun then
        core:InvalidateGroup(root, 'dispatch_transaction_failed')
        return false, 'dispatch_transaction_failed'
    end
    local issued = pcall(function()
        for _, step in ipairs(payload.route) do
            local fn = step.action == 'move' and backend.move or backend.patrol
            fn(units, step.position, payload.formation, angle)
        end
    end)
    -- The native command calls do not prove that all units accepted their
    -- orders; even a clean return is necessarily an unconfirmed handoff.
    plan:Resolve(token, 'unknown')
    core:InvalidateGroup(root, 'dispatch_outcome_unknown')
    if not issued then return false, 'dispatch_error_reconciliation_required' end
    return false, 'dispatch_unconfirmed_reconciliation_required'
end

-- Only a thin binding to the engine globals, no lookup or authorization. It is
-- intentionally not enough to make Dispatch safe for an actual game.
function Executor.FormationBackend(resolve, validate)
    return {
        resolve=resolve, validate=validate,
        move=function(units, pos, formation, angle) IssueFormMove(units, pos, formation, angle) end,
        patrol=function(units, pos, formation, angle) IssueFormPatrol(units, pos, formation, angle) end,
    }
end
function GetDispatchExecutor() return Executor end
return Executor
