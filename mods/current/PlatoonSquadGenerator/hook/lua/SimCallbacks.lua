do
    local location=false
    for _,mod in pairs(__active_mods or {}) do
        if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then location=mod.location; break end
    end
    if location then
        local service=import(location .. '/lua/service.lua')
        local Runtime=import(location .. '/lua/runtime.lua').GetRuntime()
        local Probe=import(location .. '/lua/probe.lua')
        local simUtils=import('/lua/simutils.lua')
        Callbacks.SquadAssemblyPlaytest=function(data,units)
            local ok,err=pcall(function()
                if type(data)~='table' or type(data.action)~='string' then return end
                if data.action=='probe' then
                    local sel=SecureUnits(units) or {}
                    local dest=data.point
                    if type(dest)=='table' and type(dest[1])=='number' then
                        dest={dest[1],dest[2] or 0,dest[3]}
                    else
                        dest=nil
                    end
                    LOG('[PSG_PLAYTEST] request action=probe case=' .. tostring(data.case) .. ' units=' .. tostring(table.getn(sel)))
                    Probe.Run(data.case or 'flat', sel, dest, data.ticks or 900)
                    return
                end
                service.Request(Runtime,simUtils.GetCurrentCommandSourceArmy(),data.action,SecureUnits(units) or {},data.point,data)
            end)
            if not ok then WARN('[PSG_PLAYTEST] request_failed: ' .. tostring(err)) end
        end
    end
end
