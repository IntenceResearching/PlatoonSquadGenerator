local status=false
local lastMessage=''
local lastStatus=''
local notice=false
local armed=false
local panel=false
local swallowed=false
local function Send(action,point)
    armed=false
    SimCallback({Func='SquadAssemblyPlaytest',Args={action=action,point=point}},true)
end
function Update(payload)
    if not status or not payload or payload.army~=GetFocusArmy() then return end
    lastStatus=payload.text or ''
    local i=0
    for line in string.gfind(lastStatus .. '\n','(.-)\n') do
        i=i+1
        if status[i] then status[i]:SetText(line) end
    end
    for n=i+1,table.getn(status) do status[n]:SetText('') end
    if payload.message then
        lastMessage=payload.message
        notice:SetText(payload.message)
        LOG('[PSG_PLAYTEST_UI] ' .. payload.message)
    end
end
function Create()
    if panel then return end
    local UI=import('/lua/ui/uiutil.lua')
    local Layout=import('/lua/maui/layouthelpers.lua')
    local Group=import('/lua/maui/group.lua').Group
    local frame=GetFrame(0)
    panel=Group(frame)
    Layout.AtLeftTopIn(panel,frame,14,180)
    panel.Width:Set(350); panel.Height:Set(530)
    panel:DisableHitTest()
    local toggle=UI.CreateButtonWithDropshadow(frame,'/BUTTON/medium/','Auto squads')
    Layout.AtLeftTopIn(toggle,frame,14,140)
    local visible=true
    toggle.OnClick=function()
        visible=not visible; armed=false
        if visible then panel:Show() else panel:Hide() end
    end
    local title=UI.CreateText(panel,'AUTO SQUADS — PLAYTEST 01',14,UI.bodyFont)
    Layout.AtLeftTopIn(title,panel,0,0)
    local choices={
        {'Состав / открыть','configure'}, {'Ассистенты +','bind'},
        {'Точка сбора','rally'}, {'Маршрут: Move +','move'},
        {'Маршрут: Patrol +','patrol'}, {'Очистить маршрут','clear'},
        {'Пуск / пауза','toggle'}, {'Сменить строй','formation'},
        {'Вывести выбранных','release'}, {'Выключить','disable'},
        {'Подробный статус','details'}, {'Вывести и Move','release_move'},
    }
    for i,entry in ipairs(choices) do
        local action=entry[2]
        local button=UI.CreateButtonWithDropshadow(panel,'/BUTTON/medium/',entry[1])
        Layout.AtLeftTopIn(button,panel,math.mod(i-1,2)*175,26+math.floor((i-1)/2)*32)
        button.OnClick=function()
            if action=='details' then
                armed=false
                UI.ShowInfoDialog(frame,lastStatus .. '\n\n' .. lastMessage,'<LOC _Ok>')
            elseif action=='rally' or action=='move' or action=='patrol' or action=='release_move' then
                armed=action
                notice:SetText('ЛКМ: ' .. action .. '. ПКМ: отмена. Подробности — в инструкции.')
            else Send(action) end
        end
    end
    status={}
    for i=1,18 do
        status[i]=UI.CreateText(panel,'',11,UI.bodyFont)
        Layout.AtLeftTopIn(status[i],panel,0,228+(i-1)*14)
        status[i]:DisableHitTest()
    end
    status[1]:SetText('Выделите фабрику на паузе → «Состав».')
    notice=UI.CreateText(panel,'Только отдельная одиночная тестовая партия.',12,UI.bodyFont)
    Layout.AtLeftTopIn(notice,panel,0,490)
    notice.Width:Set(340)
    notice:SetNewClipToWidth(true)
    notice:DisableHitTest()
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
                        armed=false; swallowed=true; notice:SetText('Выбор точки отменён.'); return true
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
end
