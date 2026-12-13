-- Persistent UI-only waypoint labels. No pings, sim entities or unit orders.
local Module={}
function Module.New(UI,L,language)
    local self={labels={},signature=false,army=false}
    function self:Clear()
        for _,label in ipairs(self.labels) do label:Destroy() end
        self.labels={}; self.signature=false
    end
    function self:Update(snapshot,army)
        local points={}
        if snapshot.state~='off' and snapshot.state~='none' then
            if snapshot.rally then table.insert(points,{key='marker_rally',position=snapshot.rally,index='',color='ff40dfff'}) end
            for i,step in ipairs(snapshot.route or {}) do
                table.insert(points,{key='marker_' .. step.action,position=step.position,index=tostring(i),color=step.action=='patrol' and 'ff70ff70' or 'ffffd050'})
            end
        end
        local views=import('/lua/ui/game/worldview.lua').GetWorldViews()
        local parts={tostring(army),tostring(snapshot.id)}
        for _,p in ipairs(points) do table.insert(parts,p.key .. p.index .. ':' .. tostring(p.position[1]) .. ':' .. tostring(p.position[3])) end
        -- Include view identities, so recreated views acquire their labels.
        for _,view in pairs(views) do table.insert(parts,tostring(view)) end
        table.sort(parts)
        local signature=table.concat(parts,'|')
        if signature==self.signature then return end
        self:Clear(); self.signature=signature; self.army=army
        for _,view in pairs(views) do
            if view._cameraName~='MiniMap' then
                for _,point in ipairs(points) do
                    local label=UI.CreateText(view,'[' .. L.Text(point.key,nil,language) .. point.index .. ']',15,UI.bodyFont,true)
                    label:SetColor(point.color); label:DisableHitTest()
                    label.Depth:Set(view.Depth()+5)
                    local p={point.position[1],point.position[2],point.position[3]}
                    label:SetNeedsFrameUpdate(true)
                    label.OnFrame=function(control)
                        if GetFocusArmy()~=self.army or view:IsHidden() then control:Hide(); return end
                        local coords=view:Project(Vector(p[1],p[2],p[3]))
                        if not coords or coords.x<0 or coords.y<0 or coords.x>view.Width() or coords.y>view.Height() then
                            control:Hide(); return
                        end
                        control.Left:Set(view.Left()+coords.x-control.Width()/2)
                        control.Top:Set(view.Top()+coords.y-control.Height()-4)
                        control:Show()
                    end
                    table.insert(self.labels,label)
                    label:OnFrame()
                end
            end
        end
    end
    return self
end
function GetMapMarkers() return Module end
return Module
