-- Keep the original initialization and start a passive, bounded observer.
local PreviousBeginSession = BeginSession
function BeginSession()
    PreviousBeginSession()
    local ok = pcall(function()
        for _, mod in pairs(__active_mods or {}) do
            if mod.uid == "platoon_factory_probe_auto_07" then
                local probe = import(mod.location .. "/lua/sim/auto_probe.lua")
                ForkThread(probe.Run)
                return
            end
        end
        WARN("[PSG_AUTO07] error=mod_location_missing")
    end)
    if not ok then WARN("[PSG_AUTO07] error=start_failed") end
end
