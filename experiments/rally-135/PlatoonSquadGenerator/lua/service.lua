-- Multiplayer entry point. Each Human army gets its own runtime; the sim is
-- deterministic across all clients, so multiple independent runtimes — each
-- managing only its own army's units — cannot desync. The tick loop iterates
-- armies in index order (1..N) for deterministic processing. Survival/co-op
-- modes that mark extra armies as Human are handled the same way: each Human
-- army that sends a request gets its own runtime and its own Sync slot.
local D=rawget(_G,'PSGChainDiagnostics108')
if type(D)~='table' then
    for _,mod in pairs(__active_mods or {}) do
        if type(mod)=='table' and type(mod.uid)=='string'
            and string.find(mod.uid,'^platoon_squad_generator_%d+$') then
            local module=import(mod.location .. '/lua/chain_diagnostics.lua')
            local get=rawget(module,'GetChainDiagnostics')
            if type(get)=='function' then D=get()
            elseif type(rawget(module,'Wrap'))=='function' then D=module end
            if type(D)=='table' then rawset(_G,'PSGChainDiagnostics108',D) end
            break
        end
    end
end
if type(D)~='table' then error('PSG chain diagnostics unavailable',0) end

-- v110: FA/LuaPlus reports engine functions as 'cfunction'.  Anything the
-- engine provides must be tested with this helper, never with 'function'.
local function callable(value)
    local t=type(value)
    return t=='function' or t=='cfunction'
end
-- v107: bounded perf counters. A missing perf module must never stop the mod,
-- so every call below goes through this no-op table instead of raw indexing.
local Perf
do
    local location=nil
    for _,mod in pairs(__active_mods or {}) do
        if type(mod)=='table' and type(mod.uid)=='string'
            and string.find(mod.uid,'^platoon_squad_generator_%d+$') then
            location=mod.location; break
        end
    end
    if location then
        -- v108: FAF's import() returns the module ENVIRONMENT, not the table the
        -- file returns. perf.lua therefore exposes GetPerf(); the 107 build only
        -- read the import result and silently found no counters at all
        -- (game_28292236.log contains zero [PSG_PERF] lines).
        local ok,module=D.Pcall(import,location .. '/lua/perf.lua')
        if ok and type(module)=='table' then
            local accessor=rawget(module,'GetPerf')
            if type(accessor)=='function' then
                local okPerf,resolved=D.Pcall(accessor)
                if okPerf and type(resolved)=='table' then Perf=resolved end
            end
            if type(Perf)~='table' and type(rawget(module,'Add'))=='function' then Perf=module end
        end
        if type(Perf)=='table' then
            local apiTypes='none'
            if callable(Perf.ApiTypes) then local okT,value=D.Pcall(Perf.ApiTypes); if okT then apiTypes=tostring(value) end end
            D.Pcall(LOG,'[PSG_PERF] sim_init status=ok path='..tostring(location)..' api '..tostring(apiTypes))
        else
            D.Pcall(WARN,'[PSG_PERF] sim_init status=unavailable path='..tostring(location))
        end
    else
        D.Pcall(WARN,'[PSG_PERF] sim_init status=no_mod_location')
    end
end
if type(Perf)~='table' then
    local function noop() end
    Perf={Add=noop,Count=noop,Report=function() return false end,Frame=noop,
        FrameReport=function() return false end,SlowFrame=function() return false end,
        Now=function() return nil end,Since=function() return nil end,
        SnapshotOf=function() return {n=0,total=0,max=0,count=0} end}
end
local runtimes={}       -- army → {rt, saveReplies, message, requestId}
local tickStarted=false
-- Publish is a full payload rebuild plus a Sync serialization every tick
-- window. v107 skips an identical payload and only refreshes it on a heartbeat,
-- which keeps the payload younger than UI_ROUTE_STALE_TICKS (120) in the UI.
local PUBLISH_HEARTBEAT=30
local published=nil
local publishTick=nil
-- How long an answer stays in the payload. The panel reads every Sync; the copies only
-- cover several requests answered in one tick, and each one carries a whole snapshot.
local REPLY_KEEP_TICKS=50
local ACK_MAX=16
-- Payload fields that only carry a sim tick for UI staleness. They change on
-- every publish and must not count as a content change, or the skip below
-- could never trigger. An answer to a request forces its own publish.
-- v131: waitTicks grew every pass while a squad was gathering and republished the whole
-- payload each time (28312040: 341 publishes to 69 skips), and no reader uses it.
local VOLATILE_FIELDS={tick=true,replyTick=true,replies=true,acks=true,message=true,requestId=true,
    waitTicks=true,observedTick=true,receivedTick=true,lastTick=true}
-- v131: compare with the payload published last. The text signature used before stopped at
-- the fourth level, so the production status and every field of a group row waited for the
-- heartbeat; at full depth it would sort and concatenate all of it each pass. This walk
-- allocates nothing and stops at the first difference.
local function SamePayload(a,b)
    if type(a)~='table' or type(b)~='table' then return a==b end
    for key,value in pairs(a) do
        if not VOLATILE_FIELDS[key] and not SamePayload(value,b[key]) then return false end
    end
    for key in pairs(b) do
        if not VOLATILE_FIELDS[key] and a[key]==nil then return false end
    end
    return true
end
local function Authorized(source)
    if type(source)~='number' or not ArmyBrains or not ArmyBrains[source] then return false end
    return ArmyBrains[source].Human==true
end
-- v131: one short answer per command of the panel, so that every button knows its own.
local function RecentAcks(entry,tick)
    local list={}
    for _,ack in ipairs(entry.acks or {}) do
        if ack.at<=tick and tick-ack.at<REPLY_KEEP_TICKS then table.insert(list,ack) end
    end
    entry.acks=list
    local out={}
    for _,ack in ipairs(list) do table.insert(out,{id=ack.id,message=ack.message}) end
    return out
end
local lastStatusWarning=false
local function Publish()
    local armies={}
    local tick=GetGameTick()
    local n=ArmyBrains and table.getn(ArmyBrains) or 0
    local forced=false
    for army=1,n do
        local entry=runtimes[army]
        if entry then
            local rt=entry.rt
            -- A request or a pending message must always reach the UI, even when
            -- the rest of the payload is unchanged.
            if entry.message~=nil or entry.requestId~=nil then forced=true end
            local started=Perf.Now()
            local ok,snapshot,counters,groups=D.Pcall(function()
                return rt:Snapshot(army,entry.groupId),rt:Counters(army),rt:Groups(army)
            end)
            Perf.Add('payload',Perf.Since(started))
            if ok then
                local replies={}
                for _,r in ipairs(entry.saveReplies) do
                    if r.at<=tick and tick-r.at<REPLY_KEEP_TICKS then table.insert(replies,r) end
                end
                local requestId=entry.requestId
                if requestId then
                    if table.getn(replies)>=8 then table.remove(replies,1) end
                    table.insert(replies,{army=army,snapshot=snapshot,counters=counters,
                        groups=groups,message=entry.message,requestId=requestId,at=tick})
                end
                entry.saveReplies=replies
                armies[army]={army=army,snapshot=snapshot,counters=counters,
                    groups=groups,message=entry.message,requestId=requestId,
                    replies=replies,replyTick=tick,acks=RecentAcks(entry,tick)}
                entry.message=nil; entry.requestId=nil; entry.groupId=nil
                lastStatusWarning=false
            else
                armies[army]={army=army,message={key='status_unavailable',args={}},acks=RecentAcks(entry,tick)}
                if not lastStatusWarning or GetGameTick()-lastStatusWarning>=100 then
                    WARN('[PSG_PLAYTEST] status_failed: ' .. tostring(snapshot)); lastStatusWarning=GetGameTick()
                end
            end
        end
    end
    local payload={armies=armies,tick=tick}
    -- Measured under its old name: if it ever costs more than the Sync it avoids,
    -- the perf log will show it instead of hiding the regression.
    local compareStart=Perf.Now()
    local compared,same=D.Pcall(SamePayload,armies,published)
    Perf.Add('signature',Perf.Since(compareStart))
    local heartbeat=not publishTick or tick<publishTick or tick-publishTick>=PUBLISH_HEARTBEAT
    if compared and same and not forced and not heartbeat then
        Perf.Count('publish_skip')
        return
    end
    published=armies
    publishTick=tick
    Perf.Count('publish')
    Sync.SquadAssemblyPlaytest=payload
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
        local iterations=0
        local tickBody=D.Wrap('service.tick',function()
            local started=Perf.Now()
            local n=ArmyBrains and table.getn(ArmyBrains) or 0
            for army=1,n do
                local e=runtimes[army]
                if e then
                    if Authorized(army) then
                        local armyStart=Perf.Now()
                        e.rt:Tick()
                        Perf.Add('runtime',Perf.Since(armyStart))
                    else
                        for _,g in ipairs(e.rt.groups) do
                            if g.enabled and not g.fault then e.rt:Fail(g,'human_army_changed') end
                        end
                    end
                end
            end
            local publishStart=Perf.Now()
            local ok,err=D.Pcall(Publish)
            Perf.Add('publish',Perf.Since(publishStart))
            Perf.Add('tick',Perf.Since(started))
            Perf.Count('window')
            if not ok then WARN('[PSG_PLAYTEST] status_failed: ' .. tostring(err)) end
            -- One compact sim line per 30 s of game time (300 x WaitTicks(10)).
            -- The report budget inside perf.lua stops this after 60 windows.
            iterations=iterations+1
            if iterations>=300 then
                iterations=0
                local groups=0
                for army=1,n do
                    if runtimes[army] then groups=groups+table.getn(runtimes[army].rt.groups) end
                end
                Perf.Report('[PSG_PERF] sim','groups='..tostring(groups))
            end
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
    -- v108: order hints and native-route observations are sim-side triggers.
    -- The UI does not wait for them, so publishing a full payload for every
    -- issued order only cost sim time, Sync traffic and a UI Render
    -- (game_28292236 issued 215 hints in one session).
    if action=='order_hint' or action=='native_route_observe' then
        Perf.Count(action=='order_hint' and 'hint' or 'observe')
        return
    end
    if type(data)=='table' and type(data.ackId)=='number' then
        entry.acks=entry.acks or {}
        if table.getn(entry.acks)>=ACK_MAX then table.remove(entry.acks,1) end
        table.insert(entry.acks,{id=data.ackId,message=message,at=GetGameTick()})
    end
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

-- v131: contract with Supreme Commander Domain (docs/handoff/PROMPT-PSG-SCD-2026-12-23.md,
-- section 3). That mod restores destroyed buildings; it asks here whether a factory place
-- belongs to a group and reports the progress. FAF raises an error for an unknown global,
-- so the table is created with rawset and read there with rawget.
local bridgeUsed=false
local function BridgeContact(name)
    if bridgeUsed then return end
    bridgeUsed=true
    LOG('[PSG_PLAYTEST] bridge=used first_call='..name..' tick='..tostring(GetGameTick()))
end
local function BridgeOwns(army,x,z)
    BridgeContact('Owns')
    local entry=runtimes[army]
    if not entry then return false,false end
    return entry.rt:BridgeOwns(army,x,z)
end
local function BridgeNotify(event,army,x,z,unit)
    BridgeContact('Notify')
    local entry=runtimes[army]
    if entry then entry.rt:BridgeNotify(event,x,z,unit) end
end

-- Only the yielding ForkThread shell is deliberately unwrapped: pcall around
-- WaitTicks would change coroutine semantics. Its non-yielding tickBody is wrapped.
Authorized=D.Wrap('service.Authorized',Authorized)
Publish=D.Wrap('service.Publish',Publish)
Request=D.Wrap('service.Request',Request)
rawset(_G,'PSGFactoryBridge',{version=1,Owns=D.Wrap('service.BridgeOwns',BridgeOwns),
    Notify=D.Wrap('service.BridgeNotify',BridgeNotify)})
D.Pcall(LOG,'[PSG_PLAYTEST] bridge=ready version=1')
