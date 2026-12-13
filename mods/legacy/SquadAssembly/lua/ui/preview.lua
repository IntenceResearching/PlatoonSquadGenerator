-- Pure formatting for UI. Uses only the bounded payload from the sim.
local errors = {
    select_one = 'Выделите ровно одну свою фабрику.',
    not_own_factory = 'Нужна ваша фабрика, которой вы можете управлять.',
    queue_unavailable = 'Очередь недоступна для чтения.',
    queue_empty = 'Очередь пуста: пока нечего показывать.',
    unsupported_queue_shape = 'Очередь имеет неподдерживаемый формат.',
    unsupported_queue_entry = 'Очередь содержит неподдерживаемую команду. Состав не определён.',
    invalid_blueprint = 'Недопустимое имя типа юнита.',
    queue_too_long = 'Очередь слишком длинная для этого предварительного просмотра.',
    too_many_types = 'Слишком много типов для этого предварительного просмотра.',
}


local function NameFor(id)
    local bp = type(__blueprints) == 'table' and __blueprints[id] or nil
    if type(bp) == 'table' and type(bp.Description) == 'string' and type(LOC) == 'function' then
        local ok, description = pcall(LOC, bp.Description)
        if ok and type(description) == 'string' and description ~= '' then return description .. ' (' .. id .. ')' end
    end
    return tostring(id)
end

function Format(payload)
    if type(payload) ~= 'table' then return nil end
    if payload.status ~= 'candidate' then
        return (errors[payload.status] or 'Не удалось прочитать очередь.')
            .. '\n\nЭто только просмотр. Автоотправки пока нет.'
    end
    local lines = { 'Предварительный состав по снимку очереди:' }
    for _, item in ipairs(payload.items or {}) do
        table.insert(lines, tostring(item.count) .. ' x ' .. NameFor(item.blueprint))
    end
    if payload.paused ~= 'yes' then
        table.insert(lines, '\nВнимание: пауза фабрики не подтверждена.')
    end
    if payload.guarding ~= 'no' then
        table.insert(lines, '\nВнимание: фабрика может быть ассистентом.')
    end
    table.insert(lines, '\nСнимок может быть неполным или измениться. Это не запуск отряда: автоотправки пока нет.')
    return table.concat(lines, '\n')
end
