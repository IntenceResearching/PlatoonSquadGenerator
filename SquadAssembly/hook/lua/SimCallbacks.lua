-- This hook exposes only a passive preview; it does not issue commands.
do
    local location = false
    for _, mod in pairs(__active_mods or {}) do
        if mod.uid == 'platoon_squad_assembly_preview_01' then location = mod.location; break end
    end
    if location then
        local ok, coreModule = pcall(import, location .. '/lua/squad_core.lua')
        local ok2, preview = pcall(import, location .. '/lua/sim/preview.lua')
        local ok3, simUtils = pcall(import, '/lua/simutils.lua')
        Callbacks.SquadAssemblyPreview = function(data, units)
            local ran = pcall(function()
                if not ok or not ok2 or not ok3 or type(coreModule.GetCore) ~= 'function'
                    or type(preview.Preview) ~= 'function' or type(simUtils.GetCurrentCommandSourceArmy) ~= 'function' then
                    error('preview_import_failed')
                end
                local army = simUtils.GetCurrentCommandSourceArmy()
                preview.Preview(coreModule.GetCore(), SecureUnits(units), army)
            end)
            if not ran then WARN('[SQUAD_PREVIEW] callback_failed') end
        end
    else
        WARN('[SQUAD_PREVIEW] location_missing')
    end
end
