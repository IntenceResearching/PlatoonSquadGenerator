-- Two independent text controls: only the numerator changes colour.
-- Projected above the factory model, never a ping or selectable sim entity.
local M={}
function M.Color(n,total)
    if total>0 and n>=total*2 then return 'ffff6060' end
    if total>0 and n>total then return 'ffffcf55' end
    return 'ffcbd6dc'
end
local function CreateEntry(view,UI,owner)
    local entry={left=UI.CreateText(GetFrame(0),'0',12,UI.bodyFont,true),right=UI.CreateText(GetFrame(0),'/0',12,UI.bodyFont,true)}
    for _,c in ipairs({entry.left,entry.right}) do c:DisableHitTest(); c.Depth:Set(view.Depth()+6); c:SetRenderPass(UI.UIRP_PostGlow) end
    entry.left.OnFrame=function()
        local d=entry.data
        if not d or GetFocusArmy()~=owner.army or (view.IsHidden and view:IsHidden()) then entry.left:Hide(); entry.right:Hide(); return end
        local camera=GetCamera(view._cameraName)
        local strategic=camera and camera:GetTargetZoom()>((camera:GetMaxZoom()-camera:GetMinZoom())*.4)
        local p=d.root
        local coords=view:Project(Vector(p[1],p[2]+(strategic and 0 or d.height),p[3]))
        if not coords or coords.x<0 or coords.y<0 or coords.x>view.Width() or coords.y>view.Height() then entry.left:Hide(); entry.right:Hide(); return end
        local font=strategic and 10 or 13
        if entry.font~=font then entry.font=font; entry.left:SetFont(UI.bodyFont,font); entry.right:SetFont(UI.bodyFont,font) end
        local width=entry.left.Width()+entry.right.Width()
        local x=view.Left()+coords.x+(strategic and 14 or -width/2)
        local y=view.Top()+coords.y-(strategic and 15 or 12)
        entry.left.Left:Set(x); entry.left.Top:Set(y)
        entry.right.Left:Set(x+entry.left.Width()); entry.right.Top:Set(y)
        entry.left:Show(); entry.right:Show()
    end
    return entry
end
function M.New(UI)
    local self={entries={},army=false,warnings=0}
    function self:Clear()
        if self.driver then self.driver:Destroy(); self.driver=false end
        for _,e in pairs(self.entries) do e.left:Destroy(); e.right:Destroy() end
        self.entries={}
    end
    function self:Update(counters,army)
        self.army=army; local keep={}; local count=0
        for _,view in pairs(import('/lua/ui/game/worldview.lua').GetWorldViews()) do
            if view and view.Project and view.Width and view.Height and view.Left and view.Top and view.Depth and view._cameraName~='MiniMap' then
                for _,data in ipairs(counters or {}) do
                    local key=tostring(view) .. ':' .. tostring(data.id); keep[key]=true; count=count+1
                    local e=self.entries[key]
                    if not e then e=CreateEntry(view,UI,self); self.entries[key]=e end
                    e.data=data
                    if e.n~=data.arrived or e.total~=data.total then
                        e.n=data.arrived; e.total=data.total
                        e.left:SetText(tostring(data.arrived)); e.right:SetText('/' .. tostring(data.total))
                        e.left:SetColor(M.Color(data.arrived,data.total)); e.right:SetColor('ffacb8c0')
                    end
                end
            end
        end
        for key,e in pairs(self.entries) do if not keep[key] then e.left:Destroy(); e.right:Destroy(); self.entries[key]=nil end end
        if not self.driver and count>0 then
            local driver=import('/lua/maui/group.lua').Group(GetFrame(0))
            driver.Left:Set(GetFrame(0).Left); driver.Top:Set(GetFrame(0).Top)
        driver.Width:Set(1); driver.Height:Set(1); driver:DisableHitTest(); self.driver=driver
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
