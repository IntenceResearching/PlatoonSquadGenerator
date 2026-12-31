-- v131: what happens to a group when one of its factories is gone.
--   main factory gone  -> another factory of the group takes over; none fits -> the group waits
--   factory rebuilt    -> it helps the successor, or is the main factory again
--   a helper that builds more of the plans than the main factory -> it leads from the next
--                         squad on (v132: the successor need not build everything now)
--   player's own order -> the factory leaves the group until the player brings it back
-- Kept outside runtime.lua: that file is close to the engine's limits (32 upvalues per
-- function, 200 locals per file). runtime.lua hands its helpers over in H, see Attach.
-- Sim code: no clocks, no random, and no order is ever issued in pairs() order (desync).
local Module={}
local CELL=1                -- the same place: |dx|<1 and |dz|<1
local SITES_MAX=32          -- remembered places per group
local EVENTS_MAX=256        -- unread messages from Supreme Commander Domain
local SITE_READS=16         -- places looked at per army and service tick
local ASSIST_RETRY_TICKS=30 -- an assist order the engine did not keep is repeated
local ASSIST_TRIES=3
-- v181: a helper whose Assist fell off without other work is sent back; this
-- many losses within the window mean the player wants the factory.
local REASSIST_LIMIT=3
local REASSIST_WINDOW=600
-- v188 (owner decision 2026-12-30): the player's own Stop on the helper
-- (runtime PlayerStops stamps rec.playerStop) is the order at the first press;
-- the Assist is not sent back when it fell off within this many ticks after it.
local STOP_WINDOW=150
local GUARD=15              -- commandType, FAF lua/sim/commands/shared.lua
local RANK={T1=1,T2=2,T3=3,EXP=4}

function Module.Attach(Methods,H)
    local D=H.D
    local size=H.size
    local function read(fn)
        local ok,a,b=D.Pcall(fn)
        if ok then return true,a,b end
        return false,a
    end
    -- Only the Lua table is read: an engine call on a destroyed object writes a
    -- multi-kilobyte dump before any pcall can stop it (v125, 11 MB log).
    local function gone(u)
        if u==nil or H.isDead(u) then return true end
        local ok,dead=read(function() return u.Dead end)
        return not ok or dead==true
    end
    -- The unit a factory really assists, and whether the engine answered at all.
    -- A destroyed target is no target.
    local function guardOf(f)
        local ok,target=read(function() return f:GetGuardedUnit() end)
        if not ok or target==nil or gone(target) then return nil,ok end
        return target,true
    end
    -- The player's assist order. A captured or given away main factory can stand for a
    -- moment under its new owner; assisting that one is no new order.
    local function assistOf(g,f)
        local target=guardOf(f)
        if target and rawequal(target,g.lostMain) then return nil end
        return target
    end
    -- Orders other than Guard, and whether a Guard order is queued.
    local function ordersOf(f)
        local ok,q=read(function() return H.queue(f) end)
        if not ok then return 0,false end
        local n,guard=0,false
        for _,c in ipairs(q) do
            if type(c)=='table' and c.commandType==GUARD then guard=true else n=n+1 end
        end
        return n,guard
    end
    local function idOf(u)
        if gone(u) then return '<gone>' end
        local ok,id=read(function() return u:GetEntityId() end)
        return ok and tostring(id) or '?'
    end
    local function where(place)
        if type(place)~='table' then return ' x=? z=?' end
        return ' x='..tostring(place.x)..' z='..tostring(place.z)
    end
    local function sameCell(place,x,z)
        return type(place)=='table' and math.abs(place.x-x)<CELL and math.abs(place.z-z)<CELL
    end
    local function tierOf(hash)
        return hash.EXPERIMENTAL and 'EXP' or hash.TECH3 and 'T3' or hash.TECH2 and 'T2' or 'T1'
    end
    -- Read once, while the factory is alive: a destroyed one has no position left.
    local function placeOf(f)
        local ok,pos,bp=read(function() return f:GetPosition(),f:GetBlueprint() end)
        if not ok or type(pos)~='table' or type(pos[1])~='number' or type(pos[3])~='number'
            or type(bp)~='table' then return nil end
        local hash=type(bp.CategoriesHash)=='table' and bp.CategoriesHash or {}
        local general=type(bp.General)=='table' and bp.General or {}
        local _,id=read(function() return f:GetEntityId() end)
        local _,static=read(function()
            return EntityCategoryContains(categories.STRUCTURE,f) and not EntityCategoryContains(categories.MOBILE,f)
        end)
        return {x=pos[1],z=pos[3],id=id,blueprint=bp.BlueprintId,tier=tierOf(hash),
            kind=hash.AIR and 'air' or hash.NAVAL and 'naval' or 'land',
            faction=general.FactionName or hash.UEF and 'UEF' or hash.AEON and 'Aeon'
                or hash.CYBRAN and 'Cybran' or hash.SERAPHIM and 'Seraphim' or nil,
            static=static==true}
    end
    local function upgrading(rec,f)
        if rec and (rec.upgradePending or rec.upgradeWaiting) then return true end
        local ok,value=read(function() return f:IsUnitState('Upgrading') end)
        return ok and value==true
    end
    local function complete(f)
        local ok,value=read(function() return f:GetFractionComplete() end)
        return ok and value==1
    end
    -- Bound to a live group that still needs it. A standby helper of a group without a
    -- main factory is free for the player to use elsewhere.
    local function taken(rec)
        return rec and not rec.retired and rec.group.enabled and not rec.standby and true or false
    end
    local function removeRecord(g,rec)
        for i=size(g.factories),1,-1 do if rawequal(g.factories[i],rec) then table.remove(g.factories,i) end end
    end
    -- A build start that will never complete for this group must not keep the rally
    -- search waiting for it.
    local function forgetStart(g,u)
        local e=g.searchEvidence
        if u and e and e.starts and e.starts[u] then e.starts[u]=nil; e.count=math.max(0,e.count-1) end
    end
    -- Squad members outlive the factory that built them.
    local function keepUnits(g,f)
        for _,e in ipairs(g.units) do
            if rawequal(e.producer,f) then e.producer=g.root; e.orphan=true end
        end
    end
    local function idBefore(a,b)
        local x,y=H.entityNumber(a),H.entityNumber(b)
        if x==nil then return false end
        if y==nil then return true end
        return x<y
    end

    Methods.FactoryGone=function(_,u) return gone(u) end
    Methods.GuardTarget=function(_,f) return (guardOf(f)) end
    Methods.FactoryTaken=function(_,rec) return taken(rec) end
    Methods.RememberPlace=function(_,rec) rec.place=placeOf(rec.object) or rec.place end
    Methods.KeepUnits=function(_,g,f) keepUnits(g,f) end
    Methods.ForgetStart=function(_,g,u) forgetStart(g,u) end

    function Methods:GuardValid(rec)
        local g,f=rec.group,rec.object
        if rec.retired then return false,'retired' end
        if not g.enabled then return false,'group_disabled' end
        if not H.own(g.root,g.army) then return false,'root_unowned' end
        if not H.own(f,g.army) then return false,'factory_unowned' end
        if rec.automatic and not H.automaticProducer(f) then return false,'automatic_ineligible' end
        local target,readable=guardOf(g.root)
        if target then return false,'root_guarding' end
        if rawequal(f,g.root) then return true end
        target,readable=guardOf(f)
        if not readable then return false,'guard_unreadable' end
        if not rawequal(target,g.root) then return false,'helper_guard_changed' end
        return true
    end
    -- v188: the player's Stop on this helper (runtime PlayerStops) within STOP_WINDOW ticks.
    local function stoppedRecently(rec,tick)
        return type(rec.playerStop)=='number' and tick-rec.playerStop>=0 and tick-rec.playerStop<=STOP_WINDOW
    end
    -- True when the player has sent this helper elsewhere; it is out of the group then.
    -- The loss of the main factory is not such an order: the tick deals with that.
    function Methods:HelperLeft(g,rec)
        if rec.retired or not g.root or rawequal(rec.object,g.root) or rec.standby
            or rec.upgradePending or rec.upgradeWaiting then return false end
        if rec.joining then
            if gone(rec.object) or not rawequal((guardOf(rec.object)),g.root) then return false end
            rec.joining=nil; H.log(g,'helper_joined','factory='..idOf(rec.object))
        end
        local valid,why=self:GuardValid(rec)
        if valid or why~='helper_guard_changed' and why~='automatic_ineligible' then return false end
        -- v181 (owner decision 2026-12-30): a helper whose Assist merely fell off --
        -- the player set a rally on a selection that held it (28342505, tick 19588:
        -- factory 7340199, its half-built unit was lost with the Assist) -- comes back
        -- by itself. Only a helper the player put to other work leaves: it assists
        -- someone else, or it carries build orders of its own.
        -- The order itself goes out from the group's tick (CheckJoining), never from
        -- inside an engine callback; CheckJoining also bounds the attempts.
        if why=='helper_guard_changed' and not upgrading(rec,rec.object) then
            local target=assistOf(g,rec.object)
            local orders=ordersOf(rec.object)
            local tick=GetGameTick()
            if stoppedRecently(rec,tick) then
                H.log(g,'helper_stopped','factory='..idOf(rec.object)..' main='..idOf(g.root)
                    ..' stop_at='..tostring(rec.playerStop)..' window='..tostring(STOP_WINDOW))
            elseif target==nil and orders==0 then
                -- A player who keeps taking the Assist off wants the factory:
                -- the fourth loss within REASSIST_WINDOW ticks is their order.
                local history=rec.reassists
                if not history or tick-history.since>REASSIST_WINDOW then history={since=tick,count=0}; rec.reassists=history end
                history.count=history.count+1
                if history.count<=REASSIST_LIMIT then
                    rec.joining={wait=true,at=tick,tries=0,reassist=true}
                    H.log(g,'helper_reassist','factory='..idOf(rec.object)..' main='..idOf(g.root)
                        ..' loss='..tostring(history.count))
                    return false
                end
                H.log(g,'helper_reassist_given_up','factory='..idOf(rec.object)..' losses='..tostring(history.count)
                    ..' window='..tostring(REASSIST_WINDOW))
            end
        end
        self:RetireHelper(g,rec,why=='helper_guard_changed' and 'player_order' or why)
        return true
    end

    -- The route the group used last, kept for the moment its main factory is lost.
    function Methods:Route(g)
        local route=self:ReadRoute(g)
        if g.root and type(route)=='table' and size(route)>0 then
            local plan=g.plans and g.plans[g.planIndex]
            if not rawequal(route,g.route) and not (plan and rawequal(route,plan.route)) then
                g.lastRoute=route; g.lastRouteKey=H.rallyKey(g)
            end
        end
        return route
    end

    -- Another group's helper or a helper that got another order leaves this group. Its
    -- finished units stay; the unit it is building now is ours and is collected later.
    function Methods:RetireHelper(g,rec,why)
        if rec.retired or rawequal(rec.object,g.root) then return end
        local dead=gone(rec.object)
        rec.retired=true; rec.standby=nil; rec.joining=nil; rec.collectPending=false
        local p=g.production
        if rec.pending and not (p and p.active and p.active[rec.pending]) then forgetStart(g,rec.pending) end
        rec.pending=nil
        removeRecord(g,rec)
        if dead then keepUnits(g,rec.object); self.bindings[rec.object]=nil end
        g.catalogue=nil; g.buildCache=nil; g.revision=(g.revision or 0)+1
        if g.root and p and p.enabled then self:MarkProtectiveLatch(g,'guard_changed') end
        H.log(g,'helper_released','factory='..idOf(rec.object)..' reason='..tostring(why or 'left')..where(rec.place))
    end

    -- A unit finished by a factory that is no longer under its main factory. Returns true
    -- when it was an order of some group, or of the group the factory waits for.
    function Methods:CollectLate(rec,f,u)
        local own=rec.group
        local attached=not rec.retired and own.enabled and not own.fault and not rec.standby and not rec.joining
        if attached then
            local p=own.production
            if rawequal(rec.pending,u) or not p or not p.active or p.active[u] then return false end
        end
        for _,g in ipairs(self.groups) do
            local p=g.production
            local bp=p and p.active and p.activeProducer and rawequal(p.activeProducer[u],f) and p.active[u] or nil
            local waiting=not bp and rawequal(g,own) and not rec.retired and (rec.standby or rec.joining)
                and rawequal(rec.pending,u) and rec.collectPending~=false
            if bp or waiting then
                if bp then p.active[u]=nil; p.activeProducer[u]=nil end
                if rawequal(rec.pending,u) then rec.pending=nil; rec.collectPending=nil end
                local ok,ready,kind=read(function()
                    return H.own(u,g.army) and u:GetFractionComplete()==1 and H.mobile(u) and true,u:GetBlueprint().BlueprintId
                end)
                if not ok or not ready or self.seen[u] or p and p.retired or not self:Wanted(g,kind)
                    or size(g.units)>=512 then
                    forgetStart(g,u); return true
                end
                self.seen[u]=true
                H.recordCompletion(g,u,kind)
                table.insert(g.units,{object=u,blueprint=kind,producer=f,phase='exit',tick=GetGameTick()})
                H.log(g,'late_unit_collected','unit='..idOf(u)..' factory='..idOf(f))
                return true
            end
        end
        return false
    end

    -- One factory of the group is destroyed, captured or given away, or (the main one)
    -- was sent by the player to help somebody else (cause 'released').
    function Methods:FactoryLost(g,rec,cause)
        if rec.retired or not g.enabled then return end
        local f,tick=rec.object,GetGameTick()
        local isRoot=rawequal(f,g.root)
        local destroyed=cause=='killed' or cause=='dead'
        local pending=rec.pending
        local p=g.production
        rec.retired=true; rec.standby=nil; rec.joining=nil; rec.pending=nil; rec.collectPending=nil
        rec.upgradePending=nil; rec.upgradeWaiting=nil; rec.upgradeOrderObserved=nil
        removeRecord(g,rec)
        -- A released main factory lives on and keeps its watch for a later return.
        if self.bindings[f]==rec and cause~='released' then self.bindings[f]=nil end
        -- What it was building is lost with it and has to be ordered again. A released
        -- main factory is alive: its last unit still arrives through CollectLate.
        if p and p.active and cause~='released' then
            for u,producer in pairs(p.activeProducer or {}) do
                if rawequal(producer,f) then p.active[u]=nil; p.activeProducer[u]=nil; forgetStart(g,u) end
            end
        end
        if pending and not (p and p.active and p.active[pending]) then forgetStart(g,pending) end
        if p and p.blocked=='build_cancelled' and rawequal(p.cancelledBy,f) then p.blocked=nil end
        -- Its order queue is gone, so no order can be outstanding on it.
        self.productionLocks[f]=nil; self.possibleUpgradeLocks[f]=nil
        local place=rec.place
        if destroyed and place and place.static then
            g.sites=g.sites or {}
            for i=size(g.sites),1,-1 do if sameCell(g.sites[i],place.x,place.z) then table.remove(g.sites,i) end end
            if size(g.sites)>=SITES_MAX then
                H.log(g,'site_dropped','reason=limit'..where(g.sites[1])); table.remove(g.sites,1)
            end
            table.insert(g.sites,{x=place.x,z=place.z,id=place.id,blueprint=place.blueprint,tier=place.tier,
                kind=place.kind,faction=place.faction,role=isRoot and 'root' or 'assistant',
                automatic=rec.automatic==true,at=tick,scd=rec.scd})
        end
        rec.scd=nil
        g.catalogue=nil; g.buildCache=nil; g.revision=(g.revision or 0)+1
        H.log(g,'factory_lost','role='..(isRoot and 'root' or 'assistant')..' cause='..tostring(cause)
            ..' id='..tostring(place and place.id)..' tier='..tostring(place and place.tier)..where(place))
        if isRoot then self:RootLost(g,cause) end
        keepUnits(g,f)
    end

    -- The sim cannot read a factory's Patrol (ENGINE-RULES E-8), so the route the group used
    -- last is the only copy there is.
    function Methods:KeepRoute(g)
        if g.lastRoute and size(g.lastRoute)>0 and g.lastRouteKey==H.rallyKey(g) then
            g.confirmedRoute=self:Copy(g.lastRoute); g.confirmedKey=g.lastRouteKey; g.confirmedTick=GetGameTick()
        end
        g.seenLiveFactoryRoute=nil; g.lastLiveRouteTick=nil; g.nativeObservation=nil
    end

    function Methods:RootLost(g,cause)
        local tick=GetGameTick()
        g.lostMain=(cause=='given' or cause=='captured') and g.root or nil
        g.root=nil; g.awaiting=nil
        g.succession={at=tick,cause=cause}
        if g.fault then
            -- The fault described the factory that no longer exists.
            H.log(g,'fault_dropped','fault='..tostring(g.fault))
            g.fault=nil; g.paused=g.pausedBeforeFault==true
        end
        g.faultFactory=nil; g.faultRoot=nil; g.guardCheckReason=nil
        local p=g.production
        if p then
            p.issued={}; p.issuedAt={}; p.issuedSince=nil; p.unmatchedAt=nil; p.handlelessPending={}
            p.waiting=nil; p.waitingSince=nil; p.unknownNativeIssue=nil; p.droppedRequests=nil
            p.quietQueue=nil; p.handleTimeoutReported=nil; p.influenceQueueAt=nil; p.protectiveLatch=nil
            if p.blocked~='candidate_released' and p.blocked~='candidate_foreign_release' and p.blocked~='candidate_timeout' then
                p.blocked=nil
            end
            if p.enabled then p.status='awaiting_factory' end
        end
        g.handover=nil
        self:KeepRoute(g)
        g.nativeCandidate=nil; g.nativeSamples=0
        g.guardSnapshot=nil; g.guardCursor=nil; g.guardConflict=false; g.discoveryStatus='waiting'
        for _,rec in ipairs(g.factories) do
            rec.standby=true; rec.joining=nil
            rec.ordersAtLoss=gone(rec.object) and 0 or (ordersOf(rec.object))
        end
    end

    -- Why this factory cannot lead the group, or how many planned units it builds itself.
    local function fitness(self,g,rec)
        local f=rec.object
        if not H.own(f,g.army) then return 'not_owned' end
        if not complete(f) then return 'unfinished' end
        if upgrading(rec,f) then return 'upgrading' end
        if self.possibleUpgradeLocks[f] or H.unresolvedLock(self.productionLocks[f]) then return 'own_orders' end
        local can,bp,covered=self:CanBuildPlans(g,f)
        if not can then return 'cannot_build:'..tostring(bp) end
        return nil,covered
    end
    -- More of the plans first, then the higher level, then the smaller EntityId.
    local function better(rec,covered,best)
        local place=placeOf(rec.object) or rec.place or {}
        local one={object=rec.object,rec=rec,covered=covered,rank=RANK[place.tier] or 0,id=place.id}
        if not best or one.covered>best.covered then return one end
        if one.covered<best.covered then return best end
        if one.rank>best.rank or one.rank==best.rank and idBefore(one.id,best.id) then return one end
        return best
    end
    -- The reason for every refusal goes to the log once.
    function Methods:PickSuccessor(g)
        local best=nil
        for _,rec in ipairs(g.factories) do
            local why,covered=fitness(self,g,rec)
            if why then
                if rec.refused~=why then
                    rec.refused=why
                    H.log(g,'successor_rejected','factory='..idOf(rec.object)..' reason='..why)
                end
            else best=better(rec,covered,best) end
        end
        return best and best.object
    end

    -- v132: the main factory may be a T1 successor while a T3 helper stands beside it. Asked
    -- once per squad, after its departure, and every 10 s while no squad can be made. Only a
    -- group at rest changes its main factory: nothing ordered, built or upgraded, no player's
    -- order in any queue. Two steps: every helper is taken off the main factory, and when the
    -- engine has done it the better one leads and the others are told to help it.
    local function atRest(g)
        local p=g.production
        if p then
            if p.blocked or p.waiting or next(p.active or {}) then return false end
            for _,n in pairs(p.issued or {}) do if n>0 then return false end end
        end
        for _,rec in ipairs(g.factories) do
            local f=rec.object
            local ok,building=read(function() return f:IsUnitState('Building') end)
            if rec.joining or rec.standby or upgrading(rec,f) or not ok or building==true or (ordersOf(f))>0 then return false end
        end
        return true
    end
    local function stillIn(g,rec) return not rec.retired and rawequal(rec.group,g) and rec.standby and not gone(rec.object) end
    -- The change is off: whoever has let go of the main factory is sent back to it.
    local function callOff(self,g,h,why)
        g.handover=nil
        H.log(g,'lead_refused','factory='..idOf(h.lead.object)..' reason='..why)
        for _,rec in ipairs(h.helpers) do
            if stillIn(g,rec) then self:OrderAssist(g,rec) end
        end
    end
    function Methods:CheckLead(g)
        local h,tick=g.handover,GetGameTick()
        if h then
            self:Touch(g)
            local held=false
            for _,rec in ipairs(h.helpers) do
                if stillIn(g,rec) then
                    local target=guardOf(rec.object)
                    if target and not rawequal(target,g.root) or (ordersOf(rec.object))>0 then
                        rec.standby=nil; self:RetireHelper(g,rec,'player_order')
                    elseif target then held=true end
                end
            end
            if not stillIn(g,h.lead) then callOff(self,g,h,'left')
            elseif not held then
                local old,f=g.root,h.lead.object
                g.handover=nil
                H.log(g,'lead_change','from='..idOf(old)..' to='..idOf(f)..' builds='..tostring(h.covered)
                    ..' instead_of='..tostring(h.instead))
                self:KeepRoute(g)
                self.productionLocks[old]=nil
                self:Promote(g,f,'builds_more')
            elseif tick-h.at>=ASSIST_RETRY_TICKS then
                h.lead.noLead=true; callOff(self,g,h,'still_assists')
            end
            return
        end
        if not g.leadCheck then return end
        g.leadCheck=nil
        if size(g.factories)<2 then return end
        self:Touch(g)
        local rootRec=self.bindings[g.root]
        if not rootRec or not atRest(g) then return end
        local _,_,covered=self:CanBuildPlans(g,g.root)
        local best,helpers=nil,{}
        for _,rec in ipairs(g.factories) do
            if not rawequal(rec,rootRec) then
                table.insert(helpers,rec)
                if not rec.noLead then
                    local why,builds=fitness(self,g,rec)
                    if not why and builds>covered then best=better(rec,builds,best) end
                end
            end
        end
        if not best then return end
        table.sort(helpers,function(x,y) return idBefore(x.place and x.place.id,y.place and y.place.id) end)
        g.handover={lead=best.rec,helpers=helpers,at=tick,covered=best.covered,instead=covered}
        for _,rec in ipairs(helpers) do
            rec.standby=true; rec.ordersAtLoss=0
            IssueClearCommands({rec.object})
        end
    end

    -- Make `f` the main factory. Orders issued here: the group's rally on `f`, and an
    -- assist order for the other factories of the group.
    function Methods:Promote(g,f,source)
        local rec=self.bindings[f]
        if not rec or rec.retired or not rawequal(rec.group,g) then
            g.root=f
            local ok,why=self:Install(g,f,false,true)
            if not ok then
                g.root=nil
                H.log(g,'promotion_refused','factory='..idOf(f)..' reason='..tostring(why)); return false
            end
            rec=self.bindings[f]
        end
        g.root=f; g.awaiting=nil; g.succession=nil
        rec.automatic=false; rec.standby=nil; rec.joining=nil; rec.refused=nil
        H.rememberRoot(g,f)
        local p=g.production
        if p then self.productionLocks[f]=p; if p.enabled then p.status='ready' end end
        local native=read(function() return f:GetRallyPoint() end) and H.checkedPoint(f:GetRallyPoint()) or nil
        if g.rally then
            -- An equal rally is left alone: the player may already have set a Patrol there.
            if not native or H.distance(native,g.rally)>1 then
                IssueClearFactoryCommands({f}); IssueFactoryRallyPoint({f},{g.rally[1],g.rally[2],g.rally[3]})
            end
            g.nativeRally=self:Copy(g.rally)
        elseif native then g.rally=native; g.nativeRally=self:Copy(native) end
        g.nativeCandidate=nil; g.nativeSamples=0
        -- The new factory has no Patrol yet. An empty reading of its queue is no order to
        -- forget the route (ObserveNativeRoute checks this flag).
        g.routeInherited=true; g.nativeObservation=nil
        for _,e in ipairs(g.units) do if e.orphan and e.producer==nil then e.producer=f end end
        g.guardSnapshot=nil; g.guardCursor=nil; g.discoveryStatus='waiting'
        g.catalogue=nil; g.buildCache=nil; g.revision=(g.revision or 0)+1
        H.log(g,'main_factory','factory='..idOf(f)..' source='..tostring(source)
            ..' tier='..tostring(g.rootIdentity and g.rootIdentity.tier)..where(rec.place)
            ..' units='..tostring(size(g.units))..' route='..tostring(size(g.confirmedRoute or {})))
        local helpers={}
        for _,other in ipairs(g.factories) do if not rawequal(other,rec) then table.insert(helpers,other) end end
        table.sort(helpers,function(a,b) return idBefore(a.place and a.place.id,b.place and b.place.id) end)
        for _,other in ipairs(helpers) do self:OrderAssist(g,other) end
        return true
    end

    -- Tell one factory of the group to help the main one. IssueGuard cannot do it: the
    -- engine drops stationary factories from it (CCommandLuaFunctionRegistrations.cpp:336).
    function Methods:OrderAssist(g,rec)
        local f=rec.object
        rec.standby=nil
        if upgrading(rec,f) then rec.joining={wait=true,at=GetGameTick(),tries=0}; return end
        local target=assistOf(g,f)
        if rawequal(target,g.root) then rec.joining=nil; return end
        if target then self:RetireHelper(g,rec,'player_order'); return end
        local tries=rec.joining and rec.joining.tries or 0
        local ok,err=read(function() IssueFactoryAssist({f},g.root) end)
        rec.joining={at=GetGameTick(),tries=tries+1,orders=(ordersOf(f))}
        H.log(g,'assist_ordered','factory='..idOf(f)..' main='..idOf(g.root)..' try='..tostring(tries+1)
            ..(ok and '' or ' error='..tostring(err)))
    end
    -- Follow an assist order until the engine carries it out.
    function Methods:CheckJoining(g,rec)
        local j,f,tick=rec.joining,rec.object,GetGameTick()
        local target=assistOf(g,f)
        if rawequal(target,g.root) then
            rec.joining=nil; H.log(g,'helper_joined','factory='..idOf(f)); return
        elseif target then self:RetireHelper(g,rec,'player_order'); return
        elseif upgrading(rec,f) then return
        elseif j.wait and j.reassist and stoppedRecently(rec,tick) then
            -- v188: the Stop hint came after the loss was seen; the Assist is not sent back.
            H.log(g,'helper_stopped','factory='..idOf(f)..' main='..idOf(g.root)
                ..' stop_at='..tostring(rec.playerStop)..' window='..tostring(STOP_WINDOW))
            self:RetireHelper(g,rec,'player_order'); return
        elseif j.wait then self:OrderAssist(g,rec); return end
        local orders,guard=ordersOf(f)
        -- A Guard on the lost main factory may still stand in the queue for a moment.
        if guard then j.seen=tick-j.at>=10; return end
        -- It finishes its own work first; the assist order stands behind it.
        if orders>0 then return end
        if j.seen then self:RetireHelper(g,rec,'player_stop'); return end
        if tick-j.at<ASSIST_RETRY_TICKS then return end
        if j.tries>=ASSIST_TRIES then self:RetireHelper(g,rec,'assist_not_taken'); return end
        self:OrderAssist(g,rec)
    end

    local function dropSite(self,g,site,why)
        for i=size(g.sites or {}),1,-1 do if rawequal(g.sites[i],site) then table.remove(g.sites,i) end end
        H.log(g,'site_closed','reason='..why..' role='..tostring(site.role)..where(site))
    end
    -- The factory standing on a remembered place, without looking at any other unit.
    -- [DESYNC-FIX Z8][ИНВАРИАНТ] Порядок выдачи GetUnitsInRect не контрактен.
    -- Здесь он безопасен: ищется достроенная фабрика той же клетки (CELL=1),
    -- а две достроенные фабрики на одной клетке не стоят -- ответ единственный.
    -- НЕ ослаблять sameCell/complete и НЕ выбирать «первую». См. REPORT.md §4.5.
    local function standingAt(g,site)
        local ok,near=read(function() return GetUnitsInRect(site.x-CELL,site.z-CELL,site.x+CELL,site.z+CELL) end)
        if not ok or type(near)~='table' then return nil end
        for i=1,math.min(64,size(near)) do
            local f=near[i]
            if not gone(f) and H.own(f,g.army) and H.factory(f) and complete(f) then
                local place=placeOf(f)
                if place and place.static and sameCell(place,site.x,site.z) and place.kind==site.kind
                    and place.faction==site.faction then return f,place end
            end
        end
        return nil
    end
    -- Look at the places of lost factories. Returns true when the main factory is back.
    function Methods:TickSites(g)
        local sites={}
        for _,role in ipairs({'root','assistant'}) do
            for _,site in ipairs(g.sites or {}) do if site.role==role then table.insert(sites,site) end end
        end
        g.siteReady=nil
        for _,site in ipairs(sites) do
            if (self.siteReads or 0)<=0 then return false end
            self.siteReads=self.siteReads-1
            local f,place=nil,nil
            if site.restored and not gone(site.restored) and H.own(site.restored,g.army) and complete(site.restored) then
                f=site.restored; place=placeOf(f)
            else f,place=standingAt(g,site) end
            site.now=place and place.tier or nil
            local rec=f and self.bindings[f]
            local can,missing=nil,nil
            if f and not g.root then can,missing=self:CanBuildPlans(g,f) end
            site.missing=missing
            if site.scd then
                -- Supreme Commander Domain is still working on it: no order of any kind.
                if can then g.siteReady=true end
            elseif not f then -- nothing there yet
            elseif taken(rec) then dropSite(self,g,site,rawequal(rec.group,g) and 'already_here' or 'other_group')
            elseif upgrading(rec,f) then -- the finished upgrade is another object on the same place
            elseif not g.root then
                if guardOf(f) then dropSite(self,g,site,'player_order')
                elseif can then
                    dropSite(self,g,site,'returned')
                    if self:Promote(g,f,'returned') then return true end
                elseif site.refused~=missing or not rawequal(site.refusedFor,f) then
                    site.refused=missing; site.refusedFor=f
                    H.log(g,'factory_not_ready','factory='..idOf(f)..' tier='..tostring(site.now)
                        ..' cannot_build='..tostring(missing)..where(site))
                end
            else
                local target=guardOf(f)
                if target and not rawequal(target,g.root) then dropSite(self,g,site,'player_order')
                elseif target==nil and (ordersOf(f))>0 then -- it carries out the player's queue first
                else
                    dropSite(self,g,site,'returned')
                    if self:Install(g,f,site.automatic,true) then
                        self:OrderAssist(g,self.bindings[f])
                        g.leadCheck=true
                        g.catalogue=nil; g.buildCache=nil; g.revision=(g.revision or 0)+1
                    end
                end
            end
        end
        return false
    end

    -- The group has no main factory: choose one, or wait.
    function Methods:AwaitTick(g)
        local tick=GetGameTick()
        for i=size(g.factories),1,-1 do
            local rec=g.factories[i]
            local f=rec.object
            if rec.upgradeWaiting then -- FinishFactoryUpgrade takes it over
            elseif gone(f) then self:FactoryLost(g,rec,'dead')
            elseif not H.own(f,g.army) then self:FactoryLost(g,rec,'given')
            elseif not upgrading(rec,f) and (assistOf(g,f) or (ordersOf(f))>(rec.ordersAtLoss or 0)) then
                self:RetireHelper(g,rec,'player_order')
            end
        end
        local s=g.succession
        if s and tick<=s.at then return end
        if not s and self:TickSites(g) then return end
        -- A rebuilt main factory comes first; while the other mod still holds it, wait.
        if not g.siteReady and not (s and s.cause=='released') then
            local f=self:PickSuccessor(g)
            if f then self:Promote(g,f,'successor'); return end
        end
        if s then
            g.awaiting={since=s.at,cause=s.cause}; g.succession=nil
            H.log(g,'awaiting_factory','cause='..tostring(s.cause)..' places='..tostring(size(g.sites or {}))
                ..' helpers='..tostring(size(g.factories))..' units='..tostring(size(g.units)))
        end
    end

    -- First step of every group pass. True: nothing else may run for this group now.
    function Methods:TickFactories(g)
        local rootRec=g.root and self.bindings[g.root]
        if g.root and not (rootRec and rootRec.upgradeWaiting) then
            local ok,reason=H.rootOwned(g,g.army)
            local cause=(reason=='dead_confirmed' or H.isDead(g.root)) and 'dead' or reason=='owner_changed' and 'given' or nil
            -- An unreadable state is no proof of loss: only suspend the group.
            if not ok and not cause then return true end
            -- The player sent the main factory itself to help another unit.
            if ok and not (rootRec and rootRec.upgradePending) and guardOf(g.root) then cause='released' end
            if cause then
                if rootRec and not rootRec.retired and rawequal(rootRec.group,g) then self:FactoryLost(g,rootRec,cause)
                else self:RootLost(g,cause) end
            end
        end
        if g.pendingFactoryUpgrades and size(g.pendingFactoryUpgrades)>0 then
            self:FinishFactoryUpgrade(g); return true
        end
        if not g.root then
            if g.fault then return true end
            self:AwaitTick(g)
            if not g.root then return false end
        end
        for i=size(g.factories),1,-1 do
            local rec=g.factories[i]
            local f=rec.object
            if rec.upgradeWaiting then -- its successor is handed over in a later pass
            elseif gone(f) then self:FactoryLost(g,rec,'dead')
            elseif not H.own(f,g.army) then self:FactoryLost(g,rec,'given')
            elseif rec.joining then if not g.fault then self:CheckJoining(g,rec) end
            else self:HelperLeft(g,rec) end
        end
        if g.fault then return true end
        if not g.handover then self:TickSites(g) end
        self:CheckLead(g)
        return false
    end

    -- The player names the main factory of a group that has none.
    function Methods:AssignRoot(g,f)
        if g.root then return H.Msg('assign_not_needed') end
        if not f or not H.own(f,g.army) or not H.factory(f) or not complete(f) or guardOf(f) then return H.Msg('m01') end
        local rec=self.bindings[f]
        if taken(rec) then return H.Msg('factory_already_registered') end
        if upgrading(rec,f) then return H.Msg('assign_upgrading') end
        local can,bp=self:CanBuildPlans(g,f)
        if not can then return H.Msg('assign_cannot_build',{bp}) end
        if self.possibleUpgradeLocks[f] or H.unresolvedLock(self.productionLocks[f]) then return H.Msg('production_unresolved') end
        if rec and rec.standby and not rawequal(rec.group,g) then self:RetireHelper(rec.group,rec,'assigned_elsewhere') end
        for i=size(g.sites or {}),1,-1 do
            local place=placeOf(f)
            if place and sameCell(g.sites[i],place.x,place.z) then table.remove(g.sites,i) end
        end
        if not self:Promote(g,f,'player') then return H.Msg('group_unavailable') end
        return H.Msg('assigned',{g.id})
    end

    -- What the panel shows for a group without a main factory.
    function Methods:AwaitingInfo(g)
        if g.root then return nil end
        local cause=(g.awaiting or g.succession or {}).cause
        local site=nil
        for _,s in ipairs(g.sites or {}) do
            if not site or s.role=='root' and site.role~='root' or s.role==site.role and s.at>=site.at then site=s end
        end
        local key=g.succession and 'choosing' or site and (site.scd and 'scd' or site.now and 'level' or 'rebuild')
            or cause=='released' and 'released' or (cause=='given' or cause=='captured') and 'transferred' or 'gone'
        return {key=key,from=site and site.now or nil,to=site and site.tier or nil,missing=site and site.missing or nil,
            helpers=size(g.factories),units=size(g.units)}
    end

    -- Contract with Supreme Commander Domain, docs/handoff/PROMPT-PSG-SCD-2026-12-23.md §3.
    function Methods:BridgeOwns(army,x,z)
        if type(x)~='number' or type(z)~='number' then return false,false end
        for _,g in ipairs(self.groups) do
            if g.enabled and g.army==army then
                local queue=g.production~=nil and g.production.enabled==true
                for _,rec in ipairs(g.factories) do if sameCell(rec.place,x,z) then return true,queue end end
                for _,site in ipairs(g.sites or {}) do if sameCell(site,x,z) then return true,queue end end
            end
        end
        return false,false
    end
    -- Only remembered here; the group acts in its own tick.
    function Methods:BridgeNotify(event,x,z,unit)
        if event~='rebuild' and event~='restored' and event~='cancelled' and event~='released'
            or type(x)~='number' or type(z)~='number' then return false end
        self.bridgeEvents=self.bridgeEvents or {}
        if size(self.bridgeEvents)>=EVENTS_MAX then return false end
        table.insert(self.bridgeEvents,{event=event,x=x,z=z,unit=unit})
        return true
    end
    function Methods:ApplyBridge()
        self.siteReads=SITE_READS
        local events=self.bridgeEvents
        if not events or size(events)==0 then return end
        self.bridgeEvents={}
        for _,e in ipairs(events) do
            local owner,site,live=nil,nil,nil
            for _,g in ipairs(self.groups) do
                if g.enabled and not owner then
                    for _,s in ipairs(g.sites or {}) do if not site and sameCell(s,e.x,e.z) then owner=g; site=s end end
                    for _,rec in ipairs(g.factories) do
                        if not site and not live and sameCell(rec.place,e.x,e.z) then owner=g; live=rec end
                    end
                end
            end
            if owner then
                H.log(owner,'bridge_event','event='..e.event..' known='..(site and 'place' or 'factory')..where(e))
            elseif (self.bridgeUnmatched or 0)<50 then
                self.bridgeUnmatched=(self.bridgeUnmatched or 0)+1
                LOG('[PSG_PLAYTEST] event=bridge_unmatched message='..e.event..where(e))
            end
            if site then
                if e.event=='rebuild' then site.scd=true
                elseif e.event=='cancelled' then
                    dropSite(self,owner,site,'player_cancelled')
                    if owner.awaiting and size(owner.sites)==0 then owner.awaiting.cause='released' end
                else
                    site.scd=nil
                    if e.event=='restored' then site.restored=e.unit end
                end
                owner.revision=(owner.revision or 0)+1
            elseif live then
                -- Its loss is noticed later in this tick; the place inherits the notice.
                live.scd=e.event=='rebuild' and gone(live.object) and true or nil
            end
        end
    end

    for _,name in ipairs({'GuardValid','HelperLeft','Route','KeepRoute','CheckLead','RetireHelper','CollectLate','FactoryLost','RootLost','PickSuccessor','Promote',
        'OrderAssist','CheckJoining','TickSites','AwaitTick','TickFactories','AssignRoot','AwaitingInfo',
        'BridgeOwns','BridgeNotify','ApplyBridge'}) do
        Methods[name]=D.Wrap('succession.Methods.'..name,Methods[name])
    end
end

-- FAF's import() returns the module environment, not the returned table.
function GetSuccession() return Module end
return Module
