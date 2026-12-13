-- Two independent text controls: only the numerator changes colour.
-- Projected above the factory model, never a ping or selectable sim entity.
local M={}
function M.Color(n,total)
    if total>0 and n>=total*2 then return 'ffff6060' end
    if total>0 and n>total then return 'ffffcf55' end
    return 'ffcbd6dc'
end
function M.New(UI)
    local self={entries={},army=false}
    function self:Clear()
        for _,e in pairs(self.entries) do e.left:Destroy(); e.right:Destroy() end
        self.entries={}
    end
    function self:Update(counters,army)
        self.army=army
        local keep={}
        for _,view in pairs(import('/lua/ui/game/worldview.lua').GetWorldViews()) do
            if view._cameraName~='MiniMap' then
                for _,data in ipairs(counters or {}) do
                    local key=tostring(view) .. ':' .. tostring(data.id); keep[key]=true
                    local e=self.entries[key]
                    if not e then
                        e={left=UI.CreateText(view,'0',12,UI.bodyFont,true),right=UI.CreateText(view,'/0',12,UI.bodyFont,true)}
                        self.entries[key]=e
                        for _,c in ipairs({e.left,e.right}) do c:DisableHitTest(); c.Depth:Set(view.Depth()+6) end
                        local entry=e
                        e.left:SetNeedsFrameUpdate(true)
                        e.left.OnFrame=function()
                            local d=entry.data
                            if not d or GetFocusArmy()~=self.army or view:IsHidden() then entry.left:Hide(); entry.right:Hide(); return end
                            local camera=GetCamera(view._cameraName)
                            local strategic=camera and camera:GetTargetZoom()>((camera:GetMaxZoom()-camera:GetMinZoom())*.4)
                            local p=d.root
                            local coords=view:Project(Vector(p[1],p[2]+(strategic and 0 or d.height),p[3]))
                            if not coords or coords.x<0 or coords.y<0 or coords.x>view.Width() or coords.y>view.Height() then
                                entry.left:Hide(); entry.right:Hide(); return
                            end
                            local font=strategic and 10 or 13
                            entry.left:SetFont(UI.bodyFont,font); entry.right:SetFont(UI.bodyFont,font)
                            local width=entry.left.Width()+entry.right.Width()
                            local x=view.Left()+coords.x+(strategic and 14 or -width/2)
                            local y=view.Top()+coords.y-(strategic and 15 or 12)
                            entry.left.Left:Set(x); entry.left.Top:Set(y)
                            entry.right.Left:Set(x+entry.left.Width()); entry.right.Top:Set(y)
                            entry.left:Show(); entry.right:Show()
                        end
                    end
                    e.data=data
                    e.left:SetText(tostring(data.arrived)); e.right:SetText('/' .. tostring(data.total))
                    e.left:SetColor(M.Color(data.arrived,data.total)); e.right:SetColor('ffacb8c0')
                    e.left:OnFrame()
                end
            end
        end
        for key,e in pairs(self.entries) do if not keep[key] then e.left:Destroy(); e.right:Destroy(); self.entries[key]=nil end end
    end
    return self
end
function GetFactoryCounters() return M end
return M
