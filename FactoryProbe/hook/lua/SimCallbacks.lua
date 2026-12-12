-- Locate by exact UID: never depend on the installed folder name.
do
    local location = false
    for _, mod in pairs(__active_mods or {}) do
        if mod.uid == "platoon_factory_probe_01" then
            location = mod.location
            break
        end
    end

    if location then
        local ok, probe = pcall(import, location .. "/lua/sim/factory_probe.lua")
        local function Run(name, units)
            local called, err = pcall(function()
                if not ok or type(probe[name]) ~= "function" then
                    error("probe module did not load: " .. tostring(name))
                end
                probe[name](SecureUnits(units))
            end)
            if not called then
                WARN("[PSG_PROBE] callback_error action=" .. name .. " error=" .. tostring(err))
            end
        end
        Callbacks.PlatoonProbeStart = function(data, units) Run("Start", units) end
        Callbacks.PlatoonProbeSnapshot = function(data, units) Run("Snapshot", units) end
        Callbacks.PlatoonProbeStop = function(data, units) Run("Stop", units) end
    else
        WARN("[PSG_PROBE] active mod location not found")
    end
end
