local status=false
local lastMessage=''
local lastStatus=''
local notice=false
local armed=false
local panel=false
local swallowed=false
local L=false
local language='us'
local pointList=false
local markerLayer=false
local listSignature=false
local function T(key,args) return L.Text(key,args,language) end
local function Send(action,point)
    armed=false
    LOG('[PSG_PLAYTEST_UI] send action=' .. tostring(action))
    if notice then notice:SetText(T('sending',{T(action)})) end
    SimCallback({Func='SquadAssemblyPlaytest',Args={action=action,point=point}},true)
end
function Update(payload)
    if not status or not payload or payload.army~=GetFocusArmy() then return end
    local snapshot=payload.snapshot or {state='none',step='step_configure',items={},route={}}
    lastStatus=L.Summary(snapshot,language)
    local rows=L.Points(snapshot,language)
    local signature=table.concat(rows,'\n')
    if signature~=listSignature then
        pointList:DeleteAllItems()
        for _,row in ipairs(rows) do pointList:AddItem(row) end
        listSignature=signature
    end
    markerLayer:Update(snapshot,payload.army)
    local i=0
    for line in string.gfind(lastStatus .. '\n','(.-)\n') do
        i=i+1
        if status[i] then status[i]:SetText(line) end
    end
    for n=i+1,table.getn(status) do status[n]:SetText('') end
    if payload.message then
        lastMessage=L.Message(payload.message,language)
        notice:SetText(lastMessage)
        LOG('[PSG_PLAYTEST_UI] response=' .. tostring(payload.message.key or 'unknown') .. ' ' .. lastMessage)
    end
end
function Create(metadata)
    metadata=metadata or {}
    if panel then return end
    L=import(metadata.location .. '/lua/localization.lua').GetLocalization()
    language=__language or 'us'
    local UI=import('/lua/ui/uiutil.lua')
    markerLayer=import(metadata.location .. '/lua/map_markers.lua').GetMapMarkers().New(UI,L,language)
    local Layout=import('/lua/maui/layouthelpers.lua')
    local Group=import('/lua/maui/group.lua').Group
    local Bitmap=import('/lua/maui/bitmap.lua').Bitmap
    local frame=GetFrame(0)
    -- Capture before creating the overlay. Default frame+1 depth can sit below
    -- the world view: visible buttons then receive no mouse events.
    local overlayDepth=frame:GetTopmostDepth()+10
    panel=Group(frame)
    Layout.SetDimensions(panel,350,560)
    Layout.AtRightIn(panel,frame,16)
    panel.Top:Set(function()
        return frame.Top()+math.max(Layout.ScaleNumber(36),
            math.min(math.floor(frame.Height()*0.30),frame.Height()-panel.Height()-Layout.ScaleNumber(80)))
    end)
    panel.Depth:Set(overlayDepth)
    panel:EnableHitTest()
    local function swallowPointer(self,event)
        return event.Type=='ButtonPress' or event.Type=='ButtonRelease'
            or event.Type=='ButtonDClick' or event.Type=='MouseMotion' or event.Type=='WheelRotation'
    end
    panel.HandleEvent=swallowPointer
    local background=Bitmap(panel)
    Layout.FillParent(background,panel)
    background.Depth:Set(overlayDepth+1)
    background:SetSolidColor('dd101820')
    background:UseAlphaHitTest(false)
    background:EnableHitTest()
    background.HandleEvent=swallowPointer
    local toggle=UI.CreateButtonWithDropshadow(frame,'/BUTTON/medium/','Auto squads')
    Layout.SetDimensions(toggle,170,30)
    Layout.AtRightTopIn(toggle,panel,0,-36)
    toggle.Depth:Set(overlayDepth+2)
    toggle:EnableHitTest()
    toggle:UseAlphaHitTest(false)
    local visible=true
    toggle.OnClick=function()
        visible=not visible; armed=false
        if visible then panel:Show() else panel:Hide() end
    end
    local title=UI.CreateText(panel,metadata.name or 'Auto squads',14,UI.bodyFont)
    Layout.AtLeftTopIn(title,panel,8,4)
    title.Depth:Set(overlayDepth+2)
    title:DisableHitTest()
    local choices={'configure','bind','rally','move','patrol','clear','toggle','formation','release','disable','details','release_move'}
    for i,entry in ipairs(choices) do
        local action=entry
        local button=UI.CreateButtonWithDropshadow(panel,'/BUTTON/medium/',T(action))
        Layout.SetDimensions(button,170,30)
        Layout.AtLeftTopIn(button,panel,math.mod(i-1,2)*175,26+math.floor((i-1)/2)*32)
        button.Depth:Set(overlayDepth+2)
        button:EnableHitTest()
        button:UseAlphaHitTest(false)
        button.OnClick=function()
            LOG('[PSG_PLAYTEST_UI] click action=' .. action)
            local ok,err=pcall(function()
                if action=='details' then
                    armed=false
                    pointList:ScrollToTop()
                    notice:SetText(T('list_hint'))
                elseif action=='rally' or action=='move' or action=='patrol' or action=='release_move' then
                    armed=action
                    notice:SetText(T('pick',{T(action)}))
                else Send(action) end
            end)
            if not ok then
                notice:SetText(T('click_error',{T(action)}))
                WARN('[PSG_PLAYTEST_UI] click_failed action=' .. action .. ' error=' .. tostring(err))
            end
        end
    end
    status={}
    for i=1,8 do
        status[i]=UI.CreateText(panel,'',11,UI.bodyFont)
        Layout.AtLeftTopIn(status[i],panel,0,228+(i-1)*14)
        Layout.SetWidth(status[i],334)
        status[i]:SetNewClipToWidth(true)
        status[i].Depth:Set(overlayDepth+2)
        status[i]:DisableHitTest()
    end
    status[1]:SetText(T('step_configure'))
    local listTitle=UI.CreateText(panel,T('list_title'),12,UI.bodyFont)
    Layout.AtLeftTopIn(listTitle,panel,8,342)
    listTitle.Depth:Set(overlayDepth+2); listTitle:DisableHitTest()
    pointList=UI.CreateTextBox(panel)
    Layout.SetDimensions(pointList,310,100)
    Layout.AtLeftTopIn(pointList,panel,8,360)
    pointList.Depth:Set(overlayDepth+2)
    pointList:EnableHitTest()
    pointList.OnClick=function() end -- Selecting a row must not change unit selection.
    pointList:AddItem(T('no_rally')); pointList:AddItem(T('no_route'))
    -- Native Maui Text is one line. Wrap feedback into real text controls so
    -- the actionable part of an error is not clipped off the right edge.
    local feedback={}
    for i=1,5 do
        feedback[i]=UI.CreateText(panel,'',12,UI.bodyFont)
        Layout.AtLeftTopIn(feedback[i],panel,8,478+(i-1)*15)
        Layout.SetWidth(feedback[i],334)
        feedback[i]:SetNewClipToWidth(true)
        feedback[i].Depth:Set(overlayDepth+2)
        feedback[i]:DisableHitTest()
    end
    local WrapText=import('/lua/maui/text.lua').WrapText
    notice={SetText=function(self,text)
        local lines=WrapText(text,feedback[1].Width(),function(value) return feedback[1]:GetStringAdvance(value) end)
        for i=1,5 do feedback[i]:SetText(lines[i] or '') end
        if table.getn(lines)>5 then feedback[5]:SetText(T('more')) end
    end}
    notice:SetText(T('step_configure'))
    -- Intercept only the next explicit point-picking click on a world view.
    -- Outside this mode the stock handler and all normal orders are untouched.
    for _,view in pairs(import('/lua/ui/game/worldview.lua').GetWorldViews()) do
        if view._cameraName~='MiniMap' then
            local previous=view.HandleEvent
            view.HandleEvent=function(self,event)
                if swallowed and event.Type=='ButtonRelease' then
                    swallowed=false; return true
                end
                if armed and event.Type=='ButtonPress' then
                    if event.Modifiers and event.Modifiers.Right then
                        armed=false; swallowed=true; notice:SetText(T('cancel')); return true
                    elseif event.Modifiers and event.Modifiers.Left then
                        swallowed=true
                        local p=GetMouseWorldPos()
                        if p then Send(armed,{p[1],p[2],p[3]}) end
                        return true
                    end
                end
                return previous(self,event)
            end
        end
    end
    panel.OnDestroy=function() markerLayer:Clear(); panel=false; status=false; armed=false end
    LOG('[PSG_PLAYTEST_UI] ready version=' .. tostring(metadata.version or 'unknown') .. ' side=right')
end
