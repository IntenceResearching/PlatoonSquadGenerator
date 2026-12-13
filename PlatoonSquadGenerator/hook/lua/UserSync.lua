do
    local location=false
    for _,mod in pairs(__active_mods or {}) do
        if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then location=mod.location; break end
    end
    local previous=OnSync
    local ui=false
    local failures=0
    function OnSync()
        previous()
        if location and Sync and Sync.SquadAssemblyPlaytest then
            local ok,err=pcall(function()
                if not ui then ui=import(location .. '/lua/ui.lua') end
                ui.Update(Sync.SquadAssemblyPlaytest)
            end)
            if not ok and failures<3 then
                failures=failures+1
                WARN('[PSG_PLAYTEST] sync_ui_failed: ' .. tostring(err))
            end
        end
    end
end
