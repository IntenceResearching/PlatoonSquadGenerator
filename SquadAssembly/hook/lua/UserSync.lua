-- Display only responses belonging to the current local focus army. The sim
-- payload is still Sync data, so this prototype is not approved for multiplayer.
do
    local location = false
    for _, mod in pairs(__active_mods or {}) do
        if mod.uid == 'platoon_squad_assembly_preview_01' then location = mod.location; break end
    end
    local old = OnSync
    function OnSync()
        old()
        local payload = Sync and Sync.SquadAssemblyPreview
        if not payload or payload.army ~= GetFocusArmy() or not location then return end
        local ok = pcall(function()
            local formatter = import(location .. '/lua/ui/preview.lua')
            local text = formatter.Format(payload)
            if text then import('/lua/ui/uiutil.lua').ShowInfoDialog(GetFrame(0), text, '<LOC _Ok>') end
        end)
        if not ok then WARN('[SQUAD_PREVIEW] display_failed') end
    end
end
