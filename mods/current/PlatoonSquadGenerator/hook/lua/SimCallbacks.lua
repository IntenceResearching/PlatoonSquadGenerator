do
    local location=false
    for _,mod in pairs(__active_mods or {}) do
        if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then location=mod.location; break end
    end
    if location then
        local service=import(location .. '/lua/service.lua')
        local Runtime=import(location .. '/lua/runtime.lua').GetRuntime()
        local simUtils=import('/lua/simutils.lua')
        -- Load probe.lua with diagnostics. FAF's import() can return nil when a
        -- file fails to load, and the failure is silent: the callback then hits
        -- 'access to nonexistent global variable Run'. We log what happened so
        -- the game log shows the exact cause instead of a cryptic strict-mode
        -- error.
        local Probe=import(location .. '/lua/probe.lua')
        if type(Probe)~='table' or type(Probe.Run)~='function' then
            WARN('[PSG_PLAYTEST] probe_import_failed type=' .. type(Probe) .. ' path=' .. tostring(location) .. '/lua/probe.lua')
            -- Fallback: load the source directly. import() may have cached a
            -- nil from a previous version; doscript bypasses that cache.
            local env=setmetatable({}, {__index=_G})
            local okLoad, errLoad=pcall(function()
                local fn=assert(loadfile(location .. '/lua/probe.lua'))
                setfenv(fn, env)
                fn()
            end)
            if okLoad and type(env.Probe)=='table' and type(env.Probe.Run)=='function' then
                Probe=env.Probe
                LOG('[PSG_PLAYTEST] probe_loaded_fallback OK')
            else
                WARN('[PSG_PLAYTEST] probe_load_fallback_failed: ' .. tostring(errLoad))
            end
        end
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
                    if not Probe or not Probe.Run then
                        WARN('[PSG_PLAYTEST] probe_not_available')
                        return
                    end
                    Probe.Run(data.case or 'flat', sel, dest, data.ticks or 900)
                    return
                end
                service.Request(Runtime,simUtils.GetCurrentCommandSourceArmy(),data.action,SecureUnits(units) or {},data.point,data)
            end)
            if not ok then WARN('[PSG_PLAYTEST] request_failed: ' .. tostring(err)) end
        end
    end
end
