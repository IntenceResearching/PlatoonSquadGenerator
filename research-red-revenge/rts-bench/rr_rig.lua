-- rr_rig.lua v3: fast-forward rig for the Red Revenge late-mission load test.
-- Loaded by the engine via --script (sim, after BeginSession).
--
-- Why v3 exists (from the 2026-12-29 runs on rts-core-engine 0.5.8 headless):
--   * IntroP1 parks inside Cinematics.EnterNISMode(): headless has no UI to
--     release the NIS, so MissionP1/objectives are never created and the
--     mission never leaves Part 1 on its own. (v1/v2 pushing objectives
--     could not work: M1P1/M2P1 stay nil, and IssueCapture does not change
--     the lab's army in this engine build either.)
--   * Every phase intro (IntroP2/P3/P4) checks MissionNumber, spawns its
--     bases, and only then enters its NIS block. So the rig simply calls
--     the phase-entry functions directly, in order, stubbing the one
--     unguarded nil dereference on the way (M3P1 in IntroP2).
-- Known loss: code after the NIS blocks (P4Intattacks waves, CheatIncome
-- buff refreshes) may stay unreachable if EnterNISMode parks. Bases and
-- production spawn regardless, so the late-mission entity load is real,
-- marginally understated.

local function PlayerBrain()
    for _, brain in ArmyBrains do
        if brain.Human then
            return brain
        end
    end
    return nil
end

local function ProtectPlayer()
    local brain = PlayerBrain()
    if not brain then
        return
    end
    for _, u in ipairs(brain:GetListOfUnits(categories.COMMAND, false) or {}) do
        u.CanBeKilled = false
        u.CanTakeDamage = false
    end
end

local function CallPhase(fn, label)
    if type(fn) ~= 'function' then
        LOG('rr_rig: ', label, ' is NOT a function (type=', type(fn), ') - phase call skipped')
        return false
    end
    local ok, err = pcall(fn)
    LOG('rr_rig: called ', label, ' ok=', ok, ' err=', err)
    return ok
end

ForkThread(function()
    WaitTicks(10)
    ProtectPlayer()
    LOG('rr_rig: v3 started at tick ', GetGameTick())
    LOG('rr_rig: phase fns Part2start=', type(Part2start),
        ' Part3start=', type(Part3start), ' Part4start=', type(Part4start),
        ' IntroP2=', type(IntroP2), ' IntroP3=', type(IntroP3), ' IntroP4=', type(IntroP4))

    -- If the mission script's globals are not visible here, importing the
    -- script re-executes its top level (definitions only) in this env.
    if type(Part2start) ~= 'function' then
        local ok, err = pcall(import, '/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_script.lua')
        LOG('rr_rig: import fallback ok=', ok, ' err=', err,
            ' Part2start now=', type(Part2start))
    end

    -- IntroP2 dereferences ScenarioInfo.M3P1.Active unguarded; the real
    -- M3P1 is only created by P1SelfDestruct, which the parked IntroP1
    -- never reaches. Stub it inactive.
    if ScenarioInfo and not ScenarioInfo.M3P1 then
        ScenarioInfo.M3P1 = {Active = false}
        LOG('rr_rig: stubbed ScenarioInfo.M3P1')
    end

    local stage = 0
    local part4Logged = false
    while true do
        WaitSeconds(5)
        ProtectPlayer()
        local mn = (ScenarioInfo and ScenarioInfo.MissionNumber) or 0

        if mn == 1 and stage == 0 then
            stage = 1
            CallPhase(Part2start, 'Part2start')
        elseif mn == 2 and stage == 1 then
            stage = 2
            CallPhase(Part3start, 'Part3start')
        elseif mn == 3 and stage == 2 then
            stage = 3
            CallPhase(Part4start, 'Part4start')
        elseif mn == 4 and not part4Logged then
            part4Logged = true
            LOG('rr_rig: Part 4 (last expansion) reached at tick ', GetGameTick(),
                ' - hands off from here, measuring late-mission load')
        end

        LOG('rr_rig: tick ', GetGameTick(), ' MissionNumber=', mn, ' stage=', stage)
    end
end)
