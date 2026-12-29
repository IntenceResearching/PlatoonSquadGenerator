-- rr_rig.lua: fast-forward rig for the Red Revenge late-mission load test.
-- Loaded by the engine via --script (sim, after BeginSession), next to the
-- mission script. It does NOT play the mission: it keeps the idle local
-- player alive and closes the two objective gates that idle play cannot
-- pass, so the timer-driven phase chain reaches Part 4 (last expansion):
--   Part 1->2 : capture the lab (engineers) + clear Order factories (M2P1)
--   Part 2->3 : pure 15 min Timer objective on Hard - nothing to do
--   Part 3->4 : destroy the Tech Jammer (M1P3) + all Seraphim factories (M2P3)
--   Part 4    : hands off - this is the segment being measured.
-- Everything is logged as 'rr_rig: ...' for the log tail in rr_late.cmd.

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
    -- the captured lab is a Protect objective in Part 2: keep it untouchable
    local lab = ScenarioInfo and ScenarioInfo.P1Lab or nil
    if lab and not lab.Dead then
        lab.CanBeKilled = false
        lab.CanTakeDamage = false
    end
end

local function DestroyFactoriesOf(armyName)
    local brain = BrainByName(armyName)
    if not brain then
        return 0
    end
    local units = brain:GetListOfUnits(categories.FACTORY, false) or {}
    local n = 0
    for _, u in ipairs(units) do
        if not u.Dead then
            u:Destroy()
            n = n + 1
        end
    end
    return n
end

ForkThread(function()
    WaitTicks(10)
    ProtectPlayer()
    LOG('rr_rig: started at tick ', GetGameTick())

    local engineers = nil
    local part4Logged = false
    while true do
        WaitSeconds(10)
        ProtectPlayer()
        local mn = (ScenarioInfo and ScenarioInfo.MissionNumber) or 1

        if mn == 1 then
            local lab = ScenarioInfo and ScenarioInfo.M1ObjectiveLab1 or nil
            local pb = PlayerBrain()
            if lab and not lab.Dead and pb and lab.Army ~= pb.Army then
                if not engineers then
                    engineers = {}
                    local p = lab:GetPosition()
                    for k = 1, 10 do
                        local x = p[1] + (k - 5) * 3
                        local e = CreateUnitHPR('uel0105', pb.Army, x, GetTerrainHeight(x, p[3]), p[3] + k * 2, 0, 0, 0)
                        if e then
                            table.insert(engineers, e)
                        end
                    end
                    LOG('rr_rig: capture engineers spawned: ', table.getn(engineers))
                end
                local alive = {}
                for _, e in ipairs(engineers) do
                    if not e.Dead then
                        table.insert(alive, e)
                    end
                end
                if table.getn(alive) > 0 then
                    IssueCapture(alive, lab)
                end
            end
            local n = DestroyFactoriesOf('Order')
            if n > 0 then
                LOG('rr_rig: destroyed Order factories x', n, ' at tick ', GetGameTick())
            end
        elseif mn == 3 then
            local jammer = ScenarioInfo and ScenarioInfo.M2ObjectiveLab1 or nil
            if jammer and not jammer.Dead then
                jammer:Destroy()
                LOG('rr_rig: Tech Jammer destroyed at tick ', GetGameTick())
            end
            local n = DestroyFactoriesOf('Seraphim')
            if n > 0 then
                LOG('rr_rig: destroyed Seraphim factories x', n, ' at tick ', GetGameTick())
            end
        elseif mn == 4 and not part4Logged then
            part4Logged = true
            LOG('rr_rig: Part 4 (last expansion) reached at tick ', GetGameTick(),
                ' - hands off from here, measuring late-mission load')
        end

        LOG('rr_rig: tick ', GetGameTick(), ' MissionNumber=', mn)
    end
end)
