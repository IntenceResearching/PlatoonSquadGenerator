-- v136: keep the service's local viewer in step with FAF's sim focus.
-- The native function remains the first call; PSG only adds a read-only
-- projection update. A missing/broken PSG service must not break focus changes.
do
    local ok,err=pcall(function()
        if rawget(_G,'PSGSimSync136') then return end
        local probeOk,previous=pcall(function() return NoteFocusArmyChanged end)
        if not probeOk or (type(previous)~='function' and type(previous)~='cfunction') then return end
        function NoteFocusArmyChanged(new,old)
            previous(new,old)
            local service=rawget(_G,'PSGService136')
            local note=type(service)=='table' and rawget(service,'NoteFocusArmyChanged') or nil
            if type(note)=='function' or type(note)=='cfunction' then
                local called,callErr=pcall(note,new,old)
                if not called then pcall(WARN,'[PSG_PLAYTEST] focus_update_failed: '..tostring(callErr)) end
            end
        end
        rawset(_G,'PSGSimSync136',true)
    end)
    if not ok then pcall(WARN,'[PSG_PLAYTEST] sim_sync_hook_failed: '..tostring(err)) end
end
