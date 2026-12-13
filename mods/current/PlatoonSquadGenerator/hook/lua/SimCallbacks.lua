do
    local location=false
    for _,mod in pairs(__active_mods or {}) do
        if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then location=mod.location; break end
    end
    if location then
        local service=import(location .. '/lua/service.lua')
        local Runtime=import(location .. '/lua/runtime.lua').GetRuntime()
        local simUtils=import('/lua/simutils.lua')
        Callbacks.SquadAssemblyPlaytest=function(data,units)
            local ok,err=pcall(function()
                if type(data)~='table' or type(data.action)~='string' then return end
                service.Request(Runtime,simUtils.GetCurrentCommandSourceArmy(),data.action,SecureUnits(units) or {},data.point,data)
            end)
            if not ok then WARN('[PSG_PLAYTEST] request_failed: ' .. tostring(err)) end
        end
    end
end
