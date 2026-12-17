do
    local previous=CreateUI
    function CreateUI(isReplay)
        previous(isReplay)
        if isReplay then return end
        for _,mod in pairs(__active_mods or {}) do
            if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then
                local ok,err=pcall(function() import(mod.location .. '/lua/ui.lua').Create(mod) end)
                if not ok then WARN('[PSG_PLAYTEST] ui_failed: ' .. tostring(err)) end
                break
            end
        end
    end
end
