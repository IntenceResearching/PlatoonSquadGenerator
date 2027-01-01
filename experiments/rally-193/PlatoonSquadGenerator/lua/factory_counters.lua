-- Two independent text controls: only the numerator changes colour.
-- Projected above the factory model, never a ping or selectable sim entity.
local M={}
-- WorldView can be destroyed while an entry still owns it. FAF exposes the
-- C-side liveness check as global IsDestroyed(view), not view:IsDestroyed().
-- Keep the check protected: older clients and mocks may not provide it.
local function ViewAlive(view)
    if not view then return false end
    local ok,destroyed=pcall(function()
        if type(IsDestroyed)=='function' then return IsDestroyed(view) end
        return false
    end)
    return ok and not destroyed
end
local function Usable(view)
    if not ViewAlive(view) then return false end
    local ok,usable=pcall(function()
        return view.Project and view.Width and view.Height and view.Left and view.Top and view.Depth
            and view._cameraName~='MiniMap'
    end)
    return ok and usable==true
end
local function ViewDepth(view)
    if not ViewAlive(view) then return nil end
    local ok,depth=pcall(function() return view.Depth() end)
    if not ok or type(depth)~='number' then return nil end
    return depth
end
local function ViewHidden(view)
    if not ViewAlive(view) then return true end
    local ok,hidden=pcall(function() return view.IsHidden and view:IsHidden() or false end)
    -- A live view keeps the existing driver retry on an engine error.
    if not ok then error(hidden) end
    return hidden==true
end
local function ViewProjection(view,position)
    -- Check before IsHidden and Project, then protect the whole coordinate read.
    -- false means a dead view; nil means hidden or no projected point.
    if not ViewAlive(view) then return false end
    local ok,result=pcall(function()
        if view.IsHidden and view:IsHidden() then return nil end
        local at=view:Project(position)
        if not at then return nil end
        local width,height,left,top=view.Width(),view.Height(),view.Left(),view.Top()
        if type(at.x)~='number' or type(at.y)~='number' or type(width)~='number'
            or type(height)~='number' or type(left)~='number' or type(top)~='number' then return nil end
        return {x=at.x,y=at.y,width=width,height=height,left=left,top=top}
    end)
    -- Keep the driver's existing retry for a live view's projection error.
    -- Only a liveness failure returns false and hides the entry at once.
    if not ok then error(result) end
    return result
end
function M.Color(n,total)
    if total>0 and n>=total*2 then return 'ffff6060' end
    if total>0 and n>total then return 'ffffcf55' end
    return 'ffcbd6dc'
end
local function CreateEntry(view,UI,owner)
    if not Usable(view) then return nil end
    local depth=ViewDepth(view)
    if depth==nil then return nil end
    local entry={left=UI.CreateText(GetFrame(0),'0',12,UI.bodyFont,true),right=UI.CreateText(GetFrame(0),'/0',12,UI.bodyFont,true)}
    for _,c in ipairs({entry.left,entry.right}) do c:DisableHitTest(); c.Depth:Set(depth+6); c:SetRenderPass(UI.UIRP_PostGlow) end
    entry.left.OnFrame=function()
        local d=entry.data
        if not d or GetFocusArmy()~=owner.army or not Usable(view) or ViewHidden(view) then entry.left:Hide(); entry.right:Hide(); return end
        local camera=GetCamera(view._cameraName)
        local strategic=camera and camera:GetTargetZoom()>((camera:GetMaxZoom()-camera:GetMinZoom())*.4)
        local p=d.root
        local coords=ViewProjection(view,Vector(p[1],p[2]+(strategic and 0 or d.height),p[3]))
        if not coords or coords.x<0 or coords.y<0 or coords.x>coords.width or coords.y>coords.height then entry.left:Hide(); entry.right:Hide(); return end
        local font=strategic and 10 or 13
        if entry.font~=font then entry.font=font; entry.left:SetFont(UI.bodyFont,font); entry.right:SetFont(UI.bodyFont,font) end
        local width=entry.left.Width()+entry.right.Width()
        local x=coords.left+coords.x+(strategic and 14 or -width/2)
        local y=coords.top+coords.y-(strategic and 15 or 12)
        entry.left.Left:Set(x); entry.left.Top:Set(y)
        entry.right.Left:Set(x+entry.left.Width()); entry.right.Top:Set(y)
        entry.left:Show(); entry.right:Show()
    end
    return entry
end
function M.New(UI)
    -- v192: created/destroyed texts and frame drivers, for the ui_summary line
    -- (audit of game 28353737).  Read only; never a decision.
    local self={entries={},army=false,warnings=0,ledger={created={},destroyed={},clears=0,updates=0}}
    local function Made(kind,amount) local c=self.ledger.created; c[kind]=(c[kind] or 0)+(amount or 1) end
    local function Gone(kind,amount) local d=self.ledger.destroyed; d[kind]=(d[kind] or 0)+(amount or 1) end
    function self:Ledger() return self.ledger end
    function self:Clear()
        self.ledger.clears=self.ledger.clears+1
        if self.driver then self.driver:Destroy(); self.driver=false; Gone('frame_drivers') end
        for _,e in pairs(self.entries) do e.left:Destroy(); e.right:Destroy(); Gone('counter_texts',2) end
        self.entries={}
    end
    function self:Update(counters,army)
        self.ledger.updates=self.ledger.updates+1
        self.army=army; local keep={}; local count=0
        for _,view in pairs(import('/lua/ui/game/worldview.lua').GetWorldViews()) do
            if Usable(view) and ViewDepth(view)~=nil then
                for _,data in ipairs(counters or {}) do
                    local key=tostring(view) .. ':' .. tostring(data.id)
                    local e=self.entries[key]
                    if not e then
                        e=CreateEntry(view,UI,self)
                        if e then self.entries[key]=e; Made('counter_texts',2) end
                    end
                    if e then
                        keep[key]=true; count=count+1
                        e.data=data
                        if e.n~=data.arrived or e.total~=data.total then
                            e.n=data.arrived; e.total=data.total
                            e.left:SetText(tostring(data.arrived)); e.right:SetText('/' .. tostring(data.total))
                            e.left:SetColor(M.Color(data.arrived,data.total)); e.right:SetColor('ffacb8c0')
                        end
                    end
                end
            end
        end
        for key,e in pairs(self.entries) do if not keep[key] then e.left:Destroy(); e.right:Destroy(); self.entries[key]=nil; Gone('counter_texts',2) end end
        if not self.driver and count>0 then
            local driver=import('/lua/maui/group.lua').Group(GetFrame(0))
            driver.Left:Set(GetFrame(0).Left); driver.Top:Set(GetFrame(0).Top)
            driver.Width:Set(1); driver.Height:Set(1); driver:DisableHitTest(); self.driver=driver
            Made('frame_drivers')
            local elapsed=0
            driver.OnFrame=function(_,delta)
                elapsed=elapsed+(delta or 1/30); if elapsed<1/30 then return end; elapsed=0
                for _,e in pairs(self.entries) do
                    -- v120 audit: a failed projection retries after ~1 s
                    -- instead of staying disabled until the entry is
                    -- recreated; the WARN budget still caps log noise for
                    -- persistent errors.
                    if e.failed then
                        e.retryIn=(e.retryIn or 30)-1
                        if e.retryIn<=0 then e.failed=false end
                    end
                    if not e.failed then
                        local ok,err=pcall(e.left.OnFrame,e.left)
                        if not ok then
                            e.failed=true; e.retryIn=30; e.left:Hide(); e.right:Hide()
                            if self.warnings<3 then self.warnings=self.warnings+1; WARN('[PSG_PLAYTEST_UI] counter_disabled: ' .. tostring(err)) end
                        end
                    end
                end
            end
            driver:SetNeedsFrameUpdate(true)
        end
        if self.driver then self.driver:SetNeedsFrameUpdate(count>0); self.driver:OnFrame(1/30) end
    end
    return self
end
function GetFactoryCounters() return M end
return M
