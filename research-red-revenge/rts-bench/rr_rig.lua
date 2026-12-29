-- rr_rig.lua v5: fast-forward rig for the Red Revenge late-mission load test.
-- Loaded by the engine via --script (sim, after BeginSession).
--
-- Findings from the 2026-12-29 runs on rts-core-engine 0.5.8 headless:
--   * IntroP1 parks inside Cinematics.EnterNISMode(): headless has no UI
--     to release the NIS, so MissionP1/objectives are never created and
--     the mission never leaves Part 1 on its own.
--   * Reading a missing global (type(Part2start)) raises "access to
--     nonexistent global variable" in this engine (strict _G metatable,
--     /lua/system/config.lua:58). Probe with rawget only.
--   * Mission-script globals are not in the rig env, and rig env has its
--     own pre-session ScenarioInfo: at chunk load rawget(_G,'ScenarioInfo')
--     returns a stale table whose MissionNumber stays nil forever, while
--     the real ScenarioInfo (MissionNumber set by OnPopulate) is swapped
--     into _G later. v4 cached the stale table, so every intro guard
--     (MissionNumber ~= expected) failed and intros returned instantly:
--     calls ok=true, zero bases spawned (run-7 entity curve = Part 1).
--   * import() of the mission script loads it in the scenario env (or
--     returns the cache) - useless here. dofile() re-executes its top
--     level in the rig env and the phase functions appear in rig _G.
-- v5 therefore: fresh rawget(_G,'ScenarioInfo') on every poll, dofile
-- once at tick 1000 if still missing, force MissionNumber to the
-- expected value on the fresh table right before each phase call
-- (belt and braces for the intro guards), stub M3P1 inactive, poll
-- body pcall-wrapped so no single error can kill the rig thread.
-- Known loss: if Dialogue/NIS parks inside IntroP2/P3, their base
-- spawns (after Dialogue) and code after NIS blocks (P4Intattacks
-- waves, CheatIncome refreshes) stay unreachable. IntroP4 spawns its
-- bases before its Dialogue, so the Part 4 load measured is real.

local SCRIPT_PATH = '/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_script.lua'

local function GetSI()
    return rawget(_G, 'ScenarioInfo')
end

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

local function Probe(name)
    return rawget(_G, name)
end

local function ProbeLog(tag)
    LOG('rr_rig: ', tag,
        ' Part2start=', type(Probe('Part2start')),
        ' Part3start=', type(Probe('Part3start')),
        ' Part4start=', type(Probe('Part4start')),
        ' IntroP4=', type(Probe('IntroP4')))
end

local function CallPhase(name, expectMN)
    local fn = Probe(name)
    if type(fn) ~= 'function' then
        LOG('rr_rig: ', name, ' not available yet (type=', type(fn), ')')
        return false
    end
    local si = GetSI()
    if si then
        if name == 'Part2start' and not si.M3P1 then
            si.M3P1 = {Active = false}
            LOG('rr_rig: stubbed ScenarioInfo.M3P1 on fresh table')
        end
        if si.MissionNumber ~= expectMN then
            LOG('rr_rig: forcing MissionNumber ', tostring(si.MissionNumber), ' -> ', expectMN, ' before ', name)
            si.MissionNumber = expectMN
        end
    else
        LOG('rr_rig: WARNING ScenarioInfo missing before ', name)
    end
    local ok, err = pcall(fn)
    LOG('rr_rig: called ', name, ' ok=', ok, ' err=', tostring(err))
    return ok
end

ForkThread(function()
    WaitTicks(10)
    LOG('rr_rig: v5 started at tick ', GetGameTick())
    ProbeLog('initial probe')

    local stage = 0 -- 0: need Part2start, 1: Part3start, 2: Part4start, 3: done
    local nextCallTick = 0
    local triedDofile = false
    local part4Logged = false
    local lastProbeLog = -100000

    while true do
        local ok, err = pcall(function()
            local tick = GetGameTick()
            ProtectPlayer()

            local si = GetSI()
            local mn = -1
            if si then
                mn = si.MissionNumber or -1
            end

            if stage < 3 and tick >= nextCallTick then
                local names = {'Part2start', 'Part3start', 'Part4start'}
                local expect = {1, 2, 3}
                if CallPhase(names[stage + 1], expect[stage + 1]) then
                    stage = stage + 1
                    nextCallTick = tick + 800
                elseif not triedDofile and tick >= 1000 then
                    triedDofile = true
                    local df = Probe('dofile')
                    if type(df) == 'function' then
                        local dok, derr = pcall(df, SCRIPT_PATH)
                        LOG('rr_rig: dofile fallback ok=', dok, ' err=', tostring(derr))
                    else
                        LOG('rr_rig: dofile is not a function (type=', type(df), ')')
                    end
                    ProbeLog('after dofile')
                end
            end

            if mn == 4 and not part4Logged then
                part4Logged = true
                LOG('rr_rig: Part 4 (last expansion) reached at tick ', tick)
            end

            if tick - lastProbeLog >= 1000 then
                lastProbeLog = tick
                LOG('rr_rig: tick ', tick, ' stage=', stage, ' MissionNumber=', mn)
                if stage < 3 then
                    ProbeLog('probe')
                end
            end
        end)
        if not ok then
            LOG('rr_rig: poll error: ', tostring(err))
        end
        WaitTicks(100)
    end
end)
