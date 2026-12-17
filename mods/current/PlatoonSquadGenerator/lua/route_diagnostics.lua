-- Read-only, explicitly requested native UI observations. No orders or hooks.
local D={}
local function scalar(value)
    if type(value)=='number' and value==value and math.abs(value)<1e12 then return tostring(value) end
    if type(value)=='string' then return string.sub(string.gsub(value,'[^%w_%-]','?'),1,40) end
    return '?'
end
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
    local observedTick=snapshot.tick or 0
    local out={entityId=snapshot.entityId,observedTick=observedTick,status='unavailable',commands={}}
    local ok=pcall(function()
        local u=resolve(snapshot.entityId)
        if not u or u:IsDead() or u:GetArmy()~=army then return end
        local q=u:GetCommandQueue()
        if type(q)~='table' then return end
        local n=table.getn(q)
        if n>32 then out.status='overflow'; return end
        local entries=0
        for k in pairs(q) do
            entries=entries+1
            if entries>32 or type(k)~='number' or k<1 or k>n or k~=math.floor(k) then out.status='invalid'; return end
        end
        if entries~=n then out.status='invalid'; return end
        for i=1,n do
            local c=q[i]
            if type(c)~='table' then out.status='invalid'; out.commands={}; return end
            local ctype=c.type
            -- Capture only route-type commands (Move/FormMove/Patrol/FormPatrol/
            -- Attack/FormAttack/AggressiveMove/FormAggressiveMove) with no entity
            -- target. Entity-targeted commands (attack-entity, guard, repair) and
            -- non-route commands (Build, Stop) are SKIPPED individually, not
            -- rejected: one unsupported entry must not invalidate the rest.
            local isRoute=false
            if type(ctype)=='string' and not (c.target or c.Target or c.entityId) then
                if ctype=='Move' or ctype=='FormMove' or ctype=='Patrol' or ctype=='FormPatrol'
                   or ctype=='Attack' or ctype=='FormAttack'
                   or ctype=='AggressiveMove' or ctype=='FormAggressiveMove' then
                    isRoute=true
                end
            end
            if isRoute then
                if type(c.position)~='table' then out.status='invalid'; out.commands={}; return end
                local p=c.position
                if type(c.ID)~='number' or c.ID~=c.ID or c.ID<0 or c.ID>2147483647 or c.ID~=math.floor(c.ID)
                    or type(p[1])~='number' or p[1]~=p[1] or math.abs(p[1])>8192
                    or type(p[3])~='number' or p[3]~=p[3] or math.abs(p[3])>8192 then
                    out.status='invalid'; out.commands={}; return
                end
                local y=p[2]
                if type(y)~='number' or y~=y or math.abs(y)>=8192 then y=nil end
                table.insert(out.commands,{type=ctype,ID=c.ID,position={p[1],y,p[3]}})
            end
        end
        out.status=table.getn(out.commands)==0 and 'empty' or 'ok'
    end)
    if not ok then out.status='unavailable'; out.commands={} end
    if out.status~='ok' then out.commands={} end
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
