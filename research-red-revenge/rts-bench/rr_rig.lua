-- rr_rig.lua v4: fast-forward rig for the Red Revenge late-mission load test.
-- Loaded by the engine via --script (sim, after BeginSession).
--
-- Why v4 (from the 2026-12-29 runs on rts-core-engine 0.5.8 headless):
--   * IntroP1 parks inside Cinematics.EnterNISMode(): headless has no UI
--     to release the NIS, so MissionP1/objectives are never created and
--     the mission never leaves Part 1 on its own.
--   * v3 died instantly: reading a missing global (type(Part2start))
--     raises "access to nonexistent global variable" in this engine
--     (strict _G metatable, /lua/system/config.lua:58), killing the rig
--     thread before its pcall-guarded code ever ran. Mission-script
--     globals are not visible in the rig env at tick 10 either.
-- v4 therefore probes globals with rawget (never errors), polls every
-- 100 ticks, calls Part2start -> Part3start -> Part4start with 8 s gaps
-- once they appear, and falls back to import, then dofile, of the
-- mission script (once each) if they never do. The whole poll body is
-- pcall-wrapped so no single error can kill the rig thread.
-- IntroP2 dereferences ScenarioInfo.M3P1.Active unguarded; the real
-- objective is created only by P1SelfDestruct, unreachable while
-- IntroP1 is parked, so the rig stubs it inactive.
-- Known loss: if Dialogue/NIS parks inside an intro, code after it
-- (some base spawns in IntroP2/P3, P4Intattacks waves, CheatIncome
-- buff refreshes) stays unreachable. IntroP4 spawns its bases before
-- its Dialogue, so the Part 4 load measured is real, slightly low.

local SCRIPT_PATH = '/maps/faf_coop_operation_red_revenge.v0002/faf_coop_operation_red_revenge_script.lua'
local SI = rawget(_G, 'ScenarioInfo')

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

local function CallPhase(name)
    local fn = Probe(name)
    if type(fn) ~= 'function' then
        LOG('rr_rig: ', name, ' not available yet (type=', type(fn), ')')
        return false
    end
    local ok, err = pcall(fn)
    LOG('rr_rig: called ', name, ' ok=', ok, ' err=', tostring(err))
    return ok
end

ForkThread(function()
    WaitTicks(10)
    LOG('rr_rig: v4 started at tick ', GetGameTick())
    ProbeLog('initial probe')

    if SI and not SI.M3P1 then
        SI.M3P1 = {Active = false}
        LOG('rr_rig: stubbed ScenarioInfo.M3P1')
    end

    local stage = 0 -- 0: need Part2start, 1: Part3start, 2: Part4start, 3: done
    local nextCallTick = 0
    local triedImport = false
    local triedDofile = false
    local part4Logged = false
    local lastProbeLog = -100000

    while true do
        local ok, err = pcall(function()
            local tick = GetGameTick()
            ProtectPlayer()

            if not SI then
                SI = rawget(_G, 'ScenarioInfo')
            end
            local mn = -1
            if SI then
                mn = SI.MissionNumber or -1
            end

            if stage < 3 and tick >= nextCallTick then
                local names = {'Part2start', 'Part3start', 'Part4start'}
                if CallPhase(names[stage + 1]) then
                    stage = stage + 1
                    nextCallTick = tick + 800
                elseif not triedImport and tick >= 2000 then
                    triedImport = true
                    local imp = Probe('import')
                    if type(imp) == 'function' then
                        local iok, ierr = pcall(imp, SCRIPT_PATH)
                        LOG('rr_rig: import fallback ok=', iok, ' err=', tostring(ierr))
                    else
                        LOG('rr_rig: import is not a function (type=', type(imp), ')')
                    end
                    ProbeLog('after import')
                elseif triedImport and not triedDofile and tick >= 3000 then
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
