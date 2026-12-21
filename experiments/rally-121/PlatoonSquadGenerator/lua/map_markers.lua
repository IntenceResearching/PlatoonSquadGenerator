-- One bounded UI projection loop, independent of sim/route mutation.
local Module={}
local function MakeLabel(view,point,UI,L,language,owner)
    -- Function arguments, not Lua 5.0 generic-for variables, own the callback.
    local label=UI.CreateText(GetFrame(0),'[' .. L.Text(point.key,nil,language) .. point.index .. ']',15,UI.bodyFont,true)
    label:SetColor(point.color); label:DisableHitTest(); label.Depth:Set(view.Depth()+5)
    -- Render after the world/glow pass, like FAF's native ping overlay.
    label:SetRenderPass(UI.UIRP_PostGlow)
    local p={point.position[1],point.position[2],point.position[3]}
    label.OnFrame=function(control)
        if GetFocusArmy()~=owner.army or (view.IsHidden and view:IsHidden()) then control:Hide(); return end
        local coords=view:Project(Vector(p[1],p[2],p[3]))
        if not coords or coords.x<0 or coords.y<0 or coords.x>view.Width() or coords.y>view.Height() then control:Hide(); return end
        control.Left:Set(view.Left()+coords.x-control.Width()/2)
        control.Top:Set(view.Top()+coords.y-control.Height()-4); control:Show()
    end
    return label
end
function Module.New(UI,L,language)
    local self={labels={},signature=false,army=false,warnings=0}
    function self:Clear()
        if self.driver then self.driver:Destroy(); self.driver=false end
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
        for _,p in ipairs(points) do table.insert(parts,p.key .. p.index .. ':' .. p.position[1] .. ':' .. p.position[2] .. ':' .. p.position[3]) end
        for _,view in pairs(views) do if view and view.Project and view.Width and view.Height and view.Left and view.Top and view.Depth then table.insert(parts,tostring(view)) end end
        table.sort(parts); local signature=table.concat(parts,'|')
        if signature==self.signature then return end
        self:Clear(); self.signature=signature; self.army=army
        for _,view in pairs(views) do
            if view and view.Project and view.Width and view.Height and view.Left and view.Top and view.Depth and view._cameraName~='MiniMap' then
                for _,point in ipairs(points) do table.insert(self.labels,MakeLabel(view,point,UI,L,language,self)) end
            end
        end
        LOG('[PSG_PLAYTEST_UI] marker_state points=' .. table.getn(points) .. ' labels=' .. table.getn(self.labels) .. ' render_pass=' .. tostring(UI.UIRP_PostGlow))
        if table.getn(self.labels)==0 then return end
        local driver=import('/lua/maui/group.lua').Group(GetFrame(0))
        driver.Left:Set(GetFrame(0).Left); driver.Top:Set(GetFrame(0).Top)
        driver.Width:Set(1); driver.Height:Set(1); driver:DisableHitTest(); self.driver=driver
        local elapsed=0
        driver.OnFrame=function(_,delta)
            elapsed=elapsed+(delta or 1/30); if elapsed<1/30 then return end; elapsed=0
            for _,label in ipairs(self.labels) do
                -- v120 audit: retry a failed label after ~1 s instead of
                -- disabling it until the markers are recreated; the WARN
                -- budget still caps log noise for persistent errors.
                if label.psgFailed then
                    label.psgRetry=(label.psgRetry or 30)-1
                    if label.psgRetry<=0 then label.psgFailed=false end
                end
                if not label.psgFailed then
                    local ok,err=pcall(label.OnFrame,label)
                    if not ok then
                        label.psgFailed=true; label.psgRetry=30; label:Hide()
                        if self.warnings<3 then self.warnings=self.warnings+1; WARN('[PSG_PLAYTEST_UI] marker_disabled: ' .. tostring(err)) end
                    end
                end
            end
        end
        driver:SetNeedsFrameUpdate(true); driver:OnFrame(1/30)
    end
    return self
end
function GetMapMarkers() return Module end
return Module
