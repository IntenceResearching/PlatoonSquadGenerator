-- Experimental gameplay implementation. Single-human sandbox only.
-- No world scans, ArmyPool, AI changes, control groups or factory orders.
local Runtime = {}
local Methods = {}
Methods.__index = Methods
local function size(t) return table.getn(t) end
local function own(u, army) return u and not u.Dead and u:GetArmy() == army end
local function factory(u) return EntityCategoryContains(categories.FACTORY, u) end
local function mobile(u) return EntityCategoryContains(categories.MOBILE, u) and not factory(u) end
local function position(u)
    local p = u:GetPosition()
    return {p[1], p[2], p[3]}
end
local function distance(a, b) return (a[1]-b[1])^2 + (a[3]-b[3])^2 end
local function queue(u)
    local q = u:GetCommandQueue()
    if type(q) ~= 'table' then error('queue_unavailable') end
    return q
end
local function candidate(q)
    if type(q) ~= 'table' or size(q) == 0 or size(q) > 128 then return nil end
    local entries = 0
    for k in pairs(q) do
        if type(k) ~= 'number' or k < 1 or k > size(q) or math.floor(k) ~= k then return nil end
        entries = entries + 1
    end
    if entries ~= size(q) then return nil end
    local result, byType = {}, {}
    for _, c in ipairs(q) do
        if type(c) ~= 'table' or c.commandType ~= 7 or type(c.blueprintId) ~= 'string'
            or string.len(c.blueprintId) == 0 or string.len(c.blueprintId) > 64 then return nil end
        local entry = byType[c.blueprintId]
        if not entry then
            entry = {blueprint=c.blueprintId, count=0}
            byType[c.blueprintId] = entry
            table.insert(result, entry)
        end
        entry.count = entry.count + 1
    end
    if size(result)>12 then return nil end
    return result
end
local function checkedPoint(point)
    if type(point)~='table' or type(point[1])~='number' or type(point[3])~='number'
        or point[1]~=point[1] or point[3]~=point[3] then return nil end
    local bounds=ScenarioInfo and ScenarioInfo.size or {8192,8192}
    if point[1]<0 or point[3]<0 or point[1]>bounds[1] or point[3]>bounds[2] then return nil end
    return {point[1],math.max(GetTerrainHeight(point[1],point[3]),GetSurfaceHeight(point[1],point[3])),point[3]}
end
function Runtime.New()
    return setmetatable({groups={}, bindings={}, current={}, nextId=0,
        seen=setmetatable({}, {__mode='k'})}, Methods)
end
function Methods:Trace(g,event,u)
    g.trace=(g.trace or 0)+1
    if g.trace>2000 then return end
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' event=' .. event
        .. ' unit=' .. tostring(u and u:GetEntityId() or 'none'))
end
function Methods:Fail(g, reason)
    g.fault = reason
    g.paused = true
    WARN('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' fault=' .. tostring(reason))
end
function Methods:GuardValid(rec)
    local g, f = rec.group, rec.object
    if not g.enabled or not own(g.root, g.army) or not own(f, g.army) then return false end
    if g.root:GetGuardedUnit() ~= nil then return false end
    return rawequal(f, g.root) or rawequal(f:GetGuardedUnit(), g.root)
end
function Methods:Install(g, f)
    local prior = self.bindings[f]
    if prior and prior.group.enabled then return false, 'Фабрика уже привязана.' end
    local rec = {group=g, object=f}
    if not self:GuardValid(rec) then return false, 'Нужен прямой Guard главной фабрики.' end
    self.bindings[f] = rec
    table.insert(g.factories, rec)
    local function safe(fn)
        return function(a, b)
            if not g.enabled or g.fault or self.bindings[f] ~= rec then return end
            local ok, err = pcall(fn, a, b)
            if not ok then self:Fail(g, tostring(err)) end
        end
    end
    f:AddOnStartBuildCallback(safe(function(source, u)
        if not rawequal(source, f) or not self:GuardValid(rec) then error('factory_changed') end
        if not own(u, g.army) then error('build_owner_unknown') end
        rec.pending = u
        self:Trace(g,'start',u)
    end))
    f:AddOnUnitBuiltCallback(safe(function(source, u)
        if not rawequal(source, f) or not self:GuardValid(rec) then error('factory_changed') end
        -- An in-progress build at enrollment was never observed: do not claim it.
        if not rec.pending then g.skipped = g.skipped + 1; return end
        if not rawequal(rec.pending, u) then error('build_pair_mismatch') end
        rec.pending = nil
        if self.seen[u] then error('duplicate_built_object') end
        self.seen[u] = true
        if not own(u, g.army) or u:GetFractionComplete() ~= 1 or not mobile(u) then return end
        local bp = u:GetBlueprint().BlueprintId
        if not g.required[bp] then return end
        if size(g.units) >= 512 then error('buffer_budget_512') end
        table.insert(g.units, {object=u, blueprint=bp, producer=f,
            phase='exit', tick=GetGameTick()})
        self:Trace(g,'collected_waiting_exit',u)
    end), categories.ALLUNITS)
    local invalidate = safe(function(source)
        if not rawequal(source, f) then error('factory_identity_unknown') end
        error('factory_lifecycle_changed')
    end)
    f:AddUnitCallback(invalidate, 'OnKilled')
    f:AddUnitCallback(invalidate, 'OnGiven')
    f:AddUnitCallback(invalidate, 'OnCaptured')
    return true
end
function Methods:Configure(army, f)
    if not own(f, army) or not factory(f) or f:GetGuardedUnit() then
        return 'Выделите одну свою главную фабрику без Guard.'
    end
    local prior = self.bindings[f]
    if prior and prior.group.enabled then
        self.current[army] = prior.group
        return 'Открыта группа ' .. tostring(prior.group.id) .. '. Для нового состава сначала «Выключить».'
    end
    if not f:IsPaused() then return 'Перед чтением состава поставьте фабрику на паузу.' end
    local template = candidate(queue(f))
    if not template then return 'Нужна непустая очередь только из постройки юнитов (до 128 записей). Снимок не обрезается.' end
    if self.nextId >= 256 then return 'Лимит настроек этой тестовой партии (256). Начните новую партию.' end
    self.nextId = self.nextId + 1
    local g = {id=self.nextId, army=army, root=f, enabled=true, paused=true,
        required={}, template=template, units={}, factories={}, route={},
        sent=0, released=0, skipped=0, formation='GrowthFormation'}
    for _, e in ipairs(template) do g.required[e.blueprint] = e.count end
    table.insert(self.groups, g)
    self.current[army] = g
    local ok, why = self:Install(g, f)
    if not ok then g.enabled=false; return why end
    return 'Состав прочитан. Проверьте числа в статусе: снимок может быть неполным. Задайте сбор и маршрут; «Пуск/пауза» явно подтверждает этот состав.'
end
local function idle(u) return size(queue(u)) == 0 end
-- A rally move is the only command this layer owns before dispatch. A different
-- observed queue releases the candidate instead of clearing player orders.
local function rallyQueue(u, p)
    local q = queue(u)
    if size(q) == 0 then return true end
    if size(q) ~= 1 then return false end
    local c = q[1]
    return type(c.x) == 'number' and type(c.z) == 'number'
        and math.abs(c.x-p[1]) < 0.5 and math.abs(c.z-p[3]) < 0.5
        and (c.commandType == 2 or c.commandType == 4)
end
function Methods:TickGroup(g)
    if not g.enabled or g.fault then return end
    for _, rec in ipairs(g.factories) do
        if not self:GuardValid(rec) then self:Fail(g, 'factory_or_guard_changed'); return end
    end
    local kept = {}
    for _, e in ipairs(g.units) do
        local u = e.object
        local keep = own(u, g.army) and u:GetFractionComplete() == 1
        if keep and e.phase == 'exit' and g.rally and not g.paused then
            -- Do not replace stock roll-off or factory rally orders. Wait for
            -- idle and a physical gap, including for aircraft. Never clear.
            if GetGameTick()-e.tick >= 20 and not u:IsUnitState('Attached')
                and distance(position(u), position(e.producer)) >= 36 and idle(u) then
                e.phase = 'rally'
                e.rally = {g.rally[1],g.rally[2],g.rally[3]}
                e.tick = GetGameTick()
                IssueMove({u}, e.rally)
                self:Trace(g,'rally_move',u)
            end
        elseif keep and e.phase == 'rally' then
            if not rallyQueue(u, e.rally) then
                keep=false; g.released=g.released+1
                self:Trace(g,'external_queue_released',u)
            elseif GetGameTick()-e.tick > 1800 and distance(position(u),e.rally) > 144 then
                -- Stuck/externally stopped units are not repeatedly ordered.
                keep=false; g.released=g.released+1
                self:Trace(g,'rally_timeout_released',u)
            end
        end
        if keep then table.insert(kept,e) end
    end
    g.units = kept
    if g.paused or not g.rally or size(g.route) == 0 then return end
    local counts, chosen, selected = {}, {}, {}
    for _, e in ipairs(g.units) do
        if e.phase == 'rally' and distance(position(e.object),g.rally) <= 144
            and idle(e.object) and (counts[e.blueprint] or 0) < g.required[e.blueprint] then
            counts[e.blueprint] = (counts[e.blueprint] or 0)+1
            table.insert(chosen,e.object); selected[e.object]=true
        end
    end
    for bp, n in pairs(g.required) do if (counts[bp] or 0) < n then return end end
    -- Retire BEFORE native orders. On a partial error, never retry this batch.
    kept={}
    for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
    g.units=kept
    for _, step in ipairs(g.route) do
        if step.action == 'patrol' then IssueFormPatrol(chosen,step.position,g.formation,0)
        else IssueFormMove(chosen,step.position,g.formation,0) end
    end
    g.sent = g.sent+1
    LOG('[PSG_PLAYTEST] group=' .. tostring(g.id) .. ' submitted_batch=' .. tostring(g.sent)
        .. ' units=' .. tostring(size(chosen)))
end
function Methods:Tick()
    for _, g in ipairs(self.groups) do
        local ok, err = pcall(function() self:TickGroup(g) end)
        if not ok then self:Fail(g, tostring(err)) end
    end
end
function Methods:Action(army, action, units, point)
    if type(units) ~= 'table' then return 'Нет выделения.' end
    if action == 'configure' then
        if size(units) ~= 1 then return 'Выделите одну фабрику.' end
        return self:Configure(army,units[1])
    end
    local g = self.current[army]
    if not g or not g.enabled then return 'Сначала откройте главную фабрику кнопкой «Состав».' end
    if action == 'disable' then
        g.enabled=false; g.units={}
        for _, rec in ipairs(g.factories) do rec.pending=nil end
        return 'Выключено. Приказы и repeat не изменены. Для нового запуска прочитайте состав заново.'
    end
    if g.fault then return 'Аварийная остановка: ' .. tostring(g.fault) .. '. Выключите и настройте заново.' end
    if action == 'toggle' then
        if not g.rally then return 'Не задана точка сбора. Нажмите «Точка сбора», затем ЛКМ по карте. Маршрут не заменяет сбор.' end
        if size(g.route)==0 then return 'Сбор задан, но маршрут пуст. Нажмите Move или Patrol, затем ЛКМ по карте.' end
        g.paused=not g.paused
        return g.paused and 'Автосбор и новые отправки на паузе. Уже выданные приказы продолжаются.'
            or 'Состав подтверждён. Сбор и отправка включены; снимите штатную паузу фабрики.'
    elseif action == 'bind' then
        if size(units)==0 then return 'Выделите ассистирующие фабрики.' end
        -- Preflight all selections; including the root is harmless, while
        -- already-connected assistants are idempotent. Never issue Guard.
        local additions, already, seenFactories={},0,{}
        for _, f in ipairs(units) do
            if seenFactories[f] then return 'В выделении повторяется фабрика. Никто не подключён.' end
            seenFactories[f]=true
            if not own(f,army) or not factory(f) then
                return 'В выделении есть не своя фабрика. Выберите только свои фабрики-ассистенты.'
            end
            if not rawequal(f,g.root) then
                local bound=self.bindings[f]
                if bound and bound.group.enabled and bound.group~=g then
                    return 'Фабрика уже занята другой группой. Никто не перепривязан.'
                end
                if not rawequal(f:GetGuardedUnit(),g.root) then
                    return 'Ассистент не помогает главной: задайте ему обычный Guard на главную, затем «Ассистенты +».'
                end
                if bound and bound.group.enabled then already=already+1
                else table.insert(additions,f) end
            end
        end
        if size(additions)==0 and already==0 then
            return 'Выбрана только главная. Выделите другие фабрики, задайте Guard на главную и нажмите «Ассистенты +».'
        end
        for _, f in ipairs(additions) do
            local ok, why = self:Install(g,f)
            if not ok then error(why) end
        end
        return 'Подключено новых ассистентов: ' .. tostring(size(additions)) .. '. Уже подключено: ' .. tostring(already) .. '.'
    elseif action == 'rally' or action == 'move' or action == 'patrol' then
        if not g.paused then return 'Для настройки точек поставьте автосбор на паузу.' end
        local p=checkedPoint(point)
        if not p then return 'Некорректная точка или точка вне карты.' end
        if action=='rally' then
            -- First rally can be supplied after production started: exit-phase
            -- candidates have received no orders from us. Do not relocate units
            -- already walking to or waiting at an established rally.
            for _,e in ipairs(g.units) do
                if e.phase~='exit' then return 'Сбор уже начался. Сначала выведите кандидатов или выключите группу для переноса точки.' end
            end
            g.rally=p
        else
            if size(g.route)>=32 then return 'Лимит маршрута — 32 точки.' end
            if action=='move' then
                for _,step in ipairs(g.route) do if step.action=='patrol' then return 'Move должен идти перед Patrol. Очистите маршрут для перестройки.' end end
            end
            table.insert(g.route,{action=action,position=p})
        end
        return 'Записана точка ' .. action .. ': ' .. string.format('%.1f, %.1f',p[1],p[3])
    elseif action == 'clear' then
        if not g.paused then return 'Сначала пауза автосбора.' end
        g.route={}; return 'Маршрут очищен. Уже отправленные отряды не затронуты.'
    elseif action == 'formation' then
        if not g.paused then return 'Сначала пауза автосбора.' end
        g.formation = g.formation=='GrowthFormation' and 'AttackFormation' or 'GrowthFormation'
        return 'Строй: ' .. g.formation
    elseif action == 'release' or action == 'release_move' then
        local p=nil
        if action=='release_move' then
            p=checkedPoint(point)
            if not p then return 'Некорректная точка вывода.' end
        end
        if size(units)==0 then return 'Выделите кандидатов этой группы.' end
        local selected, tracked={},{}
        for _, e in ipairs(g.units) do tracked[e.object]=true end
        for _, u in ipairs(units) do
            if not own(u,army) or not tracked[u] or selected[u] then return 'Смешанное или чужое выделение: никто не выведен.' end
            selected[u]=true
        end
        local kept={}
        for _, e in ipairs(g.units) do if not selected[e.object] then table.insert(kept,e) end end
        g.units=kept; g.released=g.released+size(units)
        if action=='release_move' then
            -- The user explicitly requested replacing these selected units'
            -- orders. Retire before either call; never retry partial success.
            IssueClearCommands(units)
            IssueMove(units,p)
            return 'Юниты выведены; новый Move передан. Остальные ждут замену.'
        end
        -- Do not clear the rally move. The player can now give any stock order;
        -- these objects will never be reclaimed by this runtime.
        return 'Выведено: ' .. tostring(size(units)) .. '. Теперь отдайте им обычный приказ; остальные ждут замену.'
    end
    return 'Статус обновлён.'
end
function Methods:NextStep(army)
    local g=self.current[army]
    if not g or not g.enabled then return 'Далее: фабрика на паузе → «Состав».' end
    if g.fault then return 'Ошибка: выключите группу и настройте заново.' end
    if not g.rally then return 'Далее: «Точка сбора» → ЛКМ по карте.' end
    if size(g.route)==0 then return 'Далее: Move/Patrol → ЛКМ по карте.' end
    if g.paused then return 'Готово к запуску: «Пуск / пауза».' end
    return 'Сбор включён: полный комплект уйдёт сам.'
end
function Methods:Status(army)
    local g=self.current[army]
    if not g then return self:NextStep(army) end
    local lines={self:NextStep(army), 'Группа ' .. tostring(g.id) .. ': ' .. (not g.enabled and 'ВЫКЛ' or g.fault and 'ОШИБКА' or g.paused and 'ПАУЗА' or 'РАБОТА'),
        'Сбор: ' .. (g.rally and 'задан' or 'НЕТ') .. ' | Маршрут: ' .. tostring(size(g.route)) .. ' точек',
        'Фабрик: ' .. tostring(size(g.factories)),
        'Подано комплектов: ' .. tostring(g.sent) .. ' | Выведено: ' .. tostring(g.released),
        'Пропущено без start: ' .. tostring(g.skipped), g.formation}
    for _, t in ipairs(g.template) do
        local n,ready=0,0
        for _, e in ipairs(g.units) do
            if e.blueprint==t.blueprint then
                n=n+1
                if e.phase=='rally' and g.rally and distance(position(e.object),g.rally)<=144 then ready=ready+1 end
            end
        end
        table.insert(lines,t.blueprint .. ': ' .. tostring(n) .. '/' .. tostring(t.count) .. ' (у сбора ' .. tostring(ready) .. ')')
    end
    if g.rally then table.insert(lines,'Сбор: ' .. string.format('%.1f, %.1f',g.rally[1],g.rally[3])) end
    for i,step in ipairs(g.route) do
        table.insert(lines,tostring(i) .. '. ' .. step.action .. ': ' .. string.format('%.1f, %.1f',step.position[1],step.position[3]))
    end
    if g.fault then table.insert(lines,tostring(g.fault)) end
    return table.concat(lines,'\n')
end
function GetRuntime() return Runtime end
return Runtime
