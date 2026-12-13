-- Compact tabbed UI. Keep state in one table for Lua 5.0's 32-upvalue limit.
local S={panel=false,armed=false,swallowed=false,
    snapshot={state='none',items={},route={},plans={},catalogue={}},
    draft={},dirty=false,draftGroup=false,planIndex=1,selectedBlueprint=false,
    groups={},selectedRoute=false,routeOwn=false,tab='groups',Render=false,confirmImmediate=false}
local function T(key,args) return S.L.Text(key,args,S.language) end
local function Copy(value)
    if type(value)~='table' then return value end
    local out={}; for k,v in pairs(value) do out[k]=Copy(v) end; return out
end
local function Send(action,point,extra)
    if action=='plans_save' then
        for _,plan in ipairs((extra or {}).plans or {}) do
            if table.getn(plan.items or {})==0 then S.notice:SetText(T('empty_plan')); return end
        end
    end
    if S.openingGroup and action~='focus' and action~='group_open' then
        S.notice:SetText(T('group_loading')); return
    end
    local args=extra or {}; args.action=action; args.point=point
    if action~='focus' then S.armed=false end
    LOG('[PSG_PLAYTEST_UI] send action=' .. action)
    SimCallback({Func='SquadAssemblyPlaytest',Args=args},true)
end
local function Name(bp)
    if not S.nameIndex then
        S.nameIndex={}
        for key,definition in pairs(__blueprints or {}) do
            if type(definition)=='table' then
                local id=type(definition.BlueprintId)=='string' and definition.BlueprintId or key
                if type(id)=='string' then S.nameIndex[id]=definition end
            end
        end
    end
    local definition=S.nameIndex[bp]
    if definition then return LOC(definition.Description or (definition.General or {}).UnitName or bp) end
    return bp
end
local function Plan()
    return S.draft[S.planIndex]
end
local function Changed()
    S.dirty=true; S.confirmImmediate=false; S.confirmDelete=false; if S.notice then S.notice:SetText(T('dirty')) end
    if S.Render then S.Render() end
end
local function Rows(list,rows)
    local signature=table.concat(rows,'\n')
    if signature==list.psgSignature then return end
    list.psgSignature=signature
    list:DeleteAllItems(); for _,row in ipairs(rows) do list:AddItem(row) end
end
-- Maui visibility must be applied to the descendants explicitly. A hidden
-- Group alone is not a reliable visibility boundary for separately drawn controls.
local function Help(control,key,title)
    local previous=control.psgHelpBase or control.HandleEvent or function() return false end
    control.psgHelpBase=previous
    control:EnableHitTest(false)
    control.HandleEvent=function(self,event)
        if event.Type=='MouseEnter' then
            local text=type(title)=='function' and title() or title or T(key)
            S.Tooltip.CreateMouseoverDisplay(self,{text=text,body=T('tip_' .. key)},1.2,true,320,true)
        elseif event.Type=='MouseExit' then S.Tooltip.DestroyMouseoverDisplay() end
        return previous(self,event)
    end
end
local function TreeVisible(root,visible)
    root:ApplyFunction(function(control)
        if visible and not control.psgHidden then control:Show() else control:Hide() end
    end)
end
local function PagesVisible()
    for key,page in pairs(S.pages) do TreeVisible(page,not S.panel:IsHidden() and key==S.tab) end
end
local function ShowTab(name)
    S.tab=name; S.armed=false
    if S.Tooltip then S.Tooltip.DestroyMouseoverDisplay() end
    S.Render()
end
local function Arm(action)
    S.armed=action; S.notice:SetText(T('pick',{T(action)}))
end
function Update(payload)
    if not S.panel or not payload or payload.army~=GetFocusArmy() then return end
    S.snapshot=payload.snapshot or S.snapshot
    S.groups=payload.groups or S.groups
    if S.openingGroup and S.snapshot.id==S.openingGroup then S.tab='overview'; S.openingGroup=false end
    if S.openingGroup and payload.message then
        if payload.message.key=='opened' and S.snapshot.id==S.openingGroup then S.tab='overview'; S.openingGroup=false
        elseif payload.message.key=='group_unavailable' or payload.message.key=='revision_conflict' then S.openingGroup=false end
    end
    if payload.message and payload.message.key=='m05' then S.tab=(S.snapshot.total or 0)==0 and 'squads' or 'route_tab' end
    if payload.message and (payload.message.key=='plans_saved' or payload.message.key=='plans_pending' or payload.message.key=='plans_deleted' or payload.message.key=='squads_cleared') then S.dirty=false end
    if S.draftGroup~=S.snapshot.id then
        S.confirmClearGroup=false; S.confirmRemoveGroup=false
        S.draftGroup=S.snapshot.id; S.dirty=false; S.planIndex=1; S.routeOwn=false
    end
    if not S.dirty then S.draft=Copy(S.snapshot.plans or {}); S.planIndex=math.max(1,math.min(S.planIndex,table.getn(S.draft))) end
    if S.addAfterEnable and S.snapshot.id and S.snapshot.state~='off' then
        S.addAfterEnable=false
        if table.getn(S.draft)==0 then table.insert(S.draft,{items={},repeats=1,formation='GrowthFormation'}); S.dirty=true end
        S.planIndex=1
    elseif S.addAfterEnable and payload.message and not S.snapshot.id then S.addAfterEnable=false end
    S.Render()
    for _,item in ipairs({{name='markers',layer=S.markers,data=S.snapshot},{name='counters',layer=S.counters,data=payload.counters or {}}}) do
        if not item.layer.psgDisabled then
            local ok,err=pcall(item.layer.Update,item.layer,item.data,payload.army)
            if not ok then item.layer.psgDisabled=true; pcall(item.layer.Clear,item.layer); WARN('[PSG_PLAYTEST_UI] ' .. item.name .. '_disabled: ' .. tostring(err)) end
        end
    end
    if payload.message then
        S.notice:SetText(S.L.Message(payload.message,S.language))
        LOG('[PSG_PLAYTEST_UI] response=' .. tostring(payload.message.key))
    end
end
function Create(metadata)
    if S.panel then return end
    S.L=import(metadata.location .. '/lua/localization.lua').GetLocalization(); S.language=__language or 'us'
    S.routeDiagnostics=import(metadata.location .. '/lua/route_diagnostics.lua').GetRouteDiagnostics()
    S.Tooltip=import('/lua/ui/game/tooltip.lua')
    S.UI=import('/lua/ui/uiutil.lua'); S.Layout=import('/lua/maui/layouthelpers.lua')
    S.Group=import('/lua/maui/group.lua').Group; S.Bitmap=import('/lua/maui/bitmap.lua').Bitmap
    S.markers=import(metadata.location .. '/lua/map_markers.lua').GetMapMarkers().New(S.UI,S.L,S.language)
    S.counters=import(metadata.location .. '/lua/factory_counters.lua').GetFactoryCounters().New(S.UI)
    local frame=GetFrame(0); local depth=frame:GetTopmostDepth()+10
    local function Size(c,w,h) S.Layout.SetDimensions(c,w,h) end
    local function Place(c,parent,x,y) S.Layout.AtLeftTopIn(c,parent,x,y) end
    local function Text(parent,text,x,y,size)
        local c=S.UI.CreateText(parent,text,size or 12,S.UI.bodyFont)
        Place(c,parent,x,y); c.Depth:Set(depth+3)
        Help(c,'status',function() return c.GetText and c:GetText() or text end); return c
    end
    local function Button(parent,key,x,y,w,fn)
        local c=S.UI.CreateButtonWithDropshadow(parent,'/BUTTON/medium/',T(key))
        Size(c,w or 160,28); Place(c,parent,x,y); c.Depth:Set(depth+4)
        c:EnableHitTest(); c:UseAlphaHitTest(false)
        c.OnClick=function()
            local ok,err=pcall(fn)
            if not ok then S.openingGroup=false; WARN('[PSG_PLAYTEST_UI] click_failed ' .. key .. ': ' .. tostring(err)); S.notice:SetText(T('click_error',{T(key)})) end
        end
        Help(c,key)
        return c
    end
    local function List(parent,x,y,w,h,key)
        local c=S.UI.CreateTextBox(parent); Size(c,w,h); Place(c,parent,x,y); c.Depth:Set(depth+3)
        c:EnableHitTest(); Help(c,key or 'list'); return c
    end
    S.panel=S.Group(frame); Size(S.panel,360,510); S.Layout.AtRightIn(S.panel,frame,16)
    S.panel.Top:Set(function() return frame.Top()+math.max(S.Layout.ScaleNumber(38),math.min(frame.Height()*.22,frame.Height()-S.panel.Height()-S.Layout.ScaleNumber(85))) end)
    S.panel.Depth:Set(depth); S.panel:EnableHitTest()
    local function Swallow(self,event)
        return event.Type=='ButtonPress' or event.Type=='ButtonRelease' or event.Type=='ButtonDClick' or event.Type=='WheelRotation' or event.Type=='MouseMotion'
    end
    S.panel.HandleEvent=Swallow
    local bg=S.Bitmap(S.panel); S.Layout.FillParent(bg,S.panel); bg.Depth:Set(depth+1); bg:SetSolidColor('ed101c28')
    bg:UseAlphaHitTest(false); bg:EnableHitTest(); bg.HandleEvent=Swallow
    local stripe=S.Bitmap(S.panel); Size(stripe,360,3); Place(stripe,S.panel,0,0); stripe:SetSolidColor('ff50b9c9'); stripe:DisableHitTest(); stripe.Depth:Set(depth+2)
    Text(S.panel,'PLATOON SQUAD GENERATOR',12,10,14)
    -- The visibility button follows the panel, but remains visible when it is hidden.
    local visibility=Button(frame,'auto_panel',0,0,120,function() S.armed=false; S.Tooltip.DestroyMouseoverDisplay(); if S.panel:IsHidden() then TreeVisible(S.panel,true); S.Render() else TreeVisible(S.panel,false) end end)
    -- Button() already anchored Left/Top. Do not add Right as well: that
    -- stretches the native nine-patch from frame.Left to panel.Right.
    visibility.Left:Set(function() return S.panel.Right()-visibility.Width() end)
    visibility.Top:Set(function() return S.panel.Top()-S.Layout.ScaleNumber(32) end)
    local powerButton=Button(S.panel,'power',8,34,344,function() if S.snapshot.state=='fault' then Send('repair') else Send('power') end end)
    S.pages={}
    for i,name in ipairs({'groups','overview','squads','route_tab','advanced'}) do
        local key=name
        Button(S.panel,key,8+(i-1)*69,67,67,function() ShowTab(key) end)
        local page=S.Group(S.panel); Size(page,344,330); Place(page,S.panel,8,104); page.Depth:Set(depth+2); page:DisableHitTest(); S.pages[key]=page
    end
    local cardIcons={}
    local iconSignature=false
    local page=S.pages.groups
    S.groupList=List(page,4,4,320,238,'groups')
    S.groupList.OnClick=function(self,row)
        if S.dirty then S.notice:SetText(T('dirty')); return end
        local g=S.groups[row+1]; if not g then return end
        local unit=GetUnitById(g.rootEntityId)
        if not unit or unit:IsDead() or unit:GetArmy()~=GetFocusArmy() then S.notice:SetText(T('group_unavailable')); return end
        S.confirmRemoveGroup=false; S.confirmClearGroup=false
        SelectUnits({unit}); S.openingGroup=g.id; S.openWait=0; Send('group_open',nil,{groupId=g.id})
    end
    Button(page,'add_group',4,250,332,function()
        if S.dirty then S.notice:SetText(T('dirty')); return end
        Send('configure')
    end)
    Button(page,'remove_group',4,286,332,function()
        if not S.snapshot.id or S.dirty then S.notice:SetText(T('dirty')); return end
        if not S.confirmRemoveGroup then S.confirmRemoveGroup=true; S.notice:SetText(T('confirm_remove_group')); return end
        S.confirmRemoveGroup=false; Send('disable',nil,{groupId=S.snapshot.id,expectedRevision=S.snapshot.revision})
    end)
    page=S.pages.overview
    S.summary={}
    for i=1,4 do S.summary[i]=Text(page,'',4,8+(i-1)*25,i==1 and 17 or 12); S.Layout.SetWidth(S.summary[i],334); S.summary[i]:SetNewClipToWidth(true) end
    local primary=Button(page,'next_step',4,278,336,function()
        local s=S.snapshot
        if s.completed then Send('sequence_restart',nil,{groupId=s.id,expectedRevision=s.revision})
        elseif s.state=='fault' then Send('repair')
        elseif not s.id or s.state=='off' then Send('power')
        elseif (s.total or 0)==0 then ShowTab('squads')
        elseif not s.rally then Arm('rally')
        elseif table.getn(s.route or {})==0 then ShowTab('route_tab')
        elseif s.state=='paused' then Send('power')
        else ShowTab('squads') end
    end)
    page=S.pages.squads
    Text(page,T('composition_hint'),4,0,11)
    S.planList=List(page,4,20,320,54,'plan_list')
    S.planList.OnClick=function(self,row) S.confirmDelete=false; S.planIndex=row+1; S.routeOwn=Plan() and Plan().route~=nil or false; S.Render() end
    Button(page,'add_plan',4,78,106,function()
        if not S.snapshot.id or S.snapshot.state=='off' then S.addAfterEnable=true; Send('power'); return end
        if table.getn(S.draft)>=16 then return end
        table.insert(S.draft,{items={},repeats=1,formation='GrowthFormation'}); S.planIndex=table.getn(S.draft); Changed()
    end)
    Button(page,'delete_plan',118,78,106,function()
        if not Plan() then return end
        if not S.confirmDelete then S.confirmDelete=true; S.notice:SetText(T('delete_warning')); return end
        S.confirmDelete=false
        table.remove(S.draft,S.planIndex); S.planIndex=math.max(1,S.planIndex-1); Changed()
        local valid=true
        for _,plan in ipairs(S.draft) do if table.getn(plan.items)==0 then valid=false end end
        if valid then Send('plans_delete',nil,{plans=Copy(S.draft)}) end
    end)
    Button(page,'up',232,78,48,function() if S.planIndex>1 then S.draft[S.planIndex],S.draft[S.planIndex-1]=S.draft[S.planIndex-1],S.draft[S.planIndex]; S.planIndex=S.planIndex-1; Changed() end end)
    Button(page,'down',286,78,48,function() if S.planIndex<table.getn(S.draft) then S.draft[S.planIndex],S.draft[S.planIndex+1]=S.draft[S.planIndex+1],S.draft[S.planIndex]; S.planIndex=S.planIndex+1; Changed() end end)
    S.catalogueList=List(page,4,112,174,94,'unit_list')
    S.catalogueList.OnClick=function(self,row) S.selectedBlueprint=(S.snapshot.catalogue or {})[row+1]; S.Render()
        if S.selectedBlueprint then S.notice:SetText(T('type_selected',{Name(S.selectedBlueprint)})) else S.notice:SetText(T('catalogue_empty')) end end
    S.icon=S.Bitmap(page); Size(S.icon,42,42); Place(S.icon,page,192,112); S.icon.Depth:Set(depth+3); S.icon:DisableHitTest(); Help(S.icon,'unit_list')
    Button(page,'remove_unit',236,114,48,function()
        if not Plan() then S.notice:SetText(T('add_plan_first')); return end
        if not S.selectedBlueprint then S.notice:SetText(T('select_type_first')); return end
        for i,item in ipairs(Plan().items) do if item.blueprint==S.selectedBlueprint then item.count=item.count-1; if item.count==0 then table.remove(Plan().items,i) end; Changed(); return end end
    end)
    Button(page,'add_unit',288,114,48,function()
        if not Plan() then S.notice:SetText(T('add_plan_first')); return end
        if not S.selectedBlueprint then S.notice:SetText(T('select_type_first')); return end
        for _,item in ipairs(Plan().items) do if item.blueprint==S.selectedBlueprint then item.count=item.count+1; Changed(); return end end
        table.insert(Plan().items,{blueprint=S.selectedBlueprint,count=1}); Changed()
    end)
    local settings=S.Group(page); Size(settings,344,350); Place(settings,page,0,0); settings:DisableHitTest()
    S.repeatText=Text(settings,'',190,164,11); Help(S.repeatText,'repeat_more',T('repeat_more'))
    Button(settings,'repeat_less',190,181,62,function() if Plan() then Plan().repeats=math.max(1,Plan().repeats-1); Changed() end end)
    Button(settings,'repeat_more',266,181,62,function() if Plan() then Plan().repeats=math.min(99,Plan().repeats+1); Changed() end end)
    S.compositionList=List(page,4,214,320,46,'composition_list')
    S.compositionList.OnClick=function(self,row) if Plan() and Plan().items[row+1] then S.selectedBlueprint=Plan().items[row+1].blueprint; S.Render() end end
    Button(page,'queue_read',4,268,106,function() Send('queue_read',nil,{index=S.planIndex}) end)
    Button(page,'save_plans',118,268,220,function() Send('plans_save',nil,{plans=Copy(S.draft)}) end)
    Button(page,'settings',4,305,164,function() S.editorDetails=not S.editorDetails; S.Render() end)
    S.formationText=Text(settings,'',176,305,11); Help(S.formationText,'column',T('formation'))
    -- Schematics are native text, not assets or custom movement algorithms.
    Button(settings,'wide',4,322,164,function() if Plan() then Plan().formation='AttackFormation'; Changed() end end)
    Button(settings,'column',176,322,164,function() if Plan() then Plan().formation='GrowthFormation'; Changed() end end)
    for _,layout in ipairs({{x=135,wide=true},{x=307,wide=false}}) do
        for i=1,6 do
            local dot=S.Bitmap(settings); Size(dot,3,3)
            local col=layout.wide and math.mod(i-1,3) or math.mod(i-1,2)
            local row=layout.wide and math.floor((i-1)/3) or math.floor((i-1)/2)
            Place(dot,settings,layout.x+col*5,330+row*4); dot:SetSolidColor('ff94d4dd')
            dot.Depth:Set(depth+5); dot:DisableHitTest()
        end
    end
    page=S.pages.route_tab
    S.routeTitle=Text(page,'',4,0,12); Help(S.routeTitle,'route_scope',T('route_scope'))
    Button(page,'route_scope',4,25,332,function()
        if not Plan() then S.notice:SetText(T('no_group')); return end
        S.routeOwn=not S.routeOwn
        if S.routeOwn then Plan().route=Copy(S.snapshot.route or {}) else Plan().route=nil end
        Changed()
    end)
    S.pointList=List(page,4,62,320,152,'route_list')
    S.pointList.OnClick=function(self,row) S.selectedRoute=row+1 end
    Text(page,T('route_hint'),4,220,11)
    Button(page,'move',4,244,164,function() Arm('move') end)
    Button(page,'patrol',176,244,164,function() Arm('patrol') end)
    Button(page,'route_delete',4,278,164,function()
        if S.routeOwn and Plan() then if S.selectedRoute and Plan().route[S.selectedRoute] then table.remove(Plan().route,S.selectedRoute); Changed() end
        elseif S.selectedRoute then Send('route_delete',nil,{index=S.selectedRoute}) end
    end)
    Button(page,'save_plans',176,278,164,function() if S.dirty then Send('plans_save',nil,{plans=Copy(S.draft)}) end end)
    page=S.pages.advanced
    Text(page,T('withdraw_hint'),4,0,11)
    Button(page,'release',4,305,164,function() Send('release') end)
    Button(page,'route_diagnostics',176,305,164,function()
        if (S.diagCooldown or 0)>0 then return end
        S.diagCooldown=1
        local rows=S.routeDiagnostics.Emit(S.snapshot,GetFocusArmy(),GetUnitById,LOG)
        S.notice:SetText(T('route_diagnostics_done',{rows}))
    end)
    Button(page,'bind',4,30,332,function() Send('bind') end)
    local productionButton=Button(page,'production_toggle',4,68,332,function()
        local s=S.snapshot
        local enabled=s.production and s.production.enabled
        local args={groupId=s.id,expectedRevision=s.revision}
        if not enabled then
            local u=s.entityId and GetUnitById(s.entityId)
            if not u or u:IsDead() or u:GetArmy()~=GetFocusArmy() or not u.IsRepeatQueue then
                S.notice:SetText(T('production_repeat')); return
            end
            args.nativeRepeat=u:IsRepeatQueue()
        end
        Send(enabled and 'production_disable' or 'production_enable',nil,args)
    end)
    Button(page,'squads_clear',4,106,332,function()
        if S.dirty then S.notice:SetText(T('dirty')); return end
        if S.confirmClearGroup~=S.snapshot.id then S.confirmClearGroup=S.snapshot.id; S.notice:SetText(T('confirm_clear_squads')); return end
        S.confirmClearGroup=false
        Send('squads_clear',nil,{groupId=S.snapshot.id,expectedRevision=S.snapshot.revision})
    end)
    Button(page,'release_move',4,144,332,function() Arm('release_move') end)
    Button(page,'disable',4,182,332,function() Send('disable') end)
    local cycleButton=Button(page,'cycle_list',4,218,332,function()
        local s=S.snapshot
        Send('cycle_list',nil,{groupId=s.id,expectedRevision=s.revision,value=not s.cycleList})
    end)
    Button(page,'apply_now',4,265,332,function()
        if not S.confirmImmediate then S.confirmImmediate=true; S.notice:SetText(T('apply_warning')); return end
        S.confirmImmediate=false; Send('plans_save',nil,{plans=Copy(S.draft),immediate=true})
    end)
    S.factoryList=List(S.pages.overview,4,115,320,90,'factory_list')
    local feedback={}
    for i=1,3 do feedback[i]=Text(S.panel,'',12,458+(i-1)*14,11); S.Layout.SetWidth(feedback[i],334); feedback[i]:SetNewClipToWidth(true) end
    S.notice={SetText=function(self,text)
        local lines=import('/lua/maui/text.lua').WrapText(text,feedback[1].Width(),function(value) return feedback[1]:GetStringAdvance(value) end)
        for i=1,3 do feedback[i]:SetText(lines[i] or '') end
    end}
    S.Render=function()
        local s=S.snapshot
        local groupRows={}
        for _,g in ipairs(S.groups) do
            table.insert(groupRows,'#' .. g.id .. ' ' .. tostring(g.rootBlueprintId) .. ' ' .. tostring(g.rootTier or '') .. ' | ' .. T('state_' .. g.status) .. ' | ' .. T('group_counts',{g.assistants,g.squads}))
        end
        Rows(S.groupList,groupRows)
        local factoryRows={}
        for _,g in ipairs(S.groups) do
            if g.id==s.id then
                for _,f in ipairs(g.factories or {}) do
                    table.insert(factoryRows,'#' .. f.entityId .. ' ' .. tostring(f.blueprintId) .. ' ' .. tostring(f.tier) .. ' ' .. T('factory_' .. f.kind) .. ' ' .. T('factory_role_' .. f.role))
                end
            end
        end
        Rows(S.factoryList,factoryRows)
        if productionButton.label then productionButton.label:SetText(T(s.production and s.production.enabled and 'production_on' or 'production_off')) end
        if cycleButton.label then cycleButton.label:SetText(T(s.cycleList==false and 'cycle_off' or 'cycle_on')) end
        if powerButton.label then powerButton.label:SetText(T(s.state=='fault' and 'power_fault' or s.id and s.state~='off' and s.state~='paused' and 'power_on' or 'power_off')) end
        if primary.label then primary.label:SetText(T(s.completed and 'restart_list' or s.state=='fault' and 'repair' or (not s.id or s.state=='off') and 'enable_label' or (s.total or 0)==0 and 'create_label' or not s.rally and 'rally' or table.getn(s.route or {})==0 and 'route_label' or s.state=='paused' and 'resume_label' or 'edit_label')) end
        local lines={s.id and T('plan_progress',{s.planIndex or 1,s.arrived or 0,s.total or 0}) or T('step_configure')}
        if s.id then table.insert(lines,T(s.reason=='fault' and 'step_fault' or s.reason=='paused' and 'state_paused' or s.reason or s.step or 'step_configure')) end
        if s.state=='fault' then table.insert(lines,T(s.faultRoot and 'root_connection' or 'assistant_connection',{s.faultFactory or '?',s.entityId or '?'}))
        elseif s.id and (s.total or 0)==0 then table.insert(lines,T('empty_next')) end
        if s.id then
            table.insert(lines,T('counters',{s.factories,s.sent}) .. ' | ' .. T('guards_' .. (s.discoveryStatus or 'waiting')))
            table.insert(lines,T('production_state',{T('prod_' .. ((s.production or {}).status or 'off'))}))
            if s.pending then table.insert(lines,T('pending_note')) elseif s.queueDiff then table.insert(lines,T('queue_diff')) end
            for _,item in ipairs(s.missing or {}) do table.insert(lines,T('missing_item',{Name(item.blueprint),item.count})) end
        end
        for i,c in ipairs(S.summary) do c:SetText(lines[i] or '') end
        local signature=''
        for _,item in ipairs(s.items or {}) do signature=signature .. item.blueprint .. ':' .. item.required .. ';' end
        if signature~=iconSignature then
            for _,c in ipairs(cardIcons) do c:Destroy() end
            cardIcons={}; iconSignature=signature
            for i,item in ipairs(s.items or {}) do
                if i<=12 then
                    local x=4+math.mod(i-1,6)*56; local y=221+math.floor((i-1)/6)*26
                    local image=S.Bitmap(S.pages.overview); Size(image,23,23); Place(image,S.pages.overview,x,y)
                    image:SetTexture(S.UI.UIFile('/icons/units/' .. item.blueprint .. '_icon.dds',true)); image.Depth:Set(depth+3); image:DisableHitTest()
                    local count=Text(S.pages.overview,'x' .. item.required,x+24,y+5,10)
                    table.insert(cardIcons,image); table.insert(cardIcons,count)
                end
            end
        end
        local rows={}
        for i,plan in ipairs(S.draft) do
            local parts={}
            for _,item in ipairs(plan.items) do table.insert(parts,Name(item.blueprint) .. ' x' .. item.count) end
            table.insert(rows,(i==S.planIndex and '> ' or '  ') .. tostring(i) .. '. ' .. (table.getn(parts)>0 and table.concat(parts,' / ') or T('empty_plan')) .. '  [x' .. plan.repeats .. ']')
        end
        Rows(S.planList,rows)
        rows={}; for _,bp in ipairs(s.catalogue or {}) do table.insert(rows,Name(bp)) end
        if table.getn(rows)==0 then table.insert(rows,T('catalogue_empty')) end
        Rows(S.catalogueList,rows)
        rows={}; if Plan() then for _,item in ipairs(Plan().items) do table.insert(rows,Name(item.blueprint) .. ' x' .. item.count) end end
        Rows(S.compositionList,rows)
        S.repeatText:SetText(T('repeat_label',{Plan() and Plan().repeats or 1}))
        S.formationText:SetText(Plan() and T(Plan().formation) or T('empty_plan'))
        S.icon.psgHidden=not S.selectedBlueprint
        if S.selectedBlueprint then S.icon:SetTexture(S.UI.UIFile('/icons/units/' .. S.selectedBlueprint .. '_icon.dds',true)); S.icon:Show() else S.icon:Hide() end
        local route=S.routeOwn and Plan() and Plan().route or s.sharedRoute or s.route or {}
        S.routeTitle:SetText((S.routeOwn and '#' .. S.planIndex .. ' ' or '') .. T(S.routeOwn and 'route_own' or 'route_shared'))
        rows={}; for i,step in ipairs(route) do table.insert(rows,T('waypoint',{i,T(step.action),step.position[1],step.position[3]})) end
        Rows(S.pointList,rows)
        PagesVisible()
        TreeVisible(settings,not S.panel:IsHidden() and S.tab=='squads' and S.editorDetails==true)
    end
    ShowTab('groups'); S.notice:SetText(T('step_configure'))
    -- Follow explicitly selected registered factories, without enrolling others,
    -- changing selection, scanning the world, or appropriating control groups.
    local elapsed=0; local lastSelection=false
    S.panel:SetNeedsFrameUpdate(true)
    S.panel.OnFrame=function(self,delta)
        S.diagCooldown=math.max(0,(S.diagCooldown or 0)-(delta or 0))
        if S.openingGroup then
            S.openWait=(S.openWait or 0)+(delta or 0)
            if S.openWait>=5 then S.openingGroup=false; S.notice:SetText(T('group_unavailable')) end
        end
        elapsed=elapsed+(delta or 0); if elapsed<.3 then return end; elapsed=0
        local units=GetSelectedUnits() or {}
        local id=table.getn(units)==1 and units[1]:GetEntityId() or false
        if id~=lastSelection then lastSelection=id; if id then Send('focus') end end
    end
    for _,view in pairs(import('/lua/ui/game/worldview.lua').GetWorldViews()) do
        if view._cameraName~='MiniMap' then
            local previous=view.HandleEvent
            view.HandleEvent=function(self,event)
                if S.swallowed and event.Type=='ButtonRelease' then S.swallowed=false; return true end
                if S.armed and event.Type=='ButtonPress' then
                    if event.Modifiers and event.Modifiers.Right then S.armed=false; S.swallowed=true; S.notice:SetText(T('cancel')); return true end
                    if event.Modifiers and event.Modifiers.Left then
                        S.swallowed=true; local p=GetMouseWorldPos()
                        if p then
                            local action=S.armed; S.armed=false
                            if S.routeOwn and Plan() and (action=='move' or action=='patrol') then
                                table.insert(Plan().route,{action=action,position={p[1],p[2],p[3]}}); Changed()
                            else Send(action,{p[1],p[2],p[3]}) end
                        end
                        return true
                    end
                end
                return previous(self,event)
            end
        end
    end
    S.panel.OnDestroy=function() S.openingGroup=false; S.Tooltip.DestroyMouseoverDisplay(); S.markers:Clear(); S.counters:Clear(); S.panel=false; S.armed=false end
    LOG('[PSG_PLAYTEST_UI] ready version=' .. tostring(metadata.version))
end
