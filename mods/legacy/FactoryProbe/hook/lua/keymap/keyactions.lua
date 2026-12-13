if keyActions then
    keyActions.platoon_probe_start = {
        action = 'UI_Lua import("/lua/keymap/misckeyactions.lua").PlatoonProbeStart()',
        category = "mods",
    }
    keyActions.platoon_probe_snapshot = {
        action = 'UI_Lua import("/lua/keymap/misckeyactions.lua").PlatoonProbeSnapshot()',
        category = "mods",
    }
    keyActions.platoon_probe_stop = {
        action = 'UI_Lua import("/lua/keymap/misckeyactions.lua").PlatoonProbeStop()',
        category = "mods",
    }
end
