-- PSG import failures must never abort FAF's shared SimCallbacks module.
do
    local ok,err=pcall(function()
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
    if copies>1 and rawget(_G,'PSGDesyncFixZ0Warned')==nil then
        rawset(_G,'PSGDesyncFixZ0Warned',true)
        WARN('[PSG_PLAYTEST] ' .. copies .. ' copies of the mod are enabled; using ' .. tostring(mod.uid) .. ' v' .. bestVersion .. ' - remove the old mod folder')
    end
    if mod then location=mod.location end
    if location then
        local D=rawget(_G,'PSGChainDiagnostics108')
        if type(D)~='table' then
            local module=import(location .. '/lua/chain_diagnostics.lua')
            local get=rawget(module,'GetChainDiagnostics')
            if type(get)=='function' then D=get()
            elseif type(rawget(module,'Wrap'))=='function' then D=module end
            if type(D)=='table' then rawset(_G,'PSGChainDiagnostics108',D) end
        end
        if type(D)~='table' then error('PSG chain diagnostics unavailable',0) end
        local service=import(location .. '/lua/service.lua')
        local Runtime=import(location .. '/lua/runtime.lua').GetRuntime()
        local simUtils=import('/lua/simutils.lua')
        -- Load probe.lua the same way runtime.lua is loaded: via its accessor.
        -- FAF import() returns the module ENVIRONMENT, not the return value.
        -- A 'local' table in the file is invisible to import, so probe.lua
        -- exports GetProbe() as a global in its environment. We use rawget to
        -- check for GetProbe WITHOUT triggering the __index=_G fallthrough:
        -- on a module where GetProbe is absent (old version), a plain
        -- module.GetProbe would fall through to _G.GetProbe and throw under
        -- FAF strict globals.
        local Probe=nil
        -- v120: the import itself is optional-module territory and must not
        -- abort the shared SimCallbacks registration (audit): wrap it, keep
        -- the existing accessor/fallback chain, and report the import error.
        local okImp,probeModule=D.Pcall(function() return import(location .. '/lua/probe.lua') end)
        local importErr='none'
        if not okImp then importErr=tostring(probeModule); probeModule=nil end
        local getProbe=type(probeModule)=='table' and rawget(probeModule,'GetProbe') or nil
        if type(getProbe)=='function' then
            local okGet, result=D.Pcall(getProbe)
            if okGet and type(result)=='table' then Probe=result end
        end
        if type(Probe)~='table' or type(Probe.Run)~='function' then
            WARN('[PSG_PLAYTEST] probe_import_failed type=' .. type(Probe)
                .. ' hasGetProbe=' .. tostring(getProbe~=nil)
                .. ' import_err=' .. importErr
                .. ' path=' .. tostring(location) .. '/lua/probe.lua')
            -- Fallback: bypass import's cache with loadfile + setfenv. This
            -- creates a fresh environment; GetProbe (a global in the file) ends
            -- up in env, so env.GetProbe() returns the Probe table. A 'local'
            -- Probe would NOT be in env -- that was the v44 bug.
            local env=setmetatable({}, {__index=_G})
            local okLoad, errLoad=D.Pcall(function()
                local fn=assert(loadfile(location .. '/lua/probe.lua'))
                setfenv(fn, env)
                fn()
            end)
            if okLoad then
                local fbGetProbe=rawget(env,'GetProbe')
                if type(fbGetProbe)=='function' then
                    local okFb, fbResult=D.Pcall(fbGetProbe)
                    if okFb and type(fbResult)=='table' and type(fbResult.Run)=='function' then
                        Probe=fbResult
                        LOG('[PSG_PLAYTEST] probe_loaded_fallback OK')
                    else
                        WARN('[PSG_PLAYTEST] probe_fallback_no_run type=' .. type(fbResult))
                    end
                else
                    WARN('[PSG_PLAYTEST] probe_fallback_no_accessor')
                end
            else
                WARN('[PSG_PLAYTEST] probe_load_fallback_failed: ' .. tostring(errLoad))
            end
        end
        -- v193: the army a request is for.  The panel names the army it looks at
        -- (`focusArmy`): after the cheat-menu switch (SetFocusArmy) that is
        -- another army, while the command source stays the client's own army,
        -- because FAF's CommandSourceToArmyMap is built once from the Human
        -- brains.  The engine decides whether this command source may touch the
        -- named army -- OkayToMessWithArmy: its own army, or cheats enabled for
        -- the session -- and that answer is the same on every client, since the
        -- command source travels with the callback and cheats are a session
        -- option.  Without a usable `focusArmy`, with the own army named, or
        -- when the engine refuses, the command source is used as before.  One
        -- log line per army admitted and per army refused (E-19).
        local focusArmyLogged=nil
        local focusArmyRefused=nil
        local function RequestArmy(data)
            local source=simUtils.GetCurrentCommandSourceArmy()
            local wanted=data.focusArmy
            if type(wanted)~='number' or wanted~=wanted or wanted<1 or wanted~=math.floor(wanted) or wanted==source then
                return source
            end
            local okArmy,allowed=D.Pcall(function() return OkayToMessWithArmy(wanted) end)
            if okArmy and allowed==true then
                if focusArmyLogged~=wanted then
                    focusArmyLogged=wanted; focusArmyRefused=nil
                    LOG('[PSG_PLAYTEST] focus_army army=' .. tostring(wanted) .. ' source=' .. tostring(source) .. ' status=admitted')
                end
                return wanted
            end
            if focusArmyRefused~=wanted then
                focusArmyRefused=wanted; focusArmyLogged=nil
                LOG('[PSG_PLAYTEST] focus_army army=' .. tostring(wanted) .. ' source=' .. tostring(source) .. ' status=refused')
            end
            return source
        end
        Callbacks.SquadAssemblyPlaytest=D.Wrap('hook.SquadAssemblyPlaytest',function(data,units)
            local ok,err=D.Pcall(function()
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
                    if type(Probe)~='table' or type(Probe.Run)~='function' then
                        WARN('[PSG_PLAYTEST] probe_not_available')
                        return
                    end
                    Probe.Run(data.case or 'flat', sel, dest, data.ticks or 900)
                    return
                end
                if data.action=='orderHint' then
                    -- Runtime is the module, not an army runtime instance.
                    -- Route through the same authorized per-army service path
                    -- as every other command; Action translates this to the
                    -- instance's OrderHint method.
                    service.Request(Runtime,RequestArmy(data),'order_hint',SecureUnits(units) or {},data.point,data)
                    return
                end
                service.Request(Runtime,RequestArmy(data),data.action,SecureUnits(units) or {},data.point,data)
            end)
            if not ok then WARN('[PSG_PLAYTEST] request_failed: ' .. tostring(err)) end
        end)
    end
end

    end)
    if not ok then
        local diagnostic=rawget(_G,'PSGChainDiagnostics108')
        if type(diagnostic)=='table' then
            diagnostic.Enter('hook.initialize')
            err=diagnostic.Annotate(err)
            diagnostic.Leave()
        end
        pcall(WARN,'[PSG_PLAYTEST] hook_initialization_failed: '..tostring(err))
    end
end
