do
    -- The newest Platoon Squad Generator in the active mods; nil without it.
    local function ActiveMod()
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
        if mod and copies>1 and rawget(_G,'PSGDesyncFixZ0Warned')==nil then
            rawset(_G,'PSGDesyncFixZ0Warned',true)
            WARN('[PSG_PLAYTEST] ' .. copies .. ' copies of the mod are enabled; using ' .. tostring(mod.uid) .. ' v' .. bestVersion .. ' - remove the old mod folder')
        end
        return mod
    end
    local created=false
    local previous=CreateUI
    function CreateUI(isReplay)
        previous(isReplay)
        if isReplay then return end
        local mod=ActiveMod()
        if mod then
            local ok,err=pcall(function() import(mod.location .. '/lua/ui.lua').Create(mod) end)
            if ok then created=true else WARN('[PSG_PLAYTEST] ui_failed: ' .. tostring(err)) end
        end
    end
    -- The button and the panel follow the game's own interface: hidden while
    -- the game hides it -- a cinematic (NISMode calls HideGameUI), the opening
    -- of a match before the HUD animates in, the hide-interface hotkey -- and
    -- back when it returns.  `gameUIHidden` is gamemain's own flag, read after
    -- the original has applied the change; a toggle call (no state) is covered
    -- the same way.  Nothing is done before the panel exists.
    local previousHide=HideGameUI
    local warned=false
    function HideGameUI(state)
        if previousHide then previousHide(state) end
        if not created then return end
        local mod=ActiveMod()
        if not mod then return end
        local ok,err=pcall(function()
            import(mod.location .. '/lua/ui.lua').SetGameplayVisible(gameUIHidden~=true)
        end)
        if not ok and not warned then
            warned=true
            WARN('[PSG_PLAYTEST] ui_visibility_failed: ' .. tostring(err))
        end
    end
end
