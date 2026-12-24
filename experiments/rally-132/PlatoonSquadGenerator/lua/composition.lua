-- v132: a squad with units the main factory cannot build now.
-- Owner's rule of 2026-12-24: the squad does not wait for a missing tech level.
--   its own units make up 75% or more  -> the free places go to the lowest level it can build
--   less than 75%                      -> they go where there is least, until the levels are equal
--   nothing to fill them with          -> 75% of the squad leaves as it is, otherwise the
--                                         squad is skipped; no squad of the list can be made:
--                                         the group stands still and looks again every 10 s
--     2 T1 +  6 T2 +  2 T3, no T3  ->   4 T1 +  6 T2
--     5 T1 + 10 T2 + 10 T3, no T3  ->  12 T1 + 13 T2
-- The saved plan never changes: `g.template` is what this squad is built from, the plan is
-- what the next one starts from. Units already in the squad or ordered stay in it.
-- Sim code: no clocks, no random, and nothing depends on pairs() order (desync).
local Module={}
local FIGHTS={'DIRECTFIRE','INDIRECTFIRE','ANTIAIR','ANTINAVY','BOMBER','GROUNDATTACK'}
local CHAIN_MAX=8           -- upgrades followed from one factory blueprint

function Module.Attach(Methods,H)
    local D=H.D
    local size=H.size
    local function hashOf(bp)
        local definition=type(__blueprints)=='table' and __blueprints[bp]
        local hash=type(definition)=='table' and definition.CategoriesHash
        return type(hash)=='table' and hash or {}
    end
    local function tierOf(bp)
        local hash=hashOf(bp)
        return hash.EXPERIMENTAL and 4 or hash.TECH3 and 3 or hash.TECH2 and 2 or 1
    end
    local function tierName(tier) return tier==4 and 'EXP' or 'T'..tostring(tier) end
    -- Scouts, engineers, transports, shields and stealth never stand in for another unit.
    -- FAF gives three land scouts a gun, and the UEF gunship can carry units.
    local function fights(bp)
        local hash=hashOf(bp)
        if hash.SCOUT or hash.ENGINEER or hash.CONSTRUCTION then return false end
        for _,name in ipairs(FIGHTS) do if hash[name] then return true end end
        return false
    end
    -- A fresh answer of the factory, asked once per type. The engine raises for a type it
    -- does not know.
    local function asker(f)
        local known={}
        return function(bp)
            if known[bp]==nil then
                local ok,can=D.Pcall(function() return f:CanBuild(bp) end)
                known[bp]=ok and can and true or false
            end
            return known[bp]
        end
    end
    -- Units of the squad by type: collected, being built and ordered.
    local function present(g)
        local have,p={},g.production
        for _,e in ipairs(g.units) do have[e.blueprint]=(have[e.blueprint] or 0)+1 end
        for u,bp in pairs(p and p.active or {}) do
            if not H.lost(u,g.army) then have[bp]=(have[bp] or 0)+1 end
        end
        for bp,n in pairs(p and p.issued or {}) do if n>0 then have[bp]=(have[bp] or 0)+n end end
        -- A stuck unit keeps its place until the squad departs, as in ProductionTick.
        if g.retryIdleMoves and size(g.units)>0 then
            for bp,n in pairs(g.stuckExclusions or {}) do have[bp]=(have[bp] or 0)+n end
        end
        return have
    end
    local function countsOf(items)
        local out={}
        for _,item in ipairs(items or {}) do out[item.blueprint]=item.count end
        return out
    end
    local function listText(items)
        local parts={}
        for _,item in ipairs(items or {}) do table.insert(parts,tostring(item.blueprint)..':'..tostring(item.count)) end
        return table.concat(parts,',')
    end

    -- What to build instead of `items`. `now`: the counts this squad already has instead of
    -- the planned ones. Returns the composition (`items` itself when nothing is missing), or
    -- nil when the squad cannot be made; then the missing levels as text.
    local function compose(items,now,have,can)
        local rows,total,kept,original,missing,combat={},0,0,0,0,false
        local gone={}
        for _,item in ipairs(items) do
            local bp=item.blueprint
            local want=now and (now[bp] or 0) or item.count
            local row={blueprint=bp,plan=item.count,can=can(bp),tier=tierOf(bp),fights=fights(bp)}
            row.count=row.can and want or math.min(want,have[bp] or 0)
            total=total+item.count; kept=kept+row.count; missing=missing+want-row.count
            original=original+math.min(item.count,row.count)
            if row.fights then combat=true end
            if not row.can then gone[row.tier]=true end
            table.insert(rows,row)
        end
        local names={}
        for tier=1,4 do if gone[tier] then table.insert(names,tierName(tier)) end end
        names=table.concat(names,', ')
        if missing==0 and not now then return items,names end
        if missing>0 then
            local level,fillers,low={}, {},nil
            for _,row in ipairs(rows) do
                level[row.tier]=(level[row.tier] or 0)+row.count
                if row.can and (row.fights or not combat) then
                    fillers[row.tier]=fillers[row.tier] or {}; table.insert(fillers[row.tier],row)
                    if not low or row.tier<low then low=row.tier end
                end
            end
            if not low then
                if kept*4<total*3 then return nil,names end
            else
                local even=original*4<total*3
                for _=1,missing do
                    local tier=low
                    if even then
                        tier=nil -- equal levels: the higher one first
                        for t=4,1,-1 do if fillers[t] and (not tier or level[t]<level[tier]) then tier=t end end
                    end
                    level[tier]=level[tier]+1
                    -- Several types of one level keep their proportion to each other.
                    local best=nil
                    for _,row in ipairs(fillers[tier]) do
                        if not best or row.count*best.plan<best.count*row.plan then best=row end
                    end
                    best.count=best.count+1
                end
            end
        end
        local out={}
        for _,row in ipairs(rows) do if row.count>0 then table.insert(out,{blueprint=row.blueprint,count=row.count}) end end
        return out,names
    end

    -- What the main factory builds. The answers live in the group's cache for 10 s and are
    -- dropped with it when a factory of the group changes, so nothing here asks the engine
    -- on every pass.
    function Methods:RootCan(g)
        return function(bp) return self:Buildable(g,bp) end
    end
    -- Everything the plans ask for, as one line: tells a change of the factory's abilities.
    local function abilities(g,can)
        local parts={}
        for _,plan in ipairs(g.plans or {}) do
            for _,item in ipairs(plan.items or {}) do table.insert(parts,can(item.blueprint) and '1' or '0') end
        end
        return table.concat(parts,'')
    end
    -- Units already in the squad were built: without this the rally search never starts.
    local function credit(g)
        local e=g.searchEvidence
        if not e or type(e.completed)~='table' then return end
        local n={}
        for _,unit in ipairs(g.units) do n[unit.blueprint]=(n[unit.blueprint] or 0)+1 end
        for bp,need in pairs(g.required) do
            local done=math.max(e.completed[bp] or 0,n[bp] or 0)
            if done>0 then e.completed[bp]=math.min(need,done) end
        end
    end
    local function setTemplate(g,items)
        g.template=items; g.required=countsOf(items)
    end
    -- One line per decision, not one per squad: a list with a skipped squad goes round for
    -- the whole match.
    local function report(g,event,text)
        g.fillLogged=g.fillLogged or {}
        if g.fillLogged[event]==text then return end
        g.fillLogged[event]=text
        H.log(g,event,text)
    end

    -- First step of a new squad: which squad of the list, and from what. Called by Activate.
    -- The list is walked once. When no squad of it can be made, the group stays at the one
    -- whose turn it is (`fill.wait`) and nothing happens until the factory's abilities change.
    function Methods:StartSquad(g)
        g.fill=nil
        local plan=g.plans[g.planIndex]
        setTemplate(g,plan and plan.items or {})
        if not plan or g.completed or not g.root or self:FactoryGone(g.root) then return end
        local can,have=self:RootCan(g),present(g)
        local n,from,fromRepeat,lacks=size(g.plans),g.planIndex,g.planRepeat,nil
        for step=0,n-1 do
            local i=from+step
            if i>n then
                if g.cycleList==false then break end
                i=i-n
            end
            local list,names=compose(g.plans[i].items,nil,have,can)
            if step==0 then lacks=names end
            if list then
                if step>0 then
                    g.planIndex=i; g.planRepeat=1
                    report(g,'squad_skipped','squad='..tostring(from)..' next='..tostring(i)..' missing='..tostring(lacks))
                end
                local changed=not rawequal(list,g.plans[i].items)
                setTemplate(g,list)
                if changed then
                    report(g,'squad_filled','squad='..tostring(i)..' missing='..names
                        ..' plan='..listText(g.plans[i].items)..' now='..listText(list))
                end
                if changed or step>0 then
                    g.fill={filled=changed and names or nil,seen=abilities(g,can),
                        from=step>0 and from or nil,fromRepeat=step>0 and fromRepeat or nil,lacks=step>0 and lacks or nil}
                end
                return
            end
        end
        g.fill={wait=true,lacks=lacks,seen=abilities(g,can)}
        report(g,'squad_waits','squad='..tostring(from)..' missing='..tostring(lacks)..' can='..g.fill.seen)
    end

    -- Every pass of the group, but the work is done once per BuildCache: a level was lost
    -- while the squad was gathering, or came back before it was started. A level that comes
    -- back later counts from the next squad.
    function Methods:TickTiers(g)
        local plan=g.plans and g.plans[g.planIndex]
        if not plan or g.completed or not g.root or size(g.template or {})==0 or self:FactoryGone(g.root) then return end
        local cache=self:BuildCache(g)
        if rawequal(cache,g.tierCache) then return end
        g.tierCache=cache
        local can,have=self:RootCan(g),present(g)
        local lost=false
        for _,item in ipairs(g.template) do
            if item.count>(have[item.blueprint] or 0) and not can(item.blueprint) then lost=true end
        end
        local fill=g.fill
        if not lost then
            if not fill then return end
            if fill.wait then g.fill=nil; self:Touch(g); return end
            local started=g.production and g.production.waiting~=nil
            for bp in pairs(g.required) do if (have[bp] or 0)>0 then started=true end end
            if started or abilities(g,can)==fill.seen then return end
            if fill.from and fill.from<=size(g.plans) then g.planIndex=fill.from; g.planRepeat=fill.fromRepeat or 1 end
            self:Activate(g); self:Touch(g)
            return
        end
        if fill and fill.wait then
            if abilities(g,can)==fill.seen then g.leadCheck=true; return end
            self:Activate(g); credit(g); self:Touch(g)
            return
        end
        local list,names=compose(plan.items,countsOf(g.template),have,can)
        g.rallyScan=nil
        if list then
            H.log(g,'squad_refilled','squad='..tostring(g.planIndex)..' missing='..names
                ..' was='..listText(g.template)..' now='..listText(list))
            setTemplate(g,list)
            g.fill={filled=names,seen=abilities(g,can)}
        else
            -- Its units stay at the rally and count when this squad's turn comes again.
            H.log(g,'squad_dropped','squad='..tostring(g.planIndex)..' missing='..names..' was='..listText(g.template))
            H.resetEvidence(g)
            self:Activate(g)
        end
        credit(g); self:Touch(g)
    end
    -- Production is about to order: `counts` is what the squad has and has ordered. False
    -- when the factory refuses a type that is still needed; the squad is composed anew then.
    function Methods:TierHolds(g,counts)
        for _,item in ipairs(g.template) do
            if item.count>(counts[item.blueprint] or 0) and not g.root:CanBuild(item.blueprint) then
                g.catalogue=nil; g.buildCache=nil
                self:TickTiers(g)
                return false
            end
        end
        return true
    end

    -- Can this factory lead the group? True when at least one squad can be made of what it
    -- builds; then a type it lacks; then how many planned units it builds itself.
    function Methods:CanBuildPlans(g,f)
        local can,lacks,covered,able=asker(f),nil,0,false
        local plans=0
        for _,list in ipairs({g.plans or {},g.pendingPlans or {}}) do
            for _,plan in ipairs(list) do
                plans=plans+1
                for _,item in ipairs(plan.items or {}) do
                    if can(item.blueprint) then covered=covered+item.count
                    elseif not lacks then lacks=item.blueprint end
                end
                if compose(plan.items or {},nil,{},can) then able=true end
            end
        end
        return able or plans==0,lacks,covered
    end

    -- Units a factory gets by its upgrades, and those FAF has taken from a support factory
    -- with the last HQ. Read from BuildableCategory along General.UpgradesTo; FAF writes it
    -- as plain names with spaces: "BUILTBYTIER3FACTORY UEF MOBILE LAND".
    local chains={}
    local function words(text)
        if type(text)~='string' or string.find(text,'[^%w_%s]') then return nil end
        local out,at={},1
        while true do
            local a,b=string.find(text,'[%w_]+',at)
            if not a then break end
            table.insert(out,string.sub(text,a,b)); at=b+1
        end
        return size(out)>0 and out or nil
    end
    local function chain(id)
        if chains[id] then return chains[id] end
        local sets,seen,at={}, {},id
        for _=1,CHAIN_MAX do
            local definition=type(at)=='string' and not seen[at] and (__blueprints or {})[at]
            if type(definition)~='table' then break end
            seen[at]=true
            local economy=type(definition.Economy)=='table' and definition.Economy or {}
            if type(economy.BuildableCategory)=='table' then
                for _,text in ipairs(economy.BuildableCategory) do
                    local set=words(text); if set then table.insert(sets,set) end
                end
            end
            at=type(definition.General)=='table' and definition.General.UpgradesTo or nil
            if type(at)=='string' then at=string.lower(at) end
        end
        local out={}
        if size(sets)>0 then
            for key,definition in pairs(__blueprints) do
                local hash=type(definition)=='table' and definition.CategoriesHash
                local bp=type(definition)=='table' and (type(definition.BlueprintId)=='string' and definition.BlueprintId
                    or type(key)=='string' and key) or nil
                if bp and type(hash)=='table' and hash.MOBILE and not out[bp] then
                    for _,set in ipairs(sets) do
                        local all=true
                        for _,name in ipairs(set) do if not hash[name] then all=false end end
                        if all then out[bp]=true end
                    end
                end
            end
        end
        chains[id]=out
        return out
    end
    -- Units switched off in the lobby never become available.
    local rules=nil
    local function restricted(bp,army)
        if rules==nil then
            local ok,module=D.Pcall(function() return import('/lua/game.lua') end)
            rules=ok and type(module)=='table' and module or false
        end
        if not rules then return false end
        local ok,value=D.Pcall(function() return rules.IsRestricted(bp,army) end)
        return ok and value==true
    end
    function Methods:Planned(g,bp)
        if type(bp)~='string' or not g.root or self:FactoryGone(g.root) then return false end
        local ok,id=D.Pcall(function() return g.root:GetBlueprint().BlueprintId end)
        return ok and type(id)=='string' and chain(id)[bp]==true and not restricted(bp,g.army)
    end
    -- For the panel: what may be put into a squad although it cannot be built now.
    function Methods:Future(g)
        if not g.root or self:FactoryGone(g.root) then return {} end
        local cache=self:BuildCache(g)
        if cache.future then return self:Copy(cache.future) end
        local list={}
        local ok,id=D.Pcall(function() return g.root:GetBlueprint().BlueprintId end)
        if ok and type(id)=='string' then
            for bp in pairs(chain(id)) do
                if not self:Buildable(g,bp) and not restricted(bp,g.army) then table.insert(list,bp) end
            end
        end
        table.sort(list); cache.future=list
        return self:Copy(list)
    end
    -- For the panel: how this squad differs from its plan.
    function Methods:FillInfo(g)
        local fill=g.fill
        if not fill or not g.root then return nil end
        return {wait=fill.wait==true,filled=fill.filled,from=fill.from,lacks=fill.lacks}
    end

    for _,name in ipairs({'StartSquad','TickTiers','TierHolds','CanBuildPlans','Planned','Future','FillInfo'}) do
        Methods[name]=D.Wrap('composition.Methods.'..name,Methods[name])
    end
    Module.Compose=compose -- tests
end

-- FAF's import() returns the module environment, not the returned table.
function GetComposition() return Module end
return Module
