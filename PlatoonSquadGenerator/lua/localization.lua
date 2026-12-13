-- UI-only dictionaries. FAF language codes: ru/RU and us; others fall back to English.
local L={}
L.ru={
    ["m01"] = "Выделите одну свою главную фабрику без Guard.",
    ["m02"] = "Перед чтением состава поставьте фабрику на паузу.",
    ["m03"] = "Нужна непустая очередь только из постройки юнитов (до 128 записей). Снимок не обрезается.",
    ["m04"] = "Лимит настроек этой тестовой партии (256). Начните новую партию.",
    ["m05"] = "Состав прочитан. Проверьте числа в статусе: снимок может быть неполным. Задайте сбор и маршрут; «Пуск/пауза» явно подтверждает этот состав.",
    ["m06"] = "Нет выделения.",
    ["m07"] = "Выделите одну фабрику.",
    ["m08"] = "Сначала откройте главную фабрику кнопкой «Состав».",
    ["m09"] = "Выключено. Приказы и repeat не изменены. Для нового запуска прочитайте состав заново.",
    ["m10"] = "Не задана точка сбора. Нажмите «Rally фабрики», затем ЛКМ по карте. Маршрут не заменяет сбор.",
    ["m11"] = "Сбор задан, но маршрут пуст. Нажмите Move или Patrol, затем ЛКМ по карте.",
    ["m12"] = "Выделите ассистирующие фабрики.",
    ["m13"] = "В выделении повторяется фабрика. Никто не подключён.",
    ["m14"] = "В выделении есть не своя фабрика. Выберите только свои фабрики-ассистенты.",
    ["m15"] = "Фабрика уже занята другой группой. Никто не перепривязан.",
    ["m16"] = "Ассистент не помогает главной: задайте ему обычный Guard на главную, затем «Ассистенты +».",
    ["m17"] = "Выбрана только главная. Выделите другие фабрики, задайте Guard на главную и нажмите «Ассистенты +».",
    ["m18"] = "Для настройки точек поставьте автосбор на паузу.",
    ["m19"] = "Некорректная точка или точка вне карты.",
    ["m20"] = "Сбор уже начался. Сначала выведите кандидатов или выключите группу для переноса точки.",
    ["m21"] = "Лимит маршрута — 32 точки.",
    ["m22"] = "Move должен идти перед Patrol. Очистите маршрут для перестройки.",
    ["m23"] = "Сначала пауза автосбора.",
    ["m24"] = "Маршрут очищен. Уже отправленные отряды не затронуты.",
    ["m25"] = "Сначала пауза автосбора.",
    ["m26"] = "Некорректная точка вывода.",
    ["m27"] = "Выделите кандидатов этой группы.",
    ["m28"] = "Смешанное или чужое выделение: никто не выведен.",
    ["m29"] = "Юниты выведены; новый Move передан. Остальные ждут замену.",
    ["m30"] = "Статус обновлён.",
    ["opened"] = "Открыта группа %s. Для нового состава сначала «Выключить».",
    ["fault"] = "Аварийная остановка: %s. Выключите группу и настройте заново.",
    ["bound"] = "Новых ассистентов: %s. Уже подключено: %s.",
    ["point_set"] = "Точка %s: %.1f, %.1f.",
    ["formation_set"] = "Строй: %s",
    ["released"] = "Выведено: %s. Теперь задайте обычный приказ. Остальные ждут замену.",
    ["paused"] = "Автоотправка на паузе. Штатный rally фабрики продолжает работать.",
    ["started"] = "Сбор включён. Снимите штатную паузу фабрики.",
    ["action_failed"] = "Ошибка действия. Группа остановлена; подробности в game.log.",
    ["configure"] = "Состав / открыть",
    ["bind"] = "Ассистенты +",
    ["rally"] = "Rally фабрики",
    ["move"] = "Маршрут: Move +",
    ["patrol"] = "Маршрут: Patrol +",
    ["clear"] = "Очистить маршрут",
    ["toggle"] = "Пуск / пауза",
    ["formation"] = "Сменить строй",
    ["release"] = "Вывести выбранных",
    ["disable"] = "Выключить",
    ["details"] = "Список точек",
    ["release_move"] = "Вывести и Move",
    ["list_title"] = "Состав и точки (прокрутка)",
    ["list_hint"] = "Все точки перечислены в панели ниже.",
    ["sending"] = "Запрос: %s",
    ["pick"] = "Укажите %s: ЛКМ по карте. ПКМ — отмена.",
    ["cancel"] = "Выбор точки отменён.",
    ["click_error"] = "Ошибка кнопки: %s. См. game.log.",
    ["more"] = "Продолжение в статусе и game.log.",
    ["step_configure"] = "Далее: фабрика на паузе → «Состав».",
    ["step_fault"] = "Ошибка: выключите и настройте заново.",
    ["step_rally"] = "Далее: Rally фабрики → ЛКМ по карте.",
    ["step_route"] = "Далее: Move/Patrol → ЛКМ по карте.",
    ["step_start"] = "Готово к запуску: «Пуск / пауза».",
    ["step_running"] = "Сбор включён: полный комплект уйдёт сам.",
    ["none"] = "Нет группы",
    ["off"] = "ВЫКЛ",
    ["running"] = "РАБОТА",
    ["group"] = "Группа %s: %s",
    ["counters"] = "Фабрик: %s | Комплектов: %s",
    ["counts"] = "%s: %s/%s (готово %s)",
    ["waiting"] = "Радиус сбора: %.0f | Выведено: %s",
    ["no_rally"] = "Rally фабрики: НЕ ЗАДАН",
    ["no_route"] = "Маршрут пуст",
    ["point"] = "%s: %.1f, %.1f",
    ["waypoint"] = "%s. %s: %.1f, %.1f",
    ["marker_rally"] = "С",
    ["marker_move"] = "M",
    ["marker_patrol"] = "P",
    ["factory_rally_changed"] = "Штатный rally изменён вне мода. Настройте группу заново.",
}
L.en={
    ["m01"] = "Select one of your main factories without a Guard order.",
    ["m02"] = "Pause the factory before reading its composition.",
    ["m03"] = "A non-empty factory build queue is required (up to 128 entries). Unsupported snapshots are not truncated.",
    ["m04"] = "This game has reached the limit of 256 configurations. Start a new game.",
    ["m05"] = "Composition read. Check the counts: a snapshot may be incomplete. Set factory rally and route, then confirm with Start / Pause.",
    ["m06"] = "Nothing selected.",
    ["m07"] = "Select one factory.",
    ["m08"] = "First open the main factory using Composition.",
    ["m09"] = "Disabled. Existing orders and repeat are unchanged. Read composition again to restart.",
    ["m10"] = "Factory rally is not set. Click Factory rally, then left-click the map. A route is not a rally point.",
    ["m11"] = "Rally is set, but the route is empty. Add a Move or Patrol waypoint.",
    ["m12"] = "Select assisting factories.",
    ["m13"] = "A factory occurs twice in the selection. Nothing was connected.",
    ["m14"] = "The selection contains something other than your factories. Select only your assisting factories.",
    ["m15"] = "A factory belongs to another group. Nothing was reassigned.",
    ["m16"] = "An assistant is not guarding the main factory. Give it a normal Guard order first, then click Assistants +.",
    ["m17"] = "Only the main factory is selected. Select other factories, Guard the main factory, then click Assistants +.",
    ["m18"] = "Pause automatic dispatch before editing points.",
    ["m19"] = "Invalid coordinates or a point outside the map.",
    ["m20"] = "Units are already gathering. Withdraw them or disable the group before moving its rally.",
    ["m21"] = "The route is limited to 32 waypoints.",
    ["m22"] = "Move waypoints must precede Patrol. Clear the route to rebuild it.",
    ["m23"] = "Pause automatic dispatch first.",
    ["m24"] = "Route cleared. Dispatched squads are unchanged.",
    ["m25"] = "Pause automatic dispatch first.",
    ["m26"] = "Invalid withdrawal target.",
    ["m27"] = "Select gathering units from this group.",
    ["m28"] = "Mixed or foreign selection: no units were withdrawn.",
    ["m29"] = "Units withdrawn and a new Move submitted. The remaining units wait for replacements.",
    ["m30"] = "Status updated.",
    ["opened"] = "Opened group %s. Disable it before reading a new composition.",
    ["fault"] = "Emergency stop: %s. Disable the group and configure it again.",
    ["bound"] = "New assistants: %s. Already connected: %s.",
    ["point_set"] = "Point %s: %.1f, %.1f.",
    ["formation_set"] = "Formation: %s",
    ["released"] = "Withdrawn: %s. You can now give a normal order. Others wait for replacements.",
    ["paused"] = "Dispatch paused. The native factory rally continues to work.",
    ["started"] = "Assembly enabled. Unpause the factory itself.",
    ["action_failed"] = "Action failed. Group stopped; see game.log.",
    ["configure"] = "Composition / Open",
    ["bind"] = "Assistants +",
    ["rally"] = "Factory rally",
    ["move"] = "Route: Move +",
    ["patrol"] = "Route: Patrol +",
    ["clear"] = "Clear route",
    ["toggle"] = "Start / Pause",
    ["formation"] = "Change formation",
    ["release"] = "Withdraw selected",
    ["disable"] = "Disable",
    ["details"] = "Waypoint list",
    ["release_move"] = "Withdraw + Move",
    ["list_title"] = "Composition and waypoints (scroll)",
    ["list_hint"] = "All waypoints are listed below in this panel.",
    ["sending"] = "Request: %s",
    ["pick"] = "Place %s: left-click the map; right-click to cancel.",
    ["cancel"] = "Point placement cancelled.",
    ["click_error"] = "Button failed: %s. See game.log.",
    ["more"] = "See status and game.log for more.",
    ["step_configure"] = "Next: pause a factory, then Composition.",
    ["step_fault"] = "Fault: disable and configure again.",
    ["step_rally"] = "Next: Factory rally, then click the map.",
    ["step_route"] = "Next: Move/Patrol, then click the map.",
    ["step_start"] = "Ready: press Start / Pause.",
    ["step_running"] = "Assembly active: full squads depart automatically.",
    ["none"] = "No group",
    ["off"] = "OFF",
    ["running"] = "ACTIVE",
    ["group"] = "Group %s: %s",
    ["counters"] = "Factories: %s | Squads: %s",
    ["counts"] = "%s: %s/%s (ready %s)",
    ["waiting"] = "Assembly radius: %.0f | Withdrawn: %s",
    ["no_rally"] = "Factory rally: NOT SET",
    ["no_route"] = "Route empty",
    ["point"] = "%s: %.1f, %.1f",
    ["waypoint"] = "%s. %s: %.1f, %.1f",
    ["marker_rally"] = "R",
    ["marker_move"] = "M",
    ["marker_patrol"] = "P",
    ["factory_rally_changed"] = "Native factory rally changed outside the mod. Configure the group again.",
}
L.ru.factory_or_guard_changed='Фабрика или Guard изменились. Выключите группу и настройте заново.'
L.en.factory_or_guard_changed='Factory or Guard changed. Disable and configure the group again.'
L.ru.factory_lifecycle_changed='Фабрика уничтожена, передана или захвачена.'
L.en.factory_lifecycle_changed='Factory destroyed, transferred or captured.'
L.ru.GrowthFormation='Строй: GrowthFormation'; L.en.GrowthFormation='Formation: GrowthFormation'
L.ru.AttackFormation='Строй: AttackFormation'; L.en.AttackFormation='Formation: AttackFormation'
L.ru.state_paused='ПАУЗА'; L.en.state_paused='PAUSED'
L.ru.state_running='РАБОТА'; L.en.state_running='ACTIVE'
L.ru.state_off='ВЫКЛ'; L.en.state_off='OFF'
L.ru.state_fault='ОШИБКА'; L.en.state_fault='FAULT'
function L.Text(key,args,language)
    local code=string.lower(tostring(language or 'us'))
    local dictionary=code=='ru' and L.ru or L.en
    local text=dictionary[key] or L.en[key] or tostring(key)
    if LOC then text=LOC('<LOC psg_' .. key .. '>' .. text) end
    if args and table.getn(args)>0 then return string.format(text,unpack(args)) end
    return text
end
function L.Message(message,language)
    if type(message)~='table' then return tostring(message or '') end
    -- The action name is a protocol value, translate it separately.
    local args={}
    for i,v in ipairs(message.args or {}) do args[i]=v end
    if message.key=='fault' then args[1]=L.Text(args[1],nil,language) end
    if message.key=='point_set' then args[1]=L.Text(args[1],nil,language) end
    return L.Text(message.key,args,language)
end
function L.Summary(s,language)
    local function T(k,a) return L.Text(k,a,language) end
    local lines={T(s.step or 'step_configure')}
    if s.id then
        table.insert(lines,T('group',{s.id,T('state_' .. s.state)}))
        table.insert(lines,T('counters',{s.factories,s.sent}))
        table.insert(lines,T('waiting',{s.radius,s.released}))
        table.insert(lines,T(s.formation))
        for _,item in ipairs(s.items or {}) do table.insert(lines,T('counts',{item.blueprint,item.count,item.required,item.ready})) end
        if s.fault then table.insert(lines,T(s.fault)) end
    end
    return table.concat(lines,'\n')
end
function L.Points(s,language)
    local function T(k,a) return L.Text(k,a,language) end
    local lines={}
    for _,item in ipairs(s.items or {}) do table.insert(lines,T('counts',{item.blueprint,item.count,item.required,item.ready})) end
    if s.rally then table.insert(lines,T('point',{T('rally'),s.rally[1],s.rally[3]}))
    else table.insert(lines,T('no_rally')) end
    for i,step in ipairs(s.route or {}) do table.insert(lines,T('waypoint',{i,T(step.action),step.position[1],step.position[3]})) end
    if table.getn(s.route or {})==0 then table.insert(lines,T('no_route')) end
    return lines
end
function GetLocalization() return L end
return L
