do
    -- The one Platoon Squad Generator in the active mods; nil without it.
    local function ActiveMod()
        for _,mod in pairs(__active_mods or {}) do
            if type(mod.uid)=='string' and string.find(mod.uid,'^platoon_squad_generator_%d+$') then
                return mod
            end
        end
        return nil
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
