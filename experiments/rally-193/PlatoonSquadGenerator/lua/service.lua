-- Multiplayer entry point. Each Human army gets its own runtime; the sim is
-- deterministic across all clients, so multiple independent runtimes — each
-- managing only its own army's units — cannot desync. The tick loop iterates
-- armies in index order (1..N) for deterministic processing. Survival/co-op
-- modes that mark extra armies as Human are handled the same way: each Human
-- army that sends a request gets its own runtime and its own Sync slot.
-- v193: an army that is not Human gets a runtime too when the engine lets the
-- requesting command source touch it (OkayToMessWithArmy -- the cheat-menu
-- switch to another army); see CheatAuthorized.
local D=rawget(_G,'PSGChainDiagnostics108')
if type(D)~='table' then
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
    if mod then
        local module=import(mod.location .. '/lua/chain_diagnostics.lua')
        local get=rawget(module,'GetChainDiagnostics')
        if type(get)=='function' then D=get()
        elseif type(rawget(module,'Wrap'))=='function' then D=module end
        if type(D)=='table' then rawset(_G,'PSGChainDiagnostics108',D) end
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
    if mod then location=mod.location end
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
local function NewRuntime(Runtime,army)
    local rt=Runtime.New(army)
    -- Diagnostic wrappers around older Runtime.New functions may not forward
    -- the optional army argument; the service still owns the correct identity.
    if type(rt)=='table' and rt.army==nil then rt.army=army end
    return rt
end
local tickStarted=false
-- v136: FAF's sim lane has a local focus, while a forked service thread can
-- run with focus -1. Remember the focus at module load and update it through
-- NoteFocusArmyChanged; do not read the thread's transient focus as the viewer.
-- The full canonical payload is still built identically on every client. Only
-- the table assigned to Sync is projected for the local viewer.
local viewerArmy=nil
local viewerKnown=false
local lastViewToken=nil
local function FocusValue()
    local ok,value=pcall(function() return GetFocusArmy() end)
    if not ok or type(value)~='number' or value~=value or value< -1 or value~=math.floor(value) then return nil end
    return value
end
local function SetViewer(value)
    if type(value)=='number' and value==value and value>=-1 and value==math.floor(value) then
        viewerArmy=value; viewerKnown=true
    else
        viewerArmy=nil; viewerKnown=false
    end
end
local function ReplayValue()
    local ok,value=pcall(function() return SessionIsReplay() end)
    -- A missing or malformed replay probe must not turn into a broadcast.
    if not ok or type(value)~='boolean' then return true end
    return value
end
SetViewer(FocusValue())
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
-- v193: an army that is not Human but that the engine lets this command source
-- touch -- the army the player switched to through the cheat menu.  The answer
-- of OkayToMessWithArmy inside a callback is the same on every client (the
-- command source travels with the callback; cheats are a session option), so
-- admitting the army here cannot diverge the runtimes.  The service tick has
-- no command source: the entry remembers that it was admitted this way.
local function CheatAuthorized(source)
    if type(source)~='number' or source~=source or source<1 or source~=math.floor(source)
        or not ArmyBrains or not ArmyBrains[source] then return false end
    local ok,allowed=pcall(function() return OkayToMessWithArmy(source) end)
    return ok==true and allowed==true
end
local function NewEntry(Runtime,army,cheat)
    local entry={rt=NewRuntime(Runtime,army),saveReplies={},mapVisibility=false,cheat=cheat==true}
    if entry.cheat then LOG('[PSG_PLAYTEST] cheat_army army=' .. tostring(army) .. ' runtime=created') end
    return entry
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
local lastMapVisibilityWarning=false
local function PointCopy(point)
    if type(point)~='table' or type(point[1])~='number' or type(point[2])~='number'
        or type(point[3])~='number' then return nil end
    return {point[1],point[2],point[3]}
end
-- Allied rows are a separate, minimal public projection. In particular they
-- never contain Snapshot, plans, replies, unit diagnostics or factory queues.
local function PublicRow(data)
    local row={army=data.army,mapVisibility=data.mapVisibility==true,groups={}}
    local groups=type(data.groups)=='table' and data.groups or {}
    for _,g in ipairs(groups) do
        local public={id=g.id}
        local rally=PointCopy(g.rally)
        if rally then public.rally=rally end
        if row.mapVisibility then
            local route={}
            local source=type(g.route)=='table' and g.route or {}
            for _,step in ipairs(source) do
                if type(step)=='table' then
                    local position=PointCopy(step.position)
                    if position then table.insert(route,{action=step.action,position=position}) end
                end
            end
            if table.getn(route)>0 then public.route=route end
        end
        table.insert(row.groups,public)
    end
    return row
end
local function Allied(viewer,army)
    local ok,value=pcall(function() return IsAlly(viewer,army) end)
    return ok and value==true
end
local function VisiblePayload(armies,replay)
    local visible={}
    local token=replay and 'replay' or viewerKnown and tostring(viewerArmy) or 'unknown'
    if replay or not viewerKnown or type(viewerArmy)~='number' or viewerArmy<1 then return visible,token end
    for army,data in pairs(type(armies)=='table' and armies or {}) do
        if army==viewerArmy then
            visible[army]=data
        elseif Allied(viewerArmy,army) then
            visible[army]=PublicRow(data)
        end
    end
    return visible,token
end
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
            if entry.message~=nil or entry.requestId~=nil or entry.forcePublish then forced=true end
            local started=Perf.Now()
            local ok,snapshot,counters,groups=D.Pcall(function()
                return rt:Snapshot(army,entry.groupId),rt:Counters(army),
                    rt:Groups(army,entry.mapVisibility==true or entry.includeOwnRoutes==true)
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
                    groups=groups,message=entry.message,requestId=requestId,mapVisibility=entry.mapVisibility==true,
                    replies=replies,replyTick=tick,acks=RecentAcks(entry,tick)}
                entry.message=nil; entry.requestId=nil; entry.groupId=nil; entry.forcePublish=nil
                lastStatusWarning=false
            else
                armies[army]={army=army,message={key='status_unavailable',args={}},acks=RecentAcks(entry,tick)}
                if not lastStatusWarning or GetGameTick()-lastStatusWarning>=100 then
                    WARN('[PSG_PLAYTEST] status_failed: ' .. tostring(snapshot)); lastStatusWarning=GetGameTick()
                end
            end
        end
    end
    -- Compare the canonical full payload, not the viewer projection. Otherwise
    -- two clients could make different publish/skip decisions and the sim-side
    -- bookkeeping would depend on a local UI focus.
    local replay=ReplayValue()
    local projectionOk,visible,viewToken=D.Pcall(VisiblePayload,armies,replay)
    if not projectionOk then visible={}; viewToken='error' end
    local viewChanged=viewToken~=lastViewToken
    -- Measured under its old name: if it ever costs more than the Sync it avoids,
    -- the perf log will show it instead of hiding the regression.
    local compareStart=Perf.Now()
    local compared,same=D.Pcall(SamePayload,armies,published)
    Perf.Add('signature',Perf.Since(compareStart))
    local heartbeat=not publishTick or tick<publishTick or tick-publishTick>=PUBLISH_HEARTBEAT
    if compared and same and not forced and not heartbeat and not viewChanged then
        Perf.Count('publish_skip')
        return
    end
    published=armies
    publishTick=tick
    lastViewToken=viewToken
    Perf.Count('publish')
    Sync.SquadAssemblyPlaytest={armies=visible,tick=tick}
end
local function PublishViewOnly()
    -- Focus is local UI state, not a sim command. Do not run the full Publish
    -- here: it clears entry.message/requestId and would diverge runtimes between
    -- clients. Project the last canonical payload without touching those fields.
    -- lastViewToken deliberately stays unchanged, so the next periodic Publish
    -- is forced and replaces this provisional view with a fresh canonical one.
    local replay=ReplayValue()
    local ok,visible=D.Pcall(VisiblePayload,published or {},replay)
    if not ok then visible={} end
    Sync.SquadAssemblyPlaytest={armies=visible,tick=GetGameTick()}
end
local function NoteFocusArmyChanged(new,old)
    SetViewer(new)
    local ok,err=D.Pcall(PublishViewOnly)
    if not ok then WARN('[PSG_PLAYTEST] focus_publish_failed: ' .. tostring(err)) end
end
function Request(Runtime, source, action, units, point, data)
    local cheat=false
    if not Authorized(source) then
        cheat=CheatAuthorized(source)
        if not cheat then
            WARN('[PSG_PLAYTEST] request_rejected unauthorized_source')
            return
        end
    end
    if action=='map_visibility' then
        -- UI consent only. Do not call Runtime:Action, allocate a group id, or
        -- issue any unit/factory command. Invalid callbacks are rate-limited.
        if type(data)~='table' or type(data.value)~='boolean' then
            local tick=GetGameTick()
            if not lastMapVisibilityWarning or tick-lastMapVisibilityWarning>=300 then
                lastMapVisibilityWarning=tick
                WARN('[PSG_PLAYTEST] map_visibility_rejected reason=value_type army='..tostring(source))
            end
            return
        end
        local target=source; local targeted=false
        if data.army~=nil or data.revoke~=nil then
            -- Enabling is always source-only. A targeted callback is accepted
            -- only as an explicit fail-closed revocation; it can never grant
            -- another army permission to publish its route.
            if data.revoke~=true or data.value~=false or type(data.army)~='number'
                or not ArmyBrains[data.army] then
                local tick=GetGameTick()
                if not lastMapVisibilityWarning or tick-lastMapVisibilityWarning>=300 then
                    lastMapVisibilityWarning=tick
                    WARN('[PSG_PLAYTEST] map_visibility_rejected reason=invalid_revoke army='..tostring(source))
                end
                return
            end
            target=data.army; targeted=true
        end
        local entry=runtimes[target]
        if targeted and not entry then Publish(); return end
        if not entry then
            entry=NewEntry(Runtime,target,cheat); runtimes[target]=entry
        end
        if targeted then entry.mapVisibility=false; entry.includeOwnRoutes=false
        else entry.mapVisibility=data.value end
        entry.message=nil; entry.requestId=nil; entry.groupId=nil
        if not entry.mapVisibility then entry.saveReplies={} end
        entry.forcePublish=true
        D.Pcall(LOG,'[PSG_PLAYTEST] map_visibility army='..tostring(target)..' value='..tostring(entry.mapVisibility)
            ..' revoke='..tostring(targeted))
        Publish()
        return
    end
    if action=='route_view' then
        -- Local projection only: this never grants another army publication
        -- permission.  The public allied projection still checks mapVisibility.
        if type(data)~='table' or type(data.value)~='boolean' then
            local tick=GetGameTick()
            if not lastMapVisibilityWarning or tick-lastMapVisibilityWarning>=300 then
                lastMapVisibilityWarning=tick
                WARN('[PSG_PLAYTEST] route_view_rejected reason=value_type army='..tostring(source))
            end
            return
        end
        local entry=runtimes[source]
        if not entry then
            entry=NewEntry(Runtime,source,cheat); entry.includeOwnRoutes=false
            runtimes[source]=entry
        end
        entry.includeOwnRoutes=data.value
        entry.message=nil; entry.requestId=nil; entry.groupId=nil
        entry.forcePublish=true
        D.Pcall(LOG,'[PSG_PLAYTEST] route_view army='..tostring(source)..' value='..tostring(entry.includeOwnRoutes))
        Publish()
        return
    end
    if action~='native_route_observe' then LOG('[PSG_PLAYTEST] request action=' .. tostring(action) .. ' army=' .. tostring(source)) end
    local entry=runtimes[source]
    if not entry then
        entry=NewEntry(Runtime,source,cheat)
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
                    -- v193: a runtime admitted through the cheat-menu switch
                    -- (entry.cheat) keeps running: its army is not Human and
                    -- never will be, and the tick has no command source to ask.
                    if Authorized(army) or e.cheat then
                        local armyStart=Perf.Now()
                        e.rt:Tick()
                        Perf.Add('runtime',Perf.Since(armyStart))
                    else
                        -- Consent belongs to the Human army, not to a stale
                        -- runtime after a focus/army change.
                        e.mapVisibility=false; e.includeOwnRoutes=false; e.saveReplies={}; e.forcePublish=true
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
                -- v182: the long-lived tables in numbers next to the timings
                -- (docs/research/SCD-MEMORY-LEAK.md).  A missing or failing
                -- accessor costs the line nothing but these columns.
                local footprint=''
                local okF,text=D.Pcall(function()
                    local departures,dispatched,bindings,units=nil,0,0,0
                    for army=1,n do
                        local e=runtimes[army]
                        if e and type(e.rt.MemoryFootprint)=='function' then
                            local f=e.rt:MemoryFootprint()
                            departures=f.idleDepartures; dispatched=dispatched+f.dispatched
                            bindings=bindings+f.bindings; units=units+f.units
                        end
                    end
                    if departures==nil then return '' end
                    return ' units='..tostring(units)..' bindings='..tostring(bindings)
                        ..' dispatched='..tostring(dispatched)..' departures='..tostring(departures)
                end)
                if okF and type(text)=='string' then footprint=text end
                Perf.Report('[PSG_PERF] sim','groups='..tostring(groups)..footprint)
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
    if action=='influence_cycle' or action=='influence_set'
        or action=='control_toggle' or action=='control_set' then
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
CheatAuthorized=D.Wrap('service.CheatAuthorized',CheatAuthorized)
Publish=D.Wrap('service.Publish',Publish)
NoteFocusArmyChanged=D.Wrap('service.NoteFocusArmyChanged',NoteFocusArmyChanged)
Request=D.Wrap('service.Request',Request)
rawset(_G,'PSGFactoryBridge',{version=1,Owns=D.Wrap('service.BridgeOwns',BridgeOwns),
    Notify=D.Wrap('service.BridgeNotify',BridgeNotify)})
-- SimSync.lua looks this up dynamically, so a hook reload does not retain an
-- old service instance or wrap NoteFocusArmyChanged twice.
rawset(_G,'PSGService136',{NoteFocusArmyChanged=NoteFocusArmyChanged})
D.Pcall(LOG,'[PSG_PLAYTEST] bridge=ready version=1')
