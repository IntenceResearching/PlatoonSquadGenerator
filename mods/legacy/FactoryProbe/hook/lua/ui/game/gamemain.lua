-- FAF may resolve saved hotkeys in the lobby before session mod actions exist.
-- Re-install only this mod's already assigned keys after session hooks load.
-- Do not assign keys, update preferences, or reinstall unrelated actions.
do
    local ok, err = pcall(function()
        local mapper = import("/lua/keymap/keymapper.lua")
        local current = mapper.GetCurrentKeyMap()
        local actions = import("/lua/keymap/keyactions.lua").keyActions
        local selected = {}
        local count = 0
        for key, name in pairs(current or {}) do
            if name == "platoon_probe_start" or name == "platoon_probe_stop"
                or name == "platoon_probe_snapshot" then
                if actions[name] then
                    selected[key] = actions[name]
                    count = count + 1
                end
            end
        end
        if count > 0 then IN_AddKeyMapTable(selected) end
        LOG("[PSG_PROBE] keymap_refresh bindings=" .. count)
    end)
    if not ok then
        WARN("[PSG_PROBE] keymap_refresh_error " .. tostring(err))
    end
end
