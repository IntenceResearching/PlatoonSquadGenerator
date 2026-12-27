-- Read-only, explicitly requested native UI observations. No orders or hooks.
local D={}
local function scalar(value)
    if type(value)=='number' and value==value and math.abs(value)<1e12 then return tostring(value) end
    if type(value)=='string' then return string.sub(string.gsub(value,'[^%w_%-]','?'),1,40) end
    return '?'
end
-- v121: rate limiter for the bounded capture WARN (UI has no GetGameTick;
-- snapshot.tick drives it, with a call-count fallback).
local captureWarnTick=nil
local captureWarnCount=0
-- Bounded UI-to-sim observation. This does NOT authorize deleting/blocking
-- commands or activate a dispatch route. Never return engine command objects.
function D.CaptureFactory(snapshot,army,resolve)
    -- The UI environment does NOT have GetGameTick (it is a sim-side C call).
    -- Under FAF strict globals, accessing it throws 'access to nonexistent
    -- global variable "GetGameTick"', which killed the OnFrame handler every
    -- frame (game_28270502: route_diagnostics.lua(18) error repeated ~100x,
    -- ui_observation=none in every no_route_source diagnostic).
    -- Use snapshot.tick (the sim tick from the last sim→UI sync). It can be
    -- stale by the sync delay, so ObserveNativeRoute accepts it within a wide
    -- window (UI_ROUTE_STALE_TICKS = 120) instead of the old 30-tick window.
    -- v131: the sim accepts a sample only if its tick is newer than the last one, and an
    -- unchanged snapshot now comes every 30 ticks. GameTick() is the UI's own clock of the
    -- simulation (FAF engine/User.lua:318); the snapshot remains the fallback.
    local observedTick=snapshot.tick or 0
    local clock=rawget(_G,'GameTick')
    if clock then
        local okClock,now=pcall(clock)
        if okClock and type(now)=='number' and now==math.floor(now) and now>observedTick
            and now-observedTick<=600 then observedTick=now end
    end
    local out={entityId=snapshot.entityId,observedTick=observedTick,status='unavailable',commands={}}
    -- v121: failure context for the bounded WARN below. nil = normal outcome
    -- (no entity, no queue, build-only queue) -- those warrant no noise.
    local failCheck=nil
    local ok=pcall(function()
        local u=resolve(snapshot.entityId)
        if not u or u:IsDead() or u:GetArmy()~=army then return end
        local q=u:GetCommandQueue()
        if type(q)~='table' then return end
        -- v121: the queue shape is engine-owned and not guaranteed. Collect the
        -- numeric entries densely (holes, extra keys) and validate them one by
        -- one: in game_28300726 a single structural check rejected the WHOLE
        -- air-factory sample ('invalid' x57) -- the group never formed a
        -- confirmed route and dispatch raced the 120-tick baseline window
        -- instead of holding a persistent route source.
        local items={}
        local anomalies=0
        for k,v in pairs(q) do
            if type(k)=='number' and k==math.floor(k) and k>=1 and k<=64 then
                table.insert(items,{k=k,v=v})
            else
                anomalies=anomalies+1
            end
        end
        if table.getn(items)>32 then out.status='overflow'; failCheck='dense_overflow'; return end
        table.sort(items,function(a,b) return a.k<b.k end)
        local badEntries=0
        local malformedRoute=0
        for i=1,table.getn(items) do
            local c=items[i].v
            if type(c)~='table' then
                badEntries=badEntries+1
            else
                local ctype=c.type
                -- Same capture rule as v100: route types with no entity target.
                -- Entity-targeted and non-route entries are skipped, not fatal.
                local isRoute=false
                if type(ctype)=='string' and not (c.target or c.Target or c.entityId) then
                    if ctype=='Move' or ctype=='FormMove' or ctype=='Patrol' or ctype=='FormPatrol'
                       or ctype=='Attack' or ctype=='FormAttack'
                       or ctype=='AggressiveMove' or ctype=='FormAggressiveMove' then
                        isRoute=true
                    end
                end
                if isRoute then
                    local p=c.position
                    -- v121: a malformed entry drops only itself; the rest of
                    -- the sample survives. Position also accepts the engine
                    -- dict form ({x=,y=,z=}) that Emit can read back.
                    if type(p)~='table' or type(c.ID)~='number' or c.ID~=c.ID
                        or c.ID<0 or c.ID>2147483647 or c.ID~=math.floor(c.ID) then
                        malformedRoute=malformedRoute+1
                    else
                        local x=p[1] or p.x
                        local z=p[3] or p.z
                        local y=p[2] or p.y
                        if type(x)~='number' or x~=x or math.abs(x)>8192
                            or type(z)~='number' or z~=z or math.abs(z)>8192 then
                            malformedRoute=malformedRoute+1
                        else
                            if type(y)~='number' or y~=y or math.abs(y)>=8192 then y=nil end
                            table.insert(out.commands,{type=ctype,ID=c.ID,position={x,y,z}})
                        end
                    end
                end
            end
        end
        local good=table.getn(out.commands)
        if good>0 then
            out.status='ok'
        elseif malformedRoute>0 or badEntries>0 or anomalies>0 then
            -- Anomalies with nothing usable left: structurally invalid, NOT
            -- 'empty' -- an 'empty' sample is stored as validated and would
            -- actively clear the group's confirmed route (v103 contract).
            out.status='invalid'
            failCheck=malformedRoute>0 and 'route_entry'
                or (badEntries>0 and 'entry_not_table' or 'key_structure')
        else
            out.status='empty'
        end
    end)
    if not ok then out.status='unavailable'; out.commands={}; failCheck='exception' end
    if out.status~='ok' then out.commands={} end
    -- v121: bounded WARN pinning the structural trigger the whole-queue checks
    -- used to swallow silently. >=300-tick spacing on snapshot.tick (UI has no
    -- GetGameTick); a call-count fallback when the tick is unavailable. The
    -- type guard keeps stock test harnesses (no WARN global) working.
    if failCheck and type(WARN)=='function' then
        local due
        if observedTick>0 then
            due = not captureWarnTick or observedTick-captureWarnTick>=300
            if due then captureWarnTick=observedTick end
        else
            captureWarnCount=captureWarnCount+1
            due = captureWarnCount==1 or math.mod(captureWarnCount,100)==0 -- Lua 5.0: math.mod, not math.fmod
        end
        if due then
            WARN('[PSG_PLAYTEST_UI] capture_invalid check=' .. tostring(failCheck)
                .. ' entity=' .. scalar(snapshot.entityId)
                .. ' tick=' .. tostring(observedTick))
        end
    end
    return out
end
function D.Emit(snapshot,army,resolve,write)
    local rows=0
    local function inspect(id,role,limit)
        local ok,err=pcall(function()
            local u=resolve(id)
            if not u or u:IsDead() or u:GetArmy()~=army then
                write('[PSG_ROUTE_DIAG] role=' .. role .. ' entity=' .. scalar(id) .. ' unavailable'); rows=rows+1; return
            end
            local q=u:GetCommandQueue()
            if type(q)~='table' then error('queue_unavailable') end
            write('[PSG_ROUTE_DIAG] role=' .. role .. ' entity=' .. scalar(id)
                .. ' count=' .. table.getn(q) .. ' truncated=' .. tostring(table.getn(q)>limit))
            rows=rows+1
            for i=1,math.min(limit,table.getn(q)) do
                local c=q[i]
                if type(c)=='table' then
                    local p=c.position or {}
                    write('[PSG_ROUTE_DIAG] entity=' .. scalar(id) .. ' entry=' .. i
                        .. ' type=' .. scalar(c.type) .. ' command_id=' .. scalar(c.ID)
                        .. ' x=' .. scalar(p[1] or p.x) .. ' z=' .. scalar(p[3] or p.z))
                    rows=rows+1
                end
            end
        end)
        if not ok then
            write('[PSG_ROUTE_DIAG] role=' .. role .. ' entity=' .. scalar(id) .. ' read_failed')
            rows=rows+1
        end
    end
    if not snapshot or not snapshot.entityId then return 0 end
    inspect(snapshot.entityId,'factory',32)
    for i,unit in ipairs(snapshot.diagnosticUnits or {}) do
        if i>8 then break end
        inspect(unit.entityId,'candidate',4)
    end
    return rows
end
function GetRouteDiagnostics() return D end
return D
