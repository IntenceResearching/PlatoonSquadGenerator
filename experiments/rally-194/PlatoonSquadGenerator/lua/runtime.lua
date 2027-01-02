-- Experimental gameplay implementation. Single-human sandbox only.
-- No world scans, ArmyPool, AI changes or control-group bindings.
-- The diagnostic module is injected by tests; in FAF each sim/UI environment
-- loads its own copy through the active mod location.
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
-- v107: optional perf module. It is loaded once and stored in TUNING.Perf, so
-- measured functions gain no new upvalues (FAF allows 32 per function and the
-- largest runtime prototype already uses 30).
local PERF=nil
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
        -- See service.lua: import() yields the module environment, so the perf
        -- table is obtained through its GetPerf() accessor.
        local ok,module=D.Pcall(import,location .. '/lua/perf.lua')
        if ok and type(module)=='table' then
            local accessor=rawget(module,'GetPerf')
            if type(accessor)=='function' then
                local okPerf,resolved=D.Pcall(accessor)
                if okPerf and type(resolved)=='table' then PERF=resolved end
            end
            if type(PERF)~='table' and type(rawget(module,'Add'))=='function' then PERF=module end
        end
    end
end
-- v131: loss, succession and return of factories live in their own file; see Attach
-- at the end of this one.
local SUCCESSION=rawget(_G,'PSGSuccession131')
if type(SUCCESSION)~='table' then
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
        SUCCESSION=import(mod.location .. '/lua/succession.lua').GetSuccession()
    end
end
if type(SUCCESSION)~='table' then error('PSG succession unavailable',0) end
-- v136: what a squad is built from when the main factory lacks a level (composition.lua).
local COMPOSITION=rawget(_G,'PSGComposition194')
if type(COMPOSITION)~='table' then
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
        COMPOSITION=import(mod.location .. '/lua/composition.lua').GetComposition()
    end
end
if type(COMPOSITION)~='table' then error('PSG composition unavailable',0) end
-- v141: the Trajectory tab's sim model (trajectory.lua) and the computed weight of
-- heavy land units (heavy.lua). Both are additive: they own one table and issue
-- no orders; routing and the panel come in later versions.
local TRAJECTORY=rawget(_G,'PSGTrajectory152')
if type(TRAJECTORY)~='table' then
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
        TRAJECTORY=import(mod.location .. '/lua/trajectory.lua').GetTrajectory()
    end
end
if type(TRAJECTORY)~='table' then
    -- Harness bootstrap loads this file without a mod list. In game the list is
    -- always there, so a missing module stays a loud, visible failure instead of
    -- a silently dead tab; tests/test_v152_package.py also checks the archive.
    if type(__active_mods)=='table' and table.getn(__active_mods)>0 then
        error('PSG trajectory unavailable',0)
    end
    -- LOG is a game global, not defined yet at load time in a harness: guard it.
    if type(LOG)=='function' then LOG('[PSG_PLAYTEST] trajectory_module_missing') end
    TRAJECTORY={New=function() return {enabled=false,revision=0,nextId=1,list={},order={}} end,
        Snapshot=function() return {on=false,revision=0,list={}} end,
        Action=function() return {key='trajectory_invalid',args={reason='module'}} end,
        IsExperimental=function() return false end,
        Registry=function(seen,previous) return previous or {},{} end,
        Fits=function() return false,'module' end,
        Select=function() return nil,nil end,
        NearestPoint=function() end,Cycle=function() return {} end,
        Steps=function() return nil end,Route=function() return nil end,
        Attach=function(Methods)
            function Methods:TrajectoryAction(army,action,data)
                return {key='trajectory_invalid',args={reason='module'}}
            end
            function Methods:TrajectorySnapshot() return {on=false,revision=0,list={}} end
        end}
end
local HEAVY=rawget(_G,'PSGHeavy152')
if type(HEAVY)~='table' then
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
        HEAVY=import(mod.location .. '/lua/heavy.lua').GetHeavy()
    end
end
if type(HEAVY)~='table' then
    if type(__active_mods)=='table' and table.getn(__active_mods)>0 then
        error('PSG heavy weight unavailable',0)
    end
    if type(LOG)=='function' then LOG('[PSG_PLAYTEST] heavy_module_missing') end
    HEAVY={Weigh=function() return 0,'module' end,Rank=function(t) return t end}
end
-- v157: the lone SACU (sacu.lua); v191: it leads a wave of squads of the
-- highest tier (Leader, Tier, Bar). Same additive shape.
local SACU=rawget(_G,'PSGSacu172')
if type(SACU)~='table' then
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
        SACU=import(mod.location .. '/lua/sacu.lua').GetSacu()
    end
end
if type(SACU)~='table' then
    if type(__active_mods)=='table' and table.getn(__active_mods)>0 then
        error('PSG sacu module unavailable',0)
    end
    if type(LOG)=='function' then LOG('[PSG_PLAYTEST] sacu_module_missing') end
    -- Without the module nobody is a SACU and no tier bars a squad: the wave
    -- of v177 as it was.
    SACU={JOIN_RADIUS=40,WAVE_KIND='land',IsSac=function() return false end,Count=function() return 0 end,
        Alone=function() return false,'count' end,Choose=function() return nil,'no_target' end,
        Reason=function(word) return word end}
end
-- v142: which squad the experimental takes (experimental.lua). Same additive
-- shape: one table, no state, no orders.
local EXPERIMENTAL=rawget(_G,'PSGExperimental172')
if type(EXPERIMENTAL)~='table' then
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
        EXPERIMENTAL=import(mod.location .. '/lua/experimental.lua').GetExperimental()
    end
end
if type(EXPERIMENTAL)~='table' then
    if type(__active_mods)=='table' and table.getn(__active_mods)>0 then
        error('PSG experimental selection unavailable',0)
    end
    if type(LOG)=='function' then LOG('[PSG_PLAYTEST] experimental_module_missing') end
    -- v153: the fallback keeps every entry point the runtime uses, so a harness
    -- (or another build of the model) without the new calls still answers.
    EXPERIMENTAL={MAX_LEADS=2,Compare=function() return false end,Reason=function() return 'missing' end,
        Eligible=function() return {} end,Pick=function() return nil,'module' end,
        Leads=function() return {} end,AbovePlan=function(n) return {plan=n,extra=0,total=n} end,
        IsExperimental=function() return false end,Registry=function(seen,previous) return previous or {},{} end,
        Zone=function(shape,x,z,radius) return {shape='circle',x=x,z=z,radius=radius} end,
        Inside=function() return false end,Qualifies=function() return false,'none' end,
        Qualified=function() return {} end,IdOrder=function(a,b) return tostring(a)<tostring(b) end,
        Radius=function(v) return tonumber(v) or 120 end,Bounds=function() return nil end,
        Rectangle=function(x1,z1,x2,z2)
            x1,z1,x2,z2=tonumber(x1),tonumber(z1),tonumber(x2),tonumber(z2)
            if not x1 or not z1 or not x2 or not z2 then return nil,'position' end
            local minX,maxX=math.min(x1,x2),math.max(x1,x2)
            local minZ,maxZ=math.min(z1,z2),math.max(z1,z2)
            if maxX-minX<1 or maxZ-minZ<1 then return nil,'size' end
            return {shape='rectangle',x=(minX+maxX)*0.5,z=(minZ+maxZ)*0.5,
                radius=math.max(maxX-minX,maxZ-minZ)*0.5,minX=minX,maxX=maxX,minZ=minZ,maxZ=maxZ,
                width=maxX-minX,height=maxZ-minZ}
        end,
        IsInsideBounds=function() return false end,SHAPES={circle=true,square=true,rectangle=true},
        TAKE_MIN=1,TAKE_MAX=5,TAKE_DEFAULT=2,EXPERIMENTAL_MAX=3,
        ZONE_MIN=20,ZONE_MAX=600,ZONE_DEFAULT=120,ZONE_STEP=20,
        Take=function(v) return tonumber(v) or 2 end,
        Plan=function() return nil,'no_experimental' end,
        -- v154: the merge. Without the model the panel's merge button refuses,
        -- it never guesses at two squads.
        MERGED_MAX=2,SPLIT_REASONS={dead=true,manual=true,disabled=true,unreachable=true},
        FORMATIONS={wide='AttackFormation',column='GrowthFormation'},
        FORMATION_DEFAULT='AttackFormation',
        Formation=function(value) if value=='column' or value=='GrowthFormation' then return 'GrowthFormation' end return 'AttackFormation' end,
        SameId=function(a,b) return a==b end,
        KINDS={'amph','air','naval','land','mixed'},
        KIND_ORDER={amph=1,air=2,naval=3,land=4,mixed=5},
        Kind=function() return 'land' end,
        KindWord=function(kind) return kind end,
        Class=function() return {kind='land',members={}} end,
        Suggest=function() return {} end,
        Suggested=function(list) return (list or {})[1] end,
        MergeIndex=function() return {} end,
        Merge=function() return nil,'model' end,
        MergeWord=function() return '' end,
        Split=function(record,reason) return {lead=record and record.lead,squads=record and record.squads or {},reason=reason or 'manual',marker='experimental_split'} end,
        Counter=function(qualified,plan,take)
            return {identified=table.getn(qualified or {}),leaders=0,squads=0,take=tonumber(take) or 2,max=3}
        end}
end
local Runtime = {}
local function Msg(key,args) return {key=key,args=args or {}} end
local Methods = {}
Methods.__index = Methods
-- v172: these helpers are called by methods defined earlier in this file.
-- Declare the locals now; otherwise Lua resolves the calls as nil globals.
local quarantineDepartures
local pruneIdleDepartures
local livePinUnit
local function size(t) return table.getn(t) end
-- v105: influence is one authoritative mode for the whole Human army.  The
-- runtime instance is already per army (see service.lua), so no group-local
-- colour can silently diverge from the other groups.  Green is the compatibility
-- mode; yellow adds found-unit reserves, and red additionally permits the
-- explicitly requested hybrid production recovery.
function Methods:InfluenceMode()
    local mode=self.influenceMode
    if mode=='yellow' or mode=='red' then return mode end
    return 'green'
end
function Methods:InfluenceEnabled() return self:InfluenceMode()~='green' end
function Methods:InfluenceRed() return self:InfluenceMode()=='red' end
function Methods:SetInfluenceMode(mode)
    if mode~='green' and mode~='yellow' and mode~='red' then return false end
    if self:InfluenceMode()==mode and self.influenceMode==mode then return true end
    self.influenceMode=mode
    self.influenceRevision=(self.influenceRevision or 0)+1
    for _,g in ipairs(self.groups or {}) do
        -- Invalidate delayed group commands as well as delayed influence
        -- commands.  The global revision is published in every snapshot,
        -- including the root-lost tombstone.
        g.revision=(g.revision or 0)+1
        g.influenceRevision=self.influenceRevision
        g.influenceReserveWaitLastCheck=nil; g.influenceReserveWaitCursor=nil
        if mode=='green' then
            g.reservedNext=nil; g.reserveCheckPending=nil
            for _,e in ipairs(g.units or {}) do e.reservedNext=nil; e.reserveWait=nil end
        elseif size(g.units or {})>0 then
            g.reserveCheckPending=true
        end
    end
    return true
end
function Methods:CycleInfluence()
    local mode=self:InfluenceMode()
    local nextMode=mode=='green' and 'yellow' or mode=='yellow' and 'red' or 'green'
    self:SetInfluenceMode(nextMode)
    return nextMode
end
-- v138: "Control" is a separate army-wide switch, not a fourth colour.
-- ON (default): a unit the group already tracks is taken back whatever it is
-- doing -- attack, move, patrol -- because the squad must end up complete, in
-- position and unoccupied, and only then receive the standard patrol route.
-- OFF: the mod does not fight the player or the engine: the unit leaves the
-- buffer as before, but it is remembered and adopted again once it stands idle
-- at the rally.
-- A nil field is the historical behaviour (ON); only an explicit false is OFF.
function Methods:ControlEnabled() return self.controlOn~=false end
function Methods:SetControl(on)
    if type(on)~='boolean' then return false end
    if self.controlOn==on then return true end
    self.controlOn=on
    self.controlRevision=(self.controlRevision or 0)+1
    for _,g in ipairs(self.groups or {}) do
        g.revision=(g.revision or 0)+1
        g.controlRevision=self.controlRevision
        -- The registry only exists to bring units back; with the mod in control
        -- nothing is released, so nothing waits to be adopted again.
        if on then
            g.releasedUnits=nil; g.releasedCursor=nil; g.releasedCount=0
        end
    end
    return true
end
-- Paired, current-cycle completion observations, not a replacement for the
-- native production ledger and not authorization to recruit.
local function resetSearchEvidence(g)
    g.searchEvidence={starts={},count=0,completed={},unknown=false}
    -- Exclusions apply only to the current squad cycle/context.
    g.stuckExclusions=nil
end
local function recordSearchStart(g,u)
    local evidence=g.searchEvidence
    if not evidence or evidence.unknown or evidence.starts[u] then return end
    local ok,bp=D.Pcall(function() return u:GetBlueprint().BlueprintId end)
    if not ok or type(bp)~='string' then evidence.unknown=true; return end
    if not g.required[bp] then return end
    if evidence.count>=512 then evidence.unknown=true; return end
    evidence.starts[u]=bp; evidence.count=evidence.count+1
end
local function recordSearchCompletion(g,u,bp)
    local evidence=g.searchEvidence
    if not evidence then return end
    local started=evidence.starts[u]
    if not started then return end
    evidence.starts[u]=nil; evidence.count=evidence.count-1
    if started~=bp or evidence.unknown or not g.required[bp] then return end
    evidence.completed[bp]=math.min(g.required[bp],(evidence.completed[bp] or 0)+1)
end
-- Sim EntityId was observed as the decimal string "1" in game_28280562.
-- Keep the original value for engine/UI calls; normalize only for comparing,
-- sorting and deduplicating. Refuse ambiguous, non-integral or oversized IDs.
local function entityNumber(id)
    local n
    if type(id)=='number' then n=id
    elseif type(id)=='string' and string.len(id)<=10 and string.find(id,'^%d+$') then n=tonumber(id)
    else return nil end
    if not n or n~=n or n<0 or n>4294967295 or n~=math.floor(n) then return nil end
    return n
end
local function sameEntityId(a,b)
    local x,y=entityNumber(a),entityNumber(b)
    return x~=nil and y~=nil and x==y
end
-- v125: engine calls on destroyed objects are logged by the engine itself
-- ("Game object has been destroyed" + a multi-kilobyte thread dump) BEFORE
-- any pcall can catch them: game_28302961 ballooned to 11 MB because a
-- destroyed factory stayed in g.factories and every Catalogue rebuild called
-- CanBuild on it (~1340 engine dumps). Pcall cannot suppress that log; only
-- avoiding the call can. Every failed probe latches the object here and all
-- later probes short-circuit, so each destroyed object costs at most one
-- engine dump per game.
local deadObjects=setmetatable({},{__mode='k'})
local function isDeadObject(u) return u~=nil and deadObjects[u] or false end
local function markDeadObject(u) if u~=nil then deadObjects[u]=true end end
local function own(u, army) return u and not deadObjects[u] and not u.Dead and u:GetArmy() == army end
-- Unknown ownership or an unavailable handle is not proof of loss: reopening
-- a deficit in that state can duplicate a native order still in progress.
local function productionObjectLost(u,army)
    local ok,dead=D.Pcall(function() return u.Dead end)
    if ok and dead==true then return true end
    if not ok or (dead~=false and dead~=nil) then return false end
    local known,owner=D.Pcall(function() return u:GetArmy() end)
    return known and type(owner)=='number' and owner~=army
end
-- Each probe is sequential and fail-closed. Nil Dead is the engine's usual
-- not-dead convention, not proof of life beyond the remaining checks.
-- A read error is not evidence of destruction or transfer.
local function logRootFailure(g,reason,detail)
    D.Pcall(function()
        local tick=GetGameTick()
        if type(tick)~='number' then return end
        if g.lastRootDiagnostic and tick>=g.lastRootDiagnostic and tick-g.lastRootDiagnostic<100
            and g.lastRootDiagnosticReason==reason and g.lastRootDiagnosticDetail==detail then return end
        g.lastRootDiagnostic=tick; g.lastRootDiagnosticReason=reason; g.lastRootDiagnosticDetail=detail
        LOG('[PSG_ROOT_DIAG] tick='..tostring(tick)..' group='..tostring(g.id)
            ..' reason='..reason..' detail='..(detail or 'none'))
    end)
end
local function rootOwned(g,army)
    local function fail(reason,detail)
        g.rootCheckReason=reason; g.rootCheckDetail=detail
        logRootFailure(g,reason,detail)
        return false,reason,detail
    end
    fail=D.Wrap('runtime.rootOwned.fail',fail)
    local u=g.root
    -- v131: a group without a main factory is a state of its own, not a failed read.
    if not u and (g.succession or g.awaiting) then return false,'awaiting_factory' end
    if not u then return fail('object_missing') end
    local ok,dead=D.Pcall(function() return u.Dead end)
    if not ok then return fail('dead_read_error') end
    if dead==true then return fail('dead_confirmed') end
    if dead~=false and dead~=nil then return fail('dead_unknown',type(dead)) end
    local owner
    ok,owner=D.Pcall(function() return u:GetArmy() end)
    if not ok then return fail('owner_read_error') end
    if type(owner)~='number' then return fail('owner_unknown',type(owner)) end
    if owner~=army then return fail('owner_changed') end
    local id
    ok,id=D.Pcall(function() return u:GetEntityId() end)
    if not ok then return fail('id_read_error') end
    if entityNumber(id)==nil then return fail('id_type',type(id)) end
    local bp
    ok,bp=D.Pcall(function() return u:GetBlueprint() end)
    if not ok then return fail('blueprint_read_error') end
    if type(bp)~='table' then return fail('blueprint_type',type(bp)) end
    g.rootCheckReason=nil; g.rootCheckDetail=nil
    return true
end
local function rememberRoot(g,unit)
    local ok,id,bp=D.Pcall(function() return unit:GetEntityId(),unit:GetBlueprint() end)
    if not ok or entityNumber(id)==nil or type(bp)~='table' or type(bp.BlueprintId)~='string' then
        -- This optional snapshot is for identifying a lost factory in UI;
        -- it is not the authorization check and should not mask its result.
        logRootFailure(g,'identity_not_recorded',nil); return
    end
    local hash=type(bp.CategoriesHash)=='table' and bp.CategoriesHash or {}
    g.rootIdentity={id=id,blueprint=bp.BlueprintId,
        tier=hash.EXPERIMENTAL and 'EXP' or hash.TECH3 and 'T3' or hash.TECH2 and 'T2' or 'T1'}
end
local function factory(u) return EntityCategoryContains(categories.FACTORY, u) end
-- Automatic Guard enrollment is conservative: do not infer that a mobile or
-- non-structure unit independently produces units merely from a FACTORY tag.
-- Explicit configuration/binding still supports unambiguous mobile factories.
local function automaticProducer(u)
    if EntityCategoryContains(categories.ENGINEER,u) or EntityCategoryContains(categories.POD,u) then return false,'engineer_or_pod' end
    if EntityCategoryContains(categories.MOBILE,u) then return false,'mobile_factory_ambiguous' end
    if not EntityCategoryContains(categories.STRUCTURE,u) then return false,'nonstructure_factory_ambiguous' end
    return true
end
local function mobile(u) return EntityCategoryContains(categories.MOBILE, u) and not factory(u) end
local function position(u)
    if deadObjects[u] then error('position_unavailable') end
    local p = u:GetPosition()
    return {p[1], p[2], p[3]}
end
local function distance(a,b) local dx=a[1]-b[1]; local dz=a[3]-b[3]; return dx*dx+dz*dz end
-- FAF has no 'Idle' unit state: IsUnitState('Idle') raises "Invalid enum
-- value Idle" and the caller's guard turned that into a group fault
-- (game_28281570: both groups faulted at 6/20 and 7/20). Idleness is the
-- absence of work - an empty command queue and no 'Busy' state - and every
-- probe is protected, because a probe may never fault a group.
local function unitIdle(u)
    if not u then return false end
    if deadObjects[u] then return false end
    -- A missing IsDead (some harness units) is not evidence of death.
    local okDead,dead=D.Pcall(function() return u:IsDead() end)
    if okDead and dead then return false end
    -- If 'Busy' cannot be read, idleness cannot be proven: a Move must not be
    -- issued into a unit whose state is unknown.
    local okBusy,busy=D.Pcall(function() return u:IsUnitState('Busy') end)
    if not okBusy or busy then return false end
    local okQueue,queue=D.Pcall(function() return u:GetCommandQueue() end)
    if not okQueue or type(queue)~='table' then return false end
    return next(queue)==nil
end
local function queue(u)
    if deadObjects[u] then error('queue_unavailable') end
    local q = u:GetCommandQueue()
    if type(q) ~= 'table' then error('queue_unavailable') end
    return q
end
-- Repeat is a UserUnit/UI property in FAF, not a verified sim setter.  The
-- baseline sim hook is preferred; a protected sim read is accepted only when
-- it actually returns a boolean.  nil means unknown and must never be treated
-- as false.  Influence never switches repeat off; sim only observes it.
-- v110: FA/LuaPlus types engine functions as 'cfunction'.  v107-v109 required
-- 'function' and therefore rejected the engine's own APIs: game_28292578.log
-- shows `influence_queue_rejected reason=count_api_missing detail=cfunction`,
-- which blocked production_enable in yellow/red for the whole session.
local function callable(value)
    local t=type(value)
    return t=='function' or t=='cfunction'
end

function Methods:InfluenceRepeatState(f)
    if not f then return nil,'unavailable' end
    -- v115: game_28294802 ran with status=repeat_unknown from tick 3250 to the
    -- end because neither the sim hook (which only fires on a repeat
    -- transition, and none happened in that game) nor a sim-side
    -- IsRepeatQueue() read was available. The hook stays authoritative: any
    -- native transition overwrites PSGNativeRepeat and wins here.
    if f.PSGNativeRepeat~=nil then
        if type(f.PSGNativeRepeat)=='boolean' then return f.PSGNativeRepeat,'sim_hook' end
        return nil,'hook_invalid'
    end
    -- A UI-observed reading of the root factory's repeat checkbox. It is an
    -- observation, not the production_enable preflight claim, and therefore
    -- does not turn a mere request into proof. Unknown (nil) is never false.
    if type(f.PSGRepeatObserved)=='boolean' then return f.PSGRepeatObserved,'ui_observed' end
    if callable(f.IsRepeatQueue) then
        local ok,value=D.Pcall(function() return f:IsRepeatQueue() end)
        if ok and type(value)=='boolean' then return value,'sim_read' end
    end
    return nil,'unverified'
end
-- Fail-closed queue observation for red's append-only path.  The mod-side
-- caps do not make the native getter paged: GetCommandQueue may materialize
-- the whole queue before these checks.  No command is removed or rewritten.
-- The second/third returns are diagnostic only; every rejection still stops.
function Methods:InfluenceQueueSnapshot(f)
    if not f then return nil,'factory_missing','nil' end
    local okAPI,getN,getQ=D.Pcall(function() return f.GetNumBuildOrders,f.GetCommandQueue end)
    if not okAPI then return nil,'api_error',getN end
    if not callable(getN) then return nil,'count_api_missing',type(getN) end
    if not callable(getQ) then return nil,'queue_api_missing',type(getQ) end
    local okN,total=D.Pcall(function() return f:GetNumBuildOrders(categories.ALLUNITS) end)
    if not okN then return nil,'count_error',total end
    if type(total)~='number' then return nil,'count_type',type(total) end
    if total~=total or total<0 or total>64 or total~=math.floor(total) then
        return nil,'count_value',tostring(total)
    end
    local okQ,q=D.Pcall(function() return f:GetCommandQueue() end)
    if not okQ then return nil,'queue_error',q end
    if type(q)~='table' then return nil,'queue_type',type(q) end
    local okSize,n=D.Pcall(function() return size(q) end)
    if not okSize then return nil,'queue_size_error',n end
    if n>128 then return nil,'queue_budget',n end
    local entries=0
    for k in pairs(q) do
        entries=entries+1
        if entries>128 then return nil,'queue_key_count',entries end
        if type(k)~='number' or k<1 or k>n or k~=math.floor(k) then
            return nil,'queue_key',tostring(k)
        end
    end
    if entries~=n then return nil,'queue_sparse',entries..'/'..n end
    for i=1,n do
        local c=q[i]
        if type(c)~='table' then return nil,'entry_type',i..':'..type(c) end
        local commandType=c.commandType
        if type(commandType)~='number' then
            return nil,'command_type',i..':'..type(commandType)..'='..tostring(commandType)
        end
        -- v111: this game Lua is 5.0, where `math.huge` does not exist (it was
        -- added in 5.1).  game_28292730 crashed here on every queue that had an
        -- order in it: "runtime.lua(341): attempt to perform arithmetic on field
        -- `huge' (a nil value)", which faulted StartProduction and left
        -- production status=off.  Bound the value instead of comparing with
        -- infinity: NaN is already excluded above, and any real command type is
        -- far below the cap, while +-inf fail the upper bound.
        if commandType~=commandType or commandType<0 or commandType>4096
            or commandType~=math.floor(commandType) then
            return nil,'command_value',i..':'..tostring(commandType)
        end
    end
    return {total=total,queue=q}
end
function Methods:InfluenceQueueDiagnostic(g,f,reason,detail)
    if not g then return end
    local tick=GetGameTick()
    local last=g.influenceQueueDiagnosticTick
    if last and tick>=last and tick-last<100 then return end
    g.influenceQueueDiagnosticTick=tick
    D.Pcall(function()
        local id='?'
        if f then
            local ok,value=D.Pcall(function() return f:GetEntityId() end)
            if ok then id=tostring(value) end
        end
        local text=string.gsub(tostring(detail or '?'),'[%c%s]+',' ')
        WARN('[PSG_PLAYTEST] group='..tostring(g.id)..' event=influence_queue_rejected factory='..id
            ..' reason='..tostring(reason or '?')..' detail='..string.sub(text,1,180))
    end)
end
function Methods:InfluenceLedgerQuiet(p)
    if not p then return true end
    if p.unknownNativeIssue or p.waiting then return false end
    for _,n in pairs(p.issued or {}) do if type(n)~='number' or n~=0 then return false end end
    return next(p.active or {})==nil
end
-- Snapshot of a unit's command queue at the moment the squad first sees it.
-- Used to detect player overrides (baseline comparison) and to recover the
-- native factory route from inherited patrol commands.
local function captureBaseline(u)
    local q = queue(u)
    local out = {}
    for i = 1, size(q) do
        local c = q[i]
        if type(c) ~= 'table' then return nil end
        table.insert(out, {commandType=c.commandType, x=c.x, y=c.y, z=c.z,
            blueprintId=c.blueprintId, targetId=c.targetId, ID=c.ID})
    end
    return out
end
-- How long an unmatched build start may take to show up after its native
-- handle completes before the result is treated as genuinely unknown.
local UNMATCHED_GRACE_TICKS = 600
-- Diagnostic threshold only: a long wait never proves a native request ended.
-- The same handle remains reserved and is observed again on later service ticks.
local NATIVE_HANDLE_TIMEOUT_TICKS = 30000
-- Assembly pacing, exit nudge and recovery thresholds. They deliberately live
-- in one table: every bare outer local referenced inside Methods:TickGroup
-- costs that method one of the engine's 32 upvalue slots, and v87 failed to
-- load in FAF with "too many upvalues (limit=32)". A table costs a single slot
-- however many thresholds it holds, so new tuning values cannot break loading.
local TUNING={
    ChainDiagnostics=D, -- shared upvalue slot; not a gameplay threshold
    -- v107 instrumentation inside TUNING: same upvalue, no extra closure.
    Perf=PERF or {Add=function() end,Count=function() end,Now=function() return nil end,Since=function() return nil end},
    -- Exit nudge: a unit that rolls off the pad but stalls near the factory
    -- (idle, never clears the departure radius) may get a helping Move only
    -- after explicit group opt-in. Empty queue can be a manual Stop. Attempts
    -- wait TUNING.EXIT_NUDGE_FIRST ticks and are spaced
    -- TUNING.EXIT_NUDGE_INTERVAL ticks (5 s); after TUNING.EXIT_NUDGE_TIMEOUT
    -- ticks (~1 min), attempts stop without declaring a stuck unit or
    -- releasing it solely on elapsed time.
    EXIT_NUDGE_FIRST=20,
    EXIT_NUDGE_INTERVAL=50,
    EXIT_NUDGE_TIMEOUT=600,
    -- Assembly is deliberately local to the rally. Commands and path probes
    -- are bounded; the engine finds the paths.
    STAGE_INTERVAL=3,
    -- v122: no-progress detection halved (600 -> 300). In game_28298023
    -- batch7 sixteen approach_timeouts sat on issued-but-stuck units
    -- (issued 15391, first timeout 16156, recovery cycle until 17983 --
    -- ~1700 ticks of churn for what attempt30 did in 72 ticks). The
    -- progress rule itself is unchanged: a unit that moves at all keeps
    -- resetting progressAt; only a unit that has NOT moved >2 units for
    -- the whole window times out, and the retry bound (STAGE_RETRY_LIMIT)
    -- still caps the churn. game_28300726 (v120) had zero timeouts after
    -- the v118/v119 ring-slot work -- this bounds the detector for when
    -- congestion recurs, it does not chase an active regression.
    STAGE_TIMEOUT=300,
    -- A batch member that could not arrive is retried instead of being
    -- released: game 28281130 lost a whole squad that way. The counter is per
    -- unit and bounded, so a genuinely unreachable unit is still reported.
    STAGE_RETRY_LIMIT=4,
    STAGE_HARD_TIMEOUT=6000,
    STAGE_MAX_BATCH=8,
    -- v125: an empty queue mid-approach is tolerated this long before the
    -- ambiguous-stop release. The engine drops queues transiently;
    -- game_28302961 released unit 345 instantly (no retry opt-in) and that
    -- one release blocked the whole squad's production for 10+ minutes.
    STAGE_EMPTY_GRACE=150,
    -- v127: a unit that stopped inside the square without reaching its exact
    -- cell (another unit stands there) is accepted after this quiet time.
    STAGE_SETTLE=50,
    -- v125: candidate_* production latches (candidate_released,
    -- candidate_foreign_release, candidate_timeout) stay fail-closed at the
    -- moment of ambiguity but self-clear after this quiet period, so one
    -- ambiguous candidate can never starve a squad forever
    -- (game_28302961: 14/15 held with canBuild=true and no orders issued).
    CANDIDATE_BLOCK_TIMEOUT=300,  -- ticks: 30 s of game time at normal speed
    -- v131: how long the answer "this factory builds that unit" is kept (10 s).
    BUILD_CACHE_TICKS=100,
    -- v131: groups with a change served per pass besides the one whose turn it is. One
    -- turn costs 0.08 ms (production) and 0.04 ms (discovery) of the 20-25 ms the whole
    -- pass takes with 20 groups (docs/playtests/logs/28312040, [PSG_PERF] sim).
    TOUCHED_PER_PASS=3,
    -- Group scanning is deterministic: every group is visited in rotation.
    -- Perf measurements are diagnostic only and never gate sim work.
    -- v165: a pinned point is checked for liveness on this interval, so a dead
    -- target is noticed within a second without reading a unit every tick.
    TRAJECTORY_PIN_INTERVAL=30,
    TRAJECTORY_PIN_CHECKS=8,
    -- How far from the click a unit centre still counts as "the unit clicked".
    TRAJECTORY_PIN_PICK_RADIUS=14,
    -- v131, map: how many places of the open group the panel gets, five numbers each.
    MAP_PLACES=60,
    HINT_KEEP_TICKS=30,HINT_FACTORIES=16,
    -- v129: rare events that decide the fate of a squad. They keep a log
    -- budget of their own: in game_28310352 the group spent its 1000 lines on
    -- approach_wait by t9689 and the release at t14060 left no reason.
    LOG_ESSENTIAL={surplus_joined=true,surplus_ambiguous_stop=true,approach_ambiguous_stop=true,
        displaced_release=true,manual_or_foreign_release=true,member_dropped=true,
        -- v179: the player's gesture decides the fate of a whole held wave.
        player_order=true,player_order_release=true,
        -- v180 (game_28342505): which way a dispatch went -- trajectory or own
        -- route -- is one line per dispatch and was the first thing the 1000-line
        -- budget cut, right when the question was the trajectory itself.
        trajectory_phase=true,
        candidate_settled=true,influence_candidate_settled=true,production_settled=true,
        dispatch_recorded=true,ring_unfound_release=true,
        -- v131: which factory leads the group, and why.
        factory_lost=true,main_factory=true,awaiting_factory=true,successor_rejected=true,promotion_refused=true,
        helper_released=true,helper_joined=true,assist_ordered=true,late_unit_collected=true,fault_dropped=true,
        site_dropped=true,site_closed=true,factory_not_ready=true,bridge_event=true,draft_rebased=true,revision_conflict=true,
        -- v132: what the squad is built from, and which factory of the group leads.
        squad_filled=true,squad_refilled=true,squad_skipped=true,squad_dropped=true,squad_waits=true,
        lead_change=true,lead_refused=true},
    -- v123: consecutive path_unreachable failures before the episode
    -- escalates to a distinct rally_unreachable event. game_28301389 g3
    -- logged 625 approach_wait reason=path_unreachable with no unit and no
    -- coordinates while 46 tanks stood AFK: the batch was never issued and
    -- nothing named the culprit. Logging and visibility only -- no fault,
    -- no unit is skipped, no safety boundary moves.
    PATH_UNREACHABLE_LIMIT=10,
    -- Native path checks per runtime tick, shared by all groups of the army.
    PATH_CHECKS_PER_TICK=16,
    -- Conservative observation thresholds for opt-in recovery (10 sim ticks/s).
    RECOVERY_SAMPLE_GAP=10,
    RECOVERY_STATIONARY_TICKS=300,
    RECOVERY_MOVEMENT_RESET_TICKS=40,
    RECOVERY_RETRY_INTERVAL=50,
    RECOVERY_QUICK_RETURNS=2,
    RECOVERY_MOVEMENT_DISTANCE_SQ=0.01,
}
-- Staleness window for UI-side route observations. The UI polls the factory
-- queue every ~1 second of real time and sends it via SimCallback. The sync
-- layer adds further delay. The UI sends observedTick=snapshot.tick (the sim
-- tick from the last sim→UI sync — GetGameTick is NOT available in the UI
-- environment), so by the time the sim processes the callback the tick has
-- advanced. 120 ticks (12 seconds at 10 ticks/s) covers frame polling + sync
-- + processing latency generously. Observations older than this are rejected
-- as bad_tick and not used as a route source.
local EXPERIMENTAL_SCAN=30
local UI_ROUTE_STALE_TICKS = 120
-- How long an issued build request may hold a deficit closed without any
-- observed build start. Generous: a queued build behind others can legitimately
-- take minutes, so this only catches requests the factory never picked up.
local ISSUE_EXPIRY_TICKS = 18000
-- How many IssueBuildFactory calls of one group are written to the log as
-- production_request/production_result lines. v183 orders every short type
-- of the squad in one pass, so the calls come several at a time; the bound
-- of 256 calls (v84..v182) is raised so that the same number of squads stays
-- visible in the log.
local PRODUCTION_LOG_CALLS = 1024
local function queueClean(baseline, u)
    if type(baseline) ~= 'table' then return false end
    local q = queue(u)
    if size(q) > size(baseline) then return false end
    local offset = size(baseline) - size(q)
    for i = 1, size(q) do
        local c, b = q[i], baseline[offset + i]
        if type(c) ~= 'table' or type(b) ~= 'table' then return false end
        if c.commandType ~= b.commandType then return false end
        if type(c.x) ~= 'number' or type(b.x) ~= 'number'
            or math.abs(c.x - b.x) >= 0.5 then return false end
        if type(c.z) ~= 'number' or type(b.z) ~= 'number'
            or math.abs(c.z - b.z) >= 0.5 then return false end
        if c.blueprintId ~= b.blueprintId then return false end
        if c.targetId ~= b.targetId then return false end
        if c.ID~=nil and b.ID~=nil and c.ID~=b.ID then return false end
    end
    return true
end
-- Two command-queue entries address the same place/entity.
local function sameCommand(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then return false end
    if a.commandType ~= b.commandType then return false end
    if type(a.x) ~= 'number' or type(b.x) ~= 'number'
        or math.abs(a.x - b.x) >= 0.5 then return false end
    if type(a.z) ~= 'number' or type(b.z) ~= 'number'
        or math.abs(a.z - b.z) >= 0.5 then return false end
    if a.blueprintId ~= b.blueprintId then return false end
    if a.targetId ~= b.targetId then return false end
    -- A differing observable ID is a reason for caution, not proof of who
    -- issued either command or that IDs are stable in every engine state.
    if a.ID~=nil and b.ID~=nil and a.ID~=b.ID then return false end
    return true
end

-- True when the live queue contains a command not explained by the inherited
-- snapshot. This can be a player order or an inherited route change; the
-- queue does not prove which. Prefer release over overwriting either.
--
-- v179 (owner's rule, 2026-12-29): «больше трёх очень быстрых кликов мув на
-- любую коорду -- это приказ игрока.  Всё равно мод так быстро не выдаёт
-- команды, а другие действия движка часто дают их реже, хоть и быстрее.  В
-- теч. 15 тиков 3 клика.»  The queue alone never told a player's order from the
-- engine's own (game_28341001: 227 `control_taken … was=type=10` on gunships
-- the player never ordered -- their auto-attack); the RHYTHM of the clicks
-- does.  The UI reports every click with its units (`orderHint kind= tick=`);
-- the third Move click within PLAYER_ORDER_WINDOW ticks on the same tracked
-- unit marks it `playerOrder`, and the keep pass releases it whatever Control
-- says.  One click is not an order: Control ON takes the unit back as v138
-- does -- but only PLAYER_ORDER_GRACE ticks after the last click, so a gesture
-- is never cut in the middle; a queue nobody clicked for is taken back at once.
local PLAYER_ORDER_CLICKS=3
local PLAYER_ORDER_WINDOW=15
local PLAYER_ORDER_GRACE=20
local PLAYER_ORDER_KINDS={Move=true,FormMove=true}
-- v181 (owner decision 2026-12-30): an attack-move or an attack is the player's
-- order at the first click. The mod never gives those to a held unit, and the
-- UI hook carries only the player's own clicks (ENGINE-RULES E-46), so one is
-- proof enough; counting it like a Move cost Salo 74 units (28342505, tick
-- 29047: one attack-move, `control_taken … was=type=35 … clicks=0`).
local PLAYER_ATTACK_KINDS={AggressiveMove=true,FormAggressiveMove=true,Attack=true,FormAttack=true}
-- Engine progression may consume the head (queue stays a baseline suffix) or,
-- for a looping Patrol, rotate it. Both leave only commands that were present
-- in the baseline. A player order introduces at least one command the baseline
-- never had (a Stop, a Move elsewhere, an Attack, a shift-queued extra), so the
-- test is: every live command must match a distinct baseline command.
-- After takeover the squad holds a unit by clearing its queue (empty = ours).
-- Any non-empty queue after takeover means the player issued a new order, so
-- the unit is released. Before takeover the baseline comparison decides.
local function queueIsOurMove(q, slotPos)
    if size(q) == 0 then return true end
    if size(q) ~= 1 then return false end
    local c = q[1]
    if type(c) ~= 'table' then return false end
    if c.commandType ~= 2 and c.commandType ~= 4 then return false end
    if not slotPos or type(c.x) ~= 'number' or type(c.z) ~= 'number' then return false end
    return math.abs(c.x - slotPos[1]) < 0.5 and math.abs(c.z - slotPos[3]) < 0.5
end
-- A single Move/FormMove whose target matches the exit-nudge rally position.
-- This prevents the foreign-queue check from mistaking our own helping Move
-- (issued to a stalled unit) for a player override and releasing the unit.
local function isOurNudgeMove(q, nudgePos)
    if not nudgePos then return false end
    if size(q) ~= 1 then return false end
    local c = q[1]
    if type(c) ~= 'table' then return false end
    if c.commandType ~= 2 and c.commandType ~= 4 then return false end
    if type(c.x) ~= 'number' or type(c.z) ~= 'number' then return false end
    return math.abs(c.x - nudgePos[1]) < 1 and math.abs(c.z - nudgePos[3]) < 1
end
-- v178: a forwarded pair carries our own formation Move towards its
-- experimental.  One Move/FormMove aimed near that point (or an empty queue,
-- once it stands there) is ours, not a player's order.
local function isOurForwardMove(q, forward)
    if type(forward)~='table' or type(forward.point)~='table' then return false end
    if size(q)==0 then return true end
    if size(q)~=1 then return false end
    if type(EXPERIMENTAL)~='table' or type(EXPERIMENTAL.IsForwardOrder)~='function' then return false end
    return EXPERIMENTAL.IsForwardOrder(q[1],forward.point)==true
end
local function playerOverride(baseline, u)
    if type(baseline) ~= 'table' then return false end
    local q = queue(u)
    if size(q) == 0 then return false end
    local used = {}
    for i = 1, size(q) do
        local c = q[i]
        local matched = false
        for j = 1, size(baseline) do
            if not used[j] and sameCommand(c, baseline[j]) then
                used[j] = true
                matched = true
                break
            end
        end
        if not matched then
            -- A changed Patrol can be a direct player order just as a changed
            -- Move can. We cannot prove its source, so release conservatively
            -- without clearing it. An inherited route edit may also be released.
            return true
        end
    end
    return false
end
-- Head of the live queue, or nil when the queue is empty/consumed.
-- Inheritance order is [move-off Move, rally Move?, Patrol tail...]; the tail
-- head means the approach is over and only the patrol remains.
local function queueHead(u)
    local q = queue(u)
    if size(q) == 0 then return nil end
    local c = q[1]
    if type(c) ~= 'table' then return false end
    return c.commandType
end
local function setBlocked(u, blocked)
    if not u or not u.SetBlockCommandQueue then return false end
    local ok = TUNING.ChainDiagnostics.Pcall(function() u:SetBlockCommandQueue(blocked) end)
    return ok
end
local function candidate(q)
    if type(q) ~= 'table' or size(q) == 0 or size(q) > 128 then return nil end
    local entries = 0
    for k in pairs(q) do
        if type(k) ~= 'number' or k < 1 or k > size(q) or math.floor(k) ~= k then return nil end
        entries = entries + 1
    end
    if entries ~= size(q) then return nil end
    local result, byType = {}, {}
    for _, c in ipairs(q) do
        if type(c) ~= 'table' or c.commandType ~= 7 or type(c.blueprintId) ~= 'string'
            or string.len(c.blueprintId) == 0 or string.len(c.blueprintId) > 64 then return nil end
        local entry = byType[c.blueprintId]
        if not entry then
            entry = {blueprint=c.blueprintId, count=0}
            byType[c.blueprintId] = entry
            table.insert(result, entry)
        end
        entry.count = entry.count + 1
    end
    if size(result)>12 then return nil end
    return result
end
local function checkedPoint(point)
    if type(point)~='table' or type(point[1])~='number' or type(point[3])~='number'
        or point[1]~=point[1] or point[3]~=point[3] then return nil end
    local bounds=ScenarioInfo and ScenarioInfo.size or {8192,8192}
    if point[1]<0 or point[3]<0 or point[1]>bounds[1] or point[3]>bounds[2] then return nil end
    return {point[1],math.max(GetTerrainHeight(point[1],point[3]),GetSurfaceHeight(point[1],point[3])),point[3]}
end
-- v124 (game_28302584 follow-up, owner design): landscape probe. A point is
-- water when the terrain lies below the water surface: a pure air unit will
-- not occupy it when land is nearby -- it lands on the shore instead (no
-- refuel on water), so the expected assembly point is unreachable as such.
-- The player's order is never moved and water rallies are never forbidden:
-- only the arrival acceptance gains a second, bounded look toward land.
local function landscapeIsWater(p)
    local ok,isW=D.Pcall(function()
        return GetSurfaceHeight(p[1],p[3])>GetTerrainHeight(p[1],p[3])
    end)
    if not ok then return nil end
    return isW
end
-- v194 (game_28361825: two naval squads on their sea trajectories never left
-- the rally, `trajectory_route_unfit point_dry:1 kind=water`). The trajectory
-- model takes one terrain source and calls a point wet below zero; v147 handed
-- it `GetTerrainHeight` -- but the FA heightmap is never negative: water is a
-- surface *above* the terrain (`GetSurfaceHeight`, engine/Sim.lua), exactly what
-- landscapeIsWater above and Grid.Fits use, and what FAF's own nav mesh reads
-- (lua/sim/NavGenerator.lua: depth = surface - terrain). So no trajectory point
-- was ever wet: a ship waited for good, a ground squad was never stopped by a
-- wet point and the panel counted `water 0` on every sea route.
--
-- The model keeps its contract (negative = under water): it is handed the
-- terrain relative to the water surface, `terrain - surface`, under water and
-- the terrain itself elsewhere. Without a surface reading (a harness, an older
-- client) the terrain alone answers, as before.
local function trajectoryTerrain(x,z)
    local ok,terrain=D.Pcall(GetTerrainHeight,x,z)
    if not ok or type(terrain)~='number' or terrain~=terrain then return 0 end
    local got,surface=D.Pcall(GetSurfaceHeight,x,z)
    if got and type(surface)=='number' and surface>terrain then return terrain-surface end
    return terrain
end
local function trajectoryEnv() return {Radius=0,Terrain=trajectoryTerrain} end
-- The heights behind a verdict, for the log: `x= z= terrain= surface=`.
local function trajectoryPointHeights(point)
    if type(point)~='table' then return '' end
    local okT,terrain=D.Pcall(GetTerrainHeight,point[1],point[3])
    local okS,surface=D.Pcall(GetSurfaceHeight,point[1],point[3])
    return ' x='..tostring(point[1])..' z='..tostring(point[3])
        ..' terrain='..(okT and tostring(terrain) or '?')
        ..' surface='..(okS and tostring(surface) or '?')
end
-- Nearest point to `target` whose landscape matches the rally side (the shore
-- an air unit actually lands on): an expanding search from the extreme point,
-- stopping at the first reachable-landscape point -- the point closest to the
-- landscape transition, per the owner's design. The search radius repeats the
-- ring expansion delta=|center->target| once more on top of the arrival
-- radius; the caller still bounds the final acceptance by the displacement
-- guard, so nothing here is unbounded.
local function shoreAnchorFor(target,center,arrivalRadius)
    local tw=landscapeIsWater(target)
    local cw=landscapeIsWater(center)
    if tw==nil or cw==nil or tw==cw then return nil end
    local delta=math.sqrt(distance(target,center))
    local bound=delta+arrivalRadius
    if bound<=0 then return nil end
    local r=2
    while r<=bound do
        for k=0,7 do
            local a=k*math.pi/4
            local cand=checkedPoint({target[1]+r*math.cos(a),target[2],target[3]+r*math.sin(a)})
            if cand and landscapeIsWater(cand)==cw then return cand end
        end
        r=r+2
    end
    return nil
end
-- Native queue positions may have meaningful height (including zero). Preserve
-- it when available; otherwise use the terrain/surface fallback in checkedPoint.
local function nativeRoutePoint(point)
    local p=checkedPoint(point)
    if not p then return nil end
    local y=point[2]
    if type(y)=='number' and y==y and math.abs(y)<8192 then p[2]=y end
    return p
end
-- A deterministic bounded hint cache, not a reservation or authority to
-- command sent units. Never use weak keys for decisions: Lua GC timing can
-- vary between clients. Eviction falls back to the normal, slower retry.
local departingHints,departureSlots={},{}
local departureCursor,departurePruneTick=0,-1
local MAX_DEPARTURE_HINTS=512
local DEPARTURE_HINT_TICKS=100
local function pruneDepartureHints(tick)
    if departurePruneTick==tick then return end
    departurePruneTick=tick
    for i=1,MAX_DEPARTURE_HINTS do
        local item=departureSlots[i]
        if item and tick>=item.expires then
            if departingHints[item.unit]==item then departingHints[item.unit]=nil end
            departureSlots[i]=nil
        end
    end
end
local function rememberDepartures(units,tick)
    pruneDepartureHints(tick)
    for _,u in ipairs(units) do
        departureCursor=math.mod(departureCursor,MAX_DEPARTURE_HINTS)+1
        local old=departureSlots[departureCursor]
        if old and departingHints[old.unit]==old then departingHints[old.unit]=nil end
        local hint={unit=u,expires=tick+DEPARTURE_HINT_TICKS}
        departureSlots[departureCursor]=hint; departingHints[u]=hint
    end
end
local queryTick,queryCount=-1,0
local runtimeOrdinal=0
local MAX_RALLY_QUERIES_PER_TICK=8
local MAX_RALLY_RESULT_UNITS=256
-- The group gathers exactly at the rally of its main factory. v127 removed the
-- silent shift to a "free" point nearby: occupied cells are skipped instead.
local function effectiveRally(g) return g.rally end
-- v103: identity of the gathering rally. A confirmed route and a dispatch
-- record are valid only while the rally they were read against is unchanged.
local function rallyKey(g)
    local r=effectiveRally(g)
    if type(r)~='table' or type(r[1])~='number' or type(r[3])~='number' then return nil end
    return string.format('%.1f,%.1f',r[1],r[3])
end
-- v101: one gathering area per group. Every producer's units approach and are
-- judged against the group's rally, whatever factory built them. Per-factory
-- rallies (v99/v100) split one squad over several points tens of units apart.
-- Units take distinct cells of one square grid (see Grid): nothing is herded
-- onto one coordinate.
local function factoryRally(g,producer)
    return effectiveRally(g)
end
local function assemblyLog(g,event,detail)
    if (g.assemblyLogCount or 0)>=1000 then
        if not g.assemblyLogCapped then
            g.assemblyLogCapped=true
            TUNING.ChainDiagnostics.Pcall(function() LOG('[PSG_ASSEMBLY] tick='..tostring(GetGameTick())
                ..' army='..tostring(g.army)..' runtime='..tostring(g.runtimeId)..' group='..tostring(g.id)..' event=diagnostic_limit') end)
        end
        if not TUNING.LOG_ESSENTIAL[event] or (g.assemblyLogEssential or 0)>=1000 then return end
        g.assemblyLogEssential=(g.assemblyLogEssential or 0)+1
    else
        g.assemblyLogCount=(g.assemblyLogCount or 0)+1
    end
    TUNING.ChainDiagnostics.Pcall(function()
        LOG('[PSG_ASSEMBLY] tick='..tostring(GetGameTick())..' army='..tostring(g.army)
            ..' runtime='..tostring(g.runtimeId)..' group='..tostring(g.id)..' revision='..tostring(g.revision)
            ..' batch='..tostring((g.sent or 0)+1)
            ..' event='..event..' '..(detail or ''))
    end)
end
-- v99: every buffer shrink reports its reason and count, so an unexplained drop
-- such as 11/20 -> 0/20 can be traced to a line in the player's log.
local function memberDropped(g,reason,count,detail)
    if (count or 0)>0 then assemblyLog(g,'member_dropped','reason='..tostring(reason)..' count='..tostring(count)
        ..(detail and (' '..detail) or '')) end
end
local function setUnits(g,kept,reason,detail)
    memberDropped(g,reason,size(g.units)-size(kept),detail)
    g.units=kept
end
-- v164: a finished unit the ledger does not claim used to be only a number in
-- `g.skipped`. That is exactly what made "45/50 -> 16/50" unreadable in the logs:
-- the count moved and nothing named itself. Every such object writes one line now,
-- bounded per group so a broken game cannot flood the log.
local function skipLog(g,reason,u,f)
    if (g.skipLogged or 0)>=20 then return end
    g.skipLogged=(g.skipLogged or 0)+1
    local function id(object)
        if not object then return '?' end
        local ok,value=TUNING.ChainDiagnostics.Pcall(function() return object:GetEntityId() end)
        return tostring(ok and value or '?')
    end
    assemblyLog(g,'unit_skipped','reason='..tostring(reason)..' unit='..id(u)..' factory='..id(f))
end
-- v164 (owner's rule, 2026-12-27: "в игре есть тэги под конкретные возможности
-- проходимости"): a refusal names the engine tags it was made from -- categories and
-- MotionType -- so the player can check the verdict against his own blueprint. The
-- mod keeps no table of blueprint ids for passability.
local function ClassTags(unit)
    local record
    if type(TRAJECTORY.Tags)=='function' and unit then
        local okBlueprint,blueprint=D.Pcall(function() return unit:GetBlueprint() end)
        if okBlueprint and blueprint then
            local okTags,tags=D.Pcall(TRAJECTORY.Tags,blueprint)
            if okTags then record=tags end
        end
    end
    if type(record)~='table' then return 'kind=none categories=none motion=none' end
    return 'kind='..tostring(record.kind or 'none')
        ..' categories='..tostring(record.categories or 'none')
        ..' motion='..tostring(record.motion or 'none')
        ..' conflict='..tostring(record.conflict==true)
end
-- v127: one square grid per group, centred on the rally of its main factory.
-- Every producer of the group shares it. Spacing follows FAF's own formation
-- numbers (lua/shared/formations/categorizeUnits.lua, commit f643861):
-- grid = max(footprint*fraction, footprint+absolute) of the median unit, and a
-- bigger unit takes ceil(footprint*separation/grid) cells per side.
-- Kept in one table: a single upvalue however many helpers it holds.
local Grid={
    LAND={fraction=2.75,absolute=2,separation=2.25},
    AIR={fraction=1.3,absolute=2,separation=1},
    NAVAL={fraction=1.75,absolute=4,separation=1.15},
    CHECK_TICKS=30,       -- how often structures around the grid are re-read
    OUTSIDE_RINGS=12,     -- overflow search depth, in cells around the square
    OUTSIDE_REACH=48,     -- and in map units, whichever is smaller
    STRUCTURE_MARGIN=32,  -- a structure's centre may lie outside the grid
    MIN_REACH=5,          -- arrival tolerance never drops below this
    LANDING_RINGS=15,     -- see Grid.LandingReach
    NOTE_LIMIT=200,
    noted=setmetatable({},{__mode='k'}), notes=0,
}
TUNING.Grid=Grid
function Grid.Number(v)
    if type(v)=='number' and v==v and math.abs(v)<1000000 then return v end
    return nil
end
-- The engine's own rule: an unset footprint side is the model size rounded up.
-- Zero in both is an exact answer ("takes no room"); nil means unreadable.
function Grid.Side(foot,model)
    foot=Grid.Number(foot); model=Grid.Number(model)
    if foot and foot>0 then return foot end
    if model and model>0 then return math.ceil(model) end
    if foot or model then return 0 end
    return nil
end
-- Movement class of a blueprint: spacing numbers, plane and required surface.
function Grid.Shape(id)
    local bp=type(__blueprints)=='table' and __blueprints[id]
    if type(bp)~='table' then bp={} end
    local hash=type(bp.CategoriesHash)=='table' and bp.CategoriesHash or {}
    local physics=type(bp.Physics)=='table' and bp.Physics or {}
    local foot=type(bp.Footprint)=='table' and bp.Footprint or {}
    local motion=physics.MotionType
    local side=math.max(Grid.Side(foot.SizeX,bp.SizeX) or 0,Grid.Side(foot.SizeZ,bp.SizeZ) or 0)
    -- The engine always fills a footprint; one cell is its own minimum.
    if side<1 then side=1 end
    if motion=='RULEUMT_Air' or (motion==nil and hash.AIR and not hash.LAND and not hash.NAVAL) then
        return {rule=Grid.AIR,name='air',plane='air',medium='centre',side=side}
    elseif motion=='RULEUMT_Water' or motion=='RULEUMT_SurfacingSub' or (motion==nil and hash.NAVAL) then
        return {rule=Grid.NAVAL,name='naval',plane='surface',medium='water',side=side}
    end
    return {rule=Grid.LAND,name='land',plane='surface',side=side,
        medium=(motion==nil or motion=='RULEUMT_Land') and 'land' or 'any'}
end
-- What the engine knows about one object: its box, or the exact reason why it
-- does not take room. The blueprint is read before the position on purpose: a
-- destroyed object answers GetPosition with 0,0,0.
function Grid.Obstacle(u)
    if isDeadObject(u) then return nil,'dead' end
    local ok,dead=TUNING.ChainDiagnostics.Pcall(function() return u.Dead end)
    if ok and dead==true then return nil,'dead' end
    local known,structure=TUNING.ChainDiagnostics.Pcall(function()
        -- The engine does not reserve ground for anything that can move.
        if EntityCategoryContains(categories.MOBILE,u) then return false end
        return EntityCategoryContains(categories.STRUCTURE,u) or EntityCategoryContains(categories.FACTORY,u)
    end)
    if not known then return nil,'dead' end
    if not structure then return nil,'mobile' end
    local okBp,bp=TUNING.ChainDiagnostics.Pcall(function() return u:GetBlueprint() end)
    if not okBp or type(bp)~='table' then return nil,'dead' end
    local okPos,pos=TUNING.ChainDiagnostics.Pcall(function() return u:GetPosition() end)
    if not okPos or type(pos)~='table' or not Grid.Number(pos[1]) or not Grid.Number(pos[3]) then
        return nil,'dead',bp
    end
    local physics=type(bp.Physics)=='table' and bp.Physics or {}
    local foot=type(bp.Footprint)=='table' and bp.Footprint or {}
    local function axis(centre,footSide,model,skirt,offset)
        local side=Grid.Side(footSide,model)
        skirt=Grid.Number(skirt)
        if not side and not skirt then return nil end
        -- SkirtSize = max(Skirt, Footprint), measured from the footprint corner.
        local full=math.max(skirt or 0,side or 0)
        if full<=0 then return 0 end
        local from=centre-(side or full)/2+(Grid.Number(offset) or 0)
        return full,from,from+full
    end
    local wide,x0,x1=axis(pos[1],foot.SizeX,bp.SizeX,physics.SkirtSizeX,physics.SkirtOffsetX)
    local deep,z0,z1=axis(pos[3],foot.SizeZ,bp.SizeZ,physics.SkirtSizeZ,physics.SkirtOffsetZ)
    if not wide or not deep then
        local okBox,low,high=TUNING.ChainDiagnostics.Pcall(function()
            local box=u:GetCollisionExtents()
            return box.Min,box.Max
        end)
        if okBox and type(low)=='table' and type(high)=='table' then
            x0,z0=Grid.Number(low.x or low[1]),Grid.Number(low.z or low[3])
            x1,z1=Grid.Number(high.x or high[1]),Grid.Number(high.z or high[3])
            if x0 and z0 and x1 and z1 then wide=x1-x0; deep=z1-z0 end
        end
    end
    if not wide or not deep then return nil,'size_unreadable',bp,pos end
    if wide<=0 or deep<=0 then return nil,'zero_area',bp,pos,wide,deep end
    return {x0,z0,x1,z1}
end
-- One line per skipped object per game, so the next log names the object
-- instead of repeating a bare "unknown". Lua fields only: a destroyed object
-- must not be asked anything through the engine.
function Grid.Note(g,u,reason,bp,pos,wide,deep)
    if reason=='mobile' or Grid.noted[u] or Grid.notes>=Grid.NOTE_LIMIT then return end
    Grid.noted[u]=true; Grid.notes=Grid.notes+1
    TUNING.ChainDiagnostics.Pcall(function()
        LOG('[PSG_ASSEMBLY] tick='..tostring(GetGameTick())..' army='..tostring(g.army)..' group='..tostring(g.id)
            ..' event=object_skipped reason='..reason..' unit='..tostring(u.EntityId)
            ..' bp='..tostring(bp and bp.BlueprintId)..' owner='..tostring(u.Army)
            ..' x='..tostring(pos and pos[1])..' z='..tostring(pos and pos[3])
            ..' size='..tostring(wide)..'x'..tostring(deep))
    end)
end
-- Structures in a rectangle. Nil means "not read now": the caller keeps what it
-- knew. An unreadable object removes nothing and never stops the assembly.
-- [DESYNC-FIX Z8][ИНВАРИАНТ] Порядок выдачи GetUnitsInRect не контрактен.
-- Здесь он безопасен: результат -- множество препятствий, которое Grid.Fits
-- читает как булев запрет («пересекает ли хоть одно»). НЕ добавлять выбор
-- элемента, min/max по расстоянию или ранжирование без сортировки по
-- EntityId. См. REPORT.md §4.5.
function Grid.Boxes(g,x0,z0,x1,z1)
    local tick=GetGameTick()
    if queryTick~=tick then queryTick=tick; queryCount=0 end
    if queryCount>=MAX_RALLY_QUERIES_PER_TICK then return nil,'query_budget' end
    queryCount=queryCount+1
    local ok,near=TUNING.ChainDiagnostics.Pcall(GetUnitsInRect,x0,z0,x1,z1)
    if not ok or (near~=nil and type(near)~='table') then return nil,'query_failed' end
    local boxes={}
    for i=1,math.min(size(near or {}),4096) do
        local u=near[i]
        if u~=nil then
            local box,reason,bp,pos,wide,deep=Grid.Obstacle(u)
            if box then table.insert(boxes,box) else Grid.Note(g,u,reason,bp,pos,wide,deep) end
        end
    end
    return boxes
end
function Grid.Bounds()
    local dims=ScenarioInfo and ScenarioInfo.size
    local map=ScenarioInfo and ScenarioInfo.MapData
    local area=(type(map)=='table' and map.PlayableRect) or (ScenarioInfo and ScenarioInfo.PlayableArea)
    if type(dims)~='table' or not Grid.Number(dims[1]) or not Grid.Number(dims[2]) then return nil end
    if type(area)~='table' then area={0,0,dims[1],dims[2]} end
    for i=1,4 do if not Grid.Number(area[i]) then area={0,0,dims[1],dims[2]}; break end end
    return {math.max(0,area[1]),math.max(0,area[2]),math.min(dims[1],area[3]),math.min(dims[2],area[4])}
end
-- Spacing and the ideal square of each plane, from the plan alone. No world
-- reads here: the caller needs the extent before it can ask about structures.
function Grid.Plan(template)
    local planes,order={},{}
    local seq=0
    for _,t in ipairs(template or {}) do
        local shape=Grid.Shape(t.blueprint)
        local p=planes[shape.plane]
        if not p then
            p={items={},kinds={},names={}}
            planes[shape.plane]=p; table.insert(order,shape.plane)
        end
        local kind=p.kinds[shape.name]
        if not kind then kind={rule=shape.rule,sides={},total=0}; p.kinds[shape.name]=kind; table.insert(p.names,shape.name) end
        for _=1,t.count do
            seq=seq+1
            table.insert(kind.sides,shape.side); kind.total=kind.total+1
            table.insert(p.items,{blueprint=t.blueprint,shape=shape,seq=seq})
        end
    end
    for _,plane in ipairs(order) do
        local p=planes[plane]
        for _,name in ipairs(p.names) do
            local kind=p.kinds[name]
            table.sort(kind.sides)
            -- Median footprint, as in FAF: a few small units must not squeeze
            -- a formation of big ones.
            local median=kind.sides[math.ceil(kind.total/2)]
            kind.step=math.max(median*kind.rule.fraction,median+kind.rule.absolute)
            if not p.step or kind.step<p.step then p.step=kind.step end
        end
        local area,widest=0,1
        for _,item in ipairs(p.items) do
            item.span=Grid.Span(p,item.shape)
            area=area+item.span*item.span; widest=math.max(widest,item.span)
        end
        table.sort(p.items,function(a,b)
            if a.span~=b.span then return a.span>b.span end
            return a.seq<b.seq
        end)
        p.cols=math.max(widest,math.ceil(math.sqrt(area)))
        p.rows=math.max(widest,math.ceil(area/p.cols))
        while not Grid.Pack(p) do
            if p.rows<p.cols then p.rows=p.rows+1 else p.cols=p.cols+1 end
        end
        p.halfX=p.cols*p.step/2; p.halfZ=p.rows*p.step/2
        p.rings=math.max(3,math.min(Grid.OUTSIDE_RINGS,math.ceil(Grid.OUTSIDE_REACH/p.step)))
    end
    return planes,order
end
function Grid.Span(p,shape)
    local span=math.ceil(shape.side*shape.rule.separation/p.step-0.001)
    local kind=p.kinds[shape.name]
    if kind and kind.step>p.step then span=math.max(span,math.ceil(kind.step/p.step-0.001)) end
    return math.max(1,span)
end
-- Row-major packing without the world, biggest first. False: does not fit.
function Grid.Pack(p)
    local used={}
    local span,from=nil,0
    for _,item in ipairs(p.items) do
        if item.span~=span then span=item.span; from=0 end
        local placed=false
        while from<p.cols*p.rows and not placed do
            local j=math.floor(from/p.cols); local i=from-j*p.cols
            local fits=i+span<=p.cols and j+span<=p.rows
            for dj=0,span-1 do
                if not fits then break end
                for di=0,span-1 do if used[(j+dj)*p.cols+i+di] then fits=false; break end end
            end
            if fits then
                for dj=0,span-1 do for di=0,span-1 do used[(j+dj)*p.cols+i+di]=true end end
                item.i=i; item.j=j; placed=true
            end
            from=from+1
        end
        if not placed then return false end
    end
    return true
end
function Grid.Cell(grid,p,i,j,span)
    return grid.x+(i+(span-1)/2-(p.cols-1)/2)*p.step, grid.z+(j+(span-1)/2-(p.rows-1)/2)*p.step
end
function Grid.CellKey(shape,x,z) return shape.name..string.format(':%.1f:%.1f',x,z) end
-- World limits of a cell: map edge, structures, and the unit's own surface.
function Grid.Fits(grid,shape,x,z)
    local half=shape.side/2
    local b=grid.bounds
    if b and (x-half<b[1] or z-half<b[2] or x+half>b[3] or z+half>b[4]) then return false end
    for _,box in ipairs(grid.boxes) do
        if x+half>box[1] and z+half>box[2] and x-half<box[3] and z-half<box[4] then return false end
    end
    if shape.medium~='any' then
        local wet=landscapeIsWater({x,0,z})
        if wet~=nil then
            if shape.medium=='land' and wet or shape.medium=='water' and not wet then return false end
            -- An idle aircraft does not settle on water next to land (v124):
            -- keep the whole air square on the side the player's rally is on.
            if shape.medium=='centre' and grid.wet~=nil and wet~=grid.wet then return false end
        end
    end
    return true
end
function Grid.Free(rt,g,grid,shape,plane,x,z,width)
    if grid.bad[Grid.CellKey(shape,x,z)] or not Grid.Fits(grid,shape,x,z) then return false end
    local function clash(slots)
        for _,s in ipairs(slots) do
            if s.plane==plane and not s.forced then
                local reach=(s.width+width)/2-0.01
                if math.abs(s.x-x)<reach and math.abs(s.z-z)<reach then return true end
            end
        end
        return false
    end
    if clash(grid.slots) then return false end
    -- v181 (owner decision 2026-12-30): a cell of another group that shares the
    -- rally is not an obstacle. Two units may stand in one cell -- the engine's
    -- own spacing leaves room between them -- and a unit that merely stands
    -- somewhere has never been one (Grid.Obstacle: structures only). Until v180
    -- the second group of a shared rally was pushed out of its square cell by
    -- cell and the panel said "no room"; only structures, water and the map
    -- edge push a cell out now.
    return true
end
-- Nearest free cell of the same lattice, counted from the rally.
-- `seen` belongs to one layout pass, where cells are only ever taken: equal
-- units continue the search instead of re-reading the same ground.
function Grid.Nearest(rt,g,grid,shape,plane,span,seen)
    local p=grid.planes[plane]
    if not p.around then
        p.around={}
        for j=-p.rings,p.rows-1+p.rings do
            for i=-p.rings,p.cols-1+p.rings do
                local x,z=Grid.Cell(grid,p,i,j,1)
                table.insert(p.around,{i=i,j=j,d=(x-grid.x)*(x-grid.x)+(z-grid.z)*(z-grid.z)})
            end
        end
        table.sort(p.around,function(a,b)
            if a.d~=b.d then return a.d<b.d end
            if a.j~=b.j then return a.j<b.j end
            return a.i<b.i
        end)
    end
    local kind=seen and shape.name..':'..tostring(shape.side)..':'..tostring(span)
    for n=(kind and seen[kind] or 1),size(p.around) do
        local c=p.around[n]
        if kind then seen[kind]=n+1 end
        local x,z=Grid.Cell(grid,p,c.i,c.j,span)
        if Grid.Free(rt,g,grid,shape,plane,x,z,span*p.step) then return x,z end
    end
    return nil
end
function Grid.Place(rt,g,grid,slot,seen)
    local x,z=Grid.Nearest(rt,g,grid,slot.shape,slot.plane,slot.span,seen)
    -- Nothing free in reach: aim at the rally itself and say so in the log.
    -- The unit still counts by position, so production is never frozen.
    slot.outside=true; slot.forced=x==nil
    slot.x=x or grid.x; slot.z=z or grid.z
    return slot
end
function Grid.Count(grid)
    local n=0
    for _,s in ipairs(grid.slots) do if s.outside and not s.extra then n=n+1 end end
    grid.outside=n
end
-- A tracked unit beyond the plan (reserved for the next squad): its own cell
-- next to the square. It is not reported as "no room".
function Grid.Extra(rt,g,blueprint)
    local grid=g.grid
    local shape=Grid.Shape(blueprint)
    if not grid.planes[shape.plane] then
        local planes=Grid.Plan({{blueprint=blueprint,count=1}})
        grid.planes[shape.plane]=planes[shape.plane]
    end
    local p=grid.planes[shape.plane]
    local span=Grid.Span(p,shape)
    local slot=Grid.Place(rt,g,grid,{blueprint=blueprint,shape=shape,plane=shape.plane,span=span,
        width=span*p.step,extra=true})
    table.insert(grid.slots,slot)
    return slot
end
function Grid.Reach(grid,slot)
    local p=slot.forced and grid.planes[slot.plane]
    -- No free cell: the units share one point and cannot all stand on it.
    if p then return math.max(Grid.MIN_REACH,p.halfX+p.step,p.halfZ+p.step) end
    return math.max(Grid.MIN_REACH,slot.width)
end
-- Arrival: inside the square with one cell of slack, or at the unit's own cell.
function Grid.At(g,e,pos)
    local grid,slot=g.grid,e.slot
    if not grid then return false end
    if slot then
        local reach=Grid.Reach(grid,slot)
        local dx,dz=pos[1]-slot.x,pos[3]-slot.z
        if dx*dx+dz*dz<=reach*reach then return true end
        if slot.outside then return false end
    end
    local p=grid.planes[slot and slot.plane or Grid.Shape(e.blueprint).plane]
    return p~=nil and math.abs(pos[1]-grid.x)<=p.halfX+p.step and math.abs(pos[3]-grid.z)<=p.halfZ+p.step
end
-- v128: how far from its cell the engine may put an idle aircraft down. With an
-- empty queue it looks for free dry ground in square rings around the target:
-- a ring every 2 footprint sides, at most 900 candidates, which is 15 rings
-- (Unit::PrepareMove, faf-re reconstruction b0bf0d6). Without Air.AutoLandTime
-- the unit never lands by itself, so it has no reason to leave its cell.
function Grid.LandingReach(e)
    local bp=type(__blueprints)=='table' and __blueprints[e.blueprint]
    local air=type(bp)=='table' and type(bp.Air)=='table' and bp.Air or {}
    if (Grid.Number(air.AutoLandTime) or 0)<0.1 then return 0 end
    local shape=Grid.Shape(e.blueprint)
    if shape.plane~='air' then return 0 end
    return 2*shape.side*Grid.LANDING_RINGS
end
function Grid.InLanding(e,pos,point)
    local reach=Grid.LandingReach(e)
    if reach<=0 or not point then return false end
    reach=reach+math.max(Grid.MIN_REACH,e.arrivalRadius or 0)
    return math.abs(pos[1]-point[1])<=reach and math.abs(pos[3]-point[3])<=reach
end
-- An arrived aircraft that the engine then put down beside its cell is still
-- in place: another order would only make it take off and land there again.
function Grid.Holds(g,e,pos)
    if Grid.At(g,e,pos) then return true end
    return e.staged==true and e.landed~=nil and e.slot~=nil
        and Grid.InLanding(e,pos,{e.slot.x,0,e.slot.z})
end
-- Called for an arrived unit with an empty queue. True: it is where the engine
-- may have landed it. The spot is logged once, when the aircraft stands still.
function Grid.Landed(g,e,pos,point)
    if Grid.At(g,e,pos) then e.landed=nil; return false end
    if not Grid.InLanding(e,pos,point) then return false end
    local at=e.landed
    if not at or math.abs(at.x-pos[1])>0.5 or math.abs(at.z-pos[3])>0.5 then
        e.landed={x=pos[1],z=pos[3]}
    elseif not at.logged then
        at.logged=true
        local ok,id=TUNING.ChainDiagnostics.Pcall(function() return e.object:GetEntityId() end)
        local dx,dz=pos[1]-point[1],pos[3]-point[3]
        assemblyLog(g,'landed_aside','unit='..(ok and tostring(id) or '?')..' bp='..tostring(e.blueprint)
            ..string.format(' x=%.1f z=%.1f cell_x=%.1f cell_z=%.1f distance=%.1f',
                pos[1],pos[3],point[1],point[3],math.sqrt(dx*dx+dz*dz))
            ..' reach='..tostring(Grid.LandingReach(e))..' cell_water='..tostring(landscapeIsWater(point)))
    end
    return true
end
-- Give the unit back to the ordinary staging pass. Only our own leftover Move
-- is cleared; a queue holding anything else belongs to the player.
function Grid.Requeue(g,e)
    local u=e.object
    if e.stage then
        local ok,q=TUNING.ChainDiagnostics.Pcall(queue,u)
        if not ok or not queueIsOurMove(q,e.stage.target) then return false end
        if size(q)>0 then IssueClearCommands({u}) end
        e.stage=nil
    end
    e.landed=nil
    e.ringArrival=nil
    e.staged=false; e.phase='held'; e.heldTick=GetGameTick(); e.commanded=true
    return true
end
function Methods:RefreshGrid(g)
    if not g.rally then g.grid=nil; return end
    local tick=GetGameTick()
    local parts={string.format('%.1f:%.1f:%d',g.rally[1],g.rally[3],g.sent or 0)}
    for _,t in ipairs(g.template or {}) do table.insert(parts,tostring(t.blueprint)..'='..tostring(t.count)) end
    local key=table.concat(parts,'|')
    local old=g.grid
    if old and old.key==key and tick>=old.checked and tick-old.checked<Grid.CHECK_TICKS then return end
    if old and old.key==key then
        local boxes=Grid.Boxes(g,old.area[1],old.area[2],old.area[3],old.area[4])
        if not boxes then return end
        old.checked=tick; old.boxes=boxes
        -- A new structure takes away cells, never the assembly: only the slots
        -- it covers move, everybody else keeps the cell they already have.
        local moved,seen=0,{}
        for _,s in ipairs(old.slots) do
            if not s.forced and not Grid.Fits(old,s.shape,s.x,s.z) then
                s.forced=true
                local e=s.entry
                Grid.Place(self,g,old,s,seen); moved=moved+1
                if e and rawequal(e.slot,s) then Grid.Requeue(g,e) end
            end
        end
        if moved>0 then
            Grid.Count(old)
            assemblyLog(g,'grid_blocked','cells='..tostring(moved)..' outside='..tostring(old.outside)
                ..' structures='..tostring(size(boxes)))
        end
        return
    end
    local planes,order=Grid.Plan(g.template)
    local reachX,reachZ=0,0
    for _,plane in ipairs(order) do
        local p=planes[plane]
        reachX=math.max(reachX,p.halfX+p.rings*p.step); reachZ=math.max(reachZ,p.halfZ+p.rings*p.step)
    end
    reachX=reachX+Grid.STRUCTURE_MARGIN; reachZ=reachZ+Grid.STRUCTURE_MARGIN
    local area={g.rally[1]-reachX,g.rally[3]-reachZ,g.rally[1]+reachX,g.rally[3]+reachZ}
    local boxes,why=Grid.Boxes(g,area[1],area[2],area[3],area[4])
    if not boxes and why=='query_budget' then
        -- Next tick. A grid of another rally or plan must not be used meanwhile.
        if old and (old.x~=g.rally[1] or old.z~=g.rally[3]) then old.stale=true end
        return
    end
    local grid={key=key,x=g.rally[1],z=g.rally[3],planes=planes,slots={},bad={},area=area,checked=tick,
        boxes=boxes or {},bounds=Grid.Bounds(),wet=landscapeIsWater(g.rally)}
    for _,plane in ipairs(order) do
        local p=planes[plane]
        local waiting={}
        for _,item in ipairs(p.items) do
            local x,z=Grid.Cell(grid,p,item.i,item.j,item.span)
            local slot={blueprint=item.blueprint,shape=item.shape,plane=plane,span=item.span,
                width=item.span*p.step,x=x,z=z}
            if Grid.Free(self,g,grid,item.shape,plane,x,z,slot.width) then table.insert(grid.slots,slot)
            else table.insert(waiting,slot) end
        end
        local seen={}
        for _,slot in ipairs(waiting) do table.insert(grid.slots,Grid.Place(self,g,grid,slot,seen)) end
    end
    Grid.Count(grid)
    g.grid=grid
    local forced=0
    for _,s in ipairs(grid.slots) do if s.forced then forced=forced+1 end end
    local text={}
    for _,plane in ipairs(order) do
        local p=planes[plane]
        table.insert(text,plane..'='..tostring(p.cols)..'x'..tostring(p.rows)..'@'..string.format('%.1f',p.step))
    end
    assemblyLog(g,'grid_layout','x='..tostring(grid.x)..' z='..tostring(grid.z)..' '..table.concat(text,' ')
        ..' slots='..tostring(size(grid.slots))..' outside='..tostring(grid.outside)..' no_cell='..tostring(forced)
        ..' structures='..tostring(size(grid.boxes))..(boxes and '' or ' read='..tostring(why)))
    -- Carry the tracked units over. Whoever already stands in the new square
    -- stays; the others get exactly one new order from the staging pass.
    local kept,moving=0,0
    local sameRally=old and old.x==grid.x and old.z==grid.z
    for _,e in ipairs(g.units) do
        local had=e.slot
        e.slot=nil; e.tried=nil
        if had and (e.staged or e.stage) then
            local at=e.stage and e.stage.target
            if not at then at=position(e.object) end
            local s=Grid.Pick(g,e,at,true)
            if s then e.slot=s end
            local stays=s and (e.staged and (Grid.At(g,e,at) or sameRally and Grid.Holds(g,e,at))
                or e.stage and math.abs(s.x-at[1])<0.5 and math.abs(s.z-at[3])<0.5)
            if stays then
                s.entry=e; e.arrivalPoint={s.x,at[2],s.z}; kept=kept+1
                if e.stage then e.stage.center=self:Copy(g.rally) end
            else
                e.slot=nil
                if Grid.Requeue(g,e) then moving=moving+1 end
            end
        end
    end
    if kept+moving>0 then assemblyLog(g,'grid_carried','kept='..tostring(kept)..' reordered='..tostring(moving)) end
end
-- Free cell for a unit. Newcomers fill the far side first, so later units do
-- not have to push through the ones already standing; `near` takes the closest.
function Grid.Pick(g,e,pos,near)
    local best,bestScore
    for _,s in ipairs(g.grid.slots) do
        if s.blueprint==e.blueprint and not s.entry and not (e.tried and e.tried[s]) then
            local score=(s.x-pos[1])*(s.x-pos[1])+(s.z-pos[3])*(s.z-pos[3])
            if not near then score=-score end
            if s.outside then score=score+1e9 end
            if s.forced then score=score+1e9 end
            if not best or score<bestScore then best=s; bestScore=score end
        end
    end
    return best
end
-- Can this unit get to the point? Aircraft always can. Nil: no budget left in
-- this tick. A native error is reported, never read as "reachable".
function Methods:CellReachable(g,u,point)
    if EntityCategoryContains(categories.AIR,u) and not EntityCategoryContains(categories.LAND,u)
        and not EntityCategoryContains(categories.NAVAL,u) then return true end
    if (self.pathBudget or 0)<=0 then return nil,'path_pending' end
    self.pathBudget=self.pathBudget-1
    local ok,result=TUNING.ChainDiagnostics.Pcall(function() return u:CanPathTo({point[1],point[2],point[3]}) end)
    if not ok or type(result)~='boolean' then return false,'path_unavailable' end
    return result,not result and 'path_unreachable' or nil
end
-- One permanent cell per unit. Returns the slot, or nil and a reason.
function Methods:AssignCell(g,e,pos)
    local grid=g.grid
    local slot=e.slot
    if not slot then
        local p=grid.planes[Grid.Shape(e.blueprint).plane]
        local inside=p and math.abs(pos[1]-grid.x)<=p.halfX+p.step and math.abs(pos[3]-grid.z)<=p.halfZ+p.step
        slot=Grid.Pick(g,e,pos,inside)
        if not slot and e.tried then e.tried=nil; slot=Grid.Pick(g,e,pos,inside) end
        if not slot then slot=Grid.Extra(self,g,e.blueprint) end
        slot.entry=e; e.slot=slot
    end
    for _=1,3 do
        local dx,dz=pos[1]-slot.x,pos[3]-slot.z
        if dx*dx+dz*dz<=slot.width*slot.width/4 then return slot end -- already standing on it
        local point=checkedPoint({slot.x,0,slot.z})
        if not point then return nil,'height_unknown' end
        local ok,why=self:CellReachable(g,e.object,point)
        if ok then return slot,point end
        if ok==nil or why~='path_unreachable' or slot.forced then
            if ok~=nil then slot.entry=nil; e.slot=nil end
            return nil,why
        end
        -- Is it the cell or the unit? A cell nobody can enter is replaced by
        -- the next nearest one; a stuck unit must not use up other cells.
        local centre=self:CellReachable(g,e.object,g.rally)
        if centre~=true then
            if centre==false then
                e.tried=e.tried or {}; e.tried[slot]=true
                slot.entry=nil; e.slot=nil
            end
            return nil,centre==nil and 'path_pending' or why
        end
        grid.bad[Grid.CellKey(slot.shape,slot.x,slot.z)]=true
        slot.forced=true
        Grid.Place(self,g,grid,slot); Grid.Count(grid)
    end
    return nil,'path_pending'
end
-- Send held units to their cells. Every producer of the group is served in the
-- same pass; a unit gets one Move and keeps its cell until it departs.
function Methods:StageFactoryExit(g)
    if g.root and not rootOwned(g,g.army) then return end
    local tick=GetGameTick()
    local grid=g.grid
    if not g.rally or g.paused or not grid or grid.stale then return end
    if g.lastStageAttempt and tick-g.lastStageAttempt<TUNING.STAGE_INTERVAL then return end
    if g.root and size(g.factories)==0 then return end
    self:RecheckReservedWaits(g)
    -- Free the cells of units that left the buffer.
    local tracked={}
    for _,e in ipairs(g.units) do tracked[e]=true end
    for _,s in ipairs(grid.slots) do
        if s.entry and (not tracked[s.entry] or not rawequal(s.entry.slot,s)) then s.entry=nil end
    end
    -- Reserve the current composition across all producers, so surplus units
    -- are not commanded while the squad already has enough members.
    local needed={}
    for bp,n in pairs(g.required) do needed[bp]=n end
    for _,e in ipairs(g.units) do
        -- v177: a unit held for the wave stands in a squad that is already
        -- full; it takes no place of the squad forming now.
        if needed[e.blueprint] and (e.staged or e.stage) and not e.wave then
            needed[e.blueprint]=math.max(0,needed[e.blueprint]-1)
        end
    end
    local influence=self:InfluenceEnabled()
    local batch,cells={},{}
    local held,busy,noQuota,waiting=0,0,0,nil
    for _,e in ipairs(g.units) do
        -- v178: a unit sent towards the experimental with its pair has left the
        -- buffer for good; it gets no cell again.
        if e.phase=='held' and not e.staged and not e.stage and e.heldTick and not e.forward then
            held=held+1
            -- A reserve wait is a hard movement gate, not only a UI text.
            local wanted=not e.reserveWait and ((needed[e.blueprint] or 0)>0 or (influence and e.reservedNext==true))
            if not wanted then noQuota=noQuota+1
            elseif e.stageRetryAt and tick<e.stageRetryAt then waiting=waiting or 'retry_pending'
            elseif size(queue(e.object))>0 then busy=busy+1
            else
                local pos=position(e.object)
                local slot,result=self:AssignCell(g,e,pos)
                if slot then
                    needed[e.blueprint]=math.max(0,(needed[e.blueprint] or 0)-1)
                    e.pathFails=nil; e.stageRetryAt=nil
                    e.arrivalRadius=slot.width
                    if result then
                        e.lastTarget=result; e.arrivalPoint=result
                        table.insert(batch,e)
                    else
                        -- It already stands on its cell: no order at all.
                        e.staged=true; e.lastTarget=nil; e.arrivalPoint={slot.x,pos[2],slot.z}
                        local idOk,id=TUNING.ChainDiagnostics.Pcall(function() return e.object:GetEntityId() end)
                        assemblyLog(g,'rally_observed','unit='..(idOk and tostring(id) or '?')..' source=at_cell'
                            ..' exit_to_observed='..(e.exitObservedTick and tostring(math.max(0,tick-e.exitObservedTick)) or 'unknown'))
                    end
                    if size(batch)>=TUNING.PATH_CHECKS_PER_TICK then break end
                else
                    waiting=result or 'path_pending'
                    if waiting=='path_pending' then break end
                    -- Name the culprit (game_28301389) and escalate once.
                    e.pathFails=(e.pathFails or 0)+1; e.stageRetryAt=tick+30
                    local idOk,id=TUNING.ChainDiagnostics.Pcall(function() return e.object:GetEntityId() end)
                    local detail='unit='..(idOk and tostring(id) or '?')..' x='..tostring(pos[1])..' z='..tostring(pos[3])
                        ..' fails='..tostring(e.pathFails)
                    if e.pathFails==TUNING.PATH_UNREACHABLE_LIMIT then
                        assemblyLog(g,'rally_unreachable',detail)
                        WARN('[PSG_PLAYTEST] group='..tostring(g.id)..' event=rally_unreachable '..detail)
                    elseif e.pathFails<TUNING.PATH_UNREACHABLE_LIMIT then
                        assemblyLog(g,'approach_wait','reason='..tostring(waiting)..' '..detail)
                    end
                end
            end
        end
    end
    g.lastStageAttempt=tick
    if size(batch)==0 then
        if held>0 and (not g.lastNoStageLog or tick-g.lastNoStageLog>=100) then
            g.lastNoStageLog=tick
            assemblyLog(g,'stage_none','held='..tostring(held)..' queue_nonempty='..tostring(busy)
                ..' no_quota='..tostring(noQuota)..' waiting='..tostring(waiting))
        end
        return
    end
    g.approachAttempt=(g.approachAttempt or 0)+1
    local attempt=g.approachAttempt
    for _,e in ipairs(batch) do
        local u,target=e.object,e.lastTarget
        e.phase='staging'; e.landed=nil; e.ringArrival=nil
        local shore,delta=nil,0
        if e.slot.shape.plane=='air' then
            -- Only the no-room fallback can end up across a shoreline (v124).
            delta=math.sqrt(distance(target,g.rally))
            shore=shoreAnchorFor(target,g.rally,Grid.Reach(grid,e.slot))
        end
        e.stage={target=target,started=tick,radius=Grid.Reach(grid,e.slot),baseline=nil,attempt=attempt,
            progressAt=tick,progressPos=position(u),center=self:Copy(g.rally),shore=shore,delta=delta}
        local issued,issueError=TUNING.ChainDiagnostics.Pcall(IssueMove,{u},target)
        if not issued then
            assemblyLog(g,'approach_failed','attempt='..tostring(attempt)..' result=unknown_partial')
            error(issueError)
        end
        e.stage.baseline=captureBaseline(u)
        local idOk,id=TUNING.ChainDiagnostics.Pcall(function() return u:GetEntityId() end)
        table.insert(cells,(idOk and tostring(id) or '?')..string.format(':%.1f:%.1f',target[1],target[3])
            ..(e.slot.outside and ':outside' or '')
            ..(e.exitObservedTick and ':after='..tostring(math.max(0,tick-e.exitObservedTick)) or ''))
    end
    assemblyLog(g,'approach_issued','attempt='..tostring(attempt)..' units='..tostring(size(batch))
        ..' rally_x='..tostring(g.rally[1])..' rally_z='..tostring(g.rally[3])..' cells='..table.concat(cells,','))
end
-- The rally moved: the squad moves with it. Nothing is dropped, so nothing has
-- to be protected from a blind refill; RefreshGrid issues one order per unit.
function Methods:MoveAssembly(g,point,event)
    g.rally=point; g.rallyScan=nil
    for _,e in ipairs(g.units or {}) do e.ringArrival=nil end
    if size(g.units)>0 then
        assemblyLog(g,'rally_moved','source='..event..' units='..tostring(size(g.units))
            ..' x='..tostring(point[1])..' z='..tostring(point[3]))
    end
    self:Trace(g,event,g.root)
end
-- v127: aircraft built inside a carrier or the Czar. FAF keeps a finished plane
-- inside unless the ship's AutoDeploy switch is on, and reads that switch once,
-- right after this build callback, in the same tick
-- (lua/defaultcomponents.lua OnStopBuildWithStorage, commit f643861). So the
-- switch is held on for one tick, only for a unit this group ordered, and the
-- player's own setting is put back on the next tick. Returns the ship.
function Methods:CarrierDeploy(g,f,u)
    local found,ship,toggles=TUNING.ChainDiagnostics.Pcall(function()
        local parent=f.Parent
        if not parent or not own(parent,g.army) or not EntityCategoryContains(categories.AIR,u) then return nil end
        local bp=parent:GetBlueprint()
        return parent,bp and bp.General and bp.General.StatToggles
    end)
    if not found or not ship or type(toggles)~='table' or toggles.AutoDeploy==nil then return nil end
    self.carrierDeploy=self.carrierDeploy or {}
    if self.carrierDeploy[ship] then return ship end
    local ok,value=TUNING.ChainDiagnostics.Pcall(function() return ship:GetStat('AutoDeploy',0).Value end)
    if not ok or type(value)~='number' then
        assemblyLog(g,'carrier_switch_unreadable','unit='..tostring(u.EntityId))
        return ship
    end
    if value==1 then return ship end
    local set=TUNING.ChainDiagnostics.Pcall(function() ship:UpdateStat('AutoDeploy',1) end)
    assemblyLog(g,'carrier_deploy','unit='..tostring(u.EntityId)..' ship='..tostring(ship.EntityId)..' ok='..tostring(set))
    if not set then return ship end
    self.carrierDeploy[ship]=true
    local rt,army=self,g.army
    ForkThread(function()
        WaitTicks(1)
        rt.carrierDeploy[ship]=nil
        TUNING.ChainDiagnostics.Pcall(function()
            -- Already off again: the player switched it, keep that choice.
            if own(ship,army) and ship:GetStat('AutoDeploy',0).Value==1 then ship:UpdateStat('AutoDeploy',value) end
        end)
    end)
    return ship
end
-- Fallback: our plane is still inside. The native order selects by type, so it
-- is used only when every plane of that type in the hold is ours; otherwise the
-- panel asks the player to unload. GetCargo skips planes that are refuelling.
function Methods:CarrierRecover(g,e,u)
    local tick=GetGameTick()
    if tick-e.tick<30 or (e.carrierRetryAt and tick<e.carrierRetryAt) then return end
    e.carrierRetryAt=tick+100
    e.carrierTries=(e.carrierTries or 0)+1
    local ship=e.carrier
    local ok,mine,mixed,idle,pos=TUNING.ChainDiagnostics.Pcall(function()
        if not own(ship,g.army) then return false end
        local tracked={}
        for _,other in ipairs(self.groups) do
            for _,entry in ipairs(other.units or {}) do tracked[entry.object]=true end
        end
        local inside,foreign=false,false
        for _,cargo in ipairs(ship:GetCargo() or {}) do
            if rawequal(cargo,u) then inside=true end
            if cargo:GetBlueprint().BlueprintId==e.blueprint and not tracked[cargo] then foreign=true end
        end
        return inside,foreign,size(queue(ship))==0,position(ship)
    end)
    local category=categories[e.blueprint]
    if ok and mine and not mixed and idle and category and e.carrierTries<=3 and callable(IssueTransportUnloadSpecific) then
        TUNING.ChainDiagnostics.Pcall(IssueTransportUnloadSpecific,{ship},category,pos)
        assemblyLog(g,'carrier_unload','unit='..tostring(u:GetEntityId())..' try='..tostring(e.carrierTries))
    elseif not e.carrierHint then
        e.carrierHint=true
        assemblyLog(g,'carrier_manual','unit='..tostring(u:GetEntityId())..' inside='..tostring(ok and mine)
            ..' foreign_same_type='..tostring(ok and mixed)..' ship_idle='..tostring(ok and idle))
    end
end
-- How many build orders the main factory and its helpers still hold. An order
-- stays in that count until its unit is finished (game_28306922), so this is an
-- exact answer where v126 could only wait for a timer. Nil: not readable.
-- `issued` narrows the count to the types this group has asked for.
function Methods:NativeOrders(g,issued,rootOnly)
    local total=0
    for _,rec in ipairs(g.factories or {}) do
        local f=rec.object
        -- A factory still waiting to help carries out its own orders, not ours.
        if own(f,g.army) and not rec.joining and not rec.standby and (not rootOnly or rawequal(f,g.root)) then
            if not callable(f.GetNumBuildOrders) then return nil end
            local function count(category)
                local ok,n=TUNING.ChainDiagnostics.Pcall(function() return f:GetNumBuildOrders(category) end)
                if ok and type(n)=='number' and n==n and n>=0 then return n end
                return nil
            end
            local all=count(categories.ALLUNITS)
            if not all then return nil end
            if all>0 and issued then
                local narrowed=0
                for bp,n in pairs(issued) do
                    if n>0 then
                        local ok,category=TUNING.ChainDiagnostics.Pcall(function() return categories[bp] end)
                        local found=ok and category and count(category)
                        if not found then narrowed=nil; break end
                        narrowed=narrowed+found
                    end
                end
                if narrowed then all=narrowed end
            end
            total=total+all
        end
    end
    return total
end
-- Resolve a production latch by the factory's own queue instead of by time.
-- An order that is still queued is alive; an order that is gone while nothing
-- is being built, seen twice, was not carried out and is a plain deficit.
-- A native call that raised an error stays latched as before, and so does a
-- factory that dropped three requests in a row without starting anything.
local DROPPED_BACKOFF_TICKS=300
function Methods:SettleByQueue(g,p)
    local cause=p.blocked
    -- v131: a protective latch waits for a quiet ledger, so an order the factory no
    -- longer holds kept it for the rest of the game (28311373, army 4 group 3).
    local latch=p.protectiveLatch and p.protectiveLatch.cause==cause
    if cause~='unknown_result' and cause~='unattributed_build' and not latch or p.unknownNativeIssue or p.waiting then
        p.quietQueue=nil; return
    end
    local tick=GetGameTick()
    local pending,building=0,false
    for _,n in pairs(p.issued) do if n>0 then pending=pending+n end end
    if latch and pending==0 then p.quietQueue=nil; return end
    -- v181: an unattributed build waits for the main factory's queue alone; a
    -- helper's own queue is the player's business (see Install.onStart).
    local rootOnly=cause=='unattributed_build'
    for unit in pairs(p.active) do
        if not productionObjectLost(unit,g.army)
            and not (rootOnly and p.activeProducer and p.activeProducer[unit]~=nil and not rawequal(p.activeProducer[unit],g.root)) then
            building=true
        end
    end
    for _,rec in ipairs(g.factories or {}) do
        if (rec.pending or rec.upgradePending or rec.upgradeWaiting) and (not rootOnly or rawequal(rec.object,g.root)) then building=true end
    end
    local orders=self:NativeOrders(g,cause=='unknown_result' and pending>0 and p.issued or nil,rootOnly)
    if orders==nil then p.quietQueue=nil; return end
    if cause=='unknown_result' and pending>0 and orders>0 then
        for bp,n in pairs(p.issued) do
            if n>0 then
                p.unmatchedAt=p.unmatchedAt or {}; p.unmatchedAt[bp]=tick
                p.issuedAt=p.issuedAt or {}; p.issuedAt[bp]=tick
            end
        end
        p.quietQueue=nil; p.blocked=nil; p.status='waiting_queue'
        assemblyLog(g,'production_order_alive','orders='..tostring(orders)..' pending='..tostring(pending))
        return
    end
    if building or orders>0 then p.quietQueue=nil; return end
    local seen=p.quietQueue
    if not seen or seen.cause~=cause or tick<seen.tick then p.quietQueue={cause=cause,tick=tick}; return end
    if tick-seen.tick<10 then return end
    if pending>0 then
        -- Orders that never started while the queue went quiet: the factory
        -- drops them. v181 (owner decision 2026-12-30, "never stop"): after
        -- three such settles the group is not frozen for the match; it tries
        -- again once per DROPPED_BACKOFF_TICKS of quiet queue, and says so.
        if (p.droppedRequests or 0)>=3 then
            if tick-seen.tick<DROPPED_BACKOFF_TICKS then return end
            assemblyLog(g,'production_dropped_retry','cause='..cause..' dropped='..tostring(p.droppedRequests)
                ..' pending='..tostring(pending))
        end
        p.droppedRequests=(p.droppedRequests or 0)+1
    end
    p.issued={}; p.issuedAt={}; p.issuedSince=nil; p.unmatchedAt=nil; p.handlelessPending={}
    p.quietQueue=nil
    -- The latch itself is lifted by RecheckProtectiveLatch, which reads its condition.
    if not latch then p.blocked=nil; p.status='ready' end
    assemblyLog(g,'production_settled','cause='..cause..' not_built='..tostring(pending))
end
-- Assigned after the shared safety registry is initialized at module load.
-- Exposed for the test harness: it pins the engine-accurate idle probe.
Runtime.UnitIdle = unitIdle
local registerIdleRuntime
-- The service creates one runtime per Human army.  Keep that identity from the
-- first snapshot: trajectory session markers and experimental scans use it even
-- before a factory group has been configured.
function Runtime.New(army)
    runtimeOrdinal=runtimeOrdinal+1
    local rt=setmetatable({army=army,groups={}, bindings={}, current={}, nextId=0, productionLocks={},
        influenceMode='green',influenceRevision=0,
        controlOn=true,controlRevision=0,
        possibleUpgradeLocks={}, -- retain uncertainty until explicit resolution
        retiredGroup={enabled=false}, runtimeId=runtimeOrdinal,
        seen=setmetatable({}, {__mode='k'})}, Methods)
    registerIdleRuntime(rt)
    return rt
end
function Methods:Trace(g,event,u)
    g.trace=(g.trace or 0)+1
    if g.trace>2000 then return end
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=' .. event
        .. ' unit=' .. tostring(u and u:GetEntityId() or 'none'))
end
-- Diagnostics only. Never allow a failed native read or logging failure to
-- interrupt the build callback. Limit event snapshots and queue detail.
local function diagnosticScalar(v)
    if type(v)=='number' and v==v and math.abs(v)<1e12 then return tostring(v) end
    if type(v)=='string' then return string.sub(string.gsub(v,'[^%w_%-]','?'),1,48) end
    return '?'
end
local function diagnosticId(u)
    if isDeadObject(u) or type(u)=='table' and u.Dead==true then return '<dead>' end
    -- Do not call GetEntityId on a handle which the engine has already
    -- destroyed.  BeenDestroyed is the liveness query used by the pin code;
    -- keep it optional for older clients and small mock units.
    if type(u)=='table' and (type(u.BeenDestroyed)=='function' or type(u.BeenDestroyed)=='cfunction') then
        local okDead,destroyed=TUNING.ChainDiagnostics.Pcall(function() return u:BeenDestroyed() end)
        if not okDead or destroyed==true then
            if u~=nil then markDeadObject(u) end
            return '<dead>'
        end
    end
    local ok,id=TUNING.ChainDiagnostics.Pcall(function() return u and u:GetEntityId() end)
    if not ok and u~=nil then markDeadObject(u) end
    return ok and diagnosticScalar(id) or '<dead>'
end
function Methods:UpgradeDiagnostic(g,phase,f,other,pending)
    g.upgradeDiagnostics=(g.upgradeDiagnostics or 0)+1
    if g.upgradeDiagnostics>100 then return end
    TUNING.ChainDiagnostics.Pcall(function()
        local prefix='[PSG_UPGRADE] tick='..tostring(GetGameTick())..' group='..tostring(g.id)
            ..' phase='..phase..' factory='..diagnosticId(f)..' other='..diagnosticId(other)
            ..' previous_pending='..diagnosticId(pending)..' root='..diagnosticId(g.root)
        local okN,n=TUNING.ChainDiagnostics.Pcall(function() return f:GetNumBuildOrders(categories.ALLUNITS) end)
        local okF,focus=TUNING.ChainDiagnostics.Pcall(function() return f:GetFocusUnit() end)
        local okS,building=TUNING.ChainDiagnostics.Pcall(function() return f:IsUnitState('Building') end)
        local bp,frac='?','?'
        if okF and focus then
            local okB,v=TUNING.ChainDiagnostics.Pcall(function() return focus:GetBlueprint().BlueprintId end); if okB then bp=diagnosticScalar(v) end
            local okP,vp=TUNING.ChainDiagnostics.Pcall(function() return focus:GetFractionComplete() end); if okP then frac=diagnosticScalar(vp) end
        end
        local p=g.production; local issued={}
        if p and p.issued then
            -- Show only the current composition, bounded by existing plan limits.
            for i,item in ipairs(g.template or {}) do
                if i>12 then break end
                table.insert(issued,diagnosticScalar(item.blueprint)..':'..diagnosticScalar(p.issued[item.blueprint] or 0))
            end
        end
        LOG(prefix..' build_orders='..(okN and diagnosticScalar(n) or '?')
            ..' focus='..(okF and diagnosticId(focus) or '?')..' focus_bp='..bp..' fraction='..frac
            ..' building='..(okS and tostring(building) or '?')..' blocked='..diagnosticScalar(p and p.blocked)
            ..' issued='..table.concat(issued,','))
        -- Avoid potentially expensive queue materialization if count is unknown
        -- or large. Native queue fields are observations, not proof of origin.
        if not okN or type(n)~='number' or n<0 or n>64 then return end
        local okQ,q=TUNING.ChainDiagnostics.Pcall(function() return f:GetCommandQueue() end)
        if not okQ or type(q)~='table' then LOG(prefix..' queue=unavailable'); return end
        LOG(prefix..' queue_count='..tostring(size(q))..' truncated='..tostring(size(q)>4))
        for i=1,math.min(4,size(q)) do
            local c=q[i]
            if type(c)=='table' then
                LOG(prefix..' entry='..i..' type='..diagnosticScalar(c.commandType)
                    ..' bp='..diagnosticScalar(c.blueprintId)..' id='..diagnosticScalar(c.ID))
            else LOG(prefix..' entry='..i..' malformed=true') end
        end
    end)
end
function Methods:Fail(g, reason)
    if g.production then g.production.blocked='group_fault' end
    g.rallyScan=nil; resetSearchEvidence(g)
    if not g.fault then g.pausedBeforeFault=g.paused end
    g.fault = reason
    g.paused = true
    WARN('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' army=' .. tostring(g.army)
        .. ' fault=' .. tostring(reason) .. ' factory=' .. diagnosticId(g.root))
end
-- Drop only a fully quiet, disabled ledger for a positively dead factory.
-- Keep all ambiguous native history and every observed upgrade relationship;
-- a dead predecessor alone does not prove its successor inherited no order.
local function retireDeadQuietLedger(self,f)
    local p=self.productionLocks[f]
    if type(p)~='table' or p.enabled~=false or p.blocked or p.unknownNativeIssue or p.waiting
        or type(p.issued)~='table' or type(p.active)~='table' or next(p.active)~=nil
        or (p.activeProducer~=nil and (type(p.activeProducer)~='table' or next(p.activeProducer)~=nil))
        or (p.unmatchedAt~=nil and (type(p.unmatchedAt)~='table' or next(p.unmatchedAt)~=nil))
        or (p.handlelessPending~=nil and (type(p.handlelessPending)~='table' or next(p.handlelessPending)~=nil))
        or self.possibleUpgradeLocks[f] then return false end
    for _,n in pairs(p.issued) do if type(n)~='number' or n~=0 then return false end end
    local ok,dead=TUNING.ChainDiagnostics.Pcall(function() return f.Dead end)
    if not ok or dead~=true then return false end
    local rec=self.bindings[f]
    if rec and (rec.upgradePending or rec.upgradeWaiting) then return false end
    for _,g in ipairs(self.groups) do
        if rawequal(g.root,f) or rawequal(g.production,p) then return false end
        for _,up in ipairs(g.pendingFactoryUpgrades or {}) do
            if rawequal(up.old,f) or rawequal(up.new,f) then return false end
        end
    end
    self.productionLocks[f]=nil
    return true
end
-- v181 (owner decision 2026-12-30: "order it again, always"). A build of the
-- group that ended without a unit -- the player's click cleared the factory,
-- the hull died under fire, a helper left with its unit half-built -- is a
-- deficit. ProductionTick drops the verdict on its next pass and orders what
-- is missing; nothing waits for the player. The count and the factory stay in
-- the log so that a factory the player keeps emptying can be told apart.
function Methods:BuildCancelled(g,f,u,how)
    local p=g.production
    if not p or not p.enabled then return end
    p.blocked='build_cancelled'; p.cancelledBy=f
    p.cancelled=(p.cancelled or 0)+1
    -- The unit will not come: it leaves the ledger now, whether or not the
    -- engine also reports the stop through the built callback.
    if u~=nil and p.active and p.active[u] then
        p.active[u]=nil
        if p.activeProducer then p.activeProducer[u]=nil end
        self:ForgetStart(g,u)
    end
    assemblyLog(g,'build_cancelled','factory='..diagnosticId(f)..' unit='..diagnosticId(u)
        ..' how='..tostring(how)..' count='..tostring(p.cancelled))
end
-- `rejoin`: the caller has already checked a factory that takes over, comes back to its
-- old place or finished its upgrade while the group had no main factory.
function Methods:Install(g, f, automatic, rejoin)
    local prior = self.bindings[f]
    if self:FactoryTaken(prior) then return false, 'factory_already_registered' end
    if not rejoin and not self:GuardValid({group=g,object=f}) then return false, 'direct_guard_required' end
    -- A free helper of a group without a main factory joins another group.
    if prior and prior.standby then self:RetireHelper(prior.group,prior,'other_group') end
    -- Rebind an existing watch instead of stacking native callbacks on rejoin.
    local rec=prior or {object=f}
    rec.group=g; rec.retired=false; rec.automatic=automatic==true
    rec.pending=nil; rec.collectPending=nil
    rec.upgradePending=nil; rec.upgradeWaiting=nil; rec.upgradeOrderObserved=nil
    rec.standby=nil; rec.joining=nil; rec.refused=nil
    self:RememberPlace(rec)
    g.catalogue=nil; g.buildCache=nil
    self.bindings[f] = rec
    table.insert(g.factories, rec)
    if rec.watched then return true end
    rec.watched=true
    local function safe(fn,name)
        return D.Wrap(name or 'runtime.Install.callback',function(a, b)
            local g=rec.group
            if rec.retired or not g.enabled or g.fault or self.bindings[f] ~= rec then return end
            local ok, err = TUNING.ChainDiagnostics.Pcall(function()
                if self:HelperLeft(g,rec) then return end
                fn(a,b)
            end)
            if not ok then self:Fail(g, tostring(err)) end
        end)
    end
    f:AddOnStartBuildCallback(safe(function(source, u)
        local g=rec.group
        if not rawequal(source, f) then error('factory_changed') end
        if not own(u, g.army) then error('build_owner_unknown') end
        if self.seen[u] then return end
        -- Not under the main factory now: only its own upgrade matters to the group.
        if (rec.standby or rec.joining or not self:GuardValid(rec)) and not factory(u) then return end
        local p=g.production
        -- The same start may be forwarded or repeated after another start.
        -- An already-accounted object must never debit a second reservation.
        if rawequal(rec.pending,u) or (p and p.active and p.active[u]) then return end
        local previousPending=rec.pending
        rec.pending = u; rec.collectPending=true
        -- A factory-shaped result may be an in-place upgrade. Its build-start
        -- callback precedes FAF's transition to UpgradingState. Defer the
        -- decision until completion; never debit a production reservation.
        if factory(u) then
            rec.upgradePending=u; rec.collectPending=false
            rec.upgradeOrderObserved=rawequal(f.PSGNativeUpgradeTarget,u)
            self:UpgradeDiagnostic(g,'upgrade_start',f,u,previousPending)
            self:Trace(g,'factory_upgrade_candidate',u)
            return
        end
        recordSearchStart(g,u)
        if p then
            local bp=u:GetBlueprint().BlueprintId
            if (p.issued[bp] or 0)>0 then
                p.droppedRequests=nil -- the factory does carry requests out
                p.issued[bp]=p.issued[bp]-1; p.active[u]=bp
                p.activeProducer=p.activeProducer or {}; p.activeProducer[u]=f
                if p.retired then rec.collectPending=false end
                -- v116: a request issued without a descriptor (E-11) has no
                -- handle to poll, so an observed start is the only fact that
                -- can settle it. Debit the handleless reservation with the
                -- same fact that debits `issued` and report the positive
                -- reconciliation once the whole handleless portion matched.
                local handleless=p.handlelessPending and p.handlelessPending[bp]
                if handleless and handleless>0 then
                    p.handlelessPending[bp]=handleless-1
                    if handleless-1==0 then
                        p.handlelessPending[bp]=nil
                        LOG('[PSG_PLAYTEST] group='..g.id..' event=production_handleless_reconciled blueprint='..bp)
                    end
                end
            elseif p.enabled then
                -- v181 (owner decision 2026-12-30): only the main factory's own
                -- queue carries the group's orders, so only a build the player
                -- queued THERE makes the group wait (until that queue is quiet,
                -- SettleByQueue). A helper building something of its own is
                -- noted and left alone (28342505, army 1 group 3: six minutes
                -- of unattributed_build behind a helper's 25 own orders).
                if rawequal(f,g.root) then p.blocked='unattributed_build'
                else assemblyLog(g,'unattributed_start','factory='..diagnosticId(f)..' bp='..tostring(bp)) end
            end
        end
        self:Trace(g,'start',u)
        TUNING.ChainDiagnostics.Pcall(function() LOG('[PSG_BUILD] tick='..GetGameTick()..' group='..g.id..' factory='..diagnosticId(f)..' unit='..diagnosticId(u)..' bp='..diagnosticScalar(u:GetBlueprint().BlueprintId)) end)
    end,'runtime.Install.onStart'))
    local onBuilt=safe(function(source, u)
        local g=rec.group
        if not rawequal(source,f) then error('factory_changed') end
        if self.seen[u] then return end
        -- FAF can change the Guard relationship as part of an upgrade, and the main
        -- factory may be gone this very moment. A finished unit is ours either way.
        if rec.upgradePending and not own(f,g.army) then error('factory_changed') end
        -- A known ledger object can complete after a later start superseded
        -- rec.pending. Match only the exact object and its original producer;
        -- an unseen pre-enrollment build remains unclaimable.
        local p=g.production
        local latest=rawequal(rec.pending,u)
        local older=p and p.active and p.active[u] and p.activeProducer
            and rawequal(p.activeProducer[u],f)
        if not latest and not older then
            if not rec.pending then g.skipped=g.skipped+1; skipLog(g,'unledgered',u,f); return end
            error('build_pair_mismatch')
        end
        if latest then rec.pending=nil end
        if latest and rawequal(rec.upgradePending,u) then
            self:UpgradeDiagnostic(g,'upgrade_complete',f,u,nil)
            rec.upgradePending=nil; rec.collectPending=nil
            local ok,upgrading=TUNING.ChainDiagnostics.Pcall(function() return f:IsUnitState('Upgrading') end)
            local verified=rec.upgradeOrderObserved or u.IsUpgrade==true or (ok and upgrading)
            rec.upgradeOrderObserved=nil
            if verified and own(u,g.army) and factory(u) and u:GetFractionComplete()==1 then
                -- NotifyUpgrade and native Destroy(old) run after this callback.
                -- Defer transfer until a later tick; retain the old group and
                -- its production ledger, never issuing Guard or factory orders.
                g.pendingFactoryUpgrades=g.pendingFactoryUpgrades or {}
                rec.upgradeWaiting=true
                table.insert(g.pendingFactoryUpgrades,{old=f,new=u,rec=rec,at=GetGameTick()})
                self:Trace(g,'factory_upgrade_complete',u)
            else
                if g.production and g.production.enabled then g.production.blocked='unattributed_build' end
                self:Trace(g,'factory_upgrade_unconfirmed',u)
            end
            return
        end
        local collect
        if latest then collect=rec.collectPending~=false; rec.collectPending=nil
        else collect=not p.retired end
        local ordered=p~=nil and p.active[u]~=nil
        if ordered then
            p.active[u]=nil
            if p.activeProducer then p.activeProducer[u]=nil end
            if not own(u,g.army) or u:GetFractionComplete()~=1 then self:BuildCancelled(g,f,u,'stopped') end
        end
        if not collect then g.skipped=g.skipped+1; skipLog(g,'not_collected',u,f); return end
        if self.seen[u] then error('duplicate_built_object') end
        self.seen[u] = true
        if not own(u, g.army) or u:GetFractionComplete() ~= 1 or not mobile(u) then return end
        local bp = u:GetBlueprint().BlueprintId
        if not self:Wanted(g,bp) then return end
        recordSearchCompletion(g,u,bp)
        if size(g.units) >= 512 then error('buffer_budget_512') end
        -- The unit enters the buffer in 'exit' phase. The engine's own move-off
        -- is left untouched until the unit clears the pad; then the squad holds
        -- it (clears the inherited queue) and waits for the rest of the template.
        -- No individual slot or position is assigned -- the engine's formation
        -- handles layout at dispatch time.
        -- Clear the dispatched-route cache: a new batch must read the factory's
        -- CURRENT route, not the one the previous batch used. The cache is only
        -- for post-dispatch Snapshot reporting; it never overrides fresh data.
        if size(g.units)==0 then g.nativeRouteCache=nil end
        table.insert(g.units, {object=u, blueprint=bp, producer=f,
            phase='exit', tick=GetGameTick(), carrier=ordered and self:CarrierDeploy(g,f,u) or nil})
        self:Trace(g,'collected_waiting_exit',u)
    end,'runtime.Install.onBuilt')
    f:AddOnUnitBuiltCallback(D.Wrap('runtime.Install.onBuiltAny',function(source, u)
        if not rawequal(source,f) or self.bindings[f]~=rec then return end
        if not rec.retired and rec.group.enabled and not rec.group.fault then self:HelperLeft(rec.group,rec) end
        -- The last unit of a factory that no longer belongs to the group.
        if not self.seen[u] and self:CollectLate(rec,f,u) then return end
        onBuilt(source,u)
    end), categories.ALLUNITS)
    -- v131: a lost factory never stops its group. The orders that follow from it are
    -- given in the group's own tick, not from inside an engine callback.
    local function lost(cause)
        return D.Wrap('runtime.Install.lost.'..cause,function(source)
            if rec.retired or not rawequal(source,f) or self.bindings[f]~=rec or rec.upgradeWaiting then return end
            local ok,err=TUNING.ChainDiagnostics.Pcall(function() self:FactoryLost(rec.group,rec,cause) end)
            if not ok then self:Fail(rec.group,tostring(err)) end
        end)
    end
    local onKilled=lost('killed')
    f:AddUnitCallback(safe(function()
        local g=rec.group
        if rec.upgradePending then
            self:UpgradeDiagnostic(g,'upgrade_failed',f,rec.upgradePending,rec.pending)
            rec.upgradePending=nil; rec.upgradeOrderObserved=nil; rec.pending=nil; rec.collectPending=nil
            self:Trace(g,'factory_upgrade_cancelled',f)
            return
        end
        if rec.standby or rec.joining then
            -- The build ended together with the main factory: not a player's cancel.
            local p,lostUnit=g.production,rec.pending
            if lostUnit and p and p.active then
                p.active[lostUnit]=nil
                if p.activeProducer then p.activeProducer[lostUnit]=nil end
            end
            self:ForgetStart(g,lostUnit); rec.pending=nil; rec.collectPending=nil
            return
        end
        self:BuildCancelled(g,f,rec.pending,'failed')
        rec.pending=nil; rec.collectPending=nil
    end,'runtime.Install.onFailed'), 'OnFailedToBuild')
    f:AddUnitCallback(D.Wrap('runtime.Install.onKilled',function(source)
        -- A disabled watch must also release its binding if its factory dies;
        -- keeping a strong table key would retain every historical factory.
        if rec.retired and rawequal(source,f) and self.bindings[f]==rec then
            retireDeadQuietLedger(self,f)
            self.bindings[f]=nil
            return
        end
        onKilled(source)
    end), 'OnKilled')
    f:AddUnitCallback(lost('given'), 'OnGiven')
    f:AddUnitCallback(lost('captured'), 'OnCaptured')
    -- v123: recount units already produced before this bind (see
    -- AdoptPresentUnits). First bind only: a re-Install returns above.
    if not rejoin then self:AdoptPresentUnits(g, f) end
    return true
end
-- Auto-discovery is rooted ONLY at an explicitly registered factory.
-- No global unit scan or Guard orders; engineers are never enrolled.
function Methods:DiscoverHelpers(g)
    -- g.handover: its helpers are just being taken off the main factory (succession.lua).
    if not g.enabled or g.fault or g.handover or (g.pendingFactoryUpgrades and size(g.pendingFactoryUpgrades)>0)
        or not rootOwned(g,g.army) then return end
    if not g.root.GetGuards then g.discoveryStatus='unavailable'; return end
    if not g.guardSnapshot then
        local list=g.root:GetGuards()
        if type(list)~='table' then
            g.discoveryStatus='unavailable'
            if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
            return
        end
        g.guardSnapshot=list; g.guardCursor=1; g.guardConflict=false
    end
    -- One global discovery slot processes at most 16 entries per service tick.
    local count=0
    while count<16 and g.guardCursor<=size(g.guardSnapshot) do
        local f=g.guardSnapshot[g.guardCursor]; g.guardCursor=g.guardCursor+1; count=count+1
        if own(f,g.army) and factory(f) and not rawequal(f,g.root) and rawequal(f:GetGuardedUnit(),g.root) then
            local accepted,reason=automaticProducer(f)
            if accepted then
                local prior=self.bindings[f]
                -- v131: helping this group is the player's newer order, also when the
                -- old group stands still (28311373: groups 3, 6, 7 and 8 of army 4).
                if self:FactoryTaken(prior) and not rawequal(prior.group,g) and not rawequal(f,prior.group.root)
                    and not prior.upgradePending and not prior.upgradeWaiting then
                    self:RetireHelper(prior.group,prior,'player_order')
                end
                if not self:FactoryTaken(prior) then
                    local ok=self:Install(g,f,true)
                    if ok then
                        g.revision=(g.revision or 0)+1
                        if g.production and g.production.enabled then self:MarkProtectiveLatch(g,'guard_changed') end
                    else g.guardConflict=true end
                elseif prior.group~=g then g.guardConflict=true end
            else
                -- Bounded per-group diagnostics; no orders, IDs are not rules.
                g.guardRejected=g.guardRejected or {}
                if not g.guardRejected[f] and (g.guardRejectedCount or 0)<128 then
                    g.guardRejected[f]=true; g.guardRejectedCount=(g.guardRejectedCount or 0)+1
                    LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event=guard_producer_skipped'
                        ..' entity='..tostring(f:GetEntityId())..' reason='..tostring(reason))
                end
            end
        end
    end
    if g.guardCursor>size(g.guardSnapshot) then
        g.guardSnapshot=nil; g.guardCursor=nil
        g.discoveryStatus=g.guardConflict and 'conflict' or 'ready'
    else g.discoveryStatus='scanning' end
end
-- Plans are arbitrary exact blueprint/count compositions, never role tags.
function Methods:Copy(value)
    if type(value)~='table' then return value end
    local out={}; for k,v in pairs(value) do out[k]=self:Copy(v) end; return out
end
-- v149 (owner's rule): a trajectory that lies only on water changes what the squad
-- should be made of. Air goes anywhere, amphibious and hover go land and water, a
-- naval unit only water and everything else is capped to land -- so a route with no
-- dry point cannot be walked by ground units at all. Rather than waiting for a
-- squad that can never walk it, the order becomes amphibious/hover only and the
-- count of those is doubled: the squad keeps the number of units that can actually
-- work the route, and the ground units already built stay at the rally as a reserve
-- the player may command.
--
-- The base template is kept once, so switching the trajectory off (or moving a
-- point onto land) restores the player's own composition exactly.
--
-- v194: the rule runs for the first time -- with `GetTerrainHeight` alone no
-- route was ever water-only (trajectoryTerrain). Read as the owner wrote it: a
-- ship and an aircraft work a water-only route as they are and stay in the
-- order (v149 kept amphibious alone, which would have emptied a naval squad's
-- order on its own sea route); amphibious/hover are doubled only when ground
-- units were actually dropped; a composition that loses nothing is not touched.
function Methods:AdjustTemplate(g)
    if type(TRAJECTORY.WaterOnly)~='function' then return end
    if size(g.template or {})==0 and not g.baseTemplate then return end
    local route=g.trajectoryRoute
    local revision=route and tostring(route.id)..':'..tostring(route.revision) or 'none'
    if g.templateKey==revision then return end
    g.templateKey=revision
    if not g.baseTemplate then g.baseTemplate=self:Copy(g.template or {}) end
    local waterOnly=false
    if route then
        -- v194: the terrain relative to the water surface (trajectoryTerrain).
        waterOnly=TRAJECTORY.WaterOnly(route,trajectoryEnv())==true
    end
    if not waterOnly then
        if g.templateAdjusted then g.template=self:Copy(g.baseTemplate); g.templateAdjusted=nil end
        return
    end
    local kinds,dropped={},0
    for _,item in ipairs(g.baseTemplate or {}) do
        local blueprint=__blueprints and __blueprints[item.blueprint] or nil
        local kind=TRAJECTORY.Class and blueprint and TRAJECTORY.Class(blueprint) or nil
        kinds[item]=kind
        if kind~='amphibious' and kind~='water' and kind~='air' then dropped=dropped+1 end
    end
    local adjusted={}
    for _,item in ipairs(g.baseTemplate or {}) do
        local kind=kinds[item]
        if kind=='amphibious' then
            -- Doubled when ground units were dropped: one merged big squad of the
            -- units that can work the route.
            if dropped>0 then
                table.insert(adjusted,{blueprint=item.blueprint,count=item.count*2})
            else
                table.insert(adjusted,{blueprint=item.blueprint,count=item.count})
            end
        elseif kind=='water' or kind=='air' then
            -- v194: a ship or an aircraft walks a water-only route as it is.
            table.insert(adjusted,{blueprint=item.blueprint,count=item.count})
        end
    end
    if size(adjusted)==0 then
        -- Nothing the base composition can put on the water: say so once instead of
        -- producing a squad that cannot move.
        if not g.lastWaterOnlyLog then
            g.lastWaterOnlyLog=GetGameTick()
            assemblyLog(g,'trajectory_water_only_no_amphibious','note=base_composition_has_none')
        end
        return
    end
    if dropped==0 then
        -- v194: every unit of the player's composition can work the water: the
        -- order stays his own (a naval squad on its sea route, most of all).
        if g.templateAdjusted then g.template=self:Copy(g.baseTemplate); g.templateAdjusted=nil end
        return
    end
    g.template=adjusted; g.templateAdjusted=true
    if not g.lastWaterOnlyLog or GetGameTick()-g.lastWaterOnlyLog>=300 then
        g.lastWaterOnlyLog=GetGameTick()
        assemblyLog(g,'trajectory_water_only','types='..tostring(size(adjusted))
            ..' dropped='..tostring(dropped)
            ..' note=ground_dropped amphibious_doubled ships_and_air_kept ground_stays_as_reserve')
    end
end

-- v150: registration of the army's own experimentals. The game never says "here is
-- an experimental", so the mod looks. v153 scans the way SCD does (owner's
-- reference: Supreme-Commander-Domain, lua/sim/domain_visual_prototype.lua):
--
--   * one native army listing, `brain:GetListOfUnits(category, false)`, with the
--     rectangle query kept as the fallback for a client without a brain;
--   * the cheap rectangle filter first -- the bounding box of the zone, like
--     SCD's IsInsideBounds -- and only then the blueprint read;
--   * idle AND an empty queue are both read, never assumed;
--   * the list is sorted by EntityId: GetListOfUnits promises no order, and two
--     clients have to pick the same experimental;
--   * one pass per EXPERIMENTAL_SCAN ticks, one memo per pass.
--
-- Nothing here gives an order: registration is bookkeeping the panel and the
-- wave plan read. The implementation notes and the open questions are in
-- docs/research/SCD-AREA-SCAN-EXPERIMENTALS.md.
--
-- TRAJECTORY.md 11.3 asks for the period to be a parameter: the model owns the
-- number (`EXPERIMENTAL.SCAN_PERIOD_DEFAULT`) and this is the fallback for a model
-- built before v160.
local EXPERIMENTAL_SCAN=EXPERIMENTAL.SCAN_PERIOD_DEFAULT or 30
local EXPERIMENTAL_SCAN_MAX=32
local EXPERIMENTAL_SCAN_MARGIN=8
local EXPERIMENTAL_WAVE_INTERVAL=30
local EXPERIMENTAL_WAVE_STEPS=8
-- v177: a squad held for the wave goes by its own route once no identified
-- experimental may lead it for this long.  The sweep runs every EXPERIMENTAL_SCAN
-- ticks; one empty pass must not send the squads away without their leader.
local EXPERIMENTAL_HOLD_GRACE=150
local EXPERIMENTAL_ZONE_STEP=20

local function experimentalLog(event,detail)
    TUNING.ChainDiagnostics.Pcall(function()
        LOG('[PSG_ASSEMBLY] tick='..tostring(GetGameTick())..' event='..tostring(event)
            ..(detail and (' '..detail) or ''))
    end)
end

-- v153: the brain answers the native listing SCD uses. A missing brain, a mock or
-- an engine without the call is never an error: the caller falls back.
function Methods:ExperimentalBrain()
    local brains=rawget(_G,'ArmyBrains')
    local brain=type(brains)=='table' and brains[self.army] or nil
    if type(brain)~='table' then return nil end
    local listing=brain.GetListOfUnits
    local kind=type(listing)
    if kind~='function' and kind~='cfunction' then return nil end
    return brain
end

-- One listing per pass: `GetListOfUnits` is the native enumeration SCD uses. The
-- scan itself falls back to the rectangle query when no brain answers (v150's
-- path), so a client without a brain still registers its experimentals.
function Methods:ExperimentalScanList()
    local brain=self:ExperimentalBrain()
    if brain then
        local ok,list=D.Pcall(function() return brain:GetListOfUnits(categories.EXPERIMENTAL,false) end)
        if ok and type(list)=='table' then return list,'brain' end
    end
    return nil,'no_brain'
end

-- v175 (owner, 2026-12-28): the sweep is the zone the player drew -- «строго в
-- зоне, отмеченной игроком» -- and nothing else. v160's areas around a squad's
-- rally or first trajectory point (radius 400, most of a map) are gone: without a
-- zone there is nowhere to look, and the panel says so (`no_area`). The zone's own
-- shape decides -- its rectangle or its circle -- never a circle around its centre.
function Methods:ExperimentalScanAreas()
    local zone=self:ExperimentalZone()
    if type(EXPERIMENTAL.Areas)~='function' or zone.placed~=true then return {} end
    local areas=EXPERIMENTAL.Areas({{x=zone.x,z=zone.z,source='zone'}},zone.radius)
    if type(areas)~='table' or not areas[1] then return {} end
    areas[1].shape=zone.shape or 'circle'
    areas[1].radius=zone.radius
    areas[1].minX=zone.minX; areas[1].maxX=zone.maxX
    areas[1].minZ=zone.minZ; areas[1].maxZ=zone.maxZ
    return areas
end

-- v153: the player's zone. The sim keeps the numbers and a revision, so a stale
-- press is refused the same way a trajectory press is. The model decides what the
-- shape means (experimental.lua).
function Methods:ExperimentalZone()
    if type(self.experimentalZone)~='table' then
        self.experimentalZone={shape='circle',x=0,z=0,radius=EXPERIMENTAL.ZONE_DEFAULT,
            placed=false,revision=0,take=EXPERIMENTAL.TAKE_DEFAULT,wave=true,
            -- v156: the squad the player marked for the experimental (11.5), one
            -- at a time and nil when there is none.
            mark=nil,
            formation=EXPERIMENTAL.FORMATION_DEFAULT or 'AttackFormation'}
    end
    return self.experimentalZone
end

function Methods:ExperimentalZoneSnapshot()
    local zone=self:ExperimentalZone()
    return {shape=zone.shape,x=zone.x,z=zone.z,radius=zone.radius,
        minX=zone.minX,maxX=zone.maxX,minZ=zone.minZ,maxZ=zone.maxZ,
        width=zone.width,height=zone.height,
        placed=zone.placed==true,revision=zone.revision,
        take=EXPERIMENTAL.Take and EXPERIMENTAL.Take(zone.take) or zone.take,
        wave=zone.wave~=false,
        mark=zone.mark,
        formation=zone.formation or EXPERIMENTAL.FORMATION_DEFAULT or 'AttackFormation'}
end

-- Read the two opposite corners (or an SCD-shaped polygon) from a draw request.
-- This is intentionally a pure input conversion: the model validates and stores
-- the resulting rectangle, so a malformed drag can never move a zone partially.
local function rectangleFromAction(data)
    if type(data)~='table' then return nil,'position' end
    local polygon=data.polygon or data.points
    if type(polygon)=='table' and table.getn(polygon)>0 then
        local minX,maxX,minZ,maxZ=nil,nil,nil,nil
        for _,point in ipairs(polygon) do
            if type(point)~='table' then return nil,'position' end
            local x,z=tonumber(point[1]),tonumber(point[3])
            if not x or not z or x~=x or z~=z then return nil,'position' end
            minX=minX and math.min(minX,x) or x; maxX=maxX and math.max(maxX,x) or x
            minZ=minZ and math.min(minZ,z) or z; maxZ=maxZ and math.max(maxZ,z) or z
        end
        if type(EXPERIMENTAL.Rectangle)=='function' then
            return EXPERIMENTAL.Rectangle(minX,minZ,maxX,maxZ)
        end
        return nil,'model'
    end
    local first=data.point1 or data.first or data.start
    local second=data.point2 or data.second or data.finish
    local x1,z1,x2,z2=data.x1,data.z1,data.x2,data.z2
    if type(first)=='table' then x1,z1=first[1],first[3] end
    if type(second)=='table' then x2,z2=second[1],second[3] end
    if type(EXPERIMENTAL.Rectangle)=='function' then
        return EXPERIMENTAL.Rectangle(x1,z1,x2,z2)
    end
    return nil,'model'
end

-- The army-level actions of the zone and the wave. The panel sends them through
-- the same `Send` path as everything else; `expectedExperimentalRevision` makes a
-- press on a stale picture a refusal instead of a guess.
function Methods:ExperimentalAction(army,action,data)
    data=data or {}
    local zone=self:ExperimentalZone()
    if type(data.expectedExperimentalRevision)=='number'
        and data.expectedExperimentalRevision~=zone.revision then
        return Msg('experimental_revision_conflict',
            {expected=data.expectedExperimentalRevision,actual=zone.revision})
    end
    local before=zone.shape..'/'..tostring(zone.x)..'/'..tostring(zone.z)..'/'
        ..tostring(zone.radius)..'/'..tostring(zone.placed)..'/'
        ..tostring(zone.take)..'/'..tostring(zone.wave)..'/'..tostring(zone.formation)
        ..'/'..tostring(zone.mark)..'/'..tostring(zone.minX)..'/'..tostring(zone.maxX)
        ..'/'..tostring(zone.minZ)..'/'..tostring(zone.maxZ)
    if action=='experimental_zone_draw' then
        local made,reason=rectangleFromAction(data)
        if not made then return Msg('experimental_invalid',{reason=reason or 'rectangle'}) end
        for key,value in pairs(made) do zone[key]=value end
        zone.placed=true
    elseif action=='experimental_zone_shape' then
        local shape=data.shape
        if type(shape)=='string' and EXPERIMENTAL.SHAPES and EXPERIMENTAL.SHAPES[shape] then
            zone.shape=shape
        elseif zone.shape=='circle' then zone.shape='square'
        else zone.shape='circle' end
        -- Legacy centre/radius controls replace a drawn rectangle completely.
        zone.minX=nil; zone.maxX=nil; zone.minZ=nil; zone.maxZ=nil
        zone.width=nil; zone.height=nil
    elseif action=='experimental_zone_radius' then
        local radius=data.radius
        if type(radius)~='number' and type(data.delta)=='number' then radius=zone.radius+data.delta end
        if radius==nil then radius=EXPERIMENTAL_ZONE_STEP end
        zone.radius=EXPERIMENTAL.Radius and EXPERIMENTAL.Radius(radius) or radius
        zone.minX=nil; zone.maxX=nil; zone.minZ=nil; zone.maxZ=nil
        zone.width=nil; zone.height=nil
    elseif action=='experimental_zone_place' then
        local x,z=tonumber(data.x),tonumber(data.z)
        if x==nil or z==nil then
            local point=data.point
            if type(point)=='table' then x,z=tonumber(point[1]),tonumber(point[3]) end
        end
        if x==nil or z==nil or x~=x or z~=z then return Msg('experimental_invalid',{reason='position'}) end
        zone.x=x; zone.z=z; zone.placed=true
        zone.minX=nil; zone.maxX=nil; zone.minZ=nil; zone.maxZ=nil
        zone.width=nil; zone.height=nil
    elseif action=='experimental_zone_clear' then
        zone.placed=false
    elseif action=='experimental_take' then
        local value=data.value
        if value==nil then value=zone.take end
        zone.take=EXPERIMENTAL.Take and EXPERIMENTAL.Take(value) or value
        -- v177: a smaller take may be met by the squads already held.
        self.experimentalWaveCheck=nil
    elseif action=='experimental_wave' then
        if data.value==nil then zone.wave=zone.wave==false
        else zone.wave=data.value~=false end
        -- Asking for a wave by hand clears the "already sent this one" mark.
        if zone.wave then self.experimentalWaveDone=nil; self.experimentalWaveCheck=nil end
    elseif action=='experimental_formation' then
        local value=data.value
        if value==nil then
            value=(zone.formation=='AttackFormation') and 'GrowthFormation' or 'AttackFormation'
        end
        zone.formation=EXPERIMENTAL.Formation and EXPERIMENTAL.Formation(value)
            or 'AttackFormation'
    elseif action=='experimental_mark' then
        -- v156: one marked squad. Pressing the marked one again clears it; a nil
        -- squad clears whatever is marked. No order is issued here.
        local wanted=data.squad
        if wanted==nil then wanted=data.value end
        if wanted==nil then
            zone.mark=nil
        else
            local nextMark=zone.mark
            if EXPERIMENTAL.MarkValue then nextMark=EXPERIMENTAL.MarkValue(wanted,zone.mark)
            else nextMark=(zone.mark~=wanted) and wanted or nil end
            zone.mark=nextMark
        end
        LOG('[PSG_PLAYTEST] event=experimental_mark squad='..tostring(zone.mark)
            ..' asked='..tostring(wanted))
    elseif action=='experimental_merge' then
        return self:ExperimentalMergeAction(data,zone)
    elseif action=='experimental_split' then
        return self:ExperimentalSplit(data,zone,'manual')
    elseif action=='experimental_wave_issue' then
        self.experimentalWaveWant=true
    else
        return Msg('experimental_invalid',{reason='action'})
    end
    local after=zone.shape..'/'..tostring(zone.x)..'/'..tostring(zone.z)..'/'
        ..tostring(zone.radius)..'/'..tostring(zone.placed)..'/'
        ..tostring(zone.take)..'/'..tostring(zone.wave)..'/'..tostring(zone.formation)
        ..'/'..tostring(zone.mark)..'/'..tostring(zone.minX)..'/'..tostring(zone.maxX)
        ..'/'..tostring(zone.minZ)..'/'..tostring(zone.maxZ)
    if after~=before then zone.revision=zone.revision+1 end
    LOG('[PSG_PLAYTEST] event=experimental_zone action='..tostring(action)
        ..' shape='..tostring(zone.shape)..' x='..tostring(zone.x)..' z='..tostring(zone.z)
        ..' radius='..tostring(zone.radius)..' placed='..tostring(zone.placed)
        ..' take='..tostring(zone.take)..' wave='..tostring(zone.wave)
        ..' formation='..tostring(zone.formation)
        ..' mark='..tostring(zone.mark)
        ..' revision='..tostring(zone.revision))
    return Msg('experimental_ok',{revision=zone.revision,shape=zone.shape,
        radius=zone.radius,take=zone.take,placed=zone.placed,formation=zone.formation,
        mark=zone.mark,width=zone.width,height=zone.height,minX=zone.minX,maxX=zone.maxX,
        minZ=zone.minZ,maxZ=zone.maxZ})
end

-- The identification rule lives in the model (idle OR inside the zone); here the
-- registry is turned into the plain, sorted list the plan and the panel read.
function Methods:ExperimentalQualified()
    local zone=self:ExperimentalZone()
    if type(EXPERIMENTAL.Qualified)=='function' then
        return EXPERIMENTAL.Qualified(self.experimentals or {},zone)
    end
    -- An older model: same rule, written here.
    local list={}
    for _,entry in pairs(self.experimentals or {}) do
        local inside=EXPERIMENTAL.Inside and EXPERIMENTAL.Inside(zone,
            entry.position and entry.position[1],entry.position and entry.position[3]) or false
        if entry.idle==true or inside then
            list[table.getn(list)+1]={id=entry.id,blueprint=entry.blueprint,
                position=entry.position,idle=entry.idle==true,reason=entry.idle==true and 'idle' or 'zone'}
        end
    end
    table.sort(list,function(a,b)
        if type(EXPERIMENTAL.IdOrder)=='function' then return EXPERIMENTAL.IdOrder(a.id,b.id) end
        return tostring(a.id)<tostring(b.id)
    end)
    return list
end

-- v175 (TRAJECTORY.md 11.4, game_28338422): the wave is "the experimental plus a
-- FULL squad".  v174 took every group with a unit at its rally, so the Fatboy
-- left at tick 10414 with eleven units out of three half-built squads (4/10,
-- 6/8, 4/10).  The ready count is the one the panel shows: held units standing
-- at the rally, per plan line, capped by the line.
local function squadReadiness(g)
    local total,ready,pool=0,0,{}
    for _,e in ipairs(g.units or {}) do
        -- v177: a unit held for the wave belongs to a squad that is already
        -- full; the count here is the squad that is still forming.
        if e.phase=='held' and e.staged and not e.wave then pool[e.blueprint]=(pool[e.blueprint] or 0)+1 end
    end
    for _,t in ipairs(g.template or {}) do
        total=total+(t.count or 0)
        ready=ready+math.min(pool[t.blueprint] or 0,t.count or 0)
    end
    return ready,total
end

local function formingText(forming)
    local parts={}
    for _,item in ipairs(forming or {}) do
        parts[table.getn(parts)+1]=tostring(item.id)..':'..tostring(item.ready)..'/'..tostring(item.total)
    end
    if table.getn(parts)==0 then return 'none' end
    return table.concat(parts,',')
end

-- v177: the type of movement of a blueprint, read from the engine's categories
-- through the model's rule (air, naval, amphibious, otherwise land).  The
-- blueprint table is the engine's own (`__blueprints`), never a list of ids.
function Methods:BlueprintKind(id)
    local bp=type(__blueprints)=='table' and __blueprints[id] or nil
    if type(EXPERIMENTAL.Kind)=='function' then return EXPERIMENTAL.Kind(bp) end
    local hash=type(bp)=='table' and bp.CategoriesHash or nil
    if type(hash)~='table' then return 'land' end
    if hash.AIR==true then return 'air' end
    if hash.NAVAL==true then return 'naval' end
    return 'land'
end

-- The type of a squad from its blueprints: all air is air, all naval is naval,
-- everything else walks (EXPERIMENTAL.SquadKind; the same rule here for an
-- older model).
function Methods:SquadKindOf(blueprints)
    local kinds={}
    for _,id in ipairs(blueprints or {}) do kinds[table.getn(kinds)+1]=self:BlueprintKind(id) end
    if type(EXPERIMENTAL.SquadKind)=='function' then return EXPERIMENTAL.SquadKind(kinds) end
    local air,naval,other=0,0,0
    for _,kind in ipairs(kinds) do
        if kind=='air' then air=air+1 elseif kind=='naval' then naval=naval+1 else other=other+1 end
    end
    if air>0 and naval==0 and other==0 then return 'air' end
    if naval>0 and air==0 and other==0 then return 'naval' end
    return 'land'
end

-- The type of the squads a group makes: its template.
function Methods:GroupKind(g)
    local list={}
    for _,t in ipairs(g.template or {}) do list[table.getn(list)+1]=t.blueprint end
    return self:SquadKindOf(list)
end

function Methods:GroupRunning(g)
    return g.army==self.army and g.enabled==true and not g.fault and not g.paused
        and not g.completed and g.rally~=nil
end

-- The squad types the player's running groups produce: the `factories` of the
-- model's mixture rule (a Soul Ripper leads land squads only when there is no
-- air factory group at all).
function Methods:WaveFactories()
    local kinds={}
    for _,g in ipairs(self.groups or {}) do
        if self:GroupRunning(g) and table.getn(g.template or {})>0 then kinds[self:GroupKind(g)]=true end
    end
    return kinds
end

-- Is a full squad of this type held for the wave right now?  The answer is the
-- model's (EXPERIMENTAL.Holds): an identified experimental of a matching type,
-- or one whose own type the player has no factory for.
-- v191: the leaders are the identified experimentals AND the SACUs standing
-- as leaders (WaveLeaders), and a squad below the bar of its type
-- (WaveTierBar) is not held -- `tier` is the squad's own, nil when the caller
-- does not know it. The fourth result is the bar, for the log.
function Methods:WaveHoldDecision(kind,tier)
    local zone=self:ExperimentalZone()
    if zone.wave==false then return false,'wave_off' end
    if type(EXPERIMENTAL.Holds)~='function' then return false,'no_model' end
    local bar=self:WaveTierBar(kind)
    local ok,word,mixed=EXPERIMENTAL.Holds(self:WaveLeaders(),kind,self:WaveFactories())
    if not ok then return false,word,false,bar end
    if tier~=nil and type(SACU.Below)=='function' and SACU.Below(tier,bar) then
        return false,'tier',false,bar
    end
    return true,word,mixed==true,bar
end

-- The squads a wave may take.  v177 (owner's design, 2026-12-29): they are the
-- full squads the assembler HELD for the wave (`experimental_hold`, entries with
-- `wave=<squad id>` standing at the rally); a group may hold several while its
-- factory builds the next one.  Nothing is taken from a paused, faulty or
-- completed group, and a group with no held squad is not a squad: the wave
-- never invents one.  Three results: the groups with held squads (one record per
-- group, the identity the panel and the merges use), the groups whose next
-- squad is still forming (so the wait can be explained), and the held squads one
-- by one in the order the wave takes them (`batches`).  An explicit
-- `experimental_wave_issue` with nothing held takes the forming squads too.
function Methods:WaveSquads()
    local merged=self.experimentalMerges and self:ExperimentalMergeIndex() or {}
    local list,forming,batches={},{},{}
    for _,g in ipairs(self.groups or {}) do
        if self:GroupRunning(g) then
            local held,formingHeld,byBatch=0,0,{}
            -- v191: a SACU standing as a leader is held too (`entry.wave`), but
            -- it is nobody's squad: its batch is kept apart and counted by
            -- SacuLeaders, never here.
            local leaderBatch={}
            for _,batch in ipairs(g.waveSquads or {}) do
                if batch.sacuLead then leaderBatch[batch.id]=true end
            end
            for _,entry in ipairs(g.units or {}) do
                if entry.phase=='held' then
                    if entry.wave then
                        byBatch[entry.wave]=(byBatch[entry.wave] or 0)+1
                        if not leaderBatch[entry.wave] then held=held+1 end
                    else
                        formingHeld=formingHeld+1
                    end
                end
            end
            -- A held squad whose units are all gone is forgotten here.
            local squads,remaining={},{}
            for _,batch in ipairs(g.waveSquads or {}) do
                if batch.sacuLead then
                    remaining[table.getn(remaining)+1]=batch
                elseif (byBatch[batch.id] or 0)>0 then
                    batch.units=byBatch[batch.id]
                    squads[table.getn(squads)+1]=batch
                    remaining[table.getn(remaining)+1]=batch
                end
            end
            g.waveSquads=remaining
            local ready,total=squadReadiness(g)
            local complete=formingHeld>0 and total>0 and ready>=total
            if formingHeld>0 and not complete then
                forming[table.getn(forming)+1]={id=g.id,ready=ready,total=total}
            end
            local explicitForming=held==0 and formingHeld>0 and self.experimentalWaveWant==true
            if held>0 or explicitForming then
                -- v156: the owner's formula needs three more numbers per squad --
                -- the mark, the anti-air tier and the heavy count.
                local rank=self:SquadRank(g)
                local mark=self:ExperimentalZone().mark
                local record={id=g.id,
                    center={g.rally[1],g.rally[2] or 0,g.rally[3]},
                    sent=false,manual=false,held=held+(explicitForming and formingHeld or 0),object=g,
                    ready=ready,total=total,complete=held>0,
                    squads=squads,count=table.getn(squads),
                    kind=squads[1] and squads[1].kind or self:GroupKind(g),
                    explicit=mark~=nil and EXPERIMENTAL.SameId
                        and EXPERIMENTAL.SameId(mark,g.id) or false,
                    aaTier=rank.aaTier or 0,heavy=rank.heavy,
                    tier=rank.tier or 0,tierTotal=(rank.heavy and rank.heavy.score) or 0,
                    merged=merged[g.id]~=nil}
                -- v191: the bar of the wave is checked again here: a squad held
                -- under a lower bar (a T3 group enabled since) is not offered to
                -- the wave; WaveHoldCheck releases it after the grace.
                local bar=self:WaveTierBar(record.kind)
                local offered={}
                for _,batch in ipairs(record.squads) do
                    if batch.tier==nil or type(SACU.Below)~='function' or not SACU.Below(batch.tier,bar) then
                        offered[table.getn(offered)+1]=batch
                    end
                end
                record.squads=offered; record.count=table.getn(offered)
                if explicitForming then
                    -- The forming squad as one batch of its own (`batch=0`): the
                    -- player's explicit wish, as v175 had it.
                    record.squads={{id=0,kind=record.kind,units=formingHeld,tick=0}}
                    record.count=1
                end
                if record.count>0 then list[table.getn(list)+1]=record end
            end
        end
    end
    -- v154: the squads an experimental already leads are the first in line, so the
    -- wave takes them and not two other ones; everything else keeps the old order.
    table.sort(list,function(a,b)
        if (a.merged==true)~=(b.merged==true) then return a.merged==true end
        return (a.id or 0)<(b.id or 0)
    end)
    -- v162 (owner's answer, 2026-12-27): anti-air is ONE squad for the whole group --
    -- «на всю группу один сквад с ПВО, будь то 1 экспа или 3». The model promotes one
    -- squad, the best by tier, and leaves the rest to the heavy ranking; the count is
    -- logged so a game can be audited, and a group without anti-air is not refused.
    if type(EXPERIMENTAL.GroupOrder)=='function' then
        local ordered,aa=EXPERIMENTAL.GroupOrder(list)
        if type(ordered)=='table' then list=ordered end
        if type(aa)=='table' then
            local key=tostring(aa.id)..'/'..tostring(aa.tier)..'/'..tostring(aa.count)
            if self.experimentalAaKey~=key then
                self.experimentalAaKey=key
                experimentalLog('experimental_aa','id='..tostring(aa.id)
                    ..' tier='..tostring(aa.tier)..' squads_with_aa='..tostring(aa.count)
                    ..' rule=one_per_group')
            end
        end
    end
    -- v177: the held squads one by one, in the order of the groups above and the
    -- oldest squad of a group first.  Each item names its group (`id`, what the
    -- panel and the merges know) and its own squad (`batch`).
    for _,record in ipairs(list) do
        for _,batch in ipairs(record.squads or {}) do
            batches[table.getn(batches)+1]={id=record.id,batch=batch.id,kind=batch.kind or record.kind,
                units=batch.units or 0,tick=batch.tick,object=record.object,center=record.center,
                forward=batch.forward,record=batch,
                sent=false,manual=false,merged=record.merged,explicit=record.explicit,
                aaTier=record.aaTier,heavy=record.heavy,tier=record.tier,tierTotal=record.tierTotal,
                squadTier=batch.tier}
        end
    end
    return list,forming,batches
end

-- The plan of the next wave, or the reason there is none.  v177: the leaders and
-- the squads are matched by their type of movement (EXPERIMENTAL.Match), and the
-- wave waits until ALL `take` squads of that type stand held at their rallies --
-- "ждёт все N отрядов".  The sixth result is the progress the panel and the log
-- show: how many squads are held of how many, for which type, and whether the
-- match is a mixture.
function Methods:ExperimentalWavePlan()
    local qualified=self:ExperimentalQualified()
    local zone=self:ExperimentalZone()
    -- v154: the formation is the player's choice in the panel (11.2), the wide
    -- front is the default, and it reaches the order through the plan.
    local squads,forming,batches=self:WaveSquads()
    -- v191: the SACUs standing as leaders lead too; the experimentals come
    -- first in the list, and the match by type keeps each kind's own wave.
    local everybody=self:WaveLeaders(qualified)
    local leaders,items,match=everybody,batches,nil
    if type(EXPERIMENTAL.Match)=='function' then
        match=EXPERIMENTAL.Match(everybody,batches,self:WaveFactories(),zone.take)
        if match then leaders,items=match.leaders,match.squads end
    end
    local plan,reason
    if type(EXPERIMENTAL.Formation)=='function' then
        plan,reason=EXPERIMENTAL.Plan(leaders,items,zone.take,zone.formation)
    else
        plan,reason=EXPERIMENTAL.Plan(leaders,items,zone.take)
    end
    if plan and not plan.formation then plan.formation=zone.formation or 'AttackFormation' end
    local take=EXPERIMENTAL.Take and EXPERIMENTAL.Take(zone.take) or (plan and plan.take) or zone.take or 2
    local progress={held=table.getn(items or {}),take=take,
        kind=match and match.kind or nil,mixed=match~=nil and match.mixed==true,
        -- v178: the matched leaders and squads, for the pairs sent ahead; how
        -- many of the held squads already stand (or walk) near the experimental.
        leaders=match and match.leaders or nil,squads=match and match.squads or nil,forwarded=0}
    for _,item in ipairs(items or {}) do
        if item.forward then progress.forwarded=progress.forwarded+1 end
    end
    if plan then
        plan.kind=progress.kind; plan.mixed=progress.mixed
        -- All of them or none: an explicit `experimental_wave_issue` is the
        -- player's own hand and goes with what stands there.
        if table.getn(plan.squads or {})<take and not self.experimentalWaveWant then
            plan,reason=nil,'squads_forming'
        end
    end
    -- v175: "no squads" while squads are forming at their rallies is a wait with
    -- a visible count, not the same word as "nothing is held anywhere".
    if not plan and reason=='no_squads' and (table.getn(forming or {})>0 or progress.held>0) then
        reason='squads_forming'
    end
    -- v175: no experimental because there is no zone to look in is said so, not
    -- as "none identified".
    if not plan and reason=='no_experimental' and table.getn(self:ExperimentalScanAreas())==0 then
        reason='no_area'
    end
    return plan,reason,qualified,forming,squads,progress
end

function Methods:ScanExperimentals()
    local tick=GetGameTick()
    if self.experimentalScanTick and tick-self.experimentalScanTick<EXPERIMENTAL_SCAN then return end
    self.experimentalScanTick=tick
    local near,source=self:ExperimentalScanList()
    if not near then
        -- The v150 path, kept as the fallback: no brain, or the engine call did not
        -- answer. A nil list is "cannot look", never "there is nothing".
        local size=ScenarioInfo and ScenarioInfo.size or {8192,8192}
        local ok,rect=D.Pcall(GetUnitsInRect,0,0,size[1],size[2])
        if ok and type(rect)=='table' then near,source=rect,'rect' end
    end
    if not near then
        if not self.experimentalScanWarned then
            self.experimentalScanWarned=true
            WARN('[PSG_PLAYTEST] experimental_scan_unavailable')
        end
        return
    end
    local zone=self:ExperimentalZone()
    -- SCD's cheap filter first: a rectangle around the shape, before any blueprint
    -- is read. An unplaced zone has no rectangle.
    local bounds=EXPERIMENTAL.Bounds and EXPERIMENTAL.Bounds(zone,EXPERIMENTAL_SCAN_MARGIN) or nil
    -- v175 (owner, 2026-12-28; TRAJECTORY.md 11 and 11.3): the sweep is the zone
    -- the player drew and nothing else; without a zone nothing is registered.
    -- v160 had kept "identified wherever it stands" from v150, and game_28338422
    -- showed where that leads: three cheat-spawned Paragons registered at tick
    -- 325 with `areas=0`, a Fatboy registered 27 outside the zone.
    local areas=self:ExperimentalScanAreas()
    self.experimentals=self.experimentals or {}
    self.experimentalObjects=self.experimentalObjects or {}
    local found,objects,outside={},{},{}
    for _,u in ipairs(near) do
        local entryOk,entry=D.Pcall(function()
            if u:IsDead() or not (u:GetArmy()==self.army) then return nil end
            local pos=u:GetPosition()
            if type(pos)~='table' then return nil end
            if bounds and EXPERIMENTAL.IsInsideBounds
                and not EXPERIMENTAL.IsInsideBounds(bounds,pos[1],pos[3]) then return nil end
            local inArea,areaSource=false,'none'
            if type(EXPERIMENTAL.InArea)=='function' then
                inArea,areaSource=EXPERIMENTAL.InArea(areas,pos[1],pos[3])
            end
            local bp=u:GetBlueprint()
            if not (EXPERIMENTAL.IsExperimental and EXPERIMENTAL.IsExperimental(bp)) then return nil end
            -- SCD reads both: the idle state and the queue. Neither is assumed, and
            -- both are published so the panel can show why a leader waits.
            local qOk,q=D.Pcall(function() return u:GetCommandQueue() end)
            return {id=u:GetEntityId(),blueprint=bp.BlueprintId,
                -- v155: the owner's categorisation, read once, at the scan.
                kind=EXPERIMENTAL.Kind and EXPERIMENTAL.Kind(bp) or 'land',
                position={pos[1],pos[2],pos[3]},
                idle=u:IsIdleState()==true,
                queueEmpty=qOk and type(q)=='table' and next(q)==nil or false,
                inArea=inArea==true,area=areaSource,
                areaDistance=EXPERIMENTAL.AreaDistance and EXPERIMENTAL.AreaDistance(areas,pos[1],pos[3]) or 0}
        end)
        if entryOk and type(entry)=='table' then
            if entry.inArea==true then
                -- Keep every valid candidate until after sorting.  Limiting here
                -- would make the engine's unspecified list order choose the survivors.
                found[table.getn(found)+1]=entry
                objects[entry.id]=u
            else
                outside[table.getn(outside)+1]=entry
            end
        end
    end
    -- An experimental outside every area is not a candidate. It is logged once
    -- (E-19): when first seen outside, not on every pass, so a game log still
    -- says "the sweep saw it and left it".
    local seenOutside,previousOutside={},self.experimentalOutside or {}
    for index=1,table.getn(outside) do
        local entry=outside[index]
        seenOutside[entry.id]=true
        if not previousOutside[entry.id] then
            LOG('[PSG_ASSEMBLY] tick='..tostring(tick)..' event=experimental_outside'
                ..' id='..tostring(entry.id)..' bp='..tostring(entry.blueprint)
                ..' idle='..tostring(entry.idle==true)
                ..' d='..string.format('%.0f',tonumber(entry.areaDistance) or 0)
                ..' areas='..tostring(table.getn(areas)))
        end
    end
    self.experimentalOutside=seenOutside
    -- GetListOfUnits promises no order at all; both clients sort the same way.
    -- [DESYNC-FIX Z8][ИНВАРИАНТ] Порядок выдачи GetUnitsInRect/GetListOfUnits не
    -- контрактен. Здесь он безопасен: все кандидаты собраны, отсортированы по
    -- EntityId, и только потом усечены до EXPERIMENTAL_SCAN_MAX. НЕ усекать до
    -- сортировки и НЕ ранжировать без ключа EntityId. См. REPORT.md §4.5.
    table.sort(found,function(a,b)
        if type(EXPERIMENTAL.IdOrder)=='function' then return EXPERIMENTAL.IdOrder(a.id,b.id) end
        return tostring(a.id)<tostring(b.id)
    end)
    if table.getn(found)>EXPERIMENTAL_SCAN_MAX then
        local kept,selected={},{}
        for index=1,EXPERIMENTAL_SCAN_MAX do
            local entry=found[index]
            kept[index]=entry; selected[entry.id]=true
        end
        for id in pairs(objects) do
            if not selected[id] then objects[id]=nil end
        end
        found=kept
    end
    local previous=self.experimentals or {}
    -- v160 (E-19): the candidates are logged BEFORE the registry takes them, so a
    -- game log reads as "what the sweep saw", not "what it decided". One line per
    -- newly seen experimental or one whose area verdict changed -- not one per pass.
    for index=1,table.getn(found) do
        local entry=found[index]
        local old=previous[entry.id]
        if not old or (old.area or 'none')~=entry.area then
            LOG('[PSG_ASSEMBLY] tick='..tostring(tick)..' event=experimental_candidate'
                ..' id='..tostring(entry.id)..' bp='..tostring(entry.blueprint)
                ..' idle='..tostring(entry.idle==true)
                ..' queue='..(entry.queueEmpty and 'empty' or 'busy')
                ..' in_area='..tostring(entry.inArea==true)
                ..' source='..tostring(entry.area)
                ..' d='..string.format('%.0f',tonumber(entry.areaDistance) or 0)
                ..' areas='..tostring(table.getn(areas)))
        end
    end
    -- An older harness (or another build of the model) may not answer Registry: the
    -- registry is then built right here, with the same rules.
    local registry,lost={},{}
    if type(EXPERIMENTAL.Registry)=='function' then
        registry,lost=EXPERIMENTAL.Registry(found,previous,tick)
    else
        for _,entry in ipairs(found) do
            local old=previous[entry.id]
            entry.since=old and old.since or tick
            entry.leads=old and old.leads or {}
            registry[entry.id]=entry
        end
        for id,entry in pairs(previous) do
            if not registry[id] then lost[table.getn(lost)+1]=entry end
        end
    end
    for _,entry in ipairs(lost) do
        LOG('[PSG_PLAYTEST] event=experimental_lost id='..tostring(entry.id)
            ..' bp='..tostring(entry.blueprint)..' since='..tostring(entry.since or 0))
    end
    for _,entry in ipairs(found) do
        if not previous[entry.id] then
            LOG('[PSG_PLAYTEST] event=experimental_registered id='..tostring(entry.id)
                ..' bp='..tostring(entry.blueprint)..' since='..tostring(tick)
                ..' source='..tostring(source))
        end
    end
    self.experimentals=registry
    self.experimentalObjects=objects
end

-- The panel reads the registry as plain data: no unit objects leave the sim. The
-- registry is a map keyed by id, so it is read with `pairs` and sorted here -- v150
-- read it with ipairs and quietly published an empty list.
function Methods:ExperimentalList()
    local rows={}
    for _,entry in pairs(self.experimentals or {}) do
        rows[table.getn(rows)+1]=entry
    end
    table.sort(rows,function(a,b)
        if type(EXPERIMENTAL.IdOrder)=='function' then return EXPERIMENTAL.IdOrder(a.id,b.id) end
        return tostring(a.id)<tostring(b.id)
    end)
    local out={}
    for _,entry in ipairs(rows) do
        local leads={}
        for _,groupId in ipairs(entry.leads or {}) do leads[table.getn(leads)+1]=groupId end
        out[table.getn(out)+1]={id=entry.id,blueprint=entry.blueprint,since=entry.since,
            position=entry.position,idle=entry.idle==true,queueEmpty=entry.queueEmpty==true,
            leads=leads}
    end
    return out
end

-- v154: the merge (TRAJECTORY.md 11.1). One experimental takes the two nearest
-- squads and leads them; the player presses the button, nothing is captured by
-- itself. The state lives next to the zone and travels with it: same revision,
-- same snapshot, same refusal for a press on a stale picture.
function Methods:ExperimentalMerges()
    self.experimentalMerges=self.experimentalMerges or {}
    return self.experimentalMerges
end

-- Squad id -> the experimental that leads it (11.1: one experimental per squad).
function Methods:ExperimentalMergeIndex()
    if type(EXPERIMENTAL.MergeIndex)=='function' then
        return EXPERIMENTAL.MergeIndex(self:ExperimentalMerges())
    end
    local index={}
    for _,record in pairs(self:ExperimentalMerges()) do
        for _,id in ipairs(record.squads or {}) do index[id]=record.lead end
    end
    return index
end

-- v155: the route a merged squad would walk, as the v147 passability model wants
-- it -- `{points=..., filter=...}`. The squad's own trajectory wins when it has
-- one; otherwise its route steps become the points. Every kind is allowed on this
-- pseudo-route: whether a unit may walk a point is the per-unit rule's business,
-- not the player's type switches.
function Methods:MergeWalkRoute(g)
    local route=g.trajectoryRoute
    if type(route)=='table' and type(route.points)=='table' and table.getn(route.points)>=2
        and type(route.filter)=='table' then
        return route
    end
    local ok,steps=D.Pcall(function() return self:Route(g) end)
    if not ok or type(steps)~='table' or table.getn(steps)==0 then return nil end
    local points={}
    for _,step in ipairs(steps) do
        local point=step.position
        if type(point)=='table' then
            points[table.getn(points)+1]={point[1],point[2] or 0,point[3]}
        end
    end
    if table.getn(points)<2 then return nil end
    return {points=points,filter={air=true,land=true,water=true,amphibious=true}}
end

local function MergeWalkSignature(g,points,steps)
    local n=table.getn(points)
    local last=points[n]
    local x,z=0,0
    if last then x,z=last[1] or 0,last[3] or 0 end
    return tostring(n)..':'..string.format('%.0f:%.0f',tonumber(x) or 0,tonumber(z) or 0)
        ..':'..tostring(table.getn(g.units or {}))
        ..':'..tostring((g.trajectoryRoute and g.trajectoryRoute.revision) or 0)
        ..':'..tostring(table.getn(steps or {}))
        ..':'..tostring(g.trajectoryUnfit and 1 or 0)
end

-- v155, the owner's question about 11.1 item 4: v154 only asked "does the squad
-- have a route and is it not marked unfit". That is not what the owner's model
-- says -- going through the points is each unit's own business (v147): air goes
-- anywhere, amphibious and hover anywhere, a naval unit on water only, everything
-- else on land only. So the walk is checked here too, per unit, and the answer is
-- part of "who is fit".
--
-- The picker asks for every candidate on every render, so the answer is cached on
-- the group and recomputed only when the route, the squad or its marks change. It
-- is a screen, not a promise: dispatch still filters per unit (v147).
function Methods:SquadWalksMerge(squad)
    local g=squad and squad.object
    if not g then return false,'no_group' end
    if type(TRAJECTORY.Select)~='function' then return true,'no_model' end
    local route=self:MergeWalkRoute(g)
    if not route then return false,'no_route' end
    local okSteps,steps=D.Pcall(function() return self:Route(g) end)
    if not okSteps then steps=nil end
    local sig=MergeWalkSignature(g,route.points,steps)
    local cache=g.mergeWalk
    if type(cache)=='table' and cache.sig==sig then return cache.ok,cache.reason end
    local env=trajectoryEnv() -- v194: relative to the water surface
    local entries={}
    for _,entry in ipairs(g.units or {}) do
        local got,blueprint=D.Pcall(function() return entry.object:GetBlueprint() end)
        entries[table.getn(entries)+1]={unit=entry.object,blueprint=got and blueprint or nil}
    end
    local fit,excluded=TRAJECTORY.Select(route,entries,env)
    local count=table.getn(entries)
    local walks=type(fit)=='table' and count>0 and table.getn(fit)==count
    local reason=nil
    if not walks then
        local first=excluded and excluded[1]
        reason=first and tostring(first.reason) or 'no_units'
    end
    g.mergeWalk={sig=sig,ok=walks,reason=reason}
    return walks,reason
end

-- v191 (owner, 2026-12-31): «пусть САКУ объединяет два отряда, только T3, по
-- той же схеме, что и ударный отряд с экспой». The lone SACU of a quantum gate
-- -- a squad that is one unit by plan -- is not a squad: it is a LEADER of the
-- wave, exactly as an identified experimental is (v177). It stands at its own
-- rally (held, `entry.wave`, a `sacuLead` record in `g.waveSquads`) while the
-- gate builds the next one; full squads are held for it as they are for an
-- experimental; when `take` of them stand held, the SACU and all of them leave
-- in one formation along the squads' route (ExperimentalWaveTick). The walk
-- of v190 (join the nearest squad) is gone with this.
--
-- «Только T3»: a held squad carries its tier (the highest TECH among its
-- units, SACU.SquadTier) and the wave has a bar per type of squad -- the
-- highest tier the running groups of that type build (SACU.Bar over their
-- plan lists; a plan of one unit sets none). A full squad below the bar is
-- not held: it goes by its own route and says so once
-- (`experimental_hold_skipped reason=tier`). With T3 factories the bar is 3
-- and nothing below T3 joins a wave -- the experimental's wave included:
-- game_28348475 (v188) left at tick 19794 with a lone SACU and twelve T2
-- Blaze while the ten Harbingers of the same group were next in the queue.
local function sacuPlanTotal(g)
    local total=0
    for _,count in pairs(g.required or {}) do total=total+count end
    return total
end

-- The tier of a list of blueprint ids, through the engine's own tables.
function Methods:SquadTierOf(blueprints)
    if type(SACU.SquadTier)~='function' then return 0 end
    local tables={}
    for _,id in ipairs(blueprints or {}) do
        local bp=type(__blueprints)=='table' and __blueprints[id] or nil
        if type(bp)=='table' then tables[table.getn(tables)+1]=bp end
    end
    return SACU.SquadTier(tables)
end

-- The bar of the wave for squads of this type: the highest tier among the
-- squads the running groups of that type build. One pass per tick.
function Methods:WaveTierBar(kind)
    kind=kind or 'land'
    local tick=GetGameTick()
    if self.waveBarTick~=tick or type(self.waveBar)~='table' then
        self.waveBarTick=tick; self.waveBar={}
    end
    if self.waveBar[kind]~=nil then return self.waveBar[kind] end
    local plans={}
    for _,g in ipairs(self.groups or {}) do
        if self:GroupRunning(g) and self:GroupKind(g)==kind then
            for _,plan in ipairs(g.plans or {}) do
                local ids,units={},0
                for _,item in ipairs(plan.items or {}) do
                    ids[table.getn(ids)+1]=item.blueprint
                    units=units+(tonumber(item.count) or 0)
                end
                plans[table.getn(plans)+1]={tier=self:SquadTierOf(ids),units=units}
            end
        end
    end
    local bar=type(SACU.Bar)=='function' and SACU.Bar(plans) or 0
    self.waveBar[kind]=bar
    return bar
end

-- The SACUs that lead a wave right now, as leader records of the shape the
-- experimental's plan uses (`id`, `kind`, `position`, `idle`), plus the unit
-- and its group for the order and the retirement. A record whose unit is gone
-- (killed, released by the player) is dropped here.
function Methods:SacuLeaders()
    -- Once per tick: the hold decisions of every group ask for the list, and
    -- a SACU answers its position through the engine. SacuLead and SacuDepart
    -- drop the cache in their tick.
    local tick=GetGameTick()
    if self.sacuLeadersTick==tick and type(self.sacuLeadersList)=='table' then return self.sacuLeadersList end
    local list={}
    for _,g in ipairs(self.groups or {}) do
        if self:GroupRunning(g) and type(g.waveSquads)=='table' then
            local kept,dropped={},0
            for _,batch in ipairs(g.waveSquads) do
                if batch.sacuLead then
                    local entry=nil
                    for _,e in ipairs(g.units or {}) do
                        if e.wave==batch.id then entry=e; break end
                    end
                    local u=entry and entry.object or nil
                    if entry and own(u,self.army) then
                        kept[table.getn(kept)+1]=batch
                        local okAt,at=D.Pcall(function() return u:GetPosition() end)
                        local okId,id=D.Pcall(function() return u:GetEntityId() end)
                        list[table.getn(list)+1]={id=okId and id or batch.unit,
                            blueprint=batch.blueprint,kind=SACU.WAVE_KIND or 'land',
                            position=okAt and type(at)=='table' and {at[1],at[2],at[3]} or nil,
                            idle=unitIdle(u)==true,reason='sacu',sacu=true,
                            object=u,group=g,entry=entry,batch=batch.id}
                    else
                        dropped=dropped+1
                    end
                else
                    kept[table.getn(kept)+1]=batch
                end
            end
            if dropped>0 then
                g.waveSquads=kept
                assemblyLog(g,'sacu_lead_lost','count='..tostring(dropped)
                    ..' held_squads='..tostring(table.getn(kept)))
            end
        end
    end
    table.sort(list,function(a,b)
        if type(EXPERIMENTAL.IdOrder)=='function' then return EXPERIMENTAL.IdOrder(a.id,b.id) end
        return tostring(a.id)<tostring(b.id)
    end)
    self.sacuLeadersTick=tick; self.sacuLeadersList=list
    return list
end

-- Everybody who leads a wave: the identified experimentals first, then the
-- SACUs. `qualified` may be passed in by a caller that has it already.
function Methods:WaveLeaders(qualified)
    local list={}
    local experimentals=qualified or self:ExperimentalQualified()
    local sacus=self:SacuLeaders()
    for _,entry in ipairs(experimentals) do list[table.getn(list)+1]=entry end
    for _,entry in ipairs(sacus) do list[table.getn(list)+1]=entry end
    return list
end

-- The unit of a leader record: a SACU carries its own, an experimental is
-- looked up in the scan's objects.
function Methods:LeaderObject(leader)
    if type(leader)~='table' then return nil end
    if leader.object then return leader.object end
    return self.experimentalObjects and self.experimentalObjects[leader.id] or nil
end

-- One `sacu_lead_skipped` line per reason, not one per tick (E-19).
local function sacuSkip(g,why,detail)
    local key=tostring(why)..'/'..tostring(detail)
    if g.sacuSkipKey==key then return end
    g.sacuSkipKey=key
    assemblyLog(g,'sacu_lead_skipped','reason='..tostring(why)..(detail and (' '..detail) or ''))
end

-- Is this full squad a lone SACU? Called by WaveHold before the squad rule.
-- Returns the entry of the unit, or nil and the word.
function Methods:SacuLeaderOf(g,chosen)
    if type(SACU.Leader)~='function' then return nil,'module' end
    if table.getn(chosen or {})~=1 then return nil,'count' end
    local entry=nil
    for _,e in ipairs(g.units or {}) do
        if e.object==chosen[1] then entry=e; break end
    end
    if not entry then return nil,'count' end
    -- The unit's own blueprint table; the engine's table of the id when the
    -- unit's answer carries no categories (a harness, a mocked unit).
    local got,blueprint=D.Pcall(function() return entry.object:GetBlueprint() end)
    if not got or type(blueprint)~='table' or (blueprint.CategoriesHash==nil and blueprint.Categories==nil) then
        local known=type(__blueprints)=='table' and __blueprints[entry.blueprint] or nil
        if type(known)=='table' then blueprint=known end
    end
    local ok,why=SACU.Leader({{blueprint=type(blueprint)=='table' and blueprint or nil}},sacuPlanTotal(g))
    if not ok then return nil,why,entry end
    return entry
end

-- The lone SACU becomes a leader: held at its rally like a squad of the wave
-- (`entry.wave`, so the keep pass, the takeover quota and the production count
-- treat it as v177 treats a held squad), and the gate goes on to its next one.
-- Returns true when it was held.
function Methods:SacuLead(g,entry)
    local zone=self:ExperimentalZone()
    -- With the wave off the SACU is a squad of one by its own route, in
    -- silence (the wave's own lines are silent on wave_off too).
    if zone.wave==false then return false end
    if self:AdvanceCompletes(g) then
        -- The last squad of a finite list: holding it would end the group with
        -- the SACU standing there (Advance drops every unit); it goes alone.
        sacuSkip(g,'last_squad')
        return false
    end
    g.sacuSkipKey=nil
    self.waveSquadSeq=(self.waveSquadSeq or 0)+1
    local seq=self.waveSquadSeq
    local tick=GetGameTick()
    entry.wave=seq; entry.waveTick=tick
    local okId,id=D.Pcall(function() return entry.object:GetEntityId() end)
    g.waveSquads=g.waveSquads or {}
    g.waveSquads[table.getn(g.waveSquads)+1]={id=seq,kind=SACU.WAVE_KIND or 'land',tick=tick,units=1,
        leader='sacu',mixed=false,plan=g.planIndex,sacuLead=true,
        unit=okId and id or nil,blueprint=entry.blueprint,tier=3}
    g.waveOrphanSince=nil
    self.sacuLeadersTick=nil
    assemblyLog(g,'sacu_lead','squad='..tostring(seq)..' unit='..(okId and tostring(id) or '?')
        ..' blueprint='..tostring(entry.blueprint)
        ..' bar='..tostring(self:WaveTierBar(SACU.WAVE_KIND or 'land'))
        ..' take='..tostring(zone.take))
    self.experimentalWaveCheck=nil
    self:Advance(g)
    return true
end

-- A SACU leader has left with its wave: out of the gate's list, counted as sent.
function Methods:SacuDepart(leader,squads,units)
    local g=leader.group
    if not g then return end
    local kept={}
    for _,entry in ipairs(g.units or {}) do
        if entry~=leader.entry then kept[table.getn(kept)+1]=entry end
    end
    g.units=kept
    g.sent=(g.sent or 0)+1
    local batches={}
    for _,batch in ipairs(g.waveSquads or {}) do
        if batch.id~=leader.batch then batches[table.getn(batches)+1]=batch end
    end
    g.waveSquads=batches
    self.sacuLeadersTick=nil
    self.sacuWaves=(self.sacuWaves or 0)+1
    assemblyLog(g,'sacu_wave','unit='..tostring(leader.id)..' squads='..tostring(squads)
        ..' units='..tostring(units))
end

-- What the panel shows about the rule: how many SACUs stand as leaders, the
-- bar of their squads, and how many left with a wave.
function Methods:SacuSnapshot()
    local leaders=0
    for _,g in ipairs(self.groups or {}) do
        if self:GroupRunning(g) then
            for _,batch in ipairs(g.waveSquads or {}) do
                if batch.sacuLead then leaders=leaders+1 end
            end
        end
    end
    return {leaders=leaders,bar=self:WaveTierBar(SACU.WAVE_KIND or 'land'),waves=self.sacuWaves or 0}
end


-- v156: what a squad is worth for the owner's formula of 11.5.2 -- the best
-- anti-air it carries and the heavy count per tier plus the summed weight -- read
-- from the v141 metric (HEAVY.Weigh) once per change of composition. The wave
-- asks for every candidate on every render, so the answer is cached on the group.
local function SquadRankSignature(g)
    local units=g.units or {}
    local parts={tostring(table.getn(units))}
    for index=1,table.getn(units) do
        if index>4 then break end
        parts[table.getn(parts)+1]=tostring(units[index].blueprint)
    end
    return table.concat(parts,':')
end

function Methods:SquadRank(g)
    local bundle={aaTier=0,heavy={t3=0,t2=0,t1=0,score=0}}
    if not g then return bundle end
    if type(HEAVY.Squad)~='function' then return bundle end
    local sig=SquadRankSignature(g)
    local cache=g.mergeRank
    if type(cache)=='table' and cache.sig==sig then return cache end
    local entries={}
    for _,unit in ipairs(g.units or {}) do
        local got,blueprint=D.Pcall(function() return unit.object:GetBlueprint() end)
        entries[table.getn(entries)+1]={blueprint=got and blueprint or nil,id=unit.blueprint}
    end
    bundle=HEAVY.Squad(entries)
    bundle.sig=sig
    g.mergeRank=bundle
    return bundle
end

-- The passability check of 11.1 item 4: the squad still has a route of its own,
-- the last passability pass did not mark it unfit, and every one of its units can
-- walk that route (v155; the per-unit walk used to be left to dispatch).
function Methods:SquadFitsMerge(squad)
    local g=squad and squad.object
    if not g then return false end
    local ok,route=D.Pcall(function() return self:Route(g) end)
    if not (ok and type(route)=='table' and table.getn(route)>0 and not g.trajectoryUnfit) then
        return false
    end
    local ran,walks=D.Pcall(function() return self:SquadWalksMerge(squad) end)
    return (not ran) or walks==true
end

function Methods:ExperimentalMergeSnapshot()
    local rows={}
    for _,record in pairs(self:ExperimentalMerges()) do
        rows[table.getn(rows)+1]={lead=record.lead,
            squads={record.squads[1],record.squads[2]},
            distance={record.distance[1] or 0,record.distance[2] or 0},
            state=record.state,since=record.since,
            word=type(EXPERIMENTAL.MergeWord)=='function' and EXPERIMENTAL.MergeWord(record) or ''}
    end
    table.sort(rows,function(a,b)
        if type(EXPERIMENTAL.IdOrder)=='function' then return EXPERIMENTAL.IdOrder(a.lead,b.lead) end
        return tostring(a.lead)<tostring(b.lead)
    end)
    return rows
end

function Methods:ExperimentalMergeWord(record)
    if type(EXPERIMENTAL.MergeWord)=='function' then return EXPERIMENTAL.MergeWord(record) end
    return 'lead='..tostring(record.lead)
end

-- Which experimental the button takes. The model's first identified one, in id
-- order; a specific one can be named in the action, and the panel does not yet
-- offer that choice (NOTES.md).
-- v155: what the picker offers, in the owner's order (amphibious, air, naval,
-- land, mixture last) with the two squads each one would take right now.
function Methods:ExperimentalSuggest()
    local qualified=self:ExperimentalQualified()
    local list
    if type(EXPERIMENTAL.Suggest)=='function' then
        list=EXPERIMENTAL.Suggest(qualified,self:WaveSquads(),
            function(squad) return self:SquadFitsMerge(squad) end)
    else
        list={}
        for index=1,table.getn(qualified) do
            list[index]={id=qualified[index].id,kind='land',squads={},distance={},fits=false}
        end
    end
    local pick,reason
    if type(EXPERIMENTAL.Suggested)=='function' then pick,reason=EXPERIMENTAL.Suggested(list)
    else pick,reason=list[1],(list[1]==nil and 'no_experimental' or nil) end
    -- v155: the two squads that would come next. The owner's picture has them
    -- below the ones the picked experimental takes, so the player can see what
    -- the wave would grow into.
    local spare={}
    if pick then
        local used={}
        for _,id in ipairs(pick.squads or {}) do used[id]=true end
        -- E-45 (game_28340317, tick 7272): the game's `ipairs` is one function
        -- for the first call and for every step, and ANY second argument puts
        -- it in step mode.  WaveSquads returns two values, so `ipairs(self:
        -- WaveSquads())` handed it (list, forming) and the loop received no
        -- iterator: "loop over expected but got nil", every snapshot failed and
        -- the panel said "Не удалось обновить каталог" until the game ended.
        local candidates=self:WaveSquads()
        for _,squad in ipairs(candidates) do
            -- v173: four squad cells are two picked squads plus two spares.
            -- The later four-group layout replaces the v167 three-spare sketch.
            if table.getn(spare)>=2 then break end
            if not used[squad.id] then spare[table.getn(spare)+1]=squad.id end
        end
    end
    return list,pick,reason,qualified,spare
end

-- v157: the squads the pair would be taken from, and the two that would come
-- after them in the same order -- what the owner's "wait for a higher tier within
-- two squads" needs. nil when there is nothing to compare.
function Methods:ExperimentalWait(pick)
    if type(EXPERIMENTAL.Order)~='function' or type(EXPERIMENTAL.Wait)~='function' then
        return nil
    end
    if not pick or type(pick.squads)~='table' or table.getn(pick.squads)==0 then return nil end
    local candidates=self:WaveSquads()
    local byId={}
    for _,squad in ipairs(candidates) do byId[squad.id]=squad end
    local pair={}
    for _,id in ipairs(pick.squads) do
        local squad=byId[id]
        if squad then pair[table.getn(pair)+1]=squad end
    end
    if table.getn(pair)==0 then return nil end
    local origin=pick.distance and pick.distance[1] or nil
    local ordered=EXPERIMENTAL.Order(candidates,nil)
    local lastIndex=0
    for index=1,table.getn(ordered) do
        for _,squad in ipairs(pair) do
            if ordered[index]==squad and index>lastIndex then lastIndex=index end
        end
    end
    local ahead={}
    for index=lastIndex+1,table.getn(ordered) do
        ahead[table.getn(ahead)+1]=ordered[index]
    end
    local wait=EXPERIMENTAL.Wait(pair,ahead)
    if not wait then return nil end
    return {squad=wait.id,tier=wait.tier or 0,window=EXPERIMENTAL.WAIT_WINDOW or 2}
end

-- Which experimental the button takes: the one the player picked, or -- when the
-- panel has no pick of its own -- the first suggestion. Never "whatever the
-- registry listed first": the order is the owner's, and it moves as experimentals
-- come and go.
function Methods:ExperimentalMergeLead(data)
    local list,best=self:ExperimentalSuggest()
    local qualified=self:ExperimentalQualified()
    local wanted=data and data.lead
    if wanted~=nil then
        for _,entry in ipairs(qualified) do
            if EXPERIMENTAL.SameId and EXPERIMENTAL.SameId(entry.id,wanted) then return entry,'manual' end
        end
        return nil,'identify'
    end
    if not best then return nil,'identify' end
    for _,entry in ipairs(qualified) do
        if EXPERIMENTAL.SameId and EXPERIMENTAL.SameId(entry.id,best.id) then return entry,'auto' end
    end
    return nil,'identify'
end

function Methods:ExperimentalMergeAction(data,zone)
    local lead,why=self:ExperimentalMergeLead(data)
    if not lead then return Msg('experimental_invalid',{reason=why or 'identify'}) end
    -- v157: the owner's micro-rule -- an automatic pick waits for a squad of a
    -- higher tier that is within two squads of the pair. A squad the player named
    -- (or marked) is his choice and is not held back.
    if why~='manual' then
        local _,best=self:ExperimentalSuggest()
        local wait=self:ExperimentalWait(best)
        if wait then
            experimentalLog('experimental_merge_wait','lead='..tostring(lead.id)
                ..' reason=better_tier squad='..tostring(wait.squad)
                ..' tier='..tostring(wait.tier)..' window='..tostring(wait.window))
            return Msg('experimental_invalid',{reason='better_tier',squad=wait.squad,
                tier=wait.tier,window=wait.window})
        end
    end
    local pickWord=(why=='manual') and 'manual' or 'auto'
    -- v156: which word decided the first squad (11.5.2 item 5).
    local whyWord='heavy'
    local merges=self:ExperimentalMerges()
    local existing=merges[lead.id]
    if existing then
        return Msg('experimental_ok',{revision=zone.revision,lead=lead.id,state=existing.state,
            squads={existing.squads[1],existing.squads[2]},merged=true})
    end
    if type(EXPERIMENTAL.Merge)~='function' or type(EXPERIMENTAL.Leads)~='function' then
        return Msg('experimental_invalid',{reason='model'})
    end
    -- v160 (11.3): the queue is read again right before the merge is recorded. The
    -- scan may be up to one period old, and the player could have ordered the machine
    -- in between -- then it is his, and nothing is merged.
    local leadObject=self.experimentalObjects and self.experimentalObjects[lead.id]
    local okQueue,queue=false,nil
    if leadObject then
        okQueue,queue=D.Pcall(function() return leadObject:GetCommandQueue() end)
    end
    -- A merge is a command authorization, not just identification.  Without a
    -- live object or a readable queue there is no evidence that it is idle;
    -- never turn an unknown queue into permission to merge.
    if not okQueue or type(queue)~='table' then
        experimentalLog('experimental_candidate','id='..tostring(lead.id)..' result=queue_unknown')
        return Msg('experimental_invalid',{reason='queue_unknown'})
    elseif next(queue)~=nil then
        experimentalLog('experimental_candidate','id='..tostring(lead.id)..' result=busy')
        return Msg('experimental_invalid',{reason='busy'})
    end
    local chosen=EXPERIMENTAL.Leads(lead,self:WaveSquads(),
        function(squad) return self:SquadFitsMerge(squad) end,2)
    local tick=GetGameTick()
    local record,reason=EXPERIMENTAL.Merge(lead,chosen,tick,self:ExperimentalMergeIndex())
    if not record then
        experimentalLog('experimental_merge_failed','lead='..tostring(lead.id)
            ..' reason='..tostring(reason))
        return Msg('experimental_invalid',{reason=reason or 'squads'})
    end
    merges[record.lead]=record
    -- The registry row shows what the experimental leads; the group's own route
    -- and its "ready N/M" count are untouched, so nothing jumps in the panel.
    local entry=self.experimentals and self.experimentals[record.lead]
    if entry then entry.leads={record.squads[1],record.squads[2]} end
    self.experimentalWaveDone=nil
    zone.revision=zone.revision+1
    -- 11.5.2 item 5: the choice itself is logged, one line per squad, with the
    -- word that decided it (`explicit`, `aa3`..`aa1`, `heavy`).
    do
        local ranked={}
        local candidates=self:WaveSquads()  -- E-45: never `ipairs(f())` with two results
        for _,candidate in ipairs(candidates) do ranked[candidate.id]=candidate end
        local words={}
        for _,id in ipairs(record.squads or {}) do
            local candidate=ranked[id]
            local word='heavy'
            if type(EXPERIMENTAL.Reason)=='function' and candidate then
                word=EXPERIMENTAL.Reason(candidate)
            end
            words[table.getn(words)+1]=word
            experimentalLog('experimental_squad_pick','squad='..tostring(id)
                ..' reason='..tostring(word)
                ..' score='..tostring(candidate and candidate.heavy and candidate.heavy.score or 0)
                ..' lead='..tostring(record.lead))
        end
        whyWord=words[1] or 'heavy'
    end
    -- 11.4: the experimental goes on top of the plan, never into it. The sum is
    -- logged so a game can be audited: `plan` is what the two squads brought,
    -- `extra` is the experimental itself, `total` is what now walks.
    if type(EXPERIMENTAL.AbovePlan)=='function' then
        local planTotal=0
        for _,id in ipairs({record.squads[1],record.squads[2]}) do
            for _,group in ipairs(self.groups or {}) do
                if group.id==id then planTotal=planTotal+table.getn(group.units or {}) end
            end
        end
        local above=EXPERIMENTAL.AbovePlan(planTotal,true)
        if type(above)=='table' then
            experimentalLog('experimental_above_plan','plan='..tostring(above.plan)
                ..' extra='..tostring(above.extra)..' total='..tostring(above.total)
                ..' lead='..tostring(record.lead))
        end
    end
    experimentalLog('experimental_merge','lead='..tostring(record.lead)
        ..' pick='..tostring(pickWord)
        ..' kind='..tostring((self.experimentals and self.experimentals[record.lead]
            and self.experimentals[record.lead].kind) or 'land')
        ..' squads='..tostring(record.squads[1])..','..tostring(record.squads[2])
        ..' why='..tostring(whyWord)
        ..' d='..string.format('%.1f',record.distance[1] or 0)
        ..','..string.format('%.1f',record.distance[2] or 0)
        ..' formation='..tostring(zone.formation))
    return Msg('experimental_ok',{revision=zone.revision,lead=record.lead,state=record.state,
        squads={record.squads[1],record.squads[2]},formation=zone.formation})
end

-- Ending a merge. The two squads were never destroyed -- their groups kept their
-- own routes and their own units -- so giving them back is a matter of forgetting
-- the merge, which the wave reads on its next pass.
function Methods:ExperimentalSplit(data,zone,reason)
    local merges=self:ExperimentalMerges()
    local wanted=data and data.lead
    local key=nil
    if wanted~=nil then
        for id in pairs(merges) do
            if EXPERIMENTAL.SameId and EXPERIMENTAL.SameId(id,wanted) then key=id end
        end
    else
        local ids={}
        for id in pairs(merges) do ids[table.getn(ids)+1]=id end
        table.sort(ids,function(a,b)
            if type(EXPERIMENTAL.IdOrder)=='function' then return EXPERIMENTAL.IdOrder(a,b) end
            return tostring(a)<tostring(b)
        end)
        key=ids[1]
    end
    if key==nil then
        experimentalLog('experimental_split_failed','reason=no_merge')
        return Msg('experimental_invalid',{reason='no_merge'})
    end
    local record=merges[key]
    merges[key]=nil
    local entry=self.experimentals and self.experimentals[key]
    if entry then entry.leads={} end
    self.experimentalWaveDone=nil
    zone.revision=zone.revision+1
    local split
    if type(EXPERIMENTAL.Split)=='function' then split=EXPERIMENTAL.Split(record,reason)
    else split={lead=key,squads=record.squads or {},reason=reason or 'manual'} end
    local ids={}
    for _,id in ipairs(split.squads or {}) do ids[table.getn(ids)+1]=tostring(id) end
    experimentalLog('experimental_split','lead='..tostring(key)
        ..' squads='..table.concat(ids,',')..' reason='..tostring(split.reason))
    return Msg('experimental_ok',{revision=zone.revision,lead=key,reason=split.reason,
        squads=split.squads or {}})
end

-- Once per wave pass: a merge whose squad or leader is gone ends by itself, and
-- a merge whose two squads both stand at their rally is real (`led`). The four
-- words are the model's (`SPLIT_REASONS`), never invented here.
function Methods:ExperimentalMergeTick(zone)
    local merges=self:ExperimentalMerges()
    if next(merges)==nil then return end
    local byId={}
    local candidates=self:WaveSquads()  -- E-45: never `ipairs(f())` with two results
    for _,squad in ipairs(candidates) do byId[squad.id]=squad end
    local ended={}
    for id,record in pairs(merges) do
        local entry=self.experimentals and self.experimentals[id]
        if not entry then
            ended[table.getn(ended)+1]={id=id,reason='dead'}
        elseif zone.wave==false then
            ended[table.getn(ended)+1]={id=id,reason='disabled'}
        else
            local ok=true
            local held=0
            for _,squadId in ipairs(record.squads or {}) do
                local squad=byId[squadId]
                if not squad or not self:SquadFitsMerge(squad) then ok=false end
                if squad and (squad.held or 0)>0 then held=held+1 end
            end
            if not ok then
                ended[table.getn(ended)+1]={id=id,reason='unreachable'}
            elseif record.state~='led' and held>=table.getn(record.squads or {}) then
                record.state='led'
                experimentalLog('experimental_merge_ready','lead='..tostring(id)
                    ..' squads='..tostring(table.getn(record.squads or {}))
                    ..' held='..tostring(held))
            end
        end
    end
    table.sort(ended,function(a,b)
        if type(EXPERIMENTAL.IdOrder)=='function' then return EXPERIMENTAL.IdOrder(a.id,b.id) end
        return tostring(a.id)<tostring(b.id)
    end)
    for _,item in ipairs(ended) do self:ExperimentalSplit({lead=item.id},zone,item.reason) end
end

-- v153: one common formation for the whole wave. The owner's picture is three
-- experimentals and five squads ordered "in one formation at once", so the wave
-- gets ONE native formation order per route step, in the wide front the owner
-- chose as the standard. Every unit is checked for an idle, empty queue first: a
-- player's order is never overwritten. The units leave their group here, and the
-- group counts that as its own dispatch.
local function experimentalWaveSignature(plan)
    local parts={}
    for _,leader in ipairs(plan.leaders or {}) do
        parts[table.getn(parts)+1]='e'..tostring(leader.id)
    end
    for _,squad in ipairs(plan.squads or {}) do
        -- v177: the held squad itself, not only its group: the next wave of the
        -- same group behind the same leader is a new order.
        parts[table.getn(parts)+1]='s'..tostring(squad.id)..'.'..tostring(squad.batch or 0)
    end
    -- v154: the formation is part of the order, so a swap must re-issue it.
    parts[table.getn(parts)+1]='f'..tostring(plan.formation or 'AttackFormation')
    return table.concat(parts,',')
end

local function experimentalRetire(g,drop)
    local kept={}
    for _,entry in ipairs(g.units or {}) do
        if not drop[entry] then kept[table.getn(kept)+1]=entry end
    end
    g.units=kept
end

function Methods:ExperimentalWaveTick()
    local zone=self:ExperimentalZone()
    if zone.wave==false then return end
    local tick=GetGameTick()
    if self.experimentalWaveCheck and tick-self.experimentalWaveCheck<EXPERIMENTAL_WAVE_INTERVAL then return end
    self.experimentalWaveCheck=tick
    self:ScanExperimentals()
    -- v154: merges are re-checked before planning: a lost leader or a squad that
    -- can no longer walk frees the other one instead of dragging it along.
    if type(self.ExperimentalMergeTick)=='function' then self:ExperimentalMergeTick(zone) end
    local plan,reason,_,forming,_,progress=self:ExperimentalWavePlan()
    if not plan then
        local detail=''
        if reason=='squads_forming' then
            -- v178: a pair held at one rally goes ahead to the experimental.
            if progress then
                self:WaveForward(progress,zone,tick)
                progress.forwarded=0
                for _,item in ipairs(progress.squads or {}) do
                    if item.forward then progress.forwarded=progress.forwarded+1 end
                end
            end
            -- v177: how many squads stand held of how many the wave takes, for
            -- which type, and which squads are still forming.
            detail=' held='..tostring(progress and progress.held or 0)..'/'..tostring(progress and progress.take or 0)
                ..' kind='..tostring(progress and progress.kind or 'none')
                ..' forwarded='..tostring(progress and progress.forwarded or 0)
                ..' squads='..formingText(forming)
        end
        if self.experimentalWaveReason~=tostring(reason)..detail then
            self.experimentalWaveReason=tostring(reason)..detail
            experimentalLog('experimental_wave_wait','reason='..tostring(reason)..detail)
        end
        return
    end
    local signature=experimentalWaveSignature(plan)
    if self.experimentalWaveDone==signature and not self.experimentalWaveWant then return end
    -- Who goes: the held squads' units standing at their rally, plus the leaders.
    -- v177: exactly the squads of the plan (`batch`), not every held unit of the
    -- group -- the squad still forming next to them stays.  `batch=0` is the
    -- forming squad an explicit `experimental_wave_issue` takes.
    local taken,groups,leftBehind={},{},{}
    for _,squad in ipairs(plan.squads) do
        local g=squad.object
        if g and g.enabled and not g.fault and g.paused~=true and g.army==self.army then
            local mine={}
            for _,entry in ipairs(g.units or {}) do
                local ofSquad=(squad.batch or 0)==0 and entry.wave==nil or entry.wave==squad.batch
                if entry.phase=='held' and ofSquad and own(entry.object,self.army) then
                    -- v178: a unit still walking towards the experimental with its
                    -- pair is taken on the way ("перехват"): its queue is our own Move.
                    local onTheWay=false
                    if entry.forward~=nil then
                        local okQueue,q=D.Pcall(queue,entry.object)
                        onTheWay=okQueue and isOurForwardMove(q,entry.forward) or false
                    end
                    if unitIdle(entry.object) or onTheWay then
                        mine[table.getn(mine)+1]=entry
                    elseif (squad.batch or 0)>0 then
                        -- v178: a held unit the wave cannot take now (busy, or an
                        -- order of its own) is not kept for a wave that has left:
                        -- it joins the squad forming at the rally again.
                        leftBehind[table.getn(leftBehind)+1]={group=g,entry=entry,batch=squad.batch}
                    end
                end
            end
            if table.getn(mine)>0 then
                groups[table.getn(groups)+1]={group=g,entries=mine,batch=squad.batch}
            end
        end
    end
    local objects,leaderCount={},0
    local busyLeader,busyReason=nil,nil
    local sacuLeaders,sacuCount={},0
    for _,leader in ipairs(plan.leaders) do
        local u=self:LeaderObject(leader)
        if own(u,self.army) and unitIdle(u) then
            -- v160 (11.3): the queue is read again right before the order. A machine
            -- the player ordered since the scan stays his, and the squads stay home
            -- too -- half a wave is worse than none.  Only a positively empty queue
            -- is safe; a failed or malformed re-read is not permission to order.
            local okQueue,queue=D.Pcall(function() return u:GetCommandQueue() end)
            if not okQueue or type(queue)~='table' then
                busyLeader,busyReason=leader.id,'queue_unknown'
            elseif next(queue)~=nil then
                busyLeader,busyReason=leader.id,'busy'
            else
                objects[table.getn(objects)+1]=u
                leaderCount=leaderCount+1
                if leader.sacu then
                    sacuLeaders[table.getn(sacuLeaders)+1]=leader
                    sacuCount=sacuCount+1
                end
            end
        end
    end
    -- The candidate line comes before the refusal, so a log shows what was seen and
    -- only then what was decided (E-19).
    if busyLeader~=nil then
        if busyReason=='queue_unknown' then
            experimentalLog('experimental_candidate','id='..tostring(busyLeader)..' result=queue_unknown')
        else
            experimentalLog('experimental_candidate','id='..tostring(busyLeader)..' result=busy')
        end
        experimentalLog('experimental_wave_wait','reason=busy leaders='..tostring(leaderCount))
        return
    end
    -- v175 (game_28338422, ticks 10486..10666): four waves left with leaders=0
    -- after the Fatboy had driven off -- the squads were ordered out behind a
    -- leader that was not there.  A wave without a ready leader is no wave; an
    -- explicit `experimental_wave_issue` is not an exception either.
    if leaderCount==0 then
        if self.experimentalWaveReason~='no_leader' then
            self.experimentalWaveReason='no_leader'
            experimentalLog('experimental_wave_wait','reason=no_leader candidates='
                ..tostring(table.getn(plan.leaders or {})))
        end
        return
    end
    for _,item in ipairs(groups) do
        for _,entry in ipairs(item.entries) do objects[table.getn(objects)+1]=entry.object end
    end
    if table.getn(objects)==0 then
        experimentalLog('experimental_wave_wait','reason=busy leaders='..tostring(leaderCount))
        return
    end
    -- The route is the wave's common path: the first participating group that has
    -- one. Without a route there is nothing to order; the squads stay where they are.
    local steps={}
    for _,item in ipairs(groups) do
        local ok,route=D.Pcall(function() return self:Route(item.group) end)
        if ok and type(route)=='table' then
            for index=1,table.getn(route) do
                if index>EXPERIMENTAL_WAVE_STEPS then break end
                local step=route[index]
                if type(step)=='table' and type(step.position)=='table' then
                    steps[table.getn(steps)+1]={action=step.action,position=step.position}
                end
            end
            if table.getn(steps)>0 then break end
        end
    end
    if table.getn(steps)==0 then
        experimentalLog('experimental_wave_wait','reason=no_route')
        return
    end
    local formation=plan.formation or zone.formation or 'AttackFormation'
    local kindWord=' kind='..tostring(plan.kind or 'none')..' mixed='..tostring(plan.mixed==true)
        ..' sacu='..tostring(sacuCount)
    experimentalLog('experimental_wave_plan','leaders='..tostring(leaderCount)
        ..' squads='..tostring(table.getn(groups))..' units='..tostring(table.getn(objects))
        ..' steps='..tostring(table.getn(steps))..' formation='..tostring(formation)..kindWord)
    -- Retire before the native calls: a failed clear or order must never let a
    -- group pull these units back as its own.
    quarantineDepartures(objects)
    -- v191: a SACU leader leaves its gate's list the same way.
    for _,leader in ipairs(sacuLeaders) do
        self:SacuDepart(leader,table.getn(groups),table.getn(objects))
    end
    for _,item in ipairs(groups) do
        local drop={}
        for _,entry in ipairs(item.entries) do drop[entry]=true end
        experimentalRetire(item.group,drop)
        item.group.sent=(item.group.sent or 0)+1
        -- v177: the held squad has left; its record goes with it.
        if item.batch and item.group.waveSquads then
            local kept={}
            for _,batch in ipairs(item.group.waveSquads) do
                if batch.id~=item.batch then kept[table.getn(kept)+1]=batch end
            end
            item.group.waveSquads=kept
        end
    end
    local cleared,clearError=D.Pcall(IssueClearCommands,objects)
    if not cleared then
        experimentalLog('experimental_wave_failed','phase=clear error='..tostring(clearError))
        return
    end
    for index=1,table.getn(steps) do
        if index>EXPERIMENTAL_WAVE_STEPS then break end
        local step=steps[index]
        local issued,issueError=D.Pcall(function()
            if step.action=='patrol' then IssueFormPatrol(objects,step.position,formation,0)
            elseif step.action=='attack' then IssueFormAttack(objects,step.position,formation,0)
            elseif step.action=='aggressiveMove' then IssueFormAggressiveMove(objects,step.position,formation,0)
            else IssueFormMove(objects,step.position,formation,0) end
        end)
        if not issued then
            experimentalLog('experimental_wave_failed','phase=step step='..tostring(index)
                ..' error='..tostring(issueError))
            return
        end
    end
    self.experimentalWaveDone=signature
    self.experimentalWaveWant=nil
    self.experimentalWaveReason=nil
    self.waveForwardOrder=nil
    experimentalLog('experimental_wave_issued','leaders='..tostring(leaderCount)
        ..' squads='..tostring(table.getn(groups))..' units='..tostring(table.getn(objects))
        ..' steps='..tostring(table.getn(steps))..' formation='..tostring(formation)..kindWord)
    for _,item in ipairs(leftBehind) do
        local e=item.entry
        e.wave=nil; e.waveTick=nil; e.forward=nil
        local idOk,id=D.Pcall(function() return e.object:GetEntityId() end)
        local okQueue,q=D.Pcall(queue,e.object)
        assemblyLog(item.group,'experimental_wave_left_behind','unit='..(idOk and tostring(id) or '?')
            ..' squad='..tostring(item.batch)..' queue='..(okQueue and tostring(size(q)) or 'unknown'))
    end
end

function Methods:Wanted(g,bp)
    if g.completed then return false end
    self:AdjustTemplate(g)
    for _,plans in ipairs({g.plans,g.pendingPlans or {}}) do
        for _,plan in ipairs(plans) do for _,item in ipairs(plan.items) do
            if item.blueprint==bp then return true end
        end end
    end
    return false
end
-- Native route recovery from an inherited queue. The engine copies the
-- factory rally queue onto every built unit, so the patrol tail of any tracked
-- unit is the authoritative native route. This needs no UI round-trip and no
-- editor route: the player sets rally/Patrol/Attack with stock commands only.
--
-- Supported command types (from FAF lua/sim/commands/shared.lua):
--   Move(2) FormMove(4)  Attack(10) FormAttack(11)
--   Patrol(16) FormPatrol(18)  AggressiveMove(35) FormAggressiveMove(36)
--
-- Entity-targeted commands (order.target is set) CANNOT be reproduced as group
-- orders: the target entity may not exist for the squad, may be enemy/neutral,
-- and re-issuing the stored position would silently convert an entity attack
-- into a ground attack. They are skipped, and the caller logs the limitation.
local function routeFromQueue(q, rally)
    -- The inherited queue is [move-off, rally approach, route tail...]. Only
    -- the route tail is the player's route; the approach is stock departure
    -- and must never be re-issued as a dispatch route.
    local start=nil
    for i=1,size(q) do
        local c=q[i]
        if type(c)=='table' then
            local kind=c.commandType
            if kind==16 or kind==18 or kind==10 or kind==11 or kind==35 or kind==36 then
                start=i; break
            end
        end
    end
    if not start then return {}, 0 end
    local route={}
    local skipped=0
    for i=start,size(q) do
        local c=q[i]
        if type(c)=='table' then
            local kind=c.commandType
            -- Entity-targeted: skip (attack-entity, guard, repair, etc.)
            if c.target then
                skipped=skipped+1
            elseif type(c.x)=='number' and type(c.z)=='number' then
                local point=nativeRoutePoint({c.x,c.y,c.z})
                if point then
                    if kind==16 or kind==18 then
                        table.insert(route,{action='patrol',position=point})
                    elseif kind==10 or kind==11 then
                        table.insert(route,{action='attack',position=point})
                    elseif kind==35 or kind==36 then
                        table.insert(route,{action='aggressiveMove',position=point})
                    elseif kind==2 or kind==4 then
                        table.insert(route,{action='move',position=point})
                    end
                end
            end
        end
    end
    -- The engine seats the rally point itself as the first patrol entry
    -- (observed in game_28266174: [Move rally, Patrol rally, Patrol A, ...]).
    -- We do NOT remove it: deleting the first patrol point changes the patrol
    -- cycle (the squad would never return to the rally). The group FormMove to
    -- the rally handles assembly; the first patrol entry starts the loop, which
    -- correctly includes the rally as a waypoint.
    return route, skipped
end
-- Read the factory's own command queue directly in the sim. This is the
-- freshest possible source of the factory's current route: zero latency,
-- same tick. When the player adds, moves or removes patrol/attack points, they
-- appear here immediately. Returns nil if the queue cannot be read (not a table
-- or error), an empty table if readable but no route commands, or a non-empty
-- route table if route commands are present.
function Methods:FactoryRoute(g)
    if not g.root or not own(g.root, g.army) then return nil end
    local ok, q = TUNING.ChainDiagnostics.Pcall(function() return g.root:GetCommandQueue() end)
    if not ok or type(q) ~= 'table' then return nil end
    local route, skipped = routeFromQueue(q, g.rally)
    if skipped > 0 then
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id)
            .. ' event=entity_target_skipped source=factory count=' .. tostring(skipped)
            .. ' note=entity_targeted_commands_cannot_be_reproduced_as_group_orders')
    end
    return route
end
-- v121: capture the route a fresh unit still carries from the factory at
-- baseline time (see the baseline_observed block in TickGroup). A separate
-- method on purpose: TickGroup is already near the engine's 32-upvalue limit
-- (E-29/v87), and routeFromQueue/rallyKey/Copy would each cost it an upvalue.
-- The plant is unconditional; Route() enforces rally-key and staleness
-- (exitRouteKey / exitRouteTick vs lastLiveRouteTick) before serving it.
function Methods:PlantExitRoute(g,e,u)
    local fresh, skipped = routeFromQueue(e.baseline, g.rally)
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=baseline_route'
        .. ' unit=' .. tostring(u:GetEntityId())
        .. ' steps=' .. tostring(size(fresh))
        .. ' skipped=' .. tostring(skipped)
        .. ' owned=' .. tostring(self:OwnedQueue(e.baseline)))
    if size(fresh)>0 then
        g.exitRoute=self:Copy(fresh)
        g.exitRouteTick=GetGameTick()
        g.exitRouteKey=rallyKey(g)
    end
end
function Methods:ReadRoute(g)
    -- v146: an assigned trajectory outranks the plan and the editor route -- it is
    -- the player's explicit path for this group. In 'alternate' the model answers
    -- on every other dispatch (the group's own route on the others); in a joined
    -- pair it answers with the trajectory of that dispatch. Nothing is invented
    -- here: the steps come out of the model, already in the sim's route shape.
    if type(TRAJECTORY.Route)=='function' then
        local rally=g.rally or {}
        local steps,trajectory=TRAJECTORY.Route(self:TrajectorySnapshot(),g.id,rally[1],rally[3],g.trajectoryTurn)
        if steps then
            if not g.lastTrajectoryLog or GetGameTick()-g.lastTrajectoryLog>=300
                or g.lastTrajectoryWhy~='turn' then
                g.lastTrajectoryLog=GetGameTick(); g.lastTrajectoryWhy='turn'
                LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=trajectory_route'
                    .. ' trajectory=' .. tostring(trajectory and trajectory.id or 'none')
                    .. ' mode=' .. tostring(trajectory and trajectory.mode or 'none')
                    .. ' steps=' .. tostring(size(steps))
                    -- v161: the pair's counter, so the log says which side of the
                    -- alternation this dispatch took and why.
                    .. ' phase=' .. tostring(type(TRAJECTORY.Phase)=='function'
                        and trajectory and TRAJECTORY.Phase(self:TrajectorySnapshot(),
                            trajectory.id,g.id) or g.trajectoryPhase or 0)
                    .. ' reason=turn')
            end
            g.routeFromTrajectory=true
            g.trajectoryRoute=trajectory
            g.trajectoryUnfit=nil
            return steps
        end
        g.routeFromTrajectory=nil
    end
    -- The group's own route, from the freshest source that has one.  Every
    -- "nothing" exit below goes through NoOwnRoute (v176).
    local plan=g.plans[g.planIndex]
    local route = plan and plan.route or g.route
    -- Editor route (mod's own waypoints): always current.
    if route and size(route)>0 then return route end
    -- Factory's live command queue (sim-side): zero latency. In the real FAF
    -- engine the factory's sim-side GetCommandQueue() may NOT contain patrol
    -- commands even when a Patrol is set — FAF stores factory patrol
    -- differently from unit command queues (game_28270268: sim queue was
    -- readable but had no route commands, while the UI-side CaptureFactory
    -- read 13 commands / route=12). So an empty sim queue does NOT prove the
    -- route was deleted. We use it when it has commands, but we do NOT block
    -- the fallback when it is empty.
    local factory=self:FactoryRoute(g)
    if factory and size(factory)>0 then
        g.seenLiveFactoryRoute=true; g.lastLiveRouteTick=GetGameTick(); g.routeInherited=nil
        g.nativeRouteCache=self:Copy(factory)
        return factory
    end
    -- UI observation: the UI reads the factory queue via GetUnitById (UserUnit),
    -- which CAN see patrol commands the sim-side Unit:GetCommandQueue() does
    -- not expose. ~1s latency (frame polling + sync). Accepted if the observed
    -- tick is within the staleness window.
    local obs=g.nativeObservation
    if obs and obs.status=='ok' and size(obs.route)>0
        and GetGameTick()-obs.observedTick<=UI_ROUTE_STALE_TICKS then
        g.nativeRouteCache=self:Copy(obs.route)
        return obs.route
    end
    -- A fresh explicit empty UI sample is stronger evidence than an old
    -- inherited unit queue. An unavailable or stale observation is not.
    if obs and obs.status=='empty'
        and GetGameTick()-obs.observedTick<=UI_ROUTE_STALE_TICKS then return self:NoOwnRoute(g,{}) end
    -- Once a live sim route was observed, a later empty/unreadable queue and no
    -- fresh UI route are ambiguous: an OLD unit route must not be resurrected.
    -- But refusing every source deadlocks the group - game_28281570 sat at
    -- reason=no_route from tick 23575 with 20 units tracked, because the factory
    -- queue read empty, ui_observation was 'none' (the manager was collapsed)
    -- and the two inherited queues were refused. A queue captured AT OR AFTER
    -- the last live route is not older evidence: it belongs to a unit that was
    -- built after that route existed, so it stays eligible.
    local inherited
    for _,e in ipairs(g.units) do
        if e.baselineTick and GetGameTick()-e.baselineTick<=UI_ROUTE_STALE_TICKS
            and self:OwnedQueue(e.baseline)
            and (not g.seenLiveFactoryRoute or not g.lastLiveRouteTick or e.baselineTick>=g.lastLiveRouteTick) then
            local native, skipped=routeFromQueue(e.baseline, g.rally)
            if skipped > 0 then
                LOG('[PSG_PLAYTEST] group=' .. tostring(g.id)
                    .. ' event=entity_target_skipped source=baseline count=' .. tostring(skipped))
            end
            if size(native)>0 then inherited=native; break end
        end
    end
    -- v103: the last UI-confirmed route stays usable while the rally is the
    -- same. Age alone no longer discards it: the sim cannot read the factory
    -- patrol, and the UI sample only arrives when the panel is active
    -- (game_28282026: age reached 5607 ticks while a complete squad waited).
    -- A fresh explicit empty sample, a new route sample or a moved rally
    -- replaces or clears it. Units dispatched on it are corrected inside the
    -- dispatch window (CorrectDispatchedTick).
    if not inherited and g.confirmedRoute and size(g.confirmedRoute)>0 then
        if g.confirmedKey==rallyKey(g) then
            if not g.lastKeptLog or GetGameTick()-g.lastKeptLog>=300 then
                g.lastKeptLog=GetGameTick()
                LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=route_kept'
                    .. ' age=' .. tostring(GetGameTick()-(g.confirmedTick or 0))
                    .. ' route=' .. tostring(size(g.confirmedRoute)))
            end
            return self:Copy(g.confirmedRoute)
        end
        g.confirmedRoute=nil; g.confirmedKey=nil
    end
    -- v121: route planted from a fresh unit exit (PlantExitRoute). Same
    -- staleness policy class as confirmedRoute (v103): rally-keyed, age alone
    -- does not discard it; a live sim route seen AFTER the plant outranks it.
    -- This closes the race where the group's only route evidence lived in a
    -- <=120-tick baseline window (game_28300726: batch2 exits 9580-9616,
    -- ready=15 ~9670-9750, dispatch windows expired with reason=no_route).
    if not inherited and g.exitRoute and size(g.exitRoute)>0 then
        if g.exitRouteKey==rallyKey(g)
            and (not g.seenLiveFactoryRoute or not g.lastLiveRouteTick
                 or g.exitRouteTick>=g.lastLiveRouteTick) then
            if not g.lastExitKeptLog or GetGameTick()-g.lastExitKeptLog>=300 then
                g.lastExitKeptLog=GetGameTick()
                LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=exit_route_kept'
                    .. ' age=' .. tostring(GetGameTick()-(g.exitRouteTick or 0))
                    .. ' route=' .. tostring(size(g.exitRoute)))
            end
            return self:Copy(g.exitRoute)
        end
        g.exitRoute=nil; g.exitRouteTick=nil; g.exitRouteKey=nil
    end
    if not inherited and g.seenLiveFactoryRoute then
        -- Nothing post-dates the live route: wait instead of reviving a route
        -- the player may already have changed.
        if not g.lastRouteRefusalLog or GetGameTick()-g.lastRouteRefusalLog>=300 then
            g.lastRouteRefusalLog=GetGameTick()
            LOG('[PSG_PLAYTEST] group=' .. tostring(g.id)
                .. ' event=route_refused reason=stale_live_route baselines=' .. tostring(size(g.units)))
        end
        return self:NoOwnRoute(g,{})
    end
    if inherited then
        g.nativeRouteCache=self:Copy(inherited)
        return inherited
    end
    -- Post-dispatch reporting cache: only when the buffer is empty (all units
    -- dispatched) and no fresh source has a route.
    if size(g.units)==0 and g.nativeRouteCache and size(g.nativeRouteCache)>0 then
        return g.nativeRouteCache
    end
    -- Diagnostic: log why no route was found, so a stuck squad is traceable.
    -- Rate-limited to one line per 300 ticks per group.
    local tick=GetGameTick()
    if not g.lastNoRouteLog or tick-g.lastNoRouteLog>=300 then
        g.lastNoRouteLog=tick
        -- v110: this used to print 'readable_empty' whenever the factory object
        -- existed, which claimed a readable queue that was never checked. Report
        -- the route commands the sim actually extracted instead.
        local factoryQ='unreadable'
        if factory~=nil then factoryQ='route='..tostring(size(factory)) end
        local obsState='none'
        if obs then
            obsState=tostring(obs.status) .. '/route=' .. tostring(size(obs.route or {}))
                .. '/age=' .. tostring(tick-(obs.observedTick or 0))
                .. '/sourceRevision=' .. tostring(obs.sourceRevision)
                .. '/revision=' .. tostring(g.revision)
        end
        local baselineCount=0
        for _,e in ipairs(g.units) do
            if self:OwnedQueue(e.baseline) then baselineCount=baselineCount+1 end
        end
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=no_route_source'
            .. ' factory_queue=' .. factoryQ
            .. ' ui_observation=' .. obsState
            .. ' baselines=' .. tostring(baselineCount)
            .. ' units=' .. tostring(size(g.units)))
    end
    return self:NoOwnRoute(g,route)
end
-- v176 (owner, 2026-12-29, game_28340317): the factory had only a rally and the
-- squads sat at `reason=no_route` for 2000+ ticks while the assigned trajectory
-- waited for "its" turn of the alternation.  A group with no path of its own has
-- nothing to alternate with, so the trajectory takes this squad as well; the
-- alternation resumes by itself once the factory has a route again.  `empty` is
-- what ReadRoute would have answered (nil or an empty list) and is returned
-- unchanged when no trajectory answers -- the army switch off included.
function Methods:NoOwnRoute(g,empty)
    if type(TRAJECTORY.Route)~='function' or type(TRAJECTORY.Assigned)~='function'
        or not TRAJECTORY.Assigned(self:TrajectorySnapshot(),g.id) then
        return empty
    end
    local rally=g.rally or {}
    local steps,trajectory=TRAJECTORY.Route(self:TrajectorySnapshot(),g.id,rally[1],rally[3],true)
    if not steps then return empty end
    if not g.lastTrajectoryLog or GetGameTick()-g.lastTrajectoryLog>=300
        or g.lastTrajectoryWhy~='no_own_route' then
        g.lastTrajectoryLog=GetGameTick(); g.lastTrajectoryWhy='no_own_route'
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=trajectory_route'
            .. ' trajectory=' .. tostring(trajectory and trajectory.id or 'none')
            .. ' mode=' .. tostring(trajectory and trajectory.mode or 'none')
            .. ' steps=' .. tostring(size(steps))
            .. ' phase=' .. tostring(type(TRAJECTORY.Phase)=='function'
                and trajectory and TRAJECTORY.Phase(self:TrajectorySnapshot(),
                    trajectory.id,g.id) or g.trajectoryPhase or 0)
            .. ' reason=no_own_route')
    end
    g.routeFromTrajectory=true
    g.trajectoryRoute=trajectory
    g.trajectoryUnfit=nil
    return steps
end
-- An inherited baseline is "ours" when every entry is a route command.
function Methods:OwnedQueue(baseline)
    if type(baseline)~='table' or size(baseline)==0 then return false end
    for i=1,size(baseline) do
        local c=baseline[i]
        if type(c)~='table' then return false end
        local kind=c.commandType
        if kind~=2 and kind~=4 and kind~=10 and kind~=11
           and kind~=16 and kind~=18 and kind~=35 and kind~=36 then return false end
    end
    return true
end
-- This first-stage search only observes units already tracked by this group.
-- It never grants ownership, recruits an idle unit, or authorizes a Move.
-- One simulation second is 10 game ticks. Unknown observations pause the
-- clock rather than treating an inaccessible unit as absent.
local RALLY_SCAN_BASE_RADIUS=5
local RALLY_SCAN_MAX_MULTIPLIER=12
local RALLY_SCAN_TICKS_PER_SECOND=10
-- Strong, explicit simulation-lifetime bookkeeping: never let GC decide
-- whether a sent unit or a group may be recruited by another runtime.
-- Overflow permanently disables candidate inspection rather than forgetting
-- a live group or a potentially dispatched unit.
local IDLE_MAX_GROUPS,IDLE_MAX_DEPARTURES=1024,8192
local idleGroups,idleDepartures,idleRuntimes={},{},{}
local idleDepartureCount=0
local idleRegistryIncomplete=false
-- Scenario marker catches a second module instance in the same scenario when
-- the scenario table survives. It is not proof that a real save/load preserves
-- the table or object identity; that remains a release blocker.
local idleSession, idleScenario
local function idleSessionOkay()
    return not idleRegistryIncomplete and type(ScenarioInfo)=='table'
        and rawequal(ScenarioInfo,idleScenario) and idleSession and idleSession.valid==true
        and rawequal(ScenarioInfo.PSGV84IdleSession,idleSession)
end
-- Shared across runtimes: at most one claim attempt (two observations) per
-- simulation tick. A backwards tick is ambiguous after save/load; fail closed.
local idleLastClaimTick=nil
registerIdleRuntime=function(rt)
    -- Detect a second module load in the same surviving scenario. Invalidate
    -- both copies; neither may claim from an incomplete history.
    if not idleSession then
        if type(ScenarioInfo)~='table' then idleRegistryIncomplete=true; return end
        local existing=ScenarioInfo.PSGV84IdleSession
        if existing~=nil then
            if type(existing)=='table' then existing.valid=false end
            idleRegistryIncomplete=true; return
        end
        idleScenario=ScenarioInfo; idleSession={valid=true}
        ScenarioInfo.PSGV84IdleSession=idleSession
    elseif not idleSessionOkay() then idleRegistryIncomplete=true; return end
    -- The service normally creates at most one runtime per human army. Retain
    -- locks from disabled groups too; overflow disables recruitment, not safety.
    if size(idleRuntimes)>=128 then idleRegistryIncomplete=true; return end
    table.insert(idleRuntimes,rt)
end
local function registerIdleGroup(g)
    if size(idleGroups)>=IDLE_MAX_GROUPS then idleRegistryIncomplete=true; return end
    table.insert(idleGroups,g)
end
local function unregisterIdleGroup(g)
    for i=size(idleGroups),1,-1 do
        if rawequal(idleGroups[i],g) then table.remove(idleGroups,i); return end
    end
end
quarantineDepartures=function(units)
    for _,u in ipairs(units) do
        if not idleDepartures[u] then
            if idleDepartureCount>=IDLE_MAX_DEPARTURES then idleRegistryIncomplete=true; return end
            idleDepartures[u]=true; idleDepartureCount=idleDepartureCount+1
        end
    end
end
-- v182: a dead unit can never be recruited, so its entry decides nothing; left
-- in place it anchored the whole unit table for the rest of the match (every
-- dispatched unit of a two-hour game, 4721 in game_28342505) and spent the
-- 8192 places on corpses -- the same anchoring that Supreme Commander Domain
-- found in its AutoExcluded (docs/research/SCD-MEMORY-LEAK.md).  One full
-- sweep per interval, not a bounded batch: every client must remove exactly
-- the same entries, and `pairs` order differs between clients.  Only the Lua
-- field is read (E-5); FAF sets Dead in OnKilled and OnDestroy alike.
local IDLE_PRUNE_TICKS=600
local idlePruneTick=nil
local idlePruneLogs=0
pruneIdleDepartures=function(tick)
    if idlePruneTick and tick>=idlePruneTick and tick-idlePruneTick<IDLE_PRUNE_TICKS then return 0 end
    idlePruneTick=tick
    local removed=0
    for u in pairs(idleDepartures) do
        if type(u)=='table' and u.Dead==true then
            idleDepartures[u]=nil; removed=removed+1
        end
    end
    if removed>0 then
        idleDepartureCount=idleDepartureCount-removed
        if idleDepartureCount<0 then idleDepartureCount=0 end
        if idlePruneLogs<60 then
            idlePruneLogs=idlePruneLogs+1
            LOG('[PSG_ASSEMBLY] tick='..tostring(tick)..' event=idle_departures_pruned removed='..tostring(removed)
                ..' kept='..tostring(idleDepartureCount))
        end
    end
    return removed
end
-- v182: the long-lived bookkeeping in numbers, for the memory tests and for
-- the `[PSG_PERF] sim` line (service.lua), so that a log of a long match says
-- whether the mod's own tables grew.  Counts only; nothing here is a decision.
function Methods:MemoryFootprint()
    local hints=0
    for i=1,MAX_DEPARTURE_HINTS do if departureSlots[i] then hints=hints+1 end end
    local bindings=0
    for _ in pairs(self.bindings or {}) do bindings=bindings+1 end
    local units,factories=0,0
    for _,g in ipairs(self.groups or {}) do
        units=units+size(g.units or {}); factories=factories+size(g.factories or {})
    end
    return {idleDepartures=idleDepartureCount,idleCapacity=IDLE_MAX_DEPARTURES,
        idleIncomplete=idleRegistryIncomplete==true,departureHints=hints,
        dispatched=size(self.dispatched or {}),bindings=bindings,
        groups=size(self.groups or {}),units=units,factories=factories}
end
-- v123: bind-time recount. Units already produced before this factory was
-- bound never fire OnStartBuild/OnUnitBuilt, so they never entered g.units
-- (the OnUnitBuilt path even notes "an unseen pre-enrollment build remains
-- unclaimable"): game_28301389 g1 stuck at 13/15 (tracked 5->8->14->13,
-- never 15) while 15 units stood in the zone, production hit the fail-closed
-- candidate_released guard and deadlocked until the owner manually ordered
-- the missing two. At bind, adopt already-present units at the factory that
-- pass the same eligibility checks as the idle claim (own, mobile, complete,
-- unattached, idle, empty queue, needed blueprint, untracked, not
-- quarantined, within the factory pad radius, outside any other group's
-- rally scan). Runs once per factory bind, before production starts, so it
-- is not blocked by a non-quiet ledger the way the rally idle claim is.
local BIND_ADOPT_RADIUS=20
function Methods:AdoptPresentUnits(g, f)
    if not g or not g.enabled or g.fault or not f then return 0 end
    local required=g.required
    if type(required)~='table' or next(required)==nil then return 0 end
    local fpos=position(f)
    if type(fpos)~='table' or type(fpos[1])~='number' or type(fpos[3])~='number' then return 0 end
    local radius=BIND_ADOPT_RADIUS
    local ok,near=TUNING.ChainDiagnostics.Pcall(GetUnitsInRect,
        fpos[1]-radius,fpos[3]-radius,fpos[1]+radius,fpos[3]+radius)
    if not ok or type(near)~='table' then return 0 end
    local num=0
    for key in pairs(near) do
        num=num+1
        if num>MAX_RALLY_RESULT_UNITS then return 0 end
        if type(key)~='number' or key<1 or key~=math.floor(key) then return 0 end
    end
    for i=1,num do if near[i]==nil then return 0 end end
    local held={}
    for _,e in ipairs(g.units or {}) do held[e.blueprint]=(held[e.blueprint] or 0)+1 end
    -- [DESYNC-FIX Z8] Порядок выдачи GetUnitsInRect не контрактен. До v189 цикл
    -- усыновлял юнитов в порядке движка: при 8 пригодных танках и дефиците 5
    -- «какие именно пять» решал порядок списка. Теперь первый проход только
    -- читает (без побочных эффектов), а усыновление идёт по возрастанию
    -- EntityId -- тот же ключ, что в EstimateRallyUnits. Юнит без читаемого
    -- EntityId здесь не усыновляется. См. REPORT.md §4.5.
    local candidates,ids={},{}
    for i=1,num do
        local u=near[i]
        if not self.seen[u] and not idleDepartures[u] then
            local okU,eligible,bp,pos=TUNING.ChainDiagnostics.Pcall(function()
                if not own(u,g.army) or not mobile(u) or u:GetFractionComplete()~=1 then return false end
                local attached=u:IsUnitState('Attached')
                if attached~=nil and attached~=false then return false end
                if not unitIdle(u) then return false end
                local blueprint=u:GetBlueprint()
                if type(blueprint)~='table' then error('blueprint_unknown') end
                return true,blueprint.BlueprintId,u:GetPosition()
            end)
            if okU and eligible and (required[bp] or 0)>(held[bp] or 0)
                and type(pos)=='table' and type(pos[1])=='number' and type(pos[3])=='number'
                and pos[1]==pos[1] and pos[3]==pos[3]
                and distance(pos,fpos)<=radius*radius then
                -- Never adopt a unit sitting inside another group's rally
                -- scan: it may belong to that group's template.
                local foreign=false
                for _,other in ipairs(idleGroups) do
                    if not rawequal(other,g) and other.enabled and other.army==g.army and other.rally then
                        local os=other.rallyScan
                        if os and type(os.radius)=='number' and os.radius==os.radius and os.radius>=0
                            and type(os.x)=='number' and type(os.z)=='number'
                            and distance(pos,{os.x,0,os.z})<=os.radius*os.radius then
                            foreign=true; break
                        end
                    end
                end
                if not foreign then
                    local idOk,id=TUNING.ChainDiagnostics.Pcall(function() return u:GetEntityId() end)
                    local orderId=idOk and entityNumber(id) or nil
                    if orderId and orderId>=1 and not ids[orderId] then
                        ids[orderId]=true
                        table.insert(candidates,{object=u,blueprint=bp,id=orderId})
                    end
                end
            end
        end
    end
    table.sort(candidates,function(a,b) return a.id<b.id end)
    local adopted=0
    for _,candidate in ipairs(candidates) do
        if adopted>=TUNING.STAGE_MAX_BATCH or size(g.units)>=512 then break end
        local u,bp=candidate.object,candidate.blueprint
        if (required[bp] or 0)>(held[bp] or 0) then
            quarantineDepartures({u})
            if idleRegistryIncomplete then return adopted end
            table.insert(g.units,{object=u,blueprint=bp,producer=f,
                phase='held',departed=true,commanded=true,staged=false,
                heldTick=GetGameTick(),tick=GetGameTick(),baseline={},idleClaim=true})
            self.seen[u]=true
            held[bp]=(held[bp] or 0)+1
            adopted=adopted+1
            assemblyLog(g,'bind_adopted','unit='..tostring(candidate.id)..' bp='..tostring(bp))
            g.stageNeeded=true
        end
    end
    return adopted
end
function Methods:UpdateRallyScan(g)
    if not g.enabled or g.fault or not g.rally or size(g.units)==0 then
        g.rallyScan=nil; return
    end
    local scan=g.rallyScan
    if not scan or scan.x~=effectiveRally(g)[1] or scan.z~=effectiveRally(g)[3] then
        scan={x=effectiveRally(g)[1],z=effectiveRally(g)[3],radius=RALLY_SCAN_BASE_RADIUS,status='waiting'}
        g.rallyScan=scan
    end
    scan.found=nil; scan.total=nil
    if g.paused then scan.lastTick=nil; scan.status='paused'; return end
    local bounds=ScenarioInfo and ScenarioInfo.size
    if type(bounds)~='table' or type(bounds[1])~='number' or type(bounds[2])~='number'
        or bounds[1]~=bounds[1] or bounds[2]~=bounds[2] or bounds[1]<=0 or bounds[2]<=0
        or bounds[1]>1000000 or bounds[2]>1000000
        or type(scan.x)~='number' or type(scan.z)~='number'
        or scan.x~=scan.x or scan.z~=scan.z or scan.x<0 or scan.z<0
        or scan.x>bounds[1] or scan.z>bounds[2] then
        scan.lastTick=nil; scan.status='unknown'; return
    end
    local p=g.production
    if p then
        -- An unknown native result must still forbid new production and idle
        -- claims. It need not hide the positions of a fully tracked squad;
        -- the allTracked check below still gates any incomplete composition.
        if p.waiting then scan.lastTick=nil; scan.status='waiting'; return end
        for _,n in pairs(p.issued or {}) do if n>0 then scan.lastTick=nil; scan.status='waiting'; return end end
        if next(p.active or {}) then scan.lastTick=nil; scan.status='waiting'; return end
    end
    local required,counts,total={}, {},0
    for _,item in ipairs(g.template or {}) do
        required[item.blueprint]=item.count; total=total+item.count
    end
    if total==0 then scan.lastTick=nil; scan.status='waiting'; return end
    local positions,seen,arrived={}, {},false
    for _,e in ipairs(g.units) do
        local u=e.object
        if not u or seen[u] then scan.lastTick=nil; scan.status='unknown'; return end
        seen[u]=true
        -- Other blueprint types are surplus, not members of this composition.
        if required[e.blueprint] then
            counts[e.blueprint]=(counts[e.blueprint] or 0)+1
            local ok,valid,pos=TUNING.ChainDiagnostics.Pcall(function()
                return own(u,g.army) and u:GetFractionComplete()==1, u:GetPosition()
            end)
            if not ok or not valid or type(pos)~='table' or type(pos[1])~='number' or type(pos[3])~='number'
                or pos[1]~=pos[1] or pos[3]~=pos[3] or pos[1]<0 or pos[3]<0
                or pos[1]>bounds[1] or pos[3]>bounds[2] then
                scan.lastTick=nil; scan.status='unknown'; return
            end
            table.insert(positions,{x=pos[1],z=pos[3],blueprint=e.blueprint})
            -- Position alone is not an observed arrival: a unit may still be
            -- crossing the rally or may have been manually stopped there.
            -- Use the assembly's held/staged observation and require it to be
            -- currently at its grid position.
            if e.phase=='held' and e.staged==true and TUNING.Grid.Holds(g,e,pos) then arrived=true end
        end
    end
    local allTracked=true
    for bp,n in pairs(required) do if (counts[bp] or 0)<n then allTracked=false end end
    if not allTracked then
        -- A partial buffer alone does not prove that the rest were produced.
        -- Paired observations must cover every blueprint in this cycle and no
        -- start may remain unresolved; the native ledger is checked separately.
        local evidence=g.searchEvidence
        if not evidence or evidence.unknown or evidence.count~=0 or (p and p.blocked) then
            scan.lastTick=nil; scan.status='waiting'; return
        end
        for bp,n in pairs(required) do
            if (evidence.completed[bp] or 0)<n then scan.lastTick=nil; scan.status='waiting'; return end
        end
    end
    if not arrived then
        -- No confirmed first arrival: this is not evidence of a search-radius
        -- problem. Pause without accruing time or issuing recovery orders.
        scan.lastTick=nil; scan.status='waiting_first_arrival'; return
    end
    local maxX=math.max(scan.x,bounds[1]-scan.x)
    local maxZ=math.max(scan.z,bounds[2]-scan.z)
    local mapRadius=math.max(RALLY_SCAN_BASE_RADIUS,math.ceil(math.sqrt(maxX*maxX+maxZ*maxZ)))
    local maxRadius=math.min(RALLY_SCAN_BASE_RADIUS*RALLY_SCAN_MAX_MULTIPLIER,mapRadius)
    scan.radius=math.min(scan.radius,maxRadius)
    local function countInside()
        local inside={}
        for _,pos in ipairs(positions) do
            local dx,dz=pos.x-scan.x,pos.z-scan.z
            if dx*dx+dz*dz<=scan.radius*scan.radius then
                inside[pos.blueprint]=(inside[pos.blueprint] or 0)+1
            end
        end
        local found=0
        for bp,n in pairs(required) do found=found+math.min(n,inside[bp] or 0) end
        return found
    end
    local found=countInside(); local tick=GetGameTick()
    if found<total then
        if scan.lastTick and tick>=scan.lastTick then
            local steps=math.floor((tick-scan.lastTick)/RALLY_SCAN_TICKS_PER_SECOND)
            if steps>0 then
                -- Only cap at observed distance when a full quota is tracked;
                -- a missing object might lie anywhere inside the hard cap.
                local target=maxRadius
                if allTracked then
                    local byType={}
                    for _,pos in ipairs(positions) do
                        local dx,dz=pos.x-scan.x,pos.z-scan.z
                        byType[pos.blueprint]=byType[pos.blueprint] or {}
                        table.insert(byType[pos.blueprint],math.sqrt(dx*dx+dz*dz))
                    end
                    local farthest=0
                    for bp,n in pairs(required) do
                        table.sort(byType[bp]); farthest=math.max(farthest,byType[bp][n])
                    end
                    target=math.ceil(farthest)
                end
                scan.radius=math.min(maxRadius,scan.radius+steps,target)
                scan.lastTick=scan.lastTick+steps*RALLY_SCAN_TICKS_PER_SECOND
                found=countInside()
            end
        else scan.lastTick=tick end
    end
    if found==total then scan.lastTick=nil; scan.status='found'
    elseif scan.radius>=maxRadius then scan.lastTick=nil; scan.status='capped'
    else scan.status='searching' end
    scan.found=found; scan.total=total
end
-- Read-only candidate observation used by the experimental claim operation.
-- It never reserves or commands candidates itself. Shared bookkeeping
-- rejects tracked groups and departures known to this loaded module; it is not
-- a claim or proof of complete history across reloads or other mods.
-- v99: a status change of the first-stage search is logged once, so the
-- search's start, growth and stop are visible in the player's log.
function Methods:LogRallySearch(g)
    local s=g.rallyScan
    local status=s and tostring(s.status) or 'none'
    if g.loggedRallySearch==status then return end
    g.loggedRallySearch=status
    assemblyLog(g,'rally_search','status='..status..' radius='..tostring(s and s.radius)
        ..' found='..tostring(s and s.found)..'/'..tostring(s and s.total))
end
function Methods:InspectIdleCandidates(g)
    if not g or not g.enabled or g.fault or g.paused or not g.rally or not g.rallyScan then
        return {status='unavailable'}
    end
    if idleRegistryIncomplete then return {status='registry_unavailable'} end
    local registered=false
    for _,group in ipairs(idleGroups) do if rawequal(group,g) then registered=true; break end end
    if not registered then return {status='registry_unavailable'} end
    local s=g.rallyScan
    if type(s.radius)~='number' or s.radius~=s.radius or s.radius<0
        or s.radius>RALLY_SCAN_BASE_RADIUS*RALLY_SCAN_MAX_MULTIPLIER
        or type(s.x)~='number' or type(s.z)~='number'
        or s.x~=s.x or s.z~=s.z or s.x~=effectiveRally(g)[1] or s.z~=effectiveRally(g)[3] then
        return {status='unknown'}
    end
    local required,held,tracked={}, {}, {}
    for _,item in ipairs(g.template or {}) do required[item.blueprint]=item.count end
    for _,group in ipairs(idleGroups) do
        for _,entry in ipairs(group.units or {}) do
            tracked[entry.object]=true
            if rawequal(group,g) then held[entry.blueprint]=(held[entry.blueprint] or 0)+1 end
        end
        if group.production then
            for u in pairs(group.production.active or {}) do tracked[u]=true end
        end
        for _,rec in ipairs(group.factories or {}) do if rec.pending then tracked[rec.pending]=true end end
    end
    local need,total={},0
    for bp,n in pairs(required) do
        local missing=math.max(0,n-(held[bp] or 0)); need[bp]=missing; total=total+missing
    end
    if total==0 then return {status='no_deficit',possible=0} end
    local ok,near=TUNING.ChainDiagnostics.Pcall(GetUnitsInRect,s.x-s.radius,s.z-s.radius,s.x+s.radius,s.z+s.radius)
    -- E-44 (v175): the engine's nil here means "nobody in the rectangle". This
    -- estimate still keeps nil as `unknown` on purpose -- the number feeds a
    -- panel hint, and "no factory in reach" is not a reason to change a plan.
    if not ok or type(near)~='table' then return {status='unknown'} end
    local num=0
    for key in pairs(near) do
        num=num+1
        if num>MAX_RALLY_RESULT_UNITS then return {status='crowded'} end
        if type(key)~='number' or key<1 or key~=math.floor(key) then return {status='unknown'} end
    end
    for i=1,num do if near[i]==nil then return {status='unknown'} end end
    local seen,possible,ids={},{},{}
    for _,u in ipairs(near) do
        if seen[u] then return {status='unknown'} end
        seen[u]=true
        if not tracked[u] and not idleDepartures[u] then
            local known,eligible,bp,pos=TUNING.ChainDiagnostics.Pcall(function()
                if not own(u,g.army) or not mobile(u) or u:GetFractionComplete()~=1 then return false end
                local attached=u:IsUnitState('Attached')
                if attached~=false and attached~=nil then return false end
                if not unitIdle(u) then return false end
                local blueprint=u:GetBlueprint()
                if type(blueprint)~='table' then error('blueprint_unknown') end
                return true,blueprint.BlueprintId,u:GetPosition()
            end)
            if not known then return {status='unknown'} end
            if eligible and (need[bp] or 0)>0 then
                if type(pos)~='table' or type(pos[1])~='number' or type(pos[3])~='number'
                    or pos[1]~=pos[1] or pos[3]~=pos[3] then return {status='unknown'} end
                if distance(pos,{s.x,0,s.z})<=s.radius*s.radius then
                    local excluded=false
                    for _,other in ipairs(idleGroups) do
                        if not rawequal(other,g) and other.enabled and other.army==g.army and other.rally then
                            local os=other.rallyScan
                            if not os or type(os.radius)~='number' or os.radius~=os.radius or os.radius<0
                                or os.radius>RALLY_SCAN_BASE_RADIUS*RALLY_SCAN_MAX_MULTIPLIER
                                or os.x~=effectiveRally(other)[1] or os.z~=effectiveRally(other)[3] then return {status='unknown'} end
                            if distance(pos,{os.x,0,os.z})<=os.radius*os.radius then excluded=true; break end
                        end
                    end
                    if not excluded then
                        local idOk,id=TUNING.ChainDiagnostics.Pcall(function() return u:GetEntityId() end)
                        local orderId=idOk and entityNumber(id) or nil
                        if not orderId or orderId<1 or ids[orderId] then return {status='unknown'} end
                        ids[orderId]=true; table.insert(possible,{object=u,blueprint=bp,id=orderId})
                    end
                end
            end
        end
    end
    -- [DESYNC-FIX Z8][ИНВАРИАНТ] Порядок выдачи GetUnitsInRect не контрактен.
    -- Здесь он безопасен: претенденты отсортированы по EntityId до выбора, а
    -- повтор или нечитаемый EntityId даёт `unknown`, не «первого попавшегося».
    -- НЕ выбирать из `near` напрямую. См. REPORT.md §4.5.
    table.sort(possible,function(a,b) return a.id<b.id end)
    local selected={}
    for _,entry in ipairs(possible) do
        if (need[entry.blueprint] or 0)>0 then
            table.insert(selected,entry); need[entry.blueprint]=need[entry.blueprint]-1
        end
    end
    -- The second return is private sim data for the explicit claim operation;
    -- it is never published through Snapshot/Sync.
    return {status='observed',possible=size(selected)},selected
end
function Methods:Activate(g)
    self:StartSquad(g) -- v132: may choose another squad and other counts, composition.lua
    local plan=g.plans[g.planIndex]
    if plan then g.formation=plan.formation or 'GrowthFormation' end
end
-- Reserve every owned leftover for the immediate next squad, including a
-- blueprint absent from that squad's template.  Without taking over a player's
-- nonempty queue, actual movement is deferred to StageFactoryExit: it gives
-- every unit its own grid cell, not one common coordinate.  Ambiguous empty
-- queues and foreign/nonempty queues are left untouched and reported as waits.
function Methods:ReserveFoundUnits(g)
    if not self:InfluenceEnabled() or not g or g.completed then return end
    local tick=GetGameTick()
    local reserved=0
    for _,e in ipairs(g.units or {}) do
        local u=e.object
        local ownedOK,owned=TUNING.ChainDiagnostics.Pcall(function() return own(u,g.army) end)
        -- v177: a unit held for the wave is not a leftover for the next squad.
        if ownedOK and owned and not e.wave then
            e.reservedNext=true; e.reserveWait=nil; reserved=reserved+1
            if not e.stage then
                local qOK,q=TUNING.ChainDiagnostics.Pcall(function() return queue(u) end)
                local idleOK,idle=TUNING.ChainDiagnostics.Pcall(function() return unitIdle(u) end)
                local posOK,pos=TUNING.ChainDiagnostics.Pcall(function() return position(u) end)
                local at=posOK and e.slot~=nil and TUNING.Grid.Holds(g,e,pos)
                -- Empty is not proof that a player did not press Stop.  Only
                -- an observed idle claim or an already mod-controlled arrival
                -- may be staged; arbitrary empty queues are left alone.
                local mayStage=e.idleClaim==true or e.staged==true or e.commanded==true and e.baseline~=nil
                if qOK and idleOK and idle and size(q)==0 and mayStage then
                    -- No clear is needed: this is an already empty queue.  The
                    -- normal staging pass will issue the Move to its cell.
                    e.phase='held'; e.departed=true; e.commanded=true
                    e.heldTick=tick; e.staged=at and true or false
                    if not at then g.stageNeeded=true end
                elseif not e.staged then
                    if not qOK then e.reserveWait='queue_unknown'
                    elseif size(q)>0 then e.reserveWait='queue_busy'
                    elseif not idleOK or not idle then e.reserveWait='idle_unknown'
                    else e.reserveWait='ambiguous_stop' end
                end
            end
        end
    end
    if reserved>0 then
        g.reserveCheckPending=true
        g.influenceReserveGeneration=(g.influenceReserveGeneration or 0)+1
        assemblyLog(g,'influence_reserved','count='..tostring(reserved)..' next_batch='..tostring((g.sent or 0)+1))
    end
end
-- Recheck only explicit reserve waits, not every safe/staged member.  This
-- lets a naturally drained inherited queue become eligible without turning a
-- temporary queue_busy into a permanent stop.  Native probes and log/scan
-- invalidation are bounded; an ambiguous empty queue remains a wait.
function Methods:RecheckReservedWaits(g)
    if not self:InfluenceEnabled() or not g or g.completed then return end
    local tick=GetGameTick()
    local last=g.influenceReserveWaitLastCheck
    if last and (tick<last or tick-last<30) then return end
    g.influenceReserveWaitLastCheck=tick
    local total=size(g.units or {})
    if total==0 then return end
    local start=math.mod(g.influenceReserveWaitCursor or 0,total)
    local inspected,cleared=0,0
    for step=1,total do
        local index=math.mod(start+step-1,total)+1
        local e=g.units[index]
        g.influenceReserveWaitCursor=index
        if e.reservedNext and e.reserveWait and not e.stage then
            inspected=inspected+1
            local u=e.object
            local ownedOK,owned=TUNING.ChainDiagnostics.Pcall(function() return own(u,g.army) end)
            if ownedOK and owned then
                local qOK,q=TUNING.ChainDiagnostics.Pcall(function() return queue(u) end)
                local idleOK,idle=TUNING.ChainDiagnostics.Pcall(function() return unitIdle(u) end)
                local posOK,pos=TUNING.ChainDiagnostics.Pcall(function() return position(u) end)
                local at=posOK and e.slot~=nil and TUNING.Grid.Holds(g,e,pos)
                local mayStage=e.idleClaim==true or e.staged==true or e.commanded==true and e.baseline~=nil
                if qOK and idleOK and idle and size(q)==0 and mayStage then
                    e.reserveWait=nil; e.phase='held'; e.departed=true; e.commanded=true
                    e.heldTick=tick; e.staged=at and true or false
                    if not at then g.stageNeeded=true end
                    cleared=cleared+1
                elseif not e.staged then
                    if not qOK then e.reserveWait='queue_unknown'
                    elseif size(q)>0 then e.reserveWait='queue_busy'
                    elseif not idleOK or not idle then e.reserveWait='idle_unknown'
                    else e.reserveWait='ambiguous_stop' end
                end
            end
            if inspected>=16 then break end
        end
    end
    if cleared>0 then
        g.reserveCheckPending=true
        g.influenceReserveGeneration=(g.influenceReserveGeneration or 0)+1
        assemblyLog(g,'influence_reserve_ready','count='..tostring(cleared)..' next_batch='..tostring((g.sent or 0)+1))
    end
end
function Methods:InfluenceReserveWaiting(g)
    local n=0
    for _,e in ipairs(g and g.units or {}) do if e.reserveWait then n=n+1 end end
    return n
end
function Methods:InfluenceReserveRecheck(g)
    if not self:InfluenceEnabled() or not g.reserveCheckPending then return end
    -- Starting the next production pass always begins again at the base
    -- radius.  UpdateRallyScan then grows it on its normal smooth schedule;
    -- reserved units still count as existing stock, but are not dispatch-ready
    -- until the ordinary held/staged observation accepts them.
    g.reserveCheckPending=nil
    g.rallyScan=nil
    g.influenceReserveCheck={tick=GetGameTick(),radius=5,
        generation=g.influenceReserveGeneration or 0}
    self:UpdateRallyScan(g)
    self:LogRallySearch(g)
end
function Methods:Advance(g)
    g.rallyScan=nil
    resetSearchEvidence(g)
    if g.pendingPlans then
        g.plans=g.pendingPlans; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    else
        g.planRepeat=g.planRepeat+1
        if g.planRepeat>(g.plans[g.planIndex].repeats or 1) then
            g.planRepeat=1
            if g.planIndex<size(g.plans) then g.planIndex=g.planIndex+1
            elseif g.cycleList==false then
                g.completed=true; g.paused=true
                memberDropped(g,'cycle_completed',size(g.units))
                g.released=g.released+size(g.units); g.units={}
            else g.planIndex=1 end
        end
    end
    self:Activate(g); g.leadCheck=true
    local kept={}
    for _,e in ipairs(g.units) do
        local wanted=self:Wanted(g,e.blueprint)
        -- In influence modes every leftover is reserved for the immediate next
        -- squad.  Non-matching blueprints stay at rally but never count toward
        -- that squad's production deficit or get selected for its dispatch.
        if self:InfluenceEnabled() and not g.completed then wanted=true end
        -- v177: a squad held for the wave is kept whatever the next plan wants.
        if e.wave then wanted=true end
        if wanted then table.insert(kept,e)
        else g.released=g.released+1 end
    end
    setUnits(g,kept,'plan_advanced')
    -- v129: a unit carried over from the previous squad was built already.
    -- Without counting it the "whole squad was produced" evidence never became
    -- complete, and the rally search stayed off for that entire cycle
    -- (game_28310352: 25 carried + 25 built, 25/50 on record).
    local produced=g.searchEvidence.completed
    for _,e in ipairs(kept) do
        local need=g.required[e.blueprint]
        if need and not e.wave then produced[e.blueprint]=math.min(need,(produced[e.blueprint] or 0)+1) end
    end
    self:ReserveFoundUnits(g)
end
-- Kept as a no-op tombstone: the runtime no longer blocks command queues.
-- SetBlockCommandQueue cannot be used here because the engine issues the
-- factory move-off after the built callbacks, so any block freezes the unit
-- on the pad and starves the build slot (game_28266423).
function Methods:UnblockAll(g) end
-- v131: only the main factory is asked, because production orders go to it alone: a plan a
-- helper could build used to be saved and then stopped.
-- The answer is not permanent: FAF takes T2/T3 from a support factory with the last HQ and
-- gives them back with the next one (lua/sim/Unit.lua:522). Catalogue walks every blueprint
-- in the game, so an answer is kept for BUILD_CACHE_TICKS, and never for another factory.
function Methods:BuildCache(g)
    local c,tick=g.buildCache,GetGameTick()
    local refresh=not c or not rawequal(c.factory,g.root)
        or tick<c.tick or tick-c.tick>=TUNING.BUILD_CACHE_TICKS
    local hqStamp=self:HQCacheStamp(g,refresh)
    if refresh or c.hqStamp~=hqStamp then
        c={factory=g.root,tick=tick,known={},hqStamp=hqStamp}; g.buildCache=c
    end
    return c
end
function Methods:Buildable(g,bp)
    if type(bp)~='string' or string.len(bp)==0 or string.len(bp)>64 then return false end
    -- v125: a destroyed factory is never asked, each call would write an engine dump.
    if self:FactoryGone(g.root) then return false end
    local known=self:BuildCache(g).known
    if known[bp]==nil then
        local ok,result=TUNING.ChainDiagnostics.Pcall(function() return g.root:CanBuild(bp) end)
        if not ok then
            -- The engine raises here for two reasons: the factory is destroyed, or the type
            -- is unknown to it (cfunc_UnitCanBuildL). Only the first one is a loss, and since
            -- v131 a loss changes the main factory. diagnosticId asks for the id and marks
            -- the object when that fails too.
            diagnosticId(g.root)
            local dead=isDeadObject(g.root)
            if not dead then known[bp]=false end
            TUNING.ChainDiagnostics.Pcall(function()
                LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event='..(dead and 'factory_probe_dead' or 'blueprint_unknown')
                    ..' bp='..diagnosticScalar(bp))
            end)
            return false
        end
        known[bp]=result and true or false
    end
    return self:HQBuildable(g,g.root,bp,known[bp])
end
-- v187: a group holds as many squads as the player has FAF templates to add
-- (owner, 2026-12-30): the ceiling is the one the panel applies to the FAF
-- template list, not the 16 of the single-template import.  Each squad keeps
-- its own limits (32 types, 512 units).
local MAX_PLANS=256
function Methods:SavePlans(g,plans,immediate)
    if type(plans)~='table' or size(plans)<1 or size(plans)>MAX_PLANS then return Msg('invalid_plan') end
    local clean={}
    for _,plan in ipairs(plans) do
        if type(plan)~='table' or type(plan.items)~='table' or size(plan.items)<1 or size(plan.items)>32 then return Msg('invalid_plan') end
        local n=plan.repeats or 1
        if type(n)~='number' or n~=math.floor(n) or n<1 or n>99 then return Msg('invalid_plan') end
        local out={items={},repeats=n,formation=plan.formation or 'GrowthFormation'}
        if out.formation~='GrowthFormation' and out.formation~='AttackFormation' then return Msg('invalid_plan') end
        local seen={}; local total=0
        for _,item in ipairs(plan.items) do
            if type(item)~='table' or type(item.blueprint)~='string' or seen[item.blueprint]
                or type(item.count)~='number' or item.count~=math.floor(item.count) or item.count<1 or item.count>512
                then return Msg('invalid_plan') end
            -- v132: a type of a level the factory can still reach may be planned ahead.
            if not self:Buildable(g,item.blueprint) and not self:Planned(g,item.blueprint)
                and not self:Wanted(g,item.blueprint) then return Msg('plan_not_buildable',{item.blueprint}) end
            seen[item.blueprint]=true; total=total+item.count
            table.insert(out.items,{blueprint=item.blueprint,count=item.count})
        end
        if total>512 then return Msg('invalid_plan') end
        if plan.route then
            if type(plan.route)~='table' or size(plan.route)>32 then return Msg('invalid_plan') end
            out.route={}; local patrol=false
            for _,step in ipairs(plan.route) do
                if type(step)~='table' or (step.action~='move' and step.action~='patrol') then return Msg('invalid_plan') end
                if patrol and step.action=='move' then return Msg('invalid_plan') end
                patrol=patrol or step.action=='patrol'
                local p=checkedPoint(step.position); if not p then return Msg('invalid_plan') end
                table.insert(out.route,{action=step.action,position=p})
            end
        end
        table.insert(clean,out)
    end
    -- Supplying the first route for the unchanged current composition must not
    -- deadlock behind a dispatch that has no route yet.
    -- v132: compared with the plan, the squad itself may be filled with other units.
    local first,now=clean[1],(g.plans[g.planIndex] or {}).items or g.template
    local same=size(first.items)==size(now)
    for _,item in ipairs(first.items) do
        local found=false
        for _,old in ipairs(now) do if old.blueprint==item.blueprint and old.count==item.count then found=true end end
        if not found then same=false end
    end
    if same and size(self:Route(g))==0 then immediate=true end
    -- Keep an in-progress composition stable; new sequence starts after dispatch.
    if not immediate and not g.completed and size(g.units)>0 and size(g.template)>0 then g.pendingPlans=clean; g.revision=(g.revision or 0)+1; g.plansRevision=g.revision; return Msg('plans_pending') end
    if g.production and g.production.enabled and (g.production.issuedCalls or 0)>0 then self:MarkProtectiveLatch(g,'plan_changed') end
    g.rallyScan=nil; resetSearchEvidence(g)
    g.plans=clean; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    if g.completed then g.paused=false end
    g.completed=false; g.revision=(g.revision or 0)+1; g.plansRevision=g.revision; self:Activate(g)
    g.leadCheck=true
    local kept={}
    for _,e in ipairs(g.units) do
        if self:Wanted(g,e.blueprint) then table.insert(kept,e)
        else g.released=g.released+1 end
    end
    setUnits(g,kept,'plans_saved')
    return Msg('plans_saved')
end
function Methods:Catalogue(g)
    local cache=self:BuildCache(g)
    if g.catalogue and rawequal(g.catalogueCache,cache) then return self:Copy(g.catalogue) end
    local list,seen={},{}
    -- FAF can index __blueprints numerically as well as by aliases. The key
    -- is not a unit ID. Prefer the definition's canonical BlueprintId.
    -- [DESYNC-FIX Z9][ИНВАРИАНТ] Порядок pairs(__blueprints) не контрактен.
    -- Здесь он безопасен: список сортируется (`table.sort(list)`) до того, как
    -- его читают, и `seen` снимает дубли. НЕ брать «первый подходящий» и НЕ
    -- убирать сортировку. См. REPORT.md §4.5.
    for key,definition in pairs(__blueprints or {}) do
        if type(definition)=='table' and definition.CategoriesHash and definition.CategoriesHash.MOBILE then
            local bp=definition.BlueprintId
            if type(bp)~='string' and type(key)=='string' then bp=key end
            if type(bp)=='string' and not seen[bp] then
                seen[bp]=true
                if self:Buildable(g,bp) then table.insert(list,bp) end
            end
        end
    end
    table.sort(list); g.catalogue=list; g.catalogueCache=cache
    local signature=table.concat(list,',')
    if g.catalogueLogged==signature then return self:Copy(list) end
    g.catalogueLogged=signature
    -- v111: name the units.  game_28292730 logged `catalogue_units=6` and the
    -- reader could not tell which six, although the group's own composition is
    -- taken from the factory queue (uel0201 x15, uel0106 x10 there).
    local preview={}
    for i=1,size(list) do
        if i>24 then preview[i]='+'..tostring(size(list)-24); break end
        preview[i]=list[i]
    end
    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' catalogue_units=' .. size(list)
        .. ' catalogue=' .. table.concat(preview,','))
    return self:Copy(list)
end
function Methods:Configure(army, f)
    -- Older harnesses and embedders construct Runtime.New() without arguments;
    -- the first configured army is the compatible fallback for that form.
    if self.army==nil then self.army=army end
    if not own(f, army) or not factory(f) or self:GuardTarget(f) then
        return Msg('m01')
    end
    local prior = self.bindings[f]
    if self:FactoryTaken(prior) then
        self.current[army] = prior.group
        return Msg('opened',{prior.group.id})
    end
    local template = candidate(queue(f))
    template=template or {}
    -- Bound simultaneous work, not the number of configurations over an
    -- entire match. IDs are never reused, so delayed UI requests cannot
    -- address an unrelated new group.
    if size(self.groups)>=256 or self.nextId>=2147483647 then return Msg('m04') end
    self.nextId = self.nextId + 1
    local g = {id=self.nextId, runtimeId=self.runtimeId, army=army, root=f, enabled=true, paused=false,
        required={}, template=template, units={}, factories={}, route={},
        sent=0, released=0, skipped=0, formation='GrowthFormation',
        cycleList=true, retryIdleMoves=true, completed=false, revision=1}
    rememberRoot(g,f)
    g.plans={}
    if size(template)>0 then g.plans={{items=template,repeats=1,formation=g.formation}} end
    g.planIndex=1; g.planRepeat=1
    for _, e in ipairs(template) do g.required[e.blueprint] = e.count end
    resetSearchEvidence(g)
    local native=f:GetRallyPoint()
    if native then g.rally=checkedPoint(native); g.nativeRally=self:Copy(g.rally) end
    table.insert(self.groups, g)
    self.current[army] = g
    -- Evidence for the player's "it was off by default" report: the switch
    -- values at creation are written once, so the next log can prove them.
    assemblyLog(g,'configured','retry_idle_moves='..tostring(g.retryIdleMoves==true)
        ..' cycle_list='..tostring(g.cycleList~=false))
    local ok, why = self:Install(g, f)
    if not ok then
        g.enabled=false
        for i=size(self.groups),1,-1 do if rawequal(self.groups[i],g) then table.remove(self.groups,i) end end
        return why
    end
    registerIdleGroup(g)
    return Msg('m05')
end
-- v181 (owner request 2026-12-30): a selection of several own factories is the
-- group. They must be of one kind -- land, air or naval, read from the unit's
-- own categories; tier, HQ/support and who assists whom do not matter. One of
-- them is the main factory (an existing main among them; else the highest
-- tier, then the smaller id); every other one is told to assist it from the
-- group's tick (CheckJoining), the same way a helper rejoins a new main.
-- Factories of two kinds, or main factories of two groups: nothing is done and
-- the panel says why.
local KIND_RANK={EXP=4,T3=3,T2=2,T1=1}
local function factoryKind(u)
    local ok,kind=TUNING.ChainDiagnostics.Pcall(function()
        if EntityCategoryContains(categories.AIR,u) then return 'air' end
        if EntityCategoryContains(categories.NAVAL,u) then return 'naval' end
        return 'land'
    end)
    return ok and kind or 'land'
end
local function factoryRank(u)
    local ok,rank=TUNING.ChainDiagnostics.Pcall(function()
        local hash=u:GetBlueprint().CategoriesHash or {}
        return hash.EXPERIMENTAL and KIND_RANK.EXP or hash.TECH3 and KIND_RANK.T3
            or hash.TECH2 and KIND_RANK.T2 or KIND_RANK.T1
    end)
    return ok and rank or 0
end
function Methods:ConfigureSelection(army,units)
    local picked,kinds,names,seen={},{},{},{}
    for _,u in ipairs(units or {}) do
        if u~=nil and not seen[u] and own(u,army) and factory(u) then
            seen[u]=true
            local kind=factoryKind(u)
            if not kinds[kind] then kinds[kind]=true; table.insert(names,kind) end
            table.insert(picked,u)
        end
    end
    if size(picked)==0 then return Msg('m07') end
    if size(picked)==1 then return self:Configure(army,picked[1]) end
    if size(names)>1 then
        table.sort(names)
        return Msg('mixed_factories',{table.concat(names,', ')})
    end
    -- The main factory: one that already leads a group, else the best free one.
    local root,best,bestRank,bestId
    for _,u in ipairs(picked) do
        local prior=self.bindings[u]
        if self:FactoryTaken(prior) and rawequal(prior.group.root,u) then
            if root and not rawequal(root,u) then return Msg('several_groups') end
            root=u
        end
    end
    if not root then
        for _,u in ipairs(picked) do
            local okDone,done=TUNING.ChainDiagnostics.Pcall(function() return u:GetFractionComplete() end)
            if okDone and done==1 and not self:GuardTarget(u) then
                local rank,id=factoryRank(u),entityNumber(u:GetEntityId())
                if not best or rank>bestRank or rank==bestRank and (id or 0)<(bestId or 0) then
                    best,bestRank,bestId=u,rank,id
                end
            end
        end
        root=best
    end
    if not root then return Msg('m01') end
    local answer=self:Configure(army,root)
    local g=self.current[army]
    if not g or not rawequal(g.root,root) then return answer end
    local joined,skipped=0,0
    for _,u in ipairs(picked) do
        if not rawequal(u,root) then
            local prior=self.bindings[u]
            local ok=true
            if self:FactoryTaken(prior) then
                if rawequal(prior.group,g) then ok=false   -- already a helper here
                elseif not prior.upgradePending and not prior.upgradeWaiting then
                    -- v131 rule: the newer selection is the player's newer order.
                    self:RetireHelper(prior.group,prior,'player_order')
                else ok=false end
            end
            if ok then ok=self:Install(g,u,false,true) end
            if ok then
                -- A factory that helps someone else is re-pointed: the player put it
                -- into this selection. Its old Guard goes now; the Assist follows
                -- from the tick.
                local elsewhere=self:GuardTarget(u)
                if elsewhere and not rawequal(elsewhere,root) then
                    TUNING.ChainDiagnostics.Pcall(IssueClearFactoryCommands,{u})
                end
                local rec=self.bindings[u]
                rec.joining={wait=true,at=GetGameTick(),tries=0,selected=true}
                joined=joined+1
            else skipped=skipped+1 end
        end
    end
    g.revision=(g.revision or 0)+1
    assemblyLog(g,'selection_configured','main='..diagnosticId(root)..' kind='..tostring(names[1])
        ..' joined='..tostring(joined)..' skipped='..tostring(skipped))
    return Msg('configured_many',{g.id,joined})
end
function Methods:Radius(g)
    -- The mod no longer assigns individual slot positions; the engine's
    -- GrowthFormation handles formation layout at dispatch time. There is no
    -- mod-assigned assembly radius to measure, so report 0.
    return 0
end
-- Transfer only the exact successor observed in the native upgrade callback.
function Methods:FinishFactoryUpgrade(g)
    local upgrades=g.pendingFactoryUpgrades
    if not upgrades or size(upgrades)==0 then return false end
    -- Complete a root replacement before helpers so they are checked against
    -- the successor, not a destroyed predecessor. If a root upgrade is still
    -- underway, defer helper transfers until its result or cancellation.
    local index=1
    for i,candidate in ipairs(upgrades) do
        if rawequal(candidate.old,g.root) then index=i; break end
    end
    local upgrade=upgrades[index]
    if not rawequal(upgrade.old,g.root) then
        local rootRec=self.bindings[g.root]
        if rootRec and (rootRec.upgradePending or rootRec.upgradeWaiting) then return false end
    end
    if GetGameTick()<=upgrade.at then return false end
    local old,new,rec=upgrade.old,upgrade.new,upgrade.rec
    -- Two independently recorded ledgers cannot be merged or replaced safely:
    -- neither one establishes ownership of the other's native build orders.
    -- Keep the pending transfer and both locks intact, and quarantine the
    -- successor even if the old group is subsequently disabled/reconfigured.
    local oldLock,newLock=self.productionLocks[old],self.productionLocks[new]
    local newRec=self.bindings[new]
    if rawequal(old,g.root) and newRec and not newRec.retired and newRec.group.enabled then
        self.possibleUpgradeLocks[new]=true
        assemblyLog(g,'upgrade_ledger_conflict','reason=successor_already_bound')
        self:Fail(g,'upgrade_successor_bound')
        return true
    end
    if rawequal(old,g.root) and newLock and not rawequal(oldLock,newLock) then
        self.possibleUpgradeLocks[new]=true
        assemblyLog(g,'upgrade_ledger_conflict','reason=distinct_successor_ledger')
        self:Fail(g,'upgrade_ledger_conflict')
        return true
    end
    table.remove(upgrades,index); rec.upgradeWaiting=nil
    if not own(new,g.army) or not factory(new) or new:GetFractionComplete()~=1 then
        -- Lost between the end of the upgrade and this pass; the place is the same.
        self:FactoryLost(g,rec,self:FactoryGone(new) and 'dead' or 'given'); return true
    end
    -- The main factory was lost while this one was upgrading.
    local apart=rec.standby or rec.joining
    local isRoot=rawequal(old,g.root)
    local wasAutomatic=rec.automatic
    rec.retired=true; rec.pending=nil; rec.collectPending=nil
    if self.bindings[old]==rec then self.bindings[old]=nil end
    for i=size(g.factories),1,-1 do if g.factories[i]==rec then table.remove(g.factories,i) end end
    if isRoot then
        g.root=new
        rememberRoot(g,new)
        if self.productionLocks[old] then
            self.productionLocks[new]=self.productionLocks[old]
            self.productionLocks[old]=nil
        end
    end
    local target=not isRoot and self:GuardTarget(new) or nil
    apart=apart and not isRoot and target==nil
    local canAttach=isRoot or apart or (target~=nil and rawequal(target,g.root)
        and (not wasAutomatic or automaticProducer(new)))
    if canAttach then
        local ok=self:Install(g,new,wasAutomatic,apart)
        if not ok then self:Fail(g,'factory_or_guard_changed'); return true end
        for _,e in ipairs(g.units) do if rawequal(e.producer,old) then e.producer=new end end
        g.leadCheck=true
        if apart then
            local newRecord=self.bindings[new]
            if g.root then newRecord.joining={wait=true,at=GetGameTick(),tries=0}
            else newRecord.standby=true; newRecord.ordersAtLoss=0 end
        end
    else
        -- Do not fabricate a Guard connection. The squad keeps its units;
        -- discovery may later rejoin the factory.
        self:KeepUnits(g,old)
        if g.production and g.production.enabled then self:MarkProtectiveLatch(g,'guard_changed') end
    end
    g.catalogue=nil; g.buildCache=nil; g.guardSnapshot=nil; g.guardCursor=nil
    g.discoveryStatus='waiting'; g.nativeObservation=nil; g.nativeRouteCache=nil
    g.revision=(g.revision or 0)+1
    self:UpgradeDiagnostic(g,'upgrade_inherited',new,old,nil)
    self:Trace(g,'factory_upgrade_inherited',new)
    return true
end
-- Observations are deliberately stricter than a timer: a gap of more than one
-- normal service interval invalidates the history, and tiny movement resets the
-- stationary clock. They cannot distinguish pathing failure from a manual Stop.
local function sampleApproachRecovery(stage,tick,pos)
    local r=stage.recovery
    if not r or tick<r.lastTick or tick-r.lastTick>TUNING.RECOVERY_SAMPLE_GAP then
        r={lastTick=tick,lastPos=pos,motionAnchor=pos,lastMotion=tick,quickReturns=0}
        stage.recovery=r; return r
    end
    if tick>r.lastTick then
        -- Compare against an anchor as well as the previous sample so slow,
        -- cumulative movement cannot be misclassified as stationary forever.
        if distance(pos,r.motionAnchor)>TUNING.RECOVERY_MOVEMENT_DISTANCE_SQ then
            r.lastMotion=tick; r.motionAnchor=pos
        end
        if distance(pos,r.lastPos)>TUNING.RECOVERY_MOVEMENT_DISTANCE_SQ then
            r.movingSince=r.movingSince or r.lastTick
            if tick-r.movingSince>=TUNING.RECOVERY_MOVEMENT_RESET_TICKS then r.quickReturns=0 end
        else r.movingSince=nil end
        r.lastTick=tick; r.lastPos=pos
    end
    return r
end
-- A partial departure is allowed only for explicitly excluded stuck members;
-- missing members or native production uncertainty cannot fill the quota.
local function partialProductionQuiet(g)
    if idleRegistryIncomplete then return false end
    for _,rec in ipairs(g.factories or {}) do
        if rec.pending or rec.upgradePending or rec.upgradeWaiting then return false end
    end
    local function quiet(p)
        if not p then return true end
        if type(p.army)=='number' and p.army~=g.army then return true end
        if p.blocked or p.unknownNativeIssue or p.waiting then return false end
        for _,n in pairs(p.issued or {}) do if type(n)~='number' or n~=0 then return false end end
        if next(p.active or {}) then return false end
        return true
    end
    quiet=TUNING.ChainDiagnostics.Wrap('runtime.partialProductionQuiet.quiet',quiet)
    if not quiet(g.production) then return false end
    for _,rt in ipairs(idleRuntimes) do
        if next(rt.possibleUpgradeLocks or {}) then return false end
        for _,p in pairs(rt.productionLocks or {}) do if not quiet(p) then return false end end
    end
    return true
end
-- v138: taking a tracked unit back from whatever it is doing. The buffer must
-- end in the normal positive state -- the whole squad, at its places, free of
-- foreign commands and accounted for -- so only the assembly order follows and
-- dispatch can hand the squad the standard patrol route.
-- The observed command is logged once per unit per pass (bounded by assemblyLog),
-- because after the clear it cannot be reconstructed.
function Methods:ControlTakeover(g,e,u,origin)
    local q=queue(u)
    local shape='empty'
    if size(q)>0 then
        local head=q[1]
        shape='type='..tostring(type(head)=='table' and head.commandType or '?')..' n='..tostring(size(q))
        -- v179: where the command pointed, so a log tells a click on the
        -- ground from the engine's own Attack on a unit (game_28341001).
        if type(head)=='table' then
            if type(head.x)=='number' and type(head.z)=='number' then
                shape=shape..string.format(' at=%.0f,%.0f',head.x,head.z)
            elseif head.target~=nil and head.target~=false or head.targetId~=nil then
                shape=shape..' target=true'
            end
        end
        shape=shape..' clicks='..tostring(e.clicks and size(e.clicks) or 0)
    end
    e.clicks=nil; e.clickSeen=nil
    local ok=TUNING.ChainDiagnostics.Pcall(IssueClearCommands,{u})
    local tick=GetGameTick()
    e.commanded=true
    e.phase='held'; e.heldTick=tick
    e.staged=false; e.stage=nil; e.landed=nil
    e.stageRetries=nil; e.stageRetryAt=nil; e.pathFails=nil
    e.surplusDeferred=nil; e.exitNudge=nil; e.reGatherAt=nil
    e.arrivalPoint=nil; e.arrivalRadius=nil; e.ringArrival=nil
    -- v178: a forwarded unit taken back goes to a cell at the rally again.
    e.forward=nil
    -- The baseline belonged to the cleared queue; the next pass reads it anew.
    e.baseline=nil
    e.controlTaken=(e.controlTaken or 0)+1
    local idOk,id=TUNING.ChainDiagnostics.Pcall(function() return u:GetEntityId() end)
    assemblyLog(g,'control_taken','unit='..(idOk and tostring(id) or '?')..' source='..tostring(origin)
        ..' was='..shape..' cleared='..tostring(ok==true))
    return ok
end
-- v138: Control OFF. A unit the player or the engine ordered away leaves the
-- buffer as before, but the group remembers it and adopts it again once it
-- stands idle at the rally. An empty queue (a possible manual Stop) and a
-- displaced unit are NOT remembered: those are the player's stash and the mod's
-- own problem respectively. The registry is bounded and the memory expires.
local RELEASED_MAX=64
local READOPT_CHECK_TICKS=30
local READOPT_PER_PASS=4
local READOPT_TTL=900
function Methods:RememberReleased(g,e,u)
    if not g or not u then return end
    if self:ControlEnabled() then return end
    local list=g.releasedUnits
    if type(list)~='table' then list={}; g.releasedUnits=list end
    if table.getn(list)>=RELEASED_MAX then table.remove(list,1) end
    table.insert(list,{unit=u,blueprint=e and e.blueprint or nil,tick=GetGameTick()})
end
function Methods:ReadoptReleased(g)
    local list=g.releasedUnits
    if type(list)~='table' then return 0 end
    if table.getn(list)==0 or self:ControlEnabled() then
        g.releasedUnits=nil; g.readoptCursor=nil; return 0
    end
    local tick=GetGameTick()
    if g.readoptAt and tick-g.readoptAt<READOPT_CHECK_TICKS then return 0 end
    g.readoptAt=tick
    local rally=effectiveRally(g)
    if not rally then return 0 end
    local scan=g.rallyScan
    local limit=scan and type(scan.radius)=='number' and scan.radius or RALLY_SCAN_BASE_RADIUS
    if limit<RALLY_SCAN_BASE_RADIUS then limit=RALLY_SCAN_BASE_RADIUS end
    local total=table.getn(list)
    local start=math.mod(g.readoptCursor or 0,total)+1
    local kept,adopted={},0
    for i=1,total do
        local rec=list[start+i-1>total and start+i-1-total or start+i-1]
        local u=rec.unit
        if not u or tick-rec.tick>READOPT_TTL then
            -- Expired memory: the unit is somebody else's now.
        elseif not own(u,g.army) or not mobile(u) then
            -- Left, died or turned into a building: nothing to adopt.
        else
            local busy=size(queue(u))>0
            local pos=busy and nil or position(u)
            local lonely=true
            for _,other in ipairs(self.groups or {}) do
                if lonely and other.army==g.army and other.enabled then
                    for _,e2 in ipairs(other.units or {}) do
                        if rawequal(e2.object,u) then lonely=false; break end
                    end
                end
            end
            if busy or not pos or not lonely then
                table.insert(kept,rec)
            elseif distance(pos,rally)>limit*limit then
                table.insert(kept,rec)
            elseif adopted>=READOPT_PER_PASS then
                table.insert(kept,rec)
            elseif size(g.units)>=512 then
                table.insert(kept,rec)
            else
                local bp=rec.blueprint
                local okBp,readBp=TUNING.ChainDiagnostics.Pcall(function() return u:GetBlueprint().BlueprintId end)
                if okBp and readBp then bp=readBp end
                table.insert(g.units,{object=u,blueprint=bp,producer=g.root,
                    phase='held',heldTick=tick,tick=tick,commanded=true,staged=false,readopted=true})
                self.seen[u]=true
                adopted=adopted+1
                local idOk,id=TUNING.ChainDiagnostics.Pcall(function() return u:GetEntityId() end)
                assemblyLog(g,'control_readopted','unit='..(idOk and tostring(id) or '?')..' bp='..tostring(bp))
            end
        end
    end
    if adopted>0 and g.production and g.production.enabled
        and (g.production.blocked=='candidate_foreign_release' or g.production.blocked=='candidate_released') then
        -- The reason for the block was the missing members; they are back.
        g.production.blocked=nil
    end
    if table.getn(kept)==0 then g.releasedUnits=nil; g.readoptCursor=nil
    else
        g.releasedUnits=kept
        g.readoptCursor=math.mod(start-1+total,table.getn(kept))
    end
    return adopted
end
-- v177 (owner's design, 2026-12-29; TRAJECTORY.md 11.4): the wave is the
-- experimental plus ALL of its squads, so a full squad under a wave is HELD at
-- the rally instead of being sent by its own route, and the group goes on to
-- its next squad -- the factory builds the next one of the queue while the held
-- one waits.  The held squad keeps its entries in `g.units` (`entry.wave=<squad
-- id>`): the keep pass still watches them (a death, a player's order), and the
-- wave takes exactly them.  Returns true when the squad was held.
function Methods:WaveHold(g,chosen,selected)
    -- v191: a lone SACU is a leader of the wave, not a squad of it. A lone unit
    -- that is not a SACU (a modded one without the category) is named once and
    -- stays a squad of one, as before.
    local leaderEntry,leaderWhy,loneEntry=self:SacuLeaderOf(g,chosen)
    if leaderEntry then return self:SacuLead(g,leaderEntry) end
    if leaderWhy=='not_sacu' and loneEntry then
        sacuSkip(g,'not_sacu','blueprint='..tostring(loneEntry.blueprint))
    end
    local leaving={}
    for _,u in ipairs(chosen) do leaving[u]=true end
    local blueprints={}
    for _,e in ipairs(g.units) do
        if leaving[e.object] then blueprints[table.getn(blueprints)+1]=e.blueprint end
    end
    local kind=self:SquadKindOf(blueprints)
    -- v191: the squad's tier against the bar of its type.
    local tier=self:SquadTierOf(blueprints)
    local hold,word,mixed,bar=self:WaveHoldDecision(kind,tier)
    if not hold then
        -- Said once per change, so a log shows why a squad left under a wave:
        -- `kind` is a leader of another type with a factory of its own type
        -- standing somewhere (no mixture), `no_experimental` is an empty zone,
        -- `tier` is a squad below the bar of its type.
        if word~='wave_off' then
            local key=tostring(word)..'/'..kind..'/'..tostring(tier)..'/'..tostring(bar)
            if g.waveSkipKey~=key then
                g.waveSkipKey=key
                assemblyLog(g,'experimental_hold_skipped','reason='..tostring(word)..' kind='..kind
                    ..' tier='..tostring(tier)..' bar='..tostring(bar))
            end
        end
        return false
    end
    g.waveSkipKey=nil
    -- The last squad of a finite list: holding it would end the group with the
    -- squad still standing there, so it goes by its own route and says so.
    if self:AdvanceCompletes(g) then
        assemblyLog(g,'experimental_hold_skipped','reason=last_squad kind='..kind)
        return false
    end
    self.waveSquadSeq=(self.waveSquadSeq or 0)+1
    local seq=self.waveSquadSeq
    local tick=GetGameTick()
    local count=0
    for _,e in ipairs(g.units) do
        if leaving[e.object] then e.wave=seq; e.waveTick=tick; count=count+1 end
    end
    g.waveSquads=g.waveSquads or {}
    g.waveSquads[table.getn(g.waveSquads)+1]={id=seq,kind=kind,tick=tick,units=count,
        leader=word,mixed=mixed==true,plan=g.planIndex,tier=tier}
    g.waveOrphanSince=nil
    assemblyLog(g,'experimental_hold','squad='..tostring(seq)..' kind='..kind
        ..' leader='..tostring(word)..' mixed='..tostring(mixed==true)
        ..' units='..tostring(count)..' held_squads='..tostring(table.getn(g.waveSquads))
        ..' take='..tostring(self:ExperimentalZone().take)
        ..' tier='..tostring(tier)..' bar='..tostring(bar))
    -- The wave looks again at once, not after its interval.
    self.experimentalWaveCheck=nil
    self:Advance(g)
    return true
end

-- Would Advance end the group?  The last repeat of the last plan of a finite
-- list, with no edited list waiting to replace it (the mirror of Advance).
function Methods:AdvanceCompletes(g)
    if g.pendingPlans then return false end
    if g.cycleList~=false then return false end
    local plan=g.plans and g.plans[g.planIndex]
    if not plan then return false end
    if (g.planRepeat or 1)+1<=(plan.repeats or 1) then return false end
    return g.planIndex>=size(g.plans)
end

-- v177: a held squad whose leader is gone goes by its own route.  Not at the
-- first empty pass -- the sweep runs every EXPERIMENTAL_SCAN ticks and the
-- experimental may be busy for a moment -- but after EXPERIMENTAL_HOLD_GRACE
-- ticks without an identified experimental that may take it.  The wave
-- switched off releases at once.  One squad per pass, the oldest first, each a
-- dispatch of its own; the group already advanced when the squad was held.
-- Returns true when a squad left this pass.
function Methods:WaveHoldCheck(g,route,tick)
    if table.getn(g.waveSquads or {})==0 then g.waveOrphanSince=nil; return false end
    local zone=self:ExperimentalZone()
    local why,batch=nil,nil
    if zone.wave==false then
        why,batch='wave_off',g.waveSquads[1]
    else
        -- v191: each held squad is asked for on its own -- its type and its
        -- tier against the bar of now. A SACU standing as a leader is asked for
        -- by nobody: it waits for its squads as long as the wave is on. The
        -- first squad nobody wants is the one released, after the grace.
        local unwanted,word=nil,nil
        for _,item in ipairs(g.waveSquads) do
            if not item.sacuLead then
                local ok,reason=self:WaveHoldDecision(item.kind or 'land',item.tier)
                if not ok and unwanted==nil then unwanted,word=item,reason end
            end
        end
        if unwanted==nil then
            g.waveOrphanSince=nil
        else
            g.waveOrphanSince=g.waveOrphanSince or tick
            if tick-g.waveOrphanSince>=EXPERIMENTAL_HOLD_GRACE then
                batch=unwanted
                why=(word=='tier') and 'tier' or 'no_leader'
            end
        end
    end
    if not why or not batch then return false end
    local chosen,selected={},{}
    for _,e in ipairs(g.units) do
        if e.wave==batch.id then
            chosen[table.getn(chosen)+1]=e.object; selected[e.object]=true
            e.wave=nil; e.waveTick=nil; e.forward=nil
        end
    end
    -- v180 (ENGINE-RULES E-47): the list is grown by index (ExperimentalHold), so
    -- it is shrunk by rebuilding -- table.remove would freeze its engine-side
    -- length and the next held squad would not count.
    local remaining={}
    for _,other in ipairs(g.waveSquads) do
        if other~=batch then remaining[table.getn(remaining)+1]=other end
    end
    g.waveSquads=remaining
    -- The next unwanted squad, if any, gets its own grace.
    g.waveOrphanSince=nil
    assemblyLog(g,'experimental_hold_released','squad='..tostring(batch.id)..' reason='..why
        ..' units='..tostring(table.getn(chosen))..' kind='..tostring(batch.kind)
        ..' held_squads='..tostring(table.getn(g.waveSquads))
        ..(batch.sacuLead and ' leader=sacu' or ''))
    if table.getn(chosen)==0 then return false end
    self:DispatchSquad(g,chosen,selected,route,tick,false)
    return true
end

-- v178 (owner's design, 2026-12-29; TRAJECTORY.md 11.4): the rally must not
-- fill up with held squads.  Two held squads at one rally -- a pair, the unit
-- the merges and the panel already think in -- do not wait there for the rest
-- of the wave: they go in formation to their experimental and wait near it,
-- so a rally holds at most one squad while the factory builds the next.  The
-- pair stays held (`entry.wave`, `g.waveSquads`, now with `forward`), and the
-- wave takes it from wherever it is -- standing near the experimental or
-- still on the way ("перехват").  Two rallies whose rings on the map touch are
-- one rally (EXPERIMENTAL.RALLY_SITE_RADIUS, 4 world units -- the owner's
-- measure is the mod's own ring around the rally, radius 1.92 at the zoom of
-- the commander spawn; the engine's rally marker, radius 1, would give 2).
-- Every further pair of the same experimental waits one FORWARD_SPREAD behind
-- the pair before it; a rally already near the experimental sends nothing.
function Methods:WaveForward(progress,zone,tick)
    if type(EXPERIMENTAL.ForwardPairs)~='function' or type(EXPERIMENTAL.ForwardPoint)~='function' then return end
    local leader=progress.leaders and progress.leaders[1] or nil
    if type(leader)~='table' then return end
    local candidates={}
    for _,squad in ipairs(progress.squads or {}) do
        if type(squad)=='table' and (squad.batch or 0)>0 then candidates[table.getn(candidates)+1]=squad end
    end
    local sets=EXPERIMENTAL.ForwardPairs(candidates,progress.held,progress.take)
    if table.getn(sets)==0 then return end
    -- The experimental's live position: the scan's is up to EXPERIMENTAL_SCAN ticks old.
    local u=self:LeaderObject(leader)
    local at=leader.position
    if own(u,self.army) then
        local ok,pos=D.Pcall(function() return u:GetPosition() end)
        if ok and type(pos)=='table' then at={pos[1],pos[2],pos[3]} end
    end
    if type(at)~='table' then return end
    local formation=zone.formation or 'AttackFormation'
    self.waveForwardOrder=self.waveForwardOrder or {}
    for _,pair in ipairs(sets) do
        local order=(self.waveForwardOrder[leader.id] or 0)+1
        local site=tostring(math.floor(pair.anchor[1]))..','..tostring(math.floor(pair.anchor[3]))
        local point,why=EXPERIMENTAL.ForwardPoint(at,pair.anchor,order)
        if not point then
            -- Said once per site and reason: the rally stands next to the experimental.
            local key=site..'/'..tostring(why)
            if self.waveForwardSkip~=key then
                self.waveForwardSkip=key
                experimentalLog('experimental_forward_skipped','reason='..tostring(why)..' site='..site
                    ..' leader='..tostring(leader.id))
            end
        else
            local okPoint,checked=D.Pcall(checkedPoint,point)
            point=okPoint and checked or nil
        end
        if point then
            local objects,names={},{}
            for _,squad in ipairs(pair.squads) do
                local g=squad.object
                for _,e in ipairs(g and g.units or {}) do
                    if e.wave==squad.batch and own(e.object,self.army) then objects[table.getn(objects)+1]=e.object end
                end
                names[table.getn(names)+1]='s'..tostring(squad.id)..'.'..tostring(squad.batch)
            end
            if table.getn(objects)>0 then
                local cleared,clearError=D.Pcall(IssueClearCommands,objects)
                if not cleared then
                    experimentalLog('experimental_forward_failed','phase=clear squads='..table.concat(names,',')
                        ..' error='..tostring(clearError))
                    return
                end
                local issued,issueError=D.Pcall(IssueFormMove,objects,point,formation,0)
                if not issued then
                    experimentalLog('experimental_forward_failed','phase=move squads='..table.concat(names,',')
                        ..' error='..tostring(issueError))
                    return
                end
                local forward={tick=tick,point=point,leader=leader.id,order=order}
                for _,squad in ipairs(pair.squads) do
                    local g=squad.object
                    if type(squad.record)=='table' then squad.record.forward=forward end
                    squad.forward=forward
                    local count=0
                    for _,e in ipairs(g and g.units or {}) do
                        if e.wave==squad.batch then
                            e.forward=forward; count=count+1
                            -- The cell is free for the squad forming next.
                            if e.slot then
                                if rawequal(e.slot.entry,e) then e.slot.entry=nil end
                                e.slot=nil
                            end
                            e.staged=false; e.stage=nil; e.arrivalPoint=nil; e.lastTarget=nil
                        end
                    end
                    if g then
                        assemblyLog(g,'experimental_forward','squad='..tostring(squad.batch)..' units='..tostring(count)
                            ..' leader='..tostring(leader.id)..' to='..tostring(math.floor(point[1]))..','..tostring(math.floor(point[3])))
                    end
                end
                self.waveForwardOrder[leader.id]=order
                experimentalLog('experimental_forward','squads='..table.concat(names,',')..' units='..tostring(table.getn(objects))
                    ..' leader='..tostring(leader.id)..' kind='..tostring(progress.kind or 'none')
                    ..' site='..site..' to='..tostring(math.floor(point[1]))..','..tostring(math.floor(point[3]))
                    ..' order='..tostring(order)..' formation='..tostring(formation))
            end
        end
    end
end

-- The native orders that send one squad from the rally: the ordinary dispatch
-- and, since v177, the release of a squad the wave had held.  `selected` is the
-- set of objects leaving the group (the trajectory split may have narrowed
-- `chosen` below it, as before); `advance` moves the group to its next plan --
-- a held squad did that when it was held.
-- Quarantine before the first native call: a thrown or partially applied
-- clear/route is still a possible departure and must never be reclaimed.
function Methods:DispatchSquad(g,chosen,selected,route,tick,advance)
    quarantineDepartures(chosen)
    local kept={}
    for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
    setUnits(g,kept,'dispatched')
    g.dispatchAttempt=(g.dispatchAttempt or 0)+1
    local attempt=g.dispatchAttempt
    assemblyLog(g,'route_submitting','attempt='..tostring(attempt)..' units='..tostring(size(chosen))..' steps='..tostring(size(route)))
    local cleared,clearError=TUNING.ChainDiagnostics.Pcall(IssueClearCommands,chosen)
    if not cleared then
        assemblyLog(g,'route_failed','attempt='..tostring(attempt)..' phase=clear result=unknown_partial')
        error(clearError)
    end
    for i,step in ipairs(route) do
        -- v165: a pinned step is issued on the unit itself (the engine's targeted
        -- order); when that unit is already gone the point is used instead and the
        -- loss is written down rather than silently downgraded.
        local pinTarget=type(step.target)=='table' and step.target or nil
        local pinUnit=nil
        if pinTarget then
            local reason
            pinUnit,reason=livePinUnit(pinTarget.id,pinTarget.army)
            if not pinUnit then
                assemblyLog(g,'trajectory_pin_lost','step='..tostring(i)
                    ..' target='..tostring(pinTarget.id)..' reason='..tostring(reason))
            end
        end
        local issued,issueError=TUNING.ChainDiagnostics.Pcall(function()
            if pinUnit then
                if step.action == 'repair' then IssueRepair(chosen,pinUnit)
                else IssueFormAttack(chosen,pinUnit,g.formation,0) end
            elseif step.action == 'patrol' then
                IssueFormPatrol(chosen,step.position,g.formation,0)
            elseif step.action == 'attack' then
                IssueFormAttack(chosen,step.position,g.formation,0)
            elseif step.action == 'aggressiveMove' then
                IssueFormAggressiveMove(chosen,step.position,g.formation,0)
            else
                IssueFormMove(chosen,step.position,g.formation,0)
            end
        end)
        if not issued then
            assemblyLog(g,'route_failed','attempt='..tostring(attempt)..' phase=step step='..tostring(i)..' result=unknown_partial')
            error(issueError)
        end
    end
    assemblyLog(g,'route_submitted','attempt='..tostring(attempt)..' units='..tostring(size(chosen))..' steps='..tostring(size(route))
        ..' remaining='..tostring(size(g.units))..' submitted_batches='..tostring((g.sent or 0)+1))
    rememberDepartures(chosen,tick)
    do
        local okRecord,recordError=TUNING.ChainDiagnostics.Pcall(function() self:RecordDispatch(g,chosen,route,tick) end)
        if not okRecord then WARN('[PSG_ASSEMBLY] dispatch_record_failed: ' .. tostring(recordError)) end
    end
    -- Other in-flight approaches of this group may still hold claims.
    g.sent = g.sent+1
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' army=' .. tostring(g.army)
        .. ' factory=' .. diagnosticId(g.root) .. ' submitted_batch=' .. tostring(g.sent)
        .. ' units=' .. tostring(size(chosen)) .. ' template=' .. tostring(g.planIndex))
    if advance~=false then self:Advance(g) end
end
function Methods:TickGroup(g)
    g.stageNeeded=false
    if not g.enabled then return end
    -- Lost, upgraded, returned and reassigned factories (succession.lua). A temporarily
    -- unreadable main factory suspends the group without a fault.
    if self:TickFactories(g) then return end
    self:TickTiers(g)
    -- v191: the lone SACU is a leader of the wave now (SacuLead, from WaveHold);
    -- the walk to a neighbour of v190 is gone.
    -- Without a main factory the squad keeps its rally and its members go on gathering.
    local native=g.root and checkedPoint(g.root:GetRallyPoint()) or nil
    if native and (not g.nativeRally or distance(native,g.nativeRally)>1) then
        if g.nativeCandidate and distance(native,g.nativeCandidate)<=1 then g.nativeSamples=g.nativeSamples+1
        else g.nativeCandidate=native; g.nativeSamples=1 end
        -- Debounce engine roll-off/transient rally readings; never release the
        -- whole buffer for an invalid coordinate or every repeated poll.
        if g.nativeSamples>=3 then
            g.nativeRally=native; g.nativeCandidate=nil; g.nativeSamples=0
            if not g.rally or distance(native,g.rally)>1 then
                self:MoveAssembly(g,native,'native_rally_adopted')
            end
        end
    else g.nativeCandidate=nil; g.nativeSamples=0 end

    if size(g.units)==0 then g.grid=nil else self:RefreshGrid(g) end

    -- Keep the engine's roll-off and move only registered members to their
    -- cells. A changed queue releases the unit; failed movement is retried a
    -- bounded number of times. Sent squads are never commanded again.

    -- Reserve composition before taking over a newly built unit. A tracked
    -- surplus is not automatically ours to clear or nudge. Existing commanded
    -- and in-flight entries retain priority, especially after a plan edit.
    local takeoverSlots,takeoverAllowed={},{}
    local function eligibleForTakeover(e)
        local ok,valid=TUNING.ChainDiagnostics.Pcall(function()
            return own(e.object,g.army) and e.object:GetFractionComplete()==1
        end)
        return ok and valid==true
    end
    eligibleForTakeover=TUNING.ChainDiagnostics.Wrap('runtime.TickGroup.eligibleForTakeover',eligibleForTakeover)
    for bp,n in pairs(g.required or {}) do takeoverSlots[bp]=n end
    for _,e in ipairs(g.units) do
        if e.wave then
            -- v177: a unit held for the wave is already a full squad's; it takes
            -- no place of the squad forming now, or the next one would never be
            -- taken over.
            takeoverAllowed[e]=true
        elseif (e.commanded or e.stage or e.staged) and eligibleForTakeover(e) and (takeoverSlots[e.blueprint] or 0)>0 then
            takeoverAllowed[e]=true; takeoverSlots[e.blueprint]=takeoverSlots[e.blueprint]-1
        end
    end
    for _,e in ipairs(g.units) do
        if not (e.commanded or e.stage or e.staged) and eligibleForTakeover(e) and (takeoverSlots[e.blueprint] or 0)>0 then
            takeoverAllowed[e]=true; takeoverSlots[e.blueprint]=takeoverSlots[e.blueprint]-1
        end
    end
    local kept = {}
    -- v179: one line per pass for the player's gesture and for the grace, not
    -- one per unit -- a gesture names a whole held wave at once.
    local playerReleased={count=0,wave=0,forward=0,empty=0,first=nil}
    local clickWait={count=0,clicks=0}
    for _, e in ipairs(g.units) do
        local u = e.object
        local keep = own(u, g.army) and u:GetFractionComplete() == 1
        if keep and g.rally then
            if e.baseline == nil then
                e.baseline = captureBaseline(u)
                if e.baseline then
                    e.baselineTick=GetGameTick()
                    self:Trace(g,'baseline_observed',u)
                    -- v121: a just-tracked unit may still carry the factory's
                    -- inherited patrol (game_28300726: the air group's route
                    -- lived only inside this <=120-tick window while the UI
                    -- observation was invalid all game). Plant it as a
                    -- rally-keyed group route so dispatch is not a race.
                    self:PlantExitRoute(g,e,u)
                end
            end
            local q = queue(u)
            if not e.commanded and not takeoverAllowed[e] then e.surplusDeferred=true end
            local attached = u:IsUnitState('Attached') == true

            -- Phase 'exit': the engine is rolling the unit off the pad. Give it
            -- time to finish the штатный move-off, then, if it stalls near the
            -- factory in an idle state, re-issue a helping Move toward the
            -- factory rally (game_28270617) only with explicit opt-in. Retries
            -- are spaced 5 s apart and capped at ~1 minute. Time alone cannot
            -- justify releasing a unit. Nonempty foreign queues are untouched;
            -- a manual Stop remains ambiguous and is disclosed in the UI.
            if not e.departed then
                if attached and e.carrier then self:CarrierRecover(g,e,u) end
                -- v131: no pad is left to clear when the factory is gone.
                if not e.orphan and self:FactoryGone(e.producer) then e.orphan=true end
                -- A plane launched by a carrier is out as soon as it is
                -- detached; it may hover right above the moving ship.
                if not attached and GetGameTick() - e.tick >= 20
                    and (e.carrier or e.orphan or distance(position(u), position(e.producer)) >= 36) then
                    e.carrierHint=nil
                    e.departed = true
                    e.exitObservedTick=GetGameTick()
                    assemblyLog(g,'factory_exit','unit='..tostring(u:GetEntityId())..' producer='..(e.orphan and 'lost' or tostring(e.producer:GetEntityId())))
                    if e.exitNudge then
                        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=exit_nudge_departed'
                            .. ' unit=' .. tostring(u:GetEntityId())
                            .. ' attempts=' .. tostring(e.exitNudge.attempts))
                    end
                else
                    local age = GetGameTick() - e.tick
                    -- Only an idle unit with an empty queue is eligible: a
                    -- unit that still has the engine move-off (or a previous
                    -- nudge Move) in its queue is not idle and is left alone.
                    if g.retryIdleMoves==true and not g.paused and takeoverAllowed[e] and not e.surplusDeferred and g.rally and age >= TUNING.EXIT_NUDGE_FIRST and age <= TUNING.EXIT_NUDGE_TIMEOUT
                        and not attached and size(q) == 0
                        and unitIdle(u) then
                        if not e.exitNudge then e.exitNudge = { attempts = 0 } end
                        if not e.exitNudge.lastTick or GetGameTick() - e.exitNudge.lastTick >= TUNING.EXIT_NUDGE_INTERVAL then
                            e.exitNudge.attempts = e.exitNudge.attempts + 1
                            e.exitNudge.lastTick = GetGameTick()
                            e.exitNudge.pos = effectiveRally(g)
                            IssueMove({u}, effectiveRally(g))
                            self:Trace(g,'exit_nudge',u)
                            LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=exit_nudge'
                                .. ' unit=' .. tostring(u:GetEntityId())
                                .. ' attempt=' .. tostring(e.exitNudge.attempts))
                        end
                    end
                    -- Time alone does not establish the agreed repeated-idle
                    -- and no-motion criteria. Stop nudging after the budget,
                    -- but retain the unit until a separate recovery decision.
                    -- In particular, do not release an attached/moving unit
                    -- merely because it spent a minute on the factory pad.
                end
            end

            -- A real player order always wins and is checked BEFORE any
            -- assembly work: otherwise a Stop would be "repaired" and the
            -- player's command would be overwritten.
            -- Before takeover the unit still carries the engine's own route, so
            -- the baseline comparison decides; after takeover our cleared
            -- (empty) queue is the only legitimate state -- any non-empty
            -- queue means the player issued a new order.
            -- Re-read the queue: the nudge above may have issued a Move that
            -- changed it since the snapshot at the top of this block.
            q = queue(u)
            local foreign = e.commanded and not (e.stage and queueClean(e.stage.baseline,u)
                    or (not e.stage and (queueIsOurMove(q, nil) or (e.forward~=nil and isOurForwardMove(q, e.forward)))))
                or (not e.commanded and playerOverride(e.baseline, u)
                    and not isOurNudgeMove(q, e.exitNudge and e.exitNudge.pos))
            if keep and e.playerOrder then
                -- v179: three Move clicks within the window -- the player's
                -- order by the owner's rule.  The unit is his with whatever its
                -- queue holds, Control ON or OFF, held for the wave or not;
                -- nothing is cleared or issued.
                keep=false; g.released=g.released+1
                if g.production and g.production.enabled and not g.production.blocked then
                    g.production.blocked='candidate_foreign_release'
                end
                self:RememberReleased(g,e,u)
                playerReleased.count=playerReleased.count+1
                if e.wave then playerReleased.wave=playerReleased.wave+1 end
                if e.forward then playerReleased.forward=playerReleased.forward+1 end
                if size(q)==0 then playerReleased.empty=playerReleased.empty+1 end
                if not playerReleased.first then playerReleased.first=diagnosticId(u) end
                self:Trace(g,'player_order_released',u)
            elseif keep and foreign then
                -- v125: a Move/FormMove into the unit's own assembly area is
                -- a re-gather gesture ("fly in again"), not a withdrawal.
                -- Keep the unit and its queue untouched: the player's Move
                -- runs, then the ordinary staging/acceptance logic counts it
                -- again. A Move anywhere else, or any other command, releases
                -- exactly as before (owner directive: player orders may be
                -- nudged slightly for robustness, never redesigned).
                local reGather=false
                if size(q)>0 and type(q[1])=='table'
                    and (q[1].commandType==2 or q[1].commandType==4)
                    and type(q[1].x)=='number' and type(q[1].z)=='number' then
                    local to={q[1].x,0,q[1].z}
                    reGather=TUNING.Grid.At(g,e,to) or g.rally and distance(to,g.rally)<=25
                end
                if reGather then
                    local now=GetGameTick()
                    if not e.reGatherAt or now-e.reGatherAt>300 then
                        e.reGatherAt=now
                        assemblyLog(g,'manual_restage_kept','unit='..tostring(u:GetEntityId()))
                    end
                elseif self:ControlEnabled() then
                local now=GetGameTick()
                if e.clickSeen and now>=e.clickSeen and now-e.clickSeen<=PLAYER_ORDER_GRACE then
                    -- v179: the player clicked on this unit a moment ago; the
                    -- second and third click of his gesture may be on the way.
                    -- The window is waited out before the unit is taken back.
                    clickWait.count=clickWait.count+1
                    clickWait.clicks=math.max(clickWait.clicks,e.clicks and size(e.clicks) or 0)
                else
                -- v138: the owner chose to take tracked units back from any
                -- situation. The foreign command is replaced by the assembly
                -- order; the unit then stands at its place, unoccupied, and
                -- receives the standard patrol route with the squad.
                self:ControlTakeover(g,e,u,size(q)>0 and 'foreign_queue' or 'player_order')
                q=queue(u)
                end
                else
                keep = false; g.released = g.released + 1
                if g.production and g.production.enabled and not g.production.blocked then
                    -- An observed different command is stronger evidence than
                    -- an empty queue, which could be Stop or failed pathing.
                    g.production.blocked = size(q)>0 and 'candidate_foreign_release' or 'candidate_released'
                end
                self:RememberReleased(g,e,u)
                assemblyLog(g,'manual_or_foreign_release','unit='..tostring(u:GetEntityId()))
                self:Trace(g,'external_queue_released',u)
                -- Diagnostic: log what command triggered the release, so a
                -- squad that loses all its units is traceable in the game log.
                local qSize=size(q)
                local cmdInfo='empty'
                if qSize>0 and type(q[1])=='table' then
                    cmdInfo='type=' .. tostring(q[1].commandType) .. ' count=' .. tostring(qSize)
                    if q[1].x then cmdInfo=cmdInfo .. ' x=' .. tostring(q[1].x) .. ' z=' .. tostring(q[1].z) end
                    if q[1].target then cmdInfo=cmdInfo .. ' target=true' end
                end
                LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=external_queue_released'
                    .. ' unit=' .. tostring(u:GetEntityId())
                    .. ' commanded=' .. tostring(e.commanded)
                    .. ' queue=' .. cmdInfo)
                end
            end

            if keep and e.surplusDeferred and takeoverAllowed[e] and not e.commanded and size(q)==0 then
                if g.retryIdleMoves==true then
                    -- v129: a surplus unit waits for its squad with an empty
                    -- queue simply because its inherited way to the rally has
                    -- ended (game_28310352: five frigates ordered by the player
                    -- were dropped here and the squad froze at 45/50). The
                    -- group's Move retry option already accepts an empty queue
                    -- on the way to the rally; the same rule applies here.
                    e.surplusDeferred=nil
                    -- Still on the pad: a fresh window for the exit nudge.
                    if not e.departed then e.tick=GetGameTick() end
                    assemblyLog(g,'surplus_joined','unit='..tostring(u:GetEntityId())
                        ..' departed='..tostring(e.departed==true))
                elseif self:ControlEnabled() then
                    -- v138 Control ON: an empty queue is the state the assembly
                    -- needs anyway; the unit keeps its place in the squad.
                    self:ControlTakeover(g,e,u,'ambiguous_stop')
                else
                    -- Without the option an empty queue may be a manual Stop:
                    -- release it without clearing or issuing a command.
                    keep=false; g.released=g.released+1
                    if g.production and g.production.enabled and not g.production.blocked then g.production.blocked='candidate_released' end
                    -- No memory here: an empty queue may be a deliberate Stop,
                    -- and the player's stash is exactly what Control OFF keeps.
                    assemblyLog(g,'surplus_ambiguous_stop','unit='..tostring(u:GetEntityId()))
                end
            end

            if keep and e.stage then
                local stage=e.stage
                local tick=GetGameTick()
                local pos=position(u)
                -- v126: approach queue forensics. The owner's question in
                -- game_28302961 was "who removed the Move from unit 345" and
                -- the log held no answer: an empty queue is invisible in
                -- retrospect. Sample the live queue every tick (it is already
                -- read above) and log TRANSITIONS only, so the game log shows
                -- what the queue held, when it changed, and how far the unit
                -- was from the staging point. Three states: 'empty', 'ours'
                -- (our own approach Move still queued) and 'foreign:<cmd>'
                -- (anything else -- a player order or another widget; the
                -- number is the engine commandType, then head x,z or :target,
                -- then queue depth). Bounded history, no per-tick spam.
                local qstate
                if size(q)==0 then qstate='empty'
                elseif queueIsOurMove(q,stage.target) then qstate='ours'
                else
                    local c=q[1]
                    local ct=(type(c)=='table' and c.commandType) or '?'
                    local where=''
                    if type(c)=='table' and type(c.x)=='number' then
                        where=string.format(':%.0f,%.0f',c.x,c.z)
                    elseif type(c)=='table' and c.target then where=':target' end
                    qstate='foreign:'..tostring(ct)..where..':n'..tostring(size(q))
                end
                local qw=stage.queueWatch
                if not qw then
                    stage.queueWatch={last=qstate,
                        foreign=(qstate~='empty' and qstate~='ours'),
                        hist={tostring(tick)..':'..qstate}}
                elseif qw.last~=qstate then
                    qw.last=qstate
                    if qstate~='empty' and qstate~='ours' then qw.foreign=true end
                    if table.getn(qw.hist)<12 then
                        table.insert(qw.hist,tostring(tick)..':'..qstate)
                    end
                    -- An empty queue at the accepted point is the Move simply
                    -- completing (approach_ended tells that story); it is not
                    -- a forensic event and is not logged.
                    local arrived=(qstate=='empty' and TUNING.Grid.At(g,e,pos))
                    if not arrived then
                        assemblyLog(g,'approach_queue_watch','unit='..tostring(u:GetEntityId())
                            ..' attempt='..tostring(stage.attempt or 0)
                            ..' state='..qstate
                            ..' distance='..string.format('%.1f',math.sqrt(distance(pos,stage.target))))
                    end
                end
                local recovery
                if g.paused or not g.retryIdleMoves then stage.recovery=nil
                else recovery=sampleApproachRecovery(stage,tick,pos) end
                if not g.paused and size(q)>0 and tick-stage.progressAt>=TUNING.STAGE_SETTLE
                    and TUNING.Grid.At(g,e,pos) and queueIsOurMove(q,stage.target) then
                    -- Stopped inside the square, its exact cell is taken: this
                    -- is an arrival. Drop our own leftover Move and count it.
                    IssueClearCommands({u}); q=queue(u)
                end
                -- v130 (owner decision 2026-12-23; see docs/evidence/version-130-ring-acceptance.md):
                -- once the squad is fully built, the rally search expands its radius on its
                -- own timer (UpdateRallyScan; it waits while anything is still being built).
                -- A member still under our Move inside the radius the search has reached is
                -- at the rally even if its exact cell is taken or unreachable: drop our own
                -- leftover Move, the empty-queue acceptance below counts it.
                local scan=g.rallyScan
                local atRally=scan and type(scan.radius)=='number' and scan.radius==scan.radius
                    and (scan.status=='searching' or scan.status=='capped' or scan.status=='found')
                    and distance(pos,effectiveRally(g))<=scan.radius*scan.radius
                if not g.paused and size(q)>0 and atRally and queueIsOurMove(q,stage.target) then
                    IssueClearCommands({u}); q=queue(u); stage.ring=true
                    -- The rally area, not the unreachable cell, justified this arrival.
                    stage.ringPoint=self:Copy(effectiveRally(g)); stage.ringRadius=scan.radius
                end
                -- v130 (owner decision): the search has stopped at its cap and the member is
                -- still outside it. It is not at the rally: release it, the deficit is ordered
                -- again (candidate_timeout settles like v129). A repeated release of the same
                -- blueprint in this squad stops the rebuilding through stuckExclusions.
                if keep and not g.paused and scan and scan.status=='capped' and size(q)>0
                    and queueIsOurMove(q,stage.target)
                    and distance(pos,effectiveRally(g))>scan.radius*scan.radius then
                    keep=false; g.released=g.released+1
                    g.ringReleases=g.ringReleases or {}
                    local releases=(g.ringReleases[e.blueprint] or 0)+1
                    g.ringReleases[e.blueprint]=releases
                    local stopped=false
                    if releases>=2 then
                        g.stuckExclusions=g.stuckExclusions or {}
                        local old=g.stuckExclusions[e.blueprint] or 0
                        g.stuckExclusions[e.blueprint]=math.min(g.required[e.blueprint] or 0,old+1)
                        stopped=true
                    end
                    if g.production and g.production.enabled and not g.production.blocked then g.production.blocked='candidate_timeout' end
                    assemblyLog(g,'ring_unfound_release','unit='..tostring(u:GetEntityId())
                        ..string.format(' distance=%.1f radius=%s',math.sqrt(distance(pos,effectiveRally(g))),tostring(scan.radius))
                        ..' releases='..tostring(releases)..' rebuild_stopped='..tostring(stopped))
                    self:Trace(g,'stage_timeout_released',u)
                end
                -- v128: seen at its place under our order. An aircraft may leave
                -- it to land before a paused group gets to count the arrival.
                if qstate=='empty' and TUNING.Grid.At(g,e,pos) then stage.reached=true end
                if not g.paused and size(q)==0 then
                    -- Arrival: anywhere inside the square with one cell of
                    -- slack, or at the unit's own cell. v124: an aircraft may
                    -- also stop at the shore of a water cell, still bounded by
                    -- the displacement guard from the centre.
                    local reach=stage.radius+3
                    local accepted=TUNING.Grid.At(g,e,pos)
                    local cellAccepted=accepted
                    local viaShore=false
                    local viaRing=stage.ring==true
                    if not accepted and viaRing then accepted=true end
                    if not accepted and stage.reached and TUNING.Grid.InLanding(e,pos,stage.target) then accepted=true end
                    if not accepted and stage.shore then
                        local sr=math.max(reach,stage.delta or 0)
                        if distance(pos,stage.shore)<=sr*sr then
                            local guard=math.max(20,(stage.radius or 5)+10)
                            if distance(pos,stage.center or stage.target)<=guard*guard then
                                accepted=true; viaShore=true
                            end
                        end
                    end
                    if accepted then
                        local elapsed=tick-stage.started
                        local remaining=math.sqrt(distance(pos,stage.target))
                        local attempt=stage.attempt
                        e.phase='held'; e.staged=true; e.arrivalRadius=stage.radius
                        if viaRing and not cellAccepted then
                            e.ringArrival={point=stage.ringPoint,radius=stage.ringRadius}
                        else
                            e.ringArrival=nil
                        end
                        e.lastTarget=stage.target; e.stage=nil
                        assemblyLog(g,'approach_ended','attempt='..tostring(attempt)..' unit='..tostring(u:GetEntityId())..' elapsed='..tostring(elapsed)..' distance='..tostring(remaining)
                            ..' shore='..tostring(viaShore)..' ring='..tostring(viaRing)
                            ..' exit_to_observed='..(e.exitObservedTick and tostring(math.max(0,tick-e.exitObservedTick)) or 'unknown'))
                        self:Trace(g,'stage_arrived',u)
                    elseif not g.retryIdleMoves then
                        -- v125: an empty queue mid-approach is not proof of a
                        -- manual Stop: the engine drops queues transiently
                        -- (game_28302961 released unit 345 instantly -- no
                        -- retry opt-in -- and that one release blocked the
                        -- whole squad's production). Hold through a bounded
                        -- grace; a real Stop still releases, one grace period
                        -- later. A refilled queue cancels the grace below.
                        if not stage.emptySince then
                            stage.emptySince=tick
                            assemblyLog(g,'approach_empty_grace','unit='..tostring(u:GetEntityId()))
                            self:Trace(g,'stage_empty_grace',u)
                        elseif tick-stage.emptySince>=TUNING.STAGE_EMPTY_GRACE then
                            keep=false; g.released=g.released+1
                            if g.production and g.production.enabled and not g.production.blocked then g.production.blocked='candidate_released' end
                            local qw=stage.queueWatch
                            assemblyLog(g,'approach_ambiguous_stop','unit='..tostring(u:GetEntityId())..' grace=expired'
                                ..(qw and (' last_state='..tostring(qw.last)
                                    ..' foreign_seen='..(qw.foreign and '1' or '0')) or ''))
                            if qw and table.getn(qw.hist)>0 then
                                assemblyLog(g,'approach_queue_history','unit='..tostring(u:GetEntityId())
                                    ..' attempt='..tostring(stage.attempt or 0)
                                    ..' '..table.concat(qw.hist,' '))
                            end
                            self:Trace(g,'stage_stopped_released',u)
                        end
                    elseif unitIdle(u) then
                        stage.emptySince=nil
                        if recovery.awaitingReturn and tick>recovery.retryTick then
                            if tick-recovery.retryTick<=TUNING.RECOVERY_RETRY_INTERVAL then
                                recovery.quickReturns=recovery.quickReturns+1
                            else recovery.quickReturns=0 end
                            recovery.awaitingReturn=false
                        end
                        recovery.movingSince=nil
                        if recovery.quickReturns>=TUNING.RECOVERY_QUICK_RETURNS
                            and tick-recovery.lastMotion>=TUNING.RECOVERY_STATIONARY_TICKS then
                            -- This is an opt-in heuristic, not proof of a path
                            -- failure. Retire before a possible partial dispatch.
                            quarantineDepartures({u})
                            g.stuckExclusions=g.stuckExclusions or {}
                            local old=g.stuckExclusions[e.blueprint] or 0
                            g.stuckExclusions[e.blueprint]=math.min(g.required[e.blueprint] or 0,old+1)
                            keep=false; g.released=g.released+1
                            assemblyLog(g,'approach_stuck_excluded','unit='..tostring(u:GetEntityId())
                                ..' idle_returns='..tostring(recovery.quickReturns)..' stationary_ticks='..tostring(tick-recovery.lastMotion))
                        elseif not recovery.retryTick or tick-recovery.retryTick>=TUNING.RECOVERY_RETRY_INTERVAL then
                            -- Re-screen and re-probe: opt-in is not permission to
                            -- overwrite a new queue or bypass collision checks.
                            local pathOk=self:CellReachable(g,u,stage.target)
                            -- v124: the "rally has not moved since planning" guard
                            -- must compare the PLANNED centre (e.stage.center), not
                            -- the ring-slot target: a slot sits spread>=6 from the
                            -- rally, so distance(stage.target,effectiveRally(g))<1
                            -- was never true for any slot approach and the whole
                            -- v90 recovery chain was silently dead (game_28302584:
                            -- approach_retry=0 in the whole log).
                            if pathOk and g.enabled and not g.fault and not g.paused and g.retryIdleMoves==true
                                and rawequal(e.stage,stage) and g.rally and distance(stage.center or stage.target,effectiveRally(g))<1
                                and own(u,g.army) and unitIdle(u) then
                                recovery.retryTick=tick; recovery.awaitingReturn=true
                                local issued,err=TUNING.ChainDiagnostics.Pcall(IssueMove,{u},stage.target)
                                if not issued then error(err) end
                                stage.baseline=captureBaseline(u)
                                -- restart the stall clock for the fresh move
                                stage.progressAt=tick; stage.progressPos=position(u)
                                assemblyLog(g,'approach_retry','unit='..tostring(u:GetEntityId()))
                            end
                        end
                    end
                    -- v124: an empty-queue straggler is bounded as well. This
                    -- covers a non-idle ('Busy') unit with an empty queue and an
                    -- idle unit whose retry is blocked (rally moved): both used
                    -- to wait silently forever (game_28302584 mechanism). Same
                    -- bounded outcome as the stalled-move path below.
                    if keep and e.stage
                        and (tick-stage.progressAt>TUNING.STAGE_TIMEOUT
                            or tick-stage.started>TUNING.STAGE_HARD_TIMEOUT) then
                        e.stageRetries=(e.stageRetries or 0)+1
                        assemblyLog(g,'approach_timeout','unit='..tostring(u:GetEntityId())
                            ..' retry='..tostring(e.stageRetries)..' limit='..tostring(TUNING.STAGE_RETRY_LIMIT)
                            ..' stalled='..tostring(tick-stage.progressAt)..' queue=empty')
                        if e.stageRetries>TUNING.STAGE_RETRY_LIMIT then
                            keep=false; g.released=g.released+1
                            if g.production and g.production.enabled and not g.production.blocked then g.production.blocked='candidate_timeout' end
                            assemblyLog(g,'approach_abandoned','unit='..tostring(u:GetEntityId())
                                ..' retries='..tostring(e.stageRetries)..' queue_ours=true')
                            self:Trace(g,'stage_timeout_released',u)
                        else
                            e.stage=nil; e.staged=false; e.phase='held'
                            e.heldTick=tick; e.commanded=true
                            self:Trace(g,'stage_retry_queued',u)
                        end
                    end
                elseif not g.paused and size(q)>0 then
                    stage.emptySince=nil
                    if distance(pos,stage.progressPos)>4 then
                        stage.progressAt=tick; stage.progressPos=pos
                    end
                    if tick-stage.progressAt>TUNING.STAGE_TIMEOUT or tick-stage.started>TUNING.STAGE_HARD_TIMEOUT then
                        -- The unit is still ours and still wanted. Releasing it
                        -- silently removed it from the squad, so a crowded
                        -- rally made the whole squad incomplete (28281130).
                        -- Retry the same cell; release only after a
                        -- bounded number of failed attempts, with an explicit
                        -- event instead of a silent drop.
                        e.stageRetries=(e.stageRetries or 0)+1
                        assemblyLog(g,'approach_timeout','unit='..tostring(u:GetEntityId())
                            ..' retry='..tostring(e.stageRetries)..' limit='..tostring(TUNING.STAGE_RETRY_LIMIT)
                            ..' stalled='..tostring(tick-stage.progressAt))
                        local ourMove=queueIsOurMove(q,stage.target)
                        if e.stageRetries>TUNING.STAGE_RETRY_LIMIT or not ourMove then
                            keep=false; g.released=g.released+1
                            if g.production and g.production.enabled and not g.production.blocked then g.production.blocked='candidate_timeout' end
                            assemblyLog(g,'approach_abandoned','unit='..tostring(u:GetEntityId())
                                ..' retries='..tostring(e.stageRetries)..' queue_ours='..tostring(ourMove))
                            self:Trace(g,'stage_timeout_released',u)
                        else
                            -- Only our own leftover approach Move is cleared;
                            -- a foreign queue is never touched above.
                            if size(q)>0 then IssueClearCommands({u}) end
                            e.stage=nil; e.staged=false; e.phase='held'
                            e.heldTick=tick; e.commanded=true
                            self:Trace(g,'stage_retry_queued',u)
                        end
                    end
                end
            end
            if keep and e.staged and not e.stage and g.rally then
                -- Arrival is not permanent. Do not reissue an ambiguous order:
                -- release severely displaced members, leaving their queue alone.
                -- The margin permits ordinary local drift; it is not an engine
                -- contract and needs separate air testing.
                -- v128: an idle aircraft over water or a building lands beside
                -- its cell by itself. That is not a displacement.
                local limit=math.max(20,(e.arrivalRadius or 5)+10)
                local pos,point=position(u),e.arrivalPoint or factoryRally(g,e.producer)
                local guardPoint,guardLimit=point,limit
                if e.ringArrival then
                    -- Do not undo a valid ring arrival by measuring it from its cell.
                    guardPoint=e.ringArrival.point
                    guardLimit=math.max(limit,e.ringArrival.radius+10)
                end
                local landed=size(queue(u))==0 and TUNING.Grid.Landed(g,e,pos,point)
                if not landed and distance(pos,guardPoint)>guardLimit*guardLimit then
                    -- Another squad's formation can push an arrived member
                    -- aside; dropping it from tracking made that squad
                    -- incomplete even though the unit was alive (28281130).
                    e.stageRetries=(e.stageRetries or 0)+1
                    local ourMove=queueIsOurMove(queue(u),e.lastTarget)
                    if self:ControlEnabled() and not ourMove and e.stageRetries<=TUNING.STAGE_RETRY_LIMIT then
                        -- v138: the displacement came with somebody else's
                        -- command; Control ON takes the unit back. A unit that
                        -- merely cannot reach its place keeps the v136 release,
                        -- so an unreachable stop cannot loop for ever.
                        self:ControlTakeover(g,e,u,'displaced')
                    elseif e.stageRetries>TUNING.STAGE_RETRY_LIMIT or not ourMove then
                        keep=false; g.released=g.released+1
                        if g.production and g.production.enabled and not g.production.blocked then g.production.blocked='candidate_released' end
                        -- A displaced unit has no order of its own to come back
                        -- from; it is replaced, not remembered.
                        assemblyLog(g,'displaced_release','unit='..tostring(u:GetEntityId())
                            ..' retries='..tostring(e.stageRetries)
                            ..' queue_ours='..tostring(ourMove))
                    else
                        e.landed=nil
                        e.staged=false; e.phase='held'; e.heldTick=GetGameTick(); e.commanded=true
                        assemblyLog(g,'displaced_retry','unit='..tostring(u:GetEntityId())
                            ..' retry='..tostring(e.stageRetries))
                    end
                end
            end
            if keep and e.departed and not e.stage and (e.commanded or takeoverAllowed[e]) then
                -- Take over once: clear the inherited queue (rally approach +
                -- patrol tail) so the unit does not start patrolling alone.
                -- The staging pass then sends it to its own grid cell.
                if not e.commanded then
                    if self:InfluenceRed() then
                        -- Red never clears a player's queue.  Only an actually
                        -- empty queue can be taken over; a nonempty one remains
                        -- foreign and is handled by the release/fail-closed path.
                        if size(q)==0 then
                            e.commanded=true; e.heldTick=GetGameTick()
                            self:Trace(g,'squad_taken_over_empty',u)
                        end
                    else
                        IssueClearCommands({u})
                        e.commanded = true
                        e.heldTick = GetGameTick()
                        q = queue(u)
                        self:Trace(g,'squad_taken_over',u)
                    end
                end
                e.phase = 'held'
            end

        end
        if keep then table.insert(kept, e) end
    end
    if playerReleased.count>0 then
        assemblyLog(g,'player_order_release','units='..tostring(playerReleased.count)
            ..' held='..tostring(playerReleased.wave)..' forwarded='..tostring(playerReleased.forward)
            ..' idle='..tostring(playerReleased.empty)..' first='..tostring(playerReleased.first)
            ..' control='..tostring(self:ControlEnabled()))
    end
    if clickWait.count>0 then
        -- Once per change, not per pass: the same units waiting for the same
        -- click are one line.
        local key=tostring(clickWait.count)..'/'..tostring(clickWait.clicks)
        if g.clickWaitKey~=key then
            g.clickWaitKey=key
            assemblyLog(g,'control_wait','units='..tostring(clickWait.count)..' clicks='..tostring(clickWait.clicks)
                ..' grace='..tostring(PLAYER_ORDER_GRACE))
        end
    else g.clickWaitKey=nil end
    -- v164: the summary line names the units it drops as well as counting them. Each
    -- of them already wrote its own reason (approach_ambiguous_stop /
    -- approach_stuck_excluded / approach_abandoned / displaced_release); the
    -- aggregate used to leave the player matching counts by hand.
    local dropDetail=nil
    if size(kept)<size(g.units) then
        local keptSet,names={},{}
        for _,entry in ipairs(kept) do keptSet[entry]=true end
        for _,entry in ipairs(g.units) do
            if not keptSet[entry] and size(names)<8 then
                -- diagnosticId checks liveness before touching the handle and
                -- latches a failed read, so one destroyed unit cannot produce a
                -- dump on every assembly pass.
                table.insert(names,diagnosticId(entry.object))
            end
        end
        if size(names)>0 then dropDetail='units='..table.concat(names,',') end
    end
    setUnits(g,kept,'keep_pass',dropDetail)
    if size(kept)==0 then g.stuckExclusions=nil; g.ringReleases=nil end
    -- v138: Control OFF brings released units back once they are idle at the
    -- rally, so the squad's accounting recovers instead of freezing.
    self:ReadoptReleased(g)
    self:UpdateRallyScan(g)
    self:LogRallySearch(g)
    local route=self:Route(g)
    if g.paused or not g.rally or size(route)==0 or size(g.template)==0 then
        -- v102: gathering to the rally does not need the patrol route. Without
        -- this, a missing route returned before stageNeeded was set, so held
        -- units stayed at their factory exit until a route reappeared
        -- (game_28281947: five units waited ~3100 ticks). Dispatch of the
        -- completed squad still waits for the route.
        if not g.paused and g.rally and size(g.template)>0 then g.stageNeeded=true end
        local tick=GetGameTick()
        if size(g.units)>0 and (not g.lastAssemblyWait or tick-g.lastAssemblyWait>=100) then
            g.lastAssemblyWait=tick
            local reason=g.paused and 'paused' or not g.rally and 'no_rally' or size(route)==0 and 'no_route' or 'no_template'
            assemblyLog(g,'waiting','reason='..reason..' tracked='..tostring(size(g.units)))
        end
        return
    end
    -- v177: a squad held for the wave whose leader is gone leaves by its own route.
    if self:WaveHoldCheck(g,route,GetGameTick()) then return end
    local counts, chosen, selected = {}, {}, {}
    local eligible={}
    for index,e in ipairs(g.units) do
        -- v177: a unit held for the wave is not part of the squad forming now.
        if e.phase=='held' and e.staged and g.required[e.blueprint] and not e.wave then
            local entries=eligible[e.blueprint] or {}; eligible[e.blueprint]=entries
            table.insert(entries,{entry=e,index=index})
        end
    end
    for bp,entries in pairs(eligible) do
        local need=g.required[bp]
        if size(entries)>need then
            -- The occupancy query is rectangular. Prefer eligible members
            -- closest to that rectangle's centre so an excess unit already
            -- there is selected rather than needlessly blocking departure.
            -- No movement, queue changes or outsider selection is involved.
            for _,candidate in ipairs(entries) do
                local pos=position(candidate.entry.object)
                candidate.offset=math.max(math.abs(pos[1]-effectiveRally(g)[1]),math.abs(pos[3]-effectiveRally(g)[3]))
            end
            table.sort(entries,function(a,b)
                if a.offset~=b.offset then return a.offset<b.offset end
                return a.index<b.index
            end)
        end
        for i=1,math.min(need,size(entries)) do selected[entries[i].entry.object]=true end
    end
    for _,e in ipairs(g.units) do
        if selected[e.object] then
            if not e.reportedReady then self:Trace(g,'ready_held',e.object); e.reportedReady=true end
            counts[e.blueprint]=(counts[e.blueprint] or 0)+1
            table.insert(chosen,e.object)
        end
    end
    if not g.lastReadiness or GetGameTick()-g.lastReadiness>=100 then
        g.lastReadiness=GetGameTick()
        local parts={}
        for _,t in ipairs(g.template) do table.insert(parts,t.blueprint .. ':' .. tostring(counts[t.blueprint] or 0) .. '/' .. tostring(t.count)) end
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' ready=' .. table.concat(parts,',')
            .. ' radius=' .. tostring(self:Radius(g)))
    end
    local partial=false
    for bp,n in pairs(g.required) do if (counts[bp] or 0)<n then partial=true end end
    local partialAllowed=partial and g.retryIdleMoves==true and size(chosen)>0
        and partialProductionQuiet(g)
    for bp,n in pairs(g.required) do
        if (counts[bp] or 0)+(g.stuckExclusions and g.stuckExclusions[bp] or 0)<n then partialAllowed=false end
    end
    for bp, n in pairs(g.required) do
        if (counts[bp] or 0) < n and not partialAllowed then
            g.stageNeeded=true
            local tick=GetGameTick()
            if not g.lastAssemblyWait or tick-g.lastAssemblyWait>=100 then
                g.lastAssemblyWait=tick
                assemblyLog(g,'waiting','ready='..tostring(size(chosen))..' tracked='..tostring(size(g.units)))
            end
            return
        end
    end
    -- v127: no area screen here. The squad already stands at the rally, and its
    -- size estimate used to hold complete naval squads back for good.
    local tick=GetGameTick()
    -- v147: the trajectory's route is one list for the whole squad, but going
    -- through its points is per unit (owner's three states): air goes anywhere,
    -- amphibious/hover go land and water, a naval unit only water, everything else
    -- land only. The model answers per unit; whoever cannot walk every point stays
    -- at the rally instead of being dragged into water it cannot enter.
    if g.routeFromTrajectory==true and g.trajectoryRoute and type(TRAJECTORY.Select)=='function' then
        -- v194: the terrain relative to the water surface (trajectoryTerrain);
        -- with GetTerrainHeight alone no point was ever wet.
        local env=trajectoryEnv()
        local entries={}
        for _,u in ipairs(chosen) do
            local ok,bp=D.Pcall(function() return u:GetBlueprint() end)
            table.insert(entries,{unit=u,blueprint=ok and bp or nil})
        end
        local fit,excluded=TRAJECTORY.Select(g.trajectoryRoute,entries,env)
        if type(fit)~='table' then fit=nil end
        if not fit then
            assemblyLog(g,'trajectory_route_unscreened','note=model_without_select')
        elseif size(fit)==0 then
            -- v148: the squad is not forgotten, it waits -- every tick it asks
            -- again and goes the moment the trajectory becomes walkable (a point
            -- moved, a filter switched, another trajectory chosen). What it waits
            -- for must be visible, so the reason travels in the snapshot and the
            -- panel puts it on the point row: a log line alone would leave the
            -- player with a silent squad and no idea why.
            local first=excluded and excluded[1]
            local reason=first and tostring(first.reason) or 'unknown'
            -- v159: Lua 5.0 has no string.match; find returns the captures.
            local _,_,point=string.find(reason,':(%d+)$')
            point=tostring(point or '?')
            g.trajectoryUnfit={reason=reason,point=point,revision=g.trajectoryRoute.revision,
                trajectoryId=g.trajectoryRoute.id,at=GetGameTick()}
            if not g.lastUnfitLog or GetGameTick()-g.lastUnfitLog>=300 then
                g.lastUnfitLog=GetGameTick()
                -- v194: the heights behind the verdict travel with it.
                local at=g.trajectoryRoute.points[tonumber(point) or 0]
                assemblyLog(g,'trajectory_route_unfit','units='..tostring(size(chosen))
                    ..' point='..point..' reason='..reason
                    ..' '..ClassTags(first and first.unit or nil)
                    ..trajectoryPointHeights(at)
                    ..' note=no_unit_can_walk_every_point waiting_for_a_walkable_trajectory')
            end
            return
        end
        if fit and size(excluded or {})>0 then
            local first=excluded[1]
            assemblyLog(g,'trajectory_route_split','kept='..tostring(size(fit))
                ..' excluded='..tostring(size(excluded))
                ..' reason='..tostring(first and first.reason or 'unknown')
                ..' '..ClassTags(first and first.unit or nil))
            local leaving={}
            for _,u in ipairs(excluded) do leaving[u.unit]=true end
            local stayed={}
            for _,u in ipairs(fit) do stayed[u]=true end
            for _,entry in ipairs(g.units) do
                if leaving[entry.object] then
                    -- v149: a real reserve. These units are not dispatched, not
                    -- recalled and not blocked: the player may command them, and
                    -- they come back into the route the moment it fits them.
                    entry.stayedAtRally=true
                    entry.reserve=true
                end
            end
            chosen={}
            for _,u in ipairs(fit) do table.insert(chosen,u) end
        end
    end
    assemblyLog(g,'composition_ready','units='..tostring(size(chosen))..' partial='..tostring(partialAllowed))
    -- No re-check needed: the keep loop above already released any unit whose
    -- queue was not ours. Skipping the check avoids reading the queue twice.

    -- v177 (owner's design, 2026-12-29): under a wave the full squad is not sent
    -- by its own route -- it is held at the rally for the experimental, and the
    -- group goes on to its next squad.  A partial dispatch (retry option, quiet
    -- production) is never held: it is not the full squad the wave takes.
    if not partialAllowed and self:WaveHold(g,chosen,selected) then return end

    -- A ready squad already assembled at rally. Send the player's route
    -- directly: do not invent an additional destination or wait for an empty
    -- circle. Retire before issuing so a partial error is never repeated.
    self:DispatchSquad(g,chosen,selected,route,tick,true)
end
-- v183 (owner decision): one production pass orders the WHOLE deficit of the
-- squad -- every type of the template that is short, one IssueBuildFactory
-- call per type, in the order of the template. Up to v182 a pass ordered the
-- first short type only and returned; the next type was ordered when that
-- handle had been observed complete, i.e. when every unit of the first type
-- was already built. The factory queue therefore shows the squad as a whole
-- now, and `p.waiting` carries the handles of one pass as `{list={...}}`
-- (a bare handle written by older code or a test is read as a list of one;
-- the wrapper keeps a handle that is itself a table from being mistaken for
-- the list). The wait ends when every handle is observed complete; one
-- unreadable observation keeps the whole wait, exactly as the single handle
-- did. In every game log so far IssueBuildFactory answered nil (1071 calls,
-- `production_result type=nil`), so the handleless path is the one the game
-- takes; the list is for an engine that does hand out handles.
local function pendingHandles(p)
    local w=p.waiting
    if w==nil then return nil end
    if type(w)=='table' and type(w.list)=='table' then return w.list end
    return {w}
end
-- observed=false: at least one handle could not be read this pass (retry later);
-- observed=true,done=false: a handle is still being carried out;
-- observed=true,done=true: every handle of the pass is complete (or none is kept).
local function observeHandles(p)
    local list=pendingHandles(p)
    if not list then return true,true end
    local n=table.getn(list)
    for i=1,n do
        local ok,done=TUNING.ChainDiagnostics.Pcall(IsCommandDone,list[i])
        if not ok or type(done)~='boolean' then return false,nil end
        if not done then return true,false end
    end
    return true,true
end
local function handleCount(p)
    local list=pendingHandles(p)
    return list and table.getn(list) or 0
end
-- The engine handle is not proof of order provenance. If the query is
-- unavailable or fails, preserve the lock rather than infer completion.
local function unresolvedProductionLock(lock)
    if not lock then return false end
    if lock.blocked~=nil then return true end
    for _,n in pairs(lock.issued or {}) do if n>0 then return true end end
    local activeUnresolved=false
    for unit in pairs(lock.active or {}) do
        -- Confirmed destruction or transfer of this exact object can open a
        -- deficit. Errors and unknown ownership remain unresolved; never use
        -- garbage collection or an empty queue as evidence of completion.
        local ok,dead=TUNING.ChainDiagnostics.Pcall(function() return unit.Dead end)
        local lost=ok and dead==true
        -- Only ledgers with a recorded original army may treat a confirmed
        -- transfer as loss. Old/incomplete records stay conservative.
        if not lost and type(lock.army)=='number' then lost=productionObjectLost(unit,lock.army) end
        if lost then
            lock.active[unit]=nil; if lock.activeProducer then lock.activeProducer[unit]=nil end
        else activeUnresolved=true end
    end
    if activeUnresolved then return true end
    if lock.waiting then
        if not IsCommandDone then return true end
        local ok,done=observeHandles(lock)
        if not ok or done~=true then return true end
    end
    return false
end
-- Any connected producer may carry an unresolved inherited order. Check the
-- complete enrolled set, not just the factory that issues our own requests.
local function upgradeQuarantined(self,g)
    if self.possibleUpgradeLocks[g.root] then return true end
    for _,rec in ipairs(g.factories or {}) do
        if self.possibleUpgradeLocks[rec.object] then return true end
    end
    return false
end
-- A formerly independent factory may be connected as a Guard producer while
-- its previous native request remains unresolved. Its ledger is not the new
-- root's ledger and must never be silently overwritten or discarded.
local function unresolvedGuardLock(self,g)
    for _,rec in ipairs(g.factories or {}) do
        if not rawequal(rec.object,g.root) then
            local lock=self.productionLocks[rec.object]
            if lock and not rawequal(lock,g.production) and unresolvedProductionLock(lock) then return true end
        end
    end
    return false
end
-- Bounded claim primitive used by experimental automatic recruitment.
-- Lifecycle/save-load and native atomicity remain unverified in game.
-- No yielding or Issue* calls occur between reinspection and insert.
local function idleLedgerQuiet(lock,army)
    if not lock then return true end
    if type(lock.army)=='number' and lock.army~=army then return true end
    if lock.blocked or lock.unknownNativeIssue or lock.waiting then return false end
    for _,n in pairs(lock.issued or {}) do
        if type(n)~='number' or n~=n or n~=0 then return false end
    end
    if next(lock.active or {}) then return false end
    return true
end
local function idleAllLedgersQuiet(army)
    for _,rt in ipairs(idleRuntimes) do
        if next(rt.possibleUpgradeLocks or {}) then return false end
        for _,lock in pairs(rt.productionLocks or {}) do
            if not idleLedgerQuiet(lock,army) then return false end
        end
    end
    return true
end
local function idleStillAvailable(g,u,bp,pos)
    local e=g.searchEvidence
    if not e or e.unknown or e.count~=0 then return false end
    for _,item in ipairs(g.template or {}) do
        if (e.completed[item.blueprint] or 0)<item.count then return false end
    end
    for _,rec in ipairs(g.factories or {}) do
        if rec.pending or rec.upgradePending or rec.upgradeWaiting then return false end
    end
    if idleRegistryIncomplete or idleDepartures[u] or not g.enabled or g.fault or g.paused
        or not g.rallyScan or not g.rally or g.rallyScan.x~=effectiveRally(g)[1] or g.rallyScan.z~=effectiveRally(g)[3] then return false end
    local held=0
    for _,other in ipairs(idleGroups) do
        for _,entry in ipairs(other.units or {}) do
            if rawequal(entry.object,u) then return false end
            if rawequal(other,g) and entry.blueprint==bp then held=held+1 end
        end
        if other.production and other.production.active and other.production.active[u] then return false end
        for _,rec in ipairs(other.factories or {}) do if rawequal(rec.pending,u) then return false end end
        if not rawequal(other,g) and other.enabled and other.army==g.army and other.rally then
            local scan=other.rallyScan
            if not scan or type(scan.radius)~='number' or scan.radius~=scan.radius or scan.radius<0
                or scan.radius>RALLY_SCAN_BASE_RADIUS*RALLY_SCAN_MAX_MULTIPLIER
                or scan.x~=effectiveRally(other)[1] or scan.z~=effectiveRally(other)[3] then return false end
            if distance(pos,{scan.x,0,scan.z})<=scan.radius*scan.radius then return false end
        end
    end
    return held<(g.required[bp] or 0)
end
function Methods:ClaimIdleCandidates(g)
    if not idleSessionOkay() then return {status='registry_unavailable',claimed=0} end
    if not g or not g.enabled or g.fault or g.paused or g.completed or not rootOwned(g,g.army)
        or not g.rallyScan or (g.rallyScan.status~='searching' and g.rallyScan.status~='capped') then
        return {status='unavailable',claimed=0}
    end
    local p=g.production
    if not p or not p.enabled or not rawequal(self.productionLocks[g.root],p)
        or p.army~=g.army or not idleLedgerQuiet(p,g.army) or not idleAllLedgersQuiet(g.army)
        or upgradeQuarantined(self,g) or unresolvedGuardLock(self,g) then
        return {status='ledger_unresolved',claimed=0}
    end
    local e=g.searchEvidence
    if not e or e.unknown or e.count~=0 then return {status='production_unconfirmed',claimed=0} end
    for _,item in ipairs(g.template or {}) do
        if (e.completed[item.blueprint] or 0)<item.count then return {status='production_unconfirmed',claimed=0} end
    end
    for _,rec in ipairs(g.factories or {}) do
        if rec.pending or rec.upgradePending or rec.upgradeWaiting then return {status='ledger_unresolved',claimed=0} end
    end
    local tick=GetGameTick()
    if type(tick)~='number' or tick~=tick then return {status='unknown_tick',claimed=0} end
    if idleLastClaimTick and tick<idleLastClaimTick then
        idleRegistryIncomplete=true; return {status='registry_unavailable',claimed=0}
    end
    if idleLastClaimTick==tick then return {status='query_budget',claimed=0} end
    idleLastClaimTick=tick
    local first,firstList=self:InspectIdleCandidates(g)
    if first.status~='observed' then return {status=first.status,claimed=0} end
    if first.possible==0 then return {status='no_candidates',claimed=0} end
    local second,secondList=self:InspectIdleCandidates(g)
    if second.status~='observed' then return {status=second.status,claimed=0} end
    local originally={}
    for _,v in ipairs(firstList) do originally[v.object]=v.blueprint end
    local claimed=0
    for _,v in ipairs(secondList) do
        if claimed>=TUNING.STAGE_MAX_BATCH or size(g.units)>=512 then break end
        if originally[v.object]==v.blueprint and not idleDepartures[v.object] then
            local u=v.object
            local ok,valid,pos=TUNING.ChainDiagnostics.Pcall(function()
                if not own(u,g.army) or not mobile(u) or u:GetFractionComplete()~=1 then return false end
                local attached=u:IsUnitState('Attached')
                if attached~=nil and attached~=false then return false end
                if not unitIdle(u) or u:GetBlueprint().BlueprintId~=v.blueprint then return false end
                local point=u:GetPosition()
                if next(queue(u))~=nil then return false end
                return true,point
            end)
            if not idleSessionOkay() or not ok or not valid or type(pos)~='table' or type(pos[1])~='number' or type(pos[3])~='number'
                or pos[1]~=pos[1] or pos[3]~=pos[3]
                or not idleStillAvailable(g,u,v.blueprint,pos)
                or distance(pos,effectiveRally(g))>g.rallyScan.radius*g.rallyScan.radius
                or not p.enabled or not rawequal(g.production,p) or not rawequal(self.productionLocks[g.root],p)
                or not idleAllLedgersQuiet(g.army) then
                return {status='recheck_failed',claimed=claimed}
            end
            -- Retire eligibility before inserting: if a later path errors,
            -- this unit can never be silently re-claimed as an ambiguous idle.
            quarantineDepartures({u})
            if idleRegistryIncomplete then return {status='registry_unavailable',claimed=claimed} end
            table.insert(g.units,{object=u,blueprint=v.blueprint,producer=g.root,
                phase='held',departed=true,commanded=true,staged=false,
                heldTick=GetGameTick(),tick=GetGameTick(),baseline={},idleClaim=true})
            self.seen[u]=true
            claimed=claimed+1
            -- Claim remains atomic (no native call in this loop).  The next
            -- ordinary staging turn sends the unit to its grid cell.
            g.stageNeeded=true
        end
    end
    return {status=claimed>0 and 'claimed' or 'recheck_failed',claimed=claimed}
end
-- Fair, bounded pending queue for the experimental automatic idle search.
-- A group is enqueued only when it reaches its production turn. A stale head
-- eventually expires if its runtime stopped being serviced; expiration never
-- authorizes production for that head. No timer resolves a native ledger.
local idleSearchQueue={}
-- At 256 production groups and the service's ten-tick interval, the
-- round-robin can take 2560 ticks to revisit a group. Expiring it at 600
-- would systematically starve groups whose turn legitimately takes longer.
-- Two full maximum rotations leave room for normal scheduling variability;
-- a stopped runtime is eventually removed without authorizing its build.
local IDLE_SEARCH_QUEUE_LIMIT,IDLE_SEARCH_STALE_TICKS=1024,5120
-- How long a squad may be held by an idle-unit search that cannot conclude.
-- The search needs a quiet army-wide production ledger; with several groups
-- building there is always one lock with work in it, so the gate can stay shut
-- for minutes. game_238023_28325773: group 2 (army 8) sat at 10/20 for 7830
-- ticks (13 min) in `idle_search_ledger_unresolved` and ordered nothing; group 6
-- lost 2583 and 846 ticks the same way. A real deficit must not wait forever.
local IDLE_SEARCH_HOLD_TICKS=300
local function automaticIdleSearch(rt,g)
    local tick=GetGameTick()
    if type(tick)~='number' or tick~=tick then return 'unknown_tick' end
    for i=size(idleSearchQueue),1,-1 do
        local entry=idleSearchQueue[i]
        if not entry.group.enabled or entry.group.fault or entry.group.paused
            or not entry.group.production or not entry.group.production.enabled
            or tick<entry.seen or tick-entry.seen>IDLE_SEARCH_STALE_TICKS then
            table.remove(idleSearchQueue,i)
        end
    end
    local found=false
    for _,entry in ipairs(idleSearchQueue) do
        if rawequal(entry.group,g) then entry.seen=tick; found=true; break end
    end
    if not found then
        if size(idleSearchQueue)>=IDLE_SEARCH_QUEUE_LIMIT then return 'queue_full' end
        table.insert(idleSearchQueue,{group=g,seen=tick})
    end
    if not rawequal(idleSearchQueue[1].group,g) then return 'waiting_turn' end
    local result=rt:ClaimIdleCandidates(g)
    -- A budget denied by another caller is not a search and must not lose the
    -- group's place. All completed attempts rotate to the back on next turn.
    if result.status~='query_budget' then table.remove(idleSearchQueue,1) end
    return result.status
end
-- Production has one global work slot per service tick, regardless of groups.
-- Ledger reservations survive uncertain calls: no timer-based re-issuance.
function Methods:StartProduction(g,nativeRepeat,resolveLock)
    local old=g.production
    local lock=self.productionLocks[g.root]
    -- A root-level confirmation cannot resolve a different Guard ledger.
    if unresolvedGuardLock(self,g) then return Msg('production_guard_unresolved') end
    -- A successor observed during a disabled root upgrade can inherit an
    -- unknown order. It is quarantined independently of any lock it already
    -- has; never overwrite another factory's existing ledger.
    if (unresolvedProductionLock(lock) or upgradeQuarantined(self,g)) and not resolveLock then
        return Msg('production_unresolved')
    end
    -- An explicit resolution takes effect only after every preflight succeeds.
    if old and old.enabled then return Msg('production_busy') end
    if g.root.PSGNativeRepeat~=nil then nativeRepeat=g.root.PSGNativeRepeat end
    if nativeRepeat~=false then return Msg('production_repeat') end
    if g.fault or g.completed or size(g.template)==0 then return Msg('production_not_ready') end
    if callable(g.root.GetGuards) and g.discoveryStatus~='ready' then return Msg('production_guard_waiting') end
    -- Green enrols only an empty queue.  Red deliberately permits a readable
    -- nonempty queue, but still refuses pending/unknown factory lifecycles;
    -- its ProductionTick credits visible build orders and appends only deficit.
    for _,rec in ipairs(g.factories) do
        if rec.joining then -- not under the main factory yet, takes none of its orders
        elseif not self:GuardValid(rec) or rec.pending then return Msg('production_queue_busy')
        elseif self:InfluenceRed() then
            local snapshot,reason,detail=self:InfluenceQueueSnapshot(rec.object)
            if not snapshot then
                self:InfluenceQueueDiagnostic(g,rec.object,reason,detail)
                return Msg('production_queue_unknown')
            end
        else
            if not callable(rec.object.GetNumBuildOrders) then return Msg('production_queue_unknown') end
            local n=rec.object:GetNumBuildOrders(categories.ALLUNITS)
            if type(n)~='number' or n~=n or n<0 or n>64 then return Msg('production_queue_unknown') end
            if n>0 then return Msg('production_queue_busy') end
            local q=queue(rec.object)
            for _,c in ipairs(q) do
                if rawequal(rec.object,g.root) or c.commandType~=15 then return Msg('production_queue_busy') end
            end
        end
    end
    if resolveLock then
        self.productionLocks[g.root]=nil
        self.possibleUpgradeLocks[g.root]=nil
        for _,rec in ipairs(g.factories or {}) do self.possibleUpgradeLocks[rec.object]=nil end
    end
    -- Live reservations must not disappear according to Lua GC timing: a
    -- callback race can remove every other Lua reference before completion.
    g.production={enabled=true,army=g.army,issued={},issuedAt={},active={},activeProducer={},
        nativeRepeat=nativeRepeat,status='ready',issuedCalls=0,handlelessPending={}}
    g.revision=g.revision+1
    return Msg('production_started')
end
-- A 'blocked' verdict is a LATCH: it stops issuing so an ambiguous native
-- result is never re-ordered blindly. But most causes describe a transient
-- condition (a player order, a rally edit, a guard scan), and once the condition
-- is gone the latch must clear - otherwise one event freezes production for the
-- rest of the match. That is exactly what game_28266541 showed: the group sat at
-- 'missing_blueprint=url0107' and never refilled.
--
-- Causes that must stay latched are the ones where re-issuing could duplicate a
-- native order of unknown fate: they need an explicit user decision.
-- Verdicts that must not clear themselves: re-ordering after these could
-- duplicate a native request whose fate is genuinely unknown. v127: the factory
-- queue can settle 'unknown_result' and 'unattributed_build' (SettleByQueue).
-- 'unknown_result' is NOT here: it is re-evaluated every tick and clears as soon
-- as the ledger drains (see ProductionTick).
-- v181: 'build_cancelled' left this table (owner decision 2026-12-30): a
-- cancelled build is a known fact, not an unknown fate, and is ordered again.
local STICKY = { unattributed_build=true }
function Methods:ClearProductionBlock(g, cause)
    local p = g.production
    if not p or not p.blocked then return false end
    if p.blocked ~= cause then return false end
    if STICKY[cause] then return false end
    -- Green retains v104's ledger-drained recovery.  Red must not turn an
    -- unknown native history into a new deficit merely because other units
    -- are accounted; only the explicit user resolution may replace that ledger.
    if cause=='unknown_result' and self:InfluenceRed() then return false end
    p.blocked = nil; p.status = 'ready'
    p.protectiveLatch=nil; p.latchObservedAt=nil
    -- The nil/zero/error marker belongs to the latched request; once the latch
    -- is gone the next issue must start from a clean slate.
    if cause == 'unknown_result' then p.unknownNativeIssue = nil end
    self:Trace(g, 'production_unblocked', g.root)
    return true
end
-- v115: protective latches ('rally_changed', 'plan_changed', 'guard_changed')
-- fire when a disruption released buffered units, and exist to stop a BLIND
-- refill. They are not timed-clearable: elapsed time alone proves nothing about
-- a native request. game_28294802 showed the other failure mode: the latch was
-- never re-examined, so groups stayed frozen for the rest of the match
-- (status=rally_changed from tick 898 to the end, blocked=guard_changed from
-- tick 3445 to the end) with an empty ledger and nothing left to protect.
-- Raising the latch records the condition. RecheckProtectiveLatch clears it
-- only when that same condition is POSITIVELY re-read on two separate ticks:
--   rally_changed: the root's native rally equals the adopted rally and our
--                  own rally record points at it;
--   guard_changed: every bound factory of the group passes GuardValid again
--                  and no discovery conflict is open;
--   plan_changed : the replacement plan is active (no pendingPlans);
-- and in every case the request ledger is quiet (no issued/active/waiting).
-- A latch that was not raised through MarkProtectiveLatch (for example a test
-- or an older save assigning blocked directly) is never auto-cleared.
-- v115: record the root factory's repeat state as observed by the UI's native
-- read (IsRepeatQueue is a UI-only engine method; the sim cannot call it and
-- the repeat hook is event-driven). The value is stored on a separate field so
-- it can never overwrite a hook transition. Returns true when the state is known.
function Methods:RecordNativeRepeat(g,value)
    if not g or not g.root then return false end
    if type(value)~='boolean' then return false end
    local previous=g.root.PSGRepeatObserved
    g.root.PSGRepeatObserved=value
    if previous~=value then
        assemblyLog(g,'repeat_observed','source=ui value='..tostring(value)
            ..' previous='..tostring(previous))
        self:Touch(g)
    end
    return true
end
local PROTECTIVE_LATCH_SETTLE_TICKS = 100
local PROTECTIVE_LATCH_CAUSES = {rally_changed=true, plan_changed=true, guard_changed=true}
function Methods:MarkProtectiveLatch(g,cause)
    local p=g and g.production
    if not p or not p.enabled then return end
    local tick=GetGameTick()
    -- Re-marking the same cause must not restart the settle window forever.
    if p.blocked==cause and p.protectiveLatch and p.protectiveLatch.cause==cause then return end
    -- Never replace a stronger latch (an ambiguous native result or a sticky
    -- build accounting verdict) with a protective advisory: those must keep
    -- blocking re-orders until their own condition is resolved.
    if p.blocked and p.blocked~=cause and not PROTECTIVE_LATCH_CAUSES[p.blocked] then return end
    p.blocked=cause
    p.protectiveLatch={cause=cause,tick=tick,observations=0,lastTick=nil}
end
function Methods:RecheckProtectiveLatch(g)
    local p=g and g.production
    if not p or not p.enabled or not p.blocked then return end
    local latch=p.protectiveLatch
    if not latch then return end
    if latch.cause~=p.blocked then p.protectiveLatch=nil; return end
    local tick=GetGameTick()
    if tick<latch.tick then latch.tick=tick; latch.observations=0; latch.lastTick=nil; return end
    if tick-latch.tick<PROTECTIVE_LATCH_SETTLE_TICKS then return end
    local ready=false
    if latch.cause=='rally_changed' then
        local ok,native=TUNING.ChainDiagnostics.Pcall(function() return checkedPoint(g.root:GetRallyPoint()) end)
        local adopted=g.nativeRally
        ready=ok and native~=nil and type(adopted)=='table'
            and distance(native,adopted)<=1 and g.rally~=nil and distance(native,g.rally)<=1
    elseif latch.cause=='guard_changed' then
        ready=not g.guardConflict and g.discoveryStatus~='conflict' and g.discoveryStatus~='scanning'
        if ready then
            for _,rec in ipairs(g.factories or {}) do
                local valid=rec.joining or self:GuardValid(rec)
                if not valid or rec.pending or rec.upgradePending or rec.upgradeWaiting then
                    ready=false; break
                end
            end
        end
    elseif latch.cause=='plan_changed' then
        ready=g.pendingPlans==nil
    else
        return
    end
    if ready and not self:InfluenceLedgerQuiet(p) then ready=false end
    if not ready then latch.observations=0; latch.lastTick=nil; return end
    if latch.observations==0 then latch.observations=1; latch.lastTick=tick; return end
    if tick<latch.lastTick or tick-latch.lastTick<10 then return end
    local cause=latch.cause
    p.protectiveLatch=nil
    if self:ClearProductionBlock(g,cause) then
        assemblyLog(g,'production_latch_cleared','cause='..tostring(cause))
    end
end
-- Observe blocked production without clearing a reservation or changing a queue.
-- A queue snapshot is evidence only: nil/empty does not prove native absence.
function Methods:ProductionDiagnostic(g,p)
    local tick=GetGameTick()
    if p.lastDiagnosticTick and tick-p.lastDiagnosticTick<100 then return end
    p.lastDiagnosticTick=tick
    TUNING.ChainDiagnostics.Pcall(function()
        local active=0
        local trackedByBp,activeByBp={},{}
        for _,e in ipairs(g.units or {}) do trackedByBp[e.blueprint]=(trackedByBp[e.blueprint] or 0)+1 end
        for _,bp in pairs(p.active or {}) do active=active+1; activeByBp[bp]=(activeByBp[bp] or 0)+1 end
        local parts={}
        for _,item in ipairs(g.template or {}) do
            table.insert(parts,diagnosticScalar(item.blueprint)..':'..(trackedByBp[item.blueprint] or 0)..'/'..diagnosticScalar(item.count)
                ..':active='..(activeByBp[item.blueprint] or 0)..':issued='..diagnosticScalar(p.issued[item.blueprint] or 0))
        end
        -- v116: on a blocked ledger the handleless reservations are the ones
        -- whose fate can only be settled by an observed start; show them.
        local handleless={}
        for bp,n in pairs(p.handlelessPending or {}) do
            if n>0 then table.insert(handleless,diagnosticScalar(bp)..'='..diagnosticScalar(n)) end
        end
        LOG('[PSG_RECOVERY] tick='..tick..' army='..diagnosticScalar(g.army)
            ..' group='..diagnosticScalar(g.id)..' event=blocked reason='..diagnosticScalar(p.blocked)
            ..' root='..diagnosticId(g.root)..' tracked='..size(g.units)
            ..' active='..active..' issued='..table.concat(parts,',')
            ..' handleless={'..table.concat(handleless,',')..'}'
            ..' waiting='..tostring(p.waiting~=nil)..' handles='..handleCount(p))
        -- Bound per-sample output even for a large Guard network.
        for i,rec in ipairs(g.factories or {}) do
            if i>8 then break end
            local f=rec.object
            local okN,n=TUNING.ChainDiagnostics.Pcall(function() return f:GetNumBuildOrders(categories.ALLUNITS) end)
            local okQ,q=TUNING.ChainDiagnostics.Pcall(function() return f:GetCommandQueue() end)
            LOG('[PSG_RECOVERY] tick='..tick..' army='..diagnosticScalar(g.army)
                ..' group='..diagnosticScalar(g.id)..' event=factory factory='..diagnosticId(f)
                ..' pending='..diagnosticId(rec.pending)..' upgrade='..tostring(rec.upgradePending~=nil or rec.upgradeWaiting==true)
                ..' build_orders='..(okN and diagnosticScalar(n) or '?')
                ..' queue_entries='..(okQ and type(q)=='table' and tostring(size(q)) or '?'))
        end
    end)
end
-- Red recovery is observational, never a native-state override.  In particular
-- it does not unpause a factory, switch off repeat, clear a queue, or erase an
-- unknown result.  Pause/repeat latches clear only after a fresh sim read shows
-- that the player/native system already resolved them.  Queue latches need a
-- quiet ledger and two readable observations ten ticks apart.  Protective
-- rally/plan/guard latches are deliberately NOT timed clearable: their explicit
-- unlock remains necessary because elapsed time proves nothing about them.
function Methods:InfluenceProductionRecovery(g,p)
    local tick=GetGameTick()
    local function hold(cause)
        -- Do not replace a more serious existing latch with a transient one.
        if not p.blocked or p.blocked=='native_repeat' or p.blocked=='pause_unknown'
            or p.blocked=='factory_paused' or p.blocked=='repeat_unknown' then p.blocked=cause end
        -- Blocked is the latch the UI and the next tick read; status only
        -- describes this pass. p.status=cause overwrote it: game_28294802
        -- log line for group 3 printed 'status=repeat_unknown
        -- blocked=guard_changed' and the visible status contradicted the latch
        -- that was actually holding the group.
        p.status=p.blocked or cause
        return true
    end
    hold=TUNING.ChainDiagnostics.Wrap('runtime.InfluenceProductionRecovery.hold',hold)
    local pauseOK,paused=TUNING.ChainDiagnostics.Pcall(function() return g.root:IsPaused() end)
    if not pauseOK or type(paused)~='boolean' then return hold('pause_unknown') end
    if paused then return hold('factory_paused') end
    if p.blocked=='pause_unknown' or p.blocked=='factory_paused' then
        p.blocked=nil; p.status='ready'
        assemblyLog(g,'influence_pause_observed','value=false')
    end
    local repeatState,repeatSource=self:InfluenceRepeatState(g.root)
    p.nativeRepeat=repeatState
    p.repeatSource=repeatSource
    if repeatState~=false then
        return hold(repeatState==true and 'native_repeat' or 'repeat_unknown')
    end
    if p.blocked=='native_repeat' or p.blocked=='repeat_unknown' then
        p.blocked=nil; p.status='ready'
        assemblyLog(g,'influence_repeat_verified','value=false source='..tostring(repeatSource))
    end
    -- v125: candidate_* latches (candidate_released, candidate_foreign_release,
    -- candidate_timeout) are fail-closed at the moment of ambiguity -- but
    -- they used to stick forever: game_28302961 held a 14/15 squad for 10+
    -- minutes with canBuild=true and never re-ordered the missing unit.
    -- Elapsed quiet time is not proof about rally/plan/guard latches (those
    -- stay untouched above), but a released candidate stops being ambiguous:
    -- after the timeout the deficit is ordered again, bounded by the build
    -- time of one replacement per cycle.
    local ccause=p.blocked
    if ccause=='candidate_released' or ccause=='candidate_foreign_release' or ccause=='candidate_timeout' then
        if p.candidateBlockCause~=ccause then
            p.candidateBlockCause=ccause; p.candidateBlockAt=tick
        end
        if tick-p.candidateBlockAt<TUNING.CANDIDATE_BLOCK_TIMEOUT then
            p.status=ccause
            return true
        end
        p.candidateBlockCause=nil; p.candidateBlockAt=nil
        p.blocked=nil; p.status='ready'
        assemblyLog(g,'influence_candidate_settled','cause='..tostring(ccause))
    else
        p.candidateBlockCause=nil; p.candidateBlockAt=nil
    end
    local cause=p.blocked
    if (cause=='queue_conflict' or cause=='queue_unknown' or cause=='queue_budget')
        and self:InfluenceLedgerQuiet(p) then
        -- Readability alone is not enough: require a quiet ledger and a second
        -- bounded observation.  No command is removed or rewritten here.
        if not self:InfluenceQueueSnapshot(g.root) then p.status=cause; return true end
        if not p.influenceQueueAt or tick<p.influenceQueueAt then
            p.influenceQueueAt=tick; p.status='influence_recovering'; return true
        elseif tick-p.influenceQueueAt<10 then
            p.status='influence_recovering'; return true
        else
            p.influenceQueueAt=nil; p.blocked=nil; p.status='ready'
            assemblyLog(g,'influence_queue_rechecked','cause='..tostring(cause))
        end
    end
    return false
end
-- v129: v125 promised that a released candidate stops blocking production
-- after a quiet period, but only the red influence recovery did it; in green
-- the latch lasted until the end of the game (game_28310352, 650 s).
function Methods:CandidateBlockExpired(p)
    local tick=GetGameTick()
    if p.candidateBlockCause~=p.blocked or tick<p.candidateBlockAt then
        p.candidateBlockCause=p.blocked; p.candidateBlockAt=tick
    end
    return tick-p.candidateBlockAt>=TUNING.CANDIDATE_BLOCK_TIMEOUT
end
function Methods:ProductionTick(g)
    local p=g.production
    if not p or not p.enabled then return end
    if not g.root then p.status='awaiting_factory'; return end
    -- A quarantine may be created after this production was enabled (for
    -- example, another observed upgrade names the same successor). Never
    -- continue issuing merely because StartProduction ran before that event.
    if upgradeQuarantined(self,g) then p.status='upgrade_quarantine'; return end
    if unresolvedGuardLock(self,g) then p.status='guard_unresolved'; return end
    if g.pendingFactoryUpgrades and size(g.pendingFactoryUpgrades)>0 then p.status='waiting_upgrade'; return end
    if not rootOwned(g,g.army) then p.status='root_check_wait'; return end
    for _,rec in ipairs(g.factories) do
        if rec.upgradePending and not rec.joining then p.status='waiting_upgrade'; return end
    end
    self:InfluenceReserveRecheck(g)
    if self:InfluenceRed() and self:InfluenceProductionRecovery(g,p) then
        self:ProductionDiagnostic(g,p)
        return
    end
    self:SettleByQueue(g,p)
    if p.blocked~='candidate_released' then p.candidateBlockCause=nil; p.candidateBlockAt=nil end
    if g.root.PSGNativeRepeat~=nil then p.nativeRepeat=g.root.PSGNativeRepeat end
    if not p.blocked and p.nativeRepeat~=false then p.blocked='native_repeat' end
    -- Re-evaluate transient latches every tick instead of freezing until the
    -- player disables and re-enables production (game_28266541).
    if p.blocked=='native_repeat' and p.nativeRepeat==false then
        self:ClearProductionBlock(g,'native_repeat')
    elseif p.blocked=='group_fault' and g.enabled and not g.fault and own(g.root,g.army) then
        self:ClearProductionBlock(g,'group_fault')
    elseif p.blocked=='guard_unknown' and g.discoveryStatus=='ready' then
        -- The helpers were read completely again and none belongs to another group.
        self:ClearProductionBlock(g,'guard_unknown')
    elseif p.blocked=='build_lost' or p.blocked=='build_cancelled' then
        -- v181 (owner decision 2026-12-30): a build that was cancelled -- by the
        -- player's click, by fire, by a helper that left -- is a plain deficit
        -- and is ordered again below. Until v180 the verdict was sticky and the
        -- group stood for the rest of the match (28342505: Salo's group 1 at
        -- 9/10 from tick 19588 to 31162; 28337150: army 9 group 1, 84 samples).
        p.blocked=nil; p.status='ready'   -- handled as a deficit below
    elseif p.blocked=='queue_conflict' or p.blocked=='queue_unknown' or p.blocked=='queue_budget' then
        -- Green retains v104's recheck behavior.  Red cannot bypass its own
        -- quiet-ledger/two-observation recovery merely because this older
        -- generic branch also recognizes the latch name.
        if not self:InfluenceRed() or self:InfluenceLedgerQuiet(p) then
            p.blocked=nil; p.status='ready'
        end
    elseif p.blocked=='candidate_foreign_release' or p.blocked=='candidate_timeout'
        or p.blocked=='candidate_released' and self:CandidateBlockExpired(p) then
        -- A released member is no longer part of this squad, but a native
        -- order still in flight must not be mistaken for a deficit. Resume
        -- only once the current ledger has no issued or active commitments
        -- and any native handle is positively observed complete.
        local outstanding=false
        for _,n in pairs(p.issued) do if n>0 then outstanding=true end end
        for unit in pairs(p.active) do
            if productionObjectLost(unit,g.army) then
                p.active[unit]=nil; if p.activeProducer then p.activeProducer[unit]=nil end; p.lost=(p.lost or 0)+1
            else outstanding=true end
        end
        if p.waiting and IsCommandDone then
            local ok,done=observeHandles(p)
            if ok and done==true then
                p.waiting=nil
                for bp,n in pairs(p.issued) do
                    if n>0 then
                        p.unmatchedAt=p.unmatchedAt or {}
                        if not p.unmatchedAt[bp] then p.unmatchedAt[bp]=GetGameTick() end
                    end
                end
            end
        end
        local issuedPending,expired=false,true
        for bp,n in pairs(p.issued) do
            if n>0 then
                issuedPending=true
                local since=p.unmatchedAt and p.unmatchedAt[bp]
                if not since or GetGameTick()-since<UNMATCHED_GRACE_TICKS then expired=false end
            end
        end
        if issuedPending and expired then
            p.blocked='unknown_result'; p.status='unknown_result'
        elseif not outstanding and not p.waiting then
            local cause=p.blocked
            self:ClearProductionBlock(g,cause)
            if cause=='candidate_released' then
                assemblyLog(g,'candidate_settled','cause='..cause)
                -- The rally search is off while production is blocked. Let the
                -- next pass look for the unit before ordering a replacement.
                p.candidateBlockCause=nil; p.candidateBlockAt=nil
                return
            end
        end
    elseif p.blocked=='unknown_result' then
        -- The latch stops RE-ORDERING an unknown native request. That protection
        -- is only needed while the outcome is still ambiguous. Once every issued
        -- unit is accounted for - matched to a build start, dispatched, or still
        -- alive in the buffer - there is nothing unknown left, and holding the
        -- latch merely freezes the group (game_28266722: 16/16 built, queue
        -- drained to {}, production stuck at unknown_result for 617 snapshots).
        --
        -- A nil/zero/error from the original issue has no observable handle.
        -- Even matching starts cannot prove that request's fate, so in that
        -- case keep the latch until the player explicitly resolves it.
        -- With a known completed handle, keep waiting if nothing is accounted.
        local pending, accounted = 0, 0
        for _,n in pairs(p.issued) do pending = pending + (n > 0 and n or 0) end
        for _ in pairs(p.active) do accounted = accounted + 1 end
        accounted = accounted + size(g.units) + (g.sentCompleted or 0)
        -- v183: the latch may now be raised in the middle of a pass -- the
        -- first types were accepted (their handles are kept in p.waiting) and
        -- a later call failed. Those accepted orders are carried out by the
        -- factory; observe their handles here, otherwise `not p.waiting`
        -- below could never become true and the latch would be for ever.
        if p.waiting and IsCommandDone then
            local ok,done=observeHandles(p)
            if ok and done==true then
                p.waiting=nil
                for bp,n in pairs(p.issued) do
                    if n>0 then
                        p.unmatchedAt=p.unmatchedAt or {}
                        if not p.unmatchedAt[bp] then p.unmatchedAt[bp]=GetGameTick() end
                    end
                end
            end
        end
        -- The latch exists to stop RE-ORDERING an ambiguous request. Once the
        -- issued ledger is empty there is nothing left to duplicate, so even a
        -- genuinely unknown issue (raised call, or the ambiguous zero return)
        -- must not freeze the group for the rest of the match: it clears here
        -- and the next pass orders only the deficit. game_28281447 sat at
        -- blocked=unknown_result with issued={} and 25 units ready.
        if pending == 0 and not p.waiting and accounted > 0 then
            self:ClearProductionBlock(g,'unknown_result')
        end
    end
    -- 'rally_changed', 'plan_changed', 'guard_changed' are NOT cleared by
    -- elapsed time: those fire when a disruption released buffered units, and
    -- their purpose is to stop a BLIND refill of what was just lost. v115
    -- re-examines them through RecheckProtectiveLatch: the latch clears only
    -- after its condition is positively re-read with a quiet ledger.
    self:RecheckProtectiveLatch(g)
    if p.blocked then p.status=p.blocked; self:ProductionDiagnostic(g,p); return end
    if g.root.GetGuards and g.discoveryStatus~='ready' then
        if g.discoveryStatus=='conflict' or g.discoveryStatus=='unavailable' then p.blocked='guard_unknown'; p.status=p.blocked
        else p.status='waiting_guards' end
        return
    end
    if not g.enabled or g.fault or not own(g.root,g.army) then p.blocked='group_fault'; p.status=p.blocked; return end
    -- Demand production and dispatch readiness are independent. A native
    -- factory route need not be re-entered in the temporary mod route editor.
    if g.completed then p.status='list_completed'; return end
    if g.paused then p.status='group_paused'; return end
    if size(g.template)==0 then p.status='waiting_plan'; return end
    if self:InfluenceRed() then
        local ok,paused=TUNING.ChainDiagnostics.Pcall(function() return g.root:IsPaused() end)
        if not ok or type(paused)~='boolean' then p.blocked='pause_unknown'; p.status=p.blocked; return end
        if paused then p.status='factory_paused'; return end
    elseif g.root:IsPaused() then p.status='factory_paused'; return end
    if not IssueBuildFactory or not IsCommandDone then p.blocked='api_unavailable'; p.status=p.blocked; return end
    -- A native request whose build starts never showed up is an AMBIGUOUS
    -- result: stay latched and never re-order blindly. The grace window is
    -- measured from the tick the handle completed.
    if not p.blocked and p.unmatchedAt then
        local expired, stillPending = true, false
        for bp, n in pairs(p.issued) do
            if n > 0 then
                stillPending = true
                local since = p.unmatchedAt[bp]
                -- A blueprint with no recorded start time was never handed to
                -- the factory, so it ages from the request itself.
                if since == nil then since = p.issuedSince or GetGameTick(); p.unmatchedAt[bp] = since end
                if GetGameTick() - since < UNMATCHED_GRACE_TICKS then expired = false end
            end
        end
        if stillPending and expired and (self:NativeOrders(g,p.issued) or 0)>0 then
            -- The factory still holds the order: it is simply not built yet.
            for bp,n in pairs(p.issued) do if n>0 then p.unmatchedAt[bp]=GetGameTick() end end
        elseif stillPending and expired then
            p.blocked='unknown_result'; p.status=p.blocked
            return -- never reissue an ambiguous request in this same pass
        elseif not stillPending then
            p.unmatchedAt = nil
        end
    end
    if p.waiting then
        -- A failed or malformed native observation is not a reason to fault
        -- the whole group or to discard/reissue the existing request. Retry
        -- only the observation on a later service tick.
        -- v183: every handle of the last pass is observed; the wait ends when
        -- all of them are complete (the factory carries them out in order).
        local observed,done=observeHandles(p)
        if not observed or type(done)~='boolean' then
            p.status='waiting_handle_unknown'
            local tick=GetGameTick()
            if not p.lastHandleUnknownLog or tick-p.lastHandleUnknownLog>=100 then
                p.lastHandleUnknownLog=tick
                assemblyLog(g,'production_wait','reason=handle_observation_unknown')
            end
            return
        end
        if not done then
            -- IsCommandDone is engine state we do not control. A long wait is
            -- diagnosed once, but cannot safely be resolved by a timer.
            local waited = GetGameTick() - (p.waitingSince or GetGameTick())
            if waited <= NATIVE_HANDLE_TIMEOUT_TICKS then
                p.status='waiting_native'; return
            end
            -- Timeout is not evidence that this native request completed or
            -- disappeared. Keep the handle and continue observing it; dropping
            -- it could reopen a deficit and duplicate a still-live order.
            if not p.handleTimeoutReported then
                self:Trace(g,'production_handle_timeout',g.root)
                p.handleTimeout=(p.handleTimeout or 0)+1
                p.handleTimeoutReported=true
            end
            p.status='waiting_native'; return
        else
            p.waiting=nil
            -- A completed native handle does not prove all expected starts
            -- occurred. But the ledger keeps draining 'issued' as build starts
            -- arrive, so this must be judged against what is still unmatched -
            -- NOT latched the moment a single unit is missing. game_28266722:
            -- 16 ordered, all 16 built, 'issued' drained to {} and the group
            -- still sat at blocked=unknown_result forever because the check ran
            -- once, early, and its verdict was a one-way latch.
            -- Remember the tick: the grace window is measured from here, not
            -- per-pass (the handle is consumed on this pass, so a per-pass
            -- counter would only ever reach 1).
            for bp, n in pairs(p.issued) do
                if n > 0 and (p.unmatchedAt == nil or p.unmatchedAt[bp] == nil) then
                    p.unmatchedAt = p.unmatchedAt or {}; p.unmatchedAt[bp] = GetGameTick()
                end
            end
        end
    end
    local counts={}
    -- v178 (game_28341001, ticks 4560..7233): a squad held for the wave has
    -- left the composition -- the group advanced when it was held -- and must
    -- not count against the next squad's deficit.  Counting it froze the
    -- factory at `waiting_squad` as soon as a held squad of the same plan
    -- stood at the rally: the fifth squad of `take=5` could never be built.
    for _,e in ipairs(g.units) do
        if not e.wave then counts[e.blueprint]=(counts[e.blueprint] or 0)+1 end
    end
    -- A confirmed current-cycle stuck exclusion occupies its slot until the
    -- remaining squad departs, preventing an unnecessary parallel replacement.
    if g.retryIdleMoves and size(g.units)>0 then
        for bp,n in pairs(g.stuckExclusions or {}) do
            counts[bp]=(counts[bp] or 0)+math.min(n,g.required[bp] or 0)
        end
    end
    -- A build that finished but the player never delivered is still a deficit:
    -- 'active' only holds units whose build has not completed yet. Dropping a
    -- dead/lost object here must not be an error either - it is a deficit.
    for u,bp in pairs(p.active) do
        if productionObjectLost(u,g.army) then
            p.active[u]=nil; if p.activeProducer then p.activeProducer[u]=nil end; p.lost=(p.lost or 0)+1
        else counts[bp]=(counts[bp] or 0)+1 end
    end
    -- An old reservation is not proof that the engine rejected an order.
    -- Keep it and stop instead of reopening the deficit and risking duplicates.
    for bp,n in pairs(p.issued) do
        if n>0 then
            local since=p.issuedAt and p.issuedAt[bp]
            if since and GetGameTick()-since>ISSUE_EXPIRY_TICKS and (self:NativeOrders(g,p.issued) or 0)>0 then
                p.issuedAt[bp]=GetGameTick()
            elseif since and GetGameTick()-since>ISSUE_EXPIRY_TICKS then
                self:Trace(g,'production_issue_expired',g.root)
                p.blocked='unknown_result'; p.status=p.blocked
                return
            end
            counts[bp]=(counts[bp] or 0)+n
        end
    end
    local required={}
    -- v132: no squad of the list can be made; TickTiers looks for a change every 10 s.
    if g.fill and g.fill.wait then p.status='tier_wait'; return end
    -- Another factory of the group is about to lead it (succession.lua, CheckLead).
    if g.handover or g.leadCheck and size(g.factories)>1 then p.status='choosing_main'; return end
    -- Preflight the WHOLE composition before issuing any part of it.
    if not self:TierHolds(g,counts) then p.status='ready'; return end
    for _,item in ipairs(g.template) do required[item.blueprint]=true end
    -- Root snapshot only. A native guard helper shares its root's build orders;
    -- sending the same deficit to each assistant would duplicate production.
    local total,q
    if self:InfluenceRed() then
        local snapshot,reason,detail=self:InfluenceQueueSnapshot(g.root)
        if not snapshot then
            self:InfluenceQueueDiagnostic(g,g.root,reason,detail)
            p.blocked='queue_unknown'; p.status=p.blocked; return
        end
        total=snapshot.total; q=snapshot.queue
        local queued,buildEntries={},0
        for _,c in ipairs(q) do
            if c.commandType==7 then
                buildEntries=buildEntries+1
                if required[c.blueprintId] then queued[c.blueprintId]=(queued[c.blueprintId] or 0)+1 end
            end
            -- Every other command, including a player's rally/Guard/order and
            -- unrelated build blueprints, is preserved and simply not credited
            -- to this composition.  Red appends; it never clears or overrides.
        end
        if total<buildEntries or (total==0 and buildEntries>0) then
            p.blocked='queue_unknown'; p.status=p.blocked; return end
        if total>0 and buildEntries==0 then
            -- A native count without a readable build entry is not proof that
            -- the queue is empty or that an append is safe.
            p.status='waiting_queue'; return
        end
        for bp,n in pairs(queued) do
            -- p.issued already accounts for our own not-yet-started requests.
            -- Credit only the unaccounted portion of the visible native queue;
            -- this avoids both double-counting our requests and duplicating a
            -- player's same-blueprint manual orders.
            if (p.issued[bp] or 0)>n then
                -- The native snapshot does not contain every reservation we
                -- already issued.  It may be propagation lag, a started build,
                -- or an unreadable/partial queue; none proves a safe new order.
                p.status='waiting_queue'; return
            end
            local credit=n-(p.issued[bp] or 0)
            counts[bp]=(counts[bp] or 0)+credit
        end
        for bp,n in pairs(p.issued) do
            if n>0 and (queued[bp] or 0)<n then p.status='waiting_queue'; return end
        end
    else
        if not callable(g.root.GetNumBuildOrders) then p.blocked='queue_unknown'; p.status=p.blocked; return end
        total=g.root:GetNumBuildOrders(categories.ALLUNITS)
        if type(total)~='number' or total~=total or total<0 or total>64 then p.blocked='queue_budget'; p.status=p.blocked; return end
        q=queue(g.root)
        for _,c in ipairs(q) do
            if c.commandType~=7 or not required[c.blueprintId] then p.blocked='queue_conflict'; p.status=p.blocked; return end
        end
        -- Green retains v104's conservative empty-queue rule exactly.
        if size(q)>0 or total>0 then p.status='waiting_queue'; return end
    end
    -- v183 (owner decision): the whole deficit at once. Every type of the
    -- template that is short gets its own IssueBuildFactory call in this same
    -- pass, in the order of the template, so the factory queue holds the
    -- squad as a whole. Up to v182 only the first short type was ordered and
    -- the pass returned; the next type waited until that handle was observed
    -- complete, i.e. until every unit of the first type was built.
    --   * the rally search gate below is passed once per pass, before the
    --     first order (a held search holds the whole pass, as before);
    --   * a call that fails or returns zero stops the pass: the orders already
    --     accepted stay with the factory (their handles are observed by the
    --     unknown_result branch), the rest is ordered again once the latch is
    --     settled -- never twice in one pass;
    --   * a nil handle (accepted, nothing to poll -- game_28281447) does not
    --     stop the pass: the next type is ordered after it;
    --   * the wait is on the list of handles of this pass (observeHandles).
    local ordered,orderedUnits,handles=0,0,nil
    for _,item in ipairs(g.template) do
        local n=item.count-(counts[item.blueprint] or 0)
        if n>0 then
            -- After the first observed arrival and confirmed cycle production,
            -- search before ordering a replacement. A negative result is
            -- sufficient only at the radius cap; unknown observations wait.
            local scan=g.rallyScan
            if ordered==0 and scan and (scan.status=='searching' or scan.status=='capped') then
                local search=automaticIdleSearch(self,g)
                if search~='no_candidates' or scan.status~='capped' then
                    -- A search that cannot conclude (unresolved ledger, its turn
                    -- not come, registry unavailable) is held back, but only for
                    -- IDLE_SEARCH_HOLD_TICKS. After that the deficit is ordered:
                    -- searching for a spare unit is the optimisation, buying one
                    -- is the base behaviour, and only the search needs the quiet
                    -- ledger. Reset the hold whenever the gate stops blocking.
                    local now=GetGameTick()
                    local held=p.searchHeld
                    if not (type(now)=='number' and now==now) then
                        p.status='idle_search_'..search
                        return
                    end
                    if not held or held.status~=search or now<held.since then
                        p.searchHeld={status=search,since=now}
                        p.status='idle_search_'..search
                        return
                    end
                    if now-held.since<IDLE_SEARCH_HOLD_TICKS then
                        p.status='idle_search_'..search
                        return
                    end
                    if (p.searchHeldLog or 0)<8 then
                        p.searchHeldLog=(p.searchHeldLog or 0)+1
                        assemblyLog(g,'idle_search_released',
                            'reason='..search..' held='..tostring(now-held.since))
                    end
                end
            end
            p.searchHeld=nil
            n=math.min(n,64) -- bounded native batch; no unbounded list prefetch
            p.issued[item.blueprint]=(p.issued[item.blueprint] or 0)+n
            p.issuedAt=p.issuedAt or {}; p.issuedAt[item.blueprint]=GetGameTick()
            p.issuedSince=p.issuedSince or GetGameTick()
            p.issuedCalls=p.issuedCalls+1
            self.productionLocks[g.root]=p
            p.status='issuing'
            if p.issuedCalls<=PRODUCTION_LOG_CALLS then
                LOG('[PSG_PLAYTEST] group=' .. g.id .. ' event=production_request blueprint=' .. item.blueprint
                    .. ' count=' .. n .. ' plan=' .. g.planIndex .. ' repeat=' .. g.planRepeat
                    .. ' part=' .. (ordered+1))
            end
            local ok,handle=TUNING.ChainDiagnostics.Pcall(IssueBuildFactory,{g.root},item.blueprint,n)
            -- Zero has been observed as a possible return, but its engine
            -- semantics are not established. Never infer rejection or retry.
            if p.issuedCalls<=PRODUCTION_LOG_CALLS then
                LOG('[PSG_PLAYTEST] group='..g.id..' event=production_result ok='..tostring(ok)
                    ..' type='..type(handle)..' zero='..tostring(handle==0))
            end
            if not ok or handle==0 then
                -- Matching later starts are useful for membership accounting,
                -- but do not establish the fate of this particular request.
                -- v183: the pass stops here; the handles already accepted in
                -- this pass stay in p.waiting and are observed by the latch.
                p.unknownNativeIssue=true
                if handles then p.waiting={list=handles}; p.waitingSince=GetGameTick(); p.handleTimeoutReported=nil end
                p.blocked='unknown_result'; p.status=p.blocked; return
            end
            ordered=ordered+1; orderedUnits=orderedUnits+n
            if handle==nil then
                -- A nil handle from a SUCCESSFUL call is not an unknown fate:
                -- this engine's IssueBuildFactory is a plain command. Evidence
                -- game_28281447: ok=true, handle=nil twice, and all 25 requested
                -- units were built. Latching on it froze the group at 25/35 for
                -- twenty minutes and the second blueprint was never ordered.
                -- Nil therefore means "accepted, nothing to poll": account for
                -- the reservation from observed starts, and let the shared
                -- grace window below latch only if no start ever shows up.
                p.unmatchedAt=p.unmatchedAt or {}
                if not p.unmatchedAt[item.blueprint] then p.unmatchedAt[item.blueprint]=GetGameTick() end
                p.handleless=(p.handleless or 0)+1
                -- v116: track the units themselves, not just the call count,
                -- so the reservation is reconciled against observed starts
                -- instead of only being displayed in the status line.
                p.handlelessPending=p.handlelessPending or {}
                p.handlelessPending[item.blueprint]=(p.handlelessPending[item.blueprint] or 0)+n
                if p.issuedCalls<=PRODUCTION_LOG_CALLS then
                    LOG('[PSG_PLAYTEST] group='..g.id..' event=production_handleless blueprint='..item.blueprint
                        ..' count='..n)
                end
            else
                handles=handles or {}
                table.insert(handles,handle)
            end
        end
    end
    if ordered>0 then
        if ordered>1 and p.issuedCalls<=PRODUCTION_LOG_CALLS then
            LOG('[PSG_PLAYTEST] group='..g.id..' event=production_squad types='..ordered..' units='..orderedUnits
                ..' handles='..(handles and table.getn(handles) or 0)..' plan='..g.planIndex..' repeat='..g.planRepeat)
        end
        if handles then
            p.waiting={list=handles}; p.waitingSince=GetGameTick(); p.handleTimeoutReported=nil; p.status='waiting_native'
        else
            p.waiting=nil; p.status='issued_no_handle'
        end
        return
    end
    p.status=not g.rally and 'waiting_rally' or size(self:Route(g))==0 and 'waiting_dispatch_route' or 'waiting_squad'
end
-- Passive sim-side scanner: explicit registered factories/current candidates
-- only. Scan BEFORE lifecycle dispatch so an inherited queue transition can be
-- recorded before that candidate is retired. No world query or Issue* calls.
local function scanScalar(v)
    if type(v)=='number' and v==v and math.abs(v)<1e12 then return tostring(v) end
    if type(v)=='string' then return string.sub(string.gsub(v,'[^%w_%-]','?'),1,48) end
    return '?'
end
function Methods:AutoScanState()
    if not self.autoScan then self.autoScan={enabled=true,samples=0,cache={},keys={},group=1,index=0} end
    return self.autoScan
end
function Methods:AutoScanObject(g,object,phase,producer,role)
    local scan=self:AutoScanState()
    if not own(object,g.army) then return end
    local id=object:GetEntityId()
    local key=tostring(g.id) .. ':' .. tostring(id)
    local lines={}; local signature='read_failed'
    local ok=TUNING.ChainDiagnostics.Pcall(function()
        local q=queue(object); local pos=position(object)
        local near=g.rally and distance(pos,g.rally)<=(self:Radius(g)*self:Radius(g)) or false
        local attached=object:IsUnitState('Attached')==true
        signature=phase .. ':' .. tostring(near) .. ':' .. tostring(attached) .. ':' .. size(q)
        local rallyInfo = ''
        if role == 'factory' then
            -- A mobile factory (Fatboy) can drive away from its rally point.
            -- GetRallyPoint returns a WORLD coordinate that does not follow the
            -- factory, so g.rally -- cached at Configure time -- stays at the
            -- first spawn while the factory moves. Logging the native rally
            -- reading, the factory's own distance to g.rally, and whether the
            -- factory is a STRUCTURE distinguishes "player re-set rally" from
            -- "factory drove off" without guessing.
            local okRP, rp = TUNING.ChainDiagnostics.Pcall(function() return object:GetRallyPoint() end)
            if okRP and type(rp) == 'table' and type(rp[1]) == 'number' and type(rp[3]) == 'number' then
                local drp = math.sqrt(distance(rp,pos))
                rallyInfo = ' rally_x=' .. scanScalar(rp[1]) .. ' rally_z=' .. scanScalar(rp[3])
                    .. ' rally_to_factory=' .. scanScalar(drp)
            else
                rallyInfo = ' rally=none'
            end
            local okStr, isStr = TUNING.ChainDiagnostics.Pcall(function() return EntityCategoryContains(categories.STRUCTURE, object) end)
            rallyInfo = rallyInfo .. ' structure=' .. tostring(okStr and isStr or 'err')
            local dgr = g.rally and math.sqrt(distance(pos, g.rally)) or -1
            rallyInfo = rallyInfo .. ' factory_to_rally=' .. scanScalar(dgr)
        end
        -- Include rally fields in the signature so a changed GetRallyPoint is
        -- always logged even when near_rally stays true under a large radius.
        signature = signature .. rallyInfo
        table.insert(lines,'phase=' .. scanScalar(phase) .. ' role=' .. role .. ' producer=' .. scanScalar(producer)
            .. ' x=' .. scanScalar(pos[1]) .. ' z=' .. scanScalar(pos[3]) .. ' near_rally=' .. tostring(near)
            .. ' attached=' .. tostring(attached) .. ' count=' .. size(q) .. ' truncated=' .. tostring(size(q)>4)
            .. rallyInfo)
        for i=1,math.min(4,size(q)) do
            local c=q[i]
            local row='entry=' .. i .. ' malformed=true'
            if type(c)=='table' then
                row='entry=' .. i .. ' type=' .. scanScalar(c.commandType) .. ' blueprint=' .. scanScalar(c.blueprintId)
                    .. ' command_id=' .. scanScalar(c.ID) .. ' x=' .. scanScalar(c.x) .. ' z=' .. scanScalar(c.z)
            end
            signature=signature .. '|' .. row; table.insert(lines,row)
        end
    end)
    if not ok then signature='read_failed'; lines={'read_failed=true role=' .. role .. ' phase=' .. scanScalar(phase)} end
    local old=scan.cache[key]
    local tick=GetGameTick()
    if old and old.signature==signature and tick-old.tick<100 then return end
    if scan.samples>=1200 then
        if not scan.exhausted then LOG('[PSG_AUTO_SCAN] limit_reached samples=1200'); scan.exhausted=true end
        return
    end
    if not old then
        scan.cacheSlot=math.mod(scan.cacheSlot or 0,64)+1
        local evicted=scan.keys[scan.cacheSlot]; if evicted then scan.cache[evicted]=nil end
        scan.keys[scan.cacheSlot]=key
    end
    scan.cache[key]={signature=signature,tick=tick}; scan.samples=scan.samples+1
    for _,line in ipairs(lines) do
        LOG('[PSG_AUTO_SCAN] tick=' .. tick .. ' group=' .. g.id .. ' entity=' .. id .. ' source=sim ' .. line)
    end
end
function Methods:AutoScanTick()
    local scan=self:AutoScanState(); local tick=GetGameTick()
    if not scan.enabled or scan.exhausted or size(self.groups)==0 or (scan.lastTick and tick-scan.lastTick<10) then return end
    scan.lastTick=tick
    local visited={}; local reads=0
    -- Fixed traversal budget, including disabled/empty groups. The cursor
    -- survives ticks; large groups cannot starve behind the first eight units.
    for _=1,16 do
        if reads>=4 then break end
        if scan.group>size(self.groups) then scan.group=1; scan.index=0 end
        local g=self.groups[scan.group]
        local total=g.enabled and not g.fault and (size(g.factories)+size(g.units)) or 0
        scan.index=scan.index+1
        if scan.index>total then scan.group=scan.group+1; scan.index=0
        else
            local record=scan.index<=size(g.factories) and g.factories[scan.index] or g.units[scan.index-size(g.factories)]
            local object=record and record.object
            if object and not visited[object] and not self:FactoryGone(object) then
                visited[object]=true; reads=reads+1
                local isFactory=scan.index<=size(g.factories)
                -- Failure in diagnostics must never fault/pause the game group.
                TUNING.ChainDiagnostics.Pcall(function() self:AutoScanObject(g,object,isFactory and 'factory' or record.phase,
                    not isFactory and record.producer and not self:FactoryGone(record.producer) and record.producer:GetEntityId()
                        or not self:FactoryGone(g.root) and g.root:GetEntityId() or 'none',isFactory and 'factory' or 'candidate') end)
            end
        end
    end
end
-- v103: correction window for dispatched squads. A squad keeps a record of the
-- route it was sent on. While its units have consumed fewer than
-- DISPATCH_WINDOW_POINTS route commands and the rally is unchanged, a changed
-- factory route is re-issued to those units only. Any foreign queue command
-- (a player order) or a moved rally forgets the squad, as before v103.
local DISPATCH_RECORDS_MAX=64
local DISPATCH_CHECK_TICKS=30
local DISPATCH_CHECKS_PER_TICK=2
local DISPATCH_WINDOW_POINTS=2
-- v179: the hint carries the whole selection the click went to -- the owner's
-- gesture (below) must name every unit of a held wave, not the first 64.
local ORDER_HINT_IDS_MAX=256

local function stepsEqual(a,b)
    if size(a)~=size(b) then return false end
    for i=1,size(a) do
        local pa,pb=a[i].position,b[i].position
        if math.abs(pa[1]-pb[1])>0.5 or math.abs(pa[3]-pb[3])>0.5 then return false end
    end
    return true
end

-- Progress is the number of issued route commands the unit has consumed. The
-- live queue must be a contiguous tail of the issued route. v115: a looping
-- Patrol is rotated by the engine (E-26), so the live queue may be a
-- contiguous ROTATION of the issued steps - game_28294802 forgot complete
-- squads with `dispatch_forgot reason=foreign` 30-70 ticks after dispatch
-- while every unit still carried only our route. A rotated queue is not a
-- foreign order but it has already passed our correction window: report it
-- separately and never re-issue to it. Anything else is foreign or unreadable.
-- v165 (TRAJECTORY.md 5.1, "закрепление"): the pin. The engine's own shape for a
-- targeted order is `IssueFormAttack(units, target, formation)`, where the target is a
-- Unit (`engine/Sim.lua`), and a unit is found again by its id with `GetUnitById`
-- (`engine/Core.lua`), whose liveness is asked with `BeenDestroyed()`
-- (`engine/Sim/Entity.lua`). So the mod can do what the game does: keep the order on
-- that exact unit and drop the point when the unit dies. If any of those functions is
-- missing (another client, a harness), nothing is pinned and the point stays a point.
local function numberValue(value)
    return type(value)=='number' and value==value and value<1e308 and value>-1e308
end
local function engineUnit(id)
    local engine=rawget(_G,'GetUnitById')
    if type(engine)~='function' and type(engine)~='cfunction' then return nil,'unavailable' end
    if not numberValue(id) then return nil,'id' end
    local ok,unit=D.Pcall(engine,id)
    if not ok or not unit then return nil,'gone' end
    return unit
end
-- One question, asked by both the dispatch and the liveness pass, so the two cannot
-- disagree about whether the pin is still valid.
livePinUnit=function(id, army)
    local unit,reason=engineUnit(id)
    if not unit then return nil,reason end
    local okDead,dead=D.Pcall(function() return unit:BeenDestroyed() end)
    if okDead and dead==true then return nil,'dead' end
    local okHealth,health=D.Pcall(function() return unit:GetHealth() end)
    if okHealth and type(health)=='number' and health<=0 then return nil,'dead' end
    if army~=nil then
        local okArmy,unitArmy=D.Pcall(function() return unit:GetArmy() end)
        if okArmy and type(unitArmy)=='number' and unitArmy~=army then return nil,'army' end
    end
    return unit
end
-- The unit the player actually clicked: the nearest live unit centre inside a small
-- box around the point.  The owner-facing Attack button supplies wantedKind='attack',
-- so an own unit is not converted into an Assist/repair target.  The legacy generic
-- point API still supports the v165 repair pin; repair is a unit order, not factory
-- Assist, and no Assist waypoint or button is introduced here.
local function pickupTarget(army, x, z, wantedKind)
    local rect=rawget(_G,'GetUnitsInRect')
    if type(rect)~='function' and type(rect)~='cfunction' then return nil,'unavailable' end
    if not numberValue(x) or not numberValue(z) then return nil,'coordinates' end
    local radius=TUNING.TRAJECTORY_PIN_PICK_RADIUS
    local ok,list=D.Pcall(rect,x-radius,z-radius,x+radius,z+radius)
    if not ok then return nil,'unreadable' end
    -- v175 (E-44): the engine answers an empty rectangle with nil, not {} --
    -- every FAF caller reads nil as "no units here" (ScenarioFramework.lua
    -- 345-348, 367-369, 393-395, 2317-2318; ScenarioUtilities.lua 1992-1993;
    -- SimUtils.lua 746-747).  v173/v174 called nil `unreadable` and so reported
    -- every click on bare ground as a failed pin (game_28338422: 13 of 13).
    -- The call that raised is still `unreadable`; a non-table answer too.
    if list==nil then return nil,'none' end
    if type(list)~='table' then return nil,'unreadable' end
    -- [DESYNC-FIX Z8] Порядок выдачи GetUnitsInRect не контрактен. Выбор
    -- «ближайшего» строгим `<` отдавал равные расстояния первому в списке
    -- движка; при равенстве решает меньший EntityId. См. REPORT.md §4.5.
    local function pinId(unit)
        local okId,id=D.Pcall(function() return unit:GetEntityId() end)
        return okId and entityNumber(id) or nil
    end
    local best,bestDistance,bestId
    for _,unit in ipairs(list) do
        local okPos,pos=D.Pcall(function() return unit:GetPosition() end)
        if okPos and type(pos)=='table' then
            local px,pz=pos[1],pos[3]
            if numberValue(px) and numberValue(pz) then
                local okArmy,unitArmy=D.Pcall(function() return unit:GetArmy() end)
                local own=okArmy and type(unitArmy)=='number' and army~=nil and unitArmy==army
                local kind=own and 'repair' or 'attack'
                local distance=(px-x)*(px-x)+(pz-z)*(pz-z)
                if (not wantedKind or wantedKind==kind) and distance<=radius*radius then
                    if bestDistance==nil or distance<bestDistance then
                        best,bestDistance,bestId=unit,distance,nil
                    elseif distance==bestDistance then
                        local id=pinId(unit)
                        if bestId==nil then bestId=pinId(best) end
                        if id~=nil and (bestId==nil or id<bestId) then best,bestId=unit,id end
                    end
                end
            end
        end
    end
    if not best then return nil,'none' end
    local okId,id=D.Pcall(function() return best:GetEntityId() end)
    if not okId or not numberValue(id) then return nil,'id' end
    local _,reason=livePinUnit(id,nil)
    if reason=='dead' or reason=='gone' then return nil,reason end
    local okArmy,unitArmy=D.Pcall(function() return best:GetArmy() end)
    local own=okArmy and type(unitArmy)=='number' and army~=nil and unitArmy==army
    return {id=id,army=okArmy and type(unitArmy)=='number' and unitArmy or -1,
        kind=own and 'repair' or 'attack'}
end

local function queueStepMatches(c, step)
    if type(c)~='table' then return false end
    -- v165: a pinned step is matched by the unit it points at when the queue names
    -- one; the position match below stays the fallback, because a sim command's
    -- target field is not promised anywhere in the annotations.
    if type(step.target)=='table' and c.target~=nil then
        local okId,id=D.Pcall(function() return c.target:GetEntityId() end)
        if okId and id==step.target.id then return true end
    end
    if type(c.x)~='number' or type(c.z)~='number' then return false end
    local p=step.position
    return math.abs(c.x-p[1])<=0.5 and math.abs(c.z-p[3])<=0.5
end
local function queueProgress(u,steps)
    local ok,q=TUNING.ChainDiagnostics.Pcall(function() return u:GetCommandQueue() end)
    if not ok or type(q)~='table' then return nil,'unreadable' end
    local m,n=size(q),size(steps)
    if m>n then return nil,'foreign' end
    if m==0 then return n end
    local tail=true
    for i=1,m do
        if not queueStepMatches(q[i],steps[n-m+i]) then tail=false; break end
    end
    if tail then return n-m end
    for offset=0,n-1 do
        if queueStepMatches(q[1],steps[offset+1]) then
            local rotated=true
            for i=1,m do
                if not queueStepMatches(q[i],steps[math.mod(offset+i-1,n)+1]) then rotated=false; break end
            end
            if rotated then return nil,'patrol_rotated' end
        end
    end
    return nil,'foreign'
end

local function issueRouteSteps(units,route,formation)
    local cleared,clearError=TUNING.ChainDiagnostics.Pcall(IssueClearCommands,units)
    if not cleared then error(clearError) end
    for _,step in ipairs(route) do
        local target=type(step.target)=='table' and step.target or nil
        local unit=nil
        if target then unit=livePinUnit(target.id,target.army) end
        if unit then
            -- v165: the very unit the player clicked, as the engine's own targeted
            -- order takes it; the point stays the fallback when it is gone.
            -- `IssueRepair(units, target)` is the engine's repair; it takes no
            -- formation (engine/Sim.lua), so the shape differs on purpose.
            if step.action=='repair' then IssueRepair(units,unit)
            else IssueFormAttack(units,unit,formation,0) end
        elseif step.action=='patrol' then IssueFormPatrol(units,step.position,formation,0)
        elseif step.action=='attack' then IssueFormAttack(units,step.position,formation,0)
        elseif step.action=='aggressiveMove' then IssueFormAggressiveMove(units,step.position,formation,0)
        else IssueFormMove(units,step.position,formation,0) end
    end
end

function Methods:RecordDispatch(g,units,route,tick)
    -- v146: the alternation bit is per dispatch, not per read: ReadRoute is asked
    -- many times before an order goes out, and a counter there would flip inside
    -- one dispatch.
    --
    -- v161 (TRAJECTORY.md 3.2): the counter itself is the model's, per pair
    -- «group <-> trajectory» (`trajectory.lua`: Phase/Advance/Turn). A rebuilt group
    -- -- a new rally, a finished squad -- no longer starts the alternation over from
    -- "own route", a second group on the same trajectory does not eat its phases, and
    -- two clients that saw the same actions hold the same numbers. The bit the
    -- router reads is set from that counter on every dispatch, so the two cannot
    -- drift apart.
    local phase=nil
    local assigned=type(TRAJECTORY.Assigned)=='function'
        and TRAJECTORY.Assigned(self:TrajectorySnapshot(),g.id) or nil
    if assigned and type(TRAJECTORY.Advance)=='function' then
        phase=TRAJECTORY.Advance(self:TrajectoryState(),assigned.id,g.id)
    end
    if phase then
        g.trajectoryPhase=phase
        g.trajectoryTurn=math.mod(phase,2)==1
        -- v176: game_28340317 showed 28 dispatches `went=own` with nothing to
        -- say why -- the army switch was off the whole game.  Say it.
        local snapshot=self:TrajectorySnapshot()
        assemblyLog(g,'trajectory_phase','trajectory='..tostring(assigned.id)
            ..' phase='..tostring(phase)
            ..' went='..(g.routeFromTrajectory==true and 'trajectory' or 'own')
            ..' switch='..((type(snapshot)=='table' and snapshot.on==true) and 'on' or 'off'))
    else
        -- No trajectory assigned, or a model older than v161: the bit still flips
        -- once per dispatch, exactly as it did in v146.
        g.trajectoryTurn=not (g.routeFromTrajectory==true)
    end
    self.dispatched=self.dispatched or {}
    if size(self.dispatched)>=DISPATCH_RECORDS_MAX then
        assemblyLog(g,'dispatch_record_skipped','reason=capacity')
        return
    end
    local live={}
    for _,u in ipairs(units) do table.insert(live,u) end
    table.insert(self.dispatched,{g=g,army=g.army,units=live,steps=self:Copy(route),
        rallyKey=rallyKey(g),tick=tick,lastCheck=tick,checkNow=false})
    assemblyLog(g,'dispatch_recorded','units='..tostring(size(live))..' steps='..tostring(size(route)))
end

-- v115: `dispatch_forgot reason=foreign` appeared four times in
-- game_28294802 with no way to tell whether the offending queue was a player
-- order, an engine rotation (now `patrol_rotated`) or an unreadable read.
-- Bounded one-line detail: offending unit and its first live queue entry.
local function foreignDetail(units,label,offender,stepsLabel,steps)
    local id='?'
    if offender then
        local ok,value=TUNING.ChainDiagnostics.Pcall(function() return offender:GetEntityId() end)
        if ok then id=tostring(value) end
    end
    local first='none'
    if offender then
        local ok,q=TUNING.ChainDiagnostics.Pcall(function() return offender:GetCommandQueue() end)
        if ok and type(q)=='table' and type(q[1])=='table' then
            local c=q[1]
            first='type='..tostring(c.commandType)..',x='..tostring(c.x)..',z='..tostring(c.z)..',n='..tostring(size(q))
        elseif ok and type(q)=='table' then
            first='n='..tostring(size(q))
        else
            first='unreadable'
        end
    end
    return ' unit='..id..' first='..first..' live='..tostring(size(units or {}))..' steps='..tostring(size(steps or {}))
end
-- Returns 'open', or 'closed' with a reason. Re-issues a changed route to the
-- units still inside the window.
function Methods:CheckDispatchRecord(rec)
    local g=rec.g
    if not g.enabled or g.fault or g.army~=rec.army then return 'closed','group_inactive' end
    if rallyKey(g)~=rec.rallyKey then return 'closed','rally_moved' end
    local live={}
    for _,u in ipairs(rec.units) do if own(u,rec.army) then table.insert(live,u) end end
    rec.units=live
    if size(live)==0 then return 'closed','units_gone' end
    local correctable={}
    for _,u in ipairs(live) do
        local progress,why=queueProgress(u,rec.steps)
        if not progress then
            if why=='patrol_rotated' then
                -- v115: a completed Patrol step is moved to the back of the
                -- queue (E-26), so a unit already patrolling our route no
                -- longer holds a contiguous tail. It is not a foreign order
                -- and it is past the correction window: never re-issue to it
                -- and do not close the record for units still inside it.
                rec.rotated=(rec.rotated or 0)+1
            else
                return 'closed',why or 'foreign',
                    foreignDetail(live,'unit',u,'steps',rec.steps)
            end
        elseif progress<DISPATCH_WINDOW_POINTS then table.insert(correctable,u) end
    end
    if rec.rotated and rec.rotated>0 and not rec.rotatedLogged then
        rec.rotatedLogged=true
        assemblyLog(g,'dispatch_rotated','units='..tostring(rec.rotated)..' steps='..tostring(size(rec.steps)))
    end
    if size(correctable)==0 then return 'closed','window_passed' end
    local current=self:Route(g)
    if size(current)>0 and not stepsEqual(current,rec.steps) then
        local ok,err=TUNING.ChainDiagnostics.Pcall(issueRouteSteps,correctable,current,g.formation)
        if not ok then return 'closed','correction_failed' end
        rec.units=correctable
        rec.steps=self:Copy(current)
        assemblyLog(g,'dispatch_corrected','units='..tostring(size(correctable))..' steps='..tostring(size(current)))
    else
        rec.units=correctable
    end
    return 'open'
end

function Methods:CorrectDispatchedTick()
    local list=self.dispatched
    local n=list and size(list) or 0
    if n==0 then return end
    local tick=GetGameTick()
    local checks=0
    for _=1,n do
        if checks>=DISPATCH_CHECKS_PER_TICK then break end
        self.dispatchCursor=math.mod(self.dispatchCursor or 0,n)+1
        local rec=list[self.dispatchCursor]
        if rec and not rec.closed and (rec.checkNow or tick-(rec.lastCheck or rec.tick)>=DISPATCH_CHECK_TICKS) then
            rec.checkNow=false; rec.lastCheck=tick; checks=checks+1
            local ok,status,reason,detail=TUNING.ChainDiagnostics.Pcall(function() return self:CheckDispatchRecord(rec) end)
            if not ok then status='closed'; reason='error'; detail=nil end
            if status=='closed' then
                rec.closed=true
                assemblyLog(rec.g,'dispatch_forgot','reason='..tostring(reason)..tostring(detail or ''))
            end
        end
    end
    local kept={}
    for _,r in ipairs(list) do if not r.closed then table.insert(kept,r) end end
    self.dispatched=kept
end

-- v179: one click of the player's on tracked units.  `wanted` is the set of
-- entity ids (as strings) the click went to, `data.kind` the engine's name of
-- the command ('Move', 'FormMove', 'Attack', …), `data.tick` the UI's game tick
-- of the click (the sim's own tick when the UI has none).  Only Move clicks
-- count -- «кликов мув»; the clicks of a unit are kept as the last
-- PLAYER_ORDER_CLICKS ticks, and when they all fall within PLAYER_ORDER_WINDOW
-- the unit is the player's (`entry.playerOrder`).  Every click, counted or
-- not, stamps `entry.clickSeen` for the grace of Control ON.
function Methods:PlayerClicks(army,wanted,data)
    if type(data)~='table' or type(data.kind)~='string' then return end
    local attack=PLAYER_ATTACK_KINDS[data.kind]==true
    if not attack and not PLAYER_ORDER_KINDS[data.kind] then return end
    local now=GetGameTick()
    local at=type(data.tick)=='number' and data.tick or now
    for _,g in ipairs(self.groups) do
        if g.army==army and size(g.units)>0 then
            local clicked,ordered,first=0,0,nil
            for _,e in ipairs(g.units) do
                local ok,id=TUNING.ChainDiagnostics.Pcall(function() return e.object:GetEntityId() end)
                if ok and wanted[tostring(id)] then
                    clicked=clicked+1
                    e.clickSeen=now
                    if attack then
                        if not e.playerOrder then
                            e.playerOrder=now; e.clicks=nil
                            ordered=ordered+1
                            if not first then first=tostring(id) end
                        end
                    elseif not e.playerOrder then
                        -- v180 (ENGINE-RULES E-47): the window is rebuilt, never
                        -- shrunk with table.remove -- on the engine's Lua 5.0 a
                        -- removed-from table keeps its recorded length, and the
                        -- v179 window froze on the first three clicks after the
                        -- fourth one: later fast clicks were never counted.
                        local previous=type(e.clicks)=='table' and e.clicks or {}
                        local clicks={}
                        local from=size(previous)-(PLAYER_ORDER_CLICKS-1)+1
                        if from<1 then from=1 end
                        for i=from,size(previous) do clicks[size(clicks)+1]=previous[i] end
                        clicks[size(clicks)+1]=at
                        e.clicks=clicks
                        if size(clicks)>=PLAYER_ORDER_CLICKS and clicks[size(clicks)]-clicks[1]<=PLAYER_ORDER_WINDOW then
                            e.playerOrder=now; e.clicks=nil
                            ordered=ordered+1
                            if not first then first=tostring(id) end
                        end
                    end
                end
            end
            if ordered>0 then
                assemblyLog(g,'player_order','units='..tostring(ordered)..' first='..tostring(first)
                    ..' clicks='..tostring(attack and 1 or PLAYER_ORDER_CLICKS)..' window='..tostring(PLAYER_ORDER_WINDOW)
                    ..' kind='..tostring(data.kind))
            elseif clicked>0 then
                assemblyLog(g,'player_click','units='..tostring(clicked)..' kind='..tostring(data.kind)
                    ..' at='..tostring(at))
            end
        end
    end
end
-- v188 (owner decision 2026-12-30): an explicit Stop on a helper factory is
-- the player's order at the first press, like an attack-move on a unit.  The
-- UI hook carries the Stop with the factory's id (E-46: only the player's own
-- clicks come this way; game_28342505 lists `kind=Stop`); the record is
-- stamped here, and the group's tick (succession HelperLeft) lets the helper
-- go instead of sending the Assist back (game_238023_28347049: three Stops,
-- three `helper_reassist`).  No order is issued here.
function Methods:PlayerStops(army,wanted,data)
    if type(data)~='table' or data.kind~='Stop' then return end
    local now=GetGameTick()
    for _,g in ipairs(self.groups) do
        if g.army==army then
            for _,rec in ipairs(g.factories or {}) do
                if not rec.retired and not rawequal(rec.object,g.root) then
                    local ok,id=TUNING.ChainDiagnostics.Pcall(function() return rec.object:GetEntityId() end)
                    if ok and wanted[tostring(id)] then
                        rec.playerStop=now
                        assemblyLog(g,'helper_stop_seen','factory='..tostring(id)..' at='..tostring(now))
                    end
                end
            end
        end
    end
end
-- UI-side notice that the local player issued an order to selected units.
-- It marks matching dispatch records for an immediate check and counts the
-- click for the owner's gesture (PlayerClicks); it never changes an order by
-- itself.
function Methods:OrderHint(army,ids,data)
    if type(ids)~='table' then return end
    local wanted={}
    local count=0
    for _,id in ipairs(ids) do
        if type(id)=='string' or type(id)=='number' then
            wanted[tostring(id)]=true; count=count+1
            if count>=ORDER_HINT_IDS_MAX then break end
        end
    end
    if count>0 then
        local okClicks,errClicks=TUNING.ChainDiagnostics.Pcall(function() self:PlayerClicks(army,wanted,data) end)
        if not okClicks then WARN('[PSG_ASSEMBLY] player_clicks_failed: '..tostring(errClicks)) end
        local okStop,errStop=TUNING.ChainDiagnostics.Pcall(function() self:PlayerStops(army,wanted,data) end)
        if not okStop then WARN('[PSG_ASSEMBLY] player_stops_failed: '..tostring(errStop)) end
    end
    if not self.dispatched then return end
    local marked=0
    for _,rec in ipairs(self.dispatched) do
        if not rec.closed and rec.army==army and not rec.checkNow then
            for _,u in ipairs(rec.units) do
                local ok,id=TUNING.ChainDiagnostics.Pcall(function() return u:GetEntityId() end)
                if ok and wanted[tostring(id)] then rec.checkNow=true; marked=marked+1; break end
            end
        end
    end
    TUNING.ChainDiagnostics.Pcall(function() LOG('[PSG_ASSEMBLY] tick='..tostring(GetGameTick())..' army='..tostring(army)..' event=dispatch_hint marked='..tostring(marked)) end)
end

-- v131: a group with a change is served in the next pass, not when its turn comes: with 12
-- groups that was 12 seconds later. The whole pass does not run more often.
function Methods:Touch(g)
    if g then g.productionTouched=true; g.discoveryTouched=true end
end
-- What the groups are compared by: a finished or lost unit, a departed squad, a player's
-- change, a new or lost helper. Production has its own block that callbacks can set.
function Methods:NoticeChanges()
    for _,g in ipairs(self.groups) do
        local p=g.production
        local units,blocked=size(g.units),p and p.blocked or nil
        if g.seenRevision~=g.revision or g.seenSent~=g.sent or g.seenUnits~=units
            or g.seenPaused~=g.paused or g.seenBlocked~=blocked then
            g.seenRevision=g.revision; g.seenSent=g.sent; g.seenUnits=units
            g.seenPaused=g.paused; g.seenBlocked=blocked
            self:Touch(g)
        end
    end
end
-- The player has just given an order to these factories. The order itself is carried out
-- after the hint, so the pass looks at them, not the callback.
function Methods:HintFactories(army,units)
    local list={}
    for _,u in ipairs(units) do
        if size(list)>=TUNING.HINT_FACTORIES then break end
        if own(u,army) and factory(u) then table.insert(list,u) end
    end
    if size(list)>0 then self.hinted={at=GetGameTick(),list=list} end
end
function Methods:FollowHints()
    local hinted=self.hinted
    if not hinted then return end
    local tick=GetGameTick()
    if tick<hinted.at or tick-hinted.at>TUNING.HINT_KEEP_TICKS then self.hinted=nil; return end
    for _,f in ipairs(hinted.list) do
        if not self:FactoryGone(f) and callable(f.GetGuardedUnit) then
            local target=f:GetGuardedUnit()
            local rec,prior=target and self.bindings[target],self.bindings[f]
            if rec and not rec.retired and rawequal(rec.group.root,target)
                and not (prior and not prior.retired and rawequal(prior.group,rec.group)) then
                rec.group.discoveryTouched=true
            end
        end
    end
end
-- Serve the group whose turn it is and, in their own turn, up to TOUCHED_PER_PASS groups
-- with a change. No group is served twice in one pass.
function Methods:ServeGroups(kind,eligible,serve)
    local n,cursor,flag=size(self.groups),kind..'Cursor',kind..'Touched'
    local turn=nil
    for _=1,n do
        self[cursor]=math.mod(self[cursor] or 0,n)+1
        local g=self.groups[self[cursor]]
        if eligible(g) then turn=g; g[flag]=nil; serve(g); break end
    end
    local from,extra=self[kind..'TouchedCursor'] or 0,0
    for step=1,n do
        if extra>=TUNING.TOUCHED_PER_PASS then break end
        local i=math.mod(from+step-1,n)+1
        local g=self.groups[i]
        if g and g[flag] and not rawequal(g,turn) and eligible(g) then
            g[flag]=nil; self[kind..'TouchedCursor']=i; extra=extra+1; serve(g)
        end
    end
    return extra
end

local PERF_NOOP={Add=function() end,Count=function() end,Now=function() return nil end,Since=function() return nil end}
function Methods:Tick()
    -- v107: section timings. P is the shared TUNING upvalue, so this adds no
    -- new upvalue to the largest prototype in this file.
    local P=TUNING.Perf or PERF_NOOP
    local tickStart=P.Now()
    pruneDepartureHints(GetGameTick())
    pruneIdleDepartures(GetGameTick())
    self.pathBudget=TUNING.PATH_CHECKS_PER_TICK
    local okBridge,errBridge=TUNING.ChainDiagnostics.Pcall(function() self:ApplyBridge() end)
    if not okBridge then WARN('[PSG_ASSEMBLY] bridge_events_failed: ' .. tostring(errBridge)) end
    local autoStart=P.Now()
    self:AutoScanTick()
    P.Add('autoscan',P.Since(autoStart))
    do
        local correctStart=P.Now()
        local okCorrect,errCorrect=TUNING.ChainDiagnostics.Pcall(function() self:CorrectDispatchedTick() end)
        P.Add('dispatch_check',P.Since(correctStart))
        if not okCorrect then WARN('[PSG_ASSEMBLY] dispatch_correction_failed: ' .. tostring(errCorrect)) end
    end
    -- v153: the wave. It only reads and orders when the model says there is a
    -- plan; a refusal is a log line, never a faulted group.
    do
        local okWave,errWave=TUNING.ChainDiagnostics.Pcall(function() self:ExperimentalWaveTick() end)
        if not okWave then WARN('[PSG_ASSEMBLY] experimental_wave_failed: ' .. tostring(errWave)) end
    end
    -- v165: a pinned point lives exactly as long as its unit. Checked on an interval
    -- and in bounded batches, never per tick per point.
    do
        local tickNow=GetGameTick()
        if not self.lastPinCheck or tickNow-self.lastPinCheck>=TUNING.TRAJECTORY_PIN_INTERVAL then
            self.lastPinCheck=tickNow
            local okPin,errPin=TUNING.ChainDiagnostics.Pcall(function() self:TrajectoryPinTick() end)
            if not okPin then WARN('[PSG_ASSEMBLY] trajectory_pin_failed: ' .. tostring(errPin)) end
        end
    end
    -- Rotate first group so bounded native path checks cannot be monopolized
    -- by whichever group happened to be created first.
    local n=size(self.groups)
    if n>0 then
        local start=math.mod(self.pathGroupCursor or 0,n)+1
        self.pathGroupCursor=start
        local groupStart=P.Now()
        -- Never use local wall-clock time to decide whether sim work runs.
        -- Every client visits the same groups in the same deterministic rotation;
        -- Perf measurements below are diagnostic only.
        local served=0
        for step=0,n-1 do
            local index=math.mod(start+step-1,n)+1
            local g=self.groups[index]
            local ok, err = TUNING.ChainDiagnostics.Pcall(function() self:TickGroup(g) end)
            if not ok then self:Fail(g, tostring(err)) end
            served=served+1
        end
        P.Add('groups_scan',P.Since(groupStart))
        P.Count('groups_scan_n',served)
    end
    -- Every group is staged each tick, so a unit gets its cell right after it
    -- leaves the factory. The first group rotates deterministically.
    local stageStart=P.Now()
    for _=1,size(self.groups) do
        self.stageGroupCursor=math.mod(self.stageGroupCursor or 0,size(self.groups))+1
        local g=self.groups[self.stageGroupCursor]
        if g.stageNeeded and (not g.lastStageAttempt or GetGameTick()-g.lastStageAttempt>=TUNING.STAGE_INTERVAL) then
            local ok,err=TUNING.ChainDiagnostics.Pcall(function() self:StageFactoryExit(g) end)
            if not ok then self:Fail(g,tostring(err)) end
        end
    end
    self.stageGroupCursor=math.mod((self.stageGroupCursor or 0)+1,math.max(1,size(self.groups)))
    P.Add('stage',P.Since(stageStart))
    local discoveryStart=P.Now()
    local okHint,errHint=TUNING.ChainDiagnostics.Pcall(function() self:FollowHints() end)
    if not okHint then self.hinted=nil; WARN('[PSG_ASSEMBLY] hint_follow_failed: ' .. tostring(errHint)) end
    self:NoticeChanges()
    local extra=self:ServeGroups('discovery',function(g) return g.enabled and not g.fault end,function(g)
        local before=g.discoveryStatus
        local ok=TUNING.ChainDiagnostics.Pcall(function() self:DiscoverHelpers(g) end)
        if not ok then
            g.discoveryStatus='unavailable'; g.guardSnapshot=nil; g.guardCursor=nil
            if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
        end
        -- More guards than one turn looks at: go on in the next pass.
        if g.discoveryStatus=='scanning' then g.discoveryTouched=true
        elseif g.discoveryStatus~=before then g.productionTouched=true end
    end)
    P.Add('discovery',P.Since(discoveryStart)); P.Count('discovery_extra',extra)
    local productionStart=P.Now()
    extra=self:ServeGroups('production',function(g) return g.production and g.production.enabled end,function(g)
        local ok=TUNING.ChainDiagnostics.Pcall(function() self:ProductionTick(g) end)
        if not ok then g.production.blocked='unknown_result'; g.production.status='unknown_result' end
    end)
    P.Add('production',P.Since(productionStart)); P.Count('production_extra',extra)
    P.Add('tick_total',P.Since(tickStart))
end
-- Explicit group addressing prevents delayed UI operations hitting current[army].
function Methods:FindGroup(army,id,allowLostRoot)
    if type(id)~='number' or id~=math.floor(id) then return nil end
    for _,g in ipairs(self.groups) do
        if g.id==id and g.army==army and g.enabled and (allowLostRoot or rootOwned(g,army)) then return g end
    end
end
function Methods:ClearSquads(g)
    if g.production then g.production.enabled=false; g.production.status='off'; g.production.retired=true end
    g.rallyScan=nil; resetSearchEvidence(g)
    g.plans={}; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    g.nativeObservation=nil
    g.route={}; g.completed=false
    self:UnblockAll(g)
    memberDropped(g,'squads_cleared',size(g.units))
    g.released=g.released+size(g.units); g.units={}
    for _,rec in ipairs(g.factories) do rec.collectPending=false end
    g.revision=(g.revision or 0)+1; g.plansRevision=g.revision; self:Activate(g)
    -- No Issue*, pause, repeat or Guard calls: factory state belongs to player.
    return Msg('squads_cleared')
end
-- A validated observation is still not proof of inheritance/ownership of a
-- candidate's commands. Keep it separate from g.route and all Issue* paths.
function Methods:ObserveLog(g,outcome,why)
    local tick=GetGameTick()
    if g.lastObserveLog and tick-g.lastObserveLog<300 then return end
    g.lastObserveLog=tick
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' army=' .. tostring(g.army)
        .. ' event=native_route_' .. tostring(outcome) .. ' reason=' .. tostring(why))
end
-- v115: the UI's 1 s native sample also carries the root factory's repeat
-- checkbox. Identity and staleness are checked exactly like the route sample;
-- this only records an observation and never issues or cancels anything.
function Methods:ObserveRepeat(g,data)
    if g.fault or not g.root then return nil end
    if type(data.repeatQueue)~='boolean' then return nil end
    local ok,id=TUNING.ChainDiagnostics.Pcall(function() return g.root:GetEntityId() end)
    if not ok or not sameEntityId(data.entityId,id) then return nil end
    local tick=GetGameTick()
    if type(data.observedTick)=='number' and data.observedTick==data.observedTick then
        if data.observedTick<0 or data.observedTick>tick
            or data.observedTick<tick-UI_ROUTE_STALE_TICKS then return nil end
    end
    self:RecordNativeRepeat(g,data.repeatQueue)
    return nil
end
function Methods:ObserveNativeRoute(g,data)
    local function rejectSample(reason,detail)
        local text=diagnosticScalar(reason)
        if detail~=nil then text=text..' '..tostring(detail) end
        self:ObserveLog(g,'rejected',text)
        return nil
    end
    if g.fault then return rejectSample('group_fault') end
    if size(g.plans)==0 then return rejectSample('no_plans') end
    local tick=GetGameTick()
    if self.lastNativeObservation and tick-self.lastNativeObservation<10 then
        return rejectSample('observation_throttled')
    end
    self.lastNativeObservation=tick
    local reject
    if not sameEntityId(data.entityId,g.root:GetEntityId()) then reject='foreign_entity'
    elseif type(data.observedTick)~='number'
        or data.observedTick~=data.observedTick or data.observedTick~=math.floor(data.observedTick)
        or data.observedTick<0 or data.observedTick<tick-UI_ROUTE_STALE_TICKS or data.observedTick>tick then reject='bad_tick'
    end
    if reject then self:ObserveLog(g,'rejected',reject); return nil end
    if g.nativeObservation and data.observedTick<=g.nativeObservation.observedTick then
        self:ObserveLog(g,'rejected','stale_sample'); return nil
    end
    local status=data.status
    if status~='ok' and status~='empty' and status~='unavailable' and status~='overflow' and status~='unsupported' and status~='invalid' then
        return rejectSample('status',diagnosticScalar(status))
    end
    local commands=data.commands
    if type(commands)~='table' then return rejectSample('commands_type',type(commands)) end
    local n=size(commands)
    if n>32 or (status~='ok' and n~=0) or (status=='ok' and n==0) then return rejectSample('command_count',n) end
    local entries=0
    for k in pairs(commands) do
        entries=entries+1
        if entries>32 or type(k)~='number' or k<1 or k>n or k~=math.floor(k) then
            return rejectSample('command_keys','key='..diagnosticScalar(k))
        end
    end
    if entries~=n then return rejectSample('command_keys','sparse') end
    local route={}; local ids={}; local duplicateIds=0
    local started=false; local sawMove=false
    -- v181: the positional Move commands before the route starts. A factory
    -- queue of Moves alone is the rally (the first Move) followed by a route of
    -- Moves (owner decision 2026-12-30); until v180 such a queue was rejected
    -- as move_only and the squads stood at the rally.
    local moves={}
    for i,c in ipairs(commands) do
        if type(c)~='table' then return rejectSample('command_entry',i) end
        local ctype=c.type
        local action
        if ctype=='Patrol' or ctype=='FormPatrol' then action='patrol'
        elseif ctype=='Attack' or ctype=='FormAttack' then action='attack'
        elseif ctype=='AggressiveMove' or ctype=='FormAggressiveMove' then action='aggressiveMove'
        elseif ctype=='Move' or ctype=='FormMove' then action='move'
        end
        if action=='move' then sawMove=true end
        if not action then
            -- Unsupported type (Build, Stop, etc.): skip, do not reject
        elseif c.target or c.Target or c.entityId then
            -- Entity-targeted: skip (cannot reproduce as group order)
        else
            if not started and (action=='patrol' or action=='attack' or action=='aggressiveMove') then
                started=true
            end
            if not started then
                local point=nativeRoutePoint(c.position)
                if point and type(c.ID)=='number' and c.ID==c.ID and c.ID>=0 and c.ID<=2147483647 and c.ID==math.floor(c.ID) then
                    moves[size(moves)+1]={action=action,position=point,commandId=c.ID,nativeType=ctype}
                else moves={} end   -- an unreadable Move: no route of Moves from this sample
            end
            if started then
                if type(c.ID)~='number' or c.ID~=c.ID or c.ID<0 or c.ID>2147483647 or c.ID~=math.floor(c.ID) then
                    return rejectSample('command_id','index='..tostring(i)..' id='..diagnosticScalar(c.ID))
                end
                local point=nativeRoutePoint(c.position)
                if not point then
                    return rejectSample('command_point','index='..tostring(i)..' id='..diagnosticScalar(c.ID))
                end
                -- If native Lua numbers are single precision, adjacent IDs from
                -- higher-numbered command sources can collapse (the native
                -- hypothesis still needs a game log). The ID is diagnostic
                -- metadata, not an order identity here.
                -- Keep every valid point instead of dropping the whole route.
                if ids[c.ID] then duplicateIds=duplicateIds+1 else ids[c.ID]=true end
                table.insert(route,{action=action,position=point,commandId=c.ID,nativeType=ctype})
            end
        end
    end
    -- A validated empty UI sample is ambiguous: the route may have been
    -- cleared or temporarily hidden by the engine. Do not resurrect the old
    -- observation or inherited baseline while it is fresh; wait for a fresh
    -- route instead. A readable nonempty sim route still has priority in Route.
    -- Unavailable/unsupported/overflow are not evidence of an empty queue, and
    -- an 'ok' sample containing only skipped commands is not an empty sample.
    if size(route)==0 and size(moves)>=2 then
        -- Moves only: the first one is the rally, the rest are the route.
        for i=2,size(moves) do
            local c=moves[i]
            if ids[c.commandId] then duplicateIds=duplicateIds+1 else ids[c.commandId]=true end
            table.insert(route,c)
        end
        self:ObserveLog(g,'moves_route','points='..tostring(size(route)))
    end
    if size(route)==0 and status~='empty' then return rejectSample(sawMove and 'move_only' or 'route_empty','commands='..tostring(n)) end
    if status=='empty' and g.routeInherited then
        -- v131: the group has a new main factory, and the sim cannot give it the old
        -- Patrol (E-8). Its empty queue is not the player's wish to stop the squads.
        self:ObserveLog(g,'rejected','route_inherited'); return nil
    end
    g.routeInherited=nil
    g.nativeObservation={status=status,entityId=data.entityId,sourceRevision=g.revision,observedTick=data.observedTick,receivedTick=tick,route=route}
    if status=='ok' then
        g.confirmedRoute=self:Copy(route); g.confirmedKey=rallyKey(g); g.confirmedTick=tick
    elseif status=='empty' then
        g.confirmedRoute=nil; g.confirmedKey=nil; g.lastRoute=nil
        -- v121: a validated empty sample clears the exit-route plant too
        -- (mirror of confirmedRoute): the route really is gone.
        g.exitRoute=nil; g.exitRouteTick=nil; g.exitRouteKey=nil
    end
    g.observeAccepted=(g.observeAccepted or 0)+1
    -- Rejections and accepted samples have separate 300-tick budgets. A
    -- rejected sample must not hide the accepted route's duplicate-ID evidence.
    if not g.lastObserveAcceptLog or tick-g.lastObserveAcceptLog>=300 then
        g.lastObserveAcceptLog=tick
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' army=' .. tostring(g.army) .. ' event=native_route_accepted status=' .. status
            .. ' commands=' .. tostring(n) .. ' route=' .. tostring(size(route))
            .. ' duplicate_ids=' .. tostring(duplicateIds)
            .. ' newTicks=' .. tostring(size(route)-size(g.nativeRouteUsed or {})))
        g.nativeRouteUsed=self:Copy(route)
    end
    -- No configuration revision bump: passive observations cannot conflict with
    -- an independent composition draft or restart production.
    return nil
end
local function revisionConflict(g,action,expected,actual)
    assemblyLog(g,'revision_conflict','action='..diagnosticScalar(action)..' expected='..diagnosticScalar(expected)
        ..' actual='..diagnosticScalar(actual)..' factory='..diagnosticId(g.root))
    return Msg('revision_conflict')
end
function Methods:InfluenceAction(army,action,data)
    local addressed=nil
    if data.groupId~=nil then
        -- Influence remains available from a root-lost tombstone, but an ID
        -- must still name this army's actual group; never fall back to current.
        addressed=self:FindGroup(army,data.groupId,true)
        if not addressed then return Msg('group_unavailable') end
        if data.expectedRevision~=nil and data.expectedRevision~=addressed.revision then
            return revisionConflict(addressed,'influence',data.expectedRevision,addressed.revision)
        end
    end
    if type(data.expectedInfluenceRevision)~='number'
        or data.expectedInfluenceRevision~=(self.influenceRevision or 0) then
        return Msg('influence_revision_conflict')
    end
    local mode
    if action=='influence_cycle' then mode=self:CycleInfluence()
    else
        mode=data.mode
        if not self:SetInfluenceMode(mode) then return Msg('invalid_influence') end
    end
    return Msg('influence_'..mode,{mode=mode,revision=self.influenceRevision,
        groupId=addressed and addressed.id or nil})
end
-- v138: the Control switch has no group address of its own; one mode serves
-- the whole army. A group id, when the panel sends one, still has to name this
-- army's real group and is only used for the answer and the revision check.
function Methods:ControlAction(army,action,data)
    local addressed=nil
    if data.groupId~=nil then
        addressed=self:FindGroup(army,data.groupId,true)
        if not addressed then return Msg('group_unavailable') end
        if data.expectedRevision~=nil and data.expectedRevision~=addressed.revision then
            return revisionConflict(addressed,'control',data.expectedRevision,addressed.revision)
        end
    end
    if type(data.expectedControlRevision)~='number'
        or data.expectedControlRevision~=(self.controlRevision or 0) then
        return Msg('control_revision_conflict')
    end
    local on
    if action=='control_toggle' then on=not self:ControlEnabled()
    else
        -- The panel sends `value`; `enabled` is accepted for direct requests.
        on=data.value
        if on==nil then on=data.enabled end
        if type(on)~='boolean' then return Msg('invalid_control') end
    end
    if not self:SetControl(on) then return Msg('invalid_control') end
    return Msg(on and 'control_on' or 'control_off',{revision=self.controlRevision,
        groupId=addressed and addressed.id or nil})
end
function Methods:Action(army, action, units, point, data)
    data=data or {}
    if type(units) ~= 'table' then return Msg('m06') end
    if type(data)~='table' then return Msg('invalid_plan') end
    -- v141: trajectory actions are army-level, not group-level: they answer
    -- before any group lookup and never need a group id.
    if type(action)=='string' and string.sub(action,1,11)=='trajectory_' then
        return self:TrajectoryAction(army,action,data)
    end
    -- v153: the experimental zone, the take and the wave are army-level too: they
    -- answer before any group lookup and never need a group id.
    if type(action)=='string' and string.sub(action,1,13)=='experimental_' then
        return self:ExperimentalAction(army,action,data)
    end
    if action=='order_hint' then
        self:OrderHint(army,data.ids,data)
        self:HintFactories(army,units)
        return nil
    end
    if action=='influence_cycle' or action=='influence_set' then
        return self:InfluenceAction(army,action,data)
    end
    if action=='control_toggle' or action=='control_set' then
        return self:ControlAction(army,action,data)
    end
    local addressed=nil
    if data.groupId~=nil then
        -- Teardown is safe even after the root dies or changes owner. All
        -- other addressed operations still require the live original owner.
        addressed=self:FindGroup(army,data.groupId,action=='disable' or action=='production_disable' or action=='group_open'
            or action=='assign_root')
        if not addressed then
            if action=='native_route_observe' then return nil end
            local waiting=self:FindGroup(army,data.groupId,true)
            return Msg(waiting and not waiting.root and 'awaiting_action' or 'group_unavailable')
        end
        if data.expectedRevision~=nil and data.expectedRevision~=addressed.revision then
            -- v131: helpers and main factories come and go while a draft is open. That
            -- does not touch the plans, so it is no reason to refuse the save.
            local rebased=(action=='plans_save' or action=='plans_delete') and type(data.expectedRevision)=='number'
                and data.expectedRevision<addressed.revision and data.expectedRevision>=(addressed.plansRevision or 1)
            if not rebased then return revisionConflict(addressed,action,data.expectedRevision,addressed.revision) end
            assemblyLog(addressed,'draft_rebased','from='..tostring(data.expectedRevision)..' to='..tostring(addressed.revision))
        end
    end
    -- The answer to a click must not wait for the group's turn either.
    if action~='native_route_observe' then self:Touch(addressed or self.current[army]) end
    if action=='assign_root' then
        if not addressed then return Msg('group_unavailable') end
        return self:AssignRoot(addressed,size(units)==1 and units[1] or nil)
    end
    if (action=='plans_save' or action=='plans_delete') and data.editorEntityId~=nil then
        if not addressed or size(units)~=1 or not own(units[1],army)
            or not sameEntityId(units[1]:GetEntityId(),data.editorEntityId) then return Msg('editor_selection_mismatch') end
        local binding=self.bindings[units[1]]
        if not binding or binding.group~=addressed or binding.retired
            or not binding.joining and not self:GuardValid(binding) then
            return Msg('editor_selection_mismatch')
        end
    end
    if action=='auto_scan' then
        if type(data.value)~='boolean' then return Msg('invalid_plan') end
        local scan=self:AutoScanState()
        if data.value then self.autoScan={enabled=true,samples=0,cache={},keys={},group=1,index=0}
        else scan.enabled=false; scan.cache={}; scan.keys={} end
        return Msg(data.value and 'auto_scan_started' or 'auto_scan_stopped')
    end
    if action=='native_route_observe' then
        if not addressed then return nil end
        -- v110: a sample that never arrives and a sample silently dropped for a
        -- stale revision looked identical in game_28292578.log (no
        -- native_route_* line at all while every squad sat at reason=no_route).
        local tick=GetGameTick()
        if not addressed.lastObserveRecvLog or tick-addressed.lastObserveRecvLog>=100 then
            addressed.lastObserveRecvLog=tick
            local sent=-1
            if type(data.commands)=='table' then sent=size(data.commands) end
            LOG('[PSG_PLAYTEST] group=' .. tostring(addressed.id) .. ' event=observe_received'
                .. ' status=' .. diagnosticScalar(data.status) .. ' route=' .. tostring(sent)
                .. ' accepted=' .. tostring(data.expectedRevision==addressed.revision)
                .. ' expected=' .. diagnosticScalar(data.expectedRevision)
                .. ' actual=' .. diagnosticScalar(addressed.revision))
        end
        self:ObserveRepeat(addressed,data)
        if data.expectedRevision~=addressed.revision then
            self:ObserveLog(addressed,'rejected','revision_conflict expected='..diagnosticScalar(data.expectedRevision)
                ..' actual='..diagnosticScalar(addressed.revision)..' factory='..diagnosticId(addressed.root))
            return nil
        end
        return self:ObserveNativeRoute(addressed,data)
    end
    if action=='group_open' then
        if not addressed then return Msg('group_unavailable') end
        self.current[army]=addressed; return Msg('opened',{addressed.id})
    end
    if action=='production_enable' or action=='production_disable' then
        if not addressed then return Msg('revision_conflict') end
        if data.expectedRevision==nil then return revisionConflict(addressed,action,data.expectedRevision,addressed.revision) end
        if action=='production_enable' then return self:StartProduction(addressed,data.nativeRepeat,data.resolveLock==true) end
        -- Stop new requests only. Never cancel native orders, but do not let a
        -- stale assembly/queue verdict survive an explicit stop: in
        -- game_28266174 a single candidate_timeout left the group permanently
        -- unable to restart (7x production_unresolved). Locks that guard an
        -- *uncertain native issue* stay; block reasons owned by assembly go.
        if addressed.production then
            addressed.production.enabled=false; addressed.production.status='off'
            -- Assembly verdicts are not uncertain native issues: they describe
            -- candidates that will never assemble, so an explicit stop clears
            -- them. Locks on issued/active/waiting stay, and so do verdicts
            -- about an unknown native result.
            local verdict=addressed.production.blocked
            if verdict=='candidate_timeout' or verdict=='candidate_released' or verdict=='candidate_foreign_release'
                or verdict=='rally_changed' or verdict=='plan_changed'
                or verdict=='build_cancelled' or verdict=='unattributed_build' then
                addressed.production.blocked=nil
            end
        end
        addressed.revision=addressed.revision+1
        return Msg('production_stopped')
    end
    if action=='idle_retry_set' then
        if not addressed then return Msg('revision_conflict') end
        if data.expectedRevision==nil then return revisionConflict(addressed,action,data.expectedRevision,addressed.revision) end
        if not rootOwned(addressed,army) then return Msg('group_unavailable') end
        if addressed.fault then return Msg('fault',{addressed.fault}) end
        if type(data.value)~='boolean' then return Msg('invalid_plan') end
        addressed.retryIdleMoves=data.value
        if not data.value then addressed.stuckExclusions=nil end
        addressed.revision=addressed.revision+1
        return Msg(data.value and 'idle_retry_enabled' or 'idle_retry_disabled')
    end
    if action=='cycle_list' or action=='squads_clear' or action=='sequence_restart' then
        if not addressed then return Msg('revision_conflict') end
        if data.expectedRevision==nil then return revisionConflict(addressed,action,data.expectedRevision,addressed.revision) end
        if action=='squads_clear' then return self:ClearSquads(addressed) end
        if action=='cycle_list' then
            if type(data.value)~='boolean' then return Msg('invalid_plan') end
            addressed.cycleList=data.value; addressed.revision=addressed.revision+1
            return Msg(data.value and 'cycle_enabled' or 'cycle_disabled')
        end
        if not addressed.completed or addressed.fault or size(addressed.plans)==0 then return Msg('restart_unavailable') end
        addressed.completed=false; addressed.paused=false; addressed.planIndex=1; addressed.planRepeat=1
        addressed.revision=addressed.revision+1; self:Activate(addressed)
        return Msg('started')
    end
    if action=='power' then
        if size(units)==1 and own(units[1],army) then
            if not factory(units[1]) then return Msg('m01') end
            local rec=self.bindings[units[1]]
            if not self:FactoryTaken(rec) then return self:Configure(army,units[1]) end
            self.current[army]=rec.group
        elseif size(units)>1 then
            -- v181: several own factories. One of them in a group: that group is
            -- the current one; none: the selection becomes a group.
            local bound=nil
            for _,u in ipairs(units) do
                local rec=own(u,army) and factory(u) and self.bindings[u] or nil
                if self:FactoryTaken(rec) then bound=rec.group; break end
            end
            if bound then self.current[army]=bound
            else return self:ConfigureSelection(army,units) end
        end
        local current=self.current[army]
        if not current or not current.enabled then return Msg('m07') end
        if not current.root then return Msg('awaiting_action') end
        if not rootOwned(current,army) then return Msg('group_unavailable') end
        if current.fault then return Msg('fault',{current.fault}) end
        if current.completed then return Msg('restart_unavailable') end
        current.paused=not current.paused
        return Msg(current.paused and 'paused' or 'started')
    end
    if action=='focus' then
        if size(units)==1 and own(units[1],army) then
            local rec=self.bindings[units[1]]
            if rec and not rec.retired and rec.group.enabled then self.current[army]=rec.group end
        end
        return nil
    end
    if action == 'configure' then
        -- v181: one factory or several of one kind (ConfigureSelection).
        return self:ConfigureSelection(army,units)
    end
    local g = addressed or self.current[army]
    if not g or not g.enabled then return Msg('m08') end
    if action~='disable' and not g.root then return Msg('awaiting_action') end
    if action~='disable' and not rootOwned(g,army) then return Msg('group_unavailable') end
    if action == 'disable' then
        if g.production then g.production.enabled=false; g.production.status='off' end
        self:UnblockAll(g)
        -- If a root upgrade was observed while a native request remains
        -- unresolved, conservatively quarantine its possible successor even
        -- if completion occurs after callbacks become inactive. This records
        -- uncertainty; it does not claim the order actually survived upgrade.
        if unresolvedProductionLock(self.productionLocks[g.root]) then
            local function quarantineSuccessor(candidate)
                if candidate and not self.possibleUpgradeLocks[candidate] then
                    self.possibleUpgradeLocks[candidate]=true
                    assemblyLog(g,'upgrade_successor_quarantine','reason=unresolved_native_request')
                end
            end
            quarantineSuccessor=TUNING.ChainDiagnostics.Wrap('runtime.Action.quarantineSuccessor',quarantineSuccessor)
            local rec=self.bindings[g.root]
            if rec then quarantineSuccessor(rec.upgradePending) end
            for _,up in ipairs(g.pendingFactoryUpgrades or {}) do
                if rawequal(up.old,g.root) then quarantineSuccessor(up.new) end
            end
        end
        g.enabled=false; memberDropped(g,'disabled',size(g.units)); g.units={}; g.nativeObservation=nil; g.rallyScan=nil
        resetSearchEvidence(g); unregisterIdleGroup(g)
        g.pendingFactoryUpgrades=nil; g.grid=nil
        for _,rec in ipairs(g.factories) do
            -- Keep the native watch for reuse, but do not let it keep an
            -- entire retired group alive. Do not drop productionLocks: they
            -- protect against duplicate issues after re-enrolment.
            if rawequal(rec.group,g) then
                rec.retired=true; rec.group=self.retiredGroup; rec.standby=nil; rec.joining=nil
                rec.pending=nil; rec.collectPending=nil
                rec.upgradePending=nil; rec.upgradeWaiting=nil; rec.upgradeOrderObserved=nil
            end
        end
        g.factories={}
        for i=size(self.groups),1,-1 do if rawequal(self.groups[i],g) then table.remove(self.groups,i) end end
        retireDeadQuietLedger(self,g.root)
        if rawequal(self.current[army],g) and not rootOwned(g,army) then self.current[army]=nil end
        return Msg('m09')
    end
    if action=='repair' then
        for _,rec in ipairs(g.factories) do
            if not rec.joining and not self:GuardValid(rec) then return Msg(rawequal(rec.object,g.root) and 'root_connection' or 'assistant_connection',{rec.object:GetEntityId(),g.root:GetEntityId()}) end
        end
        g.fault=nil; g.faultFactory=nil; g.faultRoot=nil; g.guardCheckReason=nil; g.paused=false
        for _,rec in ipairs(g.factories) do rec.pending=nil end
        return Msg('connection_restored')
    elseif action=='plans_delete' then
        -- This is an explicit deletion, not an empty saved composition.
        if type(data.plans)~='table' then return Msg('invalid_plan') end
        if size(data.plans)>0 then return self:SavePlans(g,data.plans,true) end
        g.plans={}; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1; g.plansRevision=g.revision
        self:UnblockAll(g)
        memberDropped(g,'plans_deleted',size(g.units))
        g.released=g.released+size(g.units); g.units={}; g.rallyScan=nil; resetSearchEvidence(g); self:Activate(g)
        return Msg('plans_deleted')
    end
    if g.fault then return Msg('fault',{g.fault}) end
    if action=='plans_save' then return self:SavePlans(g,data.plans,data.immediate==true)
    elseif action=='queue_read' then
        local items=candidate(queue(g.root))
        if not items then return Msg('m03') end
        local plans=self:Copy(g.pendingPlans or g.plans)
        local index=tonumber(data.index) or 1
        if index<1 or index>size(plans)+1 or index~=math.floor(index) then return Msg('invalid_plan') end
        plans[index]={items=items,repeats=1,formation=g.formation}
        return self:SavePlans(g,plans)
    elseif action=='route_delete' then
        local route=g.route
        if type(data.index)=='number' and data.index>=1 and data.index<=size(route) and data.index==math.floor(data.index) then table.remove(route,data.index) end
        return Msg('m24')
    elseif action == 'toggle' then
        if g.completed then return Msg('restart_unavailable') end
        g.paused=not g.paused
        return Msg(g.paused and 'paused' or 'started')
    elseif action == 'bind' then
        if size(units)==0 then return Msg('m12') end
        -- Preflight all selections; including the root is harmless, while
        -- already-connected assistants are idempotent. Never issue Guard.
        local additions, already, seenFactories={},0,{}
        for _, f in ipairs(units) do
            if seenFactories[f] then return Msg('m13') end
            seenFactories[f]=true
            if not own(f,army) or not factory(f) then
                return Msg('m14')
            end
            if not rawequal(f,g.root) then
                local bound=self:FactoryTaken(self.bindings[f]) and self.bindings[f] or nil
                if bound and bound.group~=g then
                    return Msg('m15')
                end
                if not rawequal(f:GetGuardedUnit(),g.root) then
                    return Msg('m16')
                end
                if bound then already=already+1
                else table.insert(additions,f) end
            end
        end
        if size(additions)==0 and already==0 then
            return Msg('m17')
        end
        for _, f in ipairs(additions) do
            local ok, why = self:Install(g,f)
            if not ok then error(why) end
        end
        return Msg('bound',{size(additions),already})
    elseif action == 'rally' or action == 'move' or action == 'patrol' then
        local p=checkedPoint(point)
        if not p then return Msg('m19') end
        if action=='rally' then
            -- The squad keeps its members and moves to the new rally.
            -- Native factory rally only: no extra Move to produced units.
            IssueClearFactoryCommands({g.root})
            IssueFactoryRallyPoint({g.root},p)
            g.nativeRally=self:Copy(p); g.nativeCandidate=nil; g.nativeSamples=0
            self:MoveAssembly(g,p,'factory_rally_set')
        else
            local route=g.route
            if data.plan then
                local plans=g.pendingPlans or g.plans
                local plan=plans[data.plan]
                if not plan then return Msg('invalid_plan') end
                plan.route=plan.route or {}; route=plan.route
            end
            if size(route)>=32 then return Msg('m21') end
            if action=='move' then
                for _,step in ipairs(route) do if step.action=='patrol' then return Msg('m22') end end
            end
            table.insert(route,{action=action,position=p})
        end
        return Msg('point_set',{action,p[1],p[3]})
    elseif action == 'clear' then
        g.route={}; return Msg('m24')
    elseif action == 'formation' then
        g.formation = data.value=='AttackFormation' and 'AttackFormation' or data.value=='GrowthFormation' and 'GrowthFormation' or (g.formation=='GrowthFormation' and 'AttackFormation' or 'GrowthFormation')
        local plans=g.pendingPlans or g.plans
        if plans[g.planIndex] then plans[g.planIndex].formation=g.formation end
        return Msg('formation_set',{g.formation})
    elseif action == 'release' or action == 'release_move' then
        local p=nil
        if action=='release_move' then
            p=checkedPoint(point)
            if not p then return Msg('m26') end
        end
        if size(units)==0 then return Msg('m27') end
        local selected, tracked={},{}
        for _, e in ipairs(g.units) do tracked[e.object]=true end
        for _, u in ipairs(units) do
            if not own(u,army) or not tracked[u] or selected[u] then return Msg('m28') end
            selected[u]=true
        end
        local kept={}
        for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
        setUnits(g,kept,'manual_release'); g.released=g.released+size(units)
        if size(kept)==0 then g.rallyScan=nil; g.stuckExclusions=nil; g.ringReleases=nil end
        if action=='release_move' then
            -- The user explicitly requested replacing these selected units'
            -- orders. Retire before either call; never retry partial success.
            IssueClearCommands(units)
            IssueMove(units,p)
            return Msg('m29')
        end
        -- Do not clear the native rally order. The player can now give any stock order;
        -- these objects will never be reclaimed by this runtime.
        return Msg('released',{size(units)})
    end
    return Msg('m30')
end
-- v178: the held squads of a group that already went ahead to the experimental.
local function waveForwardedCount(g)
    local n=0
    for _,batch in ipairs(g.waveSquads or {}) do
        if batch.forward then n=n+1 end
    end
    return n
end
function Methods:Metrics(g)
    local metrics={}; metrics.radius=self:Radius(g)
    metrics.total=0; metrics.arrived=0; metrics.ready=0; metrics.missing={}; metrics.waitTicks=0; metrics.tracked=size(g.units); metrics.pool={}
    -- v177: the squads held for the wave are counted apart from the squad forming.
    metrics.waveSquads=size(g.waveSquads or {}); metrics.waveHeld=0
    -- v178: and how many of those squads already went ahead to the experimental.
    metrics.waveForwarded=waveForwardedCount(g)
    for _,t in ipairs(g.template) do metrics.total=metrics.total+t.count end
    for _,e in ipairs(g.units) do
        if e.wave then metrics.waveHeld=metrics.waveHeld+1 end
    end
    for _,e in ipairs(g.units) do
        if not e.wave then
            metrics.waitTicks=math.max(metrics.waitTicks,GetGameTick()-e.tick)
            local pool=metrics.pool[e.blueprint] or {tracked=0,arrived=0,required=g.required[e.blueprint] or 0}
            metrics.pool[e.blueprint]=pool; pool.tracked=pool.tracked+1
            -- Held near the factory is not arrival. Only the same staged
            -- observation used by dispatch is counted; it still does not prove
            -- a visual formation or distinguish a Stop near the target.
            if e.phase=='held' and e.staged and g.rally then
                metrics.arrived=metrics.arrived+1; pool.arrived=pool.arrived+1
            elseif not e.commanded and e.departed and g.rally then
                -- A surplus may already be at rally without being taken over.
                -- Count this observation in the total, not in the ready quota;
                -- in particular do not clear its queue merely to count it. An
                -- empty queue near rally cannot distinguish arrival from Stop.
                local ok,observed=TUNING.ChainDiagnostics.Pcall(function()
                    return own(e.object,g.army) and size(queue(e.object))==0
                        and distance(position(e.object),factoryRally(g,e.producer))<=25
                end)
                if ok and observed then metrics.arrived=metrics.arrived+1 end
            end
        end
    end
    -- Shown in the panel: cells that found no room in the square, and planes
    -- that stayed inside a carrier and need the player's own unload.
    metrics.outsideSquare=g.grid and g.grid.outside or 0
    metrics.carrierWait=0
    for _,e in ipairs(g.units) do if e.carrierHint then metrics.carrierWait=metrics.carrierWait+1 end end
    metrics.missing={}; metrics.items={}
    for _,t in ipairs(g.template) do
        local pool=metrics.pool[t.blueprint] or {tracked=0,arrived=0}
        metrics.ready=metrics.ready+math.min(pool.arrived,t.count)
        if pool.arrived<t.count then table.insert(metrics.missing,{blueprint=t.blueprint,count=t.count-pool.arrived}) end
        table.insert(metrics.items,{blueprint=t.blueprint,count=pool.tracked,required=t.count,ready=pool.arrived})
    end
    metrics.reason=g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or not g.rally and 'no_rally' or size(g.template)==0 and 'step_template' or size(self:Route(g))==0 and 'no_route' or metrics.ready<metrics.total and 'waiting_units' or 'dispatch_ready'
    return metrics
end
-- v131, map. Places of the squad as one flat list: x, y, z, width, state for each place;
-- state 0 is free, 1 has a unit on its way, 2 has the unit standing on it. A flat list of
-- numbers costs the Sync much less than a table per place. Places with no room of their own
-- (forced) share the rally point and are not drawn.
function Methods:MapPlaces(g)
    local grid=g.grid
    if not grid or grid.stale or not g.rally then return nil end
    local out,n,hidden={},0,0
    for _,s in ipairs(grid.slots) do
        if s.forced then hidden=hidden+1
        elseif n>=TUNING.MAP_PLACES then hidden=hidden+1
        else
            if s.mapX~=s.x or s.mapZ~=s.z then
                local point=checkedPoint({s.x,0,s.z})
                s.mapX=s.x; s.mapZ=s.z; s.mapY=point and point[2] or g.rally[2]
            end
            local e=s.entry
            n=n+1
            for _,value in ipairs({s.x,s.mapY,s.z,s.width,not e and 0 or e.staged==true and 2 or 1}) do
                table.insert(out,value)
            end
        end
    end
    if hidden>0 and g.mapHidden~=hidden then
        assemblyLog(g,'map_places','shown='..tostring(n)..' hidden='..tostring(hidden)..' limit='..tostring(TUNING.MAP_PLACES))
    end
    g.mapHidden=hidden
    return n>0 and out or nil
end
-- Rally point and pick-up circle of a group row. The circle is centred on the rally. Its
-- radius goes in steps of 3, otherwise every searching group would republish the whole
-- payload each second; the panel moves smoothly between the steps.
function Methods:MapRally(g,row,includeRoutes)
    if not g.rally then return row end
    row.rally={g.rally[1],g.rally[2],g.rally[3]}
    local scan=g.rallyScan
    if scan and type(scan.radius)=='number' then
        local step=3
        row.circle=scan.status=='searching' and math.floor(scan.radius/step)*step or scan.radius
        row.circle=math.max(RALLY_SCAN_BASE_RADIUS,row.circle)
        row.search=scan.status
    end
    -- The ordinary group row stays cheap and contains no route. A publisher
    -- opts in explicitly; route reading is isolated so a bad optional snapshot
    -- cannot turn the whole status payload into status_unavailable.
    if includeRoutes and g.enabled then
        local ok,route=D.Pcall(function() return self:Route(g) end)
        if ok and type(route)=='table' then
            row.route={}
            for _,r in ipairs(route) do
                if type(r)=='table' and type(r.position)=='table'
                    and type(r.position[1])=='number' and type(r.position[2])=='number' and type(r.position[3])=='number' then
                    table.insert(row.route,{action=r.action,position={r.position[1],r.position[2],r.position[3]}})
                end
            end
        else
            local tick=GetGameTick()
            if not g.lastMapRouteLog or tick-g.lastMapRouteLog>=300 then
                g.lastMapRouteLog=tick
                assemblyLog(g,'map_route_unavailable','army='..tostring(g.army)..' reason='..tostring(ok and 'invalid_route' or route))
            end
        end
    end
    return row
end
-- Army-level trajectory and experimental data is independent of the selected
-- factory.  Attach it to every snapshot, including `state='none'` and tombstones;
-- otherwise the UI keeps a stale revision and refuses the next point or zone edit.
local function addArmySnapshot(self,out)
    -- v141: the trajectory model is army-level and travels with every snapshot,
    -- including when a group is in fault: the panel shows it on its own tab.
    self:ScanExperimentals()
    out.experimentals=self:ExperimentalList()
    -- v153: the zone the player drew and the counter of the wave: how many
    -- experimentals are identified, how many squads they take and how many are
    -- already in a plan. Plain numbers only, like the registry itself.
    out.experimentalZone=self:ExperimentalZoneSnapshot()
    do
        -- v175: one plan for the panel and the tick alike, so the panel's word
        -- (`squads_forming` with its counts) is the one the wave waits on.
        local plan,reason,qualified,forming,candidates,progress=self:ExperimentalWavePlan()
        local counter
        if type(EXPERIMENTAL.Counter)=='function' then
            counter=EXPERIMENTAL.Counter(qualified,plan,self:ExperimentalZone().take)
        else
            counter={identified=table.getn(qualified),leaders=plan and table.getn(plan.leaders) or 0,
                squads=plan and table.getn(plan.squads) or 0,take=self:ExperimentalZone().take,max=3}
        end
        counter.reason=reason
        counter.ready=table.getn(candidates or {})
        -- v177: the squads standing held for the wave, of how many it takes, for
        -- which type of leader, and whether the match is a mixture.  While the
        -- wave waits, "squads" is what is held, not a plan that is not there.
        counter.held=progress and progress.held or 0
        counter.kind=progress and progress.kind or nil
        counter.mixed=progress~=nil and progress.mixed==true
        -- v178: how many of the held squads already went ahead to the experimental.
        counter.forwarded=progress and progress.forwarded or 0
        if not plan then counter.squads=counter.held end
        counter.forming={}
        for _,item in ipairs(forming or {}) do
            counter.forming[table.getn(counter.forming)+1]={id=item.id,ready=item.ready,total=item.total}
        end
        out.experimentalMerges=self:ExperimentalMergeSnapshot()
        out.sacu=self:SacuSnapshot()
        do
            -- v155: the picker, plus what is picked when the panel has no choice.
            local list,best=self:ExperimentalSuggest()
            local rows={}
            for _,item in ipairs(list) do
                rows[table.getn(rows)+1]={id=item.id,kind=item.kind,
                    squads={item.squads[1],item.squads[2]},
                    distance={item.distance[1] or 0,item.distance[2] or 0},
                    fits=item.fits==true,idle=item.idle==true}
            end
            local _,_,_,_,spare=self:ExperimentalSuggest()
            -- v157: the wait, so the panel can say "ждём отряд #N (тир 3)".
            local wait=self:ExperimentalWait(best)
            out.experimentalSuggest={list=rows,pick=best and best.id or nil,
                kind=best and best.kind or nil,spare=spare or {},
                wait=wait}
        end
        counter.merged=table.getn(out.experimentalMerges)
        counter.formation=plan and plan.formation or self:ExperimentalZone().formation
        out.experimentalWave=counter
    end
    local trajectory=self:TrajectorySnapshot()
    for _,group in ipairs(self.groups or {}) do
        if group.trajectoryUnfit then
            out.trajectoryUnfit={groupId=group.id,trajectoryId=group.trajectoryUnfit.trajectoryId,
                point=group.trajectoryUnfit.point,revision=group.trajectoryUnfit.revision,
                reason=group.trajectoryUnfit.reason}
        end
    end
    out.trajectoryOn=trajectory.on
    out.trajectoryRevision=trajectory.revision
    out.trajectories=trajectory.list
    return out
end

function Methods:Snapshot(army,groupId)
    local g=self.current[army]
    if groupId~=nil then g=self:FindGroup(army,groupId,true) end
    local scan=self:AutoScanState()
    local scanStatus=not scan.enabled and 'off' or scan.exhausted and 'limit' or 'on'
    if not g then
        local out={state='none',step='step_configure',route={},items={},autoScan=scanStatus,
        influenceMode=self:InfluenceMode(),influenceRevision=self.influenceRevision or 0,controlOn=self:ControlEnabled(),controlRevision=self.controlRevision or 0}
        return addArmySnapshot(self,out) end
    local rootOK,rootReason,rootDetail=rootOwned(g,army)
    if g.enabled and not rootOK then
        -- Read-only tombstone; root check failure may be temporary and is not
        -- proof of destruction. Preserve actual production configuration and
        -- any prior fault separately instead of inventing an off state.
        local p=g.production
        local awaiting=self:AwaitingInfo(g)
        local tombstone={id=g.id,revision=g.revision,tick=GetGameTick(),rootLost=true,
            influenceMode=self:InfluenceMode(),influenceRevision=self.influenceRevision or 0,controlOn=self:ControlEnabled(),controlRevision=self.controlRevision or 0,
            reserveWaiting=self:InfluenceReserveWaiting(g),
            rootCheckReason=rootReason,rootCheckDetail=rootDetail,
            state='fault',step='step_fault',fault=g.fault or 'root_unavailable',
            entityId=0,root={0,0,0},height=7,autoScan=scanStatus,
            route={},sharedRoute={},items={},catalogue={},plans={},
            factories=0,sent=g.sent,released=g.released,skipped=g.skipped,
            production=p and {enabled=p.enabled==true,status=p.blocked or p.status,issuedCalls=p.issuedCalls}
                or {enabled=false,status='off'},diagnosticUnits={},
            retryIdleMoves=g.retryIdleMoves==true,cycleList=g.cycleList~=false,
            nativeRoute={status='waiting',route={},canIntercept=false}}
        if awaiting then
            -- v131: the group waits for its factory. Its plans and squad are still there.
            tombstone.awaiting=awaiting; tombstone.state='waiting'; tombstone.step='step_awaiting'; tombstone.fault=nil
            tombstone.plans=self:Copy(g.pendingPlans or g.plans); tombstone.pending=g.pendingPlans~=nil
            tombstone.planIndex=g.planIndex; tombstone.planRepeat=g.planRepeat; tombstone.formation=g.formation
            for key,value in pairs(self:Metrics(g)) do tombstone[key]=value end
            tombstone.reason='step_awaiting'
            if g.rally then tombstone.rally={g.rally[1],g.rally[2],g.rally[3]} end
            tombstone.places=self:MapPlaces(g)
            for _,r in ipairs(self:Route(g) or {}) do
                table.insert(tombstone.route,{action=r.action,position={r.position[1],r.position[2],r.position[3]}})
            end
        end
        return addArmySnapshot(self,tombstone)
    end
    local step='step_running'
    if not g.enabled then step='step_configure'
    elseif g.fault then step='step_fault'
    elseif not g.rally then step='step_rally'
    elseif size(g.template)==0 then step='step_template'
    elseif size(self:Route(g))==0 then step='step_route'
    elseif g.paused then step='step_start' end
    local out={id=g.id,tick=GetGameTick(),autoScan=scanStatus,state=not g.enabled and 'off' or g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or 'running',
        discoveryStatus=g.discoveryStatus or 'waiting',
        production=g.production and {enabled=g.production.enabled,status=(g.production.enabled and upgradeQuarantined(self,g)) and 'upgrade_quarantine' or g.production.blocked or g.production.status,issuedCalls=g.production.issuedCalls} or {enabled=false,status='off'},
        fill=self:FillInfo(g),
        revision=g.revision,cycleList=g.cycleList~=false,retryIdleMoves=g.retryIdleMoves==true,completed=g.completed==true,
        influenceMode=self:InfluenceMode(),influenceRevision=self.influenceRevision or 0,controlOn=self:ControlEnabled(),controlRevision=self.controlRevision or 0,
        reserveCheckPending=g.reserveCheckPending==true,influenceReserveGeneration=g.influenceReserveGeneration or 0,
        reserveWaiting=self:InfluenceReserveWaiting(g),
        step=step, fault=g.fault, faultFactory=g.faultFactory, faultRoot=g.faultRoot, guardCheckReason=g.guardCheckReason, factories=size(g.factories),sent=g.sent,released=g.released,skipped=g.skipped,
        formation=g.formation,radius=self:Radius(g),route={},items={},rally=nil,waiting_exit=0,waiting_distance=0}
    out.nativeRoute={status='waiting',route={},canIntercept=false}
    if g.nativeObservation then
        out.nativeRoute=self:Copy(g.nativeObservation)
        out.nativeRoute.canIntercept=false
        if GetGameTick()-g.nativeObservation.observedTick>30 then out.nativeRoute.status='stale_observed' end
    end
    out.diagnosticUnits={}
    for _,e in ipairs(g.units) do
        local ok,id=TUNING.ChainDiagnostics.Pcall(function()
            if own(e.object,g.army) then return e.object:GetEntityId() end
        end)
        if ok and entityNumber(id)~=nil then
            table.insert(out.diagnosticUnits,{entityId=id,phase=e.phase})
            if size(out.diagnosticUnits)>=8 then break end
        end
    end
    out.sharedRoute=self:Copy(g.route)
    -- Search observations are diagnostic only; they do not imply readiness or
    -- permission to command a unit found away from the rally.
    if g.rallyScan then out.rallySearch=self:Copy(g.rallyScan) end
    out.plans=self:Copy(g.pendingPlans or g.plans); out.pending=g.pendingPlans~=nil
    out.planIndex=g.planIndex; out.planRepeat=g.planRepeat
    out.catalogue=own(g.root,g.army) and self:Catalogue(g) or {}; out.future=self:Future(g); out.root=own(g.root,g.army) and position(g.root) or {0,0,0}
    -- Guard g.root: after factory_lifecycle_changed the C object may be
    -- destroyed even though the group still exists. GetEntityId/GetBlueprint
    -- throw 'Game object has been destroyed' on a dead handle, which took down
    -- every status snapshot (game_28269179). own() checks Dead, but the engine
    -- can destroy the handle before Dead propagates; wrap in pcall.
    local okEid, eid = TUNING.ChainDiagnostics.Pcall(function() return g.root:GetEntityId() end)
    out.entityId = okEid and eid or 0
    local okBp, bp = TUNING.ChainDiagnostics.Pcall(function() return g.root:GetBlueprint() end)
    out.height = (okBp and bp and bp.SizeY or 5) + 2
    local metrics=self:Metrics(g)
    for key,value in pairs(metrics) do out[key]=value end
    if g.enabled then
        if g.rally then out.rally={g.rally[1],g.rally[2],g.rally[3]} end
        out.places=self:MapPlaces(g)
        -- E-45: a call inside ipairs() is parenthesised to one value.
        for _,r in ipairs((self:Route(g))) do table.insert(out.route,{action=r.action,position={r.position[1],r.position[2],r.position[3]}}) end
    end
    out.queueDiff=false
    if own(g.root,g.army) and size(g.plans)==1 then
        local live=candidate(queue(g.root))
        if live then
            out.queueDiff=size(live)~=size(g.template)
            for _,item in ipairs(live) do if g.required[item.blueprint]~=item.count then out.queueDiff=true end end
        end
    end
    out.reason=metrics.reason
    return addArmySnapshot(self,out)
end
function Methods:Groups(army,includeRoutes)
    local out={}
    for _,g in ipairs(self.groups) do
        local rootOK,rootReason,rootDetail
        if g.army==army and g.enabled then rootOK,rootReason,rootDetail=rootOwned(g,army) end
        if g.army==army and g.enabled and not rootOK then
            local identity=g.rootIdentity or {}
            local awaiting=self:AwaitingInfo(g)
            table.insert(out,self:MapRally(g,{id=g.id,revision=g.revision,rootLost=true,status=awaiting and 'waiting' or 'fault',
                awaiting=awaiting,completed=g.completed==true,
                influenceMode=self:InfluenceMode(),influenceRevision=self.influenceRevision or 0,controlOn=self:ControlEnabled(),controlRevision=self.controlRevision or 0,
                reserveWaiting=self:InfluenceReserveWaiting(g),
                rootCheckReason=rootReason,rootCheckDetail=rootDetail,
                rootEntityId=identity.id or 0,rootBlueprintId=identity.blueprint or '',
                rootTier=identity.tier or '?',factories={},assistants=0,
                squads=size(g.pendingPlans or g.plans),sent=g.sent},includeRoutes))
        elseif g.army==army and g.enabled and rootOK then
            local factories={}
            for _,rec in ipairs(g.factories) do
                if own(rec.object,army) then
                    local bp=rec.object:GetBlueprint(); local hash=bp.CategoriesHash or {}
                    table.insert(factories,{entityId=rec.object:GetEntityId(),blueprintId=bp.BlueprintId,
                        role=rawequal(rec.object,g.root) and 'root' or 'assistant',
                        connected=self:GuardValid(rec),
                        tier=hash.EXPERIMENTAL and 'EXP' or hash.TECH3 and 'T3' or hash.TECH2 and 'T2' or 'T1',
                        kind=hash.AIR and 'air' or hash.NAVAL and 'naval' or 'land'})
                end
            end
            -- [DESYNC-FIX Z9][ИНВАРИАНТ] Сортировка по числу EntityId, а не по
            -- tostring(объекта): адрес у клиентов разный, EntityId -- один.
            -- НЕ заменять ключ на tostring(rec.object). См. REPORT.md §4.5.
            table.sort(factories,function(a,b)
                local x,y=entityNumber(a.entityId),entityNumber(b.entityId)
                -- Unknown IDs must not crash the manager snapshot. Put them
                -- last; UI resolution rejects them instead of selecting a unit.
                if x==nil then return false end
                if y==nil then return true end
                return x<y
            end)
            local okEid, eid = TUNING.ChainDiagnostics.Pcall(function() return g.root:GetEntityId() end)
            local okBp, bp = TUNING.ChainDiagnostics.Pcall(function() return g.root:GetBlueprint() end)
            if not okEid or not okBp or not bp then
                -- Root handle destroyed before Dead propagated; skip this group
                -- so the UI does not receive a stale entry that crashes it.
            else
                local hash = bp.CategoriesHash or {}
                table.insert(out,self:MapRally(g,{id=g.id,revision=g.revision,rootEntityId=eid,
                    influenceMode=self:InfluenceMode(),influenceRevision=self.influenceRevision or 0,controlOn=self:ControlEnabled(),controlRevision=self.controlRevision or 0,
                    reserveCheckPending=g.reserveCheckPending==true,reserveWaiting=self:InfluenceReserveWaiting(g),
                    rootBlueprintId=bp.BlueprintId,factories=factories,
                rootTier=hash.EXPERIMENTAL and 'EXP'
                    or hash.TECH3 and 'T3'
                    or hash.TECH2 and 'T2' or 'T1',
                discoveryStatus=g.discoveryStatus or 'waiting',
                fault=g.fault, faultFactory=g.faultFactory, faultRoot=g.faultRoot, guardCheckReason=g.guardCheckReason,
                assistants=math.max(0,size(factories)-1),squads=size(g.pendingPlans or g.plans),
                cycleList=g.cycleList~=false,completed=g.completed==true,
                status=g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or 'running',
                fill=self:FillInfo(g),
                -- v177: the full squads standing at the rally for the wave.
                waveSquads=size(g.waveSquads or {}),
                -- v178: of them, the squads already sent ahead to the experimental.
                waveForwarded=waveForwardedCount(g),
                planIndex=g.planIndex,planRepeat=g.planRepeat,sent=g.sent},includeRoutes))
            end
        end
    end
    return out
end
function Methods:Counters(army)
    local counters={}
    for _,g in ipairs(self.groups) do
        if g.army==army and g.enabled and rootOwned(g,army) then
            local okEid, eid = TUNING.ChainDiagnostics.Pcall(function() return g.root:GetEntityId() end)
            local okBp, bp = TUNING.ChainDiagnostics.Pcall(function() return g.root:GetBlueprint() end)
            if not okEid or not okBp or not bp then
                -- Root handle destroyed before Dead propagated; skip silently.
            else
            local s=self:Metrics(g)
            s.id=g.id; s.entityId=eid
            local okPos, pos = TUNING.ChainDiagnostics.Pcall(function() return position(g.root) end)
            s.root = okPos and pos or {0,0,0}
            s.height=(bp.SizeY or 5)+2; s.planIndex=g.planIndex
            table.insert(counters,{id=s.id,entityId=s.entityId,root=s.root,height=s.height,arrived=s.arrived,total=s.total,planIndex=s.planIndex,reason=s.reason})
            if not g.lastCounter or GetGameTick()-g.lastCounter>=100 then
                g.lastCounter=GetGameTick()
                LOG('[PSG_PLAYTEST] group=' .. g.id .. ' army=' .. g.army .. ' count=' .. s.arrived .. '/' .. s.total .. ' ready=' .. s.ready .. ' tracked=' .. size(g.units) .. ' reason=' .. s.reason .. ' template=' .. g.planIndex .. ' waiting_ticks=' .. s.waitTicks)
                -- Production state must be visible: a silent stall here was
                -- invisible for two playtests in a row.
                if g.production and g.production.enabled then
                    local p = g.production
                    local issues = {}
                    for bp, n in pairs(p.issued) do if n > 0 then table.insert(issues, bp .. '=' .. tostring(n)) end end
                    -- v116: show the handleless portion of the ledger that is
                    -- still waiting for its first observed start (E-11), so a
                    -- reconciliation gap is visible instead of implied.
                    local handleless = {}
                    for bp, n in pairs(p.handlelessPending or {}) do
                        if n > 0 then table.insert(handleless, bp .. '=' .. tostring(n)) end
                    end
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' production status=' .. tostring(p.status)
                        .. ' blocked=' .. tostring(p.blocked)
                        .. ' issued={' .. table.concat(issues, ',') .. '}'
                        .. ' handleless={' .. table.concat(handleless, ',') .. '}'
                        .. ' waiting=' .. tostring(p.waiting ~= nil) .. ' handles=' .. handleCount(p)
                        .. ' sent=' .. tostring(g.sent) .. ' planRepeat=' .. tostring(g.planRepeat))
                else
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' production status=off')
                end
                for bp,item in pairs(s.pool) do
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' blueprint=' .. bp .. ' tracked=' .. item.tracked .. ' arrived=' .. item.arrived .. ' required=' .. item.required .. ' missing=' .. math.max(0,item.required-item.arrived))
                end
                -- v111: `missing` is the deficit against arrived units, not a
                -- blueprint the factory cannot build; say so, and say whether
                -- the factory can build it at all.
                for _,item in ipairs(s.missing) do
                    local canBuild='unknown'
                    D.Pcall(function() canBuild=tostring(g.root and self:Buildable(g,item.blueprint) and true or false) end)
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' missing_blueprint=' .. item.blueprint
                        .. ' count=' .. item.count .. ' meaning=deficit_vs_arrived canBuild=' .. canBuild)
                end
            end
            end
        end
    end
    return counters
end
-- Explicit chain allowlist.  These assignments intentionally happen after all
-- definitions: closures see the wrapped local, while pure arithmetic, logging,
-- copy/scalar helpers and presentation snapshots remain unwrapped.  Reassign
-- the three early exposed references as well, so no caller retains a raw function.
resetSearchEvidence=D.Wrap('runtime.resetSearchEvidence',resetSearchEvidence)
recordSearchStart=D.Wrap('runtime.recordSearchStart',recordSearchStart)
recordSearchCompletion=D.Wrap('runtime.recordSearchCompletion',recordSearchCompletion)
entityNumber=D.Wrap('runtime.entityNumber',entityNumber)
sameEntityId=D.Wrap('runtime.sameEntityId',sameEntityId)
own=D.Wrap('runtime.own',own)
productionObjectLost=D.Wrap('runtime.productionObjectLost',productionObjectLost)
rootOwned=D.Wrap('runtime.rootOwned',rootOwned)
rememberRoot=D.Wrap('runtime.rememberRoot',rememberRoot)
factory=D.Wrap('runtime.factory',factory)
automaticProducer=D.Wrap('runtime.automaticProducer',automaticProducer)
mobile=D.Wrap('runtime.mobile',mobile)
position=D.Wrap('runtime.position',position)
unitIdle=D.Wrap('runtime.unitIdle',unitIdle)
queue=D.Wrap('runtime.queue',queue)
captureBaseline=D.Wrap('runtime.captureBaseline',captureBaseline)
queueClean=D.Wrap('runtime.queueClean',queueClean)
sameCommand=D.Wrap('runtime.sameCommand',sameCommand)
queueIsOurMove=D.Wrap('runtime.queueIsOurMove',queueIsOurMove)
isOurNudgeMove=D.Wrap('runtime.isOurNudgeMove',isOurNudgeMove)
playerOverride=D.Wrap('runtime.playerOverride',playerOverride)
queueHead=D.Wrap('runtime.queueHead',queueHead)
setBlocked=D.Wrap('runtime.setBlocked',setBlocked)
candidate=D.Wrap('runtime.candidate',candidate)
checkedPoint=D.Wrap('runtime.checkedPoint',checkedPoint)
nativeRoutePoint=D.Wrap('runtime.nativeRoutePoint',nativeRoutePoint)
pruneDepartureHints=D.Wrap('runtime.pruneDepartureHints',pruneDepartureHints)
rememberDepartures=D.Wrap('runtime.rememberDepartures',rememberDepartures)
effectiveRally=D.Wrap('runtime.effectiveRally',effectiveRally)
rallyKey=D.Wrap('runtime.rallyKey',rallyKey)
factoryRally=D.Wrap('runtime.factoryRally',factoryRally)
setUnits=D.Wrap('runtime.setUnits',setUnits)
retireDeadQuietLedger=D.Wrap('runtime.retireDeadQuietLedger',retireDeadQuietLedger)
routeFromQueue=D.Wrap('runtime.routeFromQueue',routeFromQueue)
idleSessionOkay=D.Wrap('runtime.idleSessionOkay',idleSessionOkay)
registerIdleRuntime=D.Wrap('runtime.registerIdleRuntime',registerIdleRuntime)
registerIdleGroup=D.Wrap('runtime.registerIdleGroup',registerIdleGroup)
unregisterIdleGroup=D.Wrap('runtime.unregisterIdleGroup',unregisterIdleGroup)
quarantineDepartures=D.Wrap('runtime.quarantineDepartures',quarantineDepartures)
pruneIdleDepartures=D.Wrap('runtime.pruneIdleDepartures',pruneIdleDepartures)
sampleApproachRecovery=D.Wrap('runtime.sampleApproachRecovery',sampleApproachRecovery)
partialProductionQuiet=D.Wrap('runtime.partialProductionQuiet',partialProductionQuiet)
unresolvedProductionLock=D.Wrap('runtime.unresolvedProductionLock',unresolvedProductionLock)
upgradeQuarantined=D.Wrap('runtime.upgradeQuarantined',upgradeQuarantined)
unresolvedGuardLock=D.Wrap('runtime.unresolvedGuardLock',unresolvedGuardLock)
idleLedgerQuiet=D.Wrap('runtime.idleLedgerQuiet',idleLedgerQuiet)
idleAllLedgersQuiet=D.Wrap('runtime.idleAllLedgersQuiet',idleAllLedgersQuiet)
idleStillAvailable=D.Wrap('runtime.idleStillAvailable',idleStillAvailable)
automaticIdleSearch=D.Wrap('runtime.automaticIdleSearch',automaticIdleSearch)
stepsEqual=D.Wrap('runtime.stepsEqual',stepsEqual)
queueProgress=D.Wrap('runtime.queueProgress',queueProgress)
issueRouteSteps=D.Wrap('runtime.issueRouteSteps',issueRouteSteps)

SUCCESSION.Attach(Methods,{D=D,size=size,Msg=Msg,isDead=isDeadObject,own=own,rootOwned=rootOwned,rememberRoot=rememberRoot,
    factory=factory,automaticProducer=automaticProducer,mobile=mobile,queue=queue,entityNumber=entityNumber,
    checkedPoint=checkedPoint,distance=distance,rallyKey=rallyKey,log=assemblyLog,
    unresolvedLock=unresolvedProductionLock,recordCompletion=recordSearchCompletion})
COMPOSITION.Attach(Methods,{D=D,size=size,log=assemblyLog,lost=productionObjectLost,resetEvidence=resetSearchEvidence})
TRAJECTORY.Attach(Methods,{D=D,size=size,log=assemblyLog})

-- v165 (TRAJECTORY.md 5.1, "закрепление"): the click that places a point pins it to
-- the unit under the cursor, exactly as clicking a unit with an order does in the
-- game -- no separate "choose a target" mode. If the engine cannot answer where the
-- units are, the point is placed unpinned: the player is never asked to click a
-- target the mod cannot follow.
local trajectoryAction=Methods.TrajectoryAction
function Methods:TrajectoryAction(army,action,data)
    local pinAttempt=false
    if action=='trajectory_point_add' and type(data)=='table' and data.target==nil then
        pinAttempt=data.pin~=false and data.waypoint~='move' and data.waypoint~='patrol'
    end
    local pinStatus,pinReason
    if pinAttempt then
        local wantedKind=data.targetKind
        if wantedKind==nil and data.waypoint=='attack' then wantedKind='attack' end
        if wantedKind~='attack' and wantedKind~='repair' then wantedKind=nil end
        -- Do not turn the owner-facing Attack button into Assist: its explicit
        -- targetKind excludes own units.  Keep the legacy generic/repair API
        -- separate; it is not a new Assist waypoint or native Alt binding.
        local target,reason=pickupTarget(army,data.x,data.z,wantedKind)
        if target then
            data.target=target; pinStatus='added'
            LOG('[PSG_ASSEMBLY] army='..tostring(army)..' event=trajectory_pin_added'
                ..' trajectory='..tostring(data.id)..' target='..tostring(target.id)
                ..' kind='..tostring(target.kind)..' target_army='..tostring(target.army))
        elseif reason and reason~='none' then
            pinStatus='unavailable'; pinReason=reason
            LOG('[PSG_ASSEMBLY] army='..tostring(army)..' event=trajectory_pin_unavailable'
                ..' trajectory='..tostring(data.id)..' reason='..tostring(reason))
        else
            -- A readable empty rectangle is a successful scan with no target,
            -- not a native failure.  Keep that distinction in the response.
            pinStatus='none'; pinReason='none'
        end
    end
    local message=trajectoryAction(self,army,action,data)
    -- The point addition and the optional unit pin are separate facts.  Keep
    -- trajectory_ok for the former, but do not hide the latter in the reply.
    if pinAttempt and type(message)=='table' and message.key=='trajectory_ok' then
        message.args=message.args or {}; message.args.pin=pinStatus or 'unavailable'
        if pinReason then message.args.pinReason=pinReason end
    end
    return message
end

-- The liveness pass. A point whose unit is dead, gone or has changed hands is
-- released through the model (so the revision, the snapshot and the scenario marker
-- all agree), and the player sees one line per release.
function Methods:TrajectoryPinTick()
    if type(TRAJECTORY.ReleasePin)~='function' then return end
    local state=self:TrajectoryState()
    if type(state)~='table' or type(state.list)~='table' then return end
    local budget,checked=TUNING.TRAJECTORY_PIN_CHECKS,0
    for _,id in ipairs(state.order or {}) do
        if checked>=budget then break end
        local t=state.list[id]
        if type(t)=='table' and type(t.points)=='table' then
            for index=1,size(t.points) do
                if checked>=budget then break end
                local point=t.points[index]
                local target=type(point)=='table' and point[4] or nil
                if type(target)=='table' then
                    checked=checked+1
                    local unit,reason=livePinUnit(target.id,target.army)
                    if not unit then
                        local message=TRAJECTORY.ReleasePin(state,id,index,reason)
                        if type(message)=='table' and message.key=='trajectory_pin_released' then
                            LOG('[PSG_ASSEMBLY] army='..tostring(self.army)..' event=trajectory_pin_released'
                                ..' trajectory='..tostring(id)..' point='..tostring(index)
                                ..' target='..tostring(target.id)..' reason='..tostring(reason))
                            if type(TRAJECTORY.Sync)=='function' then TRAJECTORY.Sync(state,self.army) end
                        end
                    end
                end
            end
        end
    end
end
Methods.HeavyWeight=D.Wrap('runtime.Methods.HeavyWeight',function(self,blueprint,id)
    return HEAVY.Weigh(blueprint,id)
end)
-- The selection itself is a pure function; the routing phase calls it with the
-- squads it collected and logs `experimental_squad_pick squad=… reason=…`.
Methods.ExperimentalPick=D.Wrap('runtime.Methods.ExperimentalPick',function(self,candidates)
    local picked,reason=EXPERIMENTAL.Pick(candidates)
    if not picked then return nil,'none' end
    return picked.id,reason
end)
Methods.ExperimentalLeads=D.Wrap('runtime.Methods.ExperimentalLeads',function(self,experimental,squads,fits)
    return EXPERIMENTAL.Leads(experimental,squads,fits)
end)
Methods.ExperimentalAbovePlan=D.Wrap('runtime.Methods.ExperimentalAbovePlan',function(self,total,hasExperimental)
    return EXPERIMENTAL.AbovePlan(total,hasExperimental)
end)

Methods.InfluenceMode=D.Wrap('runtime.Methods.InfluenceMode',Methods.InfluenceMode)
Methods.InfluenceEnabled=D.Wrap('runtime.Methods.InfluenceEnabled',Methods.InfluenceEnabled)
Methods.InfluenceRed=D.Wrap('runtime.Methods.InfluenceRed',Methods.InfluenceRed)
Methods.SetInfluenceMode=D.Wrap('runtime.Methods.SetInfluenceMode',Methods.SetInfluenceMode)
Methods.CycleInfluence=D.Wrap('runtime.Methods.CycleInfluence',Methods.CycleInfluence)
Methods.InfluenceRepeatState=D.Wrap('runtime.Methods.InfluenceRepeatState',Methods.InfluenceRepeatState)
Methods.InfluenceQueueSnapshot=D.Wrap('runtime.Methods.InfluenceQueueSnapshot',Methods.InfluenceQueueSnapshot)
Methods.InfluenceQueueDiagnostic=D.Wrap('runtime.Methods.InfluenceQueueDiagnostic',Methods.InfluenceQueueDiagnostic)
Methods.InfluenceLedgerQuiet=D.Wrap('runtime.Methods.InfluenceLedgerQuiet',Methods.InfluenceLedgerQuiet)
Methods.RefreshGrid=D.Wrap('runtime.Methods.RefreshGrid',Methods.RefreshGrid)
Methods.AssignCell=D.Wrap('runtime.Methods.AssignCell',Methods.AssignCell)
Methods.CellReachable=D.Wrap('runtime.Methods.CellReachable',Methods.CellReachable)
Methods.StageFactoryExit=D.Wrap('runtime.Methods.StageFactoryExit',Methods.StageFactoryExit)
Methods.MoveAssembly=D.Wrap('runtime.Methods.MoveAssembly',Methods.MoveAssembly)
Methods.CarrierDeploy=D.Wrap('runtime.Methods.CarrierDeploy',Methods.CarrierDeploy)
Methods.CarrierRecover=D.Wrap('runtime.Methods.CarrierRecover',Methods.CarrierRecover)
Methods.NativeOrders=D.Wrap('runtime.Methods.NativeOrders',Methods.NativeOrders)
Methods.SettleByQueue=D.Wrap('runtime.Methods.SettleByQueue',Methods.SettleByQueue)
Methods.UpgradeDiagnostic=D.Wrap('runtime.Methods.UpgradeDiagnostic',Methods.UpgradeDiagnostic)
Methods.Fail=D.Wrap('runtime.Methods.Fail',Methods.Fail)
Methods.Install=D.Wrap('runtime.Methods.Install',Methods.Install)
Methods.DiscoverHelpers=D.Wrap('runtime.Methods.DiscoverHelpers',Methods.DiscoverHelpers)
Methods.Wanted=D.Wrap('runtime.Methods.Wanted',Methods.Wanted)
Methods.FactoryRoute=D.Wrap('runtime.Methods.FactoryRoute',Methods.FactoryRoute)
Methods.ReadRoute=D.Wrap('runtime.Methods.ReadRoute',Methods.ReadRoute)
Methods.OwnedQueue=D.Wrap('runtime.Methods.OwnedQueue',Methods.OwnedQueue)
Methods.UpdateRallyScan=D.Wrap('runtime.Methods.UpdateRallyScan',Methods.UpdateRallyScan)
Methods.InspectIdleCandidates=D.Wrap('runtime.Methods.InspectIdleCandidates',Methods.InspectIdleCandidates)
Methods.Activate=D.Wrap('runtime.Methods.Activate',Methods.Activate)
Methods.ReserveFoundUnits=D.Wrap('runtime.Methods.ReserveFoundUnits',Methods.ReserveFoundUnits)
Methods.RecheckReservedWaits=D.Wrap('runtime.Methods.RecheckReservedWaits',Methods.RecheckReservedWaits)
Methods.InfluenceReserveWaiting=D.Wrap('runtime.Methods.InfluenceReserveWaiting',Methods.InfluenceReserveWaiting)
Methods.InfluenceReserveRecheck=D.Wrap('runtime.Methods.InfluenceReserveRecheck',Methods.InfluenceReserveRecheck)
Methods.Advance=D.Wrap('runtime.Methods.Advance',Methods.Advance)
Methods.UnblockAll=D.Wrap('runtime.Methods.UnblockAll',Methods.UnblockAll)
Methods.Buildable=D.Wrap('runtime.Methods.Buildable',Methods.Buildable)
Methods.SavePlans=D.Wrap('runtime.Methods.SavePlans',Methods.SavePlans)
Methods.Catalogue=D.Wrap('runtime.Methods.Catalogue',Methods.Catalogue)
Methods.Configure=D.Wrap('runtime.Methods.Configure',Methods.Configure)
Methods.FinishFactoryUpgrade=D.Wrap('runtime.Methods.FinishFactoryUpgrade',Methods.FinishFactoryUpgrade)
Methods.TickGroup=D.Wrap('runtime.Methods.TickGroup',Methods.TickGroup)
Methods.ClaimIdleCandidates=D.Wrap('runtime.Methods.ClaimIdleCandidates',Methods.ClaimIdleCandidates)
Methods.StartProduction=D.Wrap('runtime.Methods.StartProduction',Methods.StartProduction)
Methods.ClearProductionBlock=D.Wrap('runtime.Methods.ClearProductionBlock',Methods.ClearProductionBlock)
Methods.MarkProtectiveLatch=D.Wrap('runtime.Methods.MarkProtectiveLatch',Methods.MarkProtectiveLatch)
Methods.RecheckProtectiveLatch=D.Wrap('runtime.Methods.RecheckProtectiveLatch',Methods.RecheckProtectiveLatch)
Methods.ProductionDiagnostic=D.Wrap('runtime.Methods.ProductionDiagnostic',Methods.ProductionDiagnostic)
Methods.InfluenceProductionRecovery=D.Wrap('runtime.Methods.InfluenceProductionRecovery',Methods.InfluenceProductionRecovery)
Methods.ProductionTick=D.Wrap('runtime.Methods.ProductionTick',Methods.ProductionTick)
Methods.AutoScanState=D.Wrap('runtime.Methods.AutoScanState',Methods.AutoScanState)
Methods.AutoScanObject=D.Wrap('runtime.Methods.AutoScanObject',Methods.AutoScanObject)
Methods.AutoScanTick=D.Wrap('runtime.Methods.AutoScanTick',Methods.AutoScanTick)
Methods.RecordDispatch=D.Wrap('runtime.Methods.RecordDispatch',Methods.RecordDispatch)
Methods.CheckDispatchRecord=D.Wrap('runtime.Methods.CheckDispatchRecord',Methods.CheckDispatchRecord)
Methods.CorrectDispatchedTick=D.Wrap('runtime.Methods.CorrectDispatchedTick',Methods.CorrectDispatchedTick)
Methods.OrderHint=D.Wrap('runtime.Methods.OrderHint',Methods.OrderHint)
Methods.PlayerClicks=D.Wrap('runtime.Methods.PlayerClicks',Methods.PlayerClicks)
Methods.PlayerStops=D.Wrap('runtime.Methods.PlayerStops',Methods.PlayerStops)
Methods.Tick=D.Wrap('runtime.Methods.Tick',Methods.Tick)
Methods.FindGroup=D.Wrap('runtime.Methods.FindGroup',Methods.FindGroup)
Methods.ClearSquads=D.Wrap('runtime.Methods.ClearSquads',Methods.ClearSquads)
Methods.ObserveNativeRoute=D.Wrap('runtime.Methods.ObserveNativeRoute',Methods.ObserveNativeRoute)
Methods.ObserveRepeat=D.Wrap('runtime.Methods.ObserveRepeat',Methods.ObserveRepeat)
Methods.RecordNativeRepeat=D.Wrap('runtime.Methods.RecordNativeRepeat',Methods.RecordNativeRepeat)
Methods.InfluenceAction=D.Wrap('runtime.Methods.InfluenceAction',Methods.InfluenceAction)
Methods.Action=D.Wrap('runtime.Methods.Action',Methods.Action)

Runtime.UnitIdle=unitIdle
Runtime.New=D.Wrap('runtime.New',Runtime.New)
function GetRuntime() return Runtime end
return Runtime
