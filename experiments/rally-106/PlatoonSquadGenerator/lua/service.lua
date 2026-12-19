-- Multiplayer entry point. Each Human army gets its own runtime; the sim is
-- deterministic across all clients, so multiple independent runtimes — each
-- managing only its own army's units — cannot desync. The tick loop iterates
-- armies in index order (1..N) for deterministic processing. Survival/co-op
-- modes that mark extra armies as Human are handled the same way: each Human
-- army that sends a request gets its own runtime and its own Sync slot.
local D=rawget(_G,'PSGChainDiagnostics106')
if type(D)~='table' then
    for _,mod in pairs(__active_mods or {}) do
        if type(mod)=='table' and type(mod.uid)=='string'
            and string.find(mod.uid,'^platoon_squad_generator_%d+$') then
            local module=import(mod.location .. '/lua/chain_diagnostics.lua')
            local get=rawget(module,'GetChainDiagnostics')
            if type(get)=='function' then D=get()
            elseif type(rawget(module,'Wrap'))=='function' then D=module end
            if type(D)=='table' then rawset(_G,'PSGChainDiagnostics106',D) end
            break
        end
    end
end
if type(D)~='table' then error('PSG chain diagnostics unavailable',0) end
local runtimes={}       -- army → {rt, saveReplies, message, requestId}
local tickStarted=false
local function Authorized(source)
    if type(source)~='number' or not ArmyBrains or not ArmyBrains[source] then return false end
    return ArmyBrains[source].Human==true
end
local lastStatusWarning=false
local function Publish()
    local armies={}
    local tick=GetGameTick()
    local n=ArmyBrains and table.getn(ArmyBrains) or 0
    for army=1,n do
        local entry=runtimes[army]
        if entry then
            local rt=entry.rt
            local ok,snapshot,counters,groups=D.Pcall(function()
                return rt:Snapshot(army,entry.groupId),rt:Counters(army),rt:Groups(army)
            end)
            if ok then
                local replies={}
                for _,r in ipairs(entry.saveReplies) do table.insert(replies,r) end
                local requestId=entry.requestId
                if requestId then
                    if table.getn(replies)>=8 then table.remove(replies,1) end
                    table.insert(replies,{army=army,snapshot=snapshot,counters=counters,
                        groups=groups,message=entry.message,requestId=requestId})
                end
                entry.saveReplies=replies
                armies[army]={army=army,snapshot=snapshot,counters=counters,
                    groups=groups,message=entry.message,requestId=requestId,
                    replies=replies,replyTick=tick}
                entry.message=nil; entry.requestId=nil; entry.groupId=nil
                lastStatusWarning=false
            else
                armies[army]={army=army,message={key='status_unavailable',args={}}}
                if not lastStatusWarning or GetGameTick()-lastStatusWarning>=100 then
                    WARN('[PSG_PLAYTEST] status_failed: ' .. tostring(snapshot)); lastStatusWarning=GetGameTick()
                end
            end
        end
    end
    Sync.SquadAssemblyPlaytest={armies=armies,tick=tick}
end
function Request(Runtime, source, action, units, point, data)
    if not Authorized(source) then
        WARN('[PSG_PLAYTEST] request_rejected unauthorized_source')
        return
    end
    if action~='native_route_observe' then LOG('[PSG_PLAYTEST] request action=' .. tostring(action) .. ' army=' .. tostring(source)) end
    local entry=runtimes[source]
    if not entry then
        entry={rt=Runtime.New(),saveReplies={}}
        runtimes[source]=entry
    end
    if not tickStarted then
        tickStarted=true
        local tickBody=D.Wrap('service.tick',function()
            local n=ArmyBrains and table.getn(ArmyBrains) or 0
            for army=1,n do
                local e=runtimes[army]
                if e then
                    if Authorized(army) then
                        e.rt:Tick()
                    else
                        for _,g in ipairs(e.rt.groups) do
                            if g.enabled and not g.fault then e.rt:Fail(g,'human_army_changed') end
                        end
                    end
                end
            end
            local ok,err=D.Pcall(Publish)
            if not ok then WARN('[PSG_PLAYTEST] status_failed: ' .. tostring(err)) end
        end)
        ForkThread(function()
            while true do
                -- Yield stays outside every diagnostic pcall/wrapper.
                WaitTicks(10)
                tickBody()
            end
        end)
    end
    local rt=entry.rt
    local ok, message=D.Pcall(function() return rt:Action(source,action,units,point,data) end)
    if not ok then
        local g=rt.current[source]
        if g and action~='native_route_observe' then rt:Fail(g,'action_failed: ' .. tostring(message)) end
        message={key='action_failed',args={}}
    end
    if action=='native_route_observe' then message=nil end
    entry.message=message
    entry.requestId=type(data)=='table' and data.requestId or nil
    if action=='influence_cycle' or action=='influence_set' then
        -- Global mode still has an optional group address for the reply.  In
        -- particular, do not replace a root-lost tombstone with whichever
        -- group happens to be current when the periodic publish runs.
        entry.groupId=type(data)=='table' and data.groupId or nil
    else
        entry.groupId=entry.requestId and type(data)=='table' and data.groupId or nil
    end
    Publish()
end

-- Only the yielding ForkThread shell is deliberately unwrapped: pcall around
-- WaitTicks would change coroutine semantics. Its non-yielding tickBody is wrapped.
Authorized=D.Wrap('service.Authorized',Authorized)
Publish=D.Wrap('service.Publish',Publish)
Request=D.Wrap('service.Request',Request)
