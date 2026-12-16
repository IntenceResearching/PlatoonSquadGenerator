-- Experimental gameplay implementation. Single-human sandbox only.
-- No world scans, ArmyPool, AI changes or control-group bindings.
local Runtime = {}
local function Msg(key,args) return {key=key,args=args or {}} end
local Methods = {}
Methods.__index = Methods
local function size(t) return table.getn(t) end
local function denseArray(t,limit)
    if type(t)~='table' then return false end
    local n=size(t); if n<0 or n>limit then return false end
    local entries=0
    for k,v in pairs(t) do
        if type(k)~='number' or k<1 or k>n or math.floor(k)~=k or v==nil then return false end
        entries=entries+1
    end
    return entries==n
end
local markUncertainReservations
local consumeIssueEvidence, recordIssueEvidence, verifyIssueEvidence
local function own(u, army) return u and not u.Dead and u:GetArmy() == army end
local function removeActive(p,u)
    if not p or not p.active or p.active[u]==nil then return false end
    p.active[u]=nil
    local order=p.activeOrder or {}
    for i=1,size(order) do
        if rawequal(order[i],u) then table.remove(order,i); break end
    end
    if p.activeCursor and p.activeCursor>size(order) then p.activeCursor=1 end
    return true
end
local function retireEntry(e)
    if not e or e.memberActive==false then return false end
    e.memberActive=false
    local res=e.stagingArea
    if res then res.activeCount=math.max(0,(res.activeCount or 0)-1); e.stagingArea=nil end
    return true
end
local function retireRemoved(old,kept)
    local retained={}
    for _,e in ipairs(kept or {}) do retained[e]=true end
    for _,e in ipairs(old or {}) do if not retained[e] then retireEntry(e) end end
end
local function retireAll(entries)
    for _,e in ipairs(entries or {}) do retireEntry(e) end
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
    local p = u:GetPosition()
    return {p[1], p[2], p[3]}
end
local function distance(a,b) local dx=a[1]-b[1]; local dz=a[3]-b[3]; return dx*dx+dz*dz end
local function queue(u)
    local q = u:GetCommandQueue()
    if type(q) ~= 'table' then error('queue_unavailable') end
    return q
end
local function nativeBuildQueueSnapshot(root)
    local okN,total=pcall(function() return root:GetNumBuildOrders(categories.ALLUNITS) end)
    local okQ,q=pcall(function() return queue(root) end)
    if not okN or type(total)~='number' or total~=total or total<0 or total>64
        or not okQ or not denseArray(q,64) then return nil end
    local counts,sum={},0
    for _,c in ipairs(q) do
        if type(c)~='table' or c.commandType~=7
            or type(c.blueprintId)~='string' or c.blueprintId=='' then return nil end
        counts[c.blueprintId]=(counts[c.blueprintId] or 0)+1
        sum=sum+1
    end
    if sum~=total then return nil end
    return {total=total,counts=counts}
end
local function sameBuildQueue(a,b)
    if not a or not b or a.total~=b.total then return false end
    for bp,n in pairs(a.counts) do if n~=(b.counts[bp] or 0) then return false end end
    for bp,n in pairs(b.counts) do if n~=(a.counts[bp] or 0) then return false end end
    return true
end
local function consumedOneBuild(a,b,bp)
    if not a or not b or a.total~=b.total+1
        or (a.counts[bp] or 0)~=(b.counts[bp] or 0)+1 then return false end
    for other,n in pairs(a.counts) do
        if other~=bp and n~=(b.counts[other] or 0) then return false end
    end
    for other,n in pairs(b.counts) do
        if other~=bp and n~=(a.counts[other] or 0) then return false end
    end
    return true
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
-- Upper bound on waiting for IsCommandDone. Generous: a real batch of builds can
-- take minutes, so this only catches a handle the engine never completes.
local NATIVE_HANDLE_TIMEOUT_TICKS = 30000
-- Exit nudge: a unit that rolls off the pad but stalls near the factory
-- (idle, never clears the departure radius) gets a helping Move toward the
-- factory rally. The first attempt waits EXIT_NUDGE_FIRST ticks for the
-- engine's own move-off to finish; retries are spaced EXIT_NUDGE_INTERVAL
-- ticks apart (5 s); the whole effort is capped at EXIT_NUDGE_TIMEOUT ticks
-- (~1 min) after which the unit is released and the problem is logged.
local EXIT_NUDGE_FIRST = 20
local EXIT_NUDGE_INTERVAL = 50
local EXIT_NUDGE_TIMEOUT = 600
-- Staleness window for UI-side route observations. The UI polls the factory
-- queue every ~1 second of real time and sends it via SimCallback. The sync
-- layer adds further delay. The UI sends observedTick=snapshot.tick (the sim
-- tick from the last sim→UI sync — GetGameTick is NOT available in the UI
-- environment), so by the time the sim processes the callback the tick has
-- advanced. 120 ticks (12 seconds at 10 ticks/s) covers frame polling + sync
-- + processing latency generously. Observations older than this are rejected
-- as bad_tick and not used as a route source.
local UI_ROUTE_STALE_TICKS = 120
-- How long an issued build request may hold a deficit closed without any
-- observed build start. Generous: a queued build behind others can legitimately
-- take minutes, so this only catches requests the factory never picked up.
local ISSUE_EXPIRY_TICKS = 18000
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
local function isPatrolHead(head)
    return head == 16 or head == 18
end
local function sameCommand(a, b)
    if type(a) ~= 'table' or type(b) ~= 'table' then return false end
    if a.commandType ~= b.commandType then return false end
    if type(a.x) ~= 'number' or type(b.x) ~= 'number'
        or math.abs(a.x - b.x) >= 0.5 then return false end
    if type(a.z) ~= 'number' or type(b.z) ~= 'number'
        or math.abs(a.z - b.z) >= 0.5 then return false end
    if a.blueprintId ~= b.blueprintId then return false end
    if a.targetId ~= b.targetId then return false end
    return true
end

-- True only when the live queue can be explained by a PLAYER order rather than
-- by the engine advancing through the inherited route.
--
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
            -- An unmatched Patrol is still a route command: the unit is simply
            -- circling a route the mod does not own (e.g. the player edited the
            -- factory patrol after this unit left). No player order, so do not
            -- release; let the arrival latch or the timeout decide.
            if not isPatrolHead(c.commandType) then return true end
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
    local ok = pcall(function() u:SetBlockCommandQueue(blocked) end)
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
-- Native queue positions may have meaningful height (including zero). Preserve
-- it when available; otherwise use the terrain/surface fallback in checkedPoint.
local function nativeRoutePoint(point)
    local p=checkedPoint(point)
    if not p then return nil end
    local y=point[2]
    if type(y)=='number' and y==y and math.abs(y)<8192 then p[2]=y end
    return p
end
-- Shared by all per-army runtimes imported in this sim, not by the UI.
-- Reservations hold only staging records; released/sent records disappear.
local stagingReservations={}
local STAGE_DELAY=30
local STAGE_INTERVAL=30
local STAGE_TIMEOUT=600
local STAGE_EXIT_RADIUS=12
local STAGE_MAX_BATCH=8
-- Deterministic bounded search around the rally: base, 1.5x, then 2x rings.
-- Rectangles are only a geometry/occupancy filter, never member discovery or
-- proof that an entire formation/path will fit. Total budget is 25 candidates.
local STAGE_OFFSETS={{1,0},{0,1},{-1,0},{0,-1},
    {0.70710678,0.70710678},{-0.70710678,0.70710678},
    {-0.70710678,-0.70710678},{0.70710678,-0.70710678}}
local LOCAL_MOVE_LIMIT=30
local STAGE_SEARCH_RINGS={1,1.5,2}
local STAGE_CANDIDATE_BUDGET=25
local MAX_STAGING_RESERVATIONS=1024
local AREA_QUERIES_PER_TICK=64
local RESERVATION_CLEANUP_PER_TICK=64
local reservationCleanupCursor=1
local MAX_GROUP_FACTORIES=256
local MAX_GUARD_SNAPSHOT=256
local areaQueryTick=-1
local areaQueriesRemaining=AREA_QUERIES_PER_TICK
local function stageReservationActive(res)
    if res.expires then return GetGameTick()<res.expires end
    return res.group and res.group.enabled and not res.group.fault and (res.activeCount or 0)>0
end
local function cleanupStagingReservations()
    local processed=0
    while processed<RESERVATION_CLEANUP_PER_TICK and size(stagingReservations)>0 do
        if reservationCleanupCursor>size(stagingReservations) then reservationCleanupCursor=1 end
        local res=stagingReservations[reservationCleanupCursor]
        processed=processed+1
        if not stageReservationActive(res) then table.remove(stagingReservations,reservationCleanupCursor)
        else reservationCleanupCursor=reservationCleanupCursor+1 end
    end
end
local function stagingRadius(units)
    local largest=2
    for _,u in ipairs(units) do
        local ok,bp=pcall(function() return u:GetBlueprint() end)
        if not ok or type(bp)~='table' then return nil end
        local f=type(bp.Footprint)=='table' and bp.Footprint or {}
        local p=type(bp.Physics)=='table' and bp.Physics or {}
        for _,v in ipairs({bp.SizeX or 0,bp.SizeZ or 0,f.SizeX or 0,f.SizeZ or 0,
            p.SkirtSizeX or 0,p.SkirtSizeZ or 0}) do
            if type(v)=='number' and v==v and v>largest and v<1000 then largest=v end
        end
    end
    local radius=math.max(5,largest*math.sqrt(size(units))*0.9+3)
    if radius>30 then return nil end -- no pretending an oversized group fits
    return radius
end
-- Native unit path checks are bounded and spread over sim ticks. A positive
-- result is only an indication for that unit/position, not a guarantee for a
-- formation or for obstacles that move later. Never issue on nil/error/false.
local PATH_CHECKS_PER_TICK=8
local PATH_CERTIFICATE_TICKS=900
local function pathProbe(self,g,units,point,kind,candidate)
    local state=g.pathChecks and g.pathChecks[kind]
    local tick=GetGameTick()
    local same=state~=nil
    local restartReason='none'
    if same and state.candidate~=candidate then same=false; restartReason='candidate' end
    if same and size(state.units)~=size(units) then same=false; restartReason='count' end
    if same and (math.abs(state.point[1]-point[1])>=0.5 or math.abs(state.point[3]-point[3])>=0.5) then
        same=false; restartReason='point'
    end
    if same and tick-state.started>PATH_CERTIFICATE_TICKS then same=false; restartReason='age' end
    if same then
        for i,u in ipairs(units) do
            if not rawequal(state.units[i],u) then same=false; restartReason='identity_'..i; break end
            if not own(u,g.army) then same=false; restartReason='owner_'..i; break end
        end
    end
    if not same then
        if state and (not g.lastPathRestart or tick-g.lastPathRestart>=100) then
            g.lastPathRestart=tick
            LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event=path_check_restart kind='..kind
                ..' old_candidate='..tostring(state.candidate)..' candidate='..tostring(candidate)
                ..' old_count='..tostring(size(state.units))..' count='..tostring(size(units))
                ..' age='..tostring(tick-state.started)..' reason='..restartReason
                ..' old_x='..tostring(state.point[1])..' old_z='..tostring(state.point[3])
                ..' x='..tostring(point[1])..' z='..tostring(point[3]))
        end
        state={candidate=candidate,point={point[1],point[2],point[3]},units={},positions={},checked={},started=tick}
        for i,u in ipairs(units) do state.units[i]=u end
        g.pathChecks=g.pathChecks or {}; g.pathChecks[kind]=state
    end
    -- Pushed-aside units invalidate only their own result, rather than
    -- throwing away every other unit's successfully completed check.
    for i,u in ipairs(units) do
        if state.checked[i] and distance(position(u),state.positions[i])>4 then
            state.checked[i]=nil; state.positions[i]=nil
        end
    end
    for i,u in ipairs(units) do
        if not state.checked[i] then
            local pureAir=EntityCategoryContains(categories.AIR,u)
                and not EntityCategoryContains(categories.LAND,u)
                and not EntityCategoryContains(categories.NAVAL,u)
            if not pureAir then
                if (self.pathBudget or 0)<=0 then
                    if not g.lastPathProgress or tick-g.lastPathProgress>=100 then
                        g.lastPathProgress=tick
                        local completed=0
                        for j=1,size(units) do if state.checked[j] then completed=completed+1 end end
                        LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event=path_check_pending kind='..kind
                            ..' checked='..tostring(completed)..' total='..tostring(size(units)))
                    end
                    return nil,'path_pending'
                end
                self.pathBudget=self.pathBudget-1
                local probePoint={point[1],point[2],point[3]}
                local ok,result=pcall(function() return u:CanPathTo(probePoint) end)
                if not ok or type(result)~='boolean' then
                    g.pathChecks[kind]=nil; return false,'path_unavailable'
                end
                if not result then
                    g.pathChecks[kind]=nil; return false,'path_unreachable'
                end
            end
            state.checked[i]=true; state.positions[i]=position(u)
        end
    end
    g.pathChecks[kind]=nil
    return true
end
local function safeStagingPoint(self,g,units,ignored,allowWater,airOnly,origin,includeCenter)
    local radius=stagingRadius(units)
    if not radius then return nil,nil,'oversized' end
    local rejected={bounds=0,reserved=0,occupied=0,water=0,query=0,too_close=0}
    if size(stagingReservations)>=MAX_STAGING_RESERVATIONS then
        return nil,nil,'reservation_budget'
    end
    local bounds=ScenarioInfo and ScenarioInfo.size or {8192,8192}
    -- SetPlayableArea writes MapData.PlayableRect synchronously; PlayableArea
    -- is refreshed later by GenerateOffMapAreas. Re-read on every attempt.
    local mapData=ScenarioInfo and ScenarioInfo.MapData
    local area=(mapData and mapData.PlayableRect) or (ScenarioInfo and ScenarioInfo.PlayableArea)
        or {0,0,bounds[1],bounds[2]}
    -- Scenario rectangles may extend outside the physical map. The whole
    -- candidate footprint, not merely its centre, must fit both rectangles.
    local minX,minZ=math.max(0,area[1]),math.max(0,area[2])
    local maxX,maxZ=math.min(bounds[1],area[3]),math.min(bounds[2],area[4])
    local center=origin or g.rally
    local dist=math.min(LOCAL_MOVE_LIMIT,radius*2+4)
    local offsets={}
    for _,ring in ipairs(STAGE_SEARCH_RINGS) do
        for _,offset in ipairs(STAGE_OFFSETS) do
            table.insert(offsets,{offset[1],offset[2],ring})
            if size(offsets)>=STAGE_CANDIDATE_BUDGET-(includeCenter and 1 or 0) then break end
        end
        if size(offsets)>=STAGE_CANDIDATE_BUDGET-(includeCenter and 1 or 0) then break end
    end
    if includeCenter then table.insert(offsets,{0,0,0}) end
    local kind=includeCenter and 'dispatch' or 'stage'
    -- Bounded, read-only sample: the first blocking object for each rejected
    -- candidate. Identity is evidence, never an eligibility or ordering rule.
    g.occupancyDiagnosticTick=g.occupancyDiagnosticTick or {}
    local tick=GetGameTick()
    local last=g.occupancyDiagnosticTick[kind]
    local sample=not last or tick-last>=100
    if sample then g.occupancyDiagnosticTick[kind]=tick end
    g.pathCursors=g.pathCursors or {}
    local first=g.pathCursors[kind] or 1
    for step=0,size(offsets)-1 do
        local index=math.mod(first+step-1,size(offsets))+1
        local d=offsets[index]
        local candidateDistance=dist*(d[3] or 1)
        local x,z=center[1]+d[1]*candidateDistance,center[3]+d[2]*candidateDistance
        local valid=x-radius>=minX and z-radius>=minZ
            and x+radius<=maxX and z+radius<=maxZ
        if not valid then rejected.bounds=rejected.bounds+1 end
        if valid and origin and not includeCenter then
            for _,u in ipairs(units) do
                if distance(position(u),{x,0,z})<=((radius+3)*(radius+3)) then
                    valid=false; rejected.too_close=rejected.too_close+1; break
                end
            end
        end
        if valid then
            for _,r in ipairs(stagingReservations) do
                local relevant=stageReservationActive(r)
                if relevant and ignored and r.members then
                    relevant=false
                    for _,e in ipairs(r.members) do
                        if e.memberActive and not ignored[e.object] then relevant=true; break end
                    end
                end
                local dx,dz=x-r.x,z-r.z; local separation=radius+r.radius+2
                if relevant and dx*dx+dz*dz<separation*separation then valid=false; rejected.reserved=rejected.reserved+1; break end
            end
        end
        if valid then
            -- One shared deterministic query budget across all runtimes/armies
            -- in this sim tick prevents dense maps/groups multiplying scans.
            if areaQueryTick~=tick then areaQueryTick=tick; areaQueriesRemaining=AREA_QUERIES_PER_TICK end
            if areaQueriesRemaining<=0 then return nil,nil,'query_pending' end
            areaQueriesRemaining=areaQueriesRemaining-1
            -- Rectangle query is intentionally conservative; pure air may
            -- ignore mobile ground units but never structures or aircraft.
            local ok,nearby=pcall(function() return GetUnitsInRect(x-radius-6,z-radius-6,x+radius+6,z+radius+6) end)
            if not ok or (nearby~=nil and type(nearby)~='table') then valid=false; rejected.query=rejected.query+1
            elseif nearby then
                for _,u in ipairs(nearby) do
                    if not ignored or not ignored[u] then
                        -- A pure air squad can pass over mobile ground units;
                        -- idle aircraft yield to them. Still avoid all buildings,
                        -- other aircraft and unknown/non-mobile entities.
                        local groundMobile=airOnly and EntityCategoryContains(categories.MOBILE,u)
                            and not EntityCategoryContains(categories.AIR,u)
                            and not EntityCategoryContains(categories.STRUCTURE,u)
                            and not EntityCategoryContains(categories.FACTORY,u)
                        if not groundMobile then
                            valid=false; rejected.occupied=rejected.occupied+1
                            if sample then
                                -- Diagnostic failures must never change the decision or fault the group.
                                pcall(function()
                                    local function value(fn)
                                        local ok,v=pcall(fn)
                                        if not ok or (type(v)~='number' and type(v)~='string' and type(v)~='boolean') then return '?' end
                                        return tostring(v)
                                    end
                                    LOG('[PSG_OCCUPANCY] tick='..tick..' army='..tostring(g.army)
                                        ..' group='..tostring(g.id)..' kind='..kind..' candidate='..index
                                        ..' x='..x..' z='..z..' radius='..radius..' dist='..dist
                                        ..' entity='..value(function() return u:GetEntityId() end)
                                        ..' owner='..value(function() return u:GetArmy() end)
                                        ..' bp='..value(function() return u:GetBlueprint().BlueprintId end)
                                        ..' mobile='..value(function() return EntityCategoryContains(categories.MOBILE,u) end)
                                        ..' air='..value(function() return EntityCategoryContains(categories.AIR,u) end)
                                        ..' structure='..value(function() return EntityCategoryContains(categories.STRUCTURE,u) end)
                                        ..' factory='..value(function() return EntityCategoryContains(categories.FACTORY,u) end))
                                end)
                            end
                            break
                        end
                    end
                end
            end
        end
        if valid then
            -- Land staging must not deliberately select open water. This is
            -- not a pathability check; actual navigation remains with FAF.
            local ok,point=pcall(function()
                if not allowWater and GetSurfaceHeight(x,z)>GetTerrainHeight(x,z)+0.25 then return nil end
                return checkedPoint({x,0,z})
            end)
            if ok and point then
                local reachable,why=pathProbe(self,g,units,point,kind,index)
                if reachable then g.pathCursors[kind]=nil; return point,radius end
                if why=='path_unreachable' then
                    g.pathCursors[kind]=math.mod(index,size(offsets))+1
                end
                return nil,nil,why
            end
            rejected.water=rejected.water+1
        end
    end
    return nil,nil,'bounds='..rejected.bounds..',reserved='..rejected.reserved
        ..',occupied='..rejected.occupied..',water_or_point='..rejected.water..',query='..rejected.query..',too_close='..rejected.too_close
end
function Methods:StageFactoryExit(g)
    local tick=GetGameTick()
    if g.lastStageAttempt and tick-g.lastStageAttempt<STAGE_INTERVAL then return end
    -- One factory per attempt; the cursor prevents a large factory group from
    -- multiplying work by factories * tracked units in a single tick.
    if size(g.factories)==0 then return end
    g.stageCursor=math.mod(g.stageCursor or 0,size(g.factories))+1
    local rec=g.factories[g.stageCursor]
    g.lastStageAttempt=tick
    local units,entries={},{}
    local fp=position(rec.object)
    local held,near=0,0
    for _,e in ipairs(g.units) do
        if e.phase=='held' and not e.staged and rawequal(e.producer,rec.object) then
            held=held+1
            if distance(position(e.object),fp)<=(STAGE_EXIT_RADIUS*STAGE_EXIT_RADIUS) then near=near+1 end
        end
        if e.phase=='held' and not e.staged and rawequal(e.producer,rec.object)
            and e.heldTick and tick-e.heldTick>=STAGE_DELAY
            and distance(position(e.object),fp)<=(STAGE_EXIT_RADIUS*STAGE_EXIT_RADIUS)
            and g.required[e.blueprint]
            and EntityCategoryContains(categories.LAND,e.object)
            and size(queue(e.object))==0 then
            table.insert(units,e.object); table.insert(entries,e)
            if size(units)>=STAGE_MAX_BATCH then break end
        end
    end
    if size(units)==0 then
        if held>0 and (not g.lastStageDiagnostic or tick-g.lastStageDiagnostic>=300) then
            g.lastStageDiagnostic=tick
            LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event=stage_no_eligible factory='..tostring(rec.object:GetEntityId())
                ..' held='..tostring(held)..' near='..tostring(near)..' exit_radius='..tostring(STAGE_EXIT_RADIUS))
        end
        return
    end
    local target,radius,reason=safeStagingPoint(self,g,units,nil,false,false,fp,false)
    if not target then
        g.assemblyStatus=reason=='query_pending' and 'area_checks_pending'
            or reason=='path_pending' and 'path_pending'
            or reason=='oversized' and 'oversized'
            or reason=='reservation_budget' and 'reservation_budget' or 'no_safe_area'
        LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event=stage_no_safe_area factory='..tostring(rec.object:GetEntityId())..' reason='..tostring(reason))
        return
    end
    g.assemblyStatus=nil
    local res={group=g,x=target[1],z=target[3],radius=radius,activeCount=size(entries),members=entries}
    table.insert(stagingReservations,res)
    -- Mark before issuing: a partial engine error must not cause retry.
    for _,e in ipairs(entries) do
        e.phase='staging'; e.stagingArea=res
        e.stage={target=target,started=tick,radius=radius,baseline=nil}
    end
    IssueFormMove(units,target,g.formation,0)
    for _,e in ipairs(entries) do e.stage.baseline=captureBaseline(e.object) end
    LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event=stage_move factory='..tostring(rec.object:GetEntityId())
        ..' units='..tostring(size(units))..' factory_x='..tostring(fp[1])..' factory_z='..tostring(fp[3])..' x='..tostring(target[1])..' z='..tostring(target[3])..' radius='..tostring(radius))
end
function Runtime.New()
    return setmetatable({groups={}, bindings={}, current={}, nextId=0, productionLocks={},
        seen=setmetatable({}, {__mode='k'})}, Methods)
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
    local ok,id=pcall(function() return u and u:GetEntityId() end)
    return ok and diagnosticScalar(id) or '?'
end
function Methods:UpgradeDiagnostic(g,phase,f,other,pending)
    g.upgradeDiagnostics=(g.upgradeDiagnostics or 0)+1
    if g.upgradeDiagnostics>100 then return end
    pcall(function()
        local prefix='[PSG_UPGRADE] tick='..tostring(GetGameTick())..' group='..tostring(g.id)
            ..' phase='..phase..' factory='..diagnosticId(f)..' other='..diagnosticId(other)
            ..' previous_pending='..diagnosticId(pending)..' root='..diagnosticId(g.root)
        local okN,n=pcall(function() return f:GetNumBuildOrders(categories.ALLUNITS) end)
        local okF,focus=pcall(function() return f:GetFocusUnit() end)
        local okS,building=pcall(function() return f:IsUnitState('Building') end)
        local bp,frac='?','?'
        if okF and focus then
            local okB,v=pcall(function() return focus:GetBlueprint().BlueprintId end); if okB then bp=diagnosticScalar(v) end
            local okP,vp=pcall(function() return focus:GetFractionComplete() end); if okP then frac=diagnosticScalar(vp) end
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
        local okQ,q=pcall(function() return f:GetCommandQueue() end)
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
    -- Prevent any already-observed in-flight start from being enrolled after
    -- this fault, but retain its exact callback identity until settlement.
    for _,rec in ipairs(g.factories or {}) do if rec.pending then rec.collectPending=false end end
    g.pathChecks=nil; g.pathCursors=nil
    g.fault = reason
    g.paused = true
    WARN('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' fault=' .. tostring(reason))
end
function Methods:GuardValid(rec)
    local g, f = rec.group, rec.object
    if rec.retired or not g.enabled or not own(g.root, g.army) or not own(f, g.army) then return false end
    if rec.automatic and not automaticProducer(f) then return false end
    if g.root:GetGuardedUnit() ~= nil then return false end
    return rawequal(f, g.root) or rawequal(f:GetGuardedUnit(), g.root)
end
function Methods:Install(g, f, automatic)
    local prior = self.bindings[f]
    if prior and prior.group.enabled and not prior.retired then return false, 'factory_already_registered' end
    -- Rebinding would retarget a callback record away from the group/generation
    -- that observed its active start. Wait for the exact built/fail callback;
    -- never transfer an ambiguous in-progress obligation to a new group.
    if prior and prior.pending~=nil then return false,'factory_pending_rebind' end
    if not prior and size(g.factories)>=MAX_GROUP_FACTORIES then return false,'factory_registry_budget' end
    if not self:GuardValid({group=g,object=f}) then return false, 'direct_guard_required' end
    -- Rebind an existing watch instead of stacking native callbacks on rejoin.
    local rec=prior or {object=f}
    rec.group=g; rec.retired=false; rec.automatic=automatic==true
    rec.pending=nil; rec.collectPending=nil
    g.catalogue=nil
    self.bindings[f] = rec
    table.insert(g.factories, rec)
    if rec.watched then return true end
    rec.watched=true
    local function safe(fn, settlePendingAfterRetire)
        return function(a, b)
            local g=rec.group
            -- Native callback APIs do not expose removal. A retired helper's
            -- watcher stays inert except for its exact already-observed build,
            -- which must be allowed to complete and enter the ledger.
            local currentPending=rec.pending~=nil and (rawequal(b,rec.pending) or b==nil)
            local pendingCallback=rec.retired and currentPending
            local failedPending=rec.retired and rec.pending~=nil and b==nil
            if (rec.retired and not pendingCallback and not failedPending)
                or (not g.enabled and not currentPending)
                or (g.fault and not currentPending) or self.bindings[f] ~= rec then return end
            local ok, err = pcall(function()
                if rec.automatic and not rec.retired and not rec.upgradePending and not rec.upgradeWaiting
                    and not self:GuardValid(rec) then
                    self:RetireHelper(g,rec)
                    -- A Guard change retires future starts, but the exact build
                    -- already observed by this watcher must still settle. Keep
                    -- its matching built/failed callback alive, then allow rebind.
                    if not (settlePendingAfterRetire and currentPending) then return end
                end
                fn(a,b)
                if rec.retired and rec.pending==nil and g.retiredWatchers then g.retiredWatchers[rec]=nil end
                local okDead,dead=pcall(function() return rec.object.Dead end)
                if rec.retired and rec.pending==nil and okDead and dead and self.bindings[f]==rec then
                    self.bindings[f]=nil
                end
            end)
            if not ok then self:Fail(g, tostring(err)) end
        end
    end
    f:AddOnStartBuildCallback(safe(function(source, u)
        local g=rec.group
        if not rawequal(source, f) or not self:GuardValid(rec) then error('factory_changed') end
        if not own(u, g.army) then error('build_owner_unknown') end
        if rawequal(rec.pending,u) then return end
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
        local p=g.production
        if p then
            local bp=u:GetBlueprint().BlueprintId
            if self:Wanted(g,bp) then
                local accounted=(p.observedCounts and p.observedCounts[bp] or 0)
                if (p.issued[bp] or 0)-(p.issueEvidence and p.issueEvidence[bp] or 0)>accounted then
                    p.observedCounts=p.observedCounts or {}
                    p.observedCounts[bp]=accounted+1
                end
                -- A callback alone has no order provenance. Spend a reservation
                -- only when the complete native queue snapshot shows that this
                -- exact blueprint's queued order was consumed since the prior
                -- observation. Missing/partial snapshots never grant credit.
                consumeIssueEvidence(p,g.root,bp)
                if p.active[u]==nil then p.activeOrder=p.activeOrder or {}; table.insert(p.activeOrder,u) end
                p.active[u]=bp
            end
        end
        self:Trace(g,'start',u)
        pcall(function() LOG('[PSG_BUILD] tick='..GetGameTick()..' group='..g.id..' factory='..diagnosticId(f)..' unit='..diagnosticId(u)..' bp='..diagnosticScalar(u:GetBlueprint().BlueprintId)) end)
    end))
    f:AddOnUnitBuiltCallback(safe(function(source, u)
        local g=rec.group
        if not rawequal(source,f) then error('factory_changed') end
        -- FAF can change the Guard relationship as part of an upgrade. The
        -- paired factory result still needs validation below; do not discard
        -- its completion just because Guard has changed in the meantime.
        if not rec.upgradePending and not rec.retired and g.enabled and not g.fault
            and not self:GuardValid(rec) then error('factory_changed') end
        -- For an exact pending pair, source identity was validated at start.
        -- The producer may since have died/transferred; only the completed
        -- object's current owner decides whether it can be collected.
        if rec.upgradePending and not own(f,g.army) then error('factory_changed') end
        -- An in-progress build at enrollment was never observed: do not claim it.
        if not rec.pending then g.skipped = g.skipped + 1; return end
        if not rawequal(rec.pending, u) then error('build_pair_mismatch') end
        rec.pending = nil
        if rawequal(rec.upgradePending,u) then
            self:UpgradeDiagnostic(g,'upgrade_complete',f,u,nil)
            rec.upgradePending=nil; rec.collectPending=nil
            local ok,upgrading=pcall(function() return f:IsUnitState('Upgrading') end)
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
        local collect=rec.collectPending~=false; rec.collectPending=nil
        local p=g.production
        local bp=u:GetBlueprint().BlueprintId
        if p and g.enabled and not g.fault and collect and self:Wanted(g,bp) then
            consumeIssueEvidence(p,g.root,bp)
        end
        if p and p.active[u] then
            removeActive(p,u)
            if not own(u,g.army) or u:GetFractionComplete()~=1 then p.blocked='build_cancelled' end
        end
        if not g.enabled or g.fault then g.skipped=g.skipped+1; return end
        if not collect then g.skipped=g.skipped+1; return end
        if self.seen[u] then error('duplicate_built_object') end
        self.seen[u] = true
        if not own(u, g.army) or u:GetFractionComplete() ~= 1 or not mobile(u) then return end
        if not self:Wanted(g,bp) then return end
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
            phase='exit', tick=GetGameTick(),memberActive=true})
        self:Trace(g,'collected_waiting_exit',u)
    end, true), categories.ALLUNITS)
    local invalidate = safe(function(source)
        if not rawequal(source, f) then error('factory_identity_unknown') end
        if rec.upgradeWaiting then return end
        if rec.automatic then self:RetireHelper(rec.group,rec); return end
        error('factory_lifecycle_changed')
    end)
    f:AddUnitCallback(safe(function()
        local g=rec.group
        if rec.upgradePending then
            self:UpgradeDiagnostic(g,'upgrade_failed',f,rec.upgradePending,rec.pending)
            rec.upgradePending=nil; rec.upgradeOrderObserved=nil; rec.pending=nil; rec.collectPending=nil
            self:Trace(g,'factory_upgrade_cancelled',f)
            return
        end
        local p=g.production
        local failed=rec.pending
        if p and failed then
            -- OnFailedToBuild is a positive native cancellation/failure event
            -- for the exact pending object. Remove only that commitment; never
            -- clear the factory queue or decrement an unrelated blueprint.
            local bp=p.active[failed]
            if bp then removeActive(p,failed); p.cancellations=(p.cancellations or 0)+1 end
            rec.pending=nil; rec.collectPending=nil
            if p.blocked=='build_cancelled' then p.blocked=nil; p.status='ready' end
        elseif p and p.enabled then
            -- Missing identity is not proof that any particular reservation
            -- vanished. Preserve and mark the ledger ambiguous; a later
            -- same-blueprint callback cannot infer its missing provenance.
            for bp,n in pairs(p.issued or {}) do if n>0 then markUncertainReservations(p,bp) end end
            p.blocked='unknown_result'
        end
    end, true), 'OnFailedToBuild')
    f:AddUnitCallback(invalidate, 'OnKilled')
    f:AddUnitCallback(invalidate, 'OnGiven')
    f:AddUnitCallback(invalidate, 'OnCaptured')
    return true
end
-- Auto-discovery is rooted ONLY at an explicitly registered factory.
-- No global unit scan or Guard orders; engineers are never enrolled.
function Methods:RetireHelper(g,rec)
    if rec.retired or rawequal(rec.object,g.root) then return end
    rec.retired=true
    if rec.pending~=nil then
        g.retiredWatchers=g.retiredWatchers or {}
        g.retiredWatchers[rec]=true
    end
    -- Do not revoke already-started builds or live members merely because a
    -- helper's Guard link changed. Its callbacks stay as a one-record watcher
    -- for rec.pending; no future starts are enrolled. Existing member identity
    -- remains authoritative and producer refs are intentionally retained.
    for i=size(g.factories),1,-1 do if g.factories[i]==rec then table.remove(g.factories,i) end end
    g.catalogue=nil; g.revision=(g.revision or 0)+1
    if g.production and g.production.enabled then g.production.blocked='guard_changed' end
    if rec.object.Dead and rec.pending==nil and not rec.upgradePending then self.bindings[rec.object]=nil end
end
function Methods:DiscoverHelpers(g)
    if not g.enabled or g.fault or (g.pendingFactoryUpgrades and size(g.pendingFactoryUpgrades)>0) or not own(g.root,g.army) then return end
    if g.guardRetryTick and GetGameTick()<g.guardRetryTick then return end
    if not g.root.GetGuards then g.discoveryStatus='unavailable'; g.guardRetryTick=GetGameTick()+100; return end
    if not g.guardSnapshot then
        local list=g.root:GetGuards()
        if type(list)~='table' then
            g.discoveryStatus='unavailable'; g.guardRetryTick=GetGameTick()+100
            if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
            return
        end
        if size(list)>MAX_GUARD_SNAPSHOT then
            -- Never materialize/scan an unbounded helper graph. This is an
            -- explicit incomplete state, not an empty snapshot or a reason to
            -- claim that no helper is producing.
            g.discoveryStatus='conflict'; g.guardRetryTick=GetGameTick()+100
            if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
            return
        end
        if not denseArray(list,MAX_GUARD_SNAPSHOT) then
            g.discoveryStatus='unavailable'; g.guardRetryTick=GetGameTick()+100
            if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
            return
        end
        g.guardRetryTick=nil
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
                if not prior or prior.retired or not prior.group.enabled then
                    local ok=self:Install(g,f,true)
                    if ok then
                        g.revision=(g.revision or 0)+1
                        if g.production and g.production.enabled then g.production.blocked='guard_changed' end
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
function Methods:Wanted(g,bp)
    if g.completed then return false end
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
    local ok, q = pcall(function() return g.root:GetCommandQueue() end)
    if not ok or type(q) ~= 'table' then return nil end
    local route, skipped = routeFromQueue(q, g.rally)
    if skipped > 0 then
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id)
            .. ' event=entity_target_skipped source=factory count=' .. tostring(skipped)
            .. ' note=entity_targeted_commands_cannot_be_reproduced_as_group_orders')
    end
    return route
end
function Methods:Route(g)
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
    -- Inherited unit queue (baseline): a snapshot captured at collection time.
    -- Does NOT reflect factory route changes made after the unit rolled off
    -- the pad. Last resort.
    for _,e in ipairs(g.units) do
        if self:OwnedQueue(e.baseline) then
            local native, skipped=routeFromQueue(e.baseline, g.rally)
            if skipped > 0 then
                LOG('[PSG_PLAYTEST] group=' .. tostring(g.id)
                    .. ' event=entity_target_skipped source=baseline count=' .. tostring(skipped))
            end
            if size(native)>0 then
                g.nativeRouteCache=self:Copy(native)
                return native
            end
        end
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
        local factoryQ='nil'
        if factory~=nil then factoryQ='readable_empty' end
        local obsState='none'
        if obs then
            obsState=tostring(obs.status) .. '/route=' .. tostring(size(obs.route or {}))
                .. '/age=' .. tostring(tick-(obs.observedTick or 0))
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
    return route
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
function Methods:Activate(g)
    local plan=g.plans[g.planIndex]
    g.template=plan and plan.items or {}; g.required={}
    for _,item in ipairs(g.template) do g.required[item.blueprint]=item.count end
    if plan then g.formation=plan.formation or 'GrowthFormation' end
end
function Methods:Advance(g)
    if g.pendingPlans then
        g.plans=g.pendingPlans; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    else
        g.planRepeat=g.planRepeat+1
        if g.planRepeat>(g.plans[g.planIndex].repeats or 1) then
            g.planRepeat=1
            if g.planIndex<size(g.plans) then g.planIndex=g.planIndex+1
            elseif g.cycleList==false then
                g.completed=true; g.paused=true
                g.released=g.released+size(g.units); retireAll(g.units); g.units={}
            else g.planIndex=1 end
        end
    end
    self:Activate(g)
    local kept={}
    for _,e in ipairs(g.units) do
        if self:Wanted(g,e.blueprint) then table.insert(kept,e)
        else g.released=g.released+1 end
    end
    retireRemoved(g.units,kept)
    g.units=kept
end
-- Kept as a no-op tombstone: the runtime no longer blocks command queues.
-- SetBlockCommandQueue cannot be used here because the engine issues the
-- factory move-off after the built callbacks, so any block freezes the unit
-- on the pad and starves the build slot (game_28266423).
function Methods:UnblockAll(g) end
function Methods:Buildable(g,bp)
    if type(bp)~='string' or string.len(bp)==0 or string.len(bp)>64 then return false end
    for _,rec in ipairs(g.factories) do
        -- Invalid/mod-removed definitions must not abort the whole Sync.
        local ok,result=pcall(function() return rec.object:CanBuild(bp) end)
        if ok and result then return true end
    end
    return false
end
function Methods:SavePlans(g,plans,immediate)
    if type(plans)~='table' or size(plans)<1 or size(plans)>16 then return Msg('invalid_plan') end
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
                or not self:Buildable(g,item.blueprint) then return Msg('invalid_plan') end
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
    local first=clean[1]; local same=size(first.items)==size(g.template)
    for _,item in ipairs(first.items) do if g.required[item.blueprint]~=item.count then same=false end end
    if same and size(self:Route(g))==0 then immediate=true end
    -- Keep an in-progress composition stable; new sequence starts after dispatch.
    if not immediate and not g.completed and size(g.units)>0 and size(g.template)>0 then g.pendingPlans=clean; g.revision=(g.revision or 0)+1; return Msg('plans_pending') end
    if g.production and g.production.enabled and (g.production.issuedCalls or 0)>0 then g.production.blocked='plan_changed' end
    g.plans=clean; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    if g.completed then g.paused=false end
    g.completed=false; g.assemblyStatus=nil; g.revision=(g.revision or 0)+1; self:Activate(g)
    local kept={}
    for _,e in ipairs(g.units) do
        if self:Wanted(g,e.blueprint) then table.insert(kept,e)
        else g.released=g.released+1 end
    end
    retireRemoved(g.units,kept)
    g.units=kept
    return Msg('plans_saved')
end
function Methods:Catalogue(g)
    if g.catalogue then return self:Copy(g.catalogue) end
    local list,seen={},{}
    -- FAF can index __blueprints numerically as well as by aliases. The key
    -- is not a unit ID. Prefer the definition's canonical BlueprintId.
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
    table.sort(list); g.catalogue=list
    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' catalogue_units=' .. size(list))
    return self:Copy(list)
end
function Methods:Configure(army, f)
    if not own(f, army) or not factory(f) or f:GetGuardedUnit() then
        return Msg('m01')
    end
    local prior = self.bindings[f]
    if prior and prior.pending~=nil then return Msg('factory_pending_rebind') end
    if prior and prior.group.enabled then
        self.current[army] = prior.group
        return Msg('opened',{prior.group.id})
    end
    local template = candidate(queue(f))
    template=template or {}
    if self.nextId >= 256 then return Msg('m04') end
    self.nextId = self.nextId + 1
    local g = {id=self.nextId, army=army, root=f, enabled=true, paused=false,
        required={}, template=template, units={}, factories={}, route={},
        sent=0, released=0, skipped=0, formation='GrowthFormation',
        cycleList=true, completed=false, revision=1}
    g.plans={}
    if size(template)>0 then g.plans={{items=template,repeats=1,formation=g.formation}} end
    g.planIndex=1; g.planRepeat=1
    for _, e in ipairs(template) do g.required[e.blueprint] = e.count end
    local native=f:GetRallyPoint()
    if native then g.rally=checkedPoint(native); g.nativeRally=self:Copy(g.rally) end
    table.insert(self.groups, g)
    self.current[army] = g
    local ok, why = self:Install(g, f)
    if not ok then g.enabled=false; return why end
    return Msg('m05')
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
    table.remove(upgrades,index); rec.upgradeWaiting=nil
    if not own(new,g.army) or not factory(new) or new:GetFractionComplete()~=1 then
        self:Fail(g,'factory_lifecycle_changed'); return true
    end
    local isRoot=rawequal(old,g.root)
    local wasAutomatic=rec.automatic
    rec.retired=true; rec.pending=nil; rec.collectPending=nil
    if self.bindings[old]==rec then self.bindings[old]=nil end
    for i=size(g.factories),1,-1 do if g.factories[i]==rec then table.remove(g.factories,i) end end
    if isRoot then
        g.root=new
        if self.productionLocks[old] then
            self.productionLocks[new]=self.productionLocks[old]
            self.productionLocks[old]=nil
        end
    end
    local canAttach=isRoot or (rawequal(new:GetGuardedUnit(),g.root)
        and (not wasAutomatic or automaticProducer(new)))
    if canAttach then
        local ok=self:Install(g,new,wasAutomatic)
        if not ok then self:Fail(g,'factory_or_guard_changed'); return true end
        for _,e in ipairs(g.units) do if rawequal(e.producer,old) then e.producer=new end end
    else
        -- Do not fabricate a Guard connection or enroll new work. Preserve
        -- exact members already observed from the old producer; the old native
        -- object may be destroyed, so disable producer-dependent exit staging.
        for _,e in ipairs(g.units) do if rawequal(e.producer,old) then e.producer=nil end end
        if g.production and g.production.enabled then g.production.blocked='guard_changed' end
    end
    g.catalogue=nil; g.guardSnapshot=nil; g.guardCursor=nil
    g.discoveryStatus='waiting'; g.nativeObservation=nil; g.nativeRouteCache=nil
    g.revision=(g.revision or 0)+1
    self:UpgradeDiagnostic(g,'upgrade_inherited',new,old,nil)
    self:Trace(g,'factory_upgrade_inherited',new)
    return true
end
function Methods:TickGroup(g)
    g.stageNeeded=false
    if not g.enabled or g.fault then return end
    if g.pendingFactoryUpgrades and size(g.pendingFactoryUpgrades)>0 then
        self:FinishFactoryUpgrade(g)
        return
    end
    for i=size(g.factories),1,-1 do
        local rec=g.factories[i]
        if not rec.upgradePending and not rec.upgradeWaiting and not self:GuardValid(rec) then
            if rec.automatic then self:RetireHelper(g,rec)
            else
                local ok,id=pcall(function() return rec.object:GetEntityId() end)
                g.faultFactory=ok and id or 0; g.faultRoot=rawequal(rec.object,g.root)
                self:Fail(g, 'factory_or_guard_changed'); return
            end
        end
    end
    local native=checkedPoint(g.root:GetRallyPoint())
    if native and (not g.nativeRally or distance(native,g.nativeRally)>1) then
        if g.nativeCandidate and distance(native,g.nativeCandidate)<=1 then g.nativeSamples=g.nativeSamples+1
        else g.nativeCandidate=native; g.nativeSamples=1 end
        -- Debounce engine roll-off/transient rally readings; never release the
        -- whole buffer for an invalid coordinate or every repeated poll.
        if g.nativeSamples>=3 then
            g.nativeRally=native; g.nativeCandidate=nil; g.nativeSamples=0
            if not g.rally or distance(native,g.rally)>1 then
                -- A rally edit changes geometry, not ownership. Keep the exact
                -- registry and let the next bounded candidate search use the
                -- new rally; never release members or invalidate their ledger.
                self:UnblockAll(g)
                g.lastDispatchAttempt=nil; g.lastStageAttempt=nil; g.assemblyStatus=nil
                g.rally=native
                self:Trace(g,'native_rally_adopted',g.root)
            end
        end
    else g.nativeCandidate=nil; g.nativeSamples=0 end

    -- Stock roll-off remains untouched. Once clear, candidates are held.
    -- If a factory exit stays occupied while a template is incomplete, only
    -- our tracked units are sent as a bounded group to a reserved empty area.
    -- A stage move is not retried; changed queues, failed moves and timeouts
    -- release the unit. Completed templates receive one group dispatch and
    -- the current factory route; sent squads are never commanded again.

    local kept = {}
    for _, e in ipairs(g.units) do
        local u = e.object
        local keep = own(u, g.army) and u:GetFractionComplete() == 1
        if keep and g.rally then
            if e.baseline == nil then
                e.baseline = captureBaseline(u)
                if e.baseline then
                    self:Trace(g,'baseline_observed',u)
                end
            end
            local q = queue(u)
            local attached = u:IsUnitState('Attached') == true

            -- Phase 'exit': the engine is rolling the unit off the pad. Give it
            -- time to finish the штатный move-off, then, if it stalls near the
            -- factory in an idle state, re-issue a helping Move toward the
            -- factory rally (game_28270617). Retries are spaced 5 s apart and
            -- the whole effort is capped at ~1 minute; after that the unit is
            -- released so production is not silently stalled. The mechanism
            -- never touches attached units, held units, or units that already
            -- received a manual player order.
            if not e.departed then
                if not attached and GetGameTick() - e.tick >= 20
                    and (not e.producer or not own(e.producer,g.army)
                        or distance(position(u), position(e.producer)) >= 36) then
                    e.departed = true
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
                    if g.rally and age >= EXIT_NUDGE_FIRST and age <= EXIT_NUDGE_TIMEOUT
                        and not attached and size(q) == 0
                        and u:IsUnitState('Idle') == true then
                        if not e.exitNudge then e.exitNudge = { attempts = 0 } end
                        if not e.exitNudge.lastTick or GetGameTick() - e.exitNudge.lastTick >= EXIT_NUDGE_INTERVAL then
                            e.exitNudge.attempts = e.exitNudge.attempts + 1
                            e.exitNudge.lastTick = GetGameTick()
                            e.exitNudge.pos = g.rally
                            IssueMove({u}, g.rally)
                            self:Trace(g,'exit_nudge',u)
                            LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=exit_nudge'
                                .. ' unit=' .. tostring(u:GetEntityId())
                                .. ' attempt=' .. tostring(e.exitNudge.attempts))
                        end
                    end
                    if age > EXIT_NUDGE_TIMEOUT then
                        -- One minute of nudging did not free the unit (or the
                        -- unit never became idle at all). Release it so the
                        -- budget is not silently stalled, and log the result.
                        keep = false; g.released = g.released + 1
                        if g.production and g.production.enabled then g.production.blocked = 'candidate_stuck_exit' end
                        self:Trace(g,'exit_stuck_released',u)
                        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=exit_stuck_released'
                            .. ' unit=' .. tostring(u:GetEntityId())
                            .. ' attempts=' .. tostring(e.exitNudge and e.exitNudge.attempts or 0)
                            .. ' reason=timeout')
                    end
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
            local foreign = e.commanded and not (e.stage and queueClean(e.stage.baseline,u) or (not e.stage and queueIsOurMove(q, nil)))
                or (not e.commanded and playerOverride(e.baseline, u)
                    and not isOurNudgeMove(q, e.exitNudge and e.exitNudge.pos))
            if keep and foreign then
                keep = false; g.released = g.released + 1
                if g.production and g.production.enabled then g.production.blocked = 'candidate_released' end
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

            if keep and e.stage then
                if size(q)==0 then
                    if distance(position(u),e.stage.target)<=((e.stage.radius+3)*(e.stage.radius+3)) then
                        e.phase='held'; e.staged=true; e.stage=nil
                        self:Trace(g,'stage_arrived',u)
                    else
                        -- Empty queue away from the destination could be Stop or
                        -- failed pathing. Never reissue or take over this unit.
                        keep=false; g.released=g.released+1
                        if g.production and g.production.enabled then g.production.blocked='candidate_released' end
                        self:Trace(g,'stage_stopped_released',u)
                    end
                elseif GetGameTick()-e.stage.started>STAGE_TIMEOUT then
                    keep=false; g.released=g.released+1
                    if g.production and g.production.enabled then g.production.blocked='candidate_timeout' end
                    self:Trace(g,'stage_timeout_released',u)
                end
            end
            if keep and e.departed and not e.stage then
                -- Take over once: clear the inherited queue (rally approach +
                -- patrol tail) so the unit does not start patrolling alone.
                -- No individual move is issued -- the unit simply holds here
                -- until the squad is complete, then receives one group
                -- IssueFormMove to a point near the rally.
                if not e.commanded then
                    IssueClearCommands({u})
                    e.commanded = true
                    e.heldTick = GetGameTick()
                    q = queue(u)
                    self:Trace(g,'squad_taken_over',u)
                end
                e.phase = 'held'
            end

        end
        if keep then table.insert(kept, e) end
    end
    retireRemoved(g.units,kept)
    g.units=kept
    local route=self:Route(g)
    if g.paused or not g.rally or size(route)==0 or size(g.template)==0 then return end
    local counts, chosen, selected = {}, {}, {}
    for _, e in ipairs(g.units) do
        -- A unit is ready for dispatch when it is held (departed and cleared).
        -- No per-unit position test: the engine handles formation and movement
        -- after the group IssueFormMove. The keep loop above already released
        -- any unit whose queue was not ours or was overridden by the player.
        if e.phase == 'held'
            and g.required[e.blueprint] and (counts[e.blueprint] or 0) < g.required[e.blueprint] then
            if not e.reportedReady then self:Trace(g,'ready_held',e.object); e.reportedReady=true end
            counts[e.blueprint] = (counts[e.blueprint] or 0)+1
            table.insert(chosen,e.object); selected[e.object]=true
        end
    end
    if not g.lastReadiness or GetGameTick()-g.lastReadiness>=100 then
        g.lastReadiness=GetGameTick()
        local parts={}
        for _,t in ipairs(g.template) do table.insert(parts,t.blueprint .. ':' .. tostring(counts[t.blueprint] or 0) .. '/' .. tostring(t.count)) end
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' ready=' .. table.concat(parts,',')
            .. ' radius=' .. tostring(self:Radius(g)))
    end
    for bp, n in pairs(g.required) do
        if (counts[bp] or 0) < n then g.stageNeeded=true; return end
    end
    -- No re-check needed: the keep loop above already released any unit whose
    -- queue was not ours. Skipping the check avoids reading the queue twice.

    -- Do not replace the squad's queues until a destination has passed the
    -- same bounded occupancy/reservation checks as intermediate staging.
    if g.lastDispatchAttempt and GetGameTick()-g.lastDispatchAttempt<STAGE_INTERVAL then return end
    local allLand,allAir=true,true
    for _,u in ipairs(chosen) do
        if not EntityCategoryContains(categories.LAND,u) then allLand=false end
        if not EntityCategoryContains(categories.AIR,u) or EntityCategoryContains(categories.LAND,u)
            or EntityCategoryContains(categories.NAVAL,u) then allAir=false end
    end
    local destination,radius,reason=safeStagingPoint(self,g,chosen,selected,not allLand,allAir,g.rally,true)
    if not destination then
        g.assemblyStatus=reason=='query_pending' and 'area_checks_pending'
            or reason=='path_pending' and 'path_pending'
            or reason=='oversized' and 'oversized'
            or reason=='reservation_budget' and 'reservation_budget' or 'no_safe_area'
        if reason~='path_pending' then g.lastDispatchAttempt=GetGameTick() end
        if reason=='path_pending' then return end
        LOG('[PSG_PLAYTEST] group='..tostring(g.id)..' event=dispatch_no_safe_area reason='..tostring(reason)..' air='..tostring(allAir))
        return
    end
    g.assemblyStatus=nil
    g.lastDispatchAttempt=GetGameTick()
    -- Short-lived reservation prevents another group selecting the same area
    -- while this group is starting to move. No sent-unit orders are revisited.
    table.insert(stagingReservations,{x=destination[1],z=destination[3],radius=radius,expires=GetGameTick()+150})
    -- Retire BEFORE native orders. On a partial error, never retry this batch.
    kept={}
    for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
    retireRemoved(g.units,kept)
    g.units=kept
    IssueClearCommands(chosen)
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=formation_destination'
        .. ' batch=' .. tostring((g.sent or 0)+1) .. ' radius=' .. tostring(radius)
        .. ' rally_x=' .. tostring(g.rally[1]) .. ' rally_z=' .. tostring(g.rally[3])
        .. ' x=' .. tostring(destination[1]) .. ' z=' .. tostring(destination[3]))
    IssueFormMove(chosen, destination, g.formation, 0)
    for _, step in ipairs(route) do
        if step.action == 'patrol' then
            IssueFormPatrol(chosen,step.position,g.formation,0)
        elseif step.action == 'attack' then
            IssueFormAttack(chosen,step.position,g.formation,0)
        elseif step.action == 'aggressiveMove' then
            IssueFormAggressiveMove(chosen,step.position,g.formation,0)
        else
            IssueFormMove(chosen,step.position,g.formation,0)
        end
    end
    g.sent = g.sent+1
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' submitted_batch=' .. tostring(g.sent)
        .. ' units=' .. tostring(size(chosen)) .. ' template=' .. tostring(g.planIndex))
    self:Advance(g)
end
-- Production has one global work slot per service tick, regardless of groups.
-- Ledger reservations survive uncertain calls: no timer-based re-issuance.
function Methods:StartProduction(g,nativeRepeat,resolveLock)
    local old=g.production
    local lock=self.productionLocks[g.root]
    if lock then
        -- Locks outlive clear/disable/re-enrolment. An unknown issue cannot
        -- become a new deficit just because UI data was removed.
        local unresolved=lock.blocked~=nil
        for _,n in pairs(lock.issued) do if n>0 then unresolved=true end end
        for _ in pairs(lock.active) do unresolved=true end
        if lock.waiting then
            if not IsCommandDone or not IsCommandDone(lock.waiting) then unresolved=true end
        end
        if unresolved then
            -- The lock exists so an unknown native result is never re-ordered
            -- blindly. It must still be escapable by an explicit user decision,
            -- otherwise one aborted request disables the group for the match
            -- (game_28266174: 11 enable attempts, 7 refusals, no recovery).
            if not resolveLock then return Msg('production_unresolved') end
            -- Do not discard the lock yet. Every preflight below may still
            -- reject this attempt; only clear it when the restart commits.
        end
    end
    if old and old.enabled then return Msg('production_busy') end
    if g.root.PSGNativeRepeat~=nil then nativeRepeat=g.root.PSGNativeRepeat end
    if nativeRepeat~=false then return Msg('production_repeat') end
    if g.fault or g.completed or size(g.template)==0 then return Msg('production_not_ready') end
    if g.root.GetGuards and g.discoveryStatus~='ready' then return Msg('production_guard_waiting') end
    -- Enrol only an empty queue. Never clear/rewrite an existing player queue.
    for _,rec in ipairs(g.factories) do
        if not self:GuardValid(rec) or rec.pending then return Msg('production_queue_busy') end
        if not rec.object.GetNumBuildOrders then return Msg('production_queue_unknown') end
        local n=rec.object:GetNumBuildOrders(categories.ALLUNITS)
        if type(n)~='number' or n~=n or n<0 or n>64 then return Msg('production_queue_unknown') end
        if n>0 then return Msg('production_queue_busy') end
        local q=queue(rec.object)
        for _,c in ipairs(q) do
            if rawequal(rec.object,g.root) or c.commandType~=15 then return Msg('production_queue_busy') end
        end
    end
    for _,item in ipairs(g.template) do if not g.root:CanBuild(item.blueprint) then return Msg('invalid_plan') end end
    if resolveLock then self.productionLocks[g.root]=nil end
    g.production={enabled=true,issued={},issuedAt={},active={},issueEvidence={},observedCounts={},queueEvidence=nil,
        uncertainTypes={},uncertainIssued={},activeOrder={},nativeRepeat=nativeRepeat,status='ready',issuedCalls=0}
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
-- duplicate a native request whose fate is genuinely unknown.
-- 'unknown_result' is NOT here: it is re-evaluated every tick and clears as soon
-- as the ledger drains (see ProductionTick).
local STICKY = { unattributed_build=true, build_cancelled=true }
local function unrepresentedReservations(p,bp)
    return math.max(0,(p.issued[bp] or 0)-(p.issueEvidence and p.issueEvidence[bp] or 0))
end
local function unmatchedReservations(p,bp)
    return math.max(0,unrepresentedReservations(p,bp)-(p.observedCounts and p.observedCounts[bp] or 0))
end
markUncertainReservations=function(p,bp,count)
    if bp==nil then return end
    p.uncertainTypes=p.uncertainTypes or {}
    p.uncertainIssued=p.uncertainIssued or {}
    local issued=math.max(0,p.issued[bp] or 0)
    local already=math.max(0,p.uncertainIssued[bp] or 0)
    local unmarked=math.max(0,issued-already)
    local mark=count==nil and unmarked or math.min(unmarked,math.max(0,count))
    if mark>0 then p.uncertainIssued[bp]=already+mark end
    if (p.uncertainIssued[bp] or 0)>0 then p.uncertainTypes[bp]=true end
end
local function invalidateIssueEvidence(p)
    for bp,n in pairs(p.issueEvidence or {}) do
        if n>0 then markUncertainReservations(p,bp,n) end
    end
    p.issueEvidence={}; p.queueEvidence=nil
end
recordIssueEvidence=function(p,root,bp,requested)
    for _,n in pairs(p.issueEvidence or {}) do
        if n>0 then invalidateIssueEvidence(p); break end
    end
    local snapshot=nativeBuildQueueSnapshot(root)
    local visible=snapshot and snapshot.total or 0
    if snapshot and visible>0 and visible<=requested and snapshot.counts[bp]==visible then
        p.issueEvidence={[bp]=visible}; p.queueEvidence=snapshot
        return visible
    end
    p.issueEvidence={}; p.queueEvidence=nil
    return 0
end
consumeIssueEvidence=function(p,root,bp)
    local tickets=p.issueEvidence and (p.issueEvidence[bp] or 0) or 0
    if tickets<=0 then return false end
    local issued=math.max(0,p.issued[bp] or 0)
    local uncertain=math.max(0,p.uncertainIssued and p.uncertainIssued[bp] or 0)
    if issued<=uncertain then invalidateIssueEvidence(p); return false end
    local before=p.queueEvidence
    local current=nativeBuildQueueSnapshot(root)
    if sameBuildQueue(before,current) then return false end
    if not consumedOneBuild(before,current,bp) then
        invalidateIssueEvidence(p)
        return false
    end
    p.queueEvidence=current
    p.issueEvidence[bp]=tickets-1
    if p.issueEvidence[bp]==0 then p.issueEvidence[bp]=nil end
    p.issued[bp]=issued-1
    if p.issued[bp]==0 then
        p.issued[bp]=nil
        if p.uncertainIssued then p.uncertainIssued[bp]=nil end
        if p.uncertainTypes then p.uncertainTypes[bp]=nil end
    end
    return true
end
verifyIssueEvidence=function(p,root)
    local pending=false
    for _,n in pairs(p.issueEvidence or {}) do if n>0 then pending=true; break end end
    if not pending then return end
    local current=nativeBuildQueueSnapshot(root)
    if not sameBuildQueue(p.queueEvidence,current) then invalidateIssueEvidence(p) end
end
function Methods:ClearProductionBlock(g, cause)
    local p = g.production
    if not p or not p.blocked then return false end
    if p.blocked ~= cause then return false end
    if STICKY[cause] then return false end
    p.blocked = nil; p.status = 'ready'
    self:Trace(g, 'production_unblocked', g.root)
    return true
end
-- Observe blocked production without clearing a reservation or changing a queue.
-- A queue snapshot is evidence only: nil/empty does not prove native absence.
function Methods:ProductionDiagnostic(g,p)
    local tick=GetGameTick()
    if p.lastDiagnosticTick and tick-p.lastDiagnosticTick<100 then return end
    p.lastDiagnosticTick=tick
    pcall(function()
        local active=0
        local trackedByBp,activeByBp={},{}
        for _,e in ipairs(g.units or {}) do trackedByBp[e.blueprint]=(trackedByBp[e.blueprint] or 0)+1 end
        for _,bp in pairs(p.active or {}) do active=active+1; activeByBp[bp]=(activeByBp[bp] or 0)+1 end
        local parts={}
        for _,item in ipairs(g.template or {}) do
            table.insert(parts,diagnosticScalar(item.blueprint)..':'..(trackedByBp[item.blueprint] or 0)..'/'..diagnosticScalar(item.count)
                ..':active='..(activeByBp[item.blueprint] or 0)..':issued='..diagnosticScalar(p.issued[item.blueprint] or 0))
        end
        LOG('[PSG_RECOVERY] tick='..tick..' army='..diagnosticScalar(g.army)
            ..' group='..diagnosticScalar(g.id)..' event=blocked reason='..diagnosticScalar(p.blocked)
            ..' root='..diagnosticId(g.root)..' tracked='..size(g.units)
            ..' active='..active..' issued='..table.concat(parts,',')
            ..' waiting='..tostring(p.waiting~=nil))
        -- Bound per-sample output even for a large Guard network.
        for i,rec in ipairs(g.factories or {}) do
            if i>8 then break end
            local f=rec.object
            local okN,n=pcall(function() return f:GetNumBuildOrders(categories.ALLUNITS) end)
            local okQ,q=pcall(function() return f:GetCommandQueue() end)
            LOG('[PSG_RECOVERY] tick='..tick..' army='..diagnosticScalar(g.army)
                ..' group='..diagnosticScalar(g.id)..' event=factory factory='..diagnosticId(f)
                ..' pending='..diagnosticId(rec.pending)..' upgrade='..tostring(rec.upgradePending~=nil or rec.upgradeWaiting==true)
                ..' build_orders='..(okN and diagnosticScalar(n) or '?')
                ..' queue_entries='..(okQ and type(q)=='table' and tostring(size(q)) or '?'))
        end
    end)
end
-- Keep active build identities strongly referenced until a completion/failure
-- callback or a confirmed owner/lifetime transition. This is a bounded cleanup
-- pass for disabled groups too; missing/unreadable state never means empty.
local ACTIVE_LIFECYCLE_BUDGET=16
function Methods:ReconcileActive(g)
    local p=g and g.production
    local order=p and p.activeOrder
    if not p or type(order)~='table' or size(order)==0 then return 0 end
    local processed=0
    p.activeCursor=p.activeCursor or 1
    while processed<ACTIVE_LIFECYCLE_BUDGET and size(order)>0 do
        if p.activeCursor>size(order) then p.activeCursor=1 end
        local u=order[p.activeCursor]
        processed=processed+1
        if not u or p.active[u]==nil then
            if u then removeActive(p,u) else table.remove(order,p.activeCursor) end
        else
            local ok,dead=pcall(function() return u.Dead end)
            local okArmy,owner=pcall(function() return u:GetArmy() end)
            if (ok and dead) or (okArmy and owner~=g.army) then
                removeActive(p,u); p.lost=(p.lost or 0)+1
            else
                -- A throwing or incomplete native read is not loss evidence.
                p.activeCursor=p.activeCursor+1
            end
        end
    end
    return processed
end
function Methods:RetireInvalidRoot(g)
    if not g or not g.enabled or not g.root then return false end
    local okDead,dead=pcall(function() return g.root.Dead end)
    local okArmy,owner=pcall(function() return g.root:GetArmy() end)
    -- A failed read is not evidence of destruction or transfer.
    if not ((okDead and dead) or (okArmy and owner~=g.army)) then return false end
    for _,rec in ipairs(g.factories or {}) do
        if rec.pending~=nil or rec.upgradePending~=nil or rec.upgradeWaiting then
            rec.collectPending=false
            return false -- retain exact in-flight callback/upgrade identities
        end
    end
    for rec in pairs(g.retiredWatchers or {}) do
        if rec.pending~=nil then rec.collectPending=false; return false end
    end
    local root=g.root
    local lock=self.productionLocks[root]
    if g.production then g.production.enabled=false; g.production.status='factory_lifecycle_changed' end
    for _,rec in ipairs(g.factories or {}) do
        rec.retired=true; rec.collectPending=false
        if self.bindings[rec.object]==rec then self.bindings[rec.object]=nil end
    end
    for rec in pairs(g.retiredWatchers or {}) do
        rec.retired=true; rec.collectPending=false
        if self.bindings[rec.object]==rec then self.bindings[rec.object]=nil end
    end
    retireAll(g.units)
    g.released=(g.released or 0)+size(g.units); g.units={}
    g.factories={}; g.retiredWatchers={}; g.guardSnapshot=nil; g.guardCursor=nil; g.guardRejected=nil
    g.pendingFactoryUpgrades=nil; g.nativeObservation=nil; g.nativeRouteCache=nil
    g.pathChecks=nil; g.pathCursors=nil; g.route={}; g.plans={}; g.pendingPlans=nil
    if self.current[g.army]==g then self.current[g.army]=nil end
    local unresolved=false
    if lock then
        unresolved=lock.blocked=='unknown_result' or lock.blocked=='unattributed_build'
        for _,n in pairs(lock.issued or {}) do if n>0 then unresolved=true end end
        for _ in pairs(lock.active or {}) do unresolved=true end
        if lock.waiting then
            if not IsCommandDone then unresolved=true
            else
                local ok,done=pcall(function() return IsCommandDone(lock.waiting) end)
                if not ok or not done then unresolved=true end
            end
        end
    end
    if not unresolved then
        self.productionLocks[root]=nil
        g.root=nil
    end
    g.enabled=false; g.fault='factory_lifecycle_changed'; g.assemblyStatus=nil
    return true
end
function Methods:ProductionTick(g)
    local p=g.production
    if not p or not p.enabled then return end
    if g.pendingFactoryUpgrades and size(g.pendingFactoryUpgrades)>0 then p.status='waiting_upgrade'; return end
    for _,rec in ipairs(g.factories) do
        if rec.upgradePending then p.status='waiting_upgrade'; return end
    end
    verifyIssueEvidence(p,g.root)
    if g.root.PSGNativeRepeat~=nil then p.nativeRepeat=g.root.PSGNativeRepeat end
    if not p.blocked and p.nativeRepeat~=false then p.blocked='native_repeat' end
    -- Re-evaluate transient latches every tick instead of freezing until the
    -- player disables and re-enables production (game_28266541).
    if p.blocked=='native_repeat' and p.nativeRepeat==false then
        self:ClearProductionBlock(g,'native_repeat')
    elseif p.blocked=='group_fault' and g.enabled and not g.fault and own(g.root,g.army) then
        self:ClearProductionBlock(g,'group_fault')
    elseif p.blocked=='build_lost' then
        p.blocked=nil; p.status='ready'   -- handled as a deficit below
    elseif p.blocked=='candidate_released' or p.blocked=='candidate_timeout'
        or p.blocked=='candidate_stuck_exit' then
        -- The exact tracked member was removed from this generation. Its loss
        -- is reflected in the registry, but it cannot resolve a separate
        -- ambiguous native reservation of the same blueprint.
        local unresolved=false
        for _,n in pairs(p.uncertainIssued or {}) do if n>0 then unresolved=true; break end end
        if unresolved then p.blocked='unknown_result'; p.status=p.blocked
        else self:ClearProductionBlock(g,p.blocked) end
    elseif p.blocked=='guard_changed' and g.discoveryStatus=='ready' then
        -- Existing members survive helper changes; wait until discovery is a
        -- complete readable snapshot, then recompute from the registry.
        self:ClearProductionBlock(g,'guard_changed')
    elseif p.blocked=='blueprint_unavailable' then
        local can=true
        for _,item in ipairs(g.template) do if not g.root:CanBuild(item.blueprint) then can=false end end
        if can then self:ClearProductionBlock(g,'blueprint_unavailable') end
    elseif p.blocked=='queue_conflict' or p.blocked=='queue_unknown' or p.blocked=='queue_budget' then
        -- The queue may simply have drained; the check below re-runs safely.
        p.blocked=nil; p.status='ready'
    elseif p.blocked=='unknown_result' then
        -- Build observations help bound the unmatched-result diagnosis, but do
        -- not settle a reservation: same-blueprint manual units can be observed,
        -- canceled, lost, or dispatched without proving order provenance. Keep
        -- unknown_result latched while any uncertain reservation remains. A
        -- complete queue-evidence ticket can settle only its exact verified
        -- queue decrement; unrelated blueprint deficits still proceed below.
        local pending, accounted, uncertain = 0, 0, false
        for bp,n in pairs(p.issued) do pending=pending+unmatchedReservations(p,bp) end
        for _,n in pairs(p.uncertainIssued or {}) do if n>0 then uncertain=true; break end end
        for _ in pairs(p.active) do accounted = accounted + 1 end
        accounted = accounted + size(g.units) + (g.sentCompleted or 0)
        if pending == 0 and not uncertain and not p.waiting and accounted > 0 then
            self:ClearProductionBlock(g,'unknown_result')
        end
    end
    -- Plan-generation changes and unknown native outcomes remain explicit
    -- locks; rally and Guard changes preserve known members and settle through
    -- their live sim registry/snapshot rather than an unconditional latch.
    -- An unknown result freezes only its own type's reserved quantity. It must
    -- not stop the scheduler from verifying/ordering a different, demonstrably
    -- deficient blueprint once the native queue is otherwise safe. Other
    -- sticky states still require an explicit decision.
    if p.blocked and p.blocked~='unknown_result' then
        p.status=p.blocked; self:ProductionDiagnostic(g,p); return
    elseif p.blocked=='unknown_result' then
        -- Diagnostic sampling remains bounded, but an unknown blueprint does
        -- not prevent this pass from checking other types.
        self:ProductionDiagnostic(g,p)
    end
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
    if g.root:IsPaused() then p.status='factory_paused'; return end
    if not IssueBuildFactory or not IsCommandDone then p.blocked='api_unavailable'; p.status=p.blocked; return end
    -- A native request whose build starts never showed up is an AMBIGUOUS
    -- result: stay latched and never re-order blindly. The grace window is
    -- measured from the tick the handle completed.
    if not p.blocked and p.unmatchedAt then
        local expired, stillPending = true, false
        for bp, n in pairs(p.issued) do
            local remaining=unmatchedReservations(p,bp)
            if remaining > 0 then
                stillPending = true
                local since = p.unmatchedAt[bp]
                -- A blueprint with no recorded start time was never handed to
                -- the factory, so it ages from the request itself.
                if since == nil then since = p.issuedSince or GetGameTick(); p.unmatchedAt[bp] = since end
                if GetGameTick() - since < UNMATCHED_GRACE_TICKS then expired = false end
            end
        end
        if stillPending and expired then
            p.blocked='unknown_result'; p.status=p.blocked
            for bp,n in pairs(p.issued) do
                local remaining=unmatchedReservations(p,bp)
                if remaining>0 then markUncertainReservations(p,bp,remaining) end
            end
            -- Preserve every reservation, but keep evaluating other blueprint
            -- deficits after the normal empty-queue preflight.
        elseif not stillPending then
            p.unmatchedAt = nil
        end
    end
    if p.waiting then
        if not IsCommandDone(p.waiting) then
            -- IsCommandDone is engine state we do not control. If it never flips,
            -- production would wait forever with no visible cause (this is the
            -- only silent stall left in the loop). Bound it.
            local waited = GetGameTick() - (p.waitingSince or GetGameTick())
            if waited <= NATIVE_HANDLE_TIMEOUT_TICKS then
                p.status='waiting_native'; return
            end
            self:Trace(g,'production_handle_timeout',g.root)
            p.handleTimeout=(p.handleTimeout or 0)+1
            if p.waitingBlueprint then markUncertainReservations(p,p.waitingBlueprint) end
            p.blocked='unknown_result'; p.status=p.blocked
            p.waiting=nil; p.waitingBlueprint=nil
        else
            p.waiting=nil; p.waitingBlueprint=nil
            -- A completed handle plus a same-blueprint start still does not
            -- prove provenance. Starts only suppress an immediate unmatched
            -- timeout diagnosis; they never debit the outstanding reservation.
            -- Do not label observed units unknown merely because they have not
            -- yet dispatched, but retain the issue count until queue evidence.
            -- Remember the tick: the grace window is measured from here, not
            -- per-pass (the handle is consumed on this pass, so a per-pass
            -- counter would only ever reach 1).
            for bp, n in pairs(p.issued) do
                if unmatchedReservations(p,bp)>0 and (p.unmatchedAt == nil or p.unmatchedAt[bp] == nil) then
                    p.unmatchedAt = p.unmatchedAt or {}; p.unmatchedAt[bp] = GetGameTick()
                end
            end
        end
    end
    local counts={}
    for _,e in ipairs(g.units) do counts[e.blueprint]=(counts[e.blueprint] or 0)+1 end
    -- A build that finished but the player never delivered is still a deficit:
    -- 'active' only holds units whose build has not completed yet. Dropping a
    -- dead/lost object here must not be an error either - it is a deficit.
    for u,bp in pairs(p.active) do
        local ok,alive=pcall(function() return own(u,g.army) end)
        if not ok then counts[bp]=(counts[bp] or 0)+1 -- unavailable is not proof of loss
        elseif alive then counts[bp]=(counts[bp] or 0)+1
        else removeActive(p,u); p.lost=(p.lost or 0)+1 end
    end
    -- An old reservation is not proof that the engine rejected an order.
    -- Keep it and stop instead of reopening the deficit and risking duplicates.
    for bp,n in pairs(p.issued) do
        if n>0 then
            local remaining=unrepresentedReservations(p,bp)
            local since=p.issuedAt and p.issuedAt[bp]
            if remaining>0 and since and GetGameTick()-since>ISSUE_EXPIRY_TICKS then
                p.expiredTypes=p.expiredTypes or {}
                if not p.expiredTypes[bp] then
                    self:Trace(g,'production_issue_expired',g.root)
                    p.expiredTypes[bp]=true
                end
                markUncertainReservations(p,bp,remaining)
                p.blocked='unknown_result'; p.status=p.blocked
            end
            counts[bp]=(counts[bp] or 0)+remaining
        end
    end
    local required={}
    -- Preflight the WHOLE composition before issuing any part of it.
    for _,item in ipairs(g.template) do
        if not g.root:CanBuild(item.blueprint) then p.blocked='blueprint_unavailable'; p.status=p.blocked; return end
        required[item.blueprint]=true
    end
    -- Root snapshot only. A native guard helper shares its root's build orders;
    -- sending the same deficit to each assistant would duplicate production.
    if not g.root.GetNumBuildOrders then p.blocked='queue_unknown'; p.status=p.blocked; return end
    local total=g.root:GetNumBuildOrders(categories.ALLUNITS)
    if type(total)~='number' or total~=total or total<0 or total>64 then p.blocked='queue_budget'; p.status=p.blocked; return end
    local q=queue(g.root)
    for _,c in ipairs(q) do
        if c.commandType~=7 or not required[c.blueprintId] then p.blocked='queue_conflict'; p.status=p.blocked; return end
    end
    -- Do not append into a nonempty queue, even a same-blueprint manual edit.
    -- Existing commitments are allowed to finish; unknown additions block issue.
    if size(q)>0 or total>0 then p.status='waiting_queue'; return end
    for _,item in ipairs(g.template) do
        local n=item.count-(counts[item.blueprint] or 0)
        if n>0 then
            n=math.min(n,64) -- bounded native batch; no unbounded list prefetch
            if (p.issued[item.blueprint] or 0)==0 then
                p.observedCounts=p.observedCounts or {}; p.observedCounts[item.blueprint]=0
            end
            p.issued[item.blueprint]=(p.issued[item.blueprint] or 0)+n
            p.issuedAt=p.issuedAt or {}; p.issuedAt[item.blueprint]=GetGameTick()
            p.issuedSince=p.issuedSince or GetGameTick()
            p.issuedCalls=p.issuedCalls+1
            self.productionLocks[g.root]=p
            p.status='issuing'
            if p.issuedCalls<=256 then
                LOG('[PSG_PLAYTEST] group=' .. g.id .. ' event=production_request blueprint=' .. item.blueprint
                    .. ' count=' .. n .. ' plan=' .. g.planIndex .. ' repeat=' .. g.planRepeat)
            end
            local ok,handle=pcall(IssueBuildFactory,{g.root},item.blueprint,n)
            local evidence=recordIssueEvidence(p,g.root,item.blueprint,n)
            -- Zero has been observed as a possible return, but its engine
            -- semantics are not established. Never infer rejection or retry.
            if p.issuedCalls<=256 then
                LOG('[PSG_PLAYTEST] group='..g.id..' event=production_result ok='..tostring(ok)
                    ..' type='..type(handle)..' zero='..tostring(handle==0))
            end
            if not ok or not handle or handle==0 then
                -- Nil/zero/exception is not proof of rejection. Only a complete
                -- positive queue snapshot creates tickets; the rest stays an
                -- explicit unknown reservation and cannot be spent by a
                -- same-blueprint callback alone.
                local unknown=math.max(0,n-evidence)
                if unknown>0 then
                    markUncertainReservations(p,item.blueprint,unknown)
                    p.blocked='unknown_result'; p.status=p.blocked
                else p.status=p.blocked or 'waiting_queue' end
                return
            end
            p.waiting=handle; p.waitingBlueprint=item.blueprint
            p.waitingSince=GetGameTick(); p.status='waiting_native'; return
        end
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
    local ok=pcall(function()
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
            local okRP, rp = pcall(function() return object:GetRallyPoint() end)
            if okRP and type(rp) == 'table' and type(rp[1]) == 'number' and type(rp[3]) == 'number' then
                local drp = math.sqrt(distance(rp,pos))
                rallyInfo = ' rally_x=' .. scanScalar(rp[1]) .. ' rally_z=' .. scanScalar(rp[3])
                    .. ' rally_to_factory=' .. scanScalar(drp)
            else
                rallyInfo = ' rally=none'
            end
            local okStr, isStr = pcall(function() return EntityCategoryContains(categories.STRUCTURE, object) end)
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
            if object and not visited[object] then
                visited[object]=true; reads=reads+1
                local isFactory=scan.index<=size(g.factories)
                -- Failure in diagnostics must never fault/pause the game group.
                pcall(function() self:AutoScanObject(g,object,isFactory and 'factory' or record.phase,
                    not isFactory and record.producer and record.producer:GetEntityId() or g.root:GetEntityId(),isFactory and 'factory' or 'candidate') end)
            end
        end
    end
end
function Methods:Tick()
    self.pathBudget=PATH_CHECKS_PER_TICK
    cleanupStagingReservations()
    self:AutoScanTick()
    -- One round-robin group contributes at most sixteen lifecycle checks per
    -- tick, including when its UI/runtime group has already been disabled.
    local groupCount=size(self.groups)
    for _=1,groupCount do
        self.lifecycleCursor=math.mod(self.lifecycleCursor or 0,groupCount)+1
        local g=self.groups[self.lifecycleCursor]
        if g.production and g.production.activeOrder and size(g.production.activeOrder)>0 then
            self:ReconcileActive(g); break
        end
    end
    -- Root destruction/capture cleanup is also round-robin and command-free.
    for _=1,groupCount do
        self.rootCleanupCursor=math.mod(self.rootCleanupCursor or 0,groupCount)+1
        local g=self.groups[self.rootCleanupCursor]
        if g.enabled then pcall(function() self:RetireInvalidRoot(g) end); break end
    end
    -- Rotate first group so bounded native path checks cannot be monopolized
    -- by whichever group happened to be created first.
    local n=size(self.groups)
    if n>0 then
        local start=math.mod(self.pathGroupCursor or 0,n)+1
        self.pathGroupCursor=start
        for step=0,n-1 do
            local g=self.groups[math.mod(start+step-1,n)+1]
            local ok, err = pcall(function() self:TickGroup(g) end)
            if not ok then self:Fail(g, tostring(err)) end
        end
    end
    -- One staging check per runtime tick, with a separate round-robin cursor.
    -- Do not let an earlier group consume the budget on every invocation and
    -- starve later groups, including when earlier factories have no candidates.
    for _=1,size(self.groups) do
        self.stageGroupCursor=math.mod(self.stageGroupCursor or 0,size(self.groups))+1
        local g=self.groups[self.stageGroupCursor]
        if g.stageNeeded and (not g.lastStageAttempt or GetGameTick()-g.lastStageAttempt>=STAGE_INTERVAL) then
            local ok,err=pcall(function() self:StageFactoryExit(g) end)
            if not ok then self:Fail(g,tostring(err)) end
            break
        end
    end
    for _=1,size(self.groups) do
        self.discoveryCursor=math.mod(self.discoveryCursor or 0,size(self.groups))+1
        local g=self.groups[self.discoveryCursor]
        if g.enabled and not g.fault then
            local ok=pcall(function() self:DiscoverHelpers(g) end)
            if not ok then
                g.discoveryStatus='unavailable'; g.guardSnapshot=nil; g.guardCursor=nil
                g.guardRetryTick=GetGameTick()+100
                if g.production and g.production.enabled then g.production.blocked='guard_unknown' end
            end
            break
        end
    end
    for _=1,size(self.groups) do
        self.productionCursor=math.mod(self.productionCursor or 0,size(self.groups))+1
        local g=self.groups[self.productionCursor]
        if g.production and g.production.enabled then
            local ok=pcall(function() self:ProductionTick(g) end)
            if not ok then
                for bp,n in pairs(g.production.issued or {}) do
                    if n>0 then markUncertainReservations(g.production,bp) end
                end
                g.production.blocked='unknown_result'; g.production.status='unknown_result'
            end
            break
        end
    end
end
-- Explicit group addressing prevents delayed UI operations hitting current[army].
function Methods:FindGroup(army,id)
    if type(id)~='number' or id~=math.floor(id) then return nil end
    for _,g in ipairs(self.groups) do
        if g.id==id and g.army==army and g.enabled and own(g.root,army) then return g end
    end
end
function Methods:ClearSquads(g)
    if g.production then g.production.enabled=false; g.production.status='off'; g.production.retired=true end
    g.pathChecks=nil; g.pathCursors=nil
    g.plans={}; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
    g.nativeObservation=nil
    g.route={}; g.completed=false
    self:UnblockAll(g)
    g.released=g.released+size(g.units); retireAll(g.units); g.units={}
    for _,rec in ipairs(g.factories) do rec.collectPending=false end
    g.revision=(g.revision or 0)+1; self:Activate(g)
    -- No Issue*, pause, repeat or Guard calls: factory state belongs to player.
    return Msg('squads_cleared')
end
-- A validated observation is still not proof of inheritance/ownership of a
-- candidate's commands. Keep it separate from g.route and all Issue* paths.
function Methods:ObserveLog(g,outcome,why)
    local tick=GetGameTick()
    if g.lastObserveLog and tick-g.lastObserveLog<300 then return end
    g.lastObserveLog=tick
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=native_route_' .. tostring(outcome)
        .. ' reason=' .. tostring(why))
end
function Methods:ObserveNativeRoute(g,data)
    if g.fault or size(g.plans)==0 then return nil end
    local tick=GetGameTick()
    if self.lastNativeObservation and tick-self.lastNativeObservation<10 then return nil end
    self.lastNativeObservation=tick
    local reject
    if data.entityId~=g.root:GetEntityId() then reject='foreign_entity'
    elseif type(data.observedTick)~='number'
        or data.observedTick~=data.observedTick or data.observedTick~=math.floor(data.observedTick)
        or data.observedTick<0 or data.observedTick<tick-UI_ROUTE_STALE_TICKS or data.observedTick>tick then reject='bad_tick'
    end
    if reject then self:ObserveLog(g,'rejected',reject); return nil end
    if g.nativeObservation and data.observedTick<=g.nativeObservation.observedTick then
        self:ObserveLog(g,'rejected','stale_sample'); return nil
    end
    local status=data.status
    if status~='ok' and status~='empty' and status~='unavailable' and status~='overflow' and status~='unsupported' and status~='invalid' then return nil end
    local commands=data.commands
    if type(commands)~='table' then return nil end
    local n=size(commands)
    if n>32 or (status~='ok' and n~=0) or (status=='ok' and n==0) then return nil end
    local entries=0
    for k in pairs(commands) do
        entries=entries+1
        if entries>32 or type(k)~='number' or k<1 or k>n or k~=math.floor(k) then return nil end
    end
    if entries~=n then return nil end
    local route={}; local ids={}
    local started=false
    for _,c in ipairs(commands) do
        if type(c)~='table' then return nil end
        local ctype=c.type
        local action
        if ctype=='Patrol' or ctype=='FormPatrol' then action='patrol'
        elseif ctype=='Attack' or ctype=='FormAttack' then action='attack'
        elseif ctype=='AggressiveMove' or ctype=='FormAggressiveMove' then action='aggressiveMove'
        elseif ctype=='Move' or ctype=='FormMove' then action='move'
        end
        if not action then
            -- Unsupported type (Build, Stop, etc.): skip, do not reject
        elseif c.target or c.Target or c.entityId then
            -- Entity-targeted: skip (cannot reproduce as group order)
        else
            if not started and (action=='patrol' or action=='attack' or action=='aggressiveMove') then
                started=true
            end
            if started then
                if type(c.ID)~='number' or c.ID~=c.ID or c.ID<0 or c.ID>2147483647 or c.ID~=math.floor(c.ID) or ids[c.ID] then return nil end
                local point=nativeRoutePoint(c.position)
                if not point then return nil end
                ids[c.ID]=true
                table.insert(route,{action=action,position=point,commandId=c.ID,nativeType=ctype})
            end
        end
    end
    -- If no route commands were captured (all skipped as entity-targeted or
    -- unsupported), do not store an empty observation. The previous 'ok'
    -- observation (if any) is preserved by the "don't overwrite" logic below.
    if size(route)==0 then return nil end
    -- Do not let an empty/unsupported observation overwrite a previous 'ok'
    -- observation that had a route. The UI sends native_route_observe every
    -- frame; after the factory's patrol is consumed the queue reads empty, but
    -- the squad still needs the route that was there when it was assembled.
    -- (game_28269236: route=1 accepted, then status=unsupported overwrote it,
    -- squad stuck at 18/18 no_route for 1900+ ticks.)
    local prev=g.nativeObservation
    if prev and prev.status=='ok' and size(prev.route)>0
        and (status~='ok' or size(route)==0) then
        g.observeRejected=(g.observeRejected or 0)+1
        return nil
    end
    g.nativeObservation={status=status,entityId=data.entityId,sourceRevision=g.revision,observedTick=data.observedTick,receivedTick=tick,route=route}
    g.observeAccepted=(g.observeAccepted or 0)+1
    if not g.lastObserveLog or tick-g.lastObserveLog>=300 then
        g.lastObserveLog=tick
        LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=native_route_accepted status=' .. status
            .. ' commands=' .. tostring(n) .. ' route=' .. tostring(size(route))
            .. ' newTicks=' .. tostring(size(route)-size(g.nativeRouteUsed or {})))
        g.nativeRouteUsed=self:Copy(route)
    end
    -- No configuration revision bump: passive observations cannot conflict with
    -- an independent composition draft or restart production.
    return nil
end
function Methods:Action(army, action, units, point, data)
    data=data or {}
    if type(units) ~= 'table' then return Msg('m06') end
    if type(data)~='table' then return Msg('invalid_plan') end
    local addressed=nil
    if data.groupId~=nil then
        addressed=self:FindGroup(army,data.groupId)
        if not addressed then return Msg('group_unavailable') end
        if data.expectedRevision~=nil and data.expectedRevision~=addressed.revision then return Msg('revision_conflict') end
    end
    if (action=='plans_save' or action=='plans_delete') and data.editorEntityId~=nil then
        if not addressed or size(units)~=1 or not own(units[1],army)
            or units[1]:GetEntityId()~=data.editorEntityId then return Msg('editor_selection_mismatch') end
        local binding=self.bindings[units[1]]
        if not binding or binding.group~=addressed or not self:GuardValid(binding) then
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
        if not addressed or data.expectedRevision~=addressed.revision then return nil end
        return self:ObserveNativeRoute(addressed,data)
    end
    if action=='group_open' then
        if not addressed then return Msg('group_unavailable') end
        self.current[army]=addressed; return Msg('opened',{addressed.id})
    end
    if action=='production_enable' or action=='production_disable' then
        if not addressed or data.expectedRevision==nil then return Msg('revision_conflict') end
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
            if verdict=='candidate_timeout' or verdict=='candidate_released'
                or verdict=='rally_changed' or verdict=='plan_changed'
                or verdict=='build_cancelled' or verdict=='unattributed_build' then
                addressed.production.blocked=nil
            end
        end
        addressed.revision=addressed.revision+1
        return Msg('production_stopped')
    end
    if action=='cycle_list' or action=='squads_clear' or action=='sequence_restart' then
        if not addressed or data.expectedRevision==nil then return Msg('revision_conflict') end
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
            if not rec or not rec.group.enabled then return self:Configure(army,units[1]) end
            self.current[army]=rec.group
        end
        local current=self.current[army]
        if not current or not current.enabled then return Msg('m07') end
        if current.fault then return Msg('fault',{current.fault}) end
        if current.completed then return Msg('restart_unavailable') end
        current.paused=not current.paused
        return Msg(current.paused and 'paused' or 'started')
    end
    if action=='focus' then
        if size(units)==1 and own(units[1],army) then
            local rec=self.bindings[units[1]]
            if rec and rec.group.enabled then self.current[army]=rec.group end
        end
        return nil
    end
    if action == 'configure' then
        if size(units) ~= 1 then return Msg('m07') end
        return self:Configure(army,units[1])
    end
    local g = addressed or self.current[army]
    if not g or not g.enabled then return Msg('m08') end
    if action == 'disable' then
        if g.production then g.production.enabled=false; g.production.status='off' end
        self:UnblockAll(g)
        g.enabled=false; retireAll(g.units); g.units={}; g.nativeObservation=nil; g.pathChecks=nil; g.pathCursors=nil
        -- Settle callbacks for exact starts observed before disable without
        -- enrolling the completed result or discarding its obligation.
        for _,rec in ipairs(g.factories) do if rec.pending then rec.collectPending=false end end
        return Msg('m09')
    end
    if action=='repair' then
        for _,rec in ipairs(g.factories) do
            if not self:GuardValid(rec) then return Msg(rawequal(rec.object,g.root) and 'root_connection' or 'assistant_connection',{rec.object:GetEntityId(),g.root:GetEntityId()}) end
        end
        g.fault=nil; g.faultFactory=nil; g.paused=false
        -- Exact pending callback records remain until built/fail settles them.
        -- Fail() has already marked them non-collecting.
        return Msg('connection_restored')
    elseif action=='plans_delete' then
        -- This is an explicit deletion, not an empty saved composition.
        if type(data.plans)~='table' then return Msg('invalid_plan') end
        if size(data.plans)>0 then return self:SavePlans(g,data.plans,true) end
        g.plans={}; g.pendingPlans=nil; g.planIndex=1; g.planRepeat=1
        self:UnblockAll(g)
        g.released=g.released+size(g.units); retireAll(g.units); g.units={}; self:Activate(g)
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
                local bound=self.bindings[f]
                if bound and bound.group.enabled and bound.group~=g then
                    return Msg('m15')
                end
                if not rawequal(f:GetGuardedUnit(),g.root) then
                    return Msg('m16')
                end
                if bound and bound.group.enabled then already=already+1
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
            -- First rally can be supplied after production started: exit-phase
            -- candidates have received no orders from us. Do not relocate units
            -- already tracked at an established native rally.
            -- Existing approaches retain their orders, but leave our buffer.
            -- Rally changes invalidate only geometry. Keep exact members and
            -- never clear a player factory queue; the native rally API updates
            -- the rally property independently.
            self:UnblockAll(g)
            g.lastDispatchAttempt=nil; g.lastStageAttempt=nil; g.assemblyStatus=nil
            IssueFactoryRallyPoint({g.root},p)
            g.rally=p; g.nativeRally=self:Copy(p); g.nativeCandidate=nil; g.nativeSamples=0
            self:Trace(g,'factory_rally_set',g.root)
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
        retireRemoved(g.units,kept); g.units=kept; g.released=g.released+size(units)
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
function Methods:Metrics(g)
    local metrics={}; metrics.radius=self:Radius(g)
    metrics.total=0; metrics.arrived=0; metrics.ready=0; metrics.missing={}; metrics.waitTicks=0; metrics.tracked=size(g.units); metrics.pool={}
    for _,t in ipairs(g.template) do metrics.total=metrics.total+t.count end
    for _,e in ipairs(g.units) do
        metrics.waitTicks=math.max(metrics.waitTicks,GetGameTick()-e.tick)
        local pool=metrics.pool[e.blueprint] or {tracked=0,arrived=0,required=g.required[e.blueprint] or 0}
        metrics.pool[e.blueprint]=pool; pool.tracked=pool.tracked+1
        -- A held unit (departed and cleared) counts toward the arrived total.
        -- No per-unit position test: the engine handles formation after the
        -- group IssueFormMove.
        if e.phase=='held' and g.rally then
            metrics.arrived=metrics.arrived+1; pool.arrived=pool.arrived+1
        end
    end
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
function Methods:Snapshot(army,groupId)
    local g=self.current[army]
    if groupId~=nil then g=self:FindGroup(army,groupId) end
    local scan=self:AutoScanState()
    local scanStatus=not scan.enabled and 'off' or scan.exhausted and 'limit' or 'on'
    if not g then return {state='none',step='step_configure',route={},items={},autoScan=scanStatus} end
    local step='step_running'
    if not g.enabled then step='step_configure'
    elseif g.fault then step='step_fault'
    elseif not g.rally then step='step_rally'
    elseif size(g.template)==0 then step='step_template'
    elseif size(self:Route(g))==0 then step='step_route'
    elseif g.paused then step='step_start' end
    local out={id=g.id,tick=GetGameTick(),autoScan=scanStatus,state=not g.enabled and 'off' or g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or 'running',
        discoveryStatus=g.discoveryStatus or 'waiting',
        production=g.production and {enabled=g.production.enabled,status=g.production.blocked or g.production.status,issuedCalls=g.production.issuedCalls} or {enabled=false,status='off'},
        revision=g.revision,cycleList=g.cycleList~=false,completed=g.completed==true,
        step=step, fault=g.fault, faultFactory=g.faultFactory, faultRoot=g.faultRoot, factories=size(g.factories),sent=g.sent,released=g.released,skipped=g.skipped,
        formation=g.formation,radius=self:Radius(g),route={},items={},rally=nil,waiting_exit=0,waiting_distance=0,
        assemblyStatus=g.assemblyStatus}
    out.nativeRoute={status='waiting',route={},canIntercept=false}
    if g.nativeObservation then
        out.nativeRoute=self:Copy(g.nativeObservation)
        out.nativeRoute.canIntercept=false
        if GetGameTick()-g.nativeObservation.observedTick>30 then out.nativeRoute.status='stale_observed' end
    end
    out.diagnosticUnits={}
    for _,e in ipairs(g.units) do
        if own(e.object,g.army) then
            table.insert(out.diagnosticUnits,{entityId=e.object:GetEntityId(),phase=e.phase})
            if size(out.diagnosticUnits)>=8 then break end
        end
    end
    out.sharedRoute=self:Copy(g.route)
    out.plans=self:Copy(g.pendingPlans or g.plans); out.pending=g.pendingPlans~=nil
    out.planIndex=g.planIndex; out.planRepeat=g.planRepeat
    out.catalogue=own(g.root,g.army) and self:Catalogue(g) or {}; out.root=own(g.root,g.army) and position(g.root) or {0,0,0}
    -- Guard g.root: after factory_lifecycle_changed the C object may be
    -- destroyed even though the group still exists. GetEntityId/GetBlueprint
    -- throw 'Game object has been destroyed' on a dead handle, which took down
    -- every status snapshot (game_28269179). own() checks Dead, but the engine
    -- can destroy the handle before Dead propagates; wrap in pcall.
    local okEid, eid = pcall(function() return g.root:GetEntityId() end)
    out.entityId = okEid and eid or 0
    local okBp, bp = pcall(function() return g.root:GetBlueprint() end)
    out.height = (okBp and bp and bp.SizeY or 5) + 2
    local metrics=self:Metrics(g)
    for key,value in pairs(metrics) do out[key]=value end
    if g.enabled then
        if g.rally then out.rally={g.rally[1],g.rally[2],g.rally[3]} end
        for _,r in ipairs(self:Route(g)) do table.insert(out.route,{action=r.action,position={r.position[1],r.position[2],r.position[3]}}) end
    end
    out.queueDiff=false
    if own(g.root,g.army) and size(g.plans)==1 then
        local live=candidate(queue(g.root))
        if live then
            out.queueDiff=size(live)~=size(g.template)
            for _,item in ipairs(live) do if g.required[item.blueprint]~=item.count then out.queueDiff=true end end
        end
    end
    out.reason=g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or not g.rally and 'no_rally' or size(g.template)==0 and 'step_template' or size(self:Route(g))==0 and 'no_route' or out.ready<out.total and 'waiting_units' or 'dispatch_ready'
    return out
end
function Methods:Groups(army)
    local out={}
    for _,g in ipairs(self.groups) do
        if g.army==army and g.enabled and own(g.root,army) then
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
            table.sort(factories,function(a,b) return a.entityId<b.entityId end)
            local okEid, eid = pcall(function() return g.root:GetEntityId() end)
            local okBp, bp = pcall(function() return g.root:GetBlueprint() end)
            if not okEid or not okBp or not bp then
                -- Root handle destroyed before Dead propagated; skip this group
                -- so the UI does not receive a stale entry that crashes it.
            else
                local hash = bp.CategoriesHash or {}
                table.insert(out,{id=g.id,revision=g.revision,rootEntityId=eid,
                    rootBlueprintId=bp.BlueprintId,factories=factories,
                rootTier=hash.EXPERIMENTAL and 'EXP'
                    or hash.TECH3 and 'T3'
                    or hash.TECH2 and 'T2' or 'T1',
                discoveryStatus=g.discoveryStatus or 'waiting',
                assistants=math.max(0,size(factories)-1),squads=size(g.pendingPlans or g.plans),
                cycleList=g.cycleList~=false,completed=g.completed==true,
                status=g.fault and 'fault' or g.completed and 'completed' or g.paused and 'paused' or 'running',
                planIndex=g.planIndex,planRepeat=g.planRepeat,sent=g.sent})
            end
        end
    end
    return out
end
function Methods:Counters(army)
    local counters={}
    for _,g in ipairs(self.groups) do
        if g.army==army and g.enabled and own(g.root,army) then
            local okEid, eid = pcall(function() return g.root:GetEntityId() end)
            local okBp, bp = pcall(function() return g.root:GetBlueprint() end)
            if not okEid or not okBp or not bp then
                -- Root handle destroyed before Dead propagated; skip silently.
            else
            local s=self:Metrics(g)
            s.id=g.id; s.entityId=eid
            local okPos, pos = pcall(function() return position(g.root) end)
            s.root = okPos and pos or {0,0,0}
            s.height=(bp.SizeY or 5)+2; s.planIndex=g.planIndex
            table.insert(counters,{id=s.id,entityId=s.entityId,root=s.root,height=s.height,arrived=s.arrived,total=s.total,planIndex=s.planIndex,reason=s.reason})
            if not g.lastCounter or GetGameTick()-g.lastCounter>=100 then
                g.lastCounter=GetGameTick()
                LOG('[PSG_PLAYTEST] group=' .. g.id .. ' count=' .. s.arrived .. '/' .. s.total .. ' ready=' .. s.ready .. ' tracked=' .. size(g.units) .. ' reason=' .. s.reason .. ' template=' .. g.planIndex .. ' waiting_ticks=' .. s.waitTicks)
                -- Production state must be visible: a silent stall here was
                -- invisible for two playtests in a row.
                if g.production and g.production.enabled then
                    local p = g.production
                    local issues = {}
                    for bp, n in pairs(p.issued) do if n > 0 then table.insert(issues, bp .. '=' .. tostring(n)) end end
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' production status=' .. tostring(p.status)
                        .. ' blocked=' .. tostring(p.blocked)
                        .. ' issued={' .. table.concat(issues, ',') .. '}'
                        .. ' waiting=' .. tostring(p.waiting ~= nil)
                        .. ' sent=' .. tostring(g.sent) .. ' planRepeat=' .. tostring(g.planRepeat))
                else
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' production status=off')
                end
                for bp,item in pairs(s.pool) do
                    LOG('[PSG_PLAYTEST] group=' .. g.id .. ' blueprint=' .. bp .. ' tracked=' .. item.tracked .. ' arrived=' .. item.arrived .. ' required=' .. item.required .. ' missing=' .. math.max(0,item.required-item.arrived))
                end
                for _,item in ipairs(s.missing) do LOG('[PSG_PLAYTEST] group=' .. g.id .. ' missing_blueprint=' .. item.blueprint .. ' count=' .. item.count) end
            end
            end
        end
    end
    return counters
end
function GetRuntime() return Runtime end
return Runtime
