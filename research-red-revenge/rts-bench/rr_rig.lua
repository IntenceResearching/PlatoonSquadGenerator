-- rr_rig.lua v6: fast-forward rig for the Red Revenge late-mission load test.
-- Loaded by the engine via --script (sim, after BeginSession).
--
-- Design is taken from the rts-core-engine 0.5.8 sources, not guessed:
--   * One Lua state. --script execs in the shared globals after
--    BeginSession (engine/session.rs setup() order).
--   * SetupSession (FAF /lua/simInit.lua) runs
--    doscript(ScenarioInfo.script, ScenarioInfo.Env): the mission script
--    executes inside the ScenarioInfo.Env module table, so Part2start /
--    Part3start / Part4start live in Env, NOT in _G (v4 probes: nil).
--    BeginSession itself calls ScenarioInfo.Env.OnPopulate/OnStart.
--   * Env falls back to _G, so Env functions read the same shared
--    ScenarioInfo table the rig sees via rawget(_G, 'ScenarioInfo').
--   * The v4 failure mode is avoided: never cache ScenarioInfo across
--    polls (v4 cached a pre-IntroP1 table, MissionNumber stayed nil,
--    intro guards exited instantly, zero bases spawned).
--   * ScenarioFramework.Dialogue is non-blocking (queue + fork), and
--    Cinematics.EnterNISMode returns immediately. In IntroP2 and
--    IntroP4 the base spawns sit BEFORE the camera/NIS waits, so the
--    Part 4 entity load spawns regardless of any later cinematic park.
--    IntroP1 is bypassed entirely (it never reaches MissionP1 headless).
-- v6: fresh ScenarioInfo every poll, phase functions from SI.Env,
-- M3P1 stub + forced MissionNumber on the fresh table before each call
-- (intro guards require 1/2/3), dofile fallback only if Env is missing.
-- Known loss: P4Intattacks waves and CheatIncome refreshes sit after
-- the NIS waits inside the intros and may stay unreachable; bases and
-- production spawn regardless, so the load is real, slightly low.

local SCRIPT_PATH = '/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_script.lua'

local function GetSI()
    return rawget(_G, 'ScenarioInfo')
end

local function GetEnv()
    local si = GetSI()
    if si then
        return si.Env
    end
    return nil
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

local function PhaseFn(name)
    local env = GetEnv()
    if env then
        local fn = rawget(env, name)
        if fn ~= nil then
            return fn
        end
    end
    return rawget(_G, name)
end

local function ProbeLog(tag)
    local si = GetSI()
    local mn = -1
    if si then
        mn = si.MissionNumber or -1
    end
    LOG('rr_rig: ', tag,
        ' Env=', type(GetEnv()),
        ' Part2start=', type(PhaseFn('Part2start')),
        ' Part3start=', type(PhaseFn('Part3start')),
        ' Part4start=', type(PhaseFn('Part4start')),
        ' MissionNumber=', mn)
end

local function CallPhase(name, expectMN)
    local fn = PhaseFn(name)
    if type(fn) ~= 'function' then
        LOG('rr_rig: ', name, ' not available yet (type=', type(fn), ')')
        return false
    end
    local si = GetSI()
    if si then
        if name == 'Part2start' and not si.M3P1 then
            si.M3P1 = {Active = false}
            LOG('rr_rig: stubbed ScenarioInfo.M3P1')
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
    LOG('rr_rig: v6 started at tick ', GetGameTick())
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
                    local df = rawget(_G, 'dofile')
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
