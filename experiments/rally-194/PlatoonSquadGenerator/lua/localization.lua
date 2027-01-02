-- UI-only RU/EN dictionaries, selected by FAF __language. English fallback.
local L={}
L.ru={
    ["AttackFormation"]="Широкий строй",
    ["GrowthFormation"]="Колонный строй",
    ["action_failed"]="Ошибка действия. Группа остановлена; подробности в game.log.",
    ["add_plan"]="+ Состав",
    ["advanced"]="Ещё",
    ["apply_now"]="Применить составы сейчас",
    ["apply_warning"]="Сменить текущий состав? Лишние типы выйдут из учёта без изменения приказов. Нажмите ещё раз для подтверждения.",
    ["auto_panel"]="Автоотряды",
    ["bind"]="Ассистенты +",
    ["bound"]="Новых ассистентов: %s. Уже подключено: %s.",
    ["cancel"]="Выбор точки отменён.",
    ["catalogue_hint"]="Типы подключённых фабрик",
    ["clear"]="Очистить маршрут",
    ["click_error"]="Ошибка кнопки: %s. См. game.log.",
    ["column"]="Колонный",
    ["composition_hint"]="Произвольный состав · без ролей и тегов",
    ["configure"]="Включить автоотряды",
    ["counters"]="Фабрик: %s | Комплектов: %s",
    ["counts"]="%s: %s/%s (готово %s)",
    ["delete_plan"]="Удалить состав",
    ["details"]="Список точек",
    ["dirty"]="Есть несохранённые изменения",
    ["disable"]="Выключить",
    ["dispatch_ready"]="Готов к отправке",
    ["dispatch_wait_member"]="Ожидание: другой участник сквада у rally",
    ["select_rally_blocker"]="Выделить участника у rally",
    ["rally_blocker_selected"]="Участник выделен. При необходимости задайте ему обычный приказ.",
    ["rally_blocker_unavailable"]="Последняя проверка устарела или участник больше недоступен.",
    ["dispatch_wait_departure"]="Ожидание: отправленная группа ещё у rally",
    ["dispatch_wait_friendly"]="Ожидание: свой юнит или здание у rally",
    ["dispatch_wait_assembly"]="Ожидание: соседний сквад движется к rally",
    ["dispatch_wait_budget"]="Ожидание проверки rally",
    ["dispatch_wait_unknown"]="Ожидание: не удалось проверить rally",
    ["dispatch_wait_crowded"]="Ожидание: слишком много объектов у rally",
    ["dispatch_wait_bounds"]="Ожидание: построение у границы карты",
    ["dispatch_wait_size"]="Ожидание: размер сквада или строения не определён",
    ["dispatch_wait_target_occupied"]="Точка сбора занята: свободная соседняя точка недоступна",
    ["outside_square"]="Постройки, вода или край карты заняли часть квадрата: %d юн. встанут рядом с ним. Сбор и заказы идут",
    ["carrier_wait"]="В носителе осталось самолётов отряда: %d. Выгрузите их вручную",
    ["down"]="Ниже",
    ["empty_plan"]="Пустой состав — добавьте юнитов",
    ["factory_lifecycle_changed"]="Фабрика уничтожена, передана или захвачена.",
    ["factory_or_guard_changed"]="Фабрика или Guard изменились. Выключите группу и настройте заново.",
    ["factory_rally_changed"]="Штатный rally изменён вне мода. Настройте группу заново.",
    ["fault"]="Аварийная остановка: %s. Выключите группу и настройте заново.",
    ["formation"]="Сменить строй",
    ["formation_set"]="Строй: %s",
    ["group"]="Группа %s: %s",
    ["invalid_plan"]="Некорректный состав. Выберите доступные типы и количества; лимит — 512 юнитов, 32 типа, 16 составов.",
    ["list_hint"]="Все точки перечислены в панели ниже.",
    ["list_title"]="Состав и точки (прокрутка)",
    ["m01"]="Выделите одну свою главную фабрику без Guard. Пауза не нужна.",
    ["m03"]="Очередь не прочитана: задайте произвольный состав вручную.",
    ["m04"]="Одновременно можно включить не более 256 групп. Выключите ненужную группу.",
    ["m05"]="Включено. Проверьте состав из очереди; производство не остановлено. Добавьте маршрут.",
    ["m06"]="Нет выделения.",
    ["m07"]="Выделите свой завод или несколько заводов одного типа.",
    ["mixed_factories"]="Выделены заводы разных типов (%s). Выделите заводы одного типа: наземные, воздушные или морские.",
    ["several_groups"]="Выделены главные заводы двух групп. Выделите заводы одной группы.",
    ["configured_many"]="Включена группа %s: главный завод и ещё %s помощников получают Assist. Проверьте состав; добавьте маршрут.",
    ["m08"]="Сначала включите автоотряды на главной фабрике.",
    ["m09"]="Группа удалена из учёта. Производство и приказы не изменены.",
    ["m10"]="Не задана точка сбора. Нажмите «Rally фабрики», затем ЛКМ по карте. Маршрут не заменяет сбор.",
    ["m11"]="Сбор задан, но маршрут пуст. Нажмите Move или Patrol, затем ЛКМ по карте.",
    ["m12"]="Выделите ассистирующие фабрики.",
    ["m13"]="В выделении повторяется фабрика. Никто не подключён.",
    ["m14"]="В выделении есть не своя фабрика. Выберите только свои фабрики-ассистенты.",
    ["m15"]="Фабрика уже занята другой группой. Никто не перепривязан.",
    ["m16"]="Ассистент не помогает главной: задайте ему обычный Guard на главную, затем «Ассистенты +».",
    ["m17"]="Выбрана только главная. Выделите другие фабрики, задайте Guard на главную и нажмите «Ассистенты +».",
    ["m19"]="Некорректная точка или точка вне карты.",
    ["m21"]="Лимит маршрута — 32 точки.",
    ["m22"]="Move должен идти перед Patrol. Очистите маршрут для перестройки.",
    ["m24"]="Маршрут очищен. Уже отправленные отряды не затронуты.",
    ["m26"]="Некорректная точка вывода.",
    ["m27"]="Выделите кандидатов этой группы.",
    ["m28"]="Смешанное или чужое выделение: никто не выведен.",
    ["m29"]="Юниты выведены; новый Move передан. Остальные ждут замену.",
    ["m30"]="Статус обновлён.",
    ["marker_move"]="M",
    ["marker_patrol"]="P",
    ["marker_rally"]="С",
    ["minus"]="−",
    ["missing_item"]="Нужно: %s ×%s",
    ["more"]="Продолжение в статусе и game.log.",
    ["move"]="Маршрут: Move +",
    ["next"]=">",
    ["no_group"]="Сначала включите автоотряды на фабрике.",
    ["no_rally"]="Rally фабрики: НЕ ЗАДАН",
    ["no_route"]="Маршрут пуст",
    ["route_marker_needed"]="Маршрут пуст: фабрике нужен Patrol (или Move). Это маршрут отряда.",
    ["none"]="Нет группы",
    ["off"]="ВЫКЛ",
    ["opened"]="Открыта группа %s. Составы можно менять без выключения.",
    ["overview"]="Сбор",
    ["patrol"]="Маршрут: Patrol +",
    ["paused"]="Автоотправка выключена. Производство и штатный rally продолжаются.",
    ["pending_note"]="Есть изменения для следующего отряда",
    ["pick"]="Укажите %s: ЛКМ по карте. ПКМ — отмена.",
    ["pick_unit"]="Выберите тип, затем + / −",
    ["plan_label"]="Состав %s · повтор %s",
    ["plan_progress"]="Состав %s · %s/%s",
    ["plans_pending"]="Изменения сохранены для следующего отряда; текущий состав не изменён.",
    ["plans_saved"]="Составы сохранены. Повтор последовательности автоматический.",
    ["plus"]="+",
    ["point"]="%s: %.1f, %.1f",
    ["point_set"]="Точка %s: %.1f, %.1f.",
    ["power"]="Автоотряды: вкл / выкл",
    ["power_off"]="Автоотряды: ВЫКЛ",
    ["power_on"]="Автоотряды: ВКЛ",
    ["previous"]="<",
    ["queue_diff"]="Очередь отличается · состав не меняется сам",
    ["queue_read"]="Из очереди",
    ["rally"]="Rally фабрики",
    ["release"]="Вывести выбранных",
    ["release_move"]="Вывести и Move",
    ["released"]="Выведено: %s. Теперь задайте обычный приказ. Остальные ждут замену.",
    ["repeat_label"]="Повторов: %s",
    ["route_clear_own"]="Очистить свой маршрут",
    ["route_delete"]="Удалить точку",
    ["route_hint"]="ЛКМ — точка · ПКМ — отмена",
    ["route_from_factory"]="Маршрут фабрики (штатный Patrol)",
    ["route_readonly_hint"]="Только просмотр. Мод ведёт отряд по этому маршруту сам; правьте Patrol на самой фабрике.",
    ["route_own"]="Маршрут этого состава",
    ["route_scope"]="Маршрут: общий / свой",
    ["route_shared"]="Общий маршрут",
    ["route_tab"]="Маршрут",
    ["running"]="РАБОТА",
    ["save_plans"]="Применить",
    ["sending"]="Запрос: %s",
    ["sequence_hint"]="Порядок карточек → повтор по кругу",
    ["squads"]="Составы",
    ["started"]="Автоотправка включена. Производство остаётся под вашим управлением.",
    ["state_fault"]="ОШИБКА",
    ["state_off"]="ВЫКЛ",
    ["state_paused"]="ПАУЗА",
    ["state_running"]="РАБОТА",
    ["step_configure"]="Выберите фабрику → включите автоотряды.",
    ["step_fault"]="Ошибка: выключите и настройте заново.",
    ["step_rally"]="Далее: Rally фабрики → ЛКМ по карте.",
    ["step_route"]="Далее: Move/Patrol → ЛКМ по карте.",
    ["step_running"]="Сбор включён: полный комплект уйдёт сам.",
    ["step_start"]="Автоотправка выключена. Включите переключателем.",
    ["step_template"]="Добавьте произвольный состав во вкладке «Составы».",
    ["toggle"]="Пуск / пауза",
    ["up"]="Выше",
    ["waiting"]="Радиус сбора: %.0f | Выведено: %s",
    ["waiting_units"]="Ожидаются юниты",
    ["waypoint"]="%s. %s: %.1f, %.1f",
    ["wide"]="Широкий",
    ["withdraw_hint"]="Вывод исключает выбранных из сбора",
}
L.en={
    ["AttackFormation"]="Wide formation",
    ["GrowthFormation"]="Column formation",
    ["action_failed"]="Action failed. Group stopped; see game.log.",
    ["add_plan"]="+ Squad",
    ["advanced"]="More",
    ["apply_now"]="Apply compositions now",
    ["apply_warning"]="Replace the current composition? Removed types leave the buffer without new orders. Click again to confirm.",
    ["auto_panel"]="Auto squads",
    ["bind"]="Assistants +",
    ["bound"]="New assistants: %s. Already connected: %s.",
    ["cancel"]="Point placement cancelled.",
    ["catalogue_hint"]="Types from connected factories",
    ["clear"]="Clear route",
    ["click_error"]="Button failed: %s. See game.log.",
    ["column"]="Column",
    ["composition_hint"]="Arbitrary composition · no roles or tags",
    ["configure"]="Enable auto squads",
    ["counters"]="Factories: %s | Squads: %s",
    ["counts"]="%s: %s/%s (ready %s)",
    ["delete_plan"]="Delete squad",
    ["details"]="Waypoint list",
    ["dirty"]="Unsaved changes",
    ["disable"]="Disable",
    ["dispatch_ready"]="Ready to dispatch",
    ["dispatch_wait_member"]="Waiting: another squad member is at the rally",
    ["select_rally_blocker"]="Select member at rally",
    ["rally_blocker_selected"]="Member selected. Give a normal order if needed.",
    ["rally_blocker_unavailable"]="The last check is stale or the member is no longer available.",
    ["dispatch_wait_departure"]="Waiting: a dispatched group is still at the rally",
    ["dispatch_wait_friendly"]="Waiting: a friendly unit or structure is at the rally",
    ["dispatch_wait_assembly"]="Waiting: a neighbouring squad is approaching the rally",
    ["dispatch_wait_budget"]="Waiting for rally safety check",
    ["dispatch_wait_unknown"]="Waiting: rally safety could not be checked",
    ["dispatch_wait_crowded"]="Waiting: too many objects near the rally",
    ["dispatch_wait_bounds"]="Waiting: formation is near the map boundary",
    ["dispatch_wait_size"]="Waiting: squad or structure size is unknown",
    ["dispatch_wait_target_occupied"]="Assembly point occupied: no safe nearby point available",
    ["outside_square"]="Structures, water or the map edge took part of the square: %d units stand next to it. Assembly and orders go on",
    ["carrier_wait"]="Squad aircraft still inside the carrier: %d. Unload them manually",
    ["down"]="Later",
    ["empty_plan"]="Empty composition — add units",
    ["factory_lifecycle_changed"]="Factory destroyed, transferred or captured.",
    ["factory_or_guard_changed"]="Factory or Guard changed. Disable and configure the group again.",
    ["factory_rally_changed"]="Native factory rally changed outside the mod. Configure the group again.",
    ["fault"]="Emergency stop: %s. Disable the group and configure it again.",
    ["formation"]="Change formation",
    ["formation_set"]="Formation: %s",
    ["group"]="Group %s: %s",
    ["invalid_plan"]="Invalid composition. Choose buildable types and counts; limits: 512 units, 32 types, 16 compositions.",
    ["list_hint"]="All waypoints are listed below in this panel.",
    ["list_title"]="Composition and waypoints (scroll)",
    ["m01"]="Select one of your main factories without Guard. No pause needed.",
    ["m03"]="Queue unavailable: enter an arbitrary composition manually.",
    ["m04"]="At most 256 groups can be active at once. Disable an unused group.",
    ["m05"]="Enabled. Check the queue composition; production is unchanged. Add a route.",
    ["m06"]="Nothing selected.",
    ["m07"]="Select your factory, or several factories of one kind.",
    ["mixed_factories"]="Factories of different kinds selected (%s). Select factories of one kind: land, air or naval.",
    ["several_groups"]="Main factories of two groups selected. Select factories of one group.",
    ["configured_many"]="Group %s enabled: the main factory and %s more are told to assist it. Check the composition; add a route.",
    ["m08"]="Enable auto squads on the main factory first.",
    ["m09"]="Group removed. Production and existing orders are unchanged.",
    ["m10"]="Factory rally is not set. Click Factory rally, then left-click the map. A route is not a rally point.",
    ["m11"]="Rally is set, but the route is empty. Add a Move or Patrol waypoint.",
    ["m12"]="Select assisting factories.",
    ["m13"]="A factory occurs twice in the selection. Nothing was connected.",
    ["m14"]="The selection contains something other than your factories. Select only your assisting factories.",
    ["m15"]="A factory belongs to another group. Nothing was reassigned.",
    ["m16"]="An assistant is not guarding the main factory. Give it a normal Guard order first, then click Assistants +.",
    ["m17"]="Only the main factory is selected. Select other factories, Guard the main factory, then click Assistants +.",
    ["m19"]="Invalid coordinates or a point outside the map.",
    ["m21"]="The route is limited to 32 waypoints.",
    ["m22"]="Move waypoints must precede Patrol. Clear the route to rebuild it.",
    ["m24"]="Route cleared. Dispatched squads are unchanged.",
    ["m26"]="Invalid withdrawal target.",
    ["m27"]="Select gathering units from this group.",
    ["m28"]="Mixed or foreign selection: no units were withdrawn.",
    ["m29"]="Units withdrawn and a new Move submitted. The remaining units wait for replacements.",
    ["m30"]="Status updated.",
    ["marker_move"]="M",
    ["marker_patrol"]="P",
    ["marker_rally"]="R",
    ["minus"]="−",
    ["missing_item"]="Need: %s ×%s",
    ["more"]="See status and game.log for more.",
    ["move"]="Route: Move +",
    ["next"]=">",
    ["no_group"]="Enable auto squads on a factory first.",
    ["no_rally"]="Factory rally: NOT SET",
    ["no_route"]="Route empty",
    ["route_marker_needed"]="Route empty: the factory needs a Patrol (or Move). That is the squad route.",
    ["none"]="No group",
    ["off"]="OFF",
    ["opened"]="Opened group %s. Edit compositions without disabling.",
    ["overview"]="Assembly",
    ["patrol"]="Route: Patrol +",
    ["paused"]="Dispatch off. Production and native rally continue.",
    ["pending_note"]="Changes queued for the next squad",
    ["pick"]="Place %s: left-click the map; right-click to cancel.",
    ["pick_unit"]="Choose a unit, then + / −",
    ["plan_label"]="Squad %s · repeat %s",
    ["plan_progress"]="Squad %s · %s/%s",
    ["plans_pending"]="Saved for the next squad; the current composition is unchanged.",
    ["plans_saved"]="Compositions saved. The sequence repeats automatically.",
    ["plus"]="+",
    ["point"]="%s: %.1f, %.1f",
    ["point_set"]="Point %s: %.1f, %.1f.",
    ["power"]="Auto squads: on / off",
    ["power_off"]="Auto squads: OFF",
    ["power_on"]="Auto squads: ON",
    ["previous"]="<",
    ["queue_diff"]="Queue differs · composition stays unchanged",
    ["queue_read"]="Read queue",
    ["rally"]="Factory rally",
    ["release"]="Withdraw selected",
    ["release_move"]="Withdraw + Move",
    ["released"]="Withdrawn: %s. You can now give a normal order. Others wait for replacements.",
    ["repeat_label"]="Repeats: %s",
    ["route_clear_own"]="Clear own route",
    ["route_delete"]="Delete waypoint",
    ["route_hint"]="Left-click: place · right-click: cancel",
    ["route_from_factory"]="Factory route (native Patrol)",
    ["route_readonly_hint"]="Read-only. The mod follows this route itself; edit the Patrol on the factory.",
    ["route_own"]="This squad route",
    ["route_scope"]="Route: shared / own",
    ["route_shared"]="Shared route",
    ["route_tab"]="Route",
    ["running"]="ACTIVE",
    ["save_plans"]="Apply",
    ["sending"]="Request: %s",
    ["sequence_hint"]="Card order → repeat sequence",
    ["squads"]="Squads",
    ["started"]="Dispatch enabled. Factory production stays under your control.",
    ["state_fault"]="FAULT",
    ["state_off"]="OFF",
    ["state_paused"]="PAUSED",
    ["state_running"]="ACTIVE",
    ["step_configure"]="Select a factory, then enable auto squads.",
    ["step_fault"]="Fault: disable and configure again.",
    ["step_rally"]="Next: Factory rally, then click the map.",
    ["step_route"]="Next: Move/Patrol, then click the map.",
    ["step_running"]="Assembly active: full squads depart automatically.",
    ["step_start"]="Dispatch off. Use the on/off switch.",
    ["step_template"]="Add an arbitrary composition in Squads.",
    ["toggle"]="Start / Pause",
    ["up"]="Earlier",
    ["waiting"]="Assembly radius: %.0f | Withdrawn: %s",
    ["waiting_units"]="Waiting for units",
    ["waypoint"]="%s. %s: %.1f, %.1f",
    ["wide"]="Wide",
    ["withdraw_hint"]="Withdrawal removes selected gathering units",
}
L.ru.add_plan_first='Сначала добавьте или выберите состав.'
L.ru.draft_created='Создан черновик состава. Нажмите «Сохранить», когда закончите.'
L.en.add_plan_first='Add or select a composition first.'
L.en.draft_created='Draft composition created. Press Save when you are done.'
L.ru.select_type_first='Выберите тип в левом списке, затем нажмите +.'
L.en.select_type_first='Select a type in the left list, then press +.'
L.ru.catalogue_empty='Нет доступных типов. Включите группу; при ошибке пришлите game.log.'
L.en.catalogue_empty='No available types. Enable a group; report game.log if this persists.'
L.ru.type_selected='Выбрано: %s. Кнопка + добавляет в состав.'
L.en.type_selected='Selected: %s. Press + to add to the composition.'
L.ru.status_unavailable='Не удалось обновить каталог/статус. Это ошибка мода; подробности в game.log.'
L.en.status_unavailable='Catalogue/status update failed. This is a mod error; see game.log.'
L.ru["remove_unit"]="Юнит −"
L.en["remove_unit"]="Unit −"
L.ru["repeat_less"]="Повтор −"
L.en["repeat_less"]="Repeat −"
L.ru["repeat_more"]="Повтор +"
L.en["repeat_more"]="Repeat +"
L.ru["status"]="Состояние"
L.en["status"]="Status"
L.ru["plan_list"]="Последовательность составов"
L.en["plan_list"]="Squad sequence"
L.ru["unit_list"]="Тип юнита"
L.en["unit_list"]="Unit type"
L.ru["composition_list"]="Юниты в составе"
L.en["composition_list"]="Composition units"
L.ru["route_list"]="Принятый маршрут"
L.en["route_list"]="Accepted route"
L.ru["tip_power"]="Включает или выключает автоотправку выбранной фабрики. Производство и repeat не меняются. Пауза не требуется."
L.en["tip_power"]="Enable or suspend dispatch for the selected factory. Production/repeat stay unchanged. No pause required."
L.ru["tip_auto_panel"]="Скрыть или показать панель. Не останавливает сбор и производство."
L.en["tip_auto_panel"]="Hide/show this panel without stopping assembly or production."
L.ru["tip_select_rally_blocker"]="Выделяет одного своего участника по последней проверке. Не выдаёт приказ и не отменяет Stop."
L.en["tip_select_rally_blocker"]="Selects one of your members from the last check. Does not issue an order or cancel Stop."
L.ru["tip_overview"]="Прогресс текущего состава, недостающие типы и число отправленных комплектов."
L.en["tip_overview"]="Current composition progress, missing types and dispatched squad count."
L.ru["tip_squads"]="Создавайте произвольные составы, выбирайте точные типы, количества, повторы и порядок."
L.en["tip_squads"]="Edit arbitrary compositions: exact types, counts, repeats and order."
L.ru["tip_route_tab"]="Добавляйте и удаляйте точки маршрута. Общий маршрут используется составами без своего маршрута."
L.en["tip_route_tab"]="Add/remove waypoints. Shared route is used by compositions without their own route."
L.ru["tip_advanced"]="Ассистенты, перенос rally, явный вывод и немедленная замена состава. Эти действия не нужны для каждой отправки."
L.en["tip_advanced"]="Assistants, rally relocation, withdrawal and immediate composition replacement. Not required for each dispatch."
L.ru["tip_add_plan"]="Добавляет ещё одну карточку отряда, НЕ юнита. Юниты добавляются кликом по иконке типа: ЛКМ — плюс один, ПКМ — минус один."
L.en["tip_add_plan"]="Add another squad composition, NOT a unit. Add units by clicking a type icon: left-click adds one, right-click removes one."
L.ru["tip_delete_plan"]="Удаляет выбранную карточку из редактируемой последовательности. Нажмите «Применить» для сохранения."
L.en["tip_delete_plan"]="Remove selected composition from the draft sequence. Apply to save."
L.ru["tip_up"]="Переместить выбранный состав раньше в последовательности."
L.en["tip_up"]="Move the selected composition earlier in the sequence."
L.ru["tip_down"]="Переместить выбранный состав позже в последовательности."
L.en["tip_down"]="Move the selected composition later in the sequence."
L.ru["tip_add_unit"]="Добавляет ОДНОГО юнита выбранного в левом списке типа в текущий состав. Не заказывает производство."
L.en["tip_add_unit"]="Add ONE unit of the type selected in the left list to this composition. Does not order production."
L.ru["tip_remove_unit"]="Уменьшает количество выбранного типа на один. При нуле тип удаляется из состава."
L.en["tip_remove_unit"]="Subtract one of the selected type. At zero the type is removed."
L.ru["tip_repeat_less"]="Уменьшает число повторов выбранного состава в последовательности. Минимум один."
L.en["tip_repeat_less"]="Decrease repetitions of the selected composition; minimum one."
L.ru["tip_repeat_more"]="Увеличивает число повторов выбранного состава, не количество юнитов. Максимум 99."
L.en["tip_repeat_more"]="Increase composition repetitions, not unit count; maximum 99."
L.ru["tip_queue_read"]="Заменяет выбранную карточку снимком живой очереди. Строящийся юнит может не входить в снимок; проверьте числа. Производство не меняется."
L.en["tip_queue_read"]="Replace this composition with a live queue snapshot. The current build may be omitted; check counts. Production is unchanged."
L.ru["tip_save_plans"]="Сохраняет все карточки, порядок, повторы и свои маршруты. При начавшейся сборке изменения ждут отправки текущего отряда. Пустые составы нельзя сохранить."
L.en["tip_save_plans"]="Save compositions, order, repeats and private routes. Changes wait for current squad dispatch when assembly is in progress. Empty compositions cannot be saved."
L.ru["tip_wide"]="Штатный широкий строй AttackFormation. Применяется при отправке, а не при подходе к rally."
L.en["tip_wide"]="Native wide AttackFormation. Used at dispatch, not during factory rally approach."
L.ru["tip_column"]="Штатный колонный строй GrowthFormation. Геометрия зависит от состава и размеров юнитов."
L.en["tip_column"]="Native column GrowthFormation. Layout depends on unit types and sizes."
L.ru["tip_route_scope"]="Общий маршрут группы или отдельный маршрут выбранной карточки. Свой маршрут сохраните кнопкой «Применить»."
L.en["tip_route_scope"]="Choose shared group route or private route of the selected composition. Apply to save a private route."
L.ru["tip_move"]="Следующий ЛКМ по основной карте добавит Move. Move-точки должны быть перед Patrol. ПКМ отменяет выбор."
L.en["tip_move"]="Next left-click on the main view adds Move. Move waypoints must precede Patrol. Right-click cancels."
L.ru["tip_patrol"]="Следующий ЛКМ добавит Patrol. Можно добавить несколько точек. ПКМ отменяет выбор."
L.en["tip_patrol"]="Next left-click adds Patrol; multiple points are allowed. Right-click cancels."
L.ru["tip_route_delete"]="Удаляет выбранную строку маршрута. Для своего маршрута затем нажмите «Применить». Уже отправленные отряды не затрагиваются."
L.en["tip_route_delete"]="Remove selected waypoint. Apply to save a private route. Dispatched squads are unaffected."
L.ru["tip_clear"]="Очищает общий маршрут будущих отправок. Приказы уже отправленных отрядов не меняет."
L.en["tip_clear"]="Clear shared route for future squads; existing dispatched orders remain unchanged."
L.ru["tip_rally"]="Указать штатный rally главной фабрики. Старые кандидаты освобождаются из учёта без новых приказов; производство и repeat не меняются."
L.en["tip_rally"]="Set native factory rally. Existing candidates leave tracking without new orders. Production/repeat stay unchanged."
L.ru["tip_bind"]="Выделите свои фабрики с прямым Guard на главную. Добавляет их в группу без изменения Guard и без поиска по карте."
L.en["tip_bind"]="Select your factories directly guarding the main factory. Explicitly connect them without changing Guard or scanning the world."
L.ru["tip_release"]="Исключает выбранных кандидатов из сборки без новых приказов. Остальные ждут замену. Смешанное выделение отклоняется."
L.en["tip_release"]="Withdraw selected candidates without new orders. Others wait for replacements. Mixed selections are rejected."
L.ru["tip_release_move"]="Исключает выбранных кандидатов и по вашему клику заменяет их приказы на Move. Они больше не будут забраны модом."
L.en["tip_release_move"]="Withdraw selected candidates and explicitly replace their orders with Move at the clicked target. Never reclaimed."
L.ru["tip_disable"]="Удаляет группу из учёта; текущие приказы, производство и repeat не меняются. Для нового запуска включите снова."
L.en["tip_disable"]="Forget this group without changing orders, production or repeat. Enable again to restart."
L.ru["tip_apply_now"]="Два нажатия с предупреждением: немедленно заменить текущий состав. Исключённые типы освобождаются без изменения приказов."
L.en["tip_apply_now"]="Confirm with a second click to replace the current composition now. Excluded types leave tracking without new orders."
L.ru["tip_plan_list"]="Каждая строка — произвольный состав. Выберите карточку для редактирования. Порядок строк задаёт циклическую последовательность; [xN] — повторы."
L.en["tip_plan_list"]="Each row is an arbitrary composition. Select one to edit. Row order defines a repeating sequence; [xN] is its repetition count."
L.ru["tip_unit_list"]="Клик по иконке типа: ЛКМ — плюс один юнит, ПКМ — минус один. Счётчик на иконке показывает, сколько уже в составе."
L.en["tip_unit_list"]="Click a type icon: left-click adds one unit, right-click removes one. The counter shows how many are in the composition."
L.ru["tip_composition_list"]="Точные типы и количества выбранной карточки. Количество меняется кликом по иконке типа."
L.en["tip_composition_list"]="Exact types and counts in this composition. Click a type icon to change the count."
L.ru["tip_route_list"]="Нумерованные точки: тип и координаты. Выберите строку для удаления. Общий маршрут принят sim; свой черновик требует «Применить»."
L.en["tip_route_list"]="Numbered waypoint types and coordinates. Select a row to delete. Shared route is sim-accepted; private drafts require Apply."
L.ru["tip_summary"]="Сводка отряда, строка на тип. «N/M» — сколько юнитов типа учтено из нужного по составу, «(готово K)» — сколько уже прибыло к ралли. Избыток не заменяет недостающий тип. Список прокручивается."
L.en["tip_summary"]="Squad summary, one line per type. \"N/M\" is how many of that type are tracked out of the template count, \"(ready K)\" how many already arrived at the rally. Surplus cannot replace a missing type. The list scrolls."
L.ru.next_step='Дальше'; L.en.next_step='Next'
L.ru.enable_label='Включить на выбранной фабрике'; L.en.enable_label='Enable on selected factory'
L.ru.create_label='Создать первый сквад'; L.en.create_label='Create the first squad'
L.ru.route_label='Указать маршрут'; L.en.route_label='Set route'
L.ru.resume_label='Продолжить отправку'; L.en.resume_label='Resume dispatch'
L.ru.edit_label='Изменить сквады'; L.en.edit_label='Edit squads'
L.ru.power_fault='Сбор остановлен · проверить связь'; L.en.power_fault='Assembly stopped · check connection'
L.ru.repair='Проверить связь фабрик'; L.en.repair='Check factory connections'
L.ru.connection_needed='Проверьте фабрику #%s: принадлежность и Guard.'
L.en.connection_needed='Check factory #%s: ownership and Guard.'
L.ru.connection_restored='Связь восстановлена. Составы и маршрут сохранены.'
L.en.connection_restored='Connection restored. Compositions and route preserved.'
L.ru.empty_next='Нет сохранённого сквада. Создайте состав ниже.'
L.en.empty_next='No saved squad. Create a composition below.'
L.ru.delete_warning='Удалить выбранный сквад? Нажмите «Удалить» ещё раз. Юниты не получают новых приказов.'
L.en.delete_warning='Delete selected squad? Click Delete again. Units receive no new orders.'
L.ru.plans_deleted='Последний сквад удалён. Можно создать новый; пустую карточку оставлять не нужно.'
L.en.plans_deleted='Last squad deleted. Create another when needed; no empty placeholder is required.'
L.ru.add_plan='+ Сквад'; L.en.add_plan='+ Squad'
L.ru.delete_plan='Удалить'; L.en.delete_plan='Delete'
L.ru.save_plans='Сохранить'; L.en.save_plans='Save'
L.ru.composition_hint='1. Выберите сквад или создайте новый'
L.en.composition_hint='1. Select a squad or create a new one'
L.ru.settings='Повторы и строй'; L.en.settings='Repeats and formation'
L.ru.tip_settings='Необязательные параметры выбранного сквада: число повторов и штатный строй. Для обычного запуска менять их не нужно.'
L.en.tip_settings='Optional squad settings: repeat count and native formation. Not required for a basic start.'
L.ru.tip_next_step='Показывает нужное сейчас действие: создать сквад, указать маршрут или проверить связь. Не меняет производство.'
L.en.tip_next_step='The next useful action: create a squad, set a route or check connections. Never changes production.'
L.ru.tip_delete_plan='Удаляет выбранный сквад целиком после второго нажатия. Последний сквад тоже можно удалить; пустая карточка не нужна. Юниты не перенаправляются.'
L.en.tip_delete_plan='Delete the selected squad entirely on the second click, including the last one. No empty placeholder or new unit orders.'
L.ru.tip_repair='После восстановления штатного Guard/принадлежности проверяет связь и снимает ошибку без сброса составов. Не выдаёт Guard автоматически.'
L.en.tip_repair='After restoring normal Guard/ownership, validate connections and clear the fault without losing compositions. Never issues Guard automatically.'
L.ru.fault='Сбор остановлен: %s'
L.en.fault='Assembly stopped: %s'
L.ru.factory_or_guard_changed='Связь с фабрикой или её Guard изменились.'
L.en.factory_or_guard_changed='Factory connection or Guard changed.'
L.ru.root_connection='Главная #%s: должна быть вашей, без Guard.'
L.en.root_connection='Main #%s: must be yours, without Guard.'
L.ru.assistant_connection='Помощник #%s: нужен прямой Guard на #%s.'
L.en.assistant_connection='Assistant #%s: direct Guard on #%s required.'
L.ru.auto_panel='Squad Manager'; L.en.auto_panel='Squad Manager'
L.ru.group_loading='Ожидаем открытия группы.'; L.en.group_loading='Waiting for group to open.'
L.ru.factory_list='Фабрики'; L.en.factory_list='Factories'
L.ru.factory_air='Воздух'; L.en.factory_air='Air'
L.ru.factory_land='Земля'; L.en.factory_land='Land'
L.ru.factory_naval='Море'; L.en.factory_naval='Naval'
L.ru.tip_factory_list='Основная и подключённые фабрики: название, blueprint, ID, тип и роль. Составы редактируются отдельно.'
L.en.tip_factory_list='Main and connected factories: name, blueprint, ID, type and role. Squad compositions are edited separately.'
L.ru.groups='Группы'; L.en.groups='Groups'
L.ru.add_group='Добавить выбранную фабрику'; L.en.add_group='Add selected factory'
L.ru.remove_group='Удалить текущую группу'; L.en.remove_group='Remove current group'
L.ru.confirm_remove_group='Удалить группу? Нажмите ещё раз. Игровые приказы не меняются.'
L.en.confirm_remove_group='Remove group? Click again. Game orders stay unchanged.'
L.ru.group_counts='Фабрик-помощников: %s; сквадов: %s'; L.en.group_counts='Assistant factories: %s; squads: %s'
L.ru.cycle_list='Зацикливание'; L.en.cycle_list='Repeat'
L.ru.cycle_on='Повтор списка: ВКЛ'; L.en.cycle_on='List cycle: ON'
L.ru.cycle_off='Повтор списка: ВЫКЛ'; L.en.cycle_off='List cycle: OFF'
L.ru.probe_label='Тест формации (выделите юнитов)'
L.en.probe_label='Formation probe (select units)'
L.ru.composition_strip_label='Состав выбранного сквада'
L.en.composition_strip_label='Selected squad composition'
L.ru.probe_flat='Ровно'; L.en.probe_flat='Flat'
L.ru.probe_blocked='Преграда'; L.en.probe_blocked='Block'
L.ru.probe_stop='Стоп'; L.en.probe_stop='Stop'
L.ru.probe_kill='Гибель'; L.en.probe_kill='Kill'
L.ru.probe_unreachable='Вода'; L.en.probe_unreachable='Water'
L.ru.probe_no_units='Выделите 2+ юнита для теста'
L.en.probe_no_units='Select 2+ units to probe'
L.ru.probe_started='Тест «%s» отправлен — подтверждение в [PSG_PROBE] в game.log'
L.en.probe_started='Probe "%s" requested — confirm via [PSG_PROBE] in game.log'
L.ru.tip_probe_flat='Одна групповая IssueFormMove на свободной местности. Цель авто-вычисляется от центра выделения. Лог: IsCommandDone, движение, очередь, расстояние до цели.'
L.en.tip_probe_flat='One group IssueFormMove on open ground. Destination auto-computed from selection centre. Logs IsCommandDone, movement, queue, distance to target.'
L.ru.tip_probe_blocked='Та же команда, но на пути — препятствие. Ставьте препятствие до нажатия.'
L.en.tip_probe_blocked='Same order, but an obstacle is in the way. Place the obstacle before clicking.'
L.ru.tip_probe_stop='Команда выдана, затем один юнит останавливается вручную. Проверяет, становится ли IsCommandDone true до прибытия.'
L.en.tip_probe_stop='Order issued, then one unit is stopped manually. Tests whether IsCommandDone turns true before arrival.'
L.ru.tip_probe_kill='Команда выдана, затем один юнит уничтожается. Проверяет, зависает ли IsCommandDone навсегда.'
L.en.tip_probe_kill='Order issued, then one unit is destroyed. Tests whether IsCommandDone hangs forever.'
L.ru.tip_probe_unreachable='Цель авто-вычисляется в воде (поиск GetSurfaceHeight > GetTerrainHeight). Наземные юниты не могут достичь — проверяет ложное true.'
L.en.tip_probe_unreachable='Destination auto-computed in water (scans for GetSurfaceHeight > GetTerrainHeight). Land units cannot reach — tests for false true.'
L.ru.squads_clear='Очистить все сквады'; L.en.squads_clear='Clear all squads'
L.ru.confirm_clear_squads='Очистить все сквады? Нажмите ещё раз. Штатные приказы и очередь сохраняются.'
L.en.confirm_clear_squads='Clear all squads? Click again. Native orders and build queue are preserved.'
L.ru.restart_list='Запустить список заново'; L.en.restart_list='Restart list'
L.ru.tip_groups='Все зарегистрированные группы. Выбор строки выделяет главную фабрику и открывает её состояние.'
L.en.tip_groups='Registered groups. Select a row to select the main factory and open its status.'
L.ru.tip_add_group='Выделите одну свою главную фабрику. Регистрация не меняет Guard и очередь.'
L.en.tip_add_group='Select one owned main factory. Registration preserves Guard and queue.'
L.ru.tip_remove_group='Удаляет текущую группу после подтверждения. Приказы юнитов и фабрик не меняются.'
L.en.tip_remove_group='Remove current group after confirmation. Unit and factory orders stay unchanged.'
L.ru.tip_cycle_list='Цикл всего списка, не штатный repeat фабрики. При выключении выполняется весь оставшийся проход.'
L.en.tip_cycle_list='Whole-list cycle, not native factory repeat. Disabling finishes the entire current pass.'
L.ru.tip_squads_clear='Удаляет составы и служебные маршруты после подтверждения, отпускает сборы без приказов. Штатные очередь, rally и Guard сохраняются.'
L.en.tip_squads_clear='Delete squads and internal routes on the second click, release tracking without orders. Native queue, rally and Guard stay intact.'
L.ru.guards_waiting='Guard: ожидание'; L.en.guards_waiting='Guard: waiting'
L.ru.guards_ready='Guard: проверен'; L.en.guards_ready='Guard: checked'
L.ru.guards_scanning='Guard: проверка'; L.en.guards_scanning='Guard: scanning'
L.ru.guards_unavailable='Guard: нет данных'; L.en.guards_unavailable='Guard: unavailable'
L.ru.guards_conflict='Guard: конфликт'; L.en.guards_conflict='Guard: conflict'
L.ru.factory_role_root='[основная]'; L.en.factory_role_root='[main]'
L.ru.factory_role_assistant='[помощник]'; L.en.factory_role_assistant='[helper]'
L.ru.production_guard_waiting='Дождитесь проверки списка Guard-помощников. Заказ не выдан.'
L.en.production_guard_waiting='Wait for Guard-helper discovery. No order issued.'
L.ru.prod_guard_changed='связи Guard изменились; новые заказы остановлены'
L.en.prod_guard_changed='Guard membership changed; new orders stopped'
L.ru.prod_guard_unknown='не удалось проверить Guard; новые заказы остановлены'
L.en.prod_guard_unknown='Guard membership unknown; new orders stopped'
L.ru.prod_waiting_guards='ожидание проверки Guard'; L.en.prod_waiting_guards='waiting for Guard discovery'
L.ru.route_diagnostics='Снимок маршрута'; L.en.route_diagnostics='Route snapshot'
L.ru.route_diagnostics_done='В game.log записан снимок штатных очередей: %s строк. Приказы не менялись.'
L.en.route_diagnostics_done='Native queue snapshot written to game.log: %s lines. No orders changed.'
L.ru.tip_route_diagnostics='Только читает штатный маршрут фабрики (32 команды) и очереди до 8 кандидатов (по 4 команды). Пишет PSG_ROUTE_DIAG в game.log, не останавливает юнитов. Для сравнения снимите сразу после выпуска и на подходе к rally.'
L.en.tip_route_diagnostics='Read native factory route (32 commands) and up to 8 candidate queues (4 commands each). Write PSG_ROUTE_DIAG to game.log without stopping units. Compare after production and near rally.'
L.ru.icon_editor_hint='ЛКМ: +1  ·  ПКМ: −1  ·  составы справа'
L.en.icon_editor_hint='Left: +1  ·  Right: −1  ·  squads on the right'
L.ru.tier_ALL='Все'; L.en.tier_ALL='All'
for _,tier in ipairs({'T1','T2','T3','EXP'}) do L.ru['tier_' .. tier]=tier; L.en['tier_' .. tier]=tier end
L.ru.catalogue_previous='‹'; L.en.catalogue_previous='‹'
L.ru.catalogue_next='›'; L.en.catalogue_next='›'
L.ru.catalogue_page='%s / %s'; L.en.catalogue_page='%s / %s'
L.ru.save_squad_icon='Сохранить сквады'; L.en.save_squad_icon='Save squads'
L.ru.delete_squad_icon='Удалить сквад'; L.en.delete_squad_icon='Delete squad'
L.ru.discard_editor='Отменить правки'; L.en.discard_editor='Discard edits'
L.ru.discard_warning='Отбросить несохранённые правки? Нажмите ещё раз.'
L.en.discard_warning='Discard unsaved edits? Click again.'
L.ru.save_timeout='Ответ не получен. Черновик сохранён; перед повтором проверьте состояние или отмените правки.'
L.en.save_timeout='No response. Draft retained; check state or discard edits before retrying.'
L.ru.save_waiting='Ожидаем ответ сохранения; новый запрос пока не отправлен.'
L.en.save_waiting='Waiting for save response; no duplicate request sent.'
L.ru.tip_save_squad_icon='Синяя дискета: сохранить составы, порядок, формации и повторы. Дождитесь ответа симуляции. Более новые правки не стираются поздним ответом.'
L.en.tip_save_squad_icon='Blue disk: save squads, order, formations and repeats. Wait for simulation acknowledgement. Later edits survive a delayed response.'
L.ru.tip_delete_squad_icon='Красный череп: удалить выбранный сквад после второго нажатия. Не отдаёт приказов юнитам.'
L.en.tip_delete_squad_icon='Red skull: delete the selected squad on the second click. No unit orders.'
L.ru.tip_discard_editor='Вернуть редактор к последнему полученному состоянию без изменения sim. Несохранённые правки требуют подтверждения.'
L.en.tip_discard_editor='Reload the latest received state without changing the sim. Confirm to discard unsaved edits.'
L.ru.tip_catalogue_previous='Предыдущая страница иконок текущего тира.'
L.en.tip_catalogue_previous='Previous icon page for the selected tier.'
L.ru.tip_catalogue_next='Следующая страница иконок текущего тира.'
L.en.tip_catalogue_next='Next icon page for the selected tier.'
L.ru.tip_tier_ALL='Показать все доступные типы, в том числе те, чей тир неизвестен.'
L.en.tip_tier_ALL='Show every available type, including ones with an unknown tier.'
for _,tier in ipairs({'T1','T2','T3'}) do
    L.ru['tip_tier_' .. tier]='Только доступные юниты ' .. tier .. '.'
    L.en['tip_tier_' .. tier]='Available ' .. tier .. ' units only.'
end
L.ru.tip_tier_EXP='Только экспериментальные юниты (EXP).'
L.en.tip_tier_EXP='Experimental (EXP) units only.'
L.ru.import_template='Внести шаблон'
L.en.import_template='Add Template'
L.ru.template_confirm='Добавить сквады'
L.en.template_confirm='Add squads'
L.ru.template_confirm_count='Добавить сквады: %s'
L.en.template_confirm_count='Add squads: %s'
L.ru.tip_template_icons_prev='Предыдущие шесть типов в предпросмотре шаблона.'
L.en.tip_template_icons_prev='Previous six unit types of the template preview.'
L.ru.tip_template_icons_next='Следующие шесть типов в предпросмотре шаблона.'
L.en.tip_template_icons_next='Next six unit types of the template preview.'
L.ru.template_back='Назад'
L.en.template_back='Back'
L.ru.template_hint='Выберите шаблон и проверьте состав. Импорт не заказывает юнитов.'
L.en.template_hint='Select a template and review it. Import does not issue orders.'
L.ru.template_empty='Нет шаблонов фабричной очереди FAF.'
L.en.template_empty='No FAF factory queue templates found.'
L.ru.template_invalid='Некорректный или пустой шаблон.'
L.en.template_invalid='Invalid or empty template.'
L.ru.template_invalid_unit='Тип отсутствует или не является подходящим мобильным юнитом: %s'
L.en.template_invalid_unit='Missing or unsuitable mobile unit type: %s'
L.ru.template_not_buildable='Тип отсутствует в каталоге группы: %s'
L.en.template_not_buildable='Type not present in the group catalogue: %s'
L.ru.template_too_large='Превышен предел: 512 юнитов или 32 типа.'
L.en.template_too_large='Limit exceeded: 512 units or 32 types.'
L.ru.template_full='Достигнут предел: 256 сквадов в группе.'
L.en.template_full='Squad limit reached: 256 per group.'
L.ru.template_select='Сначала отметьте хотя бы один шаблон.'
L.en.template_select='Mark at least one template first.'
L.ru.template_context='Группа или черновик изменились. Откройте шаблоны заново.'
L.en.template_context='Group or draft changed. Reopen templates.'
L.ru.template_ready='Добавлено сквадов: %s. Сохраните их отдельно; автопроизводство проверит главную фабрику.'
L.en.template_ready='Squads added: %s. Save separately; auto production validates the main factory.'
L.ru.tip_import_template='Щелчок ставит или снимает отметку [x]. Каждый отмеченный шаблон станет отдельным сквадом по одной кнопке, без заказа юнитов. [!] — шаблон с ошибкой: щелчок называет причину.'
L.en.tip_import_template='A click sets or clears the [x] mark. Every marked template becomes its own squad with one button, without ordering units. [!] is a broken template: a click names the reason.'
L.ru.tip_template_confirm='Добавить каждый отмеченный шаблон отдельным сквадом в конец списка; сохранение отдельно.'
L.en.tip_template_confirm='Add every marked template as its own squad at the end of the list; save separately.'
L.ru.template_mark_all='Все'
L.en.template_mark_all='All'
L.ru.tip_template_mark_all='Отметить все шаблоны, которые строит главная фабрика.'
L.en.tip_template_mark_all='Mark every template the main factory can build.'
L.ru.template_mark_none='Снять'
L.en.template_mark_none='None'
L.ru.tip_template_mark_none='Снять отметки со всех шаблонов.'
L.en.tip_template_mark_none='Clear every template mark.'
L.ru.squad_mark_all='Все'
L.en.squad_mark_all='All'
L.ru.tip_squad_mark_all='Отметить все сквады группы для экспорта.'
L.en.tip_squad_mark_all='Mark every squad of the group for export.'
L.ru.squad_mark_none='Снять'
L.en.squad_mark_none='None'
L.ru.tip_squad_mark_none='Снять отметки со всех сквадов.'
L.en.tip_squad_mark_none='Clear every squad mark.'
L.ru.export_squad_list='Сквады для экспорта'
L.en.export_squad_list='Squads to export'
L.ru.tip_export_squad_list='Щелчок ставит или снимает отметку [x]. Отмеченные сквады уходят в шаблоны FAF по одной кнопке; повторы и строй не переносятся.'
L.en.tip_export_squad_list='A click sets or clears the [x] mark. The marked squads go to FAF templates with one button; repeats and formation are not carried over.'
L.ru.tip_template_back='Вернуться без импорта.'
L.en.tip_template_back='Return without importing.'
L.ru.import_template='Шаблоны FAF'
L.en.import_template='FAF templates and squads'
L.ru.template_choose_native='1. Из шаблонов FAF в сквады:'
L.en.template_choose_native='1. FAF templates to squads:'
L.ru.template_choose_squad='2. Из сквадов в шаблоны FAF:'
L.en.template_choose_squad='2. Squads to FAF templates:'
L.ru.template_choose_preview='Отметьте шаблон или сквад — здесь появятся его юниты.'
L.en.template_choose_preview='Mark a template or a squad to preview its units.'
L.ru.template_preview_native='Шаблон: %s'
L.en.template_preview_native='Template: %s'
L.ru.template_preview_squad='Сквад #%s: состав для экспорта'
L.en.template_preview_squad='Squad #%s: composition to export'
L.ru.template_squad_row='Сквад #%s, юнитов %s: %s'
L.en.template_squad_row='Squad #%s, %s units: %s'
L.ru.template_select_squad='Отметьте хотя бы один сквад во втором списке.'
L.en.template_select_squad='Mark at least one squad in the second list.'
L.ru.export_limit='Предел шаблонов FAF: 256. Снимите часть отметок.'
L.en.export_limit='FAF template limit: 256. Clear some marks.'
L.ru.export_partial='Сохранено шаблонов FAF: %s из %s. Проверьте шаблоны FAF перед повтором.'
L.en.export_partial='FAF templates saved: %s of %s. Check the FAF templates before retrying.'
L.ru.template_icons_prev='<'
L.en.template_icons_prev='<'
L.ru.template_icons_next='>'
L.en.template_icons_next='>'
L.ru.export_template='Экспорт в шаблон FAF'
L.en.export_template='Export to FAF template'
L.ru.export_template_count='Экспорт в шаблоны FAF: %s'
L.en.export_template_count='Export to FAF templates: %s'
L.ru.export_preview='Состав сквада: повторы и строй не экспортируются.'
L.en.export_preview='Squad composition: repeats and formation are not exported.'
L.ru.export_confirm='Будет создано шаблонов FAF: %s. Проверьте состав и нажмите экспорт ещё раз. Заказов не будет.'
L.en.export_confirm='FAF templates to create: %s. Review the composition and press export again. No orders will be issued.'
L.ru.export_done='Сохранено шаблонов FAF: %s. Черновики сквадов не изменены.'
L.en.export_done='FAF templates saved: %s. Squad drafts unchanged.'
L.ru.export_unknown='Сохранение не подтверждено. Проверьте шаблоны FAF перед повтором.'
L.en.export_unknown='Save not confirmed. Check FAF templates before retrying.'
L.ru.tip_export_template='После второго нажатия сохранить каждый отмеченный сквад отдельным шаблоном FAF, без заказа. Имя шаблона — число и игровое имя юнитов; повторы и строй не переносятся.'
L.en.tip_export_template='Confirm with a second click to save every marked squad as its own FAF template, without ordering. The template is named by unit count and game name; repeats and formation are excluded.'
local productionText={
    ru={production_toggle='Автопроизводство',production_on='Автопроизводство: ВКЛ',production_off='Автопроизводство: ВЫКЛ',
        production_started='Автопроизводство включено. Проверяем недобор.',production_stopped='Новые заказы остановлены; очередь сохранена.',
        production_busy='Автопроизводство уже включено.',production_unresolved='Есть неразрешённая заявка. Повтор заблокирован; очистка не отменяет заказ в движке.',
        production_guard_unresolved='У Guard-фабрики есть неразрешённая заявка. Отключите её от группы или разрешите заявку отдельно; подтверждение основной фабрики её не очищает.',
        production_resolve_confirm='Результат старого заказа неизвестен. Повторное включение может создать лишних юнитов. Проверьте очередь и нажмите ещё раз для подтверждения.',
        production_repeat='Нужен известный выключенный штатный repeat фабрики. Мод не переключает его сам.',
        production_not_ready='Сначала сохраните незавершённый список сквадов и восстановите связь фабрик.',
        production_queue_busy='Очередь занята или стройка уже идёт. Существующие заказы не изменены.',
        production_queue_unknown='Нельзя безопасно прочитать ограниченный снимок очереди. Заказ не выдан.',
        production_state='Производство: %s',prod_off='выключено',prod_ready='готово',prod_waiting_setup='ожидание состава/rally/маршрута',
        prod_waiting_upgrade='ожидание улучшения фабрики',prod_upgrade_quarantine='неопределённая заявка после улучшения; повтора нет',prod_guard_unresolved='неразрешённая заявка Guard-фабрики; новые заказы остановлены',prod_factory_paused='фабрика на паузе',prod_waiting_native='заявка в движке',prod_waiting_handle_unknown='состояние заявки временно неизвестно; повтора нет',prod_waiting_squad='ожидание сборки',
        prod_waiting_queue='ожидание пустой очереди',prod_issuing='постановка',prod_unknown_result='неизвестный результат; без повторов',
        prod_native_repeat='остановлено: штатный repeat',prod_queue_conflict='остановлено: изменение очереди',
        prod_build_cancelled='стройка сорвана; недобор заказывается заново',prod_unattributed_build='ждём: в очереди завода постройка вне заказа',
        prod_build_lost='остановлено: потеря стройки',prod_group_fault='ошибка группы',prod_plan_changed='состав изменён; заказы остановлены',
        prod_api_unavailable='API недоступен',prod_queue_unknown='очередь неизвестна',prod_queue_budget='очередь превышает бюджет',
        tip_production_toggle='Автопроизводство: заказывает недобор текущего состава в пустую очередь основной фабрики (в красном режиме влияния — дописывает недобор в читаемую непустую очередь). Не меняет repeat, паузу и Guard; выключение не отменяет уже поставленные заказы. Неизвестный результат или потеря кандидатов по очереди/таймауту останавливают новые заказы.'},
    en={production_toggle='Auto production',production_on='Auto production: ON',production_off='Auto production: OFF',
        production_started='Auto production enabled. Reconciling demand.',production_stopped='New orders stopped; native queue preserved.',
        production_busy='Auto production is already enabled.',production_unresolved='An unresolved request exists. Retry blocked; clearing does not cancel native orders.',
        production_guard_unresolved='A Guard factory has an unresolved request. Disconnect it or resolve its request separately; root confirmation does not clear it.',
        production_resolve_confirm='The old request is unresolved. Restarting may create extra units. Check the queue, then press again to confirm.',
        production_repeat='Native factory repeat must be known and off. The mod never switches it automatically.',
        production_not_ready='Save an unfinished squad list and restore factory connections first.',
        production_queue_busy='Queue busy or construction in progress. Existing orders unchanged.',
        production_queue_unknown='Cannot safely read a bounded queue snapshot. No order issued.',
        production_state='Production: %s',prod_off='off',prod_ready='ready',prod_waiting_setup='waiting for squad/rally/route',
        prod_waiting_upgrade='waiting for factory upgrade',prod_upgrade_quarantine='uncertain request after upgrade; no retry',prod_guard_unresolved='Guard factory has an unresolved request; no new orders',prod_factory_paused='factory paused',prod_waiting_native='native request pending',prod_waiting_handle_unknown='request state temporarily unknown; no retry',prod_waiting_squad='waiting for squad',
        prod_waiting_queue='waiting for empty queue',prod_issuing='issuing',prod_unknown_result='unknown result; no retries',
        prod_native_repeat='stopped: native repeat',prod_queue_conflict='stopped: queue changed',
        prod_build_cancelled='build cancelled; the deficit is ordered again',prod_unattributed_build='waiting: a build outside the order is queued at the factory',
        prod_build_lost='stopped: active build lost',prod_group_fault='group fault',prod_plan_changed='plan changed; new orders stopped',
        prod_api_unavailable='API unavailable',prod_queue_unknown='queue unknown',prod_queue_budget='queue budget exceeded',
        tip_production_toggle='Auto production: orders the current composition deficit into an empty main-factory queue (with red influence it appends the deficit to a readable non-empty queue). Repeat, pause and Guard are unchanged; disabling keeps orders already placed. Unknown results or candidates released by queue changes/timeouts stop new orders.'}}
-- Experimental idle search diagnostics: do not confuse uncertainty with an
-- empty, completed search. The detailed machine status is retained in Sync.
local idleSearchStatus={
    ru={claimed='кандидат принят',no_candidates='кандидаты не найдены',waiting_turn='ожидание очереди поиска',
        query_budget='бюджет запросов занят',queue_full='очередь поиска заполнена',unknown_tick='неизвестный игровой тик',
        unknown='результат поиска неизвестен',crowded='слишком много объектов',registry_unavailable='реестр недоступен',
        ledger_unresolved='заявки не разрешены',production_unconfirmed='производство не подтверждено',
        unavailable='поиск недоступен',recheck_failed='повторная проверка не пройдена',no_deficit='недобора нет'},
    en={claimed='candidate claimed',no_candidates='no candidates found',waiting_turn='waiting for search turn',
        query_budget='query budget busy',queue_full='search queue full',unknown_tick='game tick unknown',
        unknown='search result unknown',crowded='too many objects',registry_unavailable='registry unavailable',
        ledger_unresolved='orders unresolved',production_unconfirmed='production unconfirmed',
        unavailable='search unavailable',recheck_failed='candidate recheck failed',no_deficit='no deficit'}
}
for language,values in pairs(idleSearchStatus) do
    for status,text in pairs(values) do
        productionText[language]['prod_idle_search_'..status]=(language=='ru' and 'автоподбор: ' or 'idle recruitment: ')..text
    end
end
for language,values in pairs(productionText) do for key,value in pairs(values) do L[language][key]=value end end
-- Manager execution states (same dictionaries as existing native tooltips).
local manager={
    ru={completed='Список выполнен',state_completed='Список выполнен',
        group_unavailable='Группа недоступна. Обновите список.',revision_conflict='Данные группы изменились. Обновите редактор.',
        squads_cleared='Сквады очищены. Приказы юнитов и фабрик не изменены.',
        cycle_enabled='Зацикливание включено.',cycle_disabled='Зацикливание выключено: завершим весь текущий список.',
        restart_unavailable='Для завершённого списка используйте явный повторный запуск.'},
    en={completed='List completed',state_completed='List completed',
        group_unavailable='Group unavailable. Refresh the list.',revision_conflict='Group changed. Refresh the editor.',
        squads_cleared='Squads cleared. Unit and factory orders unchanged.',
        cycle_enabled='List cycle enabled.',cycle_disabled='Cycle disabled: finish this entire list.',
        restart_unavailable='Use explicit restart for a completed list.'}}
for language,values in pairs(manager) do for key,value in pairs(values) do L[language][key]=value end end
local fabric={
    ru={no_factories='Нет подключённых фабрик',saved_squads='Сохранённые сквады',saved_squad_row='#%s · юнитов: %s · повторов: %s',
        open_editor='Редактор сквадов',factory_disconnected='связь нарушена',factories_previous='‹ Ф',factories_next='Ф ›',
        tip_open_editor='Открывает черновик точных составов. Сам по себе не сохраняет и не заказывает юнитов.',
        tip_saved_squads='Принятые составы (включая отложенные). Выбор открывает состав в редакторе; грязный черновик сначала сохраните или отмените.',
        tip_factories_previous='Предыдущая страница подключённых фабрик.',tip_factories_next='Следующая страница подключённых фабрик.'},
    en={no_factories='No connected factories',saved_squads='Saved squads',saved_squad_row='#%s · units: %s · repeats: %s',
        open_editor='Squad editor',factory_disconnected='disconnected',factories_previous='‹ F',factories_next='F ›',
        tip_open_editor='Open the exact-composition draft. Does not save or order units by itself.',
        tip_saved_squads='Accepted compositions, including pending changes. Select to open in the editor; save or discard dirty edits first.',
        tip_factories_previous='Previous page of connected factories.',tip_factories_next='Next page of connected factories.'}}
for language,values in pairs(fabric) do for key,value in pairs(values) do L[language][key]=value end end
local nativeRouteText={
    ru={back_to_route='Назад к маршруту',tip_back_to_route='Вернуться к временным ручным настройкам маршрута мода.',native_route_preview='Штатный маршрут',native_route_readonly='Только просмотр; мод ведёт отряд по этому маршруту.',
        tip_native_route_preview='Автоматический снимок штатной очереди основной фабрики. Не активирует маршрут мода и не удаляет/блокирует команды.',native_route_status='Штатный маршрут (просмотр): %s',native_route_waiting='ожидается снимок',
        native_route_ok='прочитан; отряд идёт по нему',native_route_empty='нет команд',
        native_route_unavailable='чтение недоступно',native_route_overflow='более 32 команд',
        native_route_unsupported='неподдерживаемая команда',native_route_invalid='неверный снимок',native_route_stale='снимок устарел',
        native_route_stale_observed='снимок устарел (наблюдение)'},
    en={back_to_route='Back to route',tip_back_to_route='Return to the interim manual mod route settings.',native_route_preview='Native route',native_route_readonly='Read only; the mod follows this route.',
        tip_native_route_preview='Automatic observation of the main factory rally queue. Does not activate a mod route or delete/block commands.',native_route_status='Native route (preview): %s',native_route_waiting='waiting for sample',
        native_route_ok='read; the squad follows it',native_route_empty='no commands',
        native_route_unavailable='read unavailable',native_route_overflow='over 32 commands',
        native_route_unsupported='unsupported command',native_route_invalid='invalid sample',native_route_stale='sample expired',
        native_route_stale_observed='sample expired (observed)'}}
for language,values in pairs(nativeRouteText) do for key,value in pairs(values) do L[language][key]=value end end
local autoScanText={
    ru={auto_scan='Авто-скан',auto_scan_on='Авто-скан: ВКЛ',auto_scan_off='Авто-скан: ВЫКЛ',auto_scan_limit='Авто-скан: лимит',
        auto_scan_started='Авто-скан включён, бюджет записи обновлён.',auto_scan_stopped='Авто-скан выключен. Игровые приказы не изменены.',
        tip_auto_scan='По кругу читает только зарегистрированные фабрики и текущих кандидатов сбора. Изменения очереди/фазы и редкие повторы пишет в game.log (PSG_AUTO_SCAN). Не ищет юнитов на карте и не меняет приказы. Лимит 1200 снимков; повторное включение обновляет бюджет.'},
    en={auto_scan='Auto scan',auto_scan_on='Auto scan: ON',auto_scan_off='Auto scan: OFF',auto_scan_limit='Auto scan: limit',
        auto_scan_started='Auto scan enabled; logging budget reset.',auto_scan_stopped='Auto scan disabled. Game orders unchanged.',
        tip_auto_scan='Round-robin observations of registered factories and current collecting candidates only. Log queue/phase changes and infrequent heartbeats to game.log (PSG_AUTO_SCAN). No world search or orders. Limit 1200 samples; re-enable to reset the budget.'}}
for language,values in pairs(autoScanText) do for key,value in pairs(values) do L[language][key]=value end end
local compactRows={
    ru={row_range='%s–%s / %s',group_row_counts='Ф-пом.: %s · Сквады: %s',groups_previous='‹ Г',groups_next='Г ›',no_groups='Нет зарегистрированных групп',
        factory_role_short_root='осн.',factory_role_short_assistant='пом.',saved_squad_row='#%s · юн.: %s · ×%s',
        formation_short_AttackFormation='широкий',formation_short_GrowthFormation='колонна',
        tip_groups_previous='Предыдущие группы. Колесо над строкой прокручивает список.',tip_groups_next='Следующие группы. Колесо над строкой прокручивает список.'},
    en={row_range='%s–%s / %s',group_row_counts='Factories: %s · Squads: %s',groups_previous='‹ G',groups_next='G ›',no_groups='No registered groups',
        factory_role_short_root='main',factory_role_short_assistant='helper',saved_squad_row='#%s · units: %s · ×%s',
        formation_short_AttackFormation='wide',formation_short_GrowthFormation='column',
        tip_groups_previous='Previous groups. Mouse wheel over a row scrolls the list.',tip_groups_next='Next groups. Mouse wheel over a row scrolls the list.'}}
for language,values in pairs(compactRows) do for key,value in pairs(values) do L[language][key]=value end end
local productionReadiness={
    ru={editor_selection_mismatch='Выделение не соответствует группе черновика. Выберите её основную фабрику или Guard-помощника; состав не записан.',production_starting='Запрошено включение. Актуальный статус — выше.',production_stopping='Запрошено выключение. Актуальный статус — выше.',prod_waiting_plan='ожидание сохранённого состава',prod_group_paused='сбор группы приостановлен',prod_list_completed='список выполнен',
        prod_waiting_dispatch_route='состав заказан; нет маршрута отправки',prod_waiting_rally='юниты заказаны; сбор ждёт rally',
        prod_candidate_released='пауза: юнит выпал из отряда; через 30 с игрового времени мод поищет его и дозакажет недостающих',
        prod_candidate_foreign_release='ожидание учёта заказов после команды игрока',
        prod_candidate_timeout='стоп: кандидат не собрался; без повторных заказов',
        prod_rally_changed='стоп: rally изменён, кандидаты отпущены',
        tip_production_toggle='Автопроизводство: заказывает недобор текущего состава в пустую очередь основной фабрики (в красном режиме влияния — дописывает недобор в читаемую непустую очередь). Не меняет repeat, паузу и Guard; выключение не отменяет уже поставленные заказы. Неизвестный результат или потеря кандидатов по очереди/таймауту останавливают новые заказы.'},
    en={editor_selection_mismatch='Selection does not match the draft group. Select its primary factory or Guard assistant; composition was not written.',production_starting='Enable requested. See current status above.',production_stopping='Disable requested. See current status above.',prod_waiting_plan='waiting for a saved composition',prod_group_paused='group collection paused',prod_list_completed='list completed',
        prod_waiting_dispatch_route='demand covered; dispatch awaits mod route',prod_waiting_rally='demand covered; assembly awaits rally',
        prod_candidate_released='paused: a unit dropped out of the squad; in 30 s of game time the mod looks for it and orders what is missing',
        prod_candidate_foreign_release='waiting for order accounting after a player command',
        prod_candidate_timeout='stopped: candidate assembly timed out; no blind replacement',
        prod_rally_changed='stopped: rally changed, candidates released',
        tip_production_toggle='Auto production: orders the current composition deficit into an empty main-factory queue (with red influence it appends the deficit to a readable non-empty queue). Repeat, pause and Guard are unchanged; disabling keeps orders already placed. Unknown results or candidates released by queue changes/timeouts stop new orders.'}}
for language,values in pairs(productionReadiness) do for key,value in pairs(values) do L[language][key]=value end end
local rootCheckText={
    ru={fault_reason_line='Причина: %s',fault_reason_unknown='Причина ошибки не записана',
        guard_check_retired='Связь: запись фабрики отключена',guard_check_group_disabled='Связь: группа отключена',
        guard_check_root_unowned='Связь: главный завод недоступен или не принадлежит игроку',
        guard_check_factory_unowned='Связь: завод недоступен или не принадлежит игроку',
        guard_check_automatic_ineligible='Связь: автоматический помощник не подходит',
        guard_check_root_guarding='Guard: главный завод защищает другой объект',
        guard_check_helper_guard_changed='Guard: помощник больше не защищает главный завод',
        root_check_object_missing='Объект завода: отсутствует',
        root_check_dead_read_error='Завод: не удалось прочитать состояние жизни',
        root_check_dead_confirmed='Завод: подтверждено уничтожение',
        root_check_dead_unknown='Завод: неизвестный формат состояния жизни',
        root_check_owner_read_error='Армия завода: ошибка чтения',root_check_owner_unknown='Армия завода: неизвестный формат',
        root_check_owner_changed='Армия завода: владелец изменился',
        root_check_id_read_error='ID завода: ошибка чтения',root_check_id_type='ID завода: неподдерживаемый формат',
        root_check_blueprint_read_error='Blueprint завода: ошибка чтения',root_check_blueprint_type='Blueprint завода: неподдерживаемый формат',
        root_check_unknown='Проверка завода: причина неизвестна',
        root_check_waiting='Проверка не пройдена: новые приказы приостановлены',
        prod_root_check_wait='ожидание проверки завода; заявки сохранены'},
    en={fault_reason_line='Reason: %s',fault_reason_unknown='Fault reason not recorded',
        guard_check_retired='Connection: factory record retired',guard_check_group_disabled='Connection: group disabled',
        guard_check_root_unowned='Connection: root unavailable or not owned',
        guard_check_factory_unowned='Connection: factory unavailable or not owned',
        guard_check_automatic_ineligible='Connection: automatic helper is not eligible',
        guard_check_root_guarding='Guard: root is guarding another object',
        guard_check_helper_guard_changed='Guard: helper no longer guards root',
        root_check_object_missing='Factory object: missing',
        root_check_dead_read_error='Factory life state: read failed',root_check_dead_confirmed='Factory: destruction confirmed',
        root_check_dead_unknown='Factory life state: unknown format',
        root_check_owner_read_error='Factory army: read failed',root_check_owner_unknown='Factory army: unknown format',
        root_check_owner_changed='Factory army: owner changed',
        root_check_id_read_error='Factory ID: read failed',root_check_id_type='Factory ID: unsupported format',
        root_check_blueprint_read_error='Factory blueprint: read failed',root_check_blueprint_type='Factory blueprint: unsupported format',
        root_check_unknown='Factory check: reason unknown',root_check_waiting='Check failed: new orders suspended',
        prod_root_check_wait='waiting for factory check; commitments preserved'}
}
for language,values in pairs(rootCheckText) do for key,value in pairs(values) do L[language][key]=value end end
local rallySearchText={
    ru={rally_search_inactive='Поиск rally: не запущен',
        rally_search_line='Поиск rally: R=%s | %s%s',rally_search_tracked=' | учтено в круге %d/%d',
        rally_search_waiting='ждём подтверждения производства',rally_search_waiting_first_arrival='ждём первого прибытия',
        rally_search_paused='пауза',rally_search_unknown='данные неизвестны',rally_search_searching='расширение',
        rally_search_capped='предел радиуса',rally_search_found='учтённый состав в круге'},
    en={rally_search_inactive='Rally search: inactive',
        rally_search_line='Rally search: R=%s | %s%s',rally_search_tracked=' | tracked in circle %d/%d',
        rally_search_waiting='waiting for production evidence',rally_search_waiting_first_arrival='waiting for first arrival',
        rally_search_paused='paused',rally_search_unknown='data unknown',rally_search_searching='expanding',
        rally_search_capped='radius limit',rally_search_found='tracked squad in circle'}
}
for language,values in pairs(rallySearchText) do for key,value in pairs(values) do L[language][key]=value end end
local successionText={
    ru={state_waiting='ЖДЁТ ЗАВОД',step_awaiting='Ждём главный завод группы.',power_waiting='Группа ждёт завод',
        awaiting_choosing='Завод потерян: выбираем нового главного',
        awaiting_scd='Восстанавливает SCD: %s',awaiting_level='Стоит %s, не строит: %s',
        awaiting_rebuild='Ждём восстановления завода %s',awaiting_released='Главный завод занят другим приказом',
        awaiting_transferred='Главный завод сменил владельца',awaiting_gone='Главного завода нет',
        awaiting_units='в отряде: %s',
        awaiting_hint='Составы и отряд сохранены, производство ждёт. «Назначить» делает главным выделенный завод.',
        awaiting_action='Группа ждёт завод. Назначьте главный завод или удалите группу.',
        row_assign='Назначить',row_remove='Удалить',row_remove_sure='Точно?',
        tip_row_assign='Делает выделенный завод главным в этой группе. Он должен строить все юниты её составов.',
        tip_row_remove='Удаляет группу из мода. Приказы заводов и юнитов не меняются. Нажмите два раза.',
        assigned='Завод назначен главным в группе %s.',assign_not_needed='У группы уже есть главный завод.',
        assign_upgrading='Завод улучшается. Назначьте его после улучшения.',
        assign_cannot_build='Этот завод не строит нужный юнит: %s.',
        factory_already_registered='Завод уже состоит в другой группе.',
        prod_awaiting_factory='ждём главный завод группы',
        plan_not_buildable='Главный завод группы не строит: %s.',
        template_hidden='Скрыто шаблонов: %s, этот завод их не строит.',
        template_none_fits='Нет шаблонов, которые строит этот завод.',
        map_mode='Карта',map_mode_selected='Карта: завод',map_mode_always='Карта: всегда',map_mode_never='Карта: скрыта',
        map_mode_hint_selected='Точки, места и круг видны, пока выделен завод.',
        map_mode_hint_always='Точки всех групп видны всегда, места и маршрут — у открытой группы.',
        map_mode_hint_never='На карте мод ничего не рисует.',
        route_visibility='Отображение пути',
        route_visibility_route_selected='Отображение пути: при выделении',
        route_visibility_route_all='Отображение пути: все',
        route_visibility_route_own='Отображение пути: свои',
        route_visibility_route_never='Отображение пути: скрыть',
        route_visibility_hint_route_selected='Показывать маршруты только при выделении завода, группы или траектории.',
        route_visibility_hint_route_all='Показывать все свои и разрешённые к показу союзные патрули и траектории.',
        route_visibility_hint_route_own='Показывать только свои патрули и траектории, без маршрутов союзников.',
        route_visibility_hint_route_never='Скрывать патрули и траектории; активная зона рисования остаётся видимой.',
        tip_route_visibility='Один контроль вместо двух маленьких переключателей. Четыре состояния: при выделении, все, свои, скрыть. Публикация маршрутов союзников по-прежнему требует их явного разрешения.',
        tip_map_mode='Что рисовать на карте: при выделенном заводе → всегда → никогда. Точка сбора и её номер группы, круг подхвата юнитов, места отряда, маршрут. Точки сбора союзников — цветом их армии. Настройка только этого экрана, на игру не влияет.',
        command_waiting='Команда отправлена, ждём ответа игры.',command_name='команда',command_open='открыть группу',
        command_timeout='Нет ответа игры за 5 секунд: «%s». Пауза или задержка сети; команда ещё может выполниться.',
        group_slot='Группа',group_assign='Назначить завод',group_remove='Удалить группу'},
    en={state_waiting='WAITS FOR FACTORY',step_awaiting='Waiting for the main factory.',power_waiting='Group waits for a factory',
        awaiting_choosing='Factory lost: choosing the new main one',
        awaiting_scd='SCD is restoring it: %s',awaiting_level='%s stands there, cannot build: %s',
        awaiting_rebuild='Waiting for the %s factory',awaiting_released='The main factory has another order',
        awaiting_transferred='The main factory changed its owner',awaiting_gone='No main factory',
        awaiting_units='squad: %s',
        awaiting_hint='Plans and squad are kept, production waits. "Assign" makes the selected factory the main one.',
        awaiting_action='The group waits for a factory. Assign a main factory or remove the group.',
        row_assign='Assign',row_remove='Remove',row_remove_sure='Sure?',
        tip_row_assign='Makes the selected factory the main one of this group. It must build every unit of its plans.',
        tip_row_remove='Removes the group from the mod. Factory and unit orders do not change. Press twice.',
        assigned='The factory is now the main one of group %s.',assign_not_needed='The group already has a main factory.',
        assign_upgrading='The factory is upgrading. Assign it afterwards.',
        assign_cannot_build='This factory cannot build a required unit: %s.',
        factory_already_registered='The factory already belongs to another group.',
        prod_awaiting_factory='waiting for the main factory',
        plan_not_buildable='The main factory of the group cannot build: %s.',
        template_hidden='Hidden templates: %s, this factory cannot build them.',
        template_none_fits='No templates this factory can build.',
        map_mode='Map',map_mode_selected='Map: factory',map_mode_always='Map: always',map_mode_never='Map: off',
        map_mode_hint_selected='Points, places and the circle are shown while a factory is selected.',
        map_mode_hint_always='Points of every group are always shown; places and route belong to the open group.',
        map_mode_hint_never='The mod draws nothing on the map.',
        route_visibility='Route visibility',
        route_visibility_route_selected='Route visibility: on selection',
        route_visibility_route_all='Route visibility: all',
        route_visibility_route_own='Route visibility: own',
        route_visibility_route_never='Route visibility: hidden',
        route_visibility_hint_route_selected='Show routes only while a factory, group, or trajectory is selected.',
        route_visibility_hint_route_all='Show all own routes and allied routes whose publishers explicitly allowed them.',
        route_visibility_hint_route_own='Show only own patrols and trajectories, without allied routes.',
        route_visibility_hint_route_never='Hide patrols and trajectories; an actively drawn zone remains visible.',
        tip_route_visibility='One control replaces the two small switches: on selection, all, own, or hidden. Allied route publication still requires explicit consent.',
        tip_map_mode='What to draw on the map: with a factory selected → always → never. Rally point with its group number, pick-up circle, squad places, route. Rally points of allies are in their army colour. This screen only, the game is not affected.',
        command_waiting='The command is sent, waiting for the game.',command_name='command',command_open='open the group',
        command_timeout='No answer from the game in 5 seconds: "%s". Pause or network delay; the command may still run.',
        group_slot='Group',group_assign='Assign factory',group_remove='Remove group'}
}
for language,values in pairs(successionText) do for key,value in pairs(values) do L[language][key]=value end end
-- v132: squads by the levels the main factory has.
local tierText={
    ru={fill_filled='Нет %s: места заняты другими юнитами сквада.',fill_skipped='Сквад #%s пропущен: нет %s.',
        fill_wait='Ни один сквад сейчас не собрать: нет %s. Начнём сами, когда завод сможет.',fill_row_wait='Нужен %s',
        prod_tier_wait='ни один сквад сейчас не собрать',prod_choosing_main='смотрим, какой завод группы строит больше',
        unit_future='завод ещё не строит, можно запланировать',
        plan_not_buildable='Завод группы не построит это и после улучшения: %s.',
        assign_cannot_build='Из составов группы этот завод не соберёт ни одного: нет %s.',
        tip_row_assign='Делает выделенный завод главным в этой группе. Он должен собрать хотя бы один её сквад.',
        tip_unit_slot='ЛКМ добавляет одного юнита в выбранный состав, ПКМ убирает одного. Shift+ЛКМ — 5 штук, Shift+ПКМ — убрать 5. Число поверх иконки — количество в черновике. Жёлтых юнитов завод пока не строит: их можно запланировать заранее, но до улучшения завода места займут другие юниты сквада.'},
    en={fill_filled='No %s: other units of the squad take the places.',fill_skipped='Squad #%s skipped: no %s.',
        fill_wait='No squad can be made now: no %s. Starts by itself when the factory can.',fill_row_wait='Needs %s',
        prod_tier_wait='no squad can be made now',prod_choosing_main='checking which factory of the group builds more',
        unit_future='not built by this factory yet, can be planned',
        plan_not_buildable='The factory of the group will not build this even after upgrades: %s.',
        assign_cannot_build='This factory cannot make any squad of the group: no %s.',
        tip_row_assign='Makes the selected factory the main one of this group. It must be able to make at least one of its squads.',
        tip_unit_slot='Left-click adds one unit to this draft, right-click removes one. Shift+LMB adds 5, Shift+RMB removes 5. The icon count is the draft quantity. The factory cannot build yellow units yet: plan them ahead; until the upgrade other units of the squad take their places.'}
}
for language,values in pairs(tierText) do for key,value in pairs(values) do L[language][key]=value end end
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
    if (message.key=='assign_cannot_build' or message.key=='plan_not_buildable') and rawget(_G,'__blueprints') then
        local bp=__blueprints[args[1]]
        local name=type(bp)=='table' and (bp.Description or type(bp.General)=='table' and bp.General.UnitName)
        if type(name)=='string' and LOC then args[1]=LOC(name) end
    end
    if message.key=='point_set' then args[1]=L.Text(args[1],nil,language) end
    -- v185: a group is named, not numbered, in every message the player reads.
    if message.key=='opened' or message.key=='configured_many' or message.key=='assigned' then args[1]=L.GroupName(args[1],language) end
    -- v176: the assignment that turned the army switch on says so, instead of
    -- the plain "saved" (game_28340317: the switch stayed off all game).
    if message.key=='trajectory_ok' and type(message.args)=='table'
        and message.args.switchedOn==true then
        return L.Text('trajectory_assigned_on',nil,language)
    end
    -- v175: a trajectory refusal names its reason as a key, not a positional
    -- argument; a reason with its own text is shown instead of "see game.log".
    if message.key=='trajectory_invalid' and type(message.args)=='table'
        and type(message.args.reason)=='string' then
        local key='trajectory_invalid_'..message.args.reason
        local code=string.lower(tostring(language or 'us'))
        local dictionary=code=='ru' and L.ru or L.en
        if dictionary[key] or L.en[key] then return L.Text(key,nil,language) end
    end
    return L.Text(message.key,args,language)
end
function L.Summary(s,language)
    local function T(k,a) return L.Text(k,a,language) end
    local lines={T(s.step or 'step_configure')}
    if s.id then
        table.insert(lines,T('group',{L.GroupName(s.id,language),T('state_' .. s.state)}))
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
L.ru.retry_safe_save='Группа обновилась, состав не изменился. Нажмите «Сохранить» ещё раз.'
L.en.retry_safe_save='Group updated; the saved composition is unchanged. Press Save again.'

L.ru.plan_card='Состав сквада'
L.en.plan_card='Squad composition'
L.ru.tip_plan_card='Колесо: список сквадов. Shift и колесо: остальные типы юнитов в карточке.'
L.en.tip_plan_card='Wheel: scroll squads. Shift and wheel: more unit types in each card.'

L.ru.select_factory='Не выделен завод'; L.en.select_factory='No factory selected'
L.ru.select_group_factory='Выберите завод этой группы.'; L.en.select_group_factory='Select a factory in this group.'

L.ru.idle_retry_toggle='Повтор Move'; L.en.idle_retry_toggle='Retry Move'
L.ru.idle_retry_on='Повтор Move: ВКЛ'; L.en.idle_retry_on='Retry Move: ON'
L.ru.idle_retry_off='Повтор Move: ВЫКЛ'; L.en.idle_retry_off='Retry Move: OFF'
L.ru.idle_retry_confirm='Повтор Move может отменить Stop; застрявшего могут исключить и отправить неполный сквад. Нажмите ещё раз.'
L.en.idle_retry_confirm='Retry Move may override Stop; a stuck unit may be excluded and an incomplete squad sent. Press again.'
L.ru.idle_retry_enabled='Повтор Move включён для этой группы; ручной Stop может быть неоднозначен.'
L.en.idle_retry_enabled='Retry Move enabled for this group; manual Stop can be ambiguous.'
L.ru.idle_retry_disabled='Повтор Move выключен; уже выданные приказы не отменяются.'
L.en.idle_retry_disabled='Retry Move disabled; already issued orders are unchanged.'
L.ru.tip_idle_retry_toggle='Повтор Move, включён по умолчанию: юнит с пустой очередью около фабрики или на подходе к ралли снова едет к своему месту. Ручной Stop неотличим от сбоя. Эвристика застревания может исключить юнита и отправить неполный отряд; лишние юниты с пустой очередью входят в следующий отряд.'
L.en.tip_idle_retry_toggle='Repeated Move, on by default: a unit with an empty queue near the factory or on its way to the rally is sent to its place again. A manual Stop looks like a failure. The stuck heuristic may exclude it and send an incomplete squad; spare units with an empty queue join the next squad.'

-- v91: the three run switches are duplicated on the squad editor page, where
-- they need short labels; long names and explanations live in the tooltips.
L.ru.run_power='Автосбор отрядов'
L.en.run_power='Squad auto-dispatch'
L.ru.run_power_on='Автосбор: ВКЛ'
L.en.run_power_on='Auto-dispatch: ON'
L.ru.run_power_off='Автосбор: ВЫКЛ'
L.en.run_power_off='Auto-dispatch: OFF'
L.ru.run_production='Сбор отряда'
L.en.run_production='AutoSquad'
L.ru.run_production_on='Сбор: ВКЛ'
L.en.run_production_on='AutoSquad: ON'
L.ru.run_production_off='Сбор: ВЫКЛ'
L.en.run_production_off='AutoSquad: OFF'
L.ru.run_move='Move-приказ'
L.en.run_move='Move order'
L.ru.run_move_on='Move: ВКЛ'
L.en.run_move_on='Move: ON'
L.ru.run_move_off='Move: ВЫКЛ'
L.en.run_move_off='Move: OFF'
L.ru.tip_run_power='Автосбор отрядов: включает и приостанавливает отправку собранных отрядов выбранной фабрики. Производство и повторы не меняются.'
L.en.tip_run_power='Squad auto-dispatch: start or pause dispatch of assembled squads for the selected factory. Production and repeats are unchanged.'
L.ru.tip_run_production='Автопроизводство: заказывает недобор текущего состава в пустую очередь основной фабрики (в красном режиме влияния — дописывает недобор в читаемую непустую очередь). Не меняет repeat, паузу и Guard; выключение не отменяет уже поставленные заказы. Неизвестный результат или потеря кандидатов по очереди/таймауту останавливают новые заказы.'
L.en.tip_run_production='Auto production: orders the current composition deficit into an empty main-factory queue (with red influence it appends the deficit to a readable non-empty queue). Repeat, pause and Guard are unchanged; disabling keeps orders already placed. Unknown results or candidates released by queue changes/timeouts stop new orders.'
L.ru.tip_run_move='Повтор Move, включён по умолчанию: юнит с пустой очередью около фабрики или на подходе к ралли снова едет к своему месту. Ручной Stop неотличим от сбоя. Эвристика застревания может исключить юнита и отправить неполный отряд.'
L.en.tip_run_move='Repeated Move, on by default: a unit with an empty queue near the factory or on its way to the rally is sent to its place again. A manual Stop looks like a failure. The stuck heuristic may exclude it and send an incomplete squad.'

L.ru.run_cycle='Зациклить'
L.en.run_cycle='Repeat'
L.ru.run_cycle_on='Зациклить: ВКЛ'
L.en.run_cycle_on='Repeat: ON'
L.ru.run_cycle_off='Зациклить: ВЫКЛ'
L.en.run_cycle_off='Repeat: OFF'
L.ru.tip_run_cycle='Зациклить: после отправки отряда очередь снова ставит тот же состав. Такой же переключатель, как остальные.'
L.en.tip_run_cycle='Repeat: after a squad departs the same list is queued again. A switch like the others.'

-- v95: the groups page is 344 wide, so its three switches use one word each.
L.ru.run_production_short='Сбор отряда'
L.en.run_production_short='AutoSquad'
L.ru.run_move_short='Move'
L.en.run_move_short='Move'
L.ru.run_cycle_short='Зациклить'
L.en.run_cycle_short='Repeat'

-- v105: one army-wide influence mode, cycled green -> yellow -> red -> green.
L.ru.influence_toggle='Влияние'; L.en.influence_toggle='Influence'
L.ru.influence_short='Влияние'; L.en.influence_short='Influence'
L.ru.influence_label_green='Зелёный'; L.en.influence_label_green='Green'
L.ru.influence_label_yellow='Жёлтый'; L.en.influence_label_yellow='Yellow'
L.ru.influence_label_red='Красный'; L.en.influence_label_red='Red'
L.ru.influence_label_green_short='Зелёный'; L.en.influence_label_green_short='Green'
L.ru.influence_label_yellow_short='Жёлтый'; L.en.influence_label_yellow_short='Yellow'
L.ru.influence_label_red_short='Красный'; L.en.influence_label_red_short='Red'
L.ru.influence_green='Зелёный режим: базовые правила, внешние приказы не перезаписываются.'
L.en.influence_green='Green influence: base rules; foreign orders are not overwritten.'
L.ru.influence_yellow='Жёлтый режим: найденные юниты резервируются на следующий сквад и повторно проверяются у rally; производственные блокировки сохранены.'
L.en.influence_yellow='Yellow influence: found units are reserved for the next squad and rechecked at rally; production safeguards remain.'
L.ru.influence_red='Красный режим: повторная проверка и дозаказ дефицита поверх сохранённой очереди. Пауза, repeat и неизвестная история не сбрасываются.'
L.en.influence_red='Red influence: recheck and deficit-only append over the preserved queue. Pause, repeat and unknown history are not reset.'
L.ru.influence_revision_conflict='Режим влияния изменился. Обновите панель и нажмите ещё раз.'
L.en.influence_revision_conflict='Influence mode changed. Refresh the panel and press again.'
L.ru.invalid_influence='Неизвестный режим влияния.'; L.en.invalid_influence='Unknown influence mode.'
L.ru.tip_influence_toggle='Влияние, одно на всю армию: зелёный → жёлтый → красный → зелёный. Зелёный — базовые правила. Жёлтый дополнительно резервирует своих юнитов на следующий отряд и повторно проверяет их очереди у ралли. Красный дополнительно читает непустую очередь фабрики и дописывает только недобор, не очищая ваши приказы; паузу, repeat, неизвестный результат и защитные блокировки не сбрасывает. Влияние решает, что моду разрешено заказывать и подхватывать при сборке; судьбу уже учтённого юнита после вашего приказа решает «Контроль».'
L.en.tip_influence_toggle='Influence, one setting for the whole army: green → yellow → red → green. Green keeps the base rules. Yellow also reserves your units for the next squad and rechecks their queues at the rally. Red also reads a non-empty factory queue and appends only the deficit without clearing your orders; pause, repeat, unknown results and protective latches are kept. Influence decides what the mod may order and claim while assembling; the fate of an already tracked unit after your order is decided by Control.'

-- v138: the Control switch. Green (lit) = the mod takes tracked units back from
-- any situation; red = it leaves them to the player and engine, releases them
-- from the squad and adopts them again once they stand idle at the rally.
L.ru.control_toggle='Контроль'; L.en.control_toggle='Control'
L.ru.control_short='Контроль'; L.en.control_short='Control'
L.ru.control_starting='Контроль включается…'; L.en.control_starting='Turning control on…'
L.ru.control_stopping='Контроль выключается…'; L.en.control_stopping='Turning control off…'
L.ru.control_on='Контроль ВКЛ: учтённый юнит забирается в отряд из любой ситуации, и отряд получает штатный патруль.'
L.en.control_on='Control ON: a tracked unit is taken back into the squad from any situation, and the squad receives the standard patrol.'
L.ru.control_off='Контроль ВЫКЛ: мод не перезаписывает приказы игрока и движка. Юнит, снятый по приказу, будет принят обратно, когда снова встанет без приказов у ралли.'
L.en.control_off='Control OFF: the mod does not overwrite player or engine orders. A unit released by an order is adopted again once it stands idle at the rally.'
L.ru.control_revision_conflict='Режим контроля изменился. Обновите панель и нажмите ещё раз.'
L.en.control_revision_conflict='Control mode changed. Refresh the panel and press again.'
L.ru.invalid_control='Неизвестное значение контроля.'; L.en.invalid_control='Unknown control value.'
L.ru.tip_control_toggle='Контроль, одно на всю армию. ВКЛ (зелёный): учтённый юнит забирается из любой ситуации — атака, мув, стоп, патруль; его очередь очищается, он возвращается на своё место, и после сбора отряд получает штатный патруль. Пока враг в радиусе, движок снова отдаёт автоатаку, а мод снова её снимает — юнит может дёргаться. ВЫКЛ (красный): приказы игрока и движка не перезаписываются, юнит снимается с учёта, а снятый по приказу принимается обратно, когда снова стоит без приказов у ралли. Производство и составы не меняет; в красном режиме влияния ВКЛ всё равно забирает юнита, которому вы отдали приказ.'
L.en.tip_control_toggle='Control, one setting for the whole army. ON (green): a tracked unit is taken back from any situation — attack, move, stop, patrol; its queue is cleared, it returns to its place, and after assembly the squad receives the standard patrol. While an enemy is in range the engine issues the attack again and the mod clears it again, so the unit may jerk. OFF (red): player and engine orders are not overwritten; the unit leaves tracking, and one released by an order is adopted again once it stands idle at the rally. It changes neither production nor compositions; with red influence, ON still takes back a unit you ordered.'
L.ru.repeat_unknown='Repeat фабрики не подтверждён; заказ не выдан.'; L.en.repeat_unknown='Factory repeat is unverified; no order issued.'
L.ru.pause_unknown='Пауза фабрики не прочитана; заказ не выдан.'; L.en.pause_unknown='Factory pause is unreadable; no order issued.'
L.ru.influence_recovering='Плавное восстановление влияния; ожидание проверяемого состояния.'; L.en.influence_recovering='Staged influence recovery; waiting for verified state.'
L.ru.influence_reserve_waiting='Резерв ожидает проверки очереди/rally: %d. Приказы не очищаются.'; L.en.influence_reserve_waiting='Reserve waiting for queue/rally verification: %d. Orders are not cleared.'
-- v115: three statuses the runtime sets were rendered as a raw key.
L.ru.prod_influence_recovering='плавное восстановление влияния; ожидание проверяемого состояния'
L.en.prod_influence_recovering='staged influence recovery; waiting for verified state'
L.ru.prod_issued_no_handle='заявка отправлена без дескриптора; учёт по стартам'
L.en.prod_issued_no_handle='request issued without a handle; accounted from build starts'
L.ru.prod_pause_unknown='пауза фабрики не прочитана; заказ не выдан'
L.en.prod_pause_unknown='factory pause unreadable; no order issued'
L.ru.prod_unresolved='есть неразрешённая заявка; новые заказы остановлены'
L.en.prod_unresolved='unresolved request exists; new orders stopped'

-- v136: route visibility is opt-in on both sides. The two switches live on the
-- Fabric Manager page; their labels are deliberately short for the narrow UI.
L.ru.share_routes='Свой путь'; L.en.share_routes='My route'
L.ru.share_routes_on='Мой: вкл'; L.en.share_routes_on='Mine: on'
L.ru.share_routes_off='Мой: выкл'; L.en.share_routes_off='Mine: off'
L.ru.ally_routes='Чужие пути'; L.en.ally_routes='Ally routes'
L.ru.ally_routes_on='Союзы: вкл'; L.en.ally_routes_on='Allies: on'
L.ru.ally_routes_off='Союзы: выкл'; L.en.ally_routes_off='Allies: off'
L.ru.tip_share_routes='Публиковать мои маршруты союзникам, которые включили показ чужих путей. По умолчанию выключено. Не меняет приказы, производство или маршрут фабрики.'
L.en.tip_share_routes='Share my routes with allies who enabled ally route viewing. Off by default. Does not change orders, production, or the factory route.'
L.ru.tip_ally_routes='Показывать маршруты только тех союзников, которые сами включили публикацию. Точки ралли союзников остаются видимыми по старому правилу.'
L.en.tip_ally_routes='Show routes only from allies who explicitly shared them. Ally rally points keep the existing visibility rule.'
L.ru.route_share_on='Мои маршруты разрешены к показу союзникам.'; L.en.route_share_on='My routes may now be shown to allies.'
L.ru.route_share_off='Публикация моих маршрутов выключена.'; L.en.route_share_off='Sharing my routes is off.'
L.ru.ally_routes_on_hint='Показываю маршруты союзников, которые разрешили их публикацию.'; L.en.ally_routes_on_hint='Showing routes from allies who shared them.'
L.ru.ally_routes_off_hint='Показ чужих маршрутов выключен; точки ралли остаются.'; L.en.ally_routes_off_hint='Ally route viewing is off; rally points remain.'

-- v143: the Trajectory tab. The page speaks to the sim model
-- (lua/trajectory.lua) and never issues an order; the hint says so, because the
-- rest of the mod is about orders and the difference matters.
L.ru.trajectory_tab='Траектория'; L.en.trajectory_tab='Trajectory'
L.ru.trajectory='Траектория'; L.en.trajectory='Trajectory'
L.ru.trajectory_toggle='Траектория'; L.en.trajectory_toggle='Trajectory'
L.ru.tip_trajectory='Вкладка «Траектория»: свои точки на карте, режимы «Точная группа» и «Чередование», фильтр по воздуху/морю/земле и строгая проверка проходимости. Пока хранит настройки и не выдаёт приказов: маршрут — следующий шаг.'
L.en.tip_trajectory='The Trajectory tab: your own points on the map, the precise-group and alternation modes, an air/sea/land filter and a strict passability check. For now it keeps settings and issues no orders: the route itself is the next step.'
L.ru.trajectory_on='Траектория ВКЛ'; L.en.trajectory_on='Trajectory ON'
L.ru.trajectory_off='Траектория ВЫКЛ'; L.en.trajectory_off='Trajectory OFF'
L.ru.trajectory_add='Создать'; L.en.trajectory_add='Create'
L.ru.trajectory_delete='Удалить'; L.en.trajectory_delete='Delete'
L.ru.trajectory_delete_sure='Нажмите ещё раз, чтобы удалить траекторию.'; L.en.trajectory_delete_sure='Press again to delete the trajectory.'
L.ru.trajectory_prev='<'; L.en.trajectory_prev='<'
L.ru.trajectory_next='>'; L.en.trajectory_next='>'
L.ru.trajectory_none='Траекторий нет.'; L.en.trajectory_none='No trajectories yet.'
L.ru.trajectory_row='Траектория %s | точек %s | %s'; L.en.trajectory_row='Trajectory %s | points %s | %s'
L.ru.trajectory_mode='Режим'; L.en.trajectory_mode='Mode'
L.ru.trajectory_mode_precise='Точная группа'; L.en.trajectory_mode_precise='Precise group'
L.ru.trajectory_mode_alternate='Чередование'; L.en.trajectory_mode_alternate='Alternation'
L.ru.trajectory_link='Соединить'; L.en.trajectory_link='Join'
L.ru.trajectory_unlink='Разъединить'; L.en.trajectory_unlink='Split'
L.ru.trajectory_link_none='Нет второй траектории в режиме «Чередование».'; L.en.trajectory_link_none='No second trajectory in alternation mode.'
L.ru.trajectory_air_on='Воздух: вкл'; L.en.trajectory_air_on='Air: on'
L.ru.trajectory_air_off='Воздух: выкл'; L.en.trajectory_air_off='Air: off'
L.ru.trajectory_water_short='вода, «Море» выкл'
L.en.trajectory_water_short='water, Sea off'
L.ru.trajectory_water_warning='Траектория идёт по воде, а «Море» выключено: наземные юниты не пройдут мокрые точки, морские не берутся. Включите «Море», если по этому пути должны идти корабли.'
L.en.trajectory_water_warning='The trajectory crosses water while Sea is off: ground units cannot walk wet points and naval units are not taken. Turn Sea on if ships should walk this route.'
L.ru.trajectory_sea_on='Море: вкл'; L.en.trajectory_sea_on='Sea: on'
L.ru.trajectory_sea_off='Море: выкл'; L.en.trajectory_sea_off='Sea: off'
L.ru.trajectory_land_on='Земля: вкл'; L.en.trajectory_land_on='Land: on'
L.ru.trajectory_land_off='Земля: выкл'; L.en.trajectory_land_off='Land: off'
L.ru.trajectory_sub_points='Точки'; L.en.trajectory_sub_points='Points'
L.ru.trajectory_sub_groups='Назначены'; L.en.trajectory_sub_groups='Assigned'
L.ru.trajectory_no_points='Точек нет.'; L.en.trajectory_no_points='No points yet.'
L.ru.trajectory_point_row='Точка %s: x=%s, z=%s'; L.en.trajectory_point_row='Point %s: x=%s, z=%s'
L.ru.trajectory_group_row='Группа %s'; L.en.trajectory_group_row='Group %s'
L.ru.trajectory_groups_none='Траекторий нет: назначать группы некуда.'; L.en.trajectory_groups_none='No trajectories yet: nothing to assign groups to.'
L.ru.trajectory_hint='Move, Attack и Patrol задают тип точки пути сквада; группы назначаются траектории во вкладке «Назначены».'; L.en.trajectory_hint='Move, Attack and Patrol set the waypoint type for the squad path; groups are assigned to the trajectory on the Assigned tab.'
L.ru.trajectory_point_list='Список точек'; L.en.trajectory_point_list='Point list'
L.ru.trajectory_group_list='Список групп'; L.en.trajectory_group_list='Group list'
L.ru.trajectory_assign='Назначить'; L.en.trajectory_assign='Assign'
L.ru.trajectory_unassign='Снять'; L.en.trajectory_unassign='Unassign'
L.ru.tip_trajectory_assign='Назначить выбранной траектории группу, отмеченную в списке слева (её заводы показаны в колонке слева от панели). Если группа уже назначена, кнопка снимает назначение.'
L.en.tip_trajectory_assign='Assign the group chosen in the list on the left to the selected trajectory (its factories fill the column left of the panel). If the group is already assigned, the button removes the assignment.'
L.ru.trajectory_ok='Траектория сохранена.'; L.en.trajectory_ok='Trajectory saved.'
L.ru.trajectory_assigned_on='Группа назначена; траектории этой армии включены.'
L.ru.trajectory_points_queued='Точек в очереди: %s. Ставятся по одной, по мере ответов.'
L.en.trajectory_points_queued='Points queued: %s. They are placed one per response.'
L.en.trajectory_assigned_on='Group assigned; this army\'s trajectories are now on.'
L.ru.trajectory_invalid='Действие с траекторией отклонено. Причина в game.log.'; L.en.trajectory_invalid='The trajectory action was refused. The reason is in game.log.'
L.ru.trajectory_invalid_empty='Включать нечего: сначала создайте траекторию.'; L.en.trajectory_invalid_empty='Nothing to turn on: create a trajectory first.'
L.ru.trajectory_revision_conflict='Траектория изменилась. Обновите панель и нажмите ещё раз.'; L.en.trajectory_revision_conflict='The trajectory changed. Refresh the panel and press again.'
L.ru.trajectory_link_invalid='Соединять можно только две траектории в режиме «Чередование».'; L.en.trajectory_link_invalid='Only two trajectories in alternation mode can be joined.'
L.ru.trajectory_link_chain='Цепочка из трёх траекторий не поддерживается.'; L.en.trajectory_link_chain='A chain of three trajectories is not supported.'
L.ru.tip_trajectory_toggle='Включает траектории этой армии. Пока выключено, точки и настройки хранятся, но ничего не делают. Назначение группы включает автоматически. Приказов не выдаёт.'
L.en.tip_trajectory_toggle='Turns this army\'s trajectories on. While off, points and settings are kept but do nothing. Assigning a group turns it on by itself. Issues no orders.'
L.ru.tip_trajectory_add='Создать новую траекторию. Точек пока нет: они ставятся на карте следующим шагом.'
L.en.tip_trajectory_add='Create a new trajectory. It has no points yet: placing them on the map is the next step.'
L.ru.tip_trajectory_delete='Удалить выбранную траекторию. Нужно нажать дважды подряд: удаление необратимо.'
L.en.tip_trajectory_delete='Delete the selected trajectory. Two presses in a row are required: deleting cannot be undone.'
L.ru.tip_trajectory_prev='Предыдущая траектория в списке.'; L.en.tip_trajectory_prev='Previous trajectory in the list.'
L.ru.tip_trajectory_next='Следующая траектория в списке.'; L.en.tip_trajectory_next='Next trajectory in the list.'
L.ru.tip_trajectory_mode='Режим выбранной траектории. «Точная группа»: назначенные группы идут только по траектории. «Чередование»: сквады чередуются между своим ралли и траекторией.'
L.en.tip_trajectory_mode='Mode of the selected trajectory. Precise group: assigned groups follow the trajectory only. Alternation: squads alternate between their own rally and the trajectory.'
L.ru.tip_trajectory_link='Соединение двух траекторий в режиме «Чередование»: сквады чередуются между ними. Ещё раз — разъединить. Цепочки из трёх не поддерживаются.'
L.en.tip_trajectory_link='Joins two alternate trajectories: squads alternate between them. Press again to split. Chains of three are not supported.'
L.ru.tip_trajectory_air='Брать ли воздушные юниты: они летают над любой точкой. Выключенный тип не берётся вообще.'
L.en.tip_trajectory_air='Whether air units are taken: they fly over any point. A disabled type is never taken.'
L.ru.tip_trajectory_sea='Брать ли морские юниты: каждая точка должна быть на воде, иначе траектория их не берёт.'
L.en.tip_trajectory_sea='Whether naval units are taken: every point must be on water, otherwise the trajectory refuses them.'
L.ru.tip_trajectory_land='Брать ли наземные юниты: каждая точка должна быть на земле, берег считается водой. Амфибии и ховеры проходят и там, и там.'
L.en.tip_trajectory_land='Whether land units are taken: every point must be on dry ground, the shoreline counts as water. Amphibious units and hovers cross both.'
L.ru.tip_trajectory_sub_points='Показать точки выбранной траектории в порядке игрока, без сортировки.'; L.en.tip_trajectory_sub_points='Show the points of the selected trajectory in the player order, never sorted.'
L.ru.tip_trajectory_sub_groups='Все группы заводов армии: [x] — назначена этой траектории, [ ] — нет; здесь группу назначают и снимают.'; L.en.tip_trajectory_sub_groups='Every factory group of the army: [x] is assigned to this trajectory, [ ] is not; groups are assigned and unassigned here.'
L.ru.tip_trajectory_point_list='Точки выбранной траектории: порядок обхода — порядок создания, затем по кругу. Точку можно перетащить мышью по карте.'; L.en.tip_trajectory_point_list='Points of the selected trajectory: the order of travel is the order they were made, then it cycles. A point can be dragged with the mouse on the map.'
L.ru.tip_trajectory_group_list='Все группы заводов: [x] — назначена выбранной траектории, [ ] — свободна, в скобках — другая траектория, по которой группа идёт. Клик по строке выбирает группу для кнопки справа и показывает её заводы в колонке слева от панели.'
L.en.tip_trajectory_group_list='Every factory group: [x] is assigned to the selected trajectory, [ ] is free, brackets name another trajectory the group follows. Click a row to choose the group for the button on the right and to see its factories in the column left of the panel.'
-- v144: placing a point on the map. The click is the mod's own (the native
-- command mode only supplies the patrol cursor), so the notice says what to do
-- and how to cancel.
L.ru.trajectory_point='Точка'; L.en.trajectory_point='Point'
L.ru.trajectory_move='Move'; L.en.trajectory_move='Move'
L.ru.trajectory_attack='Attack'; L.en.trajectory_attack='Attack'
L.ru.trajectory_patrol='Patrol'; L.en.trajectory_patrol='Patrol'
L.ru.trajectory_waypoint_move='Move'; L.en.trajectory_waypoint_move='Move'
L.ru.trajectory_waypoint_attack='Attack'; L.en.trajectory_waypoint_attack='Attack'
L.ru.trajectory_waypoint_patrol='Patrol'; L.en.trajectory_waypoint_patrol='Patrol'
L.ru.trajectory_sub_points_short='Точки'; L.en.trajectory_sub_points_short='Points'
L.ru.trajectory_sub_groups_short='Назначены'; L.en.trajectory_sub_groups_short='Assigned'
L.ru.trajectory_waypoint_armed='Кликните по карте: %s, точка %s. Shift — ещё одна точка; ПКМ или ESC — отмена.'
L.en.trajectory_waypoint_armed='Click the map: %s, point %s. Shift adds another point; right click or Esc cancels.'
L.ru.tip_trajectory_move='Добавить move-точку пути сквада. Юнит не привязывается; Shift позволяет поставить несколько точек подряд.'
L.en.tip_trajectory_move='Add a move waypoint to the squad path. No unit is pinned; Shift adds several points in a row.'
L.ru.tip_trajectory_attack='Добавить attack-точку пути. Если под курсором вражеский юнит, точка получит его как цель; иначе это attack по земле. Alt+click по карте остаётся штатной атакой.'
L.en.tip_trajectory_attack='Add an attack waypoint. An enemy under the cursor becomes its target; otherwise it is a ground attack. Alt+click on the map remains the native attack order.'
L.ru.tip_trajectory_patrol='Добавить patrol-точку пути сквада. Юнит не привязывается; Shift позволяет поставить несколько точек подряд.'
L.en.tip_trajectory_patrol='Add a patrol waypoint to the squad path. No unit is pinned; Shift adds several points in a row.'
L.ru.trajectory_point_remove='Убрать точку'; L.en.trajectory_point_remove='Remove point'
L.ru.trajectory_point_remove_sure='Нажмите ещё раз, чтобы убрать последнюю точку.'; L.en.trajectory_point_remove_sure='Press again to remove the last point.'
L.ru.trajectory_point_armed='Кликните по карте: точка %s. ПКМ или ESC — отмена.'; L.en.trajectory_point_armed='Click on the map: point %s. Right click or Esc cancels.'
L.ru.tip_trajectory_point='Поставить следующую точку траектории кликом по карте, как нативный патруль: курсор патруля, правый клик или ESC — отмена. Приказ при этом не выдаётся. Точка, где пройти нельзя, сохранится, но юнитов по ней траектория не возьмёт.'
L.en.tip_trajectory_point='Place the next trajectory point by clicking the map, like a native patrol: patrol cursor, right click or Esc cancels. No order is issued. A point that cannot be walked is still saved, but the trajectory takes no unit through it.'
L.ru.tip_trajectory_point_remove='Убрать последнюю точку траектории. Нужно нажать дважды подряд; порядок остальных точек не меняется.'
L.en.tip_trajectory_point_remove='Remove the last point of the trajectory. Two presses in a row are required; the order of the remaining points does not change.'

-- v145: dragging a placed point. The grab is in screen space, so it works at
-- any zoom; the release sends the move with the point's number and revision.
L.ru.trajectory_point_drag='Точка %s взята: тяните и отпустите. ПКМ — отмена.'; L.en.trajectory_point_drag='Point %s grabbed: drag and release. Right click cancels.'

-- v148: why a point stops the squad. The row keeps the point first and the reason
-- second, so the player sees where to fix it.
L.ru.trajectory_point_row_unfit='%s — не пройти: %s'; L.en.trajectory_point_row_unfit='%s — cannot walk: %s'
L.ru.trajectory_unfit_point_wet='вода для наземных'; L.en.trajectory_unfit_point_wet='water for ground units'
-- v194: a ship needs water at least 1.5 deep (the FAF naval depth), so the
-- shallows of a beach are named with the land.
L.ru.trajectory_unfit_point_dry='суша или мелководье для морских'; L.en.trajectory_unfit_point_dry='dry land or shallows for naval units'
L.ru.trajectory_unfit_filter_sea='море выключено в фильтре'; L.en.trajectory_unfit_filter_sea='sea is off in the filter'
L.ru.trajectory_unfit_filter_land='земля выключена в фильтре'; L.en.trajectory_unfit_filter_land='land is off in the filter'
L.ru.trajectory_unfit_filter_air='воздух выключен в фильтре'; L.en.trajectory_unfit_filter_air='air is off in the filter'
L.ru.trajectory_unfit_unknown_type='тип юнита неизвестен'; L.en.trajectory_unfit_unknown_type='the unit type is unknown'
L.ru.trajectory_unfit_unknown='причина неизвестна'; L.en.trajectory_unfit_unknown='reason unknown'

-- v150: registered experimentals in the group list of the Trajectory tab.
-- v153: the row also says why the experimental is identified -- it is idle, or it
-- stands in the player's zone -- so the owner can see the rule at work.
L.ru.trajectory_experimental_row='Э%s: %s, %s, ведёт отрядов: %s'
L.en.trajectory_experimental_row='Exp %s: %s, %s, leads squads: %s'
L.ru.experimental_state_idle='свободен'; L.en.experimental_state_idle='idle'
L.ru.experimental_state_waiting='не опознан'; L.en.experimental_state_waiting='not identified'

-- v153: the zone, the take and the wave of the Trajectory tab.
L.ru.trajectory_sub_zone='Зона'; L.en.trajectory_sub_zone='Zone'
L.ru.trajectory_zone_hint='Зона опознания: экспериментал в ней или свободный считается опознанным.'
L.en.trajectory_zone_hint='Identification zone: an experimental inside it, or an idle one, is identified.'
L.ru.trajectory_zone_list='Зона, забор и волна'; L.en.trajectory_zone_list='Zone, take and wave'
L.ru.trajectory_zone_shape='Форма'; L.en.trajectory_zone_shape='Shape'
L.ru.trajectory_zone_radius_down='Меньше'; L.en.trajectory_zone_radius_down='Smaller'
L.ru.trajectory_zone_radius_up='Больше'; L.en.trajectory_zone_radius_up='Bigger'
L.ru.trajectory_zone_place='Поставить'; L.en.trajectory_zone_place='Place'
L.ru.trajectory_zone_clear='Снять'; L.en.trajectory_zone_clear='Clear'
L.ru.trajectory_zone_take='Забор'; L.en.trajectory_zone_take='Take'
-- v154: the merge of two squads under one experimental, and the wave's formation.
L.ru.experimental_merge='Слить двух'; L.en.experimental_merge='Merge two'
-- v155: the picker. The movement types are the owner's order, and the mixture
-- is a word of its own, not a failure.
L.ru.trajectory_sub_pick='Выбор'; L.en.trajectory_sub_pick='Choice'
L.ru.trajectory_pick_list='Список эксперименталов'; L.en.trajectory_pick_list='Experimental list'
L.ru.trajectory_pick_hint='Нажмите блок сверху, чтобы выбрать экспериментала; ниже — отряды, которые он возьмёт.'
L.en.trajectory_pick_hint='Press a block above to pick the experimental; below are the squads it will take.'
L.ru.trajectory_pick_empty='Опознанных эксперименталов нет.'; L.en.trajectory_pick_empty='No identified experimentals.'
L.ru.trajectory_pick_fits='возьмёт %s и %s'; L.en.trajectory_pick_fits='takes %s and %s'
L.ru.trajectory_pick_nofits='готовых отрядов мало (есть %s)'; L.en.trajectory_pick_nofits='not enough ready squads (%s)'
L.ru.trajectory_pick_row='%s: %s, дальность %s и %s'; L.en.trajectory_pick_row='%s: %s, %s and %s away'
L.ru.trajectory_pick_no_group='отряд не найден'; L.en.trajectory_pick_no_group='no such squad'
L.ru.experimental_squad_hint='Отряд %s: юниты стоят у ралли.'
L.en.experimental_squad_hint='Squad %s: its units stand at the rally.'
L.ru.experimental_kind_amph='амфибия'; L.en.experimental_kind_amph='amphibious'
L.ru.experimental_kind_air='воздух'; L.en.experimental_kind_air='air'
L.ru.experimental_kind_naval='корабль'; L.en.experimental_kind_naval='naval'
L.ru.experimental_kind_land='земля'; L.en.experimental_kind_land='land'
L.ru.experimental_kind_mixed='мешанина'; L.en.experimental_kind_mixed='mixed'
-- v156: the marked squad (11.5).
L.ru.trajectory_pick_marked='Под экспу: отряд #%s (нажмите его ещё раз, чтобы снять)'
L.en.trajectory_pick_marked='For the experimental: squad #%s (press it again to clear)'
-- v157: the wait for a higher tier, and the lone SACU.
L.ru.trajectory_pick_wait='Ждём отряд #%s: его тир %s выше пары — в пределах двух отрядов.'
L.en.trajectory_pick_wait='Waiting for squad #%s: its tier %s beats the pair, within two squads.'
-- v191: the lone SACU leads a wave of its own (the scheme of the experimental).
L.ru.trajectory_sacu_row='САКУ во главе волны: ждут отряды %s, ушли с волной %s'
L.en.trajectory_sacu_row='SACU leading a wave: waiting for squads %s, left with a wave %s'
L.ru.trajectory_wave_bar='Волна берёт отряды только высшего тира, что строят группы их типа (наземные сейчас — T%s); отряды ниже идут своим маршрутом.'
L.en.trajectory_wave_bar='The wave takes only squads of the highest tier the groups of their type build (land now: T%s); lower squads go by their own route.'
L.ru.experimental_split='Разделить'; L.en.experimental_split='Split'
L.ru.experimental_formation='Формация'; L.en.experimental_formation='Formation'
L.ru.experimental_formation_wide='Широкий фронт'; L.en.experimental_formation_wide='Wide front'
L.ru.experimental_formation_column='Колонна'; L.en.experimental_formation_column='Column'
L.ru.experimental_merge_state_merging='сходятся'; L.en.experimental_merge_state_merging='joining'
L.ru.experimental_merge_state_led='ведёт'; L.en.experimental_merge_state_led='leads'
L.ru.trajectory_merge_row='Э%s ведёт отряды %s и %s (дальность %s и %s): %s'
L.en.trajectory_merge_row='Exp %s leads squads %s and %s (%s and %s away): %s'
L.ru.trajectory_merge_none='Слияний нет: «Слить двух» берёт ближайшие отряды.'
L.en.trajectory_merge_none='No merges: \"Merge two\" takes the nearest squads.'
L.ru.trajectory_zone_take_down='Забор -'; L.en.trajectory_zone_take_down='Take -'
L.ru.trajectory_zone_take_up='Забор +'; L.en.trajectory_zone_take_up='Take +'
L.ru.trajectory_zone_wave='Волна'; L.en.trajectory_zone_wave='Wave'
L.ru.experimental_zone_armed='Щёлкните по карте: там будет центр зоны. ПКМ — отмена.'
L.en.experimental_zone_armed='Click the map: the zone centre goes there. Right click cancels.'
L.ru.experimental_zone_row='Зона: %s, радиус %s'; L.en.experimental_zone_row='Zone: %s, radius %s'
L.ru.experimental_zone_place_row='Центр: %s, %s'; L.en.experimental_zone_place_row='Centre: %s, %s'
L.ru.experimental_zone_unplaced='Зона не нарисована: работают только свободные эксперименталы.'
L.en.experimental_zone_unplaced='No zone drawn: only idle experimentals count.'
L.ru.experimental_shape_circle='круг'; L.en.experimental_shape_circle='circle'
L.ru.experimental_shape_square='квадрат'; L.en.experimental_shape_square='square'
L.ru.experimental_wave_on='Волна вкл'; L.en.experimental_wave_on='Wave on'
L.ru.experimental_wave_off='Волна выкл'; L.en.experimental_wave_off='Wave off'
L.ru.trajectory_wave_counter='Волна: опознано %s из %s, ведут %s, отрядов %s из %s'
L.en.trajectory_wave_counter='Wave: identified %s of %s, leading %s, squads %s of %s'
L.ru.trajectory_wave_no_experimental='Плана нет: ни опознанного экспериментала, ни САКУ у ралли — отряды не резервируются.'
L.en.trajectory_wave_no_experimental='No plan: no identified experimental and no SACU at a rally, so no squads are reserved.'
L.ru.trajectory_wave_no_area='Искать негде: нарисуйте зону — эксперименталы опознаются строго внутри неё.'
L.en.trajectory_wave_no_area='Nowhere to look: draw the zone — experimentals are identified strictly inside it.'
L.ru.trajectory_wave_no_squads='Лидер есть (экспериментал или САКУ), готовых отрядов у ралли нет.'
L.en.trajectory_wave_no_squads='A leader is there (an experimental or a SACU), no ready squads at a rally yet.'
-- v177: the wave waits for ALL of its squads; the held ones stand at the rally.
L.ru.trajectory_wave_squads_forming='Лидер есть (экспериментал или САКУ). У ралли ждут волны отрядов: %s из %s; собираются: %s. Волна уйдёт, когда соберутся все.'
L.en.trajectory_wave_squads_forming='A leader is there (an experimental or a SACU). Squads held at the rally for the wave: %s of %s; forming: %s. The wave leaves when all of them stand there.'
L.ru.trajectory_wave_forming_none='нет'
L.en.trajectory_wave_forming_none='none'
L.ru.trajectory_wave_mixed_note='Смешанная волна: завода под тип «%s» нет, лидер берёт отряды любого типа.'
L.en.trajectory_wave_mixed_note='Mixed wave: no factory of the «%s» type, the leader takes squads of any type.'
L.ru.group_row_wave='Волна: ждут %s отр.'
L.en.group_row_wave='Wave: %s squads waiting'
L.ru.group_row_wave_forwarded='Волна: ждут %s отр., у экспериментала %s'
L.en.group_row_wave_forwarded='Wave: %s squads waiting, %s at the experimental'
L.ru.trajectory_wave_forwarded_note='Уже отправлены к эксперименталу: %s отр. — волна подхватит их на месте или в пути.'
L.en.trajectory_wave_forwarded_note='Already sent ahead to the experimental: %s squads; the wave takes them where they stand or on the way.'
L.ru.trajectory_wave_ready='План: ведут %s, отрядов %s, широкий фронт.'
L.en.trajectory_wave_ready='Plan: leading %s, squads %s, wide front.'
L.ru.experimental_ok='Настройка эксперименталов сохранена.'; L.en.experimental_ok='The experimental setting is saved.'
L.ru.experimental_invalid='Действие с эксперименталами отклонено. Причина в game.log.'
L.en.experimental_invalid='The experimental action was refused. The reason is in game.log.'
L.ru.experimental_revision_conflict='Зона уже изменилась: повторите действие.'
L.en.experimental_revision_conflict='The zone changed since: repeat the action.'
L.ru.marker_zone='ЗОНА'; L.en.marker_zone='ZONE'

-- v153: hover texts for the zone controls, one line each (no version numbers, no
-- test games: the mod's hints speak about the game, not the build).
L.ru.tip_trajectory_sub_zone='Своя зона опознания эксперименталов: круг или квадрат, как домен в SCD.'
L.en.tip_trajectory_sub_zone='Your own identification zone for experimentals: a circle or a square, like an SCD domain.'
L.ru.tip_trajectory_zone_shape='Переключить форму зоны: круг или квадрат.'
L.en.tip_trajectory_zone_shape='Switch the shape of the zone: circle or square.'
L.ru.tip_trajectory_zone_radius_down='Уменьшить радиус зоны.'
L.en.tip_trajectory_zone_radius_down='Make the zone radius smaller.'
L.ru.tip_trajectory_zone_radius_up='Увеличить радиус зоны.'
L.en.tip_trajectory_zone_radius_up='Make the zone radius bigger.'
L.ru.tip_trajectory_zone_place='Поставить центр зоны щелчком по карте.'
L.en.tip_trajectory_zone_place='Place the centre of the zone with a click on the map.'
L.ru.tip_trajectory_zone_clear='Снять зону: останутся только свободные эксперименталы.'
L.en.tip_trajectory_zone_clear='Clear the zone: only idle experimentals are left.'
L.ru.tip_trajectory_zone_take_down='Меньше отрядов в волне (минимум один).'
L.en.tip_trajectory_zone_take_down='Fewer squads in the wave (at least one).'
L.ru.tip_trajectory_zone_take_up='Больше отрядов в волне (не больше пяти).'
L.en.tip_trajectory_zone_take_up='More squads in the wave (five at most).'
L.ru.tip_trajectory_zone_wave='Выдавать ли волне один общий приказ широкого фронта.'
L.ru.tip_experimental_merge='Взять ближайшего опознанного экспериментала и два ближайших отряда: ведёт он, формация общая.'
L.ru.tip_trajectory_sub_pick='Выбор экспериментала и отрядов для него.'
L.en.tip_trajectory_sub_pick='Pick the experimental and the squads it takes.'
L.ru.tip_trajectory_pick_list='Опознанные эксперименталы по типу передвижения: амфибия, воздух, корабль, земля, затем мешанина.'
L.en.tip_trajectory_pick_list='Identified experimentals by movement type: amphibious, air, naval, land, then mixed.'
L.ru.tip_experimental_pick='Блок экспериментала: нажмите, чтобы «Слить двух» взяло именно его.'
L.en.tip_experimental_pick='An experimental block: press it so that "Merge two" takes this one.'
L.ru.tip_experimental_squad='Отряд: сколько юнитов уже стоит у ралли; нажатие помечает его «под экспу» (повторное — снимает).'
L.en.tip_experimental_squad='A squad: how many of its units already stand at the rally; press it to mark it for the experimental (press again to clear).'
L.en.tip_experimental_merge='Take the nearest identified experimental and the two nearest squads: it leads, the formation is shared.'
L.ru.tip_experimental_split='Вернуть двум отрядам их собственные маршруты и снять экспериментала.'
L.en.tip_experimental_split='Give the two squads their own routes back and release the experimental.'
L.ru.tip_experimental_formation='Формация волны: широкий фронт или колонна. По умолчанию широкий фронт.'
L.en.tip_experimental_formation='The wave formation: wide front or column. Wide front by default.'
L.en.tip_trajectory_zone_wave='Whether the wave gets one common wide-front order.'
L.ru.tip_trajectory_zone_list='Зона, забор, счётчик и план волны.'
L.en.tip_trajectory_zone_list='The zone, the take, the counter and the wave plan.'
L.ru.tip_trajectory_experimental_row='Зарегистрированный экспериментал и отряды, которые он ведёт.'
L.en.tip_trajectory_experimental_row='A registered experimental and the squads it leads.'
L.ru.tip_trajectory_wave_counter='Счётчик волны: сколько опознано и сколько отрядов она берёт.'
L.en.tip_trajectory_wave_counter='The wave counter: how many are identified and how many squads it takes.'
-- v172: list, filter tiles and the separate experimental page.  Keep every
-- visible key in both languages; missing keys must never become raw UI text.
L.ru.experimental='Ударный отряд'; L.en.experimental='Strike squad'
L.ru.experimental_tab='Ударный отряд'; L.en.experimental_tab='Strike squad'
L.ru.tip_experimental='Эксперименталы, отряды, волна и нарисованная зона опознания.'
L.en.tip_experimental='Experimentals, squads, the wave and the drawn identification zone.'
L.ru.trajectory_filter_air='Воздух'; L.en.trajectory_filter_air='Air'
L.ru.trajectory_filter_sea='Море'; L.en.trajectory_filter_sea='Sea'
L.ru.trajectory_filter_land='Земля'; L.en.trajectory_filter_land='Land'
L.ru.filter_on='Вкл'; L.en.filter_on='On'
L.ru.filter_off='Выкл'; L.en.filter_off='Off'
L.ru.trajectory_list_title='Траектория %s'; L.en.trajectory_list_title='Trajectory %s'
L.ru.trajectory_list_detail='Точек: %s | %s'; L.en.trajectory_list_detail='Points: %s | %s'
L.ru.trajectory_list_linked='<-> соединена с %s'; L.en.trajectory_list_linked='<-> joined with %s'
L.ru.trajectory_groups_hint='[x] — группа идёт по этой траектории. Клик по строке выбирает группу, кнопка справа назначает или снимает её.'
L.en.trajectory_groups_hint='[x] marks a group on this trajectory. Click a row to choose a group; the button on the right assigns or unassigns it.'
L.ru.experimental_zone_create='Создать'; L.en.experimental_zone_create='Create'
L.ru.experimental_zone_delete='Удалить'; L.en.experimental_zone_delete='Delete'
L.ru.tip_experimental_zone_create='Нажмите «Создать», затем растяните прямоугольник на карте между двумя углами. ПКМ отменяет рисование.'
L.en.tip_experimental_zone_create='Press Create, then drag a rectangle on the map between two opposite corners. Right click cancels.'
L.ru.tip_experimental_zone_delete='Удалить нарисованную зону. Эксперименталы и отряды не удаляются.'
L.en.tip_experimental_zone_delete='Remove the drawn zone. Experimentals and squads are not deleted.'
L.ru.experimental_zone_draw_armed='рисуй на карте: растяните прямоугольник между двумя углами. ПКМ — отмена.'
L.en.experimental_zone_draw_armed='draw on the map: drag a rectangle between two opposite corners. Right click cancels.'
L.ru.experimental_zone_draw_hint='«Создать» → рисуй на карте; «Удалить» снимает зону.'
L.en.experimental_zone_draw_hint='Create, then draw on the map; Delete removes the zone.'
L.ru.experimental_zone_too_small='Прямоугольник слишком мал: растяните каждую сторону хотя бы на 1 единицу карты.'
L.en.experimental_zone_too_small='The rectangle is too small: make each side at least 1 map unit.'
L.ru.experimental_zone_outside='Начните рисование на карте, внутри игрового поля.'
L.en.experimental_zone_outside='Start drawing on the map, inside the playable area.'
L.ru.experimental_take_down='Меньше'; L.en.experimental_take_down='Less'
L.ru.experimental_take_up='Больше'; L.en.experimental_take_up='More'
L.ru.experimental_wave='Волна'; L.en.experimental_wave='Wave'
L.ru.experimental_take_less='Меньше отрядов'; L.en.experimental_take_less='Fewer squads'
L.ru.experimental_take_more='Больше отрядов'; L.en.experimental_take_more='More squads'
L.ru.tip_experimental_take_down='Уменьшить количество отрядов в волне (минимум один).'
L.en.tip_experimental_take_down='Fewer squads in the wave (at least one).'
L.ru.tip_experimental_take_up='Увеличить количество отрядов в волне (не больше пяти).'
L.en.tip_experimental_take_up='More squads in the wave (five at most).'
L.ru.tip_experimental_wave='Выдавать ли волне один общий приказ.'
L.en.tip_experimental_wave='Whether the wave receives one common order.'
L.ru.experimental_zone_list='Зона и волна'; L.en.experimental_zone_list='Zone and wave'
L.ru.tip_experimental_zone_list='Нарисованная область опознания, учёт эксперименталов и план волны.'
L.en.tip_experimental_zone_list='The drawn identification area, experimental count and wave plan.'
L.ru.tip_trajectory_pick_strip='Выбранный экспериментал, ожидаемый отряд и слияние.'
L.en.tip_trajectory_pick_strip='Selected experimental, waiting squad and merge.'
L.ru.experimental_zone_rectangle_row='Зона: прямоугольник, %s × %s'; L.en.experimental_zone_rectangle_row='Zone: rectangle, %s × %s'
L.ru.experimental_zone_area_row='Зона: область, радиус %s'; L.en.experimental_zone_area_row='Zone: area, radius %s'
-- v181: the trajectory list rows had no hover text (the v138 hover scan, run
-- against the current panel, named them); the multi-factory group texts.
L.ru.trajectory_row_help='Траектория'; L.en.trajectory_row_help='Trajectory'
L.ru.tip_trajectory_row_help='Клик: выбрать траекторию. Колесо: листать список. Выбранная траектория редактируется кнопками ниже.'
L.en.tip_trajectory_row_help='Click: select the trajectory. Wheel: scroll the list. The selected trajectory is edited with the buttons below.'
L.ru.tip_mixed_factories='Группа собирается из заводов одного типа: наземных, воздушных или морских.'
L.en.tip_mixed_factories='A group is made of factories of one kind: land, air or naval.'
-- v184: the factory column to the left of the panel (owner's sketch, 2026-12-28).
L.ru.factory_strip_group='Группа'; L.en.factory_strip_group='Group'
L.ru.factory_strip_group_title='Группа %s'; L.en.factory_strip_group_title='Group %s'
L.ru.tip_factory_strip_group='Имя группы, чьи заводы показаны в колонке под ним; строкой ниже — траектория, по которой она идёт. На «Траектории» во вкладке «Назначены» это строка, выбранная в списке групп. Клик по имени открывает эту группу в панели.'
L.en.tip_factory_strip_group='The name of the group whose factories fill the column below; the line under it is the trajectory the group follows. On Trajectory, in the Assigned list, it is the chosen row of the group list. Click the name to open that group in the panel.'
L.ru.factory_strip='Заводы группы'; L.en.factory_strip='Factories of the group'
L.ru.tip_factory_strip='Все заводы группы по порядку номеров: бирюзовая рамка — основной завод, тёмная — помощник, жёлтая — связь нарушена. Клик выделяет завод на карте; колесо листает, если заводов больше шести.'
L.en.tip_factory_strip='Every factory of the group in order of number: a teal frame is the main factory, a dark frame a helper, a yellow frame a lost link. Click selects the factory on the map; the wheel pages when there are more than six.'
L.ru.trajectory_group_row_detail='%s #%s · заводов: %s'; L.en.trajectory_group_row_detail='%s #%s · factories: %s'
-- v185: names instead of numbers (owner, 2026-12-28: trajectories carry Greek
-- letters, groups English surnames; English words in the English panel, their
-- transcription in the Russian one). A name is a pure function of the id, so
-- every client prints the same word without storing or syncing anything, and
-- the id stays in the log lines. The lists live outside L.ru/L.en: those two
-- tables hold strings only (test_playtest06 walks them).
L.names={
    ru={greek={'Альфа','Бета','Гамма','Дельта','Эпсилон','Дзета','Эта','Тета','Йота','Каппа','Лямбда','Мю',
            'Ню','Кси','Омикрон','Пи','Ро','Сигма','Тау','Ипсилон','Фи','Хи','Пси','Омега'},
        surnames={'Адамс','Браун','Кларк','Дэвис','Эванс','Форд','Грей','Хилл','Ирвин','Джонс','Кинг','Льюис',
            'Мур','Нэш','Оуэн','Прайс','Куинн','Рид','Смит','Тёрнер','Аптон','Вэнс','Уорд','Ксавье','Янг','Зейн'}},
    en={greek={'Alpha','Beta','Gamma','Delta','Epsilon','Zeta','Eta','Theta','Iota','Kappa','Lambda','Mu',
            'Nu','Xi','Omicron','Pi','Rho','Sigma','Tau','Upsilon','Phi','Chi','Psi','Omega'},
        surnames={'Adams','Brown','Clark','Davis','Evans','Ford','Grey','Hill','Irwin','Jones','King','Lewis',
            'Moore','Nash','Owen','Price','Quinn','Reed','Smith','Turner','Upton','Vance','Ward','Xavier','Young','Zane'}},
}
local function NameWords(kind,language)
    local code=string.lower(tostring(language or 'us'))
    local set=code=='ru' and L.names.ru or L.names.en
    return set[kind]
end
-- Beyond the alphabet the word repeats with a lap number: 27 -> «Адамс-2».
local function LapName(words,id)
    local n=table.getn(words)
    local index=id-1
    local lap=math.floor(index/n)
    return words[index-lap*n+1]..'-'..tostring(lap+1)
end
-- Trajectory 25 and later: pairs of two different letters in a fixed order
-- («Альфа-Бета», «Альфа-Гамма», ... «Омега-Пси», 552 pairs), then laps.
local function PairName(words,id)
    local n=table.getn(words)
    local rest=id-n-1
    local first=math.floor(rest/(n-1))
    if first>=n then return LapName(words,id) end
    local second=rest-first*(n-1)
    if second>=first then second=second+1 end
    return words[first+1]..'-'..words[second+1]
end
local function WholeId(id)
    id=tonumber(id)
    if id==nil or id~=math.floor(id) or id<1 then return nil end
    return id
end
function L.TrajectoryName(id,language)
    local whole=WholeId(id)
    if whole==nil then return tostring(id or '?') end
    local words=NameWords('greek',language)
    if whole<=table.getn(words) then return words[whole] end
    return PairName(words,whole)
end
function L.GroupName(id,language)
    local whole=WholeId(id)
    if whole==nil then return tostring(id or '?') end
    local words=NameWords('surnames',language)
    if whole<=table.getn(words) then return words[whole] end
    return LapName(words,whole)
end
L.ru.trajectory_group_row_on='[x] %s'; L.en.trajectory_group_row_on='[x] %s'
L.ru.trajectory_group_row_off='[ ] %s'; L.en.trajectory_group_row_off='[ ] %s'
L.ru.group_badge='[%s]'; L.en.group_badge='[%s]'
L.ru.trajectory_assign_name='Назначить %s'; L.en.trajectory_assign_name='Assign %s'
L.ru.trajectory_unassign_name='Снять %s'; L.en.trajectory_unassign_name='Unassign %s'
-- v186: the short code of a trajectory for the column to the right of the
-- panel (owner, 2026-12-30): the first letter of its Latin name and its
-- number -- «A-1» for Альфа/Alpha, «D-4» for Дельта/Delta -- the same two
-- characters in both languages, so that a Russian and an English player
-- read one code.  A value that is not an id is shown as it is.
function L.TrajectoryCode(id)
    local whole=WholeId(id)
    if whole==nil then return tostring(id or '?') end
    return string.sub(L.TrajectoryName(whole,'en'),1,1)..'-'..tostring(whole)
end
L.ru.trajectory_column_head='Траектория'; L.en.trajectory_column_head='Trajectory'
L.ru.tip_trajectory_column_head='Код выбранной траектории: первая буква её латинского имени и номер (A-1 — Альфа, D-4 — Дельта). Строкой ниже — имя. В колонке под ним — главные заводы её групп. Клик выделяет на карте все эти заводы разом. Траектория выбирается строкой списка на вкладке «Траектория»; группы назначаются там же, во вкладке «Назначены».'
L.en.tip_trajectory_column_head='The code of the selected trajectory: the first letter of its Latin name and its number (A-1 is Alpha, D-4 is Delta). The line under it is the name. The column below holds the main factories of its groups. Click selects all those factories on the map at once. A trajectory is selected by its row on the Trajectory tab; groups are assigned there too, in the Assigned list.'
L.ru.trajectory_column='Главный завод группы'; L.en.trajectory_column='Main factory of the group'
L.ru.tip_trajectory_column='Главные заводы групп выбранной траектории по порядку назначения: бирюзовая рамка — завод на месте, жёлтая — группа ждёт новый завод. Клик выделяет завод на карте; колесо листает, если групп больше шести.'
L.en.tip_trajectory_column='The main factories of the groups of the selected trajectory, in the order of assignment: a teal frame is a factory in place, a yellow frame a group waiting for a new factory. Click selects the factory on the map; the wheel pages when there are more than six groups.'
L.ru.trajectory_column_empty='У траектории %s нет групп.'; L.en.trajectory_column_empty='Trajectory %s has no groups.'
return L
