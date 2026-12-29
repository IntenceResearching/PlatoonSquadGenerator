-- rr_rig.lua v2: fast-forward rig for the Red Revenge late-mission load test.
-- Loaded by the engine via --script (sim, after BeginSession), next to the
-- mission script. It does NOT play the mission: it keeps the idle local
-- player alive and closes the objective gates that idle play cannot pass,
-- so the timer-driven phase chain reaches Part 4 (last expansion):
--   Part 1->2 : capture the lab (protected engineers, topped up) + clear
--               Order factories AND their engineers (M2P1 polls for 0)
--   Part 2->3 : pure 15 min Timer objective on Hard - nothing to do
--   Part 3->4 : destroy the Tech Jammer (M1P3) + all Seraphim factories
--               and engineers (M2P3)
--   Part 4    : hands off - this is the segment being measured.
-- Fallbacks: after 20 cycles in a phase, ManualResult(true) on the
-- CategoriesInArea/Kill gates (their callbacks take only `result`).
-- M1P1 (Capture) is NEVER manual-resulted: its callback indexes units[1].
-- Everything is logged as 'rr_rig: ...' for the log tail in rr_late.cmd.
-- v1 failure (2026-12-29 run): engineers died at the lab and two Order
-- engineers rebuilt factories faster than the 1s objective poll saw zero.

local function PlayerBrain()
    for _, brain in ArmyBrains do
        if brain.Human then
            return brain
        end
    end
    return nil
end

local function BrainByName(name)
    for _, brain in ArmyBrains do
        if brain.Name == name then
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
    local lab = ScenarioInfo and ScenarioInfo.P1Lab or nil
    if lab and not lab.Dead then
        lab.CanBeKilled = false
        lab.CanTakeDamage = false
    end
end

local function DestroyCategoryOf(armyName, category)
    local brain = BrainByName(armyName)
    if not brain then
        return 0
    end
    local units = brain:GetListOfUnits(category, false) or {}
    local n = 0
    for _, u in ipairs(units) do
        if not u.Dead then
            u:Destroy()
            n = n + 1
        end
    end
    return n
end

local function Protect(u)
    u.CanBeKilled = false
    u.CanTakeDamage = false
    return u
end

ForkThread(function()
    WaitTicks(10)
    ProtectPlayer()
    LOG('rr_rig: v2 started at tick ', GetGameTick())

    local engineers = {}
    local phaseCycles = {}
    local part4Logged = false
    while true do
        WaitSeconds(10)
        ProtectPlayer()
        local si = ScenarioInfo or {}
        local mn = si.MissionNumber or 1
        phaseCycles[mn] = (phaseCycles[mn] or 0) + 1
        local cyc = phaseCycles[mn]

        if mn == 1 then
            local pb = PlayerBrain()
            local lab = si.M1ObjectiveLab1 or nil
            local labArmy = (lab and not lab.Dead) and lab.Army or -1
            if lab and not lab.Dead and pb and labArmy ~= pb.Army then
                -- top up protected capture engineers at the lab
                local alive = {}
                for _, e in ipairs(engineers) do
                    if not e.Dead then
                        table.insert(alive, e)
                    end
                end
                local p = lab:GetPosition()
                while table.getn(alive) < 10 do
                    local x = p[1] + (table.getn(alive) - 5) * 3
                    local e = CreateUnitHPR('uel0105', pb.Army, x, GetTerrainHeight(x, p[3]), p[3] + table.getn(alive) * 2, 0, 0, 0)
                    if e then
                        Protect(e)
                        table.insert(alive, e)
                    else
                        break
                    end
                end
                engineers = alive
                if table.getn(alive) > 0 then
                    IssueCapture(alive, lab)
                end
                LOG('rr_rig: labArmy=', labArmy, ' playerArmy=', pb.Army,
                    ' engineersAlive=', table.getn(alive))
            end
            -- clear Order: factories AND their engineers, so the area poll
            -- sees a sustained zero instead of a perpetually rebuilt factory
            local nf = DestroyCategoryOf('Order', categories.FACTORY)
            local ne = DestroyCategoryOf('Order', categories.ENGINEER - categories.COMMAND)
            if nf > 0 or ne > 0 then
                LOG('rr_rig: Order cleared factories x', nf, ' engineers x', ne, ' tick ', GetGameTick())
            end
            -- fallback after 200s in phase: complete the clear-area gate
            if cyc == 20 and si.M2P1 and si.M2P1.Active then
                local ok, err = pcall(function() si.M2P1:ManualResult(true) end)
                LOG('rr_rig: M2P1 ManualResult(true) ok=', ok, ' err=', err)
            end
        elseif mn == 3 then
            local jammer = si.M2ObjectiveLab1 or nil
            if jammer and not jammer.Dead then
                jammer:Destroy()
                LOG('rr_rig: Tech Jammer destroyed at tick ', GetGameTick())
            end
            local nf = DestroyCategoryOf('Seraphim', categories.FACTORY)
            local ne = DestroyCategoryOf('Seraphim', categories.ENGINEER - categories.COMMAND)
            if nf > 0 or ne > 0 then
                LOG('rr_rig: Seraphim cleared factories x', nf, ' engineers x', ne, ' tick ', GetGameTick())
            end
            if cyc == 20 then
                if si.M2P3 and si.M2P3.Active then
                    local ok, err = pcall(function() si.M2P3:ManualResult(true) end)
                    LOG('rr_rig: M2P3 ManualResult(true) ok=', ok, ' err=', err)
                end
                if si.M1P3 and si.M1P3.Active then
                    local ok, err = pcall(function() si.M1P3:ManualResult(true) end)
                    LOG('rr_rig: M1P3 ManualResult(true) ok=', ok, ' err=', err)
                end
            end
        elseif mn == 4 and not part4Logged then
            part4Logged = true
            LOG('rr_rig: Part 4 (last expansion) reached at tick ', GetGameTick(),
                ' - hands off from here, measuring late-mission load')
        end

        LOG('rr_rig: tick ', GetGameTick(), ' MissionNumber=', mn,
            ' M1P1.Active=', tostring(si.M1P1 and si.M1P1.Active),
            ' M2P1.Active=', tostring(si.M2P1 and si.M2P1.Active))
    end
end)
