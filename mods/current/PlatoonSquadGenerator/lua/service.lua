-- Entry point refuses observers and requests from AI armies. Survival/co-op
-- modes (Roguelike, wave survival) may mark additional armies as Human even
-- though only one real player is present; the old n==1 count rejected those
-- games entirely (game_28270754: 118 unauthorized_source rejections, button
-- and factory dead). Now any Human-marked source is accepted; the runtime
-- binds to the first such army on first request and ignores the rest.
local runtime = false
local army = false
local function Authorized(source)
    if type(source)~='number' or not ArmyBrains or not ArmyBrains[source] then return false end
    local brain=ArmyBrains[source]
    if not brain.Human then return false end
    return true
end
local lastStatusWarning=false
-- Sync is an engine-owned per-tick envelope, not durable request storage.
local saveReplies={}
local function Publish(message,requestId,groupId)
    if not runtime or not army then return end
    local ok,snapshot,counters,groups=pcall(function() return runtime:Snapshot(army,groupId),runtime:Counters(army),runtime:Groups(army) end)
    if ok then
        local tick=GetGameTick()
        local replies={}
        for _,reply in ipairs(saveReplies) do table.insert(replies,reply) end
        local payload={army=army,snapshot=snapshot,counters=counters,groups=groups,message=message,requestId=requestId}
        if requestId then
            if table.getn(replies)>=8 then table.remove(replies,1) end
            table.insert(replies,{army=army,snapshot=snapshot,counters=counters,groups=groups,message=message,requestId=requestId})
        end
        saveReplies=replies
        payload.replies=replies; payload.replyTick=tick
        Sync.SquadAssemblyPlaytest=payload
        lastStatusWarning=false
    else
        if not lastStatusWarning or GetGameTick()-lastStatusWarning>=100 then
            WARN('[PSG_PLAYTEST] status_failed: ' .. tostring(snapshot)); lastStatusWarning=GetGameTick()
        end
        Sync.SquadAssemblyPlaytest={army=army,message={key='status_unavailable',args={}}}
    end
end
function Request(Runtime, source, action, units, point, data)
    if not Authorized(source) then
        WARN('[PSG_PLAYTEST] request_rejected unauthorized_source')
        return
    end
    -- Once the runtime is bound to an army, ignore requests from a different
    -- army (e.g. a co-op ally or a survival-mode Human-marked AI). This keeps
    -- the single-runtime design while allowing survival/co-op game types.
    if runtime and army~=source then return end
    if action~='native_route_observe' then LOG('[PSG_PLAYTEST] request action=' .. tostring(action)) end
    if not runtime then
        runtime=Runtime.New(); army=source
        ForkThread(function()
            while true do
                WaitTicks(10)
                if Authorized(army) then
                    runtime:Tick()
                    local ok,err=pcall(Publish)
                    if not ok then WARN('[PSG_PLAYTEST] status_failed: ' .. tostring(err)) end
                else
                    for _,g in ipairs(runtime.groups) do
                        if g.enabled and not g.fault then runtime:Fail(g,'human_army_changed') end
                    end
                end
            end
        end)
    end
    local ok, message=pcall(function() return runtime:Action(source,action,units,point,data) end)
    if not ok then
        local g=runtime.current[source]
        if g and action~='native_route_observe' then runtime:Fail(g,'action_failed: ' .. tostring(message)) end
        message={key='action_failed',args={}}
    end
    if action=='native_route_observe' then message=nil end
    local requestId=type(data)=='table' and data.requestId or nil
    Publish(message,requestId,requestId and data.groupId or nil)
end
