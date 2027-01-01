-- Compact tabbed UI. Keep state in one table for Lua 5.0's 32-upvalue limit.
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
-- v110: FA/LuaPlus types engine functions (control methods, LOG, WARN) as
-- 'cfunction', not 'function'.  v107-v109 rejected the engine's own APIs, so
-- unit icons were never set, button faces never switched, and every [PSG_PERF]
-- report was silently dropped (game_28292578.log).
local function callable(value)
    local t=type(value)
    return t=='function' or t=='cfunction'
end

local S={Diagnostics=D,commands={},panel=false,armed=false,swallowed=false,Perf=false,
    buttonPos=false,
    snapshot={state='none',items={},route={},plans={},catalogue={}},
    draft={},dirty=false,draftGroup=false,planIndex=1,selectedBlueprint=false,
    -- v187: squads per group; the sim applies the same ceiling (MAX_PLANS).
    maxPlans=256,
    groups={},selectedRoute=false,tab='groups',Render=false,confirmImmediate=false}
-- v192: the ledger of the panel's own work, for the audit of game 28353737
-- (263 `send action=focus` lines against 51 in twenty minutes, and a client
-- heap that grew by 480 MiB in the same window).  Everything the panel sends,
-- receives, repaints and creates is counted here and written once per
-- LEDGER_INTERVAL ticks of GAME time as one `ui_summary` line -- not per
-- frame, not per event, and without the report cap of [PSG_PERF] (that cap
-- left the match without a UI figure after twelve minutes).  The line is
-- information only: nothing reads the ledger back, and no collection is
-- forced, so the heap figure is the one the game would have had anyway.
-- The functions live on S on purpose: Create already holds its 32 upvalues.
local LEDGER_INTERVAL=3000      -- 5 minutes of game time
local LEDGER_FIRST=600          -- the first line a minute in, as the baseline
local LEDGER_MAX_LINES=400      -- 33 hours; a bound, not a budget
local LEDGER_EVENTS={'focus','focus_same','focus_other','focus_unit','focus_foreign','focus_hidden',
    'selection','commands','order_hints','observes','syncs','ally_syncs','responses','renders','map_updates',
    'list_rebuilds','list_rows','icons','waitbars_made','waitbars_gone'}
local LEDGER_OBJECTS={'labels','circles','lines','meshes','counter_texts','frame_drivers','waitbars'}
S.LedgerReset=function()
    S.Ledger={interval={},total={},made={},gone={},lastTick=false,lines=0,sessionAt=0}
end
S.LedgerReset()
S.LedgerNote=function(name,amount)
    local ledger=S.Ledger
    if not ledger then return end
    amount=amount or 1
    ledger.interval[name]=(ledger.interval[name] or 0)+amount
    ledger.total[name]=(ledger.total[name] or 0)+amount
end
-- Objects the panel itself makes and destroys (the layers keep their own ledgers).
S.LedgerMade=function(kind,amount) local l=S.Ledger; if l then l.made[kind]=(l.made[kind] or 0)+(amount or 1) end end
S.LedgerGone=function(kind,amount) local l=S.Ledger; if l then l.gone[kind]=(l.gone[kind] or 0)+(amount or 1) end end
-- The game tick as the UI knows it: the engine's own GameTick() when it is
-- there (a number), else the tick of the last snapshot applied (every 3 s).
S.LedgerGameTick=function()
    local getter=rawget(_G,'GameTick')
    if callable(getter) then
        local ok,value=pcall(getter)
        if ok and type(value)=='number' and value==value then return value end
    end
    local snapshot=S.snapshot
    if type(snapshot)=='table' and type(snapshot.tick)=='number' then return snapshot.tick end
    return nil
end
-- created/destroyed/alive of one object kind, summed over the panel and its layers.
local function ledgerObjects(kind,layers)
    local made,gone=S.Ledger.made[kind] or 0,S.Ledger.gone[kind] or 0
    for _,layer in ipairs(layers) do
        made=made+(layer.created[kind] or 0); gone=gone+(layer.destroyed[kind] or 0)
    end
    return made,gone
end
S.LedgerLine=function(tick)
    local ledger=S.Ledger
    local layers={}
    for _,layer in ipairs({S.markers,S.counters}) do
        if type(layer)=='table' and callable(layer.Ledger) then
            local ok,value=pcall(layer.Ledger,layer)
            if ok and type(value)=='table' then layers[table.getn(layers)+1]=value end
        end
    end
    local seconds=math.floor((tick or 0)/10)
    local text='[PSG_PLAYTEST_UI] ui_summary n='..tostring(ledger.lines)
        ..' game='..string.format('%d:%02d:%02d',math.floor(seconds/3600),math.floor(math.mod(seconds,3600)/60),math.mod(seconds,60))
        ..' tick='..tostring(tick)..' session='..string.format('%.0f',S.uiClock or 0)
        ..' panel='..((S.panel and not S.panel:IsHidden()) and 'open' or 'closed')
        ..' hidden='..tostring(S.gameplayHidden==true)..' tab='..tostring(S.tab)
        ..' group='..tostring(S.snapshot and S.snapshot.id)..' groups='..tostring(table.getn(S.groups or {}))
        ..' route_mode='..tostring(S.legacyMap and S.mapMode or S.routeMode)
    for _,name in ipairs(LEDGER_EVENTS) do
        local n=ledger.interval[name] or 0
        if n>0 or name=='focus' or name=='syncs' or name=='renders' then text=text..' '..name..'='..tostring(n) end
    end
    local clears,updates=0,0
    for _,layer in ipairs(layers) do clears=clears+(layer.clears or 0); updates=updates+(layer.updates or 0) end
    text=text..' layer_clears='..tostring(clears-(ledger.layerClears or 0))..' layer_updates='..tostring(updates-(ledger.layerUpdates or 0))
    ledger.layerClears=clears; ledger.layerUpdates=updates
    text=text..' objects=created/destroyed/alive'
    ledger.alive=ledger.alive or {}
    for _,kind in ipairs(LEDGER_OBJECTS) do
        local made,gone=ledgerObjects(kind,layers)
        local before=ledger.alive[kind] or {made=0,gone=0}
        text=text..' '..kind..'='..tostring(made-before.made)..'/'..tostring(gone-before.gone)..'/'..tostring(made-gone)
        ledger.alive[kind]={made=made,gone=gone}
    end
    -- The panel's own OnFrame subscription (the toggle button) is always one.
    local driversMade,driversGone=ledgerObjects('frame_drivers',layers)
    text=text..' frame_subscriptions='..tostring(1+driversMade-driversGone)
    local heap=''
    if S.Perf and callable(S.Perf.HeapText) then
        local ok,value=pcall(S.Perf.HeapText)
        if ok and type(value)=='string' then heap=value end
    end
    if heap=='' then
        local probe=rawget(_G,'gcinfo')
        if callable(probe) then
            local ok,used=pcall(probe)
            if ok and type(used)=='number' then heap=' heap_kb='..tostring(math.floor(used)) end
        end
    end
    return text..heap
end
-- Called from the panel's OnFrame about once a second.  Game time, not session
-- time, spaces the lines: a paused game writes nothing new.
S.LedgerTick=function()
    local ledger=S.Ledger
    if not ledger or ledger.lines>=LEDGER_MAX_LINES then return false end
    local tick=S.LedgerGameTick()
    if type(tick)~='number' then return false end
    if not ledger.lastTick then
        if tick<LEDGER_FIRST then return false end
    elseif tick<ledger.lastTick+LEDGER_INTERVAL then return false
    end
    ledger.lastTick=tick; ledger.lines=ledger.lines+1
    local ok,line=pcall(S.LedgerLine,tick)
    if ok then D.Pcall(LOG,line) else D.Pcall(WARN,'[PSG_PLAYTEST_UI] ui_summary_failed: '..tostring(line)) end
    ledger.interval={}
    return ok
end
-- v192: why this `focus` is sent -- the selected unit against what the panel
-- already knows.  `same`: a factory of the group that is current already (the
-- sim changes nothing for it); `other`: a factory of another group; `unit`:
-- an own unit that is not a known factory (a squad member focuses its group,
-- anything else is refused by the sim); `foreign`: another army's unit;
-- `hidden`: sent while the game hides its interface (a cinematic).
S.FocusSource=function(unit,id)
    if S.gameplayHidden then return 'hidden' end
    local army=GetFocusArmy()
    local okArmy,owner=pcall(function() return unit:GetArmy() end)
    if okArmy and type(owner)=='number' and type(army)=='number' and owner~=army then return 'foreign' end
    local number=nil
    if type(id)=='number' then number=id
    elseif type(id)=='string' and string.find(id,'^%d+$') then number=tonumber(id) end
    local group=number and (S.factoryGroup or {})[number]
    if group==nil then return 'unit' end
    if S.snapshot and group==S.snapshot.id then return 'same' end
    return 'other'
end
-- v193: every request names the army the panel looks at.  After the cheat-menu
-- switch (SetFocusArmy) that is another army -- an AI's or an enemy's -- while
-- the command source the sim sees stays the client's own army.  The sim hook
-- asks the engine (OkayToMessWithArmy) whether this client may touch the named
-- army and falls back to the command source otherwise; the field is only a
-- request, never an authority.  An observer (focus -1) names nothing.
S.WithFocusArmy=function(args)
    local army=GetFocusArmy()
    if type(army)=='number' and army>=1 and army==math.floor(army) then args.focusArmy=army end
    return args
end
-- These fields describe the army, not the selected factory.  They must survive
-- a dirty editor and a `state='none'` snapshot, or the next edit uses an old
-- revision even though the sim has already accepted the previous one.
local ARMY_SNAPSHOT_FIELDS={'trajectoryOn','trajectoryRevision','trajectories','trajectoryUnfit',
    'experimentals','experimentalZone','experimentalWave','experimentalSuggest',
    'experimentalMerges','sacu'}
local function MergeArmySnapshot(target,source)
    if type(target)~='table' or type(source)~='table' then return end
    for _,key in ipairs(ARMY_SNAPSHOT_FIELDS) do
        if source[key]~=nil then target[key]=source[key] end
    end
end
-- Only a strictly newer army revision is evidence that a structural command
-- may have landed without its ack.  Older snapshots and snapshots which omit
-- the revision must leave the wait intact, or a duplicate command can be sent.
local function ReleaseStructuralWait(snapshot)
    if type(snapshot)~='table' then return end
    local trajectory=S.trajectoryPending
    if trajectory and type(snapshot.trajectoryRevision)=='number'
        and type(trajectory.globalRevision)=='number'
        and snapshot.trajectoryRevision>trajectory.globalRevision then
        S.trajectoryPending=nil
    end
    local experimental=S.experimentalPending
    if experimental and type(snapshot.experimentalZone)=='table'
        and type(snapshot.experimentalZone.revision)=='number'
        and type(experimental.revision)=='number'
        and snapshot.experimentalZone.revision>experimental.revision then
        S.experimentalPending=nil
    end
end
local function T(key,args) return S.L.Text(key,args,S.language) end
local function Copy(value)
    if type(value)~='table' then return value end
    local out={}; for k,v in pairs(value) do out[k]=Copy(v) end; return out
end
local function Equal(a,b)
    if type(a)~=type(b) then return false end
    if type(a)~='table' then return a==b end
    for k,v in pairs(a) do if not Equal(v,b[k]) then return false end end
    for k in pairs(b) do if a[k]==nil then return false end end
    return true
end
-- Sim and UI may represent the same EntityId as a decimal string or number.
-- Never use a failed conversion to make two unrelated selections match.
local function EntityNumber(id)
    local n
    if type(id)=='number' then n=id
    elseif type(id)=='string' and string.len(id)<=10 and string.find(id,'^%d+$') then n=tonumber(id)
    else return nil end
    if not n or n~=n or n<0 or n>4294967295 or n~=math.floor(n) then return nil end
    return n
end
local function SameEntityId(a,b)
    local x,y=EntityNumber(a),EntityNumber(b)
    return x~=nil and y~=nil and x==y
end
local function ResolveEntity(id)
    local number=EntityNumber(id)
    if number==nil then return nil end
    local function try(value)
        local ok,u=D.Pcall(GetUnitById,value)
        if not ok or not u then return nil end
        local idOk,actual=D.Pcall(function() return u:GetEntityId() end)
        if not idOk or not SameEntityId(actual,id) then return nil end
        return u
    end
    try=D.Wrap('ui.ResolveEntity.try',try)
    local u=try(id)
    if u then return u end
    local alternate=type(id)=='number' and tostring(number) or number
    return try(alternate)
end
-- Read-only selection mapping: never treat the last focused group as the
-- currently selected factory. Resolve assistants through the synced group list.
local function SelectedFactory()
    local selected=GetSelectedUnits() or {}
    if table.getn(selected)~=1 then return nil,nil,nil end
    local u=selected[1]
    local ok,id=D.Pcall(function()
        if u:IsDead() or u:GetArmy()~=GetFocusArmy() then return nil end
        return u:GetEntityId()
    end)
    if not ok or not id then return nil,nil,nil end
    local bpOk,bp=D.Pcall(function() return u:GetBlueprint() end)
    if not bpOk then bp=nil end
    local group=nil
    for _,g in ipairs(S.groups or {}) do
        if SameEntityId(g.rootEntityId,id) then group=g end
        for _,f in ipairs(g.factories or {}) do if SameEntityId(f.entityId,id) then group=g end end
    end
    local hash=type(bp)=='table' and bp.CategoriesHash or nil
    local isFactory=group~=nil or (type(hash)=='table' and hash.FACTORY==true)
    if not isFactory then return nil,nil,nil end
    return u,group,hash
end
-- Based on Supreme Commander Domain's SetButtonLit (MacJoystick): retain the
-- original faction-skinned button faces and use its own active face while on.
local function SetLit(button,lit)
    if not button then return end
    lit=lit==true
    if button.psgLit==lit then return end
    -- v120 audit: record the state only once the faces can actually be
    -- applied; otherwise a button without faces claims the state and never
    -- re-applies when the faces arrive later.
    local f=button.psgFaces
    if not f or not f.normal or not callable(button.SetNewTextures) then return end
    button.psgLit=lit
    local face=lit and (f.active or f.normal) or f.normal
    button:SetNewTextures(face,lit and face or f.active,lit and face or f.highlight,f.disabled)
    if callable(button.ApplyTextures) then button:ApplyTextures()
    elseif callable(button.SetTexture) then button:SetTexture(face) end
end
local function Send(action,point,extra)
    if action=='plans_save' then
        for _,plan in ipairs((extra or {}).plans or {}) do
            if table.getn(plan.items or {})==0 then S.notice:SetText(T('empty_plan')); return end
        end
    end
    if S.openingGroup and action~='focus' and action~='group_open' then
        S.notice:SetText(T('group_loading')); return
    end
    if S.dirty and (action=='power' or action=='configure' or action=='group_open' or action=='disable') then
        S.notice:SetText(T('dirty')); return
    end
    if action=='influence_cycle' then
        if S.influencePending then S.notice:SetText(T('group_loading')); return end
        S.influencePending=true; S.influenceWait=0
        -- Correlate the reply with this press.  A timed-out/late response must
        -- not clear a newer pending press or replace its newer snapshot.
        S.requestId=(S.requestId or 0)+1
        extra=extra or {}; extra.requestId=S.requestId
        S.influenceRequestId=S.requestId
    end
    if action=='control_set' then
        -- v138: the same correlation as the influence switch. A double press
        -- must not queue two global changes.
        if S.controlPending then S.notice:SetText(T('group_loading')); return end
        S.controlPending=true; S.controlWait=0
        S.requestId=(S.requestId or 0)+1
        extra=extra or {}; extra.requestId=S.requestId
        S.controlRequestId=S.requestId
    end
    if action=='production_enable' or action=='production_disable' or action=='power' or action=='repair' or action=='configure' or action=='group_open' then
        local now=S.uiClock or 0
        if S.togglePending or (S.lastToggleTime and now-S.lastToggleTime<0.35) then
            S.notice:SetText(T('group_loading')); return
        end
        S.lastToggleTime=now
    end
    local args=S.WithFocusArmy(extra or {}); args.action=action; args.point=point
    if action=='plans_save' or action=='plans_delete' then
        -- The draft belongs to the group it was opened from. The periodic
        -- snapshot is NOT authority here: it follows whatever unit happens to be
        -- selected, so using it refused a perfectly valid save whenever the
        -- player clicked anything else (playtest 28292236: "selection does not
        -- match the draft group" while the editor showed G#1).
        if not S.draftGroup then S.notice:SetText(T('no_group')); return end
        args.groupId=S.draftGroup
        -- Selection is optional provenance, not a precondition. The sim checks
        -- ownership, revision and the editor binding itself when it is sent.
        local selected=GetSelectedUnits() or {}
        if table.getn(selected)==1 then
            local okId,id=S.Diagnostics.Pcall(function() return selected[1]:GetEntityId() end)
            if okId and id~=nil then
                local belongs=false
                if SameEntityId(id,S.snapshot.id==S.draftGroup and S.snapshot.entityId) then belongs=true end
                for _,group in ipairs(S.groups or {}) do
                    if group.id==S.draftGroup then
                        if SameEntityId(group.rootEntityId,id) then belongs=true end
                        for _,factory in ipairs(group.factories or {}) do
                            if SameEntityId(factory.entityId,id) then belongs=true end
                        end
                    end
                end
                if belongs then args.editorEntityId=id
                else S.Diagnostics.Pcall(LOG,'[PSG_PLAYTEST_UI] plans_'..tostring(action)..
                    ' selection_ignored group='..tostring(S.draftGroup)..' entity='..tostring(id)) end
            end
        end
    end
    if action=='plans_save' or action=='plans_delete' then args.expectedRevision=args.expectedRevision or S.draftRevision end
    if not args.groupId and S.snapshot.id and action~='focus' and action~='configure' and action~='power' and action~='auto_scan' and action~='probe' then args.groupId=S.snapshot.id end
    if action=='plans_save' or action=='plans_delete' then
        if S.pendingSave then S.notice:SetText(T('save_waiting')); return end
        S.requestId=(S.requestId or 0)+1; args.requestId=S.requestId
        S.pendingSave={id=S.requestId,version=S.editVersion or 0,group=S.draftGroup}; S.saveWait=0
    end
    -- v131: the button that was pressed waits for the answer to this very command. The
    -- selection follow-up (`focus`) has no button and nobody waits for it.
    local source,command=S.clickSource,nil
    if action~='focus' then
        if source and source.psgWaitId and source.psgWaitGroup==args.groupId and not args.requestId then
            S.notice:SetText(T('command_waiting')); return
        end
        S.ackId=(S.ackId or 0)+1; args.ackId=S.ackId
        command={id=S.ackId,action=action,source=source,group=args.groupId,wait=0}
    end
    if action=='production_enable' or action=='production_disable' or action=='power' then
        S.togglePending=action; S.toggleWait=0; S.toggleAckId=args.ackId
    end
    -- Point placement is armed by the worldview handler.  The queue clears it
    -- explicitly for the final click; a Shift add must survive this generic send.
    if action~='focus' and action~='trajectory_point_add' then S.armed=false end
    -- v192: a focus line names the unit and the reason (FocusSource); the
    -- 28353737 lines were all `group=nil ... selected=nil` and told nothing.
    local note=''
    if action=='focus' then
        local focus=S.focusNote or {}
        S.focusNote=nil
        note=' entity='..tostring(focus.entity)..' source='..tostring(focus.source or 'selection')
        S.LedgerNote('focus'); S.LedgerNote('focus_'..tostring(focus.source or 'unit'))
    else
        S.LedgerNote('commands')
    end
    LOG('[PSG_PLAYTEST_UI] send action=' .. action .. ' army=' .. tostring(args.focusArmy) .. ' group=' .. tostring(args.groupId) .. ' draft=' .. tostring(S.draftGroup) .. ' selected=' .. tostring(args.editorEntityId) .. ' request=' .. tostring(args.requestId) .. note)
    local ok,err=D.Pcall(SimCallback,{Func='SquadAssemblyPlaytest',Args=args},true)
    if not ok then
        S.pendingSave=false; S.togglePending=false
        S.influencePending=false; S.influenceRequestId=nil
        S.controlPending=false; S.controlRequestId=nil; error(err)
    end
    if command then
        table.insert(S.commands,command)
        if source then
            source.psgWaitId=command.id; source.psgWaitGroup=args.groupId
            S.Diagnostics.Pcall(S.ShowWaiting,source,1)
        end
    end
end
local function Name(bp)
    if not S.nameIndex then
        S.nameIndex={}
        for key,definition in pairs(__blueprints or {}) do
            if type(definition)=='table' then
                local id=type(definition.BlueprintId)=='string' and definition.BlueprintId or key
                if type(id)=='string' then S.nameIndex[id]=definition end
            end
        end
    end
    local definition=S.nameIndex[bp]
    if definition then return LOC(definition.Description or (definition.General or {}).UnitName or bp) end
    return bp
end
local function Plan()
    return S.draft[S.planIndex]
end
local function Changed()
    S.editVersion=(S.editVersion or 0)+1
    S.dirty=true; S.confirmImmediate=false; S.confirmDelete=false; if S.notice then S.notice:SetText(T('dirty')) end
    if S.Render then S.Render() end
end
local rootCheckReasons={object_missing=true,dead_read_error=true,dead_confirmed=true,dead_unknown=true,
    owner_read_error=true,owner_unknown=true,owner_changed=true,id_read_error=true,id_type=true,
    blueprint_read_error=true,blueprint_type=true}
local rootCheckTypes={['nil']=true,boolean=true,number=true,string=true,table=true,userdata=true,
    ['function']=true,cfunction=true,thread=true}
local guardCheckReasons={retired=true,group_disabled=true,root_unowned=true,factory_unowned=true,
    automatic_ineligible=true,root_guarding=true,helper_guard_changed=true}
local function FaultText(fault,guardReason)
    if fault=='factory_or_guard_changed' and guardCheckReasons[guardReason] then
        return T('guard_check_'..guardReason)
    end
    if type(fault)~='string' or fault=='' then return T('fault_reason_unknown') end
    return T('fault_reason_line',{string.sub(T(fault),1,160)})
end
local function RootCheckText(reason,detail)
    local key=rootCheckReasons[reason] and reason or 'unknown'
    local text=T('root_check_'..key)
    if (key=='dead_unknown' or key=='owner_unknown' or key=='id_type' or key=='blueprint_type') then
        text=text..' ('..(rootCheckTypes[detail] and detail or '?')..')'
    end
    return text
end
-- v131: why a group without a main factory waits, and for what.
local awaitingKeys={choosing=true,scd=true,level=true,rebuild=true,released=true,transferred=true,gone=true}
local function AwaitingText(a)
    local key=awaitingKeys[a.key] and a.key or 'gone'
    local text
    if key=='scd' then text=T('awaiting_scd',{(a.from and a.from..' → ' or '')..tostring(a.to or '?')})
    elseif key=='level' then text=T('awaiting_level',{a.from or '?',a.missing and Name(a.missing) or a.to or '?'})
    elseif key=='rebuild' then text=T('awaiting_rebuild',{a.to or '?'})
    else text=T('awaiting_'..key) end
    return text..((a.units or 0)>0 and ' | '..T('awaiting_units',{a.units}) or '')
end
-- v132: how the squad differs from its plan while the factory lacks a level.
local function FillLines(fill,lines)
    if type(fill)~='table' then return end
    if fill.wait then table.insert(lines,T('fill_wait',{fill.lacks or '?'})) return end
    if fill.from then table.insert(lines,T('fill_skipped',{fill.from,fill.lacks or '?'})) end
    if fill.filled then table.insert(lines,T('fill_filled',{fill.filled})) end
end
-- Types the factory does not build yet are yellow: they may be planned, not built.
local FUTURE_FRAME,FUTURE_FRAME_IN,FUTURE_ICON='ffb58a1e','ffffc83d','ff8a6a1c'
-- v184: the factory column to the left of the panel (owner's sketch 04):
-- WIDTH px wide, GAP px off the panel, the group number on top and CELLS
-- icon cells of CELL px every STEP px below it. One table hung on S rather
-- than ten locals: Create already holds FAF's 32 upvalues (E-21) and S is
-- one of them. FRAME_ROOT marks the main factory, FRAME_HELPER a helper; a
-- lost link borrows FUTURE_FRAME.
S.Strip={WIDTH=56,GAP=4,CELLS=6,CELL=44,STEP=48,HEADER_TOP=8,HEADER_HEIGHT=30,CELLS_TOP=46,
    FRAME_ROOT='ff469eae',FRAME_HELPER='ff273342'}
-- v185: the player reads names, the log keeps the ids (owner, 2026-12-28).
-- Both are pure functions of the id (localization.lua), hung on S so that
-- Create, already at FAF's 32 upvalues (E-21), captures nothing new.
S.TrajectoryName=function(id) return S.L.TrajectoryName(id,S.language) end
S.GroupName=function(id) return S.L.GroupName(id,S.language) end
-- v186: the two-character code of a trajectory («A-1») for the column to the
-- right of the panel -- the same in both languages (localization.lua).
S.TrajectoryCode=function(id) return S.L.TrajectoryCode(id) end
-- The trajectory a group follows: the first one in snapshot order that lists
-- the group and is not switched off -- the same reading as Module.Assigned in
-- the sim, so the badge never claims a route the squads would not take.
S.GroupTrajectory=function(groupId)
    local wanted=tonumber(groupId)
    if wanted==nil then return nil end
    for _,t in ipairs((S.snapshot or {}).trajectories or {}) do
        if t.enabled~=false then
            for _,assigned in ipairs(t.groups or {}) do
                if tonumber(assigned)==wanted then return t end
            end
        end
    end
    return nil
end
-- «[Альфа]» for a group a trajectory lists, '' for a free group; WithBadge
-- appends it to a caption with one space.
S.GroupBadge=function(groupId)
    local t=S.GroupTrajectory(groupId)
    return t and T('group_badge',{S.TrajectoryName(t.id)}) or ''
end
S.WithBadge=function(caption,groupId)
    local badge=S.GroupBadge(groupId)
    if badge=='' then return caption end
    return caption..' '..badge
end
local rallySearchStates={waiting=true,waiting_first_arrival=true,paused=true,unknown=true,
    searching=true,capped=true,found=true}
-- Snapshot values are observations, not proof that idle candidates exist.
local function RallySearchLine(scan)
    if type(scan)~='table' then return T('rally_search_inactive') end
    local status=rallySearchStates[scan.status] and scan.status or 'unknown'
    local radius=scan.radius
    local r='?'
    if type(radius)=='number' and radius==radius and radius>=0 and radius<=60 then
        r=tostring(math.floor(radius*10+0.5)/10)
    end
    local counts=''
    if (status=='searching' or status=='capped' or status=='found')
        and type(scan.found)=='number' and type(scan.total)=='number'
        and scan.found==scan.found and scan.total==scan.total
        and scan.found>=0 and scan.total>=scan.found and scan.total<=512
        and scan.found==math.floor(scan.found) and scan.total==math.floor(scan.total) then
        counts=T('rally_search_tracked',{scan.found,scan.total})
    end
    return T('rally_search_line',{r,T('rally_search_'..status),counts})
end
local function Rows(list,rows)
    list.psgRowCount=table.getn(rows)
    local signature=table.concat(rows,'\n')
    if signature==list.psgSignature then
        if list.psgPaintSlider then list.psgPaintSlider() end
        return
    end
    list.psgSignature=signature
    list:DeleteAllItems(); for _,row in ipairs(rows) do list:AddItem(row) end
    S.LedgerNote('list_rebuilds'); S.LedgerNote('list_rows',table.getn(rows))
    if list.psgPaintSlider then list.psgPaintSlider() end
end
-- Maui visibility must be applied to the descendants explicitly. A hidden
-- Group alone is not a reliable visibility boundary for separately drawn controls.
-- One hover per control, whoever asks last. Button() already gives every button a
-- hover from its key; a caller that wants its own title and tip (unit cells, group
-- and factory cells, plan cards) used to add a second wrapper. Both wrappers ran on
-- MouseEnter, the inner one won, and its body was the raw key ('tip_unit_slot_7'):
-- the player saw a placeholder instead of the description. Now a later Help call
-- replaces the key and title of the single wrapper instead of stacking another one.
local function Help(control,key,title)
    if not control.psgHelpBase then
        control.psgHelpBase=control.HandleEvent or function() return false end
        local previous=control.psgHelpBase
        control:EnableHitTest(false)
        control.HandleEvent=function(self,event)
            if event.Type=='MouseEnter' then
                local k=self.psgHelpKey
                local text=type(self.psgHelpTitle)=='function' and self.psgHelpTitle() or self.psgHelpTitle or T(k)
                S.Tooltip.CreateMouseoverDisplay(self,{text=text,body=T('tip_' .. tostring(k))},1.2,true,320,true)
            elseif event.Type=='MouseExit' then S.Tooltip.DestroyMouseoverDisplay() end
            return previous(self,event)
        end
    end
    control.psgHelpKey=key
    control.psgHelpTitle=title
end
local function TreeVisible(root,visible)
    root:ApplyFunction(function(control)
        -- Native ItemList chrome is replaced by the flat trajectory slider.
        -- Never let a panel refresh resurrect that hidden scrollbar.
        if control.psgNativeChrome then control:Hide()
        elseif visible and not control.psgHidden and not control.psgSubHidden then control:Show()
        else control:Hide() end
    end)
end
local function PagesVisible()
    for key,page in pairs(S.pages) do TreeVisible(page,not S.panel:IsHidden() and key==S.tab) end
end
local function ShowTab(name)
    local zoneDrawArmed=S.armed=='experimental_zone_draw'
    S.tab=name; S.armed=false; S.armedExtra=nil; S.dragPoint=false; S.mapSignature=nil
    if S.LeaveTrajectoryPointMode then S.LeaveTrajectoryPointMode() end
    if S.EndTrajectoryPointMode then S.Diagnostics.Pcall(S.EndTrajectoryPointMode) end
    if S.CancelZoneDraw and (S.zoneDrag or zoneDrawArmed) then
        S.Diagnostics.Pcall(S.CancelZoneDraw)
    end
    -- Leaving a tab abandons any pending "press again to confirm". Without this
    -- a confirmation armed minutes ago was still live: press Delete, go do
    -- something else, come back, press once more - and it deleted immediately.
    -- Armed confirmations are dangerous because the second press is the one
    -- that acts, and the player no longer remembers arming the first.
    S.confirmDelete=false; S.confirmDiscard=false; S.confirmImmediate=false
    S.confirmClearGroup=false; S.confirmIdleRetryGroup=false
    if S.Tooltip then S.Tooltip.DestroyMouseoverDisplay() end
    S.Render()
end
-- v131: a command is answered by its id or gives up after COMMAND_TIMEOUT seconds of real
-- time. Until then its button is dimmed with a shrinking bar and does not send it again.
local COMMAND_TIMEOUT=5
local function EndCommand(index)
    local command=table.remove(S.commands,index)
    local source=command.source
    if source and source.psgWaitId==command.id then
        source.psgWaitId=nil; source.psgWaitGroup=nil
        S.Diagnostics.Pcall(S.ShowWaiting,source,nil)
    end
    if S.toggleAckId==command.id then S.togglePending=false; S.toggleAckId=nil end
    if S.trajectoryPending and S.trajectoryPending.ackId==command.id then S.trajectoryPending=nil end
    if S.experimentalPending and S.experimentalPending.ackId==command.id then S.experimentalPending=nil end
    return command
end
local function CommandAnswers(acks)
    local opened=nil
    for _,ack in ipairs(acks or {}) do
        for i=table.getn(S.commands),1,-1 do
            if S.commands[i].id==ack.id then
                local command=EndCommand(i)
                if command.action=='group_open' then opened=command.group end
            end
        end
    end
    return opened
end
local function CommandFrame(delta)
    for i=table.getn(S.commands),1,-1 do
        local command=S.commands[i]
        command.wait=command.wait+delta
        if command.wait>=COMMAND_TIMEOUT then
            EndCommand(i)
            local source=command.source
            WARN('[PSG_PLAYTEST_UI] command_timeout action='..tostring(command.action)..' id='..tostring(command.id))
            -- A save says it itself: the draft is still in the editor.
            if command.action~='plans_save' and command.action~='plans_delete' then
                S.notice:SetText(T('command_timeout',{source and source.psgName and T(source.psgName) or T('command_name')}))
            end
        elseif command.source and command.source.psgWaitId==command.id then
            S.Diagnostics.Pcall(S.ShowWaiting,command.source,1-command.wait/COMMAND_TIMEOUT)
        end
    end
end
local function Arm(action)
    S.armed=action; S.notice:SetText(T('pick',{T(action)}))
end
-- Multiplayer: the Sync payload is keyed by army. Each client's UI extracts
-- only its own army's data. The old single-army format (payload.army=X) is
-- still accepted so test mocks that don't use the armies table keep working.
-- The counters over the factories. While the game hides its interface (v186)
-- an empty list is painted instead: the labels go, the layer stays usable.
S.PaintCounters=function(counters,army)
    for _,item in ipairs({{name='counters',layer=S.counters,data=S.gameplayHidden and {} or (counters or {})}}) do
        if item.layer and not item.layer.psgDisabled then
            local layerStart=false
            if S.Perf then layerStart=S.Perf.Now() end
            local ok,err=D.Pcall(item.layer.Update,item.layer,item.data,army)
            if S.Perf and layerStart then S.Perf.Add(item.name,S.Perf.Since(layerStart)) end
            if not ok then item.layer.psgDisabled=true; D.Pcall(item.layer.Clear,item.layer); WARN('[PSG_PLAYTEST_UI] ' .. item.name .. '_disabled: ' .. tostring(err)) end
        end
    end
end
local function ApplyData(data, army)
    -- More than one sim action can publish in a tick. Process durable save
    -- replies before the last periodic/passive snapshot replaces the envelope.
    for _,reply in ipairs(data.replies or {}) do ApplyData(reply, army) end
    -- A late acknowledgement from a discarded/timed-out request must not
    -- switch groups or replace a newer draft. Periodic snapshots carry no ID.
    if data.requestId then
        local saveReply=S.pendingSave and data.requestId==S.pendingSave.id
        local influenceReply=S.influencePending and data.requestId==S.influenceRequestId
        local controlReply=S.controlPending and data.requestId==S.controlRequestId
        if not saveReply and not influenceReply and not controlReply then return end
    end
    -- Merge army-wide data before any group/draft early return.  A dirty squad
    -- editor must never freeze the trajectory or experimental revision.
    if type(data.snapshot)=='table' then
        if type(S.snapshot)~='table' then S.snapshot={} end
        MergeArmySnapshot(S.snapshot,data.snapshot)
        -- This must run before the dirty-editor early return: trajectory and
        -- experimental state belongs to the army, not to the open squad draft.
        ReleaseStructuralWait(data.snapshot)
    end
    if S.pendingSave and data.requestId==S.pendingSave.id and data.snapshot and data.snapshot.id~=S.pendingSave.group then
        S.pendingSave=false; S.notice:SetText(T('group_unavailable')); return
    end
    S.groups=data.groups or S.groups
    if S.dirty and data.snapshot and data.snapshot.id~=S.draftGroup then
        S.followRetry=true; S.notice:SetText(T('dirty')); S.Render(); return
    end
    if data.snapshot and data.snapshot.id~=S.snapshot.id then S.factoryOffset=0 end
    if data.snapshot then
        local arriving=data.snapshot
        -- Selecting a unit, empty ground or another player's unit makes the sim
        -- answer state='none'. Replacing the editor's snapshot with that dropped
        -- the draft group and the next save failed. Keep the editor's group and
        -- only refresh the army-wide fields of the arriving envelope.
        local arrivingHasGroup=arriving.id~=nil and arriving.state~='none'
        if not arrivingHasGroup and S.draftGroup~=nil and not S.dirty
            and type(S.snapshot)=='table' and S.snapshot.id~=nil then
            S.snapshot.autoScan=arriving.autoScan
            S.snapshot.influenceMode=arriving.influenceMode
            S.snapshot.influenceRevision=arriving.influenceRevision
            S.snapshot.controlOn=arriving.controlOn
            S.snapshot.controlRevision=arriving.controlRevision
            S.snapshot.tick=arriving.tick
            S.snapshot.reserveWaiting=arriving.reserveWaiting
        else
            S.snapshot=arriving
        end
    end
    S.groups=data.groups or S.groups
    if S.openingGroup and S.snapshot.id==S.openingGroup then S.tab='overview'; S.openingGroup=false end
    if S.openingGroup and data.message then
        if data.message.key=='opened' and S.snapshot.id==S.openingGroup then S.tab='overview'; S.openingGroup=false
        elseif data.message.key=='group_unavailable' or data.message.key=='revision_conflict' then S.openingGroup=false end
    end
    if data.message and (data.message.key=='m05' or data.message.key=='configured_many') then S.tab=(S.snapshot.total or 0)==0 and 'squads' or 'overview' end
    if S.togglePending and data.message then
        local key=data.message.key or ''
        if string.find(key,'production_',1,true)==1 or key=='started' or key=='paused'
            or key=='revision_conflict' or key=='group_unavailable' or key=='m05' or key=='configured_many'
            or key=='mixed_factories' or key=='several_groups' or key=='m01' or key=='m07' then S.togglePending=false end
    end
    if S.influencePending and data.message and data.requestId==S.influenceRequestId then
        -- The correlated id, not a whitelist of message names, proves that this
        -- request finished (including action_failed/revision_conflict paths).
        S.influencePending=false; S.influenceRequestId=nil
    end
    if S.controlPending and data.message and data.requestId==S.controlRequestId then
        S.controlPending=false; S.controlRequestId=nil
    end
    if S.pendingSave and data.requestId==S.pendingSave.id then
        local key=data.message and data.message.key
        if key=='plans_saved' or key=='plans_pending' or key=='plans_deleted' then
            -- v110: the correlated reply already proves that this save of this
            -- draft group succeeded. Requiring S.snapshot.id kept the editor
            -- dirty forever in game_28292236.log, and a permanently dirty editor
            -- also disables the route observation above.
            if data.snapshot and type(data.snapshot.revision)=='number' then
                S.draftRevision=data.snapshot.revision
            elseif S.pendingSave.group==S.snapshot.id then
                S.draftRevision=S.snapshot.revision
            end
            if S.pendingSave.version==(S.editVersion or 0) then S.dirty=false end
        end
        -- A guard discovery can increment the group revision while the user is
        -- editing. Rebase only if the stored plans themselves are unchanged;
        -- never silently overwrite another edit. The user explicitly retries.
        if key=='revision_conflict' and S.pendingSave.group==S.snapshot.id
            and data.snapshot and type(data.snapshot.plans)=='table' and type(S.basePlans)=='table'
            and Equal(S.basePlans,S.snapshot.plans) then
            S.draftRevision=S.snapshot.revision; S.rebasedConflict=true
        end
        S.pendingSave=false
    elseif not S.pendingSave and data.message and data.message.key=='squads_cleared' then S.dirty=false end
    if S.draftGroup~=S.snapshot.id then
        S.confirmClearGroup=false; S.confirmRemoveGroup=false; S.confirmIdleRetryGroup=false
        S.draftGroup=S.snapshot.id; S.dirty=false; S.planIndex=1
    end
    if not S.dirty then S.draftRevision=S.snapshot.revision; S.basePlans=Copy(S.snapshot.plans or {}); S.draft=Copy(S.snapshot.plans or {}); S.planIndex=math.max(1,math.min(S.planIndex,table.getn(S.draft))) end
    if S.addAfterEnable and S.snapshot.id and S.snapshot.state~='off' then
        S.addAfterEnable=false
        if table.getn(S.draft)==0 then
            local items={}
            if type(S.firstUnitAfterEnable)=='string' then table.insert(items,{blueprint=S.firstUnitAfterEnable,count=S.firstUnitCount or 1}) end
            table.insert(S.draft,{items=items,repeats=1,formation='GrowthFormation'}); S.dirty=true
        end
        S.firstUnitAfterEnable=false; S.firstUnitCount=nil; S.planIndex=1
    elseif S.addAfterEnable and data.message and not S.snapshot.id then S.addAfterEnable=false end
    -- CommandAnswers has already cleared the exact ackId before ApplyData.
    -- ReleaseStructuralWait above is the only snapshot-based recovery path;
    -- message prefixes are deliberately not used as a fallback.
    if S.tab=='templates' and S.RefreshTemplates then S.RefreshTemplates() end
    S.Render()
    -- v186: the counters of this sync are kept so that the ones a cinematic
    -- took down come back when the interface does (SetGameplayVisible).
    S.lastCounters=data.counters or {}
    S.PaintCounters(S.lastCounters,army)
    if data.message then
        if S.rebasedConflict then S.notice:SetText(T('retry_safe_save')); S.rebasedConflict=false
        else S.notice:SetText(S.L.Message(data.message,S.language)) end
        LOG('[PSG_PLAYTEST_UI] response=' .. tostring(data.message.key))
        S.LedgerNote('responses')
        if data.message.key=='production_unresolved' then S.refusedProduction=S.snapshot and S.snapshot.id
        elseif data.message.key=='production_guard_unresolved' then
            -- A root-level confirmation cannot resolve a separate Guard ledger.
            S.refusedProduction=false; S.armUnresolved=false
        elseif data.message.key=='production_started' or data.message.key=='production_stopped' then
            S.refusedProduction=false; S.armUnresolved=false
        end
    end
end
-- v131, map. `main`: the group of a selected factory; `selected`: some own factory is
-- selected; `unit`: that factory. A group that waits for its factory has nothing to select,
-- so opening it in the panel counts until the selection changes.
local function MapSelection(army)
    local main,selected,first=nil,false,nil
    for i,u in ipairs(GetSelectedUnits() or {}) do
        if i>30 or main~=nil then break end
        D.Pcall(function()
            if u:IsDead() or u:GetArmy()~=army then return end
            local id=(S.factoryGroup or {})[EntityNumber(u:GetEntityId())]
            local hash=u:GetBlueprint().CategoriesHash
            if id~=nil or type(hash)=='table' and hash.FACTORY==true then
                selected=true; main=id; if id~=nil or not first then first=u end
            end
        end)
    end
    if not selected and S.snapshot.rootLost and S.ignoreSelectionId~=nil then main=S.snapshot.id end
    return main,selected,first
end
local function DrawMap(changedOnly)
    local layer=S.markers
    if not layer or layer.psgDisabled then return end
    -- v186: while the game hides its interface (a cinematic) nothing of ours
    -- stays on the map either; an empty scene takes the drawn one down, and the
    -- signature is dropped so that the first draw after the cinematic repaints.
    if S.gameplayHidden then
        S.mapSignature=nil
        if layer.scene then D.Pcall(layer.Update,layer,nil,GetFocusArmy()) end
        return
    end
    local started=false
    if S.Perf then started=S.Perf.Now() end
    local ok,err=D.Pcall(function()
        local army=GetFocusArmy()
        local mine=S.dataArmy==army
        local main,selected,unit=MapSelection(army)
        local legacy=S.legacyMap==true
        local routeMode=legacy and S.mapMode or S.routeMode
        local trajectory=mine and S.tab=='trajectory' and S.trajectoryMap or nil
        if trajectory and S.dragPoint and S.dragPoint.point
            and S.dragPoint.id==trajectory.id and S.dragPoint.index then
            -- A drag is a UI preview, not a model mutation.  Keep the snapshot
            -- untouched and replace just the dragged point for this scene.
            local preview={id=trajectory.id,revision=trajectory.revision,points={}}
            for i,p in ipairs(trajectory.points or {}) do preview.points[i]=p end
            preview.points[S.dragPoint.index]=S.dragPoint.point
            trajectory=preview
        end
        -- v176: the partner of the edited trajectory goes to the scene as well
        -- (drawn yellow with a glow next to the violet edited one, owner
        -- 2026-12-29), and so does the index of the point under the mouse button.
        local linked=nil
        if trajectory and S.trajectoryMap and S.trajectoryMap.link then
            for _,t in ipairs((S.snapshot or {}).trajectories or {}) do
                if t.id==S.trajectoryMap.link then linked=t; break end
            end
        end
        local dragIndex=trajectory and S.dragPoint and S.dragPoint.id==trajectory.id
            and S.dragPoint.index or nil
        -- v172: the drawn zone belongs to the experimental page. While the
        -- player drags two corners, the draft is drawn instead of the last sync.
        local experimental=mine and S.tab=='experimental'
        local zone=experimental and S.snapshot and S.snapshot.experimentalZone or nil
        if experimental and S.zoneDraft then zone=S.zoneDraft end
        local signature=tostring(army)..'/'..tostring(routeMode)..'/'..tostring(legacy)..'/'..tostring(main)..'/'..tostring(selected)..'/'..tostring(S.showAllyRoutes)
            ..'/'..tostring(S.tab)
            ..'/'..tostring(trajectory and trajectory.id)..'/'..tostring(trajectory and table.getn(trajectory.points or {}))
            ..'/'..tostring(trajectory and trajectory.revision)
            ..'/'..tostring(S.dragPoint and S.dragPoint.point and S.dragPoint.point[1])
            ..'/'..tostring(S.dragPoint and S.dragPoint.point and S.dragPoint.point[3])
            ..'/'..tostring(dragIndex)..'/'..tostring(linked and linked.id)..'/'..tostring(linked and linked.revision)
            ..'/'..tostring(zone and zone.placed)..'/'..tostring(zone and zone.shape)
            ..'/'..tostring(zone and zone.radius)..'/'..tostring(zone and zone.x)..'/'..tostring(zone and zone.z)
            ..'/'..tostring(zone and zone.minX)..'/'..tostring(zone and zone.maxX)
            ..'/'..tostring(zone and zone.minZ)..'/'..tostring(zone and zone.maxZ)
        if changedOnly and signature==S.mapSignature then return end
        S.mapSignature=signature
        if legacy and S.mapMode=='always' then main=S.snapshot.id end
        if not legacy and (routeMode=='route_own' or routeMode=='route_all') then
            main=mine and (main or S.snapshot.id) or nil
        end
        -- FAF shows its own icon on the last order of a selected factory.
        local native=nil
        if unit then
            D.Pcall(function()
                local queue=unit:GetCommandQueue()
                native=queue[table.getn(queue)].position
            end)
        end
        local allOwn=not legacy and (routeMode=='route_own' or routeMode=='route_all')
        local allyRoutes=legacy and S.allyRoutes or (routeMode=='route_all' and S.allyRoutes or {})
        S.LedgerNote('map_updates')
        layer:Update(S.MapModule.Scene({mode=routeMode,army=army,main=mine and main or nil,selected=mine and selected,native=native,
            snapshot=mine and S.snapshot or {},groups=mine and S.groups or {},allies=S.allyRallies,allyRoutes=allyRoutes,
            trajectory=trajectory,trajectories=allOwn and mine and S.snapshot.trajectories or nil,
            linked=linked,dragIndex=dragIndex,
            routeVisibility=not legacy and routeMode~='route_selected',zone=zone}),army)
    end)
    if S.Perf and started then S.Perf.Add('markers',S.Perf.Since(started)) end
    if not ok then
        layer.psgDisabled=true; D.Pcall(layer.Clear,layer)
        WARN('[PSG_PLAYTEST_UI] markers_disabled: '..tostring(err))
    end
end
-- Rally points of the allies are already in the payload: every army publishes its own.
-- Routes are different: they are included only when that army explicitly shared
-- them and this player enabled the viewer. Enemies and observers are filtered here.
local function AllyRallies(payload,army)
    local out,routes={},{}
    if type(army)=='number' and army>=1 and payload.armies then
        local colours={}
        D.Pcall(function() colours=GetArmiesTable().armiesTable end)
        for other,data in pairs(payload.armies) do
            local ok,ally=D.Pcall(function() return other~=army and IsAlly(army,other) end)
            if ok and ally then
                local colour=type(colours[other])=='table' and colours[other].color
                for _,g in ipairs(data.groups or {}) do
                    if g.rally then
                        table.insert(out,{army=other,position=g.rally,color=colour})
                        local routeView=S.showAllyRoutes or (not S.legacyMap and S.routeMode=='route_all')
                        if routeView and data.mapVisibility==true and type(g.route)=='table' then
                            table.insert(routes,{army=other,groupId=g.id,rally=g.rally,route=g.route,color=colour})
                        end
                    end
                end
            end
        end
    end
    S.allyRallies=out; S.allyRoutes=routes
end
-- A filtered payload can legitimately omit the focused army (observer, replay,
-- or a focus with no PSG runtime). Do not leave the previous army's snapshot
-- available to DrawMap; allied rows have already been rebuilt by AllyRallies.
local function ClearOwnData()
    S.dataArmy=nil
    S.snapshot={state='none',items={},route={},plans={},catalogue={}}
    S.groups={}; S.factoryGroup={}; S.mapSignature=nil
    if type(S.counters)=='table' and S.counters.Clear then D.Pcall(S.counters.Clear,S.counters) end
end
local RouteControls

function Update(payload)
    if not S.panel or not payload then return end
    local myArmy=GetFocusArmy()
    if type(myArmy)~='number' or myArmy<1 then
        -- An observer has no player army to authorize a sharing callback. Revoke
        -- the local preference and clear the scene; the sim also revokes an
        -- unauthorized Human runtime in its tick.
        RouteControls.revoke(); S.lastPayload=payload; AllyRallies(payload,myArmy); ClearOwnData(); DrawMap(); return
    end
    if not S.legacyMap and RouteControls and RouteControls.view then
        local needsOwn=S.routeMode=='route_own' or S.routeMode=='route_all'
        if needsOwn then RouteControls.view(true)
        elseif S.routeViewArmy==myArmy and S.routeViewValue==true then RouteControls.view(false) end
    end
    local sharedArmy=S.routeShareArmy or S.dataArmy
    if S.shareRoutes and sharedArmy and sharedArmy~=myArmy then RouteControls.revoke(sharedArmy) end
    S.lastPayload=payload
    AllyRallies(payload,myArmy)
    local data
    if payload.armies then
        data=payload.armies[myArmy]
    elseif payload.army==myArmy then
        data=payload
    end
    if not data then S.LedgerNote('ally_syncs'); ClearOwnData(); DrawMap(); return end
    -- v107: sync-handler cost, including replies, Render, markers and counters.
    local started=false
    if S.Perf then started=S.Perf.Now(); S.Perf.Count('sync') end
    S.LedgerNote('syncs')
    local opened=CommandAnswers(data.acks)
    ApplyData(data, myArmy)
    S.dataArmy=myArmy; S.factoryGroup={}
    for _,g in ipairs(S.groups) do
        local root=EntityNumber(g.rootEntityId)
        if root and not g.rootLost then S.factoryGroup[root]=g.id end
        for _,f in ipairs(g.factories or {}) do
            local id=EntityNumber(f.entityId)
            if id then S.factoryGroup[id]=g.id end
        end
    end
    DrawMap()
    -- A queued Shift click is released only after this response has updated the
    -- snapshot.  SendTrajectory still owns the single in-flight pending guard.
    if S.FlushTrajectoryPointQueue then S.FlushTrajectoryPointQueue() end
    -- Answered, but another command of the same tick may have replaced the common message.
    if opened~=nil and S.openingGroup==opened then S.openingGroup=false end
    if S.Perf and started then S.Perf.Add('apply',S.Perf.Since(started)) end
end
-- v103: the local player's order to selected units is reported to the sim as a
-- hint. The sim only marks matching dispatch records for an immediate check and
-- never changes an order from the hint alone. Hooked through the module table
-- like the other UI hooks; any failure leaves the mod on its periodic checks.
local function InstallOrderHint()
    -- Diagnostic events are observations, not proof that the sim accepted a hint.
    -- Keep logging optional and protected so it cannot break installation or the
    -- original command callback (including minimal UI test environments).
    -- v111: state for the throttle inside OrderHintLog (reset per install).
    -- It is keyed by text: the field log showed a three-line cycle
    -- (wrapper invoked / submit attempt / submit returned), so comparing with
    -- the previous line alone would never suppress anything.
    local OrderHintSeen={}
    local OrderHintCount=0
    -- v114: game_28292730 wrote 182 `order_hint_wrapper status=invoked` lines
    -- and ZERO `repeated=` in any of the 14 collected logs: the v111 throttle
    -- was dead in the field.  It read GetGameTime(), but the engine declares
    -- that function as returning a formatted STRING (engine/User.lua), so the
    -- `type(value)=='number'` check never passed and `now` stayed nil on every
    -- order.  Read a clock that really is numeric (engine/User.lua
    -- GetSystemTimeSeconds/CurrentTime, engine/Core.lua GetGameTimeSeconds),
    -- and only then fall back to GetGameTime() (number in old mocks, or its
    -- "H:MM:SS"/"MM:SS" string parsed to seconds).
    local function OrderHintSeconds(value)
        if type(value)=='number' and value==value then return value end
        if type(value)~='string' then return nil end
        local _,_,h,m,s=string.find(value,'^(%d+):(%d+):(%d+)$')
        if h then return tonumber(h)*3600+tonumber(m)*60+tonumber(s) end
        local _,_,minutes,seconds=string.find(value,'^(%d+):(%d+)$')
        if minutes then return tonumber(minutes)*60+tonumber(seconds) end
        return nil
    end
    local function OrderHintClock(name)
        -- rawget: the module environment forwards reads to strict _G, where a
        -- missing global raises instead of returning nil.  Plain pcall here
        -- (not D.Pcall): a failing probe must not mint [PSG_CHAIN] error ids.
        local getter=rawget(_G,name)
        if not callable(getter) then return nil end
        local ok,value=pcall(getter)
        if not ok then return nil end
        return OrderHintSeconds(value)
    end
    -- v179: the game tick of a click, for the owner's gesture (three Move
    -- clicks within 15 ticks).  engine/User.lua GameTick() is a number; when
    -- it is missing the sim stamps the click with its own tick on arrival.
    local function OrderHintTick()
        local getter=rawget(_G,'GameTick')
        if not callable(getter) then return nil end
        local ok,value=pcall(getter)
        if ok and type(value)=='number' and value==value then return value end
        return nil
    end
    local function OrderHintNow()
        local value=OrderHintClock('GetSystemTimeSeconds')
        if value~=nil then return value end
        value=OrderHintClock('CurrentTime')
        if value~=nil then return value end
        value=OrderHintClock('GetGameTimeSeconds')
        if value~=nil then return value end
        return OrderHintClock('GetGameTime')
    end
    local function OrderHintLog(text,warning)
        local logger=rawget(_G,warning and 'WARN' or 'LOG')
        if not callable(logger) then return end
        if warning then D.Pcall(logger,text); return end
        -- v111: game_28292730 wrote 962 PSG lines in one session and 740 of them
        -- were this per-command trio (wrapper invoked / submit attempt /
        -- submit returned), i.e. three log writes for every order the player
        -- issued.  Repeats of the same text inside 30 s are collapsed and the
        -- suppressed count is reported once the text changes.  When the engine
        -- has no readable clock the throttle stays inert, so nothing is hidden.
        local now=OrderHintNow()
        local seen=OrderHintSeen
        local entry=seen[text]
        if now and entry and type(entry.at)=='number' and now-entry.at<30 then
            entry.count=entry.count+1
            return
        end
        local suffix=''
        if entry and entry.count>0 then suffix=' repeated='..tostring(entry.count) end
        if not entry then
            -- Bounded: distinct texts are few, but a cap keeps a runaway
            -- caller from growing this table for a whole session.
            if OrderHintCount>=16 then OrderHintSeen={}; OrderHintCount=0 end
            OrderHintCount=OrderHintCount+1
        end
        OrderHintSeen[text]={at=now,count=0}
        D.Pcall(logger,text..suffix)
    end
    local ok,commandmode=D.Pcall(import,'/lua/ui/game/commandmode.lua')
    if not ok or type(commandmode)~='table' or not callable(commandmode.OnCommandIssued) then
        OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=skipped reason=unavailable')
        return
    end
    -- FAF module environments use strict globals: reading a missing marker via
    -- commandmode.psgOrderHint falls through to _G and raises.  rawget/rawset
    -- inspect this module only; game_28286243 confirmed the plain-read failure.
    -- The separate pending journal is not an installed marker.  It retains the
    -- exact previous/wrapped pair if assignment succeeded but a later step failed,
    -- so a reload can finish or roll back that attempt without wrapping it again.
    local marker=rawget(commandmode,'psgOrderHint')
    local pending=rawget(commandmode,'psgOrderHintPending')
    if pending==nil and marker then
        OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=skipped reason=marker_present')
        return
    end
    local previous=commandmode.OnCommandIssued
    local wrapped=nil
    local function assignHandler(value)
        commandmode.OnCommandIssued=value
    end
    local function currentHandler()
        return commandmode.OnCommandIssued
    end
    if pending~=nil then
        if type(pending)~='table' or not callable(pending.previous)
            or type(pending.wrapped)~='function' then
            OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=failed reason=pending_invalid',true)
            error('order hint retry journal is invalid',0)
        end
        if previous~=pending.previous and previous~=pending.wrapped then
            OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=failed reason=pending_conflict',true)
            error('order hint retry journal conflicts with current handler',0)
        end
        if marker then
            if previous==pending.wrapped then
                -- The prior attempt published its marker and only journal cleanup
                -- remained.  Do not create another wrapper on this reload.
                local clearOk,clearErr=D.Pcall(rawset,commandmode,'psgOrderHintPending',nil)
                if clearOk then
                    OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=skipped reason=marker_present')
                else
                    OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=skipped reason=marker_present journal_cleanup_failed: '..tostring(clearErr),true)
                end
                return
            end
            -- A marker beside the restored previous handler is stale.  Clear it
            -- before retrying; never clear a marker beside an unknown handler.
            local clearOk,clearErr=D.Pcall(rawset,commandmode,'psgOrderHint',nil)
            local readOk,readValue=D.Pcall(rawget,commandmode,'psgOrderHint')
            if not clearOk or not readOk or readValue~=nil then
                OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=rollback_failed reason=stale_marker journal=retained',true)
                error('order hint stale marker could not be cleared: '..tostring(clearErr or readValue),0)
            end
            OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=retrying reason=stale_marker')
        else
            OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=retrying reason=pending')
        end
        previous=pending.previous
        wrapped=pending.wrapped
    else
        wrapped=D.Wrap('ui.OrderHint.OnCommandIssued',function(command)
            OrderHintLog('[PSG_PLAYTEST_UI] order_hint_wrapper status=invoked')
            local result=previous(command)
            local hintOk,hintErr=D.Pcall(function()
                local ids={}
                -- v179: the units the engine says the command went to; the
                -- selection is the fallback when a command carries none.  Up
                -- to 256 of them (runtime ORDER_HINT_IDS_MAX): the owner's
                -- gesture must name every unit of a held wave, not the first 64.
                local source=nil
                if type(command)=='table' and type(command.Units)=='table' and table.getn(command.Units)>0 then
                    source=command.Units
                end
                if source==nil then source=GetSelectedUnits() or {} end
                for _,u in ipairs(source) do
                    if table.getn(ids)>=256 then break end
                    table.insert(ids,tostring(u:GetEntityId()))
                end
                local count=table.getn(ids)
                if count>0 then
                    -- v179: the kind of the click, whether it replaced the
                    -- queue, and its tick -- the sim counts Move clicks per
                    -- unit (runtime PlayerClicks).
                    local args=S.WithFocusArmy({action='orderHint',ids=ids})
                    if type(command)=='table' then
                        if type(command.CommandType)=='string' then args.kind=command.CommandType end
                        args.clear=command.Clear==true
                    end
                    args.tick=OrderHintTick()
                    OrderHintLog('[PSG_PLAYTEST_UI] order_hint_submit status=attempt ids='..count..' kind='..tostring(args.kind))
                    S.LedgerNote('order_hints')
                    SimCallback({Func='SquadAssemblyPlaytest',Args=args},true)
                    OrderHintLog('[PSG_PLAYTEST_UI] order_hint_submit status=returned ids='..count)
                else
                    OrderHintLog('[PSG_PLAYTEST_UI] order_hint_submit status=skipped reason=no_ids')
                end
            end)
            if not hintOk then
                OrderHintLog('[PSG_PLAYTEST_UI] order_hint_submit status=failed: '..tostring(hintErr),true)
            end
            return result
        end)
        -- Do not mark or erase the previous handler until a real wrapper exists.
        if type(wrapped)~='function' then
            error('order hint diagnostic wrapper did not return a function',0)
        end
        local journal={previous=previous,wrapped=wrapped}
        local journalOk,journalErr=D.Pcall(rawset,commandmode,'psgOrderHintPending',journal)
        if not journalOk then
            error('order hint retry journal write failed: '..tostring(journalErr),0)
        end
        local readOk,readJournal=D.Pcall(rawget,commandmode,'psgOrderHintPending')
        if not readOk or readJournal~=journal then
            error('order hint retry journal readback failed: '..tostring(readJournal),0)
        end
    end

    local function rollback(cause)
        local assignOk,assignErr=D.Pcall(assignHandler,previous)
        local currentOk,current=D.Pcall(currentHandler)
        local restored=currentOk and current==previous
        local markerOk,markerErr=D.Pcall(rawset,commandmode,'psgOrderHint',nil)
        local markerReadOk,markerValue=D.Pcall(rawget,commandmode,'psgOrderHint')
        local markerCleared=markerOk and markerReadOk and markerValue==nil
        -- Retain the journal even after a successful rollback.  It makes the next
        -- attempt idempotent and preserves evidence if rollback itself was refused.
        if restored and markerCleared then
            OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=rolled_back journal=retained')
        else
            OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=rollback_failed handler_restored='..tostring(restored)..' marker_cleared='..tostring(markerCleared)..' journal=retained',true)
        end
        error('order hint install failed: '..tostring(cause)..'; handler_restored='..tostring(restored)..'; marker_cleared='..tostring(markerCleared)..'; journal=retained; rollback_assign='..tostring(assignOk)..' '..tostring(assignErr),0)
    end

    local assignOk,assignErr=D.Pcall(assignHandler,wrapped)
    if not assignOk then rollback(assignErr) end
    local readbackOk,readback=D.Pcall(rawget,commandmode,'OnCommandIssued')
    if not readbackOk then rollback(readback) end
    if readback~=wrapped then rollback('order hint handler assignment did not stick') end
    -- Publish the installed marker only after the assigned wrapper reads back.
    local markerOk,markerErr=D.Pcall(rawset,commandmode,'psgOrderHint',true)
    if not markerOk then rollback(markerErr) end
    local markerReadOk,markerValue=D.Pcall(rawget,commandmode,'psgOrderHint')
    if not markerReadOk then rollback(markerValue) end
    if markerValue~=true then rollback('order hint marker write did not stick') end
    local journalOk,journalErr=D.Pcall(rawset,commandmode,'psgOrderHintPending',nil)
    if not journalOk then
        OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=installed journal_cleanup_failed: '..tostring(journalErr),true)
        return
    end
    OrderHintLog('[PSG_PLAYTEST_UI] order_hint_install status=installed')
end

-- A visibility preference is not a factory command. It has no group id, ack,
-- revision, production effect, or unit order; the sim only republishes consent.
local RefreshRouteButtons
local function SendRouteShare()
    local army=GetFocusArmy()
    if type(army)~='number' or army<1 then
        S.shareRoutes=false; S.routeShareArmy=nil; S.MapModule.SaveShareRoutes(false); RefreshRouteButtons()
        WARN('[PSG_PLAYTEST_UI] route_share_rejected reason=no_player_army')
        return false
    end
    S.LedgerNote('commands')
    local ok,err=D.Pcall(SimCallback,{Func='SquadAssemblyPlaytest',Args=S.WithFocusArmy({action='map_visibility',value=S.shareRoutes==true})},true)
    if not ok then
        -- Never leave the profile opted in when the sim did not accept the
        -- callback. The next panel creation must start disabled as well.
        S.shareRoutes=false; S.routeShareArmy=nil; S.MapModule.SaveShareRoutes(false); RefreshRouteButtons()
        WARN('[PSG_PLAYTEST_UI] route_share_failed army='..tostring(GetFocusArmy())..' '..tostring(err))
        return false
    end
    S.routeShareArmy=S.shareRoutes and army or nil
    return true
end
RefreshRouteButtons=function()
    if S.shareButton and S.shareButton.label then
        S.shareButton.label:SetText(T(S.shareRoutes and 'share_routes_on' or 'share_routes_off'))
        S.shareButton.label:SetFont(S.UI.bodyFont,9)
    end
    if S.allyButton and S.allyButton.label then
        S.allyButton.label:SetText(T(S.showAllyRoutes and 'ally_routes_on' or 'ally_routes_off'))
        S.allyButton.label:SetFont(S.UI.bodyFont,9)
    end
end
local function RevokeRouteShare(target)
    local wasShared=S.shareRoutes
    local army=GetFocusArmy()
    S.routeShareArmy=nil
    if not wasShared then return end
    S.shareRoutes=false; S.MapModule.SaveShareRoutes(false); RefreshRouteButtons()
    -- A focus change can make the old and new command-source armies differ.
    -- Revoke the old army explicitly; enabling always remains source-only.
    -- With no player army (observer) this deliberately sends nothing.
    if type(target)=='number' and target>=1 and type(army)=='number' and army>=1 then
        S.LedgerNote('commands')
        local ok,err=D.Pcall(SimCallback,{Func='SquadAssemblyPlaytest',
            Args=S.WithFocusArmy({action='map_visibility',value=false,army=target,revoke=true})},true)
        if not ok then WARN('[PSG_PLAYTEST_UI] route_share_revoke_failed army='..tostring(target)..' '..tostring(err)) end
    end
end
local function ToggleShareRoutes()
    -- Kept as a hidden compatibility control for the historical mock suite.
    -- The visible owner control below uses the four-state route mode instead.
    S.legacyMap=true
    S.shareRoutes=not S.shareRoutes
    if not SendRouteShare() then
        -- A failed enable must never restore an earlier true value: consent is
        -- fail-closed and the profile must not silently opt in next time.
        S.shareRoutes=false; S.MapModule.SaveShareRoutes(false); RefreshRouteButtons()
        return
    end
    S.MapModule.SaveShareRoutes(S.shareRoutes); RefreshRouteButtons()
    S.notice:SetText(T(S.shareRoutes and 'route_share_on' or 'route_share_off'))
    DrawMap()
end
local function ToggleAllyRoutes()
    S.legacyMap=true
    S.showAllyRoutes=not S.showAllyRoutes
    S.MapModule.SaveAllyRoutes(S.showAllyRoutes)
    if S.lastPayload then AllyRallies(S.lastPayload,GetFocusArmy()) end
    RefreshRouteButtons(); S.notice:SetText(T(S.showAllyRoutes and 'ally_routes_on_hint' or 'ally_routes_off_hint'))
    DrawMap()
end
local function SendRouteView(value)
    local army=GetFocusArmy()
    if type(army)~='number' or army<1 then return false end
    value=value==true
    if S.routeViewArmy==army and S.routeViewValue==value then return true end
    S.LedgerNote('commands')
    local ok,err=D.Pcall(SimCallback,{Func='SquadAssemblyPlaytest',
        Args=S.WithFocusArmy({action='route_view',value=value})},true)
    if not ok then
        WARN('[PSG_PLAYTEST_UI] route_view_failed army='..tostring(army)..' '..tostring(err))
        return false
    end
    S.routeViewArmy=army; S.routeViewValue=value
    return true
end
local function RouteNeedsOwnRows(mode)
    return mode=='route_own' or mode=='route_all'
end
local function RefreshRouteModeButton()
    if S.routeButton and S.routeButton.label then
        S.routeButton.label:SetText(T('route_visibility_'..tostring(S.routeMode)))
        S.routeButton.label:SetFont(S.UI.bodyFont,9)
    end
end
local function CycleRouteMode()
    -- The visible control is the owner-facing four-state mode.  The old hidden
    -- buttons remain only so the preserved v172 mock scenarios can still drive
    -- their original three-state scene.
    S.legacyMap=false
    S.routeMode=S.MapModule.NextRouteMode(S.routeMode)
    S.MapModule.SaveRouteMode(S.routeMode)
    if S.lastPayload then AllyRallies(S.lastPayload,GetFocusArmy()) end
    SendRouteView(RouteNeedsOwnRows(S.routeMode))
    RefreshRouteModeButton()
    S.notice:SetText(T('route_visibility_hint_'..tostring(S.routeMode)))
    S.mapSignature=nil; DrawMap()
end
-- Keep Create below FAF's 32-upvalue limit: it references this table once,
-- rather than capturing each of the route-control functions separately.
RouteControls={send=SendRouteShare,refresh=RefreshRouteButtons,share=ToggleShareRoutes,
    ally=ToggleAllyRoutes,revoke=RevokeRouteShare,view=SendRouteView,
    cycle=CycleRouteMode,refreshMode=RefreshRouteModeButton}

-- v186: the game hides and shows its interface around a cinematic and at the
-- opening of a match; hook/lua/ui/game/gamemain.lua passes the state here.
-- Before Create, or after the panel is gone, there is nothing to hide.
function SetGameplayVisible(visible)
    if S.panel and S.SetGameplayVisible then S.SetGameplayVisible(visible and true or false) end
end
function Create(metadata)
    if S.panel then return end
    S.nameIndex=false; S.catalogueSignature=false; S.iconPaths={}
    S.L=import(metadata.location .. '/lua/localization.lua').GetLocalization(); S.language=__language or 'us'
    S.routeDiagnostics=import(metadata.location .. '/lua/route_diagnostics.lua').GetRouteDiagnostics()
    -- v107: optional frame-health/perf counters. A missing module degrades to
    -- no-op calls; it must never prevent the panel from opening.
    do
        -- v108: FAF's import() returns the module environment, not the returned
        -- table. perf.lua exposes GetPerf(); the 107 build read the import
        -- result directly and therefore measured nothing at all.
        local okPerf,module=S.Diagnostics.Pcall(import,metadata.location .. '/lua/perf.lua')
        local resolved=false
        if okPerf and type(module)=='table' then
            local accessor=rawget(module,'GetPerf')
            if type(accessor)=='function' then
                local okGet,value=S.Diagnostics.Pcall(accessor)
                if okGet and type(value)=='table' and type(rawget(value,'Frame'))=='function' then resolved=value end
            end
            if not resolved and type(rawget(module,'Frame'))=='function' then resolved=module end
        end
        if resolved then
            S.Perf=resolved
            S.Diagnostics.Pcall(S.Perf.Report,'[PSG_PERF] ui_init','version='..tostring(metadata.version)
                ..' clock='..tostring(rawget(resolved,'available')))
        else
            local function noop() end
            S.Perf={Frame=noop,FrameReport=function() return false end,SlowFrame=function() return false end,
                Add=noop,Count=noop,Now=function() return nil end,Since=function() return nil end,
                Report=function() return false end}
            if callable(WARN) then WARN('[PSG_PERF] ui_init status=perf_unavailable') end
        end
    end
    S.Tooltip=import('/lua/ui/game/tooltip.lua')
    -- Isolated: a failure in the optional hook must never stop the panel or its button.
    local okHint,errHint=S.Diagnostics.Pcall(InstallOrderHint)
    if not okHint then WARN('[PSG_PLAYTEST] order_hint_install_failed: ' .. tostring(errHint)) end
    S.UI=import('/lua/ui/uiutil.lua'); S.Layout=import('/lua/maui/layouthelpers.lua')
    S.Group=import('/lua/maui/group.lua').Group; S.Bitmap=import('/lua/maui/bitmap.lua').Bitmap
    S.Dragger=import('/lua/maui/dragger.lua').Dragger
    S.MapModule=import(metadata.location .. '/lua/map_markers.lua').GetMapMarkers()
    S.markers=S.MapModule.New(S.UI,S.L,S.language,S.Perf); S.mapMode=S.MapModule.ReadMode()
    S.routeMode=S.MapModule.ReadRouteMode(); S.legacyMap=false; S.routeButton=nil
    S.shareRoutes=S.MapModule.ReadShareRoutes(); S.showAllyRoutes=S.MapModule.ReadAllyRoutes()
    -- Do not reuse another panel instance's payload or allied scene. Preferences
    -- survive, but the data is always re-read from the next Sync.
    S.lastPayload=nil; S.allyRallies={}; S.allyRoutes={}; S.mapSignature=nil; S.routeShareArmy=nil
    S.counters=import(metadata.location .. '/lua/factory_counters.lua').GetFactoryCounters().New(S.UI)
    local frame=GetFrame(0); local depth=math.min(frame:GetTopmostDepth()+10,90)
    local function Size(c,w,h) S.Layout.SetDimensions(c,w,h) end
    local function Place(c,parent,x,y)
        -- v108: parenting a control to itself makes FAF's Top/Bottom lazyvars
        -- circular and finally fatal (control.lua(37)/(39) in game_28292236.log).
        if rawequal(c,parent) then
            if not S.placeSelfWarned then S.placeSelfWarned=true; WARN('[PSG_PLAYTEST_UI] place_self_parent') end
            return
        end
        S.Layout.AtLeftTopIn(c,parent,x,y)
    end
    local function Text(parent,text,x,y,size)
        local c=S.UI.CreateText(parent,text,size or 12,S.UI.bodyFont)
        Place(c,parent,x,y); c.Depth:Set(depth+3); c:SetColor('ffd6e4ea')
        -- v138: a label is not a control. The old blanket hover here explained
        -- the squad counter on EVERY caption, from "Squad Manager" to a button
        -- title. The counter has its own explanation on the summary list
        -- (tip_summary); labels stay silent.
        return c
    end
    -- v166: a Russian caption is wider than the English one the pixel widths were
    -- tuned for, and a caption wider than its button spills over the neighbour --
    -- that is what the player saw as "everything is squashed". The label's own font
    -- is fitted to the button; the geometry stays as tested.
    local function FitLabel(c)
        local label=c.label
        if not label or type(c.psgWidth)~='number' or c.psgWidth<40 then return end
        local text=label.GetText and label:GetText()
        if type(text)~='string' or text=='' then return end
        local width=c.psgWidth-8
        local size=12
        label:SetFont(S.UI.bodyFont,size)
        for attempt=1,4 do
            local ok,advance=pcall(function() return label:GetStringAdvance(text) end)
            if not ok or type(advance)~='number' then return end
            if advance<=width or size<=8 then return end
            size=size-1
            label:SetFont(S.UI.bodyFont,size)
        end
    end
    local function Button(parent,key,x,y,w,fn)
        local c=S.UI.CreateButtonWithDropshadow(parent,'/BUTTON/medium/',T(key))
        Size(c,w or 160,28); Place(c,parent,x,y); c.Depth:Set(depth+4)
        c:EnableHitTest(); c:UseAlphaHitTest(false)
        c.psgName=key; c.psgWidth=w or 160; c.psgHeight=28
        c.psgFaces={normal=c.mNormal,active=c.mActive,highlight=c.mHighlight,disabled=c.mDisabled}
        -- Every later caption goes through the same fit: labels are re-texted in
        -- place, so the hook is on the label, not on the button's creation only.
        if c.label then
            local setText=c.label.SetText
            c.label.SetText=function(self,text)
                setText(self,text)
                FitLabel(c)
            end
            FitLabel(c)
        end
        local action=type(fn)=='function' and S.Diagnostics.Wrap('ui.Button.'..tostring(key),fn) or fn
        c.OnClick=S.Diagnostics.Wrap('ui.Button.'..tostring(key)..'.dispatch',function(self,modifiers)
            -- A double click must not simultaneously arm and confirm a
            -- destructive action. Counting unit/repeat clicks remains immediate.
            if key=='delete_squad_icon' or key=='squads_clear' or key=='remove_group' or key=='discard_editor' or key=='export_template' or key=='idle_retry_toggle' then
                local now=S.uiClock or 0
                if self.psgLastClick and now-self.psgLastClick<0.4 then return end
                self.psgLastClick=now
            end
            S.clickSource=self
            local ok,err=S.Diagnostics.Pcall(action,modifiers)
            S.clickSource=nil
            if not ok then S.openingGroup=false; WARN('[PSG_PLAYTEST_UI] click_failed ' .. key .. ': ' .. tostring(err)); S.notice:SetText(T('click_error',{T(key)})) end
        end)
        Help(c,key)
        return c
    end
    -- `share` is the part of the waiting time that is left; nil ends the waiting. The bar is
    -- destroyed, not hidden: Render hides and shows a whole row with everything in it.
    S.ShowWaiting=function(c,share)
        if share and not c.psgWaitBar then
            local bar=S.Bitmap(c); bar:SetSolidColor('ffe3bf68'); bar:DisableHitTest()
            Size(bar,c.psgWidth-6,3); Place(bar,c,3,c.psgHeight-5); bar.Depth:Set(depth+9)
            c.psgWaitBar=bar; S.LedgerMade('waitbars'); S.LedgerNote('waitbars_made')
        end
        if share then S.Layout.SetWidth(c.psgWaitBar,math.max(2,math.floor((c.psgWidth-6)*share)))
        elseif c.psgWaitBar then c.psgWaitBar:Destroy(); c.psgWaitBar=nil; S.LedgerGone('waitbars'); S.LedgerNote('waitbars_gone') end
        if callable(c.SetAlpha) then c:SetAlpha(share and 0.6 or 1,true) end
    end
    -- List rows are flat hit areas, not skinned medium command buttons. Keep
    -- text ABOVE the background; the v19 factory captions were below it.
    local function FlatRow(parent,key,x,y,w,h,fn)
        local c=S.Bitmap(parent); Size(c,w,h); Place(c,parent,x,y); c.Depth:Set(depth+4)
        c.psgRowKey=key; c.psgWidth=w; c.psgHeight=h; c:SetSolidColor('ff182632'); c:EnableHitTest(); c:UseAlphaHitTest(false)
        local action=type(fn)=='function' and S.Diagnostics.Wrap('ui.FlatRow.'..tostring(key),fn) or fn
        c.OnClick=S.Diagnostics.Wrap('ui.FlatRow.'..tostring(key)..'.dispatch',function()
            if c.psgHidden then return end
            S.clickSource=c
            local ok,err=S.Diagnostics.Pcall(action)
            S.clickSource=nil
            if not ok then S.openingGroup=false; WARN('[PSG_PLAYTEST_UI] row_failed ' .. key .. ': ' .. tostring(err)); S.notice:SetText(T('click_error',{T(key)})) end
        end)
        c.HandleEvent=S.Diagnostics.Wrap('ui.FlatRow.'..tostring(key)..'.event',function(self,event)
            if event.Type=='ButtonPress' and event.Modifiers and event.Modifiers.Left then self.psgPressed=true; return true end
            if event.Type=='MouseExit' then self.psgPressed=false end
            if event.Type=='ButtonRelease' and self.psgPressed then self.psgPressed=false; self:OnClick(); return true end
            if event.Type=='WheelRotation' and self.psgWheel then self.psgWheel(event.WheelRotation or 0,event.Modifiers); return true end
            return false
        end)
        return c
    end
    -- The count badge over an icon exists only to make the number readable on
    -- any icon. With no number it is a dark square hiding the unit art, so the
    -- badge is driven by the very text it backs.
    local function CountBadge(bg,label,count)
        local text=(type(count)=='number' and count>0) and tostring(count) or ''
        label:SetText(text)
        if bg then
            bg:SetSolidColor(text=='' and '00000000' or 'cc0a0e14')
            bg:SetHidden(text=='')
        end
        return text
    end
    local function RowText(parent,text,x,y,w,size)
        local c=Text(parent,text,x,y,size or 11); S.Layout.SetWidth(c,w); c:SetNewClipToWidth(true)
        c.Depth:Set(depth+6); c:DisableHitTest(); return c
    end
    local function List(parent,x,y,w,h,key)
        local c=S.UI.CreateTextBox(parent); c:SetFont(S.UI.bodyFont,12)
        c:SetColors('ffd6e4ea','ff101b25','ffffffff','ff315666','ffffffff','ff243b4b'); Size(c,w,h); Place(c,parent,x,y); c.Depth:Set(depth+3)
        c:EnableHitTest(); c.psgName=key or 'list'; Help(c,key or 'list')
        if key=='trajectory_point_list' or key=='trajectory_group_list' then
            -- Reserve a separate strip for the flat slider.  Leaving the track
            -- inside the ItemList rectangle would be a real visible overlap.
            Size(c,w-8,h)
            -- CreateTextBox also creates FAF's gold arrow scrollbar.  The owner
            -- asked for a quiet flat slider, so hide only that native chrome and
            -- keep the ItemList itself (including its rows and selection) intact.
            local function HideNative(child)
                child.psgNativeChrome=true; child.psgHidden=true
                child:Hide(); child:DisableHitTest()
            end
            local nativeRoot
            c:ApplyFunction(function(child)
                if child~=c and callable(child.SetScrollable) then nativeRoot=child end
            end)
            if nativeRoot then nativeRoot:ApplyFunction(HideNative)
            else
                -- The playtest mock names its native chrome explicitly.
                if c.bar then c.bar:ApplyFunction(HideNative) end
                if c.arrow then c.arrow:ApplyFunction(HideNative) end
            end
            c.psgFlatScroll=true; c.psgScrollTop=0; c.psgRowCount=0
            local trackHeight=h
            local track=S.Bitmap(c)
            Size(track,8,trackHeight); Place(track,c,w-8,0)
            track.Depth:Set(depth+8); track:SetSolidColor('ff101b25')
            track:EnableHitTest(); track:UseAlphaHitTest(false)
            track.psgName=(key or 'list')..'_slider'; track.psgSlider=true
            track.psgList=c
            local thumb=S.Bitmap(track)
            Size(thumb,6,20); Place(thumb,track,1,0)
            thumb.Depth:Set(depth+9); thumb:SetSolidColor('ff71838f')
            thumb:DisableHitTest(); thumb.psgSliderThumb=true
            track.thumb=thumb
            -- FAF's ItemList implements scrolling in the engine.  Its Lua
            -- Control base still has no-op GetScrollValues/ScrollSetTop stubs;
            -- the row methods below are the API that can actually move it.
            -- Keep this check dynamic so the old playtest mock can add a
            -- native-like ItemList after the panel has been created.
            local function NativeItemList()
                return callable(c.GetItemCount) and callable(c.GetRowHeight)
                    and callable(c.ShowItem)
            end
            local function ListMetrics()
                if not NativeItemList() then
                    return c.psgRowCount or 0,math.max(1,math.floor(trackHeight/16)),trackHeight
                end
                local ok,total=pcall(function() return c:GetItemCount() end)
                if not ok or type(total)~='number' then total=c.psgRowCount or 0 end
                total=math.max(0,total)
                local rowOk,rowHeight=pcall(function() return c:GetRowHeight() end)
                if not rowOk or type(rowHeight)~='number' or rowHeight<=0 then rowHeight=16 end
                local height=track.Height()
                if type(height)~='number' or height<=0 then height=trackHeight end
                return total,math.max(1,math.floor(height/rowHeight)),height
            end
            local function ScrollValues()
                local total,visible=ListMetrics()
                local top=math.max(0,math.min(math.max(0,total-visible),c.psgScrollTop or 0))
                c.psgScrollTop=top
                if not NativeItemList() and callable(c.GetScrollValues) then
                    local ok,a,b,d,e=pcall(function() return c:GetScrollValues('Vert') end)
                    -- Some old clients expose the Control default (four zeroes)
                    -- instead of ItemList's values.  Do not hide a real list on
                    -- that basis; the mock fallback below still has useful data.
                    if ok and type(a)=='number' and type(b)=='number'
                        and type(d)=='number' and type(e)=='number'
                        and (b>a or total==0) then
                        return a,b,d,e,math.max(0,b-a),math.max(1,e-d)
                    end
                end
                return 0,total,top,math.min(total,top+visible),total,visible
            end
            local function PaintSlider()
                local rangeMin,rangeMax,visibleMin,visibleMax,total,visible=ScrollValues()
                -- Native metrics are screen pixels, but Size/Place take design
                -- units.  The visible/total ratio is unit-independent, so paint
                -- the thumb in the same design units as the original track.
                local height=trackHeight
                -- A hidden page or sub-tab must not be re-shown by a later
                -- Rows()/slider repaint while a snapshot arrives.
                local scrollable=total>visible and not c:IsHidden()
                    and not c.psgHidden and not c.psgSubHidden
                track.psgHidden=not scrollable; thumb.psgHidden=not scrollable
                track:SetHidden(not scrollable); thumb:SetHidden(not scrollable)
                if not scrollable then return end
                local thumbHeight=math.max(12,math.min(height,
                    math.floor(height*visible/total)))
                local maximum=math.max(0,rangeMax-rangeMin-visible)
                local fraction=maximum>0 and (visibleMin-rangeMin)/maximum or 0
                fraction=math.max(0,math.min(1,fraction))
                local thumbTop=math.floor((height-thumbHeight)*fraction+0.5)
                Size(thumb,6,thumbHeight); Place(thumb,track,1,thumbTop)
                track.psgThumbTop=thumbTop; track.psgThumbHeight=thumbHeight
            end
            c.psgPaintSlider=PaintSlider
            -- Native ItemList uses its row API; the small mock fallback is
            -- explicitly stateful.  The wrappers repaint the flat thumb after
            -- wheel, explicit scrolling and dragger movement.
            local originalSetTop=c.ScrollSetTop
            c.ScrollSetTop=function(self,axis,top)
                if NativeItemList() then
                    local total,visible=ListMetrics()
                    local value=math.floor(tonumber(top) or 0)
                    value=math.max(0,math.min(math.max(0,total-visible),value))
                    self.psgScrollTop=value
                    if total<=visible then
                        if callable(self.ScrollToTop) then self:ScrollToTop() end
                    elseif callable(self.ScrollToBottom) and callable(self.ShowItem) then
                        -- ItemList has no Lua ScrollSetTop implementation on
                        -- FAF.  Establish the bottom first, then use the
                        -- zero-based ShowItem(row) API to bring the requested
                        -- first row into view.  Do not call Control's no-op
                        -- ScrollSetTop stub here.
                        self:ScrollToBottom(); self:ShowItem(value)
                    elseif callable(self.ShowItem) then
                        self:ShowItem(value)
                    elseif value==0 and callable(self.ScrollToTop) then
                        self:ScrollToTop()
                    end
                elseif callable(originalSetTop) then
                    originalSetTop(self,axis,top)
                else
                    local total,visible=ListMetrics()
                    local value=math.floor(tonumber(top) or 0)
                    self.psgScrollTop=math.max(0,math.min(math.max(0,total-visible),value))
                end
                PaintSlider()
            end
            local originalLines=c.ScrollLines
            c.ScrollLines=function(self,axis,delta)
                if NativeItemList() then
                    self:ScrollSetTop(axis,(self.psgScrollTop or 0)+math.floor(tonumber(delta) or 0))
                elseif callable(originalLines) then originalLines(self,axis,delta)
                else self:ScrollSetTop(axis,(self.psgScrollTop or 0)+math.floor(tonumber(delta) or 0)) end
                PaintSlider()
            end
            local originalPages=c.ScrollPages
            c.ScrollPages=function(self,axis,delta)
                if NativeItemList() then
                    local _,visible=ListMetrics()
                    self:ScrollSetTop(axis,(self.psgScrollTop or 0)
                        +math.floor(tonumber(delta) or 0)*visible)
                elseif callable(originalPages) then originalPages(self,axis,delta)
                else
                    local _,visible=ListMetrics()
                    self:ScrollSetTop(axis,(self.psgScrollTop or 0)
                        +math.floor(tonumber(delta) or 0)*visible)
                end
                PaintSlider()
            end
            local previousEvent=c.HandleEvent
            c.HandleEvent=function(self,event)
                if event.Type=='WheelRotation' then
                    local rotation=tonumber(event.WheelRotation) or 0
                    self:ScrollLines('Vert',rotation>0 and -1 or 1)
                    return true
                end
                if previousEvent then return previousEvent(self,event) end
                return false
            end
            track.HandleEvent=function(self,event)
                if event.Type=='WheelRotation' then
                    local rotation=tonumber(event.WheelRotation) or 0
                    c:ScrollLines('Vert',rotation>0 and -1 or 1)
                    return true
                end
                if event.Type=='ButtonPress' and event.Modifiers and event.Modifiers.Left then
                    local y=event.MouseY or event.y or self.Top()
                    local actualTrackHeight=self.Height()
                    local actualThumbHeight=thumb.Height()
                    if y>=thumb.Top() and y<=thumb.Bottom() and actualTrackHeight>actualThumbHeight then
                        local drag=S.Dragger(); local grab=y-thumb.Top()
                        drag.OnMove=function(_,sx,sy)
                            local travel=math.max(1,actualTrackHeight-actualThumbHeight)
                            local desired=sy-grab-self.Top()
                            local fraction=math.max(0,math.min(1,desired/travel))
                            local rangeMin,rangeMax,visibleMin,visibleMax,total,visible=ScrollValues()
                            local maximum=math.max(0,rangeMax-rangeMin-visible)
                            c:ScrollSetTop('Vert',rangeMin+fraction*maximum)
                        end
                        drag.OnRelease=function(d) d:Destroy() end
                        drag.OnCancel=function(d) d:Destroy() end
                        PostDragger(self:GetRootFrame(),event.KeyCode or 'LBUTTON',drag)
                    elseif y<thumb.Top() then c:ScrollPages('Vert',-1)
                    else c:ScrollPages('Vert',1) end
                    return true
                end
                return false
            end
            PaintSlider()
        end
        return c
    end
    S.panel=S.Group(frame); Size(S.panel,360,500)
    if not S.buttonPos then
        -- Reference position: near the upper-right HUD, left of its side bar.
        -- Keep offsets in FAF's scaled UI units; never alter the engine scale.
        local bw,bh=S.Layout.ScaleNumber(156),S.Layout.ScaleNumber(26)
        S.buttonPos={
            x=math.max(frame.Left(),frame.Right()-bw-S.Layout.ScaleNumber(120)),
            y=math.max(frame.Top(),math.min(frame.Top()+S.Layout.ScaleNumber(286),frame.Bottom()-bh)),
        }
    end
    S.panel.Depth:Set(depth); S.panel:EnableHitTest()
    local function Swallow(self,event)
        return event.Type=='ButtonPress' or event.Type=='ButtonRelease' or event.Type=='ButtonDClick' or event.Type=='WheelRotation' or event.Type=='MouseMotion'
    end
    S.panel.HandleEvent=Swallow
    local bg=S.Bitmap(S.panel); S.Layout.FillParent(bg,S.panel); bg.Depth:Set(depth+1); bg:SetSolidColor('ed101c28')
    bg:UseAlphaHitTest(false); bg:EnableHitTest(); bg.HandleEvent=Swallow
    local stripe=S.Bitmap(S.panel); stripe.psgFactionAccent=true; Size(stripe,360,3); Place(stripe,S.panel,0,0); stripe:SetSolidColor('ff50b9c9'); stripe:DisableHitTest(); stripe.Depth:Set(depth+2); stripe.Width:Set(S.panel.Width)
    S.title=Text(S.panel,'Squad Manager',12,10,14)
    local visibility=Button(frame,'auto_panel',0,0,156,function()
        -- v186: while the game hides its interface the button is hidden too; a
        -- click that still arrives (a queued event) must not open the panel.
        if S.gameplayHidden then return end
        S.armed=false; S.confirmIdleRetryGroup=false; S.Tooltip.DestroyMouseoverDisplay()
        if S.panel:IsHidden() then TreeVisible(S.panel,true); S.Render() else TreeVisible(S.panel,false) end
    end)
    local visPrev=visibility.HandleEvent
    -- Maui positions are cached LazyVars. Plain Lua table mutations are not
    -- tracked dependencies; write the control properties directly while dragging.
    visibility.Left:Set(S.buttonPos.x)
    visibility.Top:Set(S.buttonPos.y)
    -- v184: the factory column stands to the LEFT of the panel, so the panel
    -- keeps that much room between itself and the button -- or the screen edge.
    -- v186: the trajectory column stands to the RIGHT, so when the panel opens
    -- to the left of the button it keeps the same room on that side too.
    local STRIP=S.Strip
    local stripSpan=STRIP.WIDTH+STRIP.GAP
    S.panel.Left:Set(function()
        local bx=visibility.Left()
        local reserve=S.Layout.ScaleNumber(stripSpan)
        if bx+visibility.Width()*0.5<frame.Left()+frame.Width()*0.5 then
            return visibility.Right()+S.Layout.ScaleNumber(4)+reserve
        end
        return math.max(frame.Left()+reserve,bx-S.panel.Width()-S.Layout.ScaleNumber(4)-reserve)
    end)
    S.panel.Top:Set(function()
        return math.max(frame.Top()+S.Layout.ScaleNumber(8),
            math.min(visibility.Top(),frame.Bottom()-S.panel.Height()-S.Layout.ScaleNumber(8)))
    end)
    visibility.HandleEvent=function(self,event)
        local mods=event.Modifiers
        if mods and mods.Right then return true end
        if event.Type=='ButtonPress' and mods and mods.Left then
            local mx,my=event.MouseX or 0,event.MouseY or 0
            local origX,origY=self.Left(),self.Top()
            local moved=false
            local threshold=S.Layout.ScaleNumber(4)
            local drag=S.Dragger()
            drag.OnMove=function(d,x,y)
                local nx=origX+(x-mx)
                local ny=origY+(y-my)
                local bw=self.Width()
                nx=math.max(frame.Left(),math.min(nx,frame.Right()-bw))
                ny=math.max(frame.Top(),math.min(ny,frame.Bottom()-self.Height()))
                if math.abs(nx-origX)>threshold or math.abs(ny-origY)>threshold then moved=true end
                self.Left:Set(nx); self.Top:Set(ny)
                S.buttonPos.x=nx; S.buttonPos.y=ny
            end
            drag.OnRelease=function(d,x,y)
                if not moved then self:OnClick(mods) end
                d:Destroy()
            end
            drag.OnCancel=function(d) d:Destroy() end
            -- PostDragger registers the dragger with the engine so it receives
            -- OnMove/OnRelease events. Just returning it from HandleEvent does
            -- NOT work — the engine needs PostDragger to route mouse events.
            PostDragger(self:GetRootFrame(), event.KeyCode, drag)
            return true
        end
        return visPrev(self,event)
    end
    -- v184: the factory column. A Group under the panel, so TreeVisible(S.panel,…)
    -- shows and hides it with the panel, laid out to the LEFT of the panel's own
    -- rectangle (Maui does not clip a child to its parent). Its own background
    -- and accent make it read as the panel grown by one column.
    local strip=S.Group(S.panel); Size(strip,STRIP.WIDTH,500)
    strip.Left:Set(function() return S.panel.Left()-S.Layout.ScaleNumber(stripSpan) end)
    strip.Top:Set(function() return S.panel.Top() end)
    strip.Depth:Set(depth); strip:EnableHitTest(); strip.HandleEvent=Swallow
    S.factoryStrip=strip
    local stripBg=S.Bitmap(strip); S.Layout.FillParent(stripBg,strip); stripBg.Depth:Set(depth+1); stripBg:SetSolidColor('ed101c28')
    stripBg:UseAlphaHitTest(false); stripBg:EnableHitTest(); stripBg.HandleEvent=Swallow
    local stripAccent=S.Bitmap(strip); Size(stripAccent,STRIP.WIDTH,3); Place(stripAccent,strip,0,0)
    stripAccent:SetSolidColor('ff50b9c9'); stripAccent:DisableHitTest(); stripAccent.Depth:Set(depth+2)
    S.stripAccent=stripAccent
    -- The number on top: the group whose factories are shown. A click opens that
    -- group in the panel when it is not the open one (on «Траектория» the column
    -- follows the row chosen in the «Группы» list, which may be another group).
    local header=FlatRow(strip,'factory_strip_group',4,STRIP.HEADER_TOP,STRIP.WIDTH-8,STRIP.HEADER_HEIGHT,function()
        local g=S.StripGroup and S.StripGroup() or nil
        if not g then S.notice:SetText(T('no_group')); return end
        if tonumber(g.id)==tonumber((S.snapshot or {}).id) then return end
        S.OpenGroup(g)
    end)
    header.psgName='factory_strip_group'
    -- v185: the group's name on the first line, the trajectory it follows in
    -- brackets on the second; a group without one shows an empty second line.
    header.number=RowText(header,'',3,3,STRIP.WIDTH-14,11); header.number:SetColor('ffffffff')
    header.badge=RowText(header,'',3,17,STRIP.WIDTH-14,9); header.badge:SetColor('ff8df0aa')
    Help(header,'factory_strip_group',function()
        local g=S.StripGroup and S.StripGroup() or nil
        return g and S.WithBadge(T('factory_strip_group_title',{S.GroupName(g.id)}),g.id) or T('factory_strip_group')
    end)
    S.stripHeader=header
    S.stripCells={}; S.stripOffset=0; S.stripFactories={}
    for index=1,STRIP.CELLS do
        -- E-43: the handlers read the copy made in their own iteration.
        local slot=index
        local cell={}
        cell.button=FlatRow(strip,'factory_strip_'..slot,6,STRIP.CELLS_TOP+(slot-1)*STRIP.STEP,STRIP.CELL,STRIP.CELL,function()
            local f=cell.factory
            local u=f and ResolveEntity(f.entityId)
            if not u or u:IsDead() or u:GetArmy()~=GetFocusArmy() then S.notice:SetText(T('group_unavailable')); return end
            -- Only native selection, never Guard/queue/production commands.
            SelectUnits({u})
        end)
        cell.button.psgName='factory_strip_'..slot
        cell.button.psgWheel=function(rotation)
            -- The wheel slides the window one factory at a time; the last
            -- window ends on the last factory (no half-empty page).
            local last=math.max(0,table.getn(S.stripFactories or {})-STRIP.CELLS)
            S.stripOffset=math.max(0,math.min(last,(S.stripOffset or 0)+(rotation<0 and 1 or -1))); S.Render()
        end
        cell.image=S.Bitmap(cell.button); Size(cell.image,STRIP.CELL-4,STRIP.CELL-4); Place(cell.image,cell.button,2,2)
        cell.image.Depth:Set(depth+5); cell.image:DisableHitTest()
        Help(cell.button,'factory_strip',function()
            local f=cell.factory
            return f and (Name(f.blueprintId) .. ' [' .. tostring(f.blueprintId) .. '] #' .. tostring(f.entityId) .. ' ' .. tostring(f.tier or '?') .. ' | ' .. T('factory_' .. (f.kind or 'land')) .. ' | ' .. T('factory_role_' .. (f.role or 'assistant')) .. (f.connected==false and ' | ' .. T('factory_disconnected') or '')) or T('factory_strip')
        end)
        S.stripCells[slot]=cell
    end
    -- «1–6 / 8» under the cells, only when the group has more factories than cells.
    S.stripPage=Text(strip,'',6,STRIP.CELLS_TOP+STRIP.CELLS*STRIP.STEP,9)
    S.Layout.SetWidth(S.stripPage,STRIP.WIDTH-10); S.stripPage:SetNewClipToWidth(true)
    -- v186: the trajectory column to the RIGHT of the panel (owner, 2026-12-30).
    -- On top the code of the selected trajectory -- «A-1»: the first letter of
    -- its Latin name and its number -- and its name under the code; below them
    -- the main factories of its groups, in the order of assignment.  It is a
    -- viewer: a cell selects that factory on the map, the head selects all of
    -- them; a group is put on a trajectory on «Траектория» → «Назначены», never
    -- here.  Like the factory column it is a Group under the panel, shown and
    -- hidden with it, on every tab.
    local column=S.Group(S.panel); Size(column,STRIP.WIDTH,500)
    column.Left:Set(function()
        -- Right after the panel; never past the edge of the screen.
        return math.min(S.panel.Right()+S.Layout.ScaleNumber(STRIP.GAP),frame.Right()-S.Layout.ScaleNumber(STRIP.WIDTH))
    end)
    column.Top:Set(function() return S.panel.Top() end)
    column.Depth:Set(depth); column:EnableHitTest(); column.HandleEvent=Swallow
    S.trajectoryColumn=column
    local columnBg=S.Bitmap(column); S.Layout.FillParent(columnBg,column); columnBg.Depth:Set(depth+1); columnBg:SetSolidColor('ed101c28')
    columnBg:UseAlphaHitTest(false); columnBg:EnableHitTest(); columnBg.HandleEvent=Swallow
    local columnAccent=S.Bitmap(column); Size(columnAccent,STRIP.WIDTH,3); Place(columnAccent,column,0,0)
    columnAccent:SetSolidColor('ff50b9c9'); columnAccent:DisableHitTest(); columnAccent.Depth:Set(depth+2)
    S.columnAccent=columnAccent
    local columnHead=FlatRow(column,'trajectory_column_head',4,STRIP.HEADER_TOP,STRIP.WIDTH-8,STRIP.HEADER_HEIGHT,function()
        local t=S.ColumnTrajectory and S.ColumnTrajectory() or nil
        if not t then S.notice:SetText(T('trajectory_none')); return end
        local units={}
        for _,g in ipairs(S.columnGroups or {}) do
            local u=ResolveEntity(g.rootEntityId)
            if u and not u:IsDead() and u:GetArmy()==GetFocusArmy() then units[table.getn(units)+1]=u end
        end
        if table.getn(units)==0 then S.notice:SetText(T('trajectory_column_empty',{S.TrajectoryName(t.id)})); return end
        -- Only native selection, never Guard/queue/production commands.
        SelectUnits(units)
    end)
    columnHead.psgName='trajectory_column_head'
    columnHead.code=RowText(columnHead,'',3,3,STRIP.WIDTH-14,11); columnHead.code:SetColor('ffffffff')
    columnHead.name=RowText(columnHead,'',3,17,STRIP.WIDTH-14,9); columnHead.name:SetColor('ff8df0aa')
    Help(columnHead,'trajectory_column_head',function()
        local t=S.ColumnTrajectory and S.ColumnTrajectory() or nil
        return t and T('trajectory_list_title',{S.TrajectoryName(t.id)})..' '..S.TrajectoryCode(t.id) or T('trajectory_column_head')
    end)
    S.columnHeader=columnHead
    S.columnCells={}; S.columnOffset=0; S.columnGroups={}
    for index=1,STRIP.CELLS do
        -- E-43: the handlers read the copy made in their own iteration.
        local slot=index
        local cell={}
        cell.button=FlatRow(column,'trajectory_column_'..slot,6,STRIP.CELLS_TOP+(slot-1)*STRIP.STEP,STRIP.CELL,STRIP.CELL,function()
            local g=cell.group
            local u=g and ResolveEntity(g.rootEntityId)
            if not u or u:IsDead() or u:GetArmy()~=GetFocusArmy() then S.notice:SetText(T('group_unavailable')); return end
            -- Only native selection, never Guard/queue/production commands.
            SelectUnits({u})
        end)
        cell.button.psgName='trajectory_column_'..slot
        cell.button.psgWheel=function(rotation)
            local last=math.max(0,table.getn(S.columnGroups or {})-STRIP.CELLS)
            S.columnOffset=math.max(0,math.min(last,(S.columnOffset or 0)+(rotation<0 and 1 or -1))); S.Render()
        end
        cell.image=S.Bitmap(cell.button); Size(cell.image,STRIP.CELL-4,STRIP.CELL-4); Place(cell.image,cell.button,2,2)
        cell.image.Depth:Set(depth+5); cell.image:DisableHitTest()
        Help(cell.button,'trajectory_column',function()
            local g=cell.group
            return g and (S.WithBadge(S.GroupName(g.id),g.id) .. ' | ' .. Name(g.rootBlueprintId) .. ' [' .. tostring(g.rootBlueprintId) .. '] #' .. tostring(g.rootEntityId) .. ' ' .. tostring(g.rootTier or '?') .. (g.rootLost and ' | ' .. T('factory_disconnected') or '')) or T('trajectory_column')
        end)
        S.columnCells[slot]=cell
    end
    -- «1–6 / 8» under the cells, only when the trajectory has more groups than cells.
    S.columnPage=Text(column,'',6,STRIP.CELLS_TOP+STRIP.CELLS*STRIP.STEP,9)
    S.Layout.SetWidth(S.columnPage,STRIP.WIDTH-10); S.columnPage:SetNewClipToWidth(true)
    local function TogglePower()
        local unit,group=SelectedFactory()
        if not unit then
            -- v181: several factories selected -- the sim makes them one group
            -- (or says why not); a selection of none is still "no factory".
            if table.getn(GetSelectedUnits() or {})>1 then Send('power'); return end
            S.notice:SetText(T('select_factory')); return
        end
        if group and group.id~=S.snapshot.id then S.notice:SetText(T('group_loading')); return end
        if group and S.snapshot.completed then Send('sequence_restart',nil,{groupId=group.id,expectedRevision=S.snapshot.revision})
        elseif group and S.snapshot.state=='fault' then Send('repair') else Send('power') end
    end
    local powerButton=Button(S.panel,'power',12,34,332,TogglePower)
    -- Every run switch, on either page, is rendered from the same state so a
    -- duplicated control can never show a different value from the original.
    S.runToggles={{kind='power',text='power',button=powerButton}}
    S.pages={}
    -- v172: five top-level tabs. Experimental orders have their own page; they
    -- are no longer hidden in sub-tabs of the Trajectory page.  The last tab is
    -- wider so «Ударный отряд» does not have to be squeezed into a tiny button.
    local tabWidths={60,60,64,68,92}; local tabX=4
    for i,name in ipairs({'groups','overview','squads','trajectory','experimental'}) do
        local key=name
        Button(S.panel,key,tabX,67,tabWidths[i],function() ShowTab(key) end)
        tabX=tabX+tabWidths[i]+2
        local page=S.Group(S.panel); Size(page,344,350); Place(page,S.panel,8,104); page.Depth:Set(depth+2); page:DisableHitTest(); S.pages[key]=page
    end
    -- v166: the Trajectory page is 350 like every other page, and its rows are
    -- laid out so that the sub-tabs own their bands (see RenderTrajectory). It used
    -- to be 384: 104 + 384 = 488 reached into the notice block at 458, so the modal
    -- message was drawn over the merge buttons.
    Size(S.pages.trajectory,344,350)
    Size(S.pages.experimental,344,350)
    local page=S.pages.groups
    S.groupCells={}; S.groupOffset=0; S.groupSlots=6
    S.OpenGroup=function(g)
        if S.dirty or S.pendingSave then S.notice:SetText(T('dirty')); return end
        if not g then return end
        S.confirmRemoveGroup=false; S.confirmClearGroup=false; S.confirmIdleRetryGroup=false
        if g.rootLost then
            -- There is no selectable factory. Preserve the player's selection
            -- and suppress follow-focus until it actually changes.
            local selected=GetSelectedUnits() or {}
            local ok,id=S.Diagnostics.Pcall(function() return table.getn(selected)==1 and selected[1]:GetEntityId() or false end)
            S.ignoreSelectionId=ok and id or false
        else
            local unit=ResolveEntity(g.rootEntityId)
            if not unit or unit:IsDead() or unit:GetArmy()~=GetFocusArmy() then S.notice:SetText(T('group_unavailable')); return end
            S.ignoreSelectionId=nil
            SelectUnits({unit})
        end
        S.openingGroup=g.id; S.openWait=0; Send('group_open',nil,{groupId=g.id})
    end
    local function GroupCell(index)
        local cell={}
        cell.button=FlatRow(page,'group_slot_' .. index,4,4+(index-1)*35,332,33,function() S.OpenGroup(cell.group) end)
        cell.button.psgName='command_open'
        cell.button.psgWheel=function(rotation)
            S.groupOffset=math.max(0,math.min(math.max(0,math.floor((table.getn(S.groups)-1)/S.groupSlots)*S.groupSlots),S.groupOffset+(rotation<0 and 1 or -1))); S.Render()
        end
        cell.image=S.Bitmap(cell.button); Size(cell.image,26,26); Place(cell.image,cell.button,2,3); cell.image.Depth:Set(depth+5); cell.image:DisableHitTest()
        cell.title=RowText(cell.button,'',34,1,292,11)
        cell.detail=RowText(cell.button,'',34,17,292,10)
        -- Only for a group without a main factory: name one, or drop the group.
        cell.assign=FlatRow(cell.button,'group_assign_' .. index,186,1,72,16,function()
            local g=cell.group
            if g and g.awaiting then Send('assign_root',nil,{groupId=g.id,expectedRevision=g.revision}) end
        end)
        cell.remove=FlatRow(cell.button,'group_remove_' .. index,260,1,70,16,function()
            local g=cell.group
            if not g or not g.awaiting then return end
            local now=S.uiClock or 0
            local asked=S.confirmRowRemove
            if not asked or asked.id~=g.id or now-asked.at>4 then
                S.confirmRowRemove={id=g.id,at=now}; S.notice:SetText(T('confirm_remove_group')); S.Render(); return
            end
            if now-asked.at<0.4 then return end -- a double click is not a confirmation
            S.confirmRowRemove=nil; Send('disable',nil,{groupId=g.id,expectedRevision=g.revision})
        end)
        for name,button in pairs({row_assign=cell.assign,row_remove=cell.remove}) do
            button.Depth:Set(depth+7); button:SetSolidColor(name=='row_remove' and 'ff5a2a2a' or 'ff1f4a5a')
            button.psgName=name
            button.label=RowText(button,T(name),3,1,68,10); button.label.Depth:Set(depth+8)
            Help(button,name)
        end
        Help(cell.button,'groups',function()
            local g=cell.group
            return g and (S.WithBadge(S.GroupName(g.id),g.id) .. ' | #' .. tostring(g.rootEntityId) .. ' ' .. tostring(g.rootBlueprintId) .. ' | ' .. (g.awaiting and AwaitingText(g.awaiting) or g.rootLost and RootCheckText(g.rootCheckReason,g.rootCheckDetail) or T('state_' .. g.status)) .. ' | ' .. T('group_counts',{g.assistants or 0,g.squads or 0})) or T('groups')
        end)
        S.groupCells[index]=cell
    end
    for i=1,S.groupSlots do GroupCell(i) end
    Button(page,'groups_previous',4,216,48,function() S.groupOffset=math.max(0,S.groupOffset-S.groupSlots); S.Render() end)
    Button(page,'groups_next',60,216,48,function()
        if S.groupOffset+S.groupSlots<table.getn(S.groups) then S.groupOffset=S.groupOffset+S.groupSlots end
        S.Render()
    end)
    S.groupPage=Text(page,'',116,222,11)
    S.Layout.SetWidth(S.groupPage,104); S.groupPage:SetNewClipToWidth(true)
    -- Only this player's screen: the mode is kept in the profile and never sent to the sim.
    S.mapButton=Button(page,'map_mode',226,216,110,function()
        S.legacyMap=true
        S.mapMode=S.MapModule.NextMode(S.mapMode); S.MapModule.SaveMode(S.mapMode)
        S.mapButton.label:SetText(T('map_mode_'..S.mapMode)); S.notice:SetText(T('map_mode_hint_'..S.mapMode)); DrawMap()
    end)
    S.mapButton.label:SetText(T('map_mode_'..S.mapMode)); S.mapButton.label:SetFont(S.UI.bodyFont,11)
    -- Hidden compatibility control: the visible route_visibility button below
    -- replaces it for players; the inherited mocks can still exercise v172.
    S.mapButton:ApplyFunction(function(c) c.psgHidden=true; c:Hide() end)
    Button(page,'add_group',4,250,332,function()
        if S.dirty then S.notice:SetText(T('dirty')); return end
        Send('configure')
    end)
    S.RemoveGroup=function()
        if not S.snapshot.id then S.notice:SetText(T('no_group')); return end
        if S.dirty or S.pendingSave then S.notice:SetText(T('dirty')); return end
        if not S.confirmRemoveGroup then S.confirmRemoveGroup=true; S.notice:SetText(T('confirm_remove_group')); return end
        S.confirmRemoveGroup=false; Send('disable',nil,{groupId=S.snapshot.id,expectedRevision=S.snapshot.revision})
    end
    Button(page,'remove_group',4,286,332,S.RemoveGroup)
    page=S.pages.overview
    S.managerWide=frame.Width()>=S.Layout.ScaleNumber(700)
    S.managerWidth=S.managerWide and 660 or 360
    Size(page,S.managerWide and 652 or 344,350)
    Text(page,T('factory_list'),4,62,12)
    S.factoryCells={}; S.factoryOffset=0; S.factorySlots=S.managerWide and 7 or 3
    local function FactoryCell(index)
        local cell={}
        local y=82+(index-1)*23
        cell.button=FlatRow(page,'factory_slot_' .. index,4,y,324,22,function()
            local f=cell.factory
            local u=f and ResolveEntity(f.entityId)
            if not u or u:IsDead() or u:GetArmy()~=GetFocusArmy() then S.notice:SetText(T('group_unavailable')); return end
            -- Only native selection, never Guard/queue/production commands.
            SelectUnits({u})
        end)
        Help(cell.button,'factory_list',function()
            local f=cell.factory
            return f and (Name(f.blueprintId) .. ' [' .. tostring(f.blueprintId) .. '] #' .. f.entityId .. ' | ' .. T('factory_' .. (f.kind or 'land')) .. ' | ' .. T('factory_role_' .. (f.role or 'assistant')) .. (f.connected==false and ' | ' .. T('factory_disconnected') or '')) or T('factory_list')
        end)
        cell.image=S.Bitmap(cell.button); Size(cell.image,20,20); Place(cell.image,cell.button,1,1); cell.image.Depth:Set(depth+5); cell.image:DisableHitTest()
        cell.title=RowText(cell.button,'',28,4,290,11)
        cell.button.psgWheel=function(rotation)
            S.factoryOffset=math.max(0,math.min(math.max(0,math.floor((table.getn(S.managerFactories or {})-1)/S.factorySlots)*S.factorySlots),S.factoryOffset+(rotation<0 and 1 or -1))); S.Render()
        end
        S.factoryCells[index]=cell
    end
    for i=1,S.factorySlots do FactoryCell(i) end
    local factoryNavY=S.managerWide and 246 or 166
    Button(page,'factories_previous',4,factoryNavY,48,function() S.factoryOffset=math.max(0,S.factoryOffset-S.factorySlots); S.Render() end)
    Button(page,'factories_next',60,factoryNavY,48,function()
        if S.factoryOffset+S.factorySlots<table.getn(S.managerFactories or {}) then S.factoryOffset=S.factoryOffset+S.factorySlots end
        S.Render()
    end)
    S.factoryPage=Text(page,'',116,factoryNavY+6,10)
    S.Layout.SetWidth(S.factoryPage,50); S.factoryPage:SetNewClipToWidth(true)
    -- The two old consent switches stay as hidden compatibility controls for
    -- the historical mock suite.  Only one owner-facing control is visible:
    -- the four-state route visibility selector, using their combined footprint.
    S.shareButton=Button(page,'share_routes',172,factoryNavY,78,RouteControls.share)
    S.allyButton=Button(page,'ally_routes',256,factoryNavY,78,RouteControls.ally)
    S.shareButton:ApplyFunction(function(c) c.psgHidden=true; c:Hide() end)
    S.allyButton:ApplyFunction(function(c) c.psgHidden=true; c:Hide() end)
    S.routeButton=Button(page,'route_visibility',172,factoryNavY,162,RouteControls.cycle)
    RouteControls.refresh(); RouteControls.refreshMode()
    local squadX=S.managerWide and 348 or 4
    Text(page,T('saved_squads'),squadX,S.managerWide and 62 or 202,12)
    -- Create the saved list after the existing editor/route lists to keep their
    -- independent handlers; binding uses the accepted snapshot, not a draft.
    Button(page,'open_editor',4,282,S.managerWide and 208 or 160,function() ShowTab('squads') end)
    S.ClearSquads=function()
        if not S.snapshot.id then S.notice:SetText(T('no_group')); return end
        if S.dirty or S.pendingSave then S.notice:SetText(T('dirty')); return end
        if S.confirmClearGroup~=S.snapshot.id then S.confirmClearGroup=S.snapshot.id; S.notice:SetText(T('confirm_clear_squads')); return end
        S.confirmClearGroup=false
        Send('squads_clear',nil,{groupId=S.snapshot.id,expectedRevision=S.snapshot.revision})
    end
    Button(page,'squads_clear',S.managerWide and 348 or 172,282,S.managerWide and 240 or 160,S.ClearSquads)
    local primary=Button(page,'next_step',4,320,332,function()
        local s=S.snapshot
        if s.completed then Send('sequence_restart',nil,{groupId=s.id,expectedRevision=s.revision})
        elseif s.state=='fault' then Send('repair')
        elseif not s.id or s.state=='off' then Send('power')
        elseif (s.total or 0)==0 then ShowTab('squads')
        elseif not s.rally then Arm('rally')
        elseif table.getn(s.route or {})==0 then S.notice:SetText(T('route_marker_needed'))
        elseif s.state=='paused' then Send('power')
        else ShowTab('squads') end
    end)
    primary:ApplyFunction(function(c) c.psgHidden=true; c:Hide() end); primary:DisableHitTest()
    S.blockerButton=Button(page,'select_rally_blocker',4,320,332,function()
        if S.dirty or S.pendingSave then S.notice:SetText(T('dirty')); return end
        local s=S.snapshot
        local sample=s.rallyBlockers
        local age=sample and type(s.tick)=='number' and type(sample.tick)=='number' and s.tick-sample.tick or -1
        if s.reason~='dispatch_wait_member' or not sample or type(sample.ids)~='table'
            or age<0 or age>30 or not sample.ids[1] then
            S.notice:SetText(T('rally_blocker_unavailable')); return
        end
        local id=sample.ids[1]
        local ok,unit=S.Diagnostics.Pcall(function()
            local u=ResolveEntity(id)
            if u and not u:IsDead() and u:GetArmy()==GetFocusArmy() and SameEntityId(u:GetEntityId(),id) then return u end
        end)
        if not ok or not unit then S.notice:SetText(T('rally_blocker_unavailable')); return end
        -- Explicit UI selection only; never send a sim callback or an order.
        SelectUnits({unit}); S.notice:SetText(T('rally_blocker_selected'))
    end)
    page=S.pages.squads
    S.editorWide=frame.Width()>=S.Layout.ScaleNumber(700)
    S.editorWidth=S.editorWide and 660 or 360
    -- Back to 350: a taller page drew the run switches over the message block
    -- and pushed the editor past the panel's visible bottom (screenshot from
    -- the player, v91). The switches fit inside the page instead.
    Size(page,S.editorWide and 652 or 344,350)
    Text(page,T('icon_editor_hint'),4,0,11)
    S.unitCells={}; S.tierButtons={}; S.catalogueTier='ALL'; S.gridOffset=0
    -- Narrow: 6 slots (one row) so the composition icon strip fits below.
    -- Wide: 18 slots (three rows) alongside the right panel.
    S.gridSlots=S.editorWide and 18 or 6
    local function ChangeUnit(bp,delta)
        if not bp then S.notice:SetText(T('select_type_first')); return end
        -- With no squad at all, the first click on a unit used to be a dead end
        -- ("add a squad first"): the player had to find + Squad, then click the
        -- unit again. Creating the draft here is the whole point - one click on
        -- a unit is the natural way to start. It stays a DRAFT: saving is still
        -- a separate, explicit action.
        if not Plan() then
            if delta<=0 then S.notice:SetText(T('add_plan_first')); return end
            if not S.snapshot.id or S.snapshot.state=='off' then S.addAfterEnable=true; S.firstUnitAfterEnable=bp; S.firstUnitCount=delta; Send('power'); return end
            if table.getn(S.draft)>=S.maxPlans then S.notice:SetText(T('add_plan_first')); return end
            table.insert(S.draft,{items={},repeats=1,formation='GrowthFormation'})
            S.planIndex=table.getn(S.draft); S.planOffset=math.max(0,S.planIndex-(S.planCardCount or 1))
            S.notice:SetText(T('draft_created'))
        end
        local total=0; local found=false
        for _,item in ipairs(Plan().items) do total=total+item.count; if item.blueprint==bp then found=item end end
        if delta>0 and (total>=512 or (not found and table.getn(Plan().items)>=32)) then S.notice:SetText(T('invalid_plan')); return end
        S.selectedBlueprint=bp
        if found then
            found.count=found.count+delta
            if found.count<=0 then for i,item in ipairs(Plan().items) do if item==found then table.remove(Plan().items,i); break end end end
        elseif delta>0 then table.insert(Plan().items,{blueprint=bp,count=delta})
        else return end
        Changed()
    end
    ChangeUnit=S.Diagnostics.Wrap('ui.ChangeUnit',ChangeUnit)
    for i,tier in ipairs({'ALL','T1','T2','T3','EXP'}) do
        local value=tier
        local c=Button(page,'tier_' .. value,4+(i-1)*66,25,62,function()
            S.catalogueTier=value; S.gridOffset=0; S.Render()
        end)
        S.tierButtons[value]=c
    end
    local function UnitCell(index)
        local slot={}
        local catStartY=S.editorWide and 64 or 50
        slot.button=Button(page,'unit_slot_' .. index,4+math.mod(index-1,6)*54,catStartY+math.floor((index-1)/6)*50,48,function(mods) ChangeUnit(slot.bp,(mods and mods.Shift) and 5 or 1) end)
        Size(slot.button,48,46)
        slot.button.label:SetText(''); slot.button.label.psgHidden=true
        slot.border=S.Bitmap(slot.button); Size(slot.border,48,46); Place(slot.border,slot.button,0,0); slot.border.Depth:Set(depth+5); slot.border:DisableHitTest()
        slot.image=S.Bitmap(slot.button); Size(slot.image,44,42); Place(slot.image,slot.button,2,2); slot.image.Depth:Set(depth+6); slot.image:DisableHitTest()
        -- Semi-transparent badge behind the count so the number is readable on
        -- ANY icon: light UEF, dark Cybran, modded units. The badge gives a
        -- known background; white text is always high-contrast on it.
        slot.countBg=S.Bitmap(slot.button); Size(slot.countBg,18,16); Place(slot.countBg,slot.button,28,28)
        slot.countBg.Depth:Set(depth+7); slot.countBg:DisableHitTest()
        slot.countBg:SetSolidColor('00000000'); slot.countBg:SetHidden(true)
        slot.count=Text(slot.button,'',29,29,15); slot.count.Depth:Set(depth+8); slot.count:DisableHitTest(); slot.count:SetColor('fff0f0f0')
        Help(slot.button,'unit_slot',function()
            if not slot.bp then return T('catalogue_empty') end
            local hash=((S.nameIndex or {})[slot.bp] or {}).CategoriesHash or {}
            local tier=hash.EXPERIMENTAL and 'EXP' or hash.TECH3 and 'T3' or hash.TECH2 and 'T2' or hash.TECH1 and 'T1' or '?'
            return Name(slot.bp) .. ' [' .. slot.bp .. '] ' .. tier .. (slot.future and ' | ' .. T('unit_future') or '')
        end)
        local previous=slot.button.HandleEvent
        slot.button.HandleEvent=S.Diagnostics.Wrap('ui.UnitCell.'..tostring(index)..'.event',function(self,event)
            local mods=event.Modifiers
            -- RMB: ALWAYS swallow — never reach the FAF Button. The FAF Button
            -- (lua/maui/button.lua) creates a Dragger on ANY ButtonPress and
            -- fires OnClick on ANY release, without checking which button. If
            -- RMB reaches 'previous', the Dragger fires OnClick(+1) on RMB
            -- release. Swallowing RMB here prevents that, whether or not slot.bp
            -- is set.
            if mods and mods.Right then
                if event.Type=='ButtonPress' and slot.bp then
                    ChangeUnit(slot.bp, mods.Shift and -5 or -1)
                end
                return true
            end
            -- LMB and all other events (MouseEnter/MouseExit/WheelRotation):
            -- delegate to the FAF Button, which creates a Dragger on press and
            -- fires OnClick on release. The Dragger is REQUIRED for the release
            -- event to reach the control in the real FAF engine — bypassing it
            -- (v51 attempt) caused ButtonRelease to never arrive, so clicks on
            -- unit icons stopped working entirely (game_28270441).
            return previous(self,event)
        end)
        S.unitCells[index]=slot
    end
    for i=1,S.gridSlots do UnitCell(i) end
    local navY=S.editorWide and 216 or 102
    Button(page,'catalogue_previous',4,navY,62,function() S.gridOffset=math.max(0,S.gridOffset-S.gridSlots); S.Render() end)
    Button(page,'catalogue_next',74,navY,62,function()
        if S.gridOffset+S.gridSlots<table.getn(S.filteredCatalogue or {}) then S.gridOffset=S.gridOffset+S.gridSlots end
        S.Render()
    end)
    S.catalogueStatus=Text(page,'',145,navY+6,11)
    S.Layout.SetWidth(S.catalogueStatus,50); S.catalogueStatus:SetNewClipToWidth(true)
    Button(page,'import_template',200,navY,136,function() S.OpenTemplates() end)
    local listX=S.editorWide and 360 or 4
    -- Compact plan selector: one short row per plan (number + repeat + total),
    -- no unit names — the composition icons below show what is in each squad.
    S.planList=List(page,listX,S.editorWide and 22 or 138,S.editorWide and 284 or 320,S.editorWide and 36 or 40,'plan_list')
    S.planList.OnClick=function(self,row)
        if not S.draft[row+1] then return end
        S.confirmDelete=false; S.planIndex=row+1; S.Render()
    end
    -- Plan cards show each composition in its own row, rather than a detached
    -- strip for the currently selected plan. Wheel over the cards to page plans.
    S.planOffset=0; S.planIconOffset=0; S.planCards={}; S.planCardCount=S.editorWide and 4 or 2
    local planY=S.editorWide and 22 or 138
    local planW=S.editorWide and 284 or 320
    local cardH=S.editorWide and 55 or 68
    S.planList:ApplyFunction(function(c) c.psgHidden=true; c:Hide() end); S.planList:DisableHitTest()
    for i=1,S.planCardCount do
        local card={}
        card.button=FlatRow(page,'plan_card_' .. i,listX,planY+(i-1)*cardH,planW,cardH-2,function()
            if card.index and S.draft[card.index] then S.confirmDelete=false; S.planIndex=card.index; S.Render() end
        end)
        card.button.psgWheel=function(rotation,mods)
            if mods and mods.Shift then
                local plan=card.index and S.draft[card.index]
                local count=plan and table.getn(plan.items or {}) or 0
                if rotation<0 then S.planIconOffset=math.min(math.max(0,count-table.getn(card.icons)),S.planIconOffset+1)
                elseif rotation>0 then S.planIconOffset=math.max(0,S.planIconOffset-1) end
            else
                if rotation<0 then S.planOffset=math.min(math.max(0,table.getn(S.draft)-S.planCardCount),S.planOffset+1)
                elseif rotation>0 then S.planOffset=math.max(0,S.planOffset-1) end
            end
            S.Render()
        end
        Help(card.button,'plan_card')
        card.title=RowText(card.button,'',3,2,planW-6,10)
        card.icons={}
        local n=math.floor((planW-4)/34)
        for j=1,n do
            local icon={}
            icon.base=S.Bitmap(card.button); Size(icon.base,32,32); Place(icon.base,card.button,2+(j-1)*34,19)
            icon.base.Depth:Set(depth+5); icon.base:DisableHitTest()
            icon.image=S.Bitmap(icon.base); Size(icon.image,32,32); Place(icon.image,icon.base,0,0); icon.image.Depth:Set(depth+6); icon.image:DisableHitTest()
            icon.bg=S.Bitmap(icon.base); Size(icon.bg,21,14); Place(icon.bg,icon.base,11,18); icon.bg:SetSolidColor('cc0a0e14'); icon.bg.Depth:Set(depth+7); icon.bg:DisableHitTest()
            icon.count=Text(icon.base,'',12,18,11); icon.count.Depth:Set(depth+8); icon.count:DisableHitTest()
            card.icons[j]=icon
        end
        S.planCards[i]=card
    end
    local actionY=S.editorWide and 250 or 292
    Button(page,'add_plan',listX,actionY,S.editorWide and 106 or 80,function()
        if not S.snapshot.id or S.snapshot.state=='off' then S.addAfterEnable=true; Send('power'); return end
        if table.getn(S.draft)>=S.maxPlans then return end
        table.insert(S.draft,{items={},repeats=1,formation='GrowthFormation'}); S.planIndex=table.getn(S.draft); S.planOffset=math.max(0,S.planIndex-(S.planCardCount or 1)); Changed()
    end)
    local function IconButton(key,x,y,texture,fn)
        local c=Button(page,key,x,y,48,fn)
        c.label:SetText(''); c.label.psgHidden=true
        local image=S.Bitmap(c); Size(image,28,28); Place(image,c,10,0); image.Depth:Set(depth+5); image:DisableHitTest()
        -- v114: guard like S.SetIcon (E-18/O-2): never hand SetTexture an empty
        -- or non-string path, and skip silently if the control has no SetTexture.
        local path=nil
        if type(metadata.location)=='string' and string.len(metadata.location)>0
            and type(texture)=='string' and string.len(texture)>0 then
            path=metadata.location .. '/textures/' .. texture .. '.dds'
        end
        if path and callable(image.SetTexture) then image:SetTexture(path) end
        return c
    end
    IconButton('delete_squad_icon',listX+(S.editorWide and 114 or 84),actionY,'delete-skull',function()
        if not Plan() then return end
        if S.pendingSave then S.notice:SetText(T('save_waiting')); return end
        if not S.confirmDelete then S.confirmDelete=true; S.notice:SetText(T('delete_warning')); return end
        table.remove(S.draft,S.planIndex); S.planIndex=math.max(1,S.planIndex-1); Changed()
        local valid=true
        for _,plan in ipairs(S.draft) do if table.getn(plan.items)==0 then valid=false end end
        if valid then Send('plans_delete',nil,{plans=Copy(S.draft),groupId=S.draftGroup,expectedRevision=S.draftRevision}) end
    end)
    Button(page,'up',listX+(S.editorWide and 168 or 132),actionY,44,function() if S.planIndex>1 then S.draft[S.planIndex],S.draft[S.planIndex-1]=S.draft[S.planIndex-1],S.draft[S.planIndex]; S.planIndex=S.planIndex-1; Changed() end end)
    Button(page,'down',listX+(S.editorWide and 222 or 180),actionY,44,function() if S.planIndex<table.getn(S.draft) then S.draft[S.planIndex],S.draft[S.planIndex+1]=S.draft[S.planIndex+1],S.draft[S.planIndex]; S.planIndex=S.planIndex+1; Changed() end end)
    IconButton('save_squad_icon',S.editorWide and listX+222 or 228,S.editorWide and 289 or actionY,'save-disk',function()
        if not S.dirty then return end
        Send('plans_save',nil,{plans=Copy(S.draft),groupId=S.draftGroup,expectedRevision=S.draftRevision})
    end)
    Button(page,'discard_editor',S.editorWide and listX or 276,S.editorWide and 289 or actionY,S.editorWide and 204 or 44,function()
        if S.pendingSave then S.notice:SetText(T('save_waiting')); return end
        if S.dirty and not S.confirmDiscard then S.confirmDiscard=true; S.notice:SetText(T('discard_warning')); return end
        S.confirmDiscard=false; S.dirty=false; S.draft=Copy(S.snapshot.plans or {}); S.draftRevision=S.snapshot.revision
        S.planIndex=math.max(1,math.min(S.planIndex,table.getn(S.draft))); S.Render()
    end)
    S.repeatText=Text(page,'',4,S.editorWide and 258 or 324,11)
    local repeatY=S.editorWide and 250 or 322
    IconButton('repeat_less',S.editorWide and 116 or 72,repeatY,'repeat-minus',function() if Plan() then Plan().repeats=math.max(1,Plan().repeats-1); Changed() end end)
    IconButton('repeat_more',S.editorWide and 170 or 112,repeatY,'repeat-plus',function() if Plan() then Plan().repeats=math.min(99,Plan().repeats+1); Changed() end end)
    local formationY=S.editorWide and 289 or 322
    local wideButton=Button(page,'wide',S.editorWide and 4 or 160,formationY,S.editorWide and 156 or 84,function() if Plan() then Plan().formation='AttackFormation'; Changed() end end)
    local columnButton=Button(page,'column',S.editorWide and 168 or 248,formationY,S.editorWide and 156 or 84,function() if Plan() then Plan().formation='GrowthFormation'; Changed() end end)
    -- The formation text repeated what the pair of buttons already says; with
    -- the active face on the buttons the line is not needed and its space is
    -- used by the run switches.
    S.formationText=Text(page,'',4,S.editorWide and 325 or 354,11)
    S.formationText.psgHidden=true
    S.formationButtons={wide=wideButton,column=columnButton}
    -- v108: UIFile() can resolve to '' when the icon is missing. Passing '' to
    -- SetTexture produced "GetResource: Invalid name" warnings in
    -- game_28292236.log; skip the call and keep the previous texture instead.
    S.iconEmptyWarned=false
    S.SetIcon=function(image,path)
        if type(image)~='table' or not callable(image.SetTexture) then return end
        if type(path)~='string' or string.len(path)==0 then
            if not S.iconEmptyWarned then S.iconEmptyWarned=true; WARN('[PSG_PLAYTEST_UI] icon_path_empty') end
            return
        end
        image:SetTexture(path); S.LedgerNote('icons')
    end
    S.IconPath=function(bp)
        bp=bp or 'default'
        local path=S.iconPaths[bp]
        if not path then
            Name(bp)
            -- Match FAF construction.lua: the unit's canonical blueprint ID,
            -- not an unrelated Display.IconName, selects its build icon.
            path=S.UI.UIFile('/icons/units/' .. bp .. '_icon.dds',true)
            if DiskGetFileInfo and not DiskGetFileInfo(path) then path=S.UI.UIFile('/icons/units/default_icon.dds',true) end
            S.iconPaths[bp]=path
        end
        return path
    end
    S.RenderGrid=function()
        local signature=S.catalogueTier .. '|' .. table.concat(S.snapshot.catalogue or {},'|') .. '||' .. table.concat(S.snapshot.future or {},'|')
        if signature~=S.catalogueSignature then
            S.catalogueSignature=signature; S.filteredCatalogue={}; S.buildableNow={}
            for _,bp in ipairs(S.snapshot.catalogue or {}) do S.buildableNow[bp]=true end
            for _,source in ipairs({S.snapshot.catalogue or {},S.snapshot.future or {}}) do for _,bp in ipairs(source) do
                Name(bp)
                local hash=((S.nameIndex or {})[bp] or {}).CategoriesHash or {}
                local tier=hash.EXPERIMENTAL and 'EXP' or hash.TECH3 and 'T3' or hash.TECH2 and 'T2' or hash.TECH1 and 'T1' or '?'
                if S.catalogueTier=='ALL' or S.catalogueTier==tier then table.insert(S.filteredCatalogue,bp) end
            end end
        end
        local list=S.filteredCatalogue or {}
        S.gridOffset=math.min(S.gridOffset,math.max(0,math.floor((table.getn(list)-1)/S.gridSlots)*S.gridSlots))
        local counts={}; if Plan() then for _,item in ipairs(Plan().items) do counts[item.blueprint]=item.count end end
        for i,slot in ipairs(S.unitCells) do
            slot.bp=list[S.gridOffset+i]
            slot.button:ApplyFunction(function(c) c.psgHidden=not slot.bp end)
            slot.button.label.psgHidden=true
            if slot.bp then
                local path=S.IconPath(slot.bp)
                if slot.path~=path then S.SetIcon(slot.image,path); slot.path=path end
                local n=counts[slot.bp] or 0
                CountBadge(slot.countBg,slot.count,n)
                slot.future=not S.buildableNow[slot.bp]
                if slot.future then slot.border:SetSolidColor(n>0 and FUTURE_FRAME_IN or FUTURE_FRAME)
                else slot.border:SetSolidColor(n>0 and 'ff469eae' or 'ff273342') end
                slot.button:EnableHitTest()
            else slot.button:DisableHitTest(); CountBadge(slot.countBg,slot.count,0) end
        end
        for tier,c in pairs(S.tierButtons) do c.label:SetColor(tier==S.catalogueTier and 'ff5de2ff' or 'ffcbd6dc') end
        S.catalogueStatus:SetText(table.getn(list)==0 and T('catalogue_empty') or T('catalogue_page',{math.floor(S.gridOffset/S.gridSlots)+1,math.max(1,math.ceil(table.getn(list)/S.gridSlots))}))
    end
    -- The route editor is gone. The squad reads the factory's own Patrol as its
    -- route, so drawing one in the mod was a second, conflicting source of
    -- truth - and the buttons that edited it (move/patrol/delete/own-route) had
    -- no effect on what the squad actually did.
    S.pages.route_tab=S.Group(S.panel); Size(S.pages.route_tab,344,330)
    Place(S.pages.route_tab,S.panel,8,104); S.pages.route_tab.Depth:Set(depth+2)
    S.pages.route_tab:DisableHitTest()
    S.routeTitle=Text(S.pages.route_tab,T('route_from_factory'),4,0,12)
    S.pointList=List(S.pages.route_tab,4,40,320,200,'route_list')
    Text(S.pages.route_tab,T('route_readonly_hint'),4,250,11)
    page=S.pages.groups
    -- "Withdraw selected" and "Withdraw + Move" were removed on purpose: the
    -- mod no longer has a route of its own, it follows the factory's native
    -- Patrol, so asking the player to hand-place a move target made no sense -
    -- and it competed with the automatic dispatch. "Route snapshot" was a
    -- diagnostics dump into game.log, not something a player should act on.
    local function ToggleProduction()
        local unit,group=SelectedFactory()
        local s=S.snapshot
        if not unit or not group or group.id~=s.id then S.notice:SetText(T('select_group_factory')); return end
        local enabled=s.production and s.production.enabled
        local args={groupId=s.id,expectedRevision=s.revision}
        if not enabled then
            local u=s.entityId and ResolveEntity(s.entityId)
            if not u or u:IsDead() or u:GetArmy()~=GetFocusArmy() or not u.IsRepeatQueue then
                S.notice:SetText(T('production_repeat')); return
            end
            args.nativeRepeat=u:IsRepeatQueue()
            -- A previous aborted request can leave a lock the runtime must not
            -- release on its own. Offer the explicit override only after the
            -- refusal was actually reported, and require a second press.
            if S.armUnresolved==s.id then
                args.resolveLock=true; S.armUnresolved=false
            elseif S.refusedProduction==s.id then
                S.armUnresolved=s.id
                S.notice:SetText(T('production_resolve_confirm')); return
            end
        end
        Send(enabled and 'production_disable' or 'production_enable',nil,args)
        S.notice:SetText(T(enabled and 'production_stopping' or 'production_starting'))
    end
    -- The groups tab always keeps the panel at 360 (the per-tab panel width),
    -- so its page is 344 wide no matter how wide the screen is. Placement must
    -- follow the PAGE, not the frame-derived flag: using the flag put the list
    -- repeat at x=348 outside a 344-wide page, over the map (player screenshot).
    -- Four global/group run switches share the 344-wide groups page.  The
    -- influence switch is global; the other three retain their group address.
    -- v138: five run switches must fit the 344-wide groups page. 68 px each
    -- leaves no gap and no clipping: 4, 72, 140, 208, 276.
    local runSwitchW=68
    local productionButton=Button(S.pages.groups,'production_toggle',4,320,runSwitchW,ToggleProduction)
    local function ToggleRetry()
        local unit,group=SelectedFactory(); local s=S.snapshot
        if not unit or not group or group.id~=s.id then S.notice:SetText(T('select_group_factory')); return end
        local now=S.uiClock or 0
        if not s.retryIdleMoves and (S.confirmIdleRetryGroup~=s.id
            or S.confirmIdleRetryRevision~=s.revision or not S.confirmIdleRetryAt
            or now-S.confirmIdleRetryAt>10) then
            S.confirmIdleRetryGroup=s.id; S.confirmIdleRetryRevision=s.revision; S.confirmIdleRetryAt=now
            S.notice:SetText(T('idle_retry_confirm')); return
        end
        S.confirmIdleRetryGroup=false; S.confirmIdleRetryRevision=nil; S.confirmIdleRetryAt=nil
        Send('idle_retry_set',nil,{groupId=s.id,expectedRevision=s.revision,value=not s.retryIdleMoves})
    end
    local idleRetryButton=Button(S.pages.groups,'idle_retry_toggle',72,320,runSwitchW,ToggleRetry)
    S.runToggles[2]={kind='production',text='production',base='production_toggle',
        compactKey='run_production_short',button=productionButton,compact=true}
    S.runToggles[3]={kind='retry',text='idle_retry',base='idle_retry_toggle',
        compactKey='run_move_short',button=idleRetryButton,compact=true}
    ToggleCycle=function()
        local unit,group=SelectedFactory()
        local s=S.snapshot
        if not unit or not group or group.id~=s.id then S.notice:SetText(T('select_group_factory')); return end
        Send('cycle_list',nil,{groupId=s.id,expectedRevision=s.revision,value=not s.cycleList})
    end
    -- The run switches the player toggles while editing a composition. The
    -- power switch is NOT repeated here: the editor header already carries it
    -- ("Автособрать ВКЛ"), and a second copy of the same button on the same
    -- screen was pure noise.
    -- Wide window only: the narrow editor has no free row left and clipping a
    -- switch is worse than keeping it one tab away on the groups page.
    if S.editorWide then
        local editorToggleY=320
        local editorToggleKeys={'run_production','run_move','run_cycle'}
        local editorToggleHandlers={ToggleProduction,ToggleRetry,ToggleCycle}
        local editorToggleKinds={'production','retry','cycle'}
        for i=1,3 do
            local c=Button(S.pages.squads,editorToggleKeys[i],4+(i-1)*214,editorToggleY,208,
                editorToggleHandlers[i])
            local entry={kind=editorToggleKinds[i],text=editorToggleKeys[i],button=c}
            S.runToggles[4+(i-1)]=entry
        end
    end
    -- The list repeat used to be an unlabeled icon: the same function looked
    -- different from its text twin on the editor page and never said whether it
    -- was on. It is a labelled switch now, with the icon kept as a marker.
    -- No icon: the player called it useless, and it cost 21 of the 104 pixels
    -- the button has on this page.
    local cycleButton=Button(page,'cycle_list',140,320,runSwitchW,ToggleCycle)
    S.runToggles[7]={kind='cycle',text='run_cycle',base='run_cycle',
        compactKey='run_cycle_short',button=cycleButton,compact=true}
    local function ToggleInfluence()
        local s=S.snapshot
        local args={expectedInfluenceRevision=s.influenceRevision or 0}
        -- Keep the group address for reply routing and stale-group protection,
        -- but the runtime changes one mode for every group in this army.
        if s.id and s.state~='off' then args.groupId=s.id; args.expectedRevision=s.revision end
        Send('influence_cycle',nil,args)
    end
    local influenceButton=Button(page,'influence_toggle',208,320,runSwitchW,ToggleInfluence)
    S.runToggles[8]={kind='influence',text='influence_toggle',base='influence_toggle',
        compactKey='influence_short',button=influenceButton,compact=true}
    -- v138: "Control" -- whether the mod takes a tracked unit back from any
    -- situation. Green (lit) = on, red = off. One mode for the whole army, like
    -- the influence switch; the group address is only for the answer.
    local function ToggleControl()
        local s=S.snapshot
        local on=s.controlOn~=false
        local args={expectedControlRevision=s.controlRevision or 0,value=not on}
        if s.id and s.state~='off' then args.groupId=s.id; args.expectedRevision=s.revision end
        S.notice:SetText(T(on and 'control_stopping' or 'control_starting'))
        Send('control_set',nil,args)
    end
    local controlButton=Button(page,'control_toggle',276,320,runSwitchW,ToggleControl)
    S.runToggles[9]={kind='control',text='control_toggle',base='control_toggle',
        compactKey='control_short',button=controlButton,compact=true}
    S.savedList=List(S.pages.overview,S.managerWide and 348 or 4,S.managerWide and 82 or 222,S.managerWide and 302 or 320,S.managerWide and 188 or 48,'saved_squads')
    -- The summary used to be exactly THREE text lines, but the renderer builds
    -- more than three (progress, state, counters, production, pending/queueDiff
    -- and one line per missing type). Missing types are appended LAST, so the
    -- only line explaining a shortage was the one always cut off. A list
    -- scrolls instead of lying. Created last so the creation order of the other
    -- lists (which the layout tests index positionally) is unchanged.
    S.summary=List(S.pages.overview,4,0,320,54,'summary')
    S.savedList.OnClick=function(self,row)
        if not (S.snapshot.plans or {})[row+1] then return end
        if S.pendingSave or S.dirty then S.notice:SetText(T('dirty')); return end
        S.planIndex=row+1; S.planOffset=math.max(0,S.planIndex-(S.planCardCount or 1)); ShowTab('squads')
    end
    -- Messages live at the bottom of the panel, where the art still covers
    -- them (500 high, page ends at 454). They were only clipped when a page was
    -- made taller than 350, so the pages stay 350 and the block stays here.
    local feedback={}
    for i=1,3 do
        feedback[i]=Text(S.panel,'',12,458+(i-1)*14,11)
        S.Layout.SetWidth(feedback[i],334); feedback[i]:SetNewClipToWidth(true)
    end
    S.notice={SetText=function(self,text)
        local lines=import('/lua/maui/text.lua').WrapText(text,feedback[1].Width(),function(value) return feedback[1]:GetStringAdvance(value) end)
        for i=1,3 do feedback[i]:SetText(lines[i] or '') end
    end}
    -- Isolated template browser: reading preferences never issues a factory
    -- command. Confirmation modifies only the editor draft.
    -- v187: both lists take any number of marks ([x]). One press of the add
    -- button turns every marked FAF template into its own squad at the end of
    -- the draft; one confirmed press of the export button writes every marked
    -- squad to the FAF profile, named after its composition (owner, 2026-12-30).
    S.pages.templates=S.Group(S.panel); Size(S.pages.templates,344,350)
    Place(S.pages.templates,S.panel,8,104); S.pages.templates.Depth:Set(depth+2)
    S.pages.templates:DisableHitTest()
    Text(S.pages.templates,T('template_choose_native'),4,0,10)
    S.templateList=List(S.pages.templates,4,18,320,56,'import_template')
    S.templateHidden=Text(S.pages.templates,'',4,76,10); S.templateHidden:SetColor('ffb5bdc4')
    Text(S.pages.templates,T('template_choose_squad'),4,90,10)
    S.templatePreview=List(S.pages.templates,4,108,320,60,'export_squad_list')
    S.transferCaption=Text(S.pages.templates,T('template_choose_preview'),4,172,10)
    S.transferIcons={}; S.transferIconOffset=0
    for i=1,6 do
        local icon={}
        icon.base=S.Group(S.pages.templates); Size(icon.base,46,44); Place(icon.base,S.pages.templates,4+(i-1)*53,190); icon.base.Depth:Set(depth+4); icon.base:DisableHitTest()
        icon.image=S.Bitmap(icon.base); Size(icon.image,44,42); Place(icon.image,icon.base,0,0); icon.image.Depth:Set(depth+6); icon.image:DisableHitTest()
        icon.bg=S.Bitmap(icon.base); Size(icon.bg,24,15); Place(icon.bg,icon.base,20,27); icon.bg.Depth:Set(depth+7); icon.bg:DisableHitTest()
        icon.count=Text(icon.base,'',21,27,11); icon.count.Depth:Set(depth+8); icon.count:DisableHitTest()
        S.transferIcons[i]=icon
    end
    S.RenderTransferIcons=function()
        local items=S.transferItems or {}
        S.transferPage:SetText(table.getn(items)>0 and (tostring(S.transferIconOffset+1)..'-'..tostring(math.min(S.transferIconOffset+6,table.getn(items)))..' / '..tostring(table.getn(items))) or '')
        S.transferIconOffset=math.min(S.transferIconOffset,math.max(0,table.getn(items)-6))
        for i,icon in ipairs(S.transferIcons) do
            local item=items[S.transferIconOffset+i]
            if item then
                local path=S.IconPath(item.blueprint)
                if path~=icon.path then S.SetIcon(icon.image,path); icon.path=path end
                CountBadge(icon.bg,icon.count,item.count)
            else icon.image:SetSolidColor('00000000'); icon.path=nil; CountBadge(icon.bg,icon.count,0) end
        end
    end
    S.transferPage=Text(S.pages.templates,'',106,243,10)
    Button(S.pages.templates,'template_icons_prev',4,238,70,function() S.transferIconOffset=math.max(0,S.transferIconOffset-6); S.RenderTransferIcons() end)
    Button(S.pages.templates,'template_icons_next',254,238,70,function() S.transferIconOffset=math.min(math.max(0,table.getn(S.transferItems or {})-6),S.transferIconOffset+6); S.RenderTransferIcons() end)
    -- Marks: template index / draft index -> the order the mark was made in.
    -- Maps, not arrays: a mark goes away by nil, never by table.remove (E-47).
    -- The icon strip follows the newest mark of either list.
    S.templateMarks={}; S.exportMarks={}; S.markOrder=0; S.transferSource=nil
    S.MarkedIndices=function(marks)
        local out={}
        for index,_ in pairs(marks or {}) do table.insert(out,index) end
        table.sort(out)
        return out
    end
    S.NewestMark=function()
        local best,order=nil,0
        for index,at in pairs(S.templateMarks) do if at>order then best={kind='template',index=index}; order=at end end
        for index,at in pairs(S.exportMarks) do if at>order then best={kind='squad',index=index}; order=at end end
        return best
    end
    -- The unit's game name (Titan, Percival, Harbinger); nil for a unit without one.
    S.UnitGameName=function(bp)
        Name(bp)
        local definition=(S.nameIndex or {})[bp]
        local name=type(definition)=='table' and type(definition.General)=='table' and definition.General.UnitName
        if type(name)~='string' or name=='' then return nil end
        name=LOC(name)
        if type(name)~='string' or name=='' then return nil end
        return name
    end
    -- '8 Percival + 4 Titan': the count and the game name of every type. A
    -- unit without a game name contributes its count alone (owner,
    -- 2026-12-30); the list rows fall back to the catalogue name instead.
    S.CompositionLabel=function(items,limit,fallback)
        local parts={}
        for _,item in ipairs(items or {}) do
            local name=S.UnitGameName(item.blueprint)
            if not name and fallback then name=Name(item.blueprint) end
            table.insert(parts,tostring(item.count)..(name and (' '..name) or ''))
        end
        local label=table.concat(parts,' + ')
        if limit and string.len(label)>limit then label=string.sub(label,1,limit-3)..'...' end
        return label
    end
    -- One changed row is re-texted in place: a full rebuild (Rows) puts the
    -- ItemList back at its top, and marking the fortieth template would scroll
    -- away from the player on every click. ModifyItem is the engine's
    -- (0-based, like OnClick); the harness mock has none and takes the rebuild,
    -- after which the clicked row is brought back into view.
    S.UpdateRows=function(list,rows,focusRow)
        local previous=list.psgRows
        if previous and callable(list.ModifyItem) and table.getn(previous)==table.getn(rows) then
            local changed,at=0,0
            for i=1,table.getn(rows) do if rows[i]~=previous[i] then changed=changed+1; at=i end end
            if changed==0 then list.psgRows=rows; return end
            if changed==1 then
                local ok=pcall(function() list:ModifyItem(at-1,rows[at]) end)
                if ok then
                    list.psgRows=rows; list.psgSignature=table.concat(rows,'\n'); list.psgRowCount=table.getn(rows)
                    if list.psgPaintSlider then list.psgPaintSlider() end
                    return
                end
            end
        end
        Rows(list,rows); list.psgRows=rows
        if focusRow and callable(list.ShowItem) then pcall(function() list:ShowItem(focusRow) end) end
    end
    -- A mark on a template that left the list, or on a squad the draft no
    -- longer has, goes; the rest stay.
    S.PruneMarks=function()
        local kept={}
        for index,order in pairs(S.templateMarks) do if (S.templatePlans or {})[index] then kept[index]=order end end
        S.templateMarks=kept
        kept={}
        for index,order in pairs(S.exportMarks) do if S.draft[index] then kept[index]=order end end
        S.exportMarks=kept
    end
    S.ShowTransfer=function(source)
        -- The same source again (a sync while the page is open) keeps the
        -- icon page the player turned to; a new source starts at the first.
        local previous=S.transferSource
        local sameSource=previous and source and previous.kind==source.kind and previous.index==source.index
        S.transferSource=source
        S.transferItems={}
        if not sameSource then S.transferIconOffset=0 end
        local caption=T('template_choose_preview')
        if source and source.kind=='template' then
            local plan=(S.templatePlans or {})[source.index]; local t=(S.templates or {})[source.index]
            if plan then S.transferItems=plan.items; caption=T('template_preview_native',{type(t)=='table' and t.name or '?'}) end
        elseif source and source.kind=='squad' then
            local plan=S.draft[source.index]
            if plan then S.transferItems=plan.items or {}; caption=T('template_preview_squad',{source.index}) end
        end
        S.transferCaption:SetText(caption); S.RenderTransferIcons()
    end
    -- The strip follows the newest mark; it leaves a source whose mark is gone.
    S.SyncTransfer=function()
        local source=S.transferSource
        local valid=source and ((source.kind=='template' and S.templateMarks[source.index])
            or (source.kind=='squad' and S.exportMarks[source.index]))
        S.ShowTransfer(valid and source or S.NewestMark())
    end
    S.RenderTransferLists=function(focusList,focusRow)
        S.PruneMarks()
        local rows={}
        for _,i in ipairs(S.templateRows or {}) do
            local t=S.templates[i]
            local label=type(t)=='table' and type(t.name)=='string' and string.sub(t.name,1,40) or '?'
            local plan=(S.templatePlans or {})[i]
            local mark=plan and (S.templateMarks[i] and '[x] ' or '[ ] ') or '[!] '
            if plan then label=label..': '..S.CompositionLabel(plan.items,60,true) end
            table.insert(rows,mark..label)
        end
        local hidden=table.getn(S.templates or {})-table.getn(rows)
        if table.getn(rows)==0 then table.insert(rows,T(hidden>0 and 'template_none_fits' or 'template_empty')) end
        S.templateHidden:SetText(hidden>0 and T('template_hidden',{hidden}) or '')
        S.UpdateRows(S.templateList,rows,focusList=='template' and focusRow or nil)
        local squads={}
        for i,plan in ipairs(S.draft) do
            local count=0; for _,item in ipairs(plan.items or {}) do count=count+item.count end
            table.insert(squads,(S.exportMarks[i] and '[x] ' or '[ ] ')..T('template_squad_row',{i,count,S.CompositionLabel(plan.items,48,true)}))
        end
        if table.getn(squads)==0 then table.insert(squads,T('empty_plan')) end
        S.UpdateRows(S.templatePreview,squads,focusList=='squad' and focusRow or nil)
        local adding=table.getn(S.MarkedIndices(S.templateMarks))
        local exporting=table.getn(S.MarkedIndices(S.exportMarks))
        if S.templateConfirmButton and S.templateConfirmButton.label then S.templateConfirmButton.label:SetText(T('template_confirm_count',{adding})) end
        if S.exportButton and S.exportButton.label then S.exportButton.label:SetText(T('export_template_count',{exporting})) end
    end
    -- v131: like FAF's own panel (construction.lua:2831), hide the templates with a unit
    -- the main factory does not build. A broken template stays and names its own reason
    -- when clicked. The row number is not the template number.
    S.IndexTemplates=function()
        S.templateRows={}; S.templatePlans={}; Name('')
        for i=1,table.getn(S.templates) do
            local ok,plan,why=S.Diagnostics.Pcall(S.templateNormalizer.Normalize,S.templates[i],S.snapshot.catalogue or {},S.nameIndex or {})
            if ok and type(plan)=='table' then S.templatePlans[i]=plan end
            if plan or why~='template_not_buildable' then table.insert(S.templateRows,i) end
        end
    end
    S.ToggleTemplateMark=function(index,row)
        S.exportPending=nil
        local t=index and S.templates and S.templates[index]
        if not t then S.RenderTransferLists(); return end
        if S.templateMarks[index] then
            S.templateMarks[index]=nil
            S.SyncTransfer(); S.RenderTransferLists('template',row); return
        end
        Name('')
        local plan,why,arg=S.templateNormalizer.Normalize(t,S.snapshot.catalogue or {},S.nameIndex or {})
        if not plan then S.notice:SetText(T(why,arg and {arg} or nil)); S.RenderTransferLists('template',row); return end
        S.templatePlans[index]=plan
        S.markOrder=S.markOrder+1; S.templateMarks[index]=S.markOrder
        S.ShowTransfer({kind='template',index=index}); S.RenderTransferLists('template',row)
    end
    S.ToggleSquadMark=function(index,row)
        S.exportPending=nil
        local plan=index and S.draft[index]
        if not plan then S.RenderTransferLists(); return end
        if S.exportMarks[index] then S.exportMarks[index]=nil; S.SyncTransfer()
        else S.markOrder=S.markOrder+1; S.exportMarks[index]=S.markOrder; S.ShowTransfer({kind='squad',index=index}) end
        S.RenderTransferLists('squad',row)
    end
    S.MarkTemplates=function(on)
        S.exportPending=nil
        if on then
            for _,i in ipairs(S.templateRows or {}) do
                if not S.templateMarks[i] and (S.templatePlans or {})[i] then S.markOrder=S.markOrder+1; S.templateMarks[i]=S.markOrder end
            end
        else S.templateMarks={} end
        S.SyncTransfer(); S.RenderTransferLists()
    end
    S.MarkSquads=function(on)
        S.exportPending=nil
        if on then
            for i=1,table.getn(S.draft) do
                if not S.exportMarks[i] then S.markOrder=S.markOrder+1; S.exportMarks[i]=S.markOrder end
            end
        else S.exportMarks={} end
        S.SyncTransfer(); S.RenderTransferLists()
    end
    S.MarkButton=function(key,x,y,fn)
        local c=FlatRow(S.pages.templates,key,x,y,52,16,fn)
        c.Depth:Set(depth+5); c:SetSolidColor('ff1f4a5a'); c.psgName=key
        c.label=RowText(c,T(key),3,1,48,10); c.label.Depth:Set(depth+8)
        Help(c,key)
        return c
    end
    S.MarkButton('template_mark_all',214,0,function() S.MarkTemplates(true) end)
    S.MarkButton('template_mark_none',270,0,function() S.MarkTemplates(false) end)
    S.MarkButton('squad_mark_all',214,90,function() S.MarkSquads(true) end)
    S.MarkButton('squad_mark_none',270,90,function() S.MarkSquads(false) end)
    -- HQ can change the catalogue while this page is already open. Recompute
    -- the rows and drop the marks that no longer fit; keep the native template
    -- list, the draft and every still-valid mark. The buttons revalidate anyway.
    S.RefreshTemplates=function()
        if S.tab~='templates' or not S.templates or not S.templateNormalizer then return end
        local signature=table.concat(S.snapshot.catalogue or {},'|')
        if signature~=S.templateCatalogueSignature then
            S.templateCatalogueSignature=signature
            S.IndexTemplates()
            -- A pending export must be confirmed again against the new catalogue.
            S.exportPending=nil
        end
        S.PruneMarks(); S.SyncTransfer(); S.RenderTransferLists()
    end
    S.templateList.OnClick=function(_,row) S.ToggleTemplateMark((S.templateRows or {})[row+1],row) end
    S.templatePreview.OnClick=function(_,row) S.ToggleSquadMark(S.draft[row+1] and row+1 or nil,row) end
    S.OpenTemplates=function()
        if not S.snapshot.id or S.snapshot.state=='off' or S.draftGroup~=S.snapshot.id then S.notice:SetText(T('no_group')); return end
        if S.pendingSave or S.openingGroup then S.notice:SetText(T('save_waiting')); return end
        local ok,templates,normalizer=S.Diagnostics.Pcall(function()
            local native=import('/lua/ui/templates_factory.lua')
            local norm=import(metadata.location .. '/lua/template_import.lua').GetTemplateImport()
            return native.GetTemplates(),norm
        end)
        if not ok then S.notice:SetText(T('template_empty')); return end
        if templates==nil then templates={} end
        if type(templates)~='table' then S.notice:SetText(T('template_invalid')); return end
        if table.getn(templates)>256 then S.notice:SetText(T('template_too_large')); return end
        S.templates=templates; S.templateNormalizer=normalizer
        S.IndexTemplates()
        S.templateCatalogueSignature=table.concat(S.snapshot.catalogue or {}, '|')
        S.templateGroup=S.snapshot.id; S.templateRevision=S.snapshot.revision; S.templateEditVersion=S.editVersion or 0
        S.exportPending=nil; S.templateMarks={}; S.exportMarks={}; S.markOrder=0
        S.templateList.psgRows=nil; S.templatePreview.psgRows=nil
        S.ShowTransfer(nil); S.RenderTransferLists()
        ShowTab('templates')
    end
    Button(S.pages.templates,'template_back',4,272,100,function() ShowTab('squads') end)
    S.templateConfirmButton=Button(S.pages.templates,'template_confirm',112,272,212,function()
        local marked=S.MarkedIndices(S.templateMarks)
        if table.getn(marked)==0 then S.notice:SetText(T('template_select')); return end
        if S.pendingSave or S.snapshot.id~=S.templateGroup or S.draftGroup~=S.templateGroup
            or S.snapshot.revision~=S.templateRevision or (S.editVersion or 0)~=S.templateEditVersion then
            S.notice:SetText(T('template_context')); return
        end
        if table.getn(S.draft)+table.getn(marked)>S.maxPlans then S.notice:SetText(T('template_full')); return end
        Name('')
        local plans={}
        for _,i in ipairs(marked) do
            local current=S.templateNormalizer.Normalize(S.templates[i],S.snapshot.catalogue or {},S.nameIndex or {})
            if not current or not Equal(current,S.templatePlans[i]) then S.notice:SetText(T('template_context')); return end
            table.insert(plans,Copy(current))
        end
        for _,plan in ipairs(plans) do table.insert(S.draft,plan) end
        S.planIndex=table.getn(S.draft)
        S.planOffset=math.max(0,S.planIndex-(S.planCardCount or 1))
        S.templateMarks={}
        Changed(); ShowTab('squads'); S.notice:SetText(T('template_ready',{table.getn(plans)}))
    end)
    S.exportButton=Button(S.pages.templates,'export_template',4,306,320,function()
        S.PruneMarks()
        local marked=S.MarkedIndices(S.exportMarks)
        if table.getn(marked)==0 then S.notice:SetText(T('template_select_squad')); return end
        if S.pendingSave or S.openingGroup or S.snapshot.id~=S.draftGroup then S.notice:SetText(T('template_context')); return end
        Name('')
        local norm=S.templateNormalizer
        local batch={}
        for _,index in ipairs(marked) do
            local plan=S.draft[index]
            if type(plan.items)~='table' or table.getn(plan.items)==0 then S.notice:SetText(T('empty_plan')); return end
            local nativeData={}; local own={}
            for _,item in ipairs(plan.items) do table.insert(nativeData,{id=item.blueprint,count=item.count}); table.insert(own,item.blueprint) end
            -- v132: a squad with units of a level still to come is saved too. FAF hides such a
            -- template itself until the factory can build it, and so does the list above.
            local validated,why,arg=norm.Normalize({templateData=nativeData},own,S.nameIndex or {})
            if not validated then S.notice:SetText(T(why,arg and {arg} or nil)); return end
            table.insert(batch,{index=index,plan=Copy(plan),data=nativeData,name=S.CompositionLabel(validated.items,80)})
        end
        if not S.exportPending then
            S.exportPending={group=S.snapshot.id,revision=S.snapshot.revision,edit=S.editVersion or 0,batch=batch}
            S.notice:SetText(T('export_confirm',{table.getn(batch)})); return
        end
        local pending=S.exportPending; S.exportPending=nil
        local same=pending.group==S.snapshot.id and pending.revision==S.snapshot.revision
            and pending.edit==(S.editVersion or 0) and table.getn(pending.batch)==table.getn(batch)
        if same then
            for k,entry in ipairs(batch) do
                local was=pending.batch[k]
                if was.index~=entry.index or not Equal(was.plan,entry.plan) then same=false end
            end
        end
        if not same then S.notice:SetText(T('template_context')); return end
        -- Read the fresh profile immediately before writing.
        local okRead,existing=S.Diagnostics.Pcall(function() return import('/lua/ui/templates_factory.lua').GetTemplates() end)
        if not okRead or (existing~=nil and type(existing)~='table') then S.notice:SetText(T('export_unknown')); return end
        if table.getn(existing or {})+table.getn(batch)>256 then S.notice:SetText(T('export_limit')); return end
        -- The same composition may be written again (owner, 2026-12-30): no
        -- duplicate check. The template gets the composition for its name
        -- right after it is created; FAF itself takes the first unit's icon.
        local written=0
        for _,entry in ipairs(batch) do
            local current=entry
            local ok=S.Diagnostics.Pcall(function()
                local native=import('/lua/ui/templates_factory.lua')
                native.CreateBuildTemplate(current.data)
                if current.name~='' and callable(native.RenameTemplate) then
                    local all=native.GetTemplates()
                    local id=type(all)=='table' and table.getn(all) or 0
                    if id>0 then native.RenameTemplate(id,current.name) end
                end
            end)
            if not ok then break end
            written=written+1
        end
        if written==table.getn(batch) then S.notice:SetText(T('export_done',{written}))
        elseif written==0 then S.notice:SetText(T('export_unknown'))
        else S.notice:SetText(T('export_partial',{written,table.getn(batch)})) end
        if written>0 then S.OpenTemplates() end
    end)
    -- One renderer for every run switch. `text` is the localization stem:
    -- the groups page keeps its long labels, the editor uses short ones.
    local function RenderRunToggle(entry)
        local button=entry.button
        if not button then return end
        local unit,group=SelectedFactory()
        local s=S.snapshot
        local text=entry.text
        local on=false
        local label,color
        -- No group in the snapshot means "no value", not "off": showing ВЫКЛ
        -- there is what made the player report the repeat switch as off by
        -- default while the group had it on (28281252).
        local unknown=(s==nil) or (s.id==nil) or (s.state=='none')
        if entry.kind=='influence' then
            local mode=s.influenceMode
            local known=mode=='green' or mode=='yellow' or mode=='red'
            if not known then
                for _,g in ipairs(S.groups or {}) do
                    if g.influenceMode=='green' or g.influenceMode=='yellow' or g.influenceMode=='red' then
                        mode=g.influenceMode; known=true; break end
                end
            end
            unknown=not known
            mode=known and mode or 'green'
            on=mode~='green'
            label=T('influence_label_'..mode..(entry.compact and '_short' or ''))
            color=mode=='red' and 'ffff8a80' or mode=='yellow' and 'ffffc75b' or 'ff8df0aa'
        elseif entry.kind=='power' then
            local matched=group and group.id==s.id
            local state=matched and s.state or (group and group.status or 'off')
            on=(unit and matched and state~='paused' and state~='fault'
                and state~='completed' and state~='off' and state~='waiting') and true or false
            if text=='power' then
                label=not unit and T('select_factory') or (state=='fault' and T('power_fault') or state=='waiting' and T('power_waiting') or on and T('power_on') or T('power_off'))
                color=not unit and 'ffb5bdc4' or state=='fault' and 'ffffc75b' or on and 'ff8df0aa' or 'ffff8a80'
            else
                label=T(text .. (on and '_on' or '_off'))
                color=on and 'ff8df0aa' or 'ffd6e4ea'
            end
        elseif entry.kind=='control' then
            -- No snapshot value means "not known", not "off": the switch is on
            -- by default and must not show red while the panel has no group.
            local value=s.controlOn
            if type(value)~='boolean' then
                for _,g in ipairs(S.groups or {}) do
                    if type(g.controlOn)=='boolean' then value=g.controlOn; break end
                end
            end
            unknown=type(value)~='boolean'
            on=value~=false
            label=T('control_short')
            color=on and 'ff8df0aa' or 'ffff8a80'
        elseif entry.kind=='cycle' then
            on=s.cycleList~=false
            label=T(text .. (on and '_on' or '_off'))
            color=on and 'ff8df0aa' or 'ffd6e4ea'
        elseif entry.kind=='production' then
            on=(s.production and s.production.enabled)==true
            label=T(text .. (on and '_on' or '_off'))
            color=on and 'ff8df0aa' or 'ffd6e4ea'
        else
            on=s.retryIdleMoves==true
            label=T(text .. (on and '_on' or '_off'))
            color=on and 'ffffc75b' or 'ffd6e4ea'
        end
        if unknown and not (entry.kind=='power' and text=='power') then
            -- No value: show the switch name only. Using the raw stem here put
            -- 'production'/'idle_retry' on screen as literal text.
            on=false; label=T(entry.base or text); color='ffb5bdc4'
        elseif entry.compact and entry.kind~='influence' then
            label=T(entry.compactKey or entry.base or text)
        end
        if button.label then button.label:SetText(label); button.label:SetColor(color) end
        SetLit(button,on)
    end
    -- v143: the Trajectory tab. Points, modes and filters already live in the sim
    -- model (lua/trajectory.lua); the page only sends actions through the same
    -- `Send` path as every other button and reads the snapshot back. Point
    -- placement on the map is a separate step: it needs the native cursor work in
    -- docs/research/TRAJECTORY-NATIVE-UI-RECON.md, so the page says so out loud
    -- instead of pretending the feature is finished.
    local function TrajectoryList()
        return (S.snapshot and S.snapshot.trajectories) or {}
    end
    local function TrajectorySelected()
        local list=TrajectoryList()
        local index=math.floor(S.trajectoryIndex or 1)
        if index<1 then index=1 end
        if index>table.getn(list) then index=table.getn(list) end
        if index<1 then return nil end
        S.trajectoryIndex=index
        return list[index]
    end
    -- v185: the rows of the «Назначены» list -- every group of the army, the
    -- ones assigned to this trajectory first (in the trajectory's order, even a
    -- group the army no longer lists), then the free ones in panel order.  Each
    -- row: {id=, assigned=, group=} with `group` nil for a vanished group.
    S.TrajectoryGroupRows=function(t)
        local rows,seen={},{}
        for _,groupId in ipairs(t and t.groups or {}) do
            local id=tonumber(groupId)
            if id~=nil and not seen[id] then
                seen[id]=true
                local found=nil
                for _,g in ipairs(S.groups or {}) do
                    if tonumber(g.id)==id then found=g; break end
                end
                rows[table.getn(rows)+1]={id=id,assigned=true,group=found}
            end
        end
        for _,g in ipairs(S.groups or {}) do
            local id=tonumber(g.id)
            if id~=nil and not seen[id] then
                seen[id]=true
                rows[table.getn(rows)+1]={id=id,assigned=false,group=g}
            end
        end
        return rows
    end
    -- v184: the row of the list that the factory column follows and (v185) the
    -- group the assign button acts on: the player's click on a row of this
    -- trajectory, else the open group, else the first row. Returns the group id
    -- and the 1-based row.
    S.TrajectoryGroupChoice=function(t)
        local rows=S.TrajectoryGroupRows(t)
        local count=table.getn(rows)
        if count==0 then return nil,nil end
        local pick=S.trajectoryGroupPick
        if pick and t and pick.trajectory==t.id then
            for i=1,count do if rows[i].id==tonumber(pick.groupId) then return rows[i].id,i end end
        end
        local open=tonumber((S.snapshot or {}).id)
        if open~=nil then
            for i=1,count do if rows[i].id==open then return rows[i].id,i end end
        end
        return rows[1].id,1
    end
    -- Which group the factory column shows: on «Траектория» → «Группы» the chosen
    -- row of the assigned groups; everywhere else the group open in the panel --
    -- the one named in the title.
    S.StripGroup=function()
        local wanted=(S.snapshot or {}).id
        if S.tab=='trajectory' and S.trajectorySub=='groups' then
            local chosen=S.TrajectoryGroupChoice(TrajectorySelected())
            if chosen~=nil then wanted=chosen end
        end
        if wanted==nil then return nil end
        for _,g in ipairs(S.groups or {}) do
            if tonumber(g.id)==tonumber(wanted) then return g end
        end
        return nil
    end
    S.RenderFactoryStrip=function()
        local strip=S.factoryStrip
        if not strip then return end
        local g=S.StripGroup()
        local groupId=g and g.id or nil
        if S.stripGroupId~=groupId then S.stripGroupId=groupId; S.stripOffset=0 end
        local factories=g and g.factories or {}
        S.stripFactories=factories
        local total=table.getn(factories)
        S.stripOffset=math.max(0,math.min(math.max(0,total-STRIP.CELLS),S.stripOffset or 0))
        S.stripHeader.number:SetText(g and S.GroupName(g.id) or '–')
        S.stripHeader.badge:SetText(g and S.GroupBadge(g.id) or '')
        for i,cell in ipairs(S.stripCells) do
            local f=factories[S.stripOffset+i]
            cell.factory=f
            cell.button:ApplyFunction(function(c) c.psgHidden=not f end)
            if f then
                local path=S.IconPath(f.blueprintId)
                if path~=cell.path then S.SetIcon(cell.image,path); cell.path=path end
                cell.button:SetSolidColor(f.connected==false and FUTURE_FRAME or f.role=='root' and STRIP.FRAME_ROOT or STRIP.FRAME_HELPER)
                cell.button:EnableHitTest()
            else cell.button:DisableHitTest() end
        end
        local more=total>STRIP.CELLS
        S.stripPage:SetText(more and T('row_range',{S.stripOffset+1,math.min(S.stripOffset+STRIP.CELLS,total),total}) or '')
        S.stripPage.psgHidden=not more
        TreeVisible(strip,not S.panel:IsHidden())
    end
    -- v186: the trajectory the column to the right shows -- the one selected in
    -- the list of the «Траектория» tab, on every tab (owner, 2026-12-30).
    S.ColumnTrajectory=function() return TrajectorySelected() end
    -- Its groups in the trajectory's own order, only the ones the army still
    -- lists: a vanished group has no main factory to show.
    S.ColumnGroups=function(t)
        local out={}
        for _,groupId in ipairs(t and t.groups or {}) do
            for _,g in ipairs(S.groups or {}) do
                if tonumber(g.id)==tonumber(groupId) then out[table.getn(out)+1]=g; break end
            end
        end
        return out
    end
    S.RenderTrajectoryColumn=function()
        local column=S.trajectoryColumn
        if not column then return end
        local t=S.ColumnTrajectory()
        local id=t and t.id or nil
        if S.columnTrajectoryId~=id then S.columnTrajectoryId=id; S.columnOffset=0 end
        local groups=S.ColumnGroups(t)
        S.columnGroups=groups
        local total=table.getn(groups)
        S.columnOffset=math.max(0,math.min(math.max(0,total-STRIP.CELLS),S.columnOffset or 0))
        S.columnHeader.code:SetText(t and S.TrajectoryCode(t.id) or '–')
        S.columnHeader.name:SetText(t and S.TrajectoryName(t.id) or '')
        for i,cell in ipairs(S.columnCells) do
            local g=groups[S.columnOffset+i]
            cell.group=g
            cell.button:ApplyFunction(function(c) c.psgHidden=not g end)
            if g then
                local path=S.IconPath(g.rootBlueprintId)
                if path~=cell.path then S.SetIcon(cell.image,path); cell.path=path end
                cell.button:SetSolidColor(g.rootLost and FUTURE_FRAME or STRIP.FRAME_ROOT)
                cell.button:EnableHitTest()
            else cell.button:DisableHitTest() end
        end
        local more=total>STRIP.CELLS
        S.columnPage:SetText(more and T('row_range',{S.columnOffset+1,math.min(S.columnOffset+STRIP.CELLS,total),total}) or '')
        S.columnPage.psgHidden=not more
        TreeVisible(column,not S.panel:IsHidden())
    end
    local function SendTrajectory(action,extra,point)
        local s=S.snapshot or {}
        extra=extra or {}
        local structural=action=='trajectory_create' or action=='trajectory_delete'
            or action=='trajectory_point_add' or action=='trajectory_point_move'
            or action=='trajectory_point_remove' or action=='trajectory_assign'
        if structural and S.trajectoryPending then
            S.notice:SetText(T('command_waiting')); return false
        end
        -- Any other structural change supersedes a pending "select the created one".
        if structural then S.trajectorySelectNew=nil end
        if extra.expectedTrajectoryRevision==nil then
            extra.expectedTrajectoryRevision=s.trajectoryRevision or 0
        end
        local ackBefore=S.ackId or 0
        Send(action,point,extra)
        if structural and (S.ackId or 0)~=ackBefore then
            S.trajectoryPending={ackId=S.ackId,action=action,id=extra.id,
                revision=extra.expectedRevision,globalRevision=s.trajectoryRevision or 0,
                count=table.getn(s.trajectories or {})}
            return true
        end
        return not structural
    end
    -- Shift placement is a queue, not a burst of commands with the same stale
    -- revision.  Only one structural add is in flight; the next click waits for
    -- the corresponding snapshot/ack and then receives the fresh revisions.
    -- The queue belongs to the armed UI mode and is cancelled with that mode.
    S.trajectoryPointQueue={}
    S.trajectoryPointFinishing=false
    -- Escape is handled by FAF's escape-handler stack when it is available.
    -- The handler is installed only while our point picker is armed and is
    -- removed by EndTrajectoryPointMode, including the no-native-command-mode
    -- fallback.  Keeping this on S avoids another Create upvalue.
    S.trajectoryEscapeHandler=nil
    S.trajectoryEscapeModule=nil
    S.trajectoryEscapePushed=false
    S.ClearTrajectoryEscapeHandler=function()
        local module=S.trajectoryEscapeModule
        if S.trajectoryEscapePushed and module and callable(module.PopEscapeHandler) then
            S.Diagnostics.Pcall(module.PopEscapeHandler,S.trajectoryEscapeHandler)
        end
        S.trajectoryEscapePushed=false
        S.trajectoryEscapeHandler=nil
        S.trajectoryEscapeModule=nil
    end
    S.InstallTrajectoryEscapeHandler=function()
        if S.trajectoryEscapePushed then return end
        local ok,module=S.Diagnostics.Pcall(import,'/lua/ui/dialogs/eschandler.lua')
        if not ok or type(module)~='table' or not callable(module.PushEscapeHandler) then
            LOG('[PSG_PLAYTEST_UI] trajectory_escape=worldview_fallback')
            return
        end
        local handler=function()
            if S.armed=='trajectory_point_add' or S.trajectoryPointMode then
                S.armed=false; S.armedExtra=nil; S.swallowed=true
                if S.LeaveTrajectoryPointMode then S.LeaveTrajectoryPointMode() end
                S.CancelPointModeNotice()
                if S.EndTrajectoryPointMode then S.EndTrajectoryPointMode() end
            else
                S.ClearTrajectoryEscapeHandler()
            end
        end
        S.trajectoryEscapeHandler=handler; S.trajectoryEscapeModule=module
        local pushed,err=S.Diagnostics.Pcall(module.PushEscapeHandler,handler)
        if not pushed then
            S.trajectoryEscapeHandler=nil; S.trajectoryEscapeModule=nil
            WARN('[PSG_PLAYTEST_UI] trajectory_escape_push_failed: '..tostring(err))
            return
        end
        S.trajectoryEscapePushed=true
    end
    S.CancelTrajectoryPointQueue=function()
        S.trajectoryPointQueue={}; S.trajectoryPointFinishing=false
    end
    -- v176 (owner, 2026-12-29, game_28340317: "20 patrol clicks, 3 points"):
    -- the points already clicked are the player's, whatever the picker does
    -- next.  Leaving the mode (Esc, right click, another tab, another icon)
    -- ends the cursor only; the queue keeps going out one per response.
    S.LeaveTrajectoryPointMode=function()
        S.trajectoryPointFinishing=false
        local queue=S.trajectoryPointQueue or {}
        for _,item in ipairs(queue) do item.finish=false end
        return table.getn(queue)
    end
    -- The cancel notice: "cancelled" when nothing waits, otherwise how many
    -- clicked points are still on their way.
    S.CancelPointModeNotice=function()
        local waiting=table.getn(S.trajectoryPointQueue or {})
        if waiting>0 then S.notice:SetText(T('trajectory_points_queued',{waiting}))
        else S.notice:SetText(T('cancel')) end
    end
    S.FlushTrajectoryPointQueue=function()
        local queue=S.trajectoryPointQueue
        if not S.panel or S.trajectoryPending or not queue or table.getn(queue)==0 then return end
        local item=table.remove(queue,1)
        if item.finish then
            S.trajectoryPointFinishing=false
            S.armed=false; S.armedExtra=nil
            if S.EndTrajectoryPointMode then S.EndTrajectoryPointMode() end
        end
        -- Revisions are read at send time, not when the mouse click was queued.
        local current=nil
        for _,t in ipairs((S.snapshot or {}).trajectories or {}) do
            if t.id==item.extra.id then current=t; break end
        end
        if current then item.extra.expectedRevision=current.revision end
        item.extra.expectedTrajectoryRevision=nil
        local sent=SendTrajectory(item.action,item.extra,item.point)
        if not sent then
            table.insert(queue,1,item)
            if item.finish then S.trajectoryPointFinishing=true end
        end
    end
    S.EnqueueTrajectoryPoint=function(action,extra,point,finish)
        -- v176: every click is kept.  v175 refused a click while a plain
        -- (finishing) click was still waiting for its response, and the owner
        -- lost 17 of 20 patrol points (game_28340317).  The cursor stays until
        -- the LAST plain click has gone out; a Shift click after a plain one
        -- simply keeps the mode open.
        local queue=S.trajectoryPointQueue
        for _,item in ipairs(queue) do item.finish=false end
        table.insert(queue,{action=action,extra=Copy(extra or {}),
            point=Copy(point),finish=finish==true})
        S.trajectoryPointFinishing=finish==true
        local waiting=table.getn(queue)
        S.FlushTrajectoryPointQueue()
        if table.getn(queue)>0 then
            S.notice:SetText(T('trajectory_points_queued',{table.getn(queue)}))
        end
        if S.LogPointQueue then S.LogPointQueue(waiting,table.getn(queue)) end
    end
    -- v180: a released drag joins the same queue (one in flight, revisions read
    -- at send time).  It never touches the `finish` flags of the clicks ahead of
    -- it: the cursor of the point mode is theirs.
    S.QueueTrajectoryMove=function(extra,point)
        local queue=S.trajectoryPointQueue
        if type(queue)~='table' then queue={}; S.trajectoryPointQueue=queue end
        table.insert(queue,{action='trajectory_point_move',extra=Copy(extra or {}),
            point=Copy(point),finish=false})
        local waiting=table.getn(queue)
        S.FlushTrajectoryPointQueue()
        if table.getn(queue)>0 then
            S.notice:SetText(T('trajectory_points_queued',{table.getn(queue)}))
        end
        if S.LogPointQueue then S.LogPointQueue(waiting,table.getn(queue)) end
    end
    S.LogPointQueue=function(before,after)
        -- One line per click while anything waits: the log shows that a fast
        -- series was kept, not dropped (`observe_skip`-style noise is avoided
        -- when the queue is empty).
        if before>1 or after>0 then
            LOG('[PSG_PLAYTEST_UI] trajectory_point_queued waiting='..tostring(after)
                ..' pending='..tostring(S.trajectoryPending and 1 or 0))
        end
    end
    -- v153: the zone, the take and the wave are army-level as well, and they carry
    -- the same kind of revision, so a press on a stale picture is refused instead
    -- of applied to a zone the player has already moved.
    local function SendExperimental(action,extra)
        local s=S.snapshot or {}
        extra=extra or {}
        local structural=action=='experimental_zone_draw' or action=='experimental_zone_place'
            or action=='experimental_zone_clear' or action=='experimental_zone_shape'
            or action=='experimental_zone_radius'
        if structural and S.experimentalPending then
            S.notice:SetText(T('command_waiting')); return
        end
        if extra.expectedExperimentalRevision==nil then
            local zone=s.experimentalZone or {}
            extra.expectedExperimentalRevision=tonumber(zone.revision) or 0
        end
        local ackBefore=S.ackId or 0
        Send(action,nil,extra)
        if structural and (S.ackId or 0)~=ackBefore then
            S.experimentalPending={ackId=S.ackId,action=action,
                revision=extra.expectedExperimentalRevision}
        end
    end
    -- v144: placing a point on the map. The click itself is taken by the mod's
    -- own WorldView handler (the path that already existed), and the native
    -- command mode is used only for its CURSOR -- 'ping' with the selected
    -- RULEUCC_* cursor is the mode FAF itself uses to read a click without issuing an order
    -- (lua/ui/game/commandmode.lua:99, 197-220 at FAF 7302cf33).
    --
    -- Why not let the mode's end-behaviour add the point: FAF ends the mode with
    -- isCancel=false not only on a click but also when the selection changes
    -- (same file, 197-207). Adding a point because the player selected another
    -- unit would be a bug that looks like magic, so the point is added by our
    -- own click handler and the mode is closed right after it.
    local function CommandModeModule()
        if S.commandModeTried then return S.commandModeModule end
        S.commandModeTried=true
        -- CommandMode is FAF's Lua, not the engine: a client without it must keep
        -- working, with the mod's own click handler and no native cursor.
        local ok,module=S.Diagnostics.Pcall(import,'/lua/ui/game/commandmode.lua')
        if ok and type(module)=='table' and callable(module.StartCommandMode) then
            S.commandModeModule=module
        else
            LOG('[PSG_PLAYTEST_UI] trajectory_point_cursor=own_click (commandmode unavailable)')
        end
        return S.commandModeModule
    end
    S.EndTrajectoryPointMode=function()
        local wasMode=S.trajectoryPointMode
        S.trajectoryPointMode=false
        if S.ClearTrajectoryEscapeHandler then S.ClearTrajectoryEscapeHandler() end
        if not wasMode then return end
        local module=CommandModeModule()
        if module and callable(module.EndCommandMode) then
            S.Diagnostics.Pcall(module.EndCommandMode,true)
        end
    end
    local function ArmTrajectoryPoint(t,waypoint)
        -- v176: arming is a UI mode, not a command.  v175 refused the icon
        -- while an add was in flight and threw the queue away on every
        -- re-arm (game_28340317): the clicks that followed became plain
        -- ground clicks.  The queued points stay and keep going out.
        if S.LeaveTrajectoryPointMode then S.LeaveTrajectoryPointMode() end
        if S.ClearTrajectoryEscapeHandler then S.ClearTrajectoryEscapeHandler() end
        S.armed='trajectory_point_add'
        S.armedExtra={id=t.id,expectedRevision=t.revision}
        if waypoint then
            S.armedExtra.waypoint=waypoint
            S.armedExtra.pin=waypoint=='attack'
            if waypoint=='attack' then S.armedExtra.targetKind='attack' end
        end
        -- The generic legacy Point keeps its patrol cursor for old mocks.  The
        -- owner-facing waypoint buttons use the same cursor as their native
        -- command; Attack is intentionally ground Attack, never Assist/Guard.
        local cursor=waypoint=='move' and 'RULEUCC_Move'
            or waypoint=='attack' and 'RULEUCC_Attack' or 'RULEUCC_Patrol'
        local module=CommandModeModule()
        if module and callable(module.StartCommandMode) then
            S.trajectoryPointMode=true
            -- 'ping' never issues a command and is not cancelled by right click.
            -- Both fields are supplied: FAF reads cursor first, while older
            -- clients and mocks commonly inspect name.
            local ok,err=S.Diagnostics.Pcall(module.StartCommandMode,'ping',
                {name=cursor,cursor=cursor,psgTrajectoryPoint=true,trajectoryId=t.id})
            if not ok then
                S.trajectoryPointMode=false
                WARN('[PSG_PLAYTEST_UI] trajectory_point_mode_failed: '..tostring(err))
            end
        end
        if S.InstallTrajectoryEscapeHandler then S.InstallTrajectoryEscapeHandler() end
        if waypoint then
            S.notice:SetText(T('trajectory_waypoint_armed',{T('trajectory_waypoint_'..waypoint),
                table.getn(t.points or {})+1}))
        else
            S.notice:SetText(T('trajectory_point_armed',{table.getn(t.points or {})+1}))
        end
    end
    do
        local page=S.pages.trajectory
        S.trajectoryIndex=1; S.trajectoryOffset=0; S.trajectorySub='points'
        S.trajectoryOnButton=Button(page,'trajectory_toggle',4,0,104,function()
            SendTrajectory('trajectory_toggle',{value=not ((S.snapshot or {}).trajectoryOn==true)})
        end)
        Button(page,'trajectory_add',112,0,104,function()
            -- v175 (game_28338422): four creates answered trajectory_ok, yet the
            -- owner saw "the second trajectory was not created" -- the page kept
            -- the old selection.  The new trajectory is the one the player
            -- wants to work on: it is selected as soon as the snapshot lists it.
            if SendTrajectory('trajectory_create',{}) then S.trajectorySelectNew=table.getn(TrajectoryList()) end
        end)
        Button(page,'trajectory_delete',220,0,124,function()
            if S.trajectoryPending then S.notice:SetText(T('command_waiting')); return end
            local t=TrajectorySelected()
            if not t then S.notice:SetText(T('trajectory_none')); return end
            local now=S.uiClock or 0
            local armed=S.confirmTrajectoryDelete
            if not armed or armed.id~=t.id or now-armed.at>4 then
                S.confirmTrajectoryDelete={id=t.id,at=now}
                S.notice:SetText(T('trajectory_delete_sure'))
                return
            end
            S.confirmTrajectoryDelete=false
            SendTrajectory('trajectory_delete',{id=t.id})
        end)
        -- Four selectable rows are a vertical list, not a pair of side arrows.
        -- The mouse wheel moves this offset; there is no horizontal pagination.
        S.trajectoryRows={}
        for index=1,4 do
            local row={}
            -- E-43: the game's Lua keeps one `index` for the whole loop, so a
            -- click handler that reads it sees 4 on every row (game_28338422:
            -- the second trajectory could not be selected).  The handler reads
            -- a local copy that belongs to this iteration alone.
            local rowIndex=index
            row.button=FlatRow(page,'trajectory_row_'..rowIndex,4,32+(rowIndex-1)*28,336,27,function()
                local at=(S.trajectoryOffset or 0)+rowIndex
                if at<=table.getn(TrajectoryList()) then
                    S.trajectoryIndex=at; S.confirmTrajectoryDelete=false; S.Render()
                end
            end)
            row.button.psgName='trajectory_row_'..rowIndex
            Help(row.button,'trajectory_row_help',function()
                local at=(S.trajectoryOffset or 0)+rowIndex
                local t=(TrajectoryList())[at]
                return t and T('trajectory_list_title',{S.TrajectoryName(t.id)}) or T('trajectory_row_help')
            end)
            row.button.psgWheel=function(rotation)
                local count=table.getn(TrajectoryList())
                local maximum=math.max(0,count-4)
                S.trajectoryOffset=math.max(0,math.min(maximum,(S.trajectoryOffset or 0)+(rotation<0 and 1 or -1)))
                S.Render()
            end
            row.title=RowText(row.button,'',5,2,326,10)
            row.detail=RowText(row.button,'',5,15,326,9)
            S.trajectoryRows[index]=row
        end
        S.trajectoryModeButton=Button(page,'trajectory_mode',4,202,160,function()
            local t=TrajectorySelected()
            if not t then S.notice:SetText(T('trajectory_none')); return end
            SendTrajectory('trajectory_mode',{id=t.id,expectedRevision=t.revision,
                mode=t.mode=='alternate' and 'precise' or 'alternate'})
        end)
        S.trajectoryLinkButton=Button(page,'trajectory_link',168,202,176,function()
            local t=TrajectorySelected()
            if not t then S.notice:SetText(T('trajectory_none')); return end
            if t.link then
                SendTrajectory('trajectory_link',{id=t.id,expectedRevision=t.revision})
                return
            end
            local other=nil
            for _,candidate in ipairs((TrajectoryList())) do  -- E-45: one value into ipairs
                if candidate.id~=t.id and not candidate.link and candidate.mode=='alternate' then
                    other=candidate; break
                end
            end
            if not other then S.notice:SetText(T('trajectory_link_none')); return end
            SendTrajectory('trajectory_link',{id=t.id,otherId=other.id,expectedRevision=t.revision})
        end)
        -- Filter tiles are deliberately flat grey tiles, not command buttons.
        -- The caption is above a coloured icon; the tile itself carries Вкл/Выкл.
        S.trajectoryFilterButtons={}
        local filterDefinitions={{key='trajectory_air',kind='air',colour='ff80d8ff',glyph='A'},
            {key='trajectory_sea',kind='sea',colour='ff65b5ff',glyph='~'},
            {key='trajectory_land',kind='land',colour='ff70c060',glyph='#'}}
        for index,filter in ipairs(filterDefinitions) do
            local kind=filter.kind
            local x=4+(index-1)*114
            local caption=Text(page,T('trajectory_filter_'..kind),x,150,10)
            caption.psgName=filter.key..'_caption'; caption:SetNewClipToWidth(true)
            Size(caption,108,12); S.Layout.SetWidth(caption,108); caption:DisableHitTest()
            Help(caption,filter.key,T('trajectory_filter_'..kind))
            -- The key is the existing air/sea/land hover entry, not the caption
            -- stem (which has no tip_... localization key).
            local tile=FlatRow(page,filter.key,x,164,108,30,function()
                local t=TrajectorySelected()
                if not t then S.notice:SetText(T('trajectory_none')); return end
                SendTrajectory('trajectory_filter',{id=t.id,kind=kind,
                    value=not (t.filter and t.filter[kind]==true),expectedRevision=t.revision})
            end)
            tile.psgName=filter.key; tile.colour=filter.color or filter.colour
            tile.icon=S.Bitmap(tile); Size(tile.icon,18,18); Place(tile.icon,tile,4,6)
            tile.icon.Depth:Set(depth+5); tile.icon:DisableHitTest()
            tile.glyph=Text(tile,filter.glyph,8,5,10)
            tile.glyph:DisableHitTest(); tile.glyph.Depth:Set(depth+6)
            tile.state=RowText(tile,'',28,9,76,10)
            tile.label=tile.state
            Help(tile,filter.key,T('trajectory_filter_'..kind))
            S.trajectoryFilterButtons[kind]=tile
        end
        S.PaintFilter=function(kind,enabled)
            local tile=S.trajectoryFilterButtons and S.trajectoryFilterButtons[kind]
            if not tile then return end
            local on=enabled==true
            tile.icon:SetSolidColor(on and tile.colour or 'ff555555')
            if tile.glyph then tile.glyph:SetColor(on and tile.colour or 'ffb5bdc4') end
            tile.state:SetText(T(on and 'filter_on' or 'filter_off'))
            tile.state:SetColor(on and tile.colour or 'ffb5bdc4')
            -- The tile stays grey in both states; the coloured glyph and the
            -- explicit On/Off text carry the state without relying on colour.
            tile:SetSolidColor(on and 'ff26383d' or 'ff303030'); tile.psgFilterOn=on
        end
        S.trajectoryPointButton=Button(page,'trajectory_point',4,238,104,function()
            local t=TrajectorySelected()
            if not t then S.notice:SetText(T('trajectory_none')); return end
            ArmTrajectoryPoint(t)
        end)
        -- Compatibility only: the owner-facing controls are the three waypoint
        -- icons below.  Keep the old callback for the preserved v144 mocks.
        S.trajectoryPointButton:ApplyFunction(function(c) c.psgHidden=true; c:Hide() end)
        S.trajectoryCommandButtons={}
        local waypointButtons={
            {key='trajectory_move',waypoint='move',texture='/textures/ui/common/game/orders/move_btn_up.dds'},
            {key='trajectory_attack',waypoint='attack',texture='/textures/ui/common/game/orders/attack_btn_up.dds'},
            {key='trajectory_patrol',waypoint='patrol',texture='/textures/ui/common/game/orders/patrol_btn_up.dds'}}
        for index,definition in ipairs(waypointButtons) do
            -- E-43: after a `for ... in` loop the game's Lua reads the loop
            -- variable as nil, and `nil.waypoint` is nil there, not an error
            -- (FAF AGENTS.md).  v174 therefore armed every icon as a typeless
            -- point: patrol cursor, every point labelled Move (game_28338422).
            -- The handler only reads copies made in its own iteration.
            local slot,waypoint,key,texture=index,definition.waypoint,definition.key,definition.texture
            local button=Button(page,key,4+(slot-1)*40,238,38,function()
                local t=TrajectorySelected()
                if not t then S.notice:SetText(T('trajectory_none')); return end
                ArmTrajectoryPoint(t,waypoint)
            end)
            button.psgWaypoint=waypoint
            button.label:SetText(''); button.label.psgHidden=true; button.label:Hide()
            button.icon=S.Bitmap(button); Size(button.icon,24,24); Place(button.icon,button,7,2)
            button.icon:SetTexture(texture); button.icon.Depth:Set(depth+6)
            button.icon:DisableHitTest()
            Help(button,key,T('trajectory_waypoint_'..waypoint))
            S.trajectoryCommandButtons[waypoint]=button
        end
        S.trajectoryPointRemoveButton=Button(page,'trajectory_point_remove',126,238,92,function()
            if S.trajectoryPending then S.notice:SetText(T('command_waiting')); return end
            local t=TrajectorySelected()
            if not t then S.notice:SetText(T('trajectory_none')); return end
            local count=table.getn(t.points or {})
            if count==0 then S.notice:SetText(T('trajectory_no_points')); return end
            local now=S.uiClock or 0
            local armed=S.confirmTrajectoryPointRemove
            if not armed or armed.id~=t.id or now-armed.at>4 then
                S.confirmTrajectoryPointRemove={id=t.id,at=now}
                S.notice:SetText(T('trajectory_point_remove_sure'))
                return
            end
            S.confirmTrajectoryPointRemove=false
            SendTrajectory('trajectory_point_remove',{id=t.id,index=count,expectedRevision=t.revision})
        end)
        -- v185: «Назначены» is wider than «Группы» was; the pair keeps its right
        -- edge at 340 and «Точки» gives up the six pixels it never used.
        local subPoints=Button(page,'trajectory_sub_points',222,238,46,function() S.trajectorySub='points'; S.Render() end)
        subPoints.label:SetText(T('trajectory_sub_points_short'))
        local subGroups=Button(page,'trajectory_sub_groups',272,238,68,function() S.trajectorySub='groups'; S.Render() end)
        subGroups.label:SetText(T('trajectory_sub_groups_short'))
        S.trajectoryHint=Text(page,'',4,270,9)
        S.Layout.SetWidth(S.trajectoryHint,336); S.trajectoryHint:SetNewClipToWidth(true)
        S.trajectoryPointList=List(page,4,286,336,58,'trajectory_point_list')
        S.trajectoryGroupList=List(page,4,286,212,58,'trajectory_group_list')
        -- v184: a click on a row chooses the group whose factories the column on
        -- the left shows. The engine calls OnClick(row) with a 0-based row and
        -- its default body is SetSelection, kept here so the row stays lit.
        S.trajectoryGroupList.OnClick=function(self,row)
            local t=TrajectorySelected()
            -- v185: the list holds every group of the army, assigned rows first.
            local entry=(S.TrajectoryGroupRows(t))[(tonumber(row) or 0)+1]
            if callable(self.SetSelection) then S.Diagnostics.Pcall(self.SetSelection,self,row) end
            if t==nil or entry==nil then return end
            S.trajectoryGroupPick={trajectory=t.id,groupId=entry.id}
            S.Render()
        end
        -- v185: the button acts on the chosen row of the list (the group the
        -- column on the left shows), not on the group open in the panel: a
        -- group is assigned without opening it, i.e. without touching the
        -- player's selection. Its caption names the group and the direction.
        S.trajectoryAssignButton=Button(page,'trajectory_assign',220,286,120,function()
            local t=TrajectorySelected()
            if not t then S.notice:SetText(T('trajectory_none')); return end
            local groupId,row=S.TrajectoryGroupChoice(t)
            if groupId==nil then S.notice:SetText(T('no_groups')); return end
            local entry=(S.TrajectoryGroupRows(t))[row]
            SendTrajectory('trajectory_assign',{id=t.id,groupId=groupId,value=not (entry and entry.assigned),
                expectedRevision=t.revision})
        end)
    end
    do
        local page=S.pages.experimental
        S.experimentalButtons={}
        S.experimentalZoneButtons=S.experimentalButtons
        S.experimentalButtons.create=Button(page,'experimental_zone_create',4,0,160,function()
            if S.experimentalPending then S.notice:SetText(T('command_waiting')); return end
            if S.armed=='experimental_zone_draw' then
                if S.CancelZoneDraw then S.CancelZoneDraw() end
                S.notice:SetText(T('cancel')); return
            end
            S.armed='experimental_zone_draw'; S.armedExtra=nil
            S.notice:SetText(T('experimental_zone_draw_armed'))
            S.Render()
        end)
        S.experimentalButtons.delete=Button(page,'experimental_zone_delete',180,0,160,function()
            local zone=(S.snapshot or {}).experimentalZone or {}
            if zone.placed~=true then S.notice:SetText(T('experimental_zone_unplaced')); return end
            SendExperimental('experimental_zone_clear',{})
        end)
        S.experimentalZoneList=List(page,4,32,336,54,'experimental_zone_list')
        -- Keep the old field as an alias for diagnostics, not as a second list.
        S.trajectoryZoneList=S.experimentalZoneList
        S.experimentalButtons.takeDown=Button(page,'experimental_take_down',4,92,104,function()
            local zone=(S.snapshot or {}).experimentalZone or {}
            SendExperimental('experimental_take',{value=(tonumber(zone.take) or 2)-1})
        end)
        S.experimentalButtons.takeUp=Button(page,'experimental_take_up',112,92,104,function()
            local zone=(S.snapshot or {}).experimentalZone or {}
            SendExperimental('experimental_take',{value=(tonumber(zone.take) or 2)+1})
        end)
        S.experimentalButtons.wave=Button(page,'experimental_wave',220,92,120,function()
            local zone=(S.snapshot or {}).experimentalZone or {}
            SendExperimental('experimental_wave',{value=zone.wave==false})
        end)
        S.trajectoryPickStrip=List(page,4,126,336,42,'trajectory_pick_strip')
        S.experimentalPickCells={}
        for index=1,3 do
            local cell={}
            cell.button=FlatRow(page,'experimental_pick_'..index,4+(index-1)*112,174,108,34,function()
                local id=cell.id
                if id==nil then return end
                S.experimentalFocus=id; S.Render()
            end)
            cell.button.psgName='experimental_pick_'..index
            cell.title=RowText(cell.button,'',4,3,100,9)
            cell.detail=RowText(cell.button,'',4,17,100,9)
            Help(cell.button,'experimental_pick')
            S.experimentalPickCells[index]=cell
        end
        S.experimentalSquadCells={}
        -- Four wide cells in a 2x2 grid: two picked squads and two spares.
        -- Unlike the old 2+3 layout, every caption has room for its words and
        -- the existing two bands still leave the merge controls below untouched.
        for index=1,4 do
            local cell={}
            cell.button=FlatRow(page,'experimental_squad_'..index,
                index<=2 and 4+(index-1)*172 or 4+(index-3)*172,
                index<=2 and 214 or 256,164,38,function()
                    local group=cell.groupId
                    if group==nil then return end
                    SendExperimental('experimental_mark',{squad=group})
                end)
            cell.button.psgName='experimental_squad_'..index
            local imageSize=28
            cell.image=S.Bitmap(cell.button); Size(cell.image,imageSize,imageSize)
            Place(cell.image,cell.button,3,5)
            cell.image.Depth:Set(depth+5); cell.image:DisableHitTest()
            local textX=imageSize+7
            cell.title=RowText(cell.button,'',textX,4,122,9)
            cell.detail=RowText(cell.button,'',textX,20,122,9)
            Help(cell.button,'experimental_squad')
            S.experimentalSquadCells[index]=cell
        end
        S.experimentalButtons.merge=Button(page,'experimental_merge',4,296,104,function()
            SendExperimental('experimental_merge',{})
        end)
        S.experimentalButtons.split=Button(page,'experimental_split',112,296,104,function()
            SendExperimental('experimental_split',{})
        end)
        S.experimentalButtons.formation=Button(page,'experimental_formation',220,296,120,function()
            local zone=(S.snapshot or {}).experimentalZone or {}
            SendExperimental('experimental_formation',
                {value=zone.formation=='AttackFormation' and 'GrowthFormation' or 'AttackFormation'})
        end)
        S.experimentalHint=Text(page,'',4,328,9)
        S.Layout.SetWidth(S.experimentalHint,336); S.experimentalHint:SetNewClipToWidth(true)
    end
    -- Zone drawing is a drag between two opposite corners, like SCD's domain
    -- editor.  The preview is a normal map scene, so it needs no engine orders.
    local function ZoneFinite(value)
        -- FAF's Lua 5.0 has no math.huge.  Map coordinates are small; the
        -- explicit bound rejects NaN and both infinities without that library
        -- field (and without Lua 5.1-only syntax).
        return type(value)=='number' and value==value and value<1e308 and value>-1e308
    end
    local function ZoneMapBounds()
        local ok,info=S.Diagnostics.Pcall(function()
            local reader=rawget(_G,'SessionGetScenarioInfo')
            return callable(reader) and reader() or rawget(_G,'ScenarioInfo')
        end)
        if not ok or type(info)~='table' then return nil end
        local dims=info.size
        if type(dims)~='table' or not ZoneFinite(dims[1]) or not ZoneFinite(dims[2])
            or dims[1]<=0 or dims[2]<=0 then return nil end
        -- SetPlayableArea updates MapData.PlayableRect synchronously, while
        -- PlayableArea can lag behind.  Keep that precedence; old replays may
        -- have neither field, in which case the physical map is the fallback.
        local map=info.MapData
        local area
        if type(map)=='table' and map.PlayableRect~=nil then area=map.PlayableRect
        elseif info.PlayableArea~=nil then area=info.PlayableArea
        else area={0,0,dims[1],dims[2]} end
        -- Only an absent area may use the physical-map fallback.  A present but
        -- malformed rectangle is unknown, not permission to widen the draw area.
        if type(area)~='table' then return nil end
        for i=1,4 do
            if not ZoneFinite(area[i]) then return nil end
        end
        local x0,z0=math.max(0,area[1]),math.max(0,area[2])
        local x1,z1=math.min(dims[1],area[3]),math.min(dims[2],area[4])
        if x1<x0 or z1<z0 then return nil end
        return x0,z0,x1,z1
    end
    local function ZonePositionValid(point)
        if type(point)~='table' or not ZoneFinite(point[1]) or not ZoneFinite(point[2])
            or not ZoneFinite(point[3]) then return false end
        local x0,z0,x1,z1=ZoneMapBounds()
        -- Unknown bounds are not permission to draw.  In particular, a missing
        -- ScenarioInfo must not turn a projection into an unbounded sim command.
        if x0==nil then return false end
        return point[1]>=x0 and point[1]<=x1 and point[3]>=z0 and point[3]<=z1
    end
    -- Convert this exact screen event to a world point.  GetMouseWorldPos is
    -- only a compatibility fallback when native UnProject is absent: if a
    -- callable native projection fails, it can be stale and must not authorize
    -- a trajectory or zone command.
    S.MapWorldPosition=function(view,x,y)
        local unproject=rawget(_G,'UnProject')
        local point=nil; local canUnproject=callable(unproject)
        if canUnproject and ZoneFinite(x) and ZoneFinite(y) then
            -- FAF's native UnProject takes a Vector2 (see worldview.lua's ping
            -- drag), not an arbitrary numeric array.  Keep the array fallback
            -- for small mocks and older clients, but use the engine type when
            -- it is available so the camera projection is actually exercised.
            local screen={x,y}; local makeVector2=rawget(_G,'Vector2')
            if callable(makeVector2) then
                local vectorOk,vector=S.Diagnostics.Pcall(makeVector2,x,y)
                if vectorOk and vector~=nil then screen=vector end
            end
            local ok,made=S.Diagnostics.Pcall(unproject,view,screen)
            if ok then point=made end
        elseif not canUnproject then
            local ok,mouse=S.Diagnostics.Pcall(GetMouseWorldPos)
            if ok then point=mouse end
        end
        if type(point)~='table' or not ZoneFinite(point[1]) or not ZoneFinite(point[2])
            or not ZoneFinite(point[3]) then return nil end
        return point
    end
    S.ZoneWorldPosition=function(view,x,y)
        local point=S.MapWorldPosition(view,x,y)
        if ZonePositionValid(point) then return point end
        return nil
    end
    S.ZoneDraftFromPoints=function(first,second)
        if not ZonePositionValid(first) or not ZonePositionValid(second) then return nil end
        local x1,z1,x2,z2=tonumber(first[1]),tonumber(first[3]),tonumber(second[1]),tonumber(second[3])
        if not x1 or not z1 or not x2 or not z2 then return nil end
        local minX,maxX=math.min(x1,x2),math.max(x1,x2)
        local minZ,maxZ=math.min(z1,z2),math.max(z1,z2)
        local width,height=maxX-minX,maxZ-minZ
        if width<1 or height<1 then return nil end
        return {shape='rectangle',x=(minX+maxX)*0.5,z=(minZ+maxZ)*0.5,
            radius=math.max(width,height)*0.5,minX=minX,maxX=maxX,minZ=minZ,maxZ=maxZ,
            width=width,height=height,placed=true,preview=true}
    end
    S.UpdateZoneDraft=function(drag,point)
        if not drag or drag.finished then return end
        if not ZonePositionValid(point) then
            S.zoneDraft=nil; DrawMap(); return
        end
        drag.current=point; S.zoneDraft=S.ZoneDraftFromPoints(drag.start,point)
        DrawMap()
    end
    S.FinishZoneDraw=function(drag,point,outside)
        if not drag or drag.finished then return end
        drag.finished=true
        local zone=not outside and S.ZoneDraftFromPoints(drag.start,point or drag.current) or nil
        S.zoneDraft=nil; S.zoneDrag=nil; S.armed=false; S.armedExtra=nil; S.swallowed=true
        if zone then
            SendExperimental('experimental_zone_draw',{x1=zone.minX,z1=zone.minZ,x2=zone.maxX,z2=zone.maxZ})
        else
            S.notice:SetText(T(outside and 'experimental_zone_outside' or 'experimental_zone_too_small'))
        end
        if drag.control and callable(drag.control.Destroy) then drag.control:Destroy() end
        S.Render(); DrawMap()
    end
    S.CancelZoneDraw=function()
        local drag=S.zoneDrag
        -- Destroy only unregisters the control; a queued native release can
        -- still call its closure.  Mark it finished so that late event cannot
        -- turn a cancelled drag into a sim command.
        if drag then drag.finished=true end
        if drag and drag.control and callable(drag.control.Destroy) then drag.control:Destroy() end
        S.zoneDrag=nil; S.zoneDraft=nil
        if S.armed=='experimental_zone_draw' then S.armed=false; S.armedExtra=nil end
        DrawMap()
    end
    S.StartZoneDraw=function(view,event)
        if S.zoneDrag then return true end
        local x=event.MouseX or event.x or 0; local y=event.MouseY or event.y or 0
        local point=S.ZoneWorldPosition(view,x,y)
        if not point then
            -- Consume the matching release too: otherwise the stock worldview
            -- can receive a release whose press was refused by our picker.
            S.swallowed=true
            S.notice:SetText(T('experimental_zone_outside'))
            return true
        end
        local drag={start=point,current=point,finished=false}
        S.zoneDrag=drag; S.swallowed=true; S.zoneDraft=nil
        local control=S.Dragger(); drag.control=control
        control.OnMove=function(self,sx,sy)
            local at=S.ZoneWorldPosition(view,sx,sy)
            if at then S.UpdateZoneDraft(drag,at)
            else S.zoneDraft=nil; DrawMap() end
        end
        control.OnRelease=function(self,sx,sy)
            local at=S.ZoneWorldPosition(view,sx,sy)
            S.FinishZoneDraw(drag,at,at==nil)
        end
        control.OnCancel=function(self) S.CancelZoneDraw() end
        PostDragger(view:GetRootFrame(),event.KeyCode or 'LBUTTON',control)
        S.notice:SetText(T('experimental_zone_draw_armed')); DrawMap()
        return true
    end
    -- The page is redrawn from the snapshot every Render; nothing is cached
    -- between frames except which trajectory the player is looking at.
    S.RenderTrajectory=function()
        local s=S.snapshot or {}
        local list=TrajectoryList()
        local count=table.getn(list)
        if S.trajectorySelectNew and count>S.trajectorySelectNew then
            -- The list grew past the count seen when Create was pressed: the
            -- newest entry is the created one (the model appends in order).
            S.trajectoryIndex=count; S.confirmTrajectoryDelete=false; S.trajectorySelectNew=nil
        end
        local maximum=math.max(0,count-4)
        S.trajectoryOffset=math.max(0,math.min(maximum,S.trajectoryOffset or 0))
        local t=TrajectorySelected()
        if t and (S.trajectoryIndex<S.trajectoryOffset+1 or S.trajectoryIndex>S.trajectoryOffset+4) then
            S.trajectoryOffset=math.max(0,math.min(maximum,S.trajectoryIndex-1))
        end
        for index,row in ipairs(S.trajectoryRows or {}) do
            local item=list[S.trajectoryOffset+index]
            local visible=item~=nil or (index==1 and count==0)
            row.button:ApplyFunction(function(c)
                c.psgHidden=not visible
                if visible then c:Show() else c:Hide() end
            end)
            if item then
                row.button:EnableHitTest()
                -- v176: the row joined to the selected one is named and painted
                -- yellow, the same colour as its glow on the map.
                local partner=t and t.link~=nil and item.id==t.link
                -- v185: the row carries the trajectory's name and the names of
                -- its groups; the ids stay in the log.
                local title=T('trajectory_list_title',{S.TrajectoryName(item.id)})
                if partner then title=title..'  '..T('trajectory_list_linked',{S.TrajectoryName(t.id)}) end
                row.title:SetText(title)
                row.title:SetColor(partner and 'ffffe066' or 'ffd6e4ea')
                local detail=T('trajectory_list_detail',{tostring(table.getn(item.points or {})),
                    T('trajectory_mode_'..tostring(item.mode or 'precise'))})
                local named={}
                for _,groupId in ipairs(item.groups or {}) do named[table.getn(named)+1]=S.GroupName(groupId) end
                if table.getn(named)>0 then detail=detail..' | '..table.concat(named,', ') end
                row.detail:SetText(detail)
                row.button:SetSolidColor(t and item.id==t.id and 'ff234958' or partner and 'ff3a3418' or 'ff182632')
            elseif index==1 and count==0 then
                row.button:DisableHitTest(); row.title:SetText(T('trajectory_none')); row.detail:SetText('')
                row.button:SetSolidColor('ff182632')
            else
                row.button:DisableHitTest()
            end
        end
        S.trajectoryMap=t and {id=t.id,revision=t.revision,points=t.points,link=t.link} or false
        local on=s.trajectoryOn==true
        if S.trajectoryOnButton then
            S.trajectoryOnButton.label:SetText(T(on and 'trajectory_on' or 'trajectory_off'))
            S.trajectoryOnButton.label:SetColor(on and 'ff8df0aa' or 'ffb5bdc4')
            SetLit(S.trajectoryOnButton,on)
        end
        if t then
            local waterWarn=(t.water or 0)>0 and not (t.filter and t.filter.sea==true)
            local noticeKey=waterWarn and (tostring(t.id)..':'..tostring(t.revision)) or nil
            if noticeKey and S.trajectoryWaterNotice~=noticeKey then
                S.trajectoryWaterNotice=noticeKey; S.notice:SetText(T('trajectory_water_warning'))
            end
            S.trajectoryModeButton.label:SetText(T('trajectory_mode_'..t.mode))
            S.trajectoryLinkButton.label:SetText(T(t.link and 'trajectory_unlink' or 'trajectory_link'))
            for kind,button in pairs(S.trajectoryFilterButtons or {}) do
                S.PaintFilter(kind,t.filter and t.filter[kind]==true)
            end
        else
            S.trajectoryModeButton.label:SetText(T('trajectory_mode_precise'))
            S.trajectoryLinkButton.label:SetText(T('trajectory_link'))
            for kind in pairs(S.trajectoryFilterButtons or {}) do S.PaintFilter(kind,false) end
        end
        local pointsVisible=S.trajectorySub=='points'
        local function SubHidden(control,hidden)
            if not control then return end
            -- TreeVisible uses these flags when a closed panel is reopened;
            -- SetHidden alone would be forgotten on that path.  Apply it to
            -- descendants too, including the flat slider and its thumb.
            control.psgHidden=hidden
            control:ApplyFunction(function(child)
                if child.psgNativeChrome then return end
                child.psgSubHidden=hidden
                if hidden or child.psgHidden then child:Hide() else child:Show() end
            end)
            if hidden then control:DisableHitTest() else control:EnableHitTest() end
            if control.psgPaintSlider then control.psgPaintSlider() end
        end
        SubHidden(S.trajectoryPointList,not pointsVisible)
        SubHidden(S.trajectoryGroupList,pointsVisible)
        if S.trajectoryAssignButton then
            -- v185: the caption names the chosen group and the direction;
            -- without a group the button says «Назначить» and answers with
            -- the no-groups notice when pressed.
            local groupId,row=S.TrajectoryGroupChoice(t)
            local entry=groupId~=nil and (S.TrajectoryGroupRows(t))[row] or nil
            if S.trajectoryAssignButton.label then
                local caption
                if entry then
                    caption=T(entry.assigned and 'trajectory_unassign_name' or 'trajectory_assign_name',{S.GroupName(groupId)})
                else caption=T('trajectory_assign') end
                S.trajectoryAssignButton.label:SetText(caption)
                S.trajectoryAssignButton.psgHelpTitle=caption
            end
            SubHidden(S.trajectoryAssignButton,pointsVisible or not t)
        end
        S.trajectoryHint:SetText(pointsVisible and T('trajectory_hint') or T('trajectory_groups_hint'))
        if not t then
            Rows(S.trajectoryPointList,{T('trajectory_none')})
            Rows(S.trajectoryGroupList,{T('trajectory_groups_none')})
            return
        end
        local points={}
        local unfit=s.trajectoryUnfit
        local bad=unfit and unfit.trajectoryId==t.id and tostring(unfit.point) or nil
        for index,point in ipairs(t.points or {}) do
            points[index]=T('trajectory_point_row',{index,
                string.format('%.0f',point[1]),string.format('%.0f',point[3])})
            points[index]=points[index]..' | '..T('trajectory_waypoint_'..tostring(point[5] or 'move'))
            if bad and tostring(index)==bad then
                local base=string.gsub(tostring(unfit.reason),':%d+$','')
                points[index]=T('trajectory_point_row_unfit',{points[index],T('trajectory_unfit_'..base)})
            end
        end
        if table.getn(points)==0 then points[1]=T('trajectory_no_points') end
        Rows(S.trajectoryPointList,points)
        local groups={}
        local entries=S.TrajectoryGroupRows(t)
        for _,entry in ipairs(entries) do
            -- v185: every group of the army, «[x]» for the ones on this
            -- trajectory, the main factory and the count (v184), and in
            -- brackets the other trajectory a free group already follows.
            local row=T(entry.assigned and 'trajectory_group_row_on' or 'trajectory_group_row_off',{S.GroupName(entry.id)})
            local g=entry.group
            if g then
                row=row..' · '..T('trajectory_group_row_detail',{tostring(g.rootTier or '?'),
                    tostring(g.rootEntityId or '?'),table.getn(g.factories or {})})
            end
            if not entry.assigned then row=S.WithBadge(row,entry.id) end
            groups[table.getn(groups)+1]=row
        end
        if table.getn(groups)==0 then groups[1]=T('no_groups') end
        Rows(S.trajectoryGroupList,groups)
        -- v184: the chosen row stays lit across refills (Rows() rebuilds the items);
        -- it is the row the factory column follows.
        local _,chosenRow=S.TrajectoryGroupChoice(t)
        if chosenRow and callable(S.trajectoryGroupList.SetSelection) then
            S.Diagnostics.Pcall(S.trajectoryGroupList.SetSelection,S.trajectoryGroupList,chosenRow-1)
        end
    end
    S.RenderExperimental=function()
        local s=S.snapshot or {}
        local zone=s.experimentalZone or {}
        local wave=s.experimentalWave or {}
        local buttons=S.experimentalButtons or {}
        local function WaveCounterText()
            return T('trajectory_wave_counter',{tostring(wave.identified or 0),
                tostring(wave.max or 3),tostring(wave.leaders or 0),
                tostring(wave.squads or 0),tostring(wave.take or 0)})
        end
        local function WaveStateText()
            if wave.reason=='no_area' then return T('trajectory_wave_no_area') end
            if wave.reason=='no_experimental' then return T('trajectory_wave_no_experimental') end
            if wave.reason=='no_squads' then return T('trajectory_wave_no_squads') end
            if wave.reason=='squads_forming' then
                -- v175: the squads the wave waits for, with their counts.
                -- v177: and how many full squads already stand held for it.
                local parts={}
                for _,item in ipairs(wave.forming or {}) do
                    parts[table.getn(parts)+1]='#'..tostring(item.id)..' '..tostring(item.ready)..'/'..tostring(item.total)
                end
                local text=T('trajectory_wave_squads_forming',{tostring(wave.held or 0),tostring(wave.take or 0),
                    table.getn(parts)>0 and table.concat(parts,', ') or T('trajectory_wave_forming_none')})
                -- v178: the pairs that already went ahead to the experimental.
                if (wave.forwarded or 0)>0 then text=text..' '..T('trajectory_wave_forwarded_note',{tostring(wave.forwarded)}) end
                if wave.mixed==true then text=text..' '..T('trajectory_wave_mixed_note',{T('experimental_kind_'..tostring(wave.kind or 'land'))}) end
                return text
            end
            local text=T('trajectory_wave_ready',{tostring(wave.leaders or 0),tostring(wave.squads or 0)})
            if wave.mixed==true then text=text..' '..T('trajectory_wave_mixed_note',{T('experimental_kind_'..tostring(wave.kind or 'land'))}) end
            return text
        end
        local function MergeRows()
            local rows={}
            for _,record in ipairs(s.experimentalMerges or {}) do
                local d=record.distance or {}
                rows[table.getn(rows)+1]=T('trajectory_merge_row',{tostring(record.lead),
                    tostring((record.squads or {})[1] or '?'),tostring((record.squads or {})[2] or '?'),
                    string.format('%.0f',tonumber(d[1]) or 0),string.format('%.0f',tonumber(d[2]) or 0),
                    T('experimental_merge_state_'..tostring(record.state or 'merging'))})
            end
            if table.getn(rows)==0 then rows[1]=T('trajectory_merge_none') end
            return rows,table.getn(s.experimentalMerges or {})
        end
        local mergeRows,mergeCount=MergeRows()
        local placed=zone.placed==true
        local zoneRows={}
        if placed and zone.shape=='rectangle' then
            zoneRows[1]=T('experimental_zone_rectangle_row',{string.format('%.0f',tonumber(zone.width) or 0),
                string.format('%.0f',tonumber(zone.height) or 0)})
            zoneRows[2]=T('experimental_zone_place_row',{string.format('%.0f',tonumber(zone.x) or 0),
                string.format('%.0f',tonumber(zone.z) or 0)})
        elseif placed then
            -- Old saved circle/square zones remain usable, but the new panel does
            -- not offer the rejected shape/radius vocabulary.
            zoneRows[1]=T('experimental_zone_area_row',{string.format('%.0f',tonumber(zone.radius) or 0)})
            zoneRows[2]=T('experimental_zone_place_row',{string.format('%.0f',tonumber(zone.x) or 0),
                string.format('%.0f',tonumber(zone.z) or 0)})
        else
            zoneRows[1]=T('experimental_zone_unplaced')
        end
        zoneRows[table.getn(zoneRows)+1]=WaveCounterText()
        zoneRows[table.getn(zoneRows)+1]=WaveStateText()
        -- v191: the bar of the wave (the highest tier the land groups build) while
        -- the wave is on, and the SACUs standing as leaders of a wave.
        local sacu=s.sacu or {}
        if zone.wave~=false and (tonumber(sacu.bar) or 0)>0 then
            zoneRows[table.getn(zoneRows)+1]=T('trajectory_wave_bar',{tostring(sacu.bar)})
        end
        if (sacu.leaders or 0)+(sacu.waves or 0)>0 then
            zoneRows[table.getn(zoneRows)+1]=T('trajectory_sacu_row',
                {tostring(sacu.leaders or 0),tostring(sacu.waves or 0)})
        end
        -- The old Trajectory page also listed registered experimentals and
        -- merges.  They belong to this page now, not to the factory group list.
        for index,experimental in ipairs(s.experimentals or {}) do
            zoneRows[table.getn(zoneRows)+1]=T('trajectory_experimental_row',{index,
                type(experimental.blueprint)=='string' and experimental.blueprint or '?',
                T(experimental.idle and 'experimental_state_idle' or 'experimental_state_waiting'),
                table.getn(experimental.leads or {})})
        end
        for _,row in ipairs(mergeRows) do zoneRows[table.getn(zoneRows)+1]=row end
        zoneRows[table.getn(zoneRows)+1]=T('trajectory_zone_hint')
        Rows(S.experimentalZoneList,zoneRows)
        if buttons.create then
            buttons.create.label:SetText(T('experimental_zone_create'))
            SetLit(buttons.create,S.armed=='experimental_zone_draw')
        end
        if buttons.delete then buttons.delete.label:SetText(T('experimental_zone_delete')) end
        if buttons.takeDown then buttons.takeDown.label:SetText(T('experimental_take_less')) end
        if buttons.takeUp then buttons.takeUp.label:SetText(T('experimental_take_more')) end
        if buttons.wave then
            buttons.wave.label:SetText(T(zone.wave==false and 'experimental_wave_off' or 'experimental_wave_on'))
            SetLit(buttons.wave,zone.wave~=false)
        end
        if buttons.merge then buttons.merge.label:SetText(T('experimental_merge')); SetLit(buttons.merge,mergeCount>0) end
        if buttons.split then buttons.split.label:SetText(T('experimental_split')) end
        if buttons.formation then
            buttons.formation.label:SetText(T(zone.formation=='GrowthFormation'
                and 'experimental_formation_column' or 'experimental_formation_wide'))
            SetLit(buttons.formation,zone.formation~='GrowthFormation')
        end
        local function GroupById(id)
            if id==nil then return nil end
            for _,g in ipairs(S.groups or {}) do if g.id==id then return g end end
            return nil
        end
        local function CellVisible(cell,visible)
            cell.button:ApplyFunction(function(c)
                c.psgHidden=not visible
                if visible then c:Show() else c:Hide() end
            end)
            if visible then cell.button:EnableHitTest() else cell.button:DisableHitTest() end
        end
        local suggest=s.experimentalSuggest or {}
        local list=suggest.list or {}
        local focus=S.experimentalFocus
        local picked=nil
        for _,item in ipairs(list) do if focus~=nil and item.id==focus then picked=item end end
        if not picked then
            focus=suggest.pick
            for _,item in ipairs(list) do if item.id==focus then picked=item end end
            S.experimentalFocus=focus
        end
        for index,cell in ipairs(S.experimentalPickCells or {}) do
            local item=list[index]
            cell.id=item and item.id or nil
            CellVisible(cell,item~=nil)
            if item then
                cell.title:SetText('#'..tostring(item.id)..' '..T('experimental_kind_'..tostring(item.kind or 'land')))
                cell.detail:SetText(T(item.fits and 'trajectory_pick_fits' or 'trajectory_pick_nofits',
                    {tostring((item.squads and item.squads[1]) or '?'),tostring((item.squads and item.squads[2]) or '?')}))
                local lit=item.id==focus
                cell.button:SetSolidColor(lit and 'ff234958' or 'ff182632')
                cell.title:SetColor(lit and 'ffffffff' or 'ffd6e4ea')
            end
        end
        local squads={}
        for _,id in ipairs(picked and picked.squads or {}) do squads[table.getn(squads)+1]=id end
        for _,id in ipairs(suggest.spare or {}) do squads[table.getn(squads)+1]=id end
        for index,cell in ipairs(S.experimentalSquadCells or {}) do
            local id=squads[index]; cell.groupId=id
            local group=GroupById(id)
            CellVisible(cell,id~=nil)
            if id then
                local path=group and S.IconPath(group.rootBlueprintId)
                if path and path~=cell.path then S.SetIcon(cell.image,path); cell.path=path end
                cell.image:SetHidden(group==nil)
                cell.title:SetText('#'..tostring(id))
                cell.detail:SetText(group and T('plan_progress',{group.planIndex or 1,group.arrived or 0,group.total or 0})
                    or T('trajectory_pick_no_group'))
                local marked=s.experimentalZone and s.experimentalZone.mark==id
                cell.button:SetSolidColor(marked and 'ff1f4a2a'
                    or (index>table.getn(picked and picked.squads or {}) and 'ff2a2a1f' or 'ff182632'))
            end
        end
        local zoneMark=s.experimentalZone and s.experimentalZone.mark
        local wait=suggest.wait
        local pickRows={
            picked and T('trajectory_pick_row',{tostring(picked.id),
                T('experimental_kind_'..tostring(picked.kind or 'land')),
                string.format('%.0f',tonumber((picked.distance or {})[1]) or 0),
                string.format('%.0f',tonumber((picked.distance or {})[2]) or 0)})
                or T('trajectory_pick_empty'),
            wait and T('trajectory_pick_wait',{tostring(wait.squad),tostring(wait.tier)})
                or (zoneMark and T('trajectory_pick_marked',{tostring(zoneMark)})
                or T('trajectory_pick_hint'))}
        for _,row in ipairs(mergeRows) do pickRows[table.getn(pickRows)+1]=row end
        Rows(S.trajectoryPickStrip,{pickRows[1] or '',pickRows[2] or '',pickRows[3] or ''})
        S.trajectoryPickStrip:SetHidden(false); S.trajectoryPickStrip:EnableHitTest()
        S.experimentalZoneList:SetHidden(false); S.experimentalZoneList:EnableHitTest()
        S.experimentalHint:SetText(S.armed=='experimental_zone_draw'
            and T('experimental_zone_draw_armed') or T('experimental_zone_draw_hint'))
    end
    S.Render=function()
        local renderStart=false
        if S.Perf then renderStart=S.Perf.Now() end
        S.LedgerNote('renders')
        local s=S.snapshot
        local title=S.tab=='overview' and 'Fabric Manager' or S.tab=='squads' and 'Squad Editor' or S.tab=='native_route' and T('native_route_preview') or S.tab=='trajectory' and T('trajectory_tab') or S.tab=='experimental' and T('experimental_tab') or 'Squad Manager'
        if S.tab~='groups' and S.snapshot.id then
            -- v185: the group's name instead of G#; the factory keeps its number.
            local named=S.draftGroup or S.snapshot.id
            title=title .. ' | ' .. S.WithBadge(S.GroupName(named),named) .. ' / F#' .. tostring(S.snapshot.entityId or '?')
        end
        S.title:SetText(title)
        S.panel.Width:Set(S.Layout.ScaleNumber(S.tab=='squads' and S.editorWidth or S.tab=='overview' and S.managerWidth or 360))
        S.groupOffset=math.min(S.groupOffset,math.max(0,math.floor((table.getn(S.groups)-1)/S.groupSlots)*S.groupSlots))
        for i,cell in ipairs(S.groupCells) do
            cell.group=S.groups[S.groupOffset+i]
            cell.button:ApplyFunction(function(c) c.psgHidden=not cell.group end)
            local g=cell.group
            if g then
                local path=S.IconPath(g.rootBlueprintId)
                if path~=cell.path then S.SetIcon(cell.image,path); cell.path=path end
                cell.title:SetText(S.WithBadge(S.GroupName(g.id) .. ' | #' .. tostring(g.rootEntityId or '?') .. ' ' .. tostring(g.rootBlueprintId or '?') .. ' ' .. tostring(g.rootTier or '?'),g.id))
                local waits=g.awaiting~=nil
                for _,button in ipairs({cell.assign,cell.remove}) do
                    button:ApplyFunction(function(c) c.psgHidden=not waits end)
                    if waits then button:EnableHitTest() else button:DisableHitTest() end
                end
                local asked=S.confirmRowRemove
                cell.remove.label:SetText(T(asked and asked.id==g.id and (S.uiClock or 0)-asked.at<=4 and 'row_remove_sure' or 'row_remove'))
                S.Layout.SetWidth(cell.title,waits and 150 or 292)
                cell.detail:SetColor(waits and 'ffffc75b' or 'ffd6e4ea')
                cell.detail:SetText(waits and AwaitingText(g.awaiting) or g.rootLost and RootCheckText(g.rootCheckReason,g.rootCheckDetail)
                    or g.status=='fault' and FaultText(g.fault,g.guardCheckReason)
                    or type(g.fill)=='table' and g.fill.wait and T('fill_row_wait',{g.fill.lacks or '?'}) .. ' | ' .. T('group_row_counts',{g.assistants or 0,g.squads or 0})
                    or T('state_' .. g.status) .. ' | ' .. T('group_row_counts',{g.assistants or 0,g.squads or 0})
                    -- v177: the full squads waiting at the rally for the wave.
                    -- v178: of them, the ones already sent ahead to the experimental.
                    .. ((g.waveSquads or 0)>0 and (' | ' .. T((g.waveForwarded or 0)>0 and 'group_row_wave_forwarded' or 'group_row_wave',{g.waveSquads,g.waveForwarded or 0})) or ''))
                cell.button:SetSolidColor(g.id==s.id and 'ff234958' or 'ff182632'); cell.button:EnableHitTest()
            else cell.button:DisableHitTest() end
        end
        S.groupPage:SetText(table.getn(S.groups)==0 and T('no_groups') or T('row_range',{S.groupOffset+1,math.min(S.groupOffset+S.groupSlots,table.getn(S.groups)),table.getn(S.groups)}))
        S.managerFactories={}
        for _,g in ipairs(S.groups) do if g.id==s.id then S.managerFactories=g.factories or {}; break end end
        S.factoryOffset=math.min(S.factoryOffset,math.max(0,math.floor((table.getn(S.managerFactories)-1)/S.factorySlots)*S.factorySlots))
        for i,cell in ipairs(S.factoryCells) do
            cell.factory=S.managerFactories[S.factoryOffset+i]
            cell.button:ApplyFunction(function(c) c.psgHidden=not cell.factory end)
            local f=cell.factory
            if f then
                local path=S.IconPath(f.blueprintId)
                if path~=cell.path then S.SetIcon(cell.image,path); cell.path=path end
                cell.title:SetText('#' .. f.entityId .. ' ' .. tostring(f.blueprintId or '?') .. ' ' .. tostring(f.tier or '?') .. ' | ' .. T('factory_' .. (f.kind or 'land')) .. ' | ' .. T('factory_role_short_' .. (f.role or 'assistant')) .. (f.connected==false and ' !' or ''))
                cell.title:SetColor(f.connected==false and 'ffffc75b' or 'ffd6e4ea')
                cell.button:SetSolidColor(SameEntityId(f.entityId,s.entityId) and 'ff234958' or 'ff182632')
                cell.button:EnableHitTest()
            else cell.button:DisableHitTest() end
        end
        S.factoryPage:SetText(table.getn(S.managerFactories)==0 and T('no_factories') or T('row_range',{S.factoryOffset+1,math.min(S.factoryOffset+S.factorySlots,table.getn(S.managerFactories)),table.getn(S.managerFactories)}))
        local savedRows={}
        for i,plan in ipairs(s.plans or {}) do
            local n=0; for _,item in ipairs(plan.items or {}) do n=n+item.count end
            table.insert(savedRows,T('saved_squad_row',{i,n,plan.repeats or 1}) .. ' | ' .. T('formation_short_' .. (plan.formation or 'GrowthFormation')) .. (i==s.planIndex and ' *' or ''))
        end
        Rows(S.savedList,savedRows)
        local unit,selectedGroup,hash=SelectedFactory()
        local matched=selectedGroup and selectedGroup.id==s.id
        local state=matched and s.state or (selectedGroup and selectedGroup.status or 'off')
        local running=unit and selectedGroup and state~='paused' and state~='fault' and state~='completed' and state~='off'
        if S.formationButtons then
            local draft=S.draft and S.draft[S.planIndex]
            local formation=draft and draft.formation or nil
            SetLit(S.formationButtons.wide,formation=='AttackFormation')
            SetLit(S.formationButtons.column,formation~=nil and formation~='AttackFormation')
        end
        -- The active face is a property of the shown group, not of the current
        -- selection. Requiring a selected factory made the switches look OFF
        -- while the group had them ON (playtest 28281130). Both pages share
        -- this renderer, so a duplicated button cannot disagree.
        for _,entry in ipairs(S.runToggles or {}) do RenderRunToggle(entry) end
        local accent='ff50b9c9'
        if hash then
            if hash.UEF then accent='ff69b4ed' elseif hash.AEON then accent='ff8dde88'
            elseif hash.CYBRAN then accent='ffed7777' elseif hash.SERAPHIM then accent='ffe3bf68' end
        end
        stripe:SetSolidColor(accent)
        if S.stripAccent then S.stripAccent:SetSolidColor(accent) end
        if S.columnAccent then S.columnAccent:SetSolidColor(accent) end
        if primary.label then primary.label:SetText(T(s.completed and 'restart_list' or s.state=='fault' and 'repair' or (not s.id or s.state=='off') and 'enable_label' or (s.total or 0)==0 and 'create_label' or not s.rally and 'rally' or table.getn(s.route or {})==0 and 'route_label' or s.state=='paused' and 'resume_label' or 'edit_label')) end
        local lines={s.id and T('plan_progress',{s.planIndex or 1,s.arrived or 0,s.total or 0}) or T('step_configure')}
        if (s.reserveWaiting or 0)>0 then table.insert(lines,T('influence_reserve_waiting',{s.reserveWaiting})) end
        if s.awaiting then
            table.insert(lines,AwaitingText(s.awaiting)); table.insert(lines,T('awaiting_hint'))
        elseif s.rootLost then
            table.insert(lines,RootCheckText(s.rootCheckReason,s.rootCheckDetail))
            table.insert(lines,T('root_check_waiting'))
        else
            if (s.outsideSquare or 0)>0 then table.insert(lines,T('outside_square',{s.outsideSquare})) end
            if (s.carrierWait or 0)>0 then table.insert(lines,T('carrier_wait',{s.carrierWait})) end
            if s.id and s.production and s.production.enabled then table.insert(lines,RallySearchLine(s.rallySearch)) end
            if s.id then table.insert(lines,T(s.reason=='fault' and 'step_fault' or s.reason=='paused' and 'state_paused' or s.reason or s.step or 'step_configure')) end
            if s.state=='fault' then
                table.insert(lines,FaultText(s.fault,s.guardCheckReason))
                if s.faultRoot~=nil then table.insert(lines,T(s.faultRoot and 'root_connection' or 'assistant_connection',{s.faultFactory or '?',s.entityId or '?'})) end
            elseif s.id and (s.total or 0)==0 then table.insert(lines,T('empty_next')) end
        end
        if s.id then
            table.insert(lines,T('counters',{s.factories,s.sent}) .. ' | ' .. T('guards_' .. (s.discoveryStatus or 'waiting')))
            local p=s.production or {}
            table.insert(lines,T('production_state',{T('prod_' .. (p.status or 'off'))}))
            table.insert(lines,T('native_route_status',{T('native_route_' .. ((s.nativeRoute or {}).status or 'waiting'))}))
            if s.pending then table.insert(lines,T('pending_note')) elseif s.queueDiff then table.insert(lines,T('queue_diff')) end
            FillLines(s.fill,lines)
            for _,item in ipairs(s.missing or {}) do table.insert(lines,T('missing_item',{Name(item.blueprint),item.count})) end
        end
        Rows(S.summary,lines)
        local blockers=s.rallyBlockers
        local showBlocker=s.reason=='dispatch_wait_member' and blockers and type(blockers.ids)=='table'
            and table.getn(blockers.ids)>0 and type(s.tick)=='number' and type(blockers.tick)=='number'
            and s.tick>=blockers.tick and s.tick-blockers.tick<=30
        S.blockerButton:ApplyFunction(function(c) c.psgHidden=not showBlocker end)
        if showBlocker then S.blockerButton:EnableHitTest() else S.blockerButton:DisableHitTest() end
        local rows={}
        for i,plan in ipairs(S.draft) do
            local n=0; for _,item in ipairs(plan.items or {}) do n=n+item.count end
            local mark=(i==S.planIndex and '> ' or '  ')
            local text='#' .. tostring(i) .. ' [x' .. tostring(plan.repeats or 1) .. ']'
            if n>0 then text=text .. '  ' .. tostring(n) .. 'u'
            else text=text .. '  ' .. T('empty_plan') end
            table.insert(rows, mark .. text)
        end
        Rows(S.planList,rows)
        S.RenderGrid()
        S.planOffset=math.min(S.planOffset,math.max(0,table.getn(S.draft)-S.planCardCount))
        for i,card in ipairs(S.planCards) do
            card.index=S.planOffset+i
            local plan=S.draft[card.index]
            card.button:ApplyFunction(function(c) c.psgHidden=not plan end)
            if plan then
                card.button:EnableHitTest()
                card.button:SetSolidColor(card.index==S.planIndex and 'ff234958' or 'ff182632')
                local total=0; for _,item in ipairs(plan.items or {}) do total=total+item.count end
                local start=math.min(S.planIconOffset,math.max(0,table.getn(plan.items or {})-table.getn(card.icons)))
                local hidden=math.max(0,table.getn(plan.items or {})-start-table.getn(card.icons))
                card.title:SetText('#' .. card.index .. '  x' .. tostring(plan.repeats or 1) .. '  ' .. total .. 'u' .. (hidden>0 and '  +' .. hidden .. ' types' or ''))
                for j,icon in ipairs(card.icons) do
                    local item=(plan.items or {})[start+j]
                    icon.base:ApplyFunction(function(c) c.psgHidden=not item end)
                    if item then
                        local path=S.IconPath(item.blueprint)
                        if path~=icon.path then S.SetIcon(icon.image,path); icon.path=path end
                        icon.base:SetSolidColor(S.buildableNow[item.blueprint] and '00000000' or FUTURE_ICON)
                        CountBadge(icon.bg,icon.count,item.count)
                    else
                        icon.base:SetSolidColor('00000000')
                        -- Controls are pooled between plans/factories. Do not
                        -- retain old visual data even if Maui fails to hide a
                        -- descendant when the page is re-shown.
                        icon.image:SetSolidColor('00000000'); icon.path=nil
                        CountBadge(icon.bg,icon.count,0)
                    end
                end
            else
                card.button:DisableHitTest()
                for _,icon in ipairs(card.icons) do
                    icon.base:ApplyFunction(function(c) c.psgHidden=true end)
                    icon.image:SetSolidColor('00000000'); icon.path=nil
                    CountBadge(icon.bg,icon.count,0)
                end
            end
        end
        S.repeatText:SetText(T('repeat_label',{Plan() and Plan().repeats or 1}))
        -- A plan without a formation used to call T(nil) and kill the whole
        -- Render (and with it the route sampler) instead of showing a label.
        local planFormation=Plan() and Plan().formation
        S.formationText:SetText(type(planFormation)=='string' and T(planFormation) or T('empty_plan'))
        -- Single source of truth: s.route, which runtime fills from self:Route(g)
        -- - the native factory Patrol read out of a tracked unit's queue.
        -- NOT s.sharedRoute: that is the raw g.route, a different thing. And
        -- `a or b` cannot be used here because an empty table is TRUE in Lua,
        -- so an empty sharedRoute would shadow a perfectly good route and the
        -- list would look empty even with a live Patrol.
        local route=s.route
        if table.getn(route)==0 then route=s.sharedRoute or {} end
        rows={}; for i,step in ipairs(route) do table.insert(rows,T('waypoint',{i,T(step.action),step.position[1],step.position[3]})) end
        Rows(S.pointList,rows)
        PagesVisible()
        if S.tab=='trajectory' then S.Diagnostics.Pcall(S.RenderTrajectory)
        elseif S.tab=='experimental' then S.Diagnostics.Pcall(S.RenderExperimental) end
        -- v184: the factory column reads the tab and the chosen trajectory row above.
        S.Diagnostics.Pcall(S.RenderFactoryStrip)
        -- v186: the trajectory column reads the selected trajectory.
        S.Diagnostics.Pcall(S.RenderTrajectoryColumn)
        -- RenderTrajectory deliberately shows the rows it is about to fill.
        -- When the panel is closed that must not undo PagesVisible: a sync
        -- received while closed has to leave every descendant hidden.
        if S.panel:IsHidden() then PagesVisible() end
        if S.Perf and renderStart then S.Perf.Add('render',S.Perf.Since(renderStart)) end
    end
    ShowTab('groups'); S.notice:SetText(T('step_configure')); TreeVisible(S.panel,false)
    -- Follow explicitly selected registered factories, without enrolling others,
    -- changing selection, scanning the world, or appropriating control groups.
    local elapsed=0; local lastSelection=false; local lastVisualSelection=false
    -- Drive synchronization from the visible toggle even while the panel is hidden.
    S.panel.OnFrame=function(self,delta)
        local frameStart=false
        if S.Perf then
            S.Perf.Frame(delta or 0)
            S.Perf.SlowFrame(delta or 0)
            S.frameCount=(S.frameCount or 0)+1
            if S.frameCount>=900 then
                S.frameCount=0
                -- Two bounded lines per window: real frame health first, then
                -- the mod's own per-section cost for the same window.
                -- Speed context: the sim tick of the last applied snapshot plus
                -- real elapsed UI time. The log's Session/Game time ratio alone
                -- cannot show whether the client kept up; these two can.
                local speedContext='tick='..tostring((S.snapshot and S.snapshot.tick) or -1)
                    ..' session='..string.format('%.1f',S.uiClock or 0)
                S.Perf.FrameReport('[PSG_PERF] ui_frame',speedContext)
                S.Perf.Report('[PSG_PERF] ui_work','')
            end
            frameStart=S.Perf.Now()
        end
        S.uiClock=(S.uiClock or 0)+(delta or 0)
        if S.togglePending then S.toggleWait=(S.toggleWait or 0)+(delta or 0); if S.toggleWait>=5 then S.togglePending=false end end
        if S.influencePending then
            S.influenceWait=(S.influenceWait or 0)+(delta or 0)
            if S.influenceWait>=5 then
                S.influencePending=false; S.influenceRequestId=nil
            end
        end
        if S.controlPending then
            S.controlWait=(S.controlWait or 0)+(delta or 0)
            if S.controlWait>=5 then
                S.controlPending=false; S.controlRequestId=nil
            end
        end
        if S.pendingSave then
            S.saveWait=(S.saveWait or 0)+(delta or 0)
            if S.saveWait>=5 then S.pendingSave=false; S.notice:SetText(T('save_timeout')) end
        end
        S.nativeReadElapsed=(S.nativeReadElapsed or 0)+(delta or 0)
        if S.nativeReadElapsed>=1 then
            S.nativeReadElapsed=0
            S.Diagnostics.Pcall(S.LedgerTick)
            local s=S.snapshot
            -- v110: the sample used to be skipped by an anonymous `if`. In
            -- game_28292578.log no native_route_* line ever appeared and nothing
            -- said why, so a squad stuck at reason=no_route was untraceable.
            local skip=nil
            if S.dirty then skip='dirty'
            elseif S.pendingSave then skip='saving'
            elseif S.openingGroup then skip='opening'
            elseif S.armed then skip='armed'
            elseif not s.id then skip='no_group'
            elseif s.rootLost then skip=s.awaiting and 'awaiting_factory' or 'root_lost'
            elseif not s.entityId then skip='no_entity'
            elseif not s.revision then skip='no_revision'
            elseif s.state=='off' or s.state=='fault' then skip='state_'..tostring(s.state)
            elseif table.getn(s.plans or {})==0 then skip='no_plans'
            elseif not S.routeDiagnostics then skip='no_route_diagnostics' end
            if skip then
                S.observeSkipLog=S.observeSkipLog or {}
                local last=S.observeSkipLog[skip]
                if not last or (S.uiClock or 0)-last>=10 then
                    S.observeSkipLog[skip]=S.uiClock or 0
                    LOG('[PSG_PLAYTEST_UI] observe_skip reason='..skip..' group='..tostring(s.id)
                        ..' plans='..tostring(table.getn(s.plans or {}))..' dirty='..tostring(S.dirty))
                end
            else
                local sample=S.routeDiagnostics.CaptureFactory(s,GetFocusArmy(),ResolveEntity)
                sample.action='native_route_observe'; sample.groupId=s.id; sample.expectedRevision=s.revision
                -- v115: the repeat checkbox is a UI-only native read
                -- (IsRepeatQueue): the sim cannot call it and the repeat hook
                -- only fires on a transition. game_28294802 sat at
                -- status=repeat_unknown for the rest of the match because no
                -- transition happened after production was enabled. Send the
                -- observed checkbox with this sample; the runtime stores it as
                -- an observation, never as proof of a pending request.
                local factory=s.entityId and ResolveEntity(s.entityId)
                if factory and not factory:IsDead() and factory:GetArmy()==GetFocusArmy()
                    and factory.IsRepeatQueue then
                    local okRepeat,repeatQueue=S.Diagnostics.Pcall(function() return factory:IsRepeatQueue() end)
                    if okRepeat and type(repeatQueue)=='boolean' then sample.repeatQueue=repeatQueue end
                end
                local sent=0
                if type(sample.commands)=='table' then sent=table.getn(sample.commands) end
                local signature=tostring(sample.status)..'/'..tostring(sent)..'/r'..tostring(sample.repeatQueue)
                if S.observeSentSignature~=signature then
                    S.observeSentSignature=signature
                    LOG('[PSG_PLAYTEST_UI] observe group='..tostring(s.id)..' status='..tostring(sample.status)
                        ..' route='..tostring(sent)..' repeat='..tostring(sample.repeatQueue)
                        ..' revision='..tostring(s.revision))
                end
                S.LedgerNote('observes')
                local ok=S.Diagnostics.Pcall(SimCallback,{Func='SquadAssemblyPlaytest',Args=sample},true)
                if not ok and S.nativeRouteStatus then S.nativeRouteStatus:SetText(T('native_route_status',{T('native_route_unavailable')})) end
            end
        end
        CommandFrame(delta or 0)
        S.diagCooldown=math.max(0,(S.diagCooldown or 0)-(delta or 0))
        if S.openingGroup then
            S.openWait=(S.openWait or 0)+(delta or 0)
            if S.openWait>=5 then S.openingGroup=false end
        end
        elapsed=elapsed+(delta or 0); if elapsed<.3 then
            if S.Perf and frameStart then S.Perf.Add('onframe',S.Perf.Since(frameStart)) end
            return
        end; elapsed=0
        local units=GetSelectedUnits() or {}
        local id=table.getn(units)==1 and units[1]:GetEntityId() or false
        if S.followRetry and not S.dirty and not S.pendingSave then lastSelection=false; S.followRetry=false end
        if id~=lastSelection and not S.dirty and not S.pendingSave and not S.openingGroup then
            lastSelection=id
            if id~=S.ignoreSelectionId then
                S.ignoreSelectionId=nil
                if id then
                    -- v192: the reason goes into the ledger and the send line.
                    local okSource,source=S.Diagnostics.Pcall(S.FocusSource,units[1],id)
                    S.focusNote={entity=id,source=okSource and source or 'unit'}
                    Send('focus')
                end
            end
        end
        if id~=lastVisualSelection then lastVisualSelection=id; S.LedgerNote('selection'); S.Render() end
        DrawMap(true)
        if S.Perf and frameStart then S.Perf.Add('onframe',S.Perf.Since(frameStart)) end
    end
    visibility:SetNeedsFrameUpdate(true)
    visibility.OnFrame=function(_,delta) if S.panel then S.panel:OnFrame(delta) end end
    -- v145: grabbing a placed trajectory point. The test is in screen space, so a
    -- point can be grabbed at any zoom; the grab itself is ours because the engine
    -- knows nothing about our points (it draws and drags only its own orders).
    S.TrajectoryPointAt=function(view,x,y)
        local data=S.trajectoryMap
        if not data or S.tab~='trajectory' then return nil,false end
        if type(x)~='number' or type(y)~='number' then return nil,false end
        local projectOK,project=D.Pcall(function() return view.Project end)
        if not projectOK then return nil,true end
        if not callable(project) then return nil,false end
        local best,found,projectionFailed=false,nil,false
        for i,p in ipairs(data.points or {}) do
            local ok,screen=D.Pcall(function() return project(view,p) end)
            if not ok then projectionFailed=true end
            local sx,sy=ok and type(screen)=='table' and tostring(screen[1] or screen.x),ok and type(screen)=='table' and tostring(screen[2] or screen.y)
            local nx,ny=tonumber(sx),tonumber(sy)
            if nx and ny then
                local d=(nx-x)*(nx-x)+(ny-y)*(ny-y)
                if d<=16*16 and (not best or d<best) then best=d; found=i end
            end
        end
        return found,projectionFailed
    end
    for _,view in pairs(import('/lua/ui/game/worldview.lua').GetWorldViews()) do
        if view._cameraName~='MiniMap' then
            local previous=view.HandleEvent
            view.HandleEvent=function(self,event)
                -- v186: while the game hides its interface (a cinematic) the
                -- map is not ours: no grab, no armed click, nothing swallowed.
                if S.gameplayHidden then return previous(self,event) end
                -- Some FAF clients deliver Escape to WorldView instead of the
                -- dialog escape stack.  Handle that path too; the stack handler
                -- above is preferred when the native stack is available.
                if S.armed=='trajectory_point_add' and event.Type=='KeyDown'
                    and (event.KeyCode==27 or event.KeyCode=='ESCAPE' or event.KeyCode=='Esc') then
                    S.armed=false; S.armedExtra=nil; S.swallowed=true
                    if S.LeaveTrajectoryPointMode then S.LeaveTrajectoryPointMode() end
                    S.CancelPointModeNotice()
                    if S.EndTrajectoryPointMode then S.EndTrajectoryPointMode() end
                    return true
                end
                -- SCD-style zone drawing owns the whole drag.  Finish it before
                -- the generic swallowed-release branch, and never let a map
                -- click become a native order while this mode is active.
                if S.zoneDrag and event.Type=='ButtonRelease' then
                    local drag=S.zoneDrag
                    local point=S.ZoneWorldPosition(self,event.MouseX or event.x,event.MouseY or event.y)
                    S.FinishZoneDraw(drag,point,point==nil); S.swallowed=false
                    return true
                end
                if S.zoneDrag and event.Type=='MouseMotion' then
                    local point=S.ZoneWorldPosition(self,event.MouseX or event.x,event.MouseY or event.y)
                    S.UpdateZoneDraft(S.zoneDrag,point)
                    return true
                end
                if S.armed=='experimental_zone_draw' and event.Type=='ButtonPress' then
                    if event.Modifiers and event.Modifiers.Right then
                        S.CancelZoneDraw(); S.swallowed=true; S.notice:SetText(T('cancel')); return true
                    end
                    if event.Modifiers and event.Modifiers.Left and not event.Modifiers.Alt then
                        return S.StartZoneDraw(self,event)
                    end
                end
                -- While a point is grabbed, mouse motion changes only the scene
                -- preview.  In particular, do not forward the motion to the
                -- stock ping dragger and do not send a sim command yet.
                if S.dragPoint and event.Type=='MouseMotion' then
                    local p=S.MapWorldPosition(self,event.MouseX or event.x,event.MouseY or event.y)
                    S.dragPoint.point=p
                    S.mapSignature=nil
                    DrawMap()
                    return true
                end
                -- A grabbed point owns its release, so this check comes first.
                if S.dragPoint and event.Type=='ButtonRelease' then
                    S.swallowed=false
                    local drag=S.dragPoint; S.dragPoint=false; S.mapSignature=nil
                    local p=S.MapWorldPosition(self,event.MouseX or event.x,event.MouseY or event.y)
                    if p then
                        -- v180 (game_28342505): a point grabbed while the previous
                        -- move was still in flight carried the revision of the old
                        -- snapshot -- a remote client waits a beat for the answer --
                        -- and the sim refused the release (`trajectory_revision_conflict`
                        -- on 2 of 18 drags of army 8): the point jumped back.  The move
                        -- goes through the click queue: it waits for the answer and
                        -- reads the revision at send time, like a queued point.
                        S.QueueTrajectoryMove(
                            {id=drag.id,index=drag.index,expectedRevision=drag.revision,x=p[1],z=p[3]},
                            {p[1],p[2],p[3]})
                    end
                    DrawMap()
                    return true
                end
                if S.swallowed and event.Type=='ButtonRelease' then S.swallowed=false; return true end
                if S.dragPoint and event.Type=='ButtonPress' then
                    if event.Modifiers and event.Modifiers.Right then
                        S.dragPoint=false; S.mapSignature=nil; S.swallowed=true
                        S.notice:SetText(T('cancel')); DrawMap(); return true
                    end
                    return true
                end
                -- Alt is a native order even over our marker.  Let it reach the
                -- previous handler before the grab can own the whole click.
                if not S.armed and event.Type=='ButtonPress' and event.Modifiers
                    and event.Modifiers.Left and not event.Modifiers.Alt then
                    local screenX=event.MouseX or event.x
                    local screenY=event.MouseY or event.y
                    local index,projectionFailed=S.TrajectoryPointAt(self,screenX,screenY)
                    if projectionFailed then
                        -- Do not let a failed native projection turn into a
                        -- stock ground order on the same click.
                        S.swallowed=true
                        return true
                    end
                    if index and S.trajectoryMap then
                        S.dragPoint={id=S.trajectoryMap.id,index=index,revision=S.trajectoryMap.revision}
                        S.notice:SetText(T('trajectory_point_drag',{index}))
                        -- v176: the held point gets its ring on the press itself,
                        -- not on the first motion.
                        S.mapSignature=nil; DrawMap()
                        return true
                    end
                end
                if S.armed and event.Type=='ButtonPress' then
                    if event.Modifiers and event.Modifiers.Right then
                        local wasPoint=S.armed=='trajectory_point_add'
                        S.armed=false; S.armedExtra=nil; S.swallowed=true
                        if S.LeaveTrajectoryPointMode then S.LeaveTrajectoryPointMode() end
                        if S.EndTrajectoryPointMode then S.EndTrajectoryPointMode() end
                        if wasPoint then S.CancelPointModeNotice() else S.notice:SetText(T('cancel')) end
                        return true
                    end
                    if event.Modifiers and event.Modifiers.Left then
                        -- v165: Alt+click is the game's own ground-attack order ("attack
                        -- everything on the way"), which names no target and therefore
                        -- has nothing to cancel. The owner asked to leave it alone, so
                        -- that click goes to the engine untouched and the point mode
                        -- stays armed.
                        if event.Modifiers.Alt then return previous(self,event) end
                        S.swallowed=true
                        local p=S.MapWorldPosition(self,event.MouseX or event.x,event.MouseY or event.y)
                        if p then
                            local action=S.armed; local extra=S.armedExtra
                            local shift=event.Modifiers and event.Modifiers.Shift==true
                            if action~='trajectory_point_add' then
                                S.armed=false; S.armedExtra=nil
                            end
                            if action=='experimental_zone_place' then
                                -- The model reads x/z, like the point action does.
                                extra=extra or {}
                                extra.x=p[1]; extra.z=p[3]
                            elseif action=='trajectory_point_add' then
                                -- Copy the armed payload: a queued click must not
                                -- share its x/z table with the next mouse click.
                                extra=Copy(extra or {})
                                extra.x=p[1]; extra.z=p[3]
                            end
                            -- Only the assembly rally is picked in the world now.
                            -- The squad's route is the factory's own Patrol.
                            if action=='experimental_zone_place' then SendExperimental(action,extra)
                            elseif action=='trajectory_point_add' and S.EnqueueTrajectoryPoint then
                                -- Our click handler deliberately does not pass
                                -- through commandmode.OnCommandIssued, so FAF would
                                -- otherwise show no command feedback.  Ask the
                                -- native helper for the same Move/Patrol/Attack
                                -- mesh without issuing an order or a target pin.
                                local feedback=CommandModeModule()
                                if feedback and callable(feedback.AddCommandFeedbackByType) then
                                    local commandType=extra.waypoint=='move' and 'Move'
                                        or extra.waypoint=='attack' and 'Attack' or 'Patrol'
                                    S.Diagnostics.Pcall(feedback.AddCommandFeedbackByType,{
                                        CommandType=commandType,
                                        Target={Position=p,Type='Position'}})
                                end
                                -- Shift keeps the cursor armed and queues another
                                -- point.  A plain click is the final queued point;
                                -- if an earlier add is still waiting, it finishes
                                -- only after that response has arrived.
                                S.EnqueueTrajectoryPoint(action,extra,{p[1],p[2],p[3]},not shift)
                            else SendTrajectory(action,extra,{p[1],p[2],p[3]}) end
                        end
                        return true
                    end
                end
                return previous(self,event)
            end
            view.HandleEvent=S.Diagnostics.Wrap('ui.worldview.'..tostring(view._cameraName or 'main'),view.HandleEvent)
        end
    end
    S.panel.OnDestroy=function() S.LedgerReset(); S.focusNote=nil; if S.CancelZoneDraw then S.CancelZoneDraw() end; S.commands={}; S.togglePending=false; S.pendingSave=false; S.openingGroup=false; S.influencePending=false; S.influenceRequestId=nil; S.controlPending=false; S.controlRequestId=nil; S.lastPayload=nil; S.allyRallies={}; S.allyRoutes={}; S.Tooltip.DestroyMouseoverDisplay(); S.markers:Clear(); S.counters:Clear(); S.panel=false; S.armed=false; S.armedExtra=nil; S.dragPoint=false; if S.CancelTrajectoryPointQueue then S.CancelTrajectoryPointQueue() end; if S.EndTrajectoryPointMode then S.EndTrajectoryPointMode() end; S.factoryStrip=nil; S.stripHeader=nil; S.stripCells={}; S.stripPage=nil; S.stripAccent=nil; S.stripFactories={}; S.stripGroupId=nil; S.stripOffset=0; S.trajectoryGroupPick=nil; S.trajectoryColumn=nil; S.columnHeader=nil; S.columnCells={}; S.columnPage=nil; S.columnAccent=nil; S.columnGroups={}; S.columnTrajectoryId=nil; S.columnOffset=0; S.gameplayHidden=false; S.panelOpenBeforeHide=false end
    -- v186 (owner, 2026-12-30): the button and the whole panel are gameplay
    -- controls.  While the game hides its own interface -- a cinematic at the
    -- start or in the middle of a mission, the opening of a match before the
    -- HUD animates in, the hide-interface hotkey -- nothing of ours is on the
    -- screen or under the mouse: the button, the panel with both columns, the
    -- marks on the map and the counters over the factories go, and every armed
    -- mode ends the way a tab change ends it.  When the interface comes back
    -- the button returns, and the panel only if the player had it open.
    -- hook/lua/ui/game/gamemain.lua calls this after FAF's HideGameUI.
    S.gameplayHidden=false; S.panelOpenBeforeHide=false
    S.SetGameplayVisible=function(visible)
        local hide=not visible
        if S.gameplayHidden==hide then return end
        if hide then
            S.panelOpenBeforeHide=not S.panel:IsHidden()
            S.gameplayHidden=true
            local zoneDrawArmed=S.armed=='experimental_zone_draw'
            S.armed=false; S.armedExtra=nil; S.dragPoint=false; S.swallowed=false
            if S.LeaveTrajectoryPointMode then S.LeaveTrajectoryPointMode() end
            if S.EndTrajectoryPointMode then S.Diagnostics.Pcall(S.EndTrajectoryPointMode) end
            if S.CancelZoneDraw and (S.zoneDrag or zoneDrawArmed) then S.Diagnostics.Pcall(S.CancelZoneDraw) end
            S.confirmDelete=false; S.confirmDiscard=false; S.confirmImmediate=false
            S.confirmClearGroup=false; S.confirmIdleRetryGroup=false; S.confirmTrajectoryDelete=false
            if S.Tooltip then S.Tooltip.DestroyMouseoverDisplay() end
            TreeVisible(S.panel,false); TreeVisible(visibility,false)
            LOG('[PSG_PLAYTEST_UI] gameplay_hidden panel_open='..tostring(S.panelOpenBeforeHide))
        else
            S.gameplayHidden=false
            TreeVisible(visibility,true)
            if S.panelOpenBeforeHide then TreeVisible(S.panel,true) end
            S.panelOpenBeforeHide=false
            S.Render()
            LOG('[PSG_PLAYTEST_UI] gameplay_shown panel_open='..tostring(not S.panel:IsHidden()))
        end
        S.mapSignature=nil; DrawMap()
        S.Diagnostics.Pcall(S.PaintCounters,S.lastCounters or {},S.dataArmy or GetFocusArmy())
    end
    -- The interface may already be hidden when the panel is built (a mission
    -- that opens with a cinematic): read the game's flag once, then follow
    -- the calls of the hook.
    local hiddenNow=false
    S.Diagnostics.Pcall(function()
        local gamemain=import('/lua/ui/game/gamemain.lua')
        if gamemain.gameUIHidden==true then hiddenNow=true end
        if callable(gamemain.IsNISMode) and gamemain.IsNISMode()==true then hiddenNow=true end
    end)
    if hiddenNow then S.SetGameplayVisible(false) end
    -- Restore an earlier explicit sharing consent after a game restart. The
    -- default-off path sends nothing and does not start a new sim runtime.
    if S.shareRoutes and not RouteControls.send() then
        S.shareRoutes=false; S.MapModule.SaveShareRoutes(false); RouteControls.refresh()
    end
    if not S.legacyMap and (S.routeMode=='route_own' or S.routeMode=='route_all') then RouteControls.view(true)
    elseif not S.legacyMap and S.routeViewArmy==GetFocusArmy() and S.routeViewValue==true then
        RouteControls.view(false)
    end
    S.OpenGroup=S.Diagnostics.Wrap('ui.OpenGroup',S.OpenGroup)
    S.RemoveGroup=S.Diagnostics.Wrap('ui.RemoveGroup',S.RemoveGroup)
    S.ClearSquads=S.Diagnostics.Wrap('ui.ClearSquads',S.ClearSquads)
    S.panel.OnFrame=S.Diagnostics.Wrap('ui.panel.OnFrame',S.panel.OnFrame)
    visibility.OnFrame=S.Diagnostics.Wrap('ui.visibility.OnFrame',visibility.OnFrame)
    LOG('[PSG_PLAYTEST_UI] ready version=' .. tostring(metadata.version))
    -- v110: make the engine's own function types visible in the log.
    local apiTypes='perf=none'
    if S.Perf and S.Perf.ApiTypes then apiTypes=S.Perf.ApiTypes() end
    LOG('[PSG_PLAYTEST_UI] api types '..tostring(apiTypes)
        ..' routeDiagnostics='..type(S.routeDiagnostics))
end

-- UI chain entry points; layout/text/copy helpers intentionally stay raw.
EntityNumber=D.Wrap('ui.EntityNumber',EntityNumber)
SameEntityId=D.Wrap('ui.SameEntityId',SameEntityId)
Equal=D.Wrap('ui.Equal',Equal)
ResolveEntity=D.Wrap('ui.ResolveEntity',ResolveEntity)
SelectedFactory=D.Wrap('ui.SelectedFactory',SelectedFactory)
Send=D.Wrap('ui.Send',Send)
Plan=D.Wrap('ui.Plan',Plan)
Changed=D.Wrap('ui.Changed',Changed)
ShowTab=D.Wrap('ui.ShowTab',ShowTab)
Arm=D.Wrap('ui.Arm',Arm)
ApplyData=D.Wrap('ui.ApplyData',ApplyData)
InstallOrderHint=D.Wrap('ui.InstallOrderHint',InstallOrderHint)
Update=D.Wrap('ui.Update',Update)
SetGameplayVisible=D.Wrap('ui.SetGameplayVisible',SetGameplayVisible)
Create=D.Wrap('ui.Create',Create)
