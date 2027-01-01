do
    local location=false
    -- [DESYNC-FIX Z0] порядок __active_mods у клиентов различается: выбирается
    -- старшая числовая версия без break, а не первое совпадение. См. REPORT.md §4.1.
    local mod,bestVersion,copies=nil,-1,0
    for _,candidate in pairs(__active_mods or {}) do
        if type(candidate)=='table' and type(candidate.uid)=='string' then
            local _,_,digits=string.find(candidate.uid,'^platoon_squad_generator_(%d+)$')
            local version=tonumber(digits)
            if version then
                copies=copies+1
                if version>bestVersion then mod,bestVersion=candidate,version end
            end
        end
    end
    if mod then location=mod.location end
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
