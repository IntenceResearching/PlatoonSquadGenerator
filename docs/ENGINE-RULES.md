# ENGINE-RULES — закономерности FAF/LuaPlus, замеченные на этом моде

**Статус документа:** первичный к изучению. Читать до любых правок Lua и до любых выводов
по логам. Документ собирает *закономерные* («так устроен движок») вещи, а не список багов мода.

**Обновлён:** по состоянию v183 (E-11 уточнено: `IssueBuildFactory` в игре отвечает `nil` всегда — 1073/1073; следствие для порядка заказа — `TODO.md`, раздел v183); 2026-12-30, по состоянию v182 (добавлено E-48 — память Lua 5.0: `arg` на каждый vararg-вызов, таблицы с ключом-юнитом без чистки, `out of memory` как источник десинка; M-9 — как мерить память, не измеряя пробник; разбор утечки SCD v67 — `docs/research/SCD-MEMORY-LEAK.md`); 2026-12-29, по состоянию v176 (добавлено E-45 по логу `game_28340317` и исходникам движка); 2026-12-28, v175 (E-43 подтверждено логом `game_28338422`, добавлено E-44); до этого — 2026-12-24, v133: 40 правил (E-1…E-40), 6 методических (M-1…M-6), 10 открытых (O-1…O-10).
Под v115…v118 новых правил движка не добавлено: E-26 применён в
`queueProgress` (v115, `patrol_rotated`), E-11 — в реконсиляции
`issued` (v116, `production_handleless_reconciled`); M-1 применён к веткам
отказа проверки rally (v117: `game_28297444` — шесть причин логировались
одним `query_unknown`, сплит + фильтр нерелевантных построек, см.
`docs/evidence/version-117-dense-rally.md`); v118 (параллельные заходы
к ралли) опирается на E-26 и на запрет 28281071 — одновременные заходы
получают раздельные кольцевые слоты, см.
`docs/evidence/version-118-parallel-approach.md`. **v119 добавляет E-34**
(`math.mod` = C `fmod`, отрицательный остаток — дедлок `game_28300326`),
см. ниже; разбор — `docs/evidence/version-119-ring-slot-deadlock.md`.
**v121 добавляет E-35** (форма очереди команд движка не гарантирована:
построчная валидация снимков, `game_28300726` — 57× `invalid` у
авиа-завода), см. ниже; разбор —
`docs/evidence/version-121-air-route-observation.md`.

## 0. Как читать (и что здесь НЕ считается доказательством)

| Поле | Значение |
| --- | --- |
| **Замечено** | конкретный лог (`game_XXXXXXXX.log`) со строкой/счётчиком, либо `файл:строка` репозитория |
| **Проверено** | чем правило подтверждено: второй независимый лог, mock/Lupa-тест, компиляция Lua 5.0, внешний источник (FAF/исходники движка) |
| **Совпадения** | сколько независимых наблюдений подтвердили правило / сколько всего было · размер выборки. `1/1` — это 100%, но выборка 1 |
| **Достоверность** | **A** — «так оно и есть»: игровое наблюдение + независимая проверка, контрпримеров нет;<br>**A-src** — так написано в исходниках FAF/faf-re, но своя игровая сессия это ещё не подтверждала;<br>**B** — «скорее так»: одно наблюдение или только mock;<br>**C** — гипотеза, в игре не подтверждена |

Правила репозитория, действующие и для этого документа:

- mock/Lupa-тесты **не** доказывают native-поведение. Они доказывают, что наш код следует правилу.
- отсутствие строки в логе **не** доказывает, что событие не произошло (см. M-1).
- «в FAF это работает иначе» — не объяснение. Объяснение — строка лога или `файл:строка`.

## 1. Сводная таблица

| ID | Правило | Замечено | Проверено | Совпадения | Достоверность |
| --- | --- | --- | --- | --- | --- |
| E-1 | `type()` родной функции движка = `'cfunction'`, не `'function'` | `game_28292578`: `influence_queue_rejected … detail=cfunction` | `tests/test_v110_cfunction.py` (7), строка `api LOG=cfunction` в v110 | 1/1 лог + reference-source | **A** |
| E-2 | `import()` возвращает окружение модуля, а не таблицу из `return` | `game_28292236` (нет ни одной `[PSG_PERF]`, хотя `sim_init` пишется) | `tests/test_v108_perf.py:239` (`sim_init status=ok` ровно один), аксессоры `GetPerf()`/`GetChainDiagnostics()` | 2/2 лога без строк | **B** |
| E-3 | В окружении модуля строгие глобалы: чтение отсутствующего имени бросает ошибку | `game_28270502` (~100 `Error running OnFrame` из `route_diagnostics.lua(18)`); `game_28286243` (plain-read маркера) | `rawget(_G,…)`/`rawset`; в `game_28292578` — 0 таких ошибок | 3/3 лога | **A** |
| E-4 | В UI-окружении нет сим-глобалов (`GetGameTick`) | `game_28270502` | заменено на `snapshot.tick`; 0 ошибок в `game_28292578` | 2/2 | **A** |
| E-5 | Мёртвый handle: `GetEntityId`/`GetBlueprint` бросают `Game object has been destroyed` | `game_28269179` (снимки статуса падали) | mock-guard'ы `own()`; в `game_28292578` 2 таких строки — обе из `maui/button.lua`, не из PSG | 1/1 лог (наш случай). Реконструкция scfa-re расходится: `GetPosition` мёртвого даёт `{0,0,0}`, `GetBlueprint` даёт `nil`. Код обязан выдержать оба варианта: сначала blueprint, потом позиция | **A** |
| E-6 | Состояния `'Idle'` в движке нет: `IsUnitState('Idle')` → `Invalid enum value Idle` | `game_28281570` (2 группы в fault на 6/20 и 7/20) | `tests/test_v84_*idle*`, `test_v98_idle_probe`; в `game_28292578` 0 таких строк | 1/1 лог → 0/1 после фикса | **A** |
| E-7 | `EntityId` может прийти десятичной строкой (`"1"`) | `game_28280562` | `tests/test_v86_string_entity_ids.py` | 1/1 | **A** |
| E-8 | Фабричный Patrol **не** виден в сим-очереди `Unit:GetCommandQueue()` | `game_28270268` (sim-очередь читается, UI видит 13 команд / route=12) | двух-источниковая схема `FactoryRoute`+UI-семпл; `docs/research/FACTORY-ROUTE-INHERITANCE.md` §1 («у фабрики две разные очереди») | 1/1 | **A** |
| E-9 | Движок сам кладёт rally первой записью Patrol | `game_28266174` (`[Move rally, Patrol rally, Patrol A,…]`) | не удаляем первую точку (иначе цикл ломается) | 1/1 | **B** |
| E-10 | `SetBlockCommandQueue` до штатного схода с площадки морозит юнит на паде и морит слот | `game_28266423` | mock-регрессии диспетчера | 1/1 | **A** |
| E-11 | `IssueBuildFactory` — обычная команда: при успехе handle может быть `nil` (на практике — всегда `nil`) | `game_28281447` (`ok=true`, `handle=nil` ×2, 25 юнитов реально заказаны); все шесть логов `logs/` — 1071 строка `production_result ok=true type=nil`, ни одной иной | последующий учёт по факту постройки; в реконструкции scfa-re функция никогда не возвращает значения | 1073/1073 | **A** |
| E-12 | Неочищаемый latch на транзиентном условии замораживает группу до конца матча | `game_28266541`, `game_28266722`, `game_28281447`, `game_28266174`, `game_28310352` | переоценка latch каждый тик, во всех режимах: снятие, доступное только в красном, оставило latch вечным в зелёном (v125–v128) | 5/5 логов | **A** |
| E-13 | Отсутствие маршрута не должно возвращаться раньше, чем выставлен `stageNeeded` | `game_28281947` (5 юнитов ~3100 тиков у выхода), `game_28281570` | порядок в `AssemblyTick` | 2/2 | **A** |
| E-14 | «Семпла нет» ≠ «маршрут пуст»; подтверждённый маршрут нельзя выбрасывать по возрасту | `game_28282026` (age 5607 тиков при полном составе) | `route_kept`, окно `UI_ROUTE_STALE_TICKS` | 1/1 | **A** |
| E-15 | `status=unsupported/empty` не должен затирать уже принятый маршрут | `game_28269236` | приоритет источников в `Route()` | 1/1 | **B** |
| E-16 | MAUI `LazyVar`: контрол-родитель сам себе → circular `Top`/`Bottom` и фатальный дамп | `game_28292236` (`control.lua(37)/(39)`), в `game_28292578` — 8 таких строк | guard `place_self_parent` (v108); **теста нет** | 2/2 лога, но trace без PSG | **A** (правило) / **C** (наш guard) |
| E-17 | Обход штатного `HandleEvent` ломает доставку `ButtonRelease` (клики умирают) | `game_28270441` (попытка v51) | `tests/test_manager_editor.py`, `test_playtest_integration.py` | 1/1 | **A** |
| E-18 | `SetTexture('')` → `GetResource: Invalid name` | `game_28292236` — 15 строк, `game_28292578` — 25 строк | guard `icon_path_empty` покрыл только `S.SetIcon` → **фикс неполный** | 2/2 лога | **A** (правило) / **C** (полнота фикса) |
| E-19 | Неограниченный лог сам является источником лага | `game_28263638` (40 988 461 Б ≈ 41 МБ, 371006 строк, **94154** `Error running OnFrame`) | бюджеты `MAX_REPORTS=120`, `MAX_SLOW=12`, `tests/test_v108_perf.py` | 2/2 лога | **A** |
| E-20 | Публикация полного payload на каждый приказ — измеренная цена | `game_28292236` (215 `order_hint`), `game_28292578` (138) | `publish_skip` в v108; сами SimCallback'и остались | 2/2 | **B** |
| E-21 | Lua 5.0: лимит 32 upvalue, нет `goto`/`table.pack`, `arg` вместо `select` | `game_28280911`/`game_28280916` (`runtime.lua(2356): too many upvalues (limit=32)`), `docs/evidence/version-07.md:20` | `lua tests/lua/*.lua` smoke + `loadfile`; после v88 ошибки нет | 2/2 лога + 7/7 smoke | **A** |
| E-22 | Периодический snapshot следует за выделением; действия адресуются группе черновика | `game_28292236` (скриншот «Выделение не соответствует группе черновика»), `game_28292578` (`send action=plans_save group=1 draft=1 selected=11` → `plans_saved`) | `test_v109_editor`, `test_v110_cfunction` | 2/2 сохранения | **A** |
| E-23 | Снимок `state='none'` (пустая земля/чужой юнит) затирает открытый редактор | `game_28292236` (редактор терял группу) | `test_v109_editor.test_no_group_snapshot_keeps_the_open_editor` | 1/1 | **B** |
| E-24 | Сеть: `WSAECONNABORTED` не привязан к PSG (часть ошибок до первого запроса мода) | `docs/evidence/version-107-perf.md:11` (361 в v106) | сравнение логов разных сессий | 2/2 | **B** |
| E-25 | Падение клиента в конце сессии пришло из `maui/button.lua(131)` (OnRelease удалённого объекта), PSG в трейсе нет | `game_28292236`, `game_28292578` | трасса в логах | 2/2 | **A** (факт) / **C** (причина) |
| E-26 | Завершённая `Patrol`/`FormPatrol` переносится в конец очереди (`MoveFirstCommandToBack`), непатрульные команды удаляются → цикл патруля образуется сам, замыкать повторной точкой не нужно | `docs/research/FACTORY-ROUTE-INHERITANCE.md` §7 | reference-source: faf-re `IAiCommandDispatchImpl.cpp#L983-L1044`; применено в v115: `queueProgress` принимает циклический сдвиг как `patrol_rotated` (4 ложных `dispatch_forgot` в `game_28294802`) | 1/1 иссл. + нет контрпримеров | **A-src** |
| E-27 | Одиночная patrol-команда без соседей при завершении удаляется: «вечного патруля на одну точку» одной командой не бывает | тот же §7 | reference-source (ветка `GetNextCommand()==nullptr`) | 1/1 | **A-src** |
| E-28 | `IssueFormPatrol` с `NoFormation`/невалидной формацией не двигает юнитов и не возвращает `SimCommand` (ручек `IsCommandDone` нет) | тот же §7 | reference-source: fa `platoon.lua#L4169-L4176`, `engine/Sim.lua#L904-L913`, `sim/FormationCommands.lua#L76-L78` | 1/1 | **A-src** |
| E-29 | `GetCurrentCommandSourceArmy()` может «залипнуть» после смены стороны; надёжный признак «кто играет» в UI — `GetFocusArmy()`, `ArmyBrains[x].Human` не меняется | `docs/research/FAF-CHEATS-AND-COOP.md:11,101,121` | reference-source (`SimUtils.lua:1784`, кэш карты источников) | 1/1 иссл. | **A-src** |
| E-30 | Превышение 32 upvalue ломает импорт модуля **в рантайме**: после отказа `runtime.lua` перестаёт импортироваться общий `SimCallbacks.lua` (и с ним начальные события) | `game_28280911` (OnPlayerQuery 120 ошибок), `game_28280916` (34) | после переработки v88 — 0 таких строк; проверка Lua 5.0 в CI добавлена при ревизии v112 | 2/2 лога → 0 | **A** |
| E-31 | Порядок сим-модов в игре ≠ порядок в лобби; blueprint-моды применяются в порядке списка `Active game mods for blueprint loading`, и применение каждого подтверждается строкой `Blueprints Loading: modded files from "<Mod>"` | `game_28292578`: лобби `1346` (PSG нет) vs запуск `1849` (PSG первый), список `1930–1939`, подтверждения `1941`, `1960` | сверка с пакетом PSG: в архиве нет `hook/lua/system/Blueprints.lua`, записей в `Blueprints`/`Enhancements` в коде нет | 1/1 сессия | **A** |
| E-32 | Игровой LuaPlus: `math.huge` отсутствовал в данном логе; для переносимости использовать совместимую с Lua 5.0 базу и проверять в игре | `game_28292730` строка `3873`: `runtime.lua(341): attempt to perform arithmetic on field 'huge' (a nil value)` на любой непустой очереди фабрики → `reason=fault`, `production status=off` | `tests/test_v111_lua50.py` с `math.huge=nil`; полный прогон 1315 OK | 1/1 игра, 10/10 тестов | **A** |
| E-36 | Движок сам дополняет размеры в blueprint: нулевой Footprint = размер модели с округлением вверх, Skirt не меньше Footprint. Ноль означает «места не занимает» | scfa-re `REntityBlueprint.cpp:128–143`, `RUnitBlueprint.cpp:464–465` (реконструкция) | mock `tests/test_v127_grid.py`; в игре не проверено | нет логов | **A-src** |
| E-37 | Носитель читает `AutoDeploy` один раз: сразу после callback о готовности юнита, в том же вызове. При значении 1 самолёт остаётся снаружи | FAF `f643861`, `lua/defaultcomponents.lua:955–977` | mock `tests/test_v127_production.py`; в игре не проверено | нет логов | **A-src** |
| E-38 | `GetNumBuildOrders` считает заказ, пока юнит не достроен. `GetCommandQueue` помощника содержит ещё и запись о помощи, для учёта она не годится | `game_28306922`: 292 из 345 `unknown_result` имели заказы в очереди; у помощника `build_orders=0 queue_entries=1` | разбор трёх логов партии | 1/1 партия | **A** |
| E-39 | Самолёт с пустой очередью садится через `Air.AutoLandTime`; если под целью нет свободной суши, ищет её кольцами, до `30 × сторона footprint` по оси. Без `AutoLandTime` не садится | scfa-re `CUnitMotion.cpp:3546–3590`, `UnitMotionTick.cpp:408–545` (реконструкция) | mock `tests/test_v128_landing.py`; в игре не проверено | нет логов | **A-src** |
| E-40 | HQ меняет две разные вещи. Армейские `SUPPORTFACTORY`-ограничения (`FactoryManagerBrainComponent`) относятся к построению самого завода поддержки по расе/слою/tier. Отдельно `Unit.UpdateBuildRestrictions` на support factory ограничивает мобильные T2/T3, которые он строит: HQ той же расы/слоя открывает T2/T3 (T3) или T2 (T2); HQ другого слоя того же faction открывает только `CONSTRUCTION`. PSG v133 применяет второй слой к мобильному каталогу/производству и не выводит из него доступность самого factory. Запрет лобби (`IsRestricted`) — отдельная таблица, её `BuildableCategory` не отражает | FAF `1fc43b8`, `lua/aibrains/components/FactoryManagerBrainComponent.lua:48–170`, `lua/sim/Unit.lua:522–549`, `lua/sim/units/FactoryUnit.lua:45–83,172–188`, `lua/game.lua:171` | mock per-unit слой: `tests/test_v133_tiers.py`; армейский слой построения factory в mock не моделируется; в игре не проверено | нет логов | **A-src** |
| E-42 | Движок — не стоковая 5.0, а Lua 5.0 «FAF version» (LuaPlus 5.01 build 1081): `#` = комментарий до конца строки, `^` = XOR, есть `continue`, `!=`, `& \|`, `<<`, `>>`, `0x`-литералы и метатаблица строк (`s:sub(2)`). Код мода остаётся в рамках стоковой 5.0 и этим не пользуется: `x^2` в игре — молчаливый XOR, а `#t` — молчаливое удаление остатка строки | `FAForever/lua-lang` (README, `HISTORY`, `src/llex.c:351`, `src/lparser.c:651,768,778`), `FAForever/fa` `docs/development-start-here/lua-syntax.md`, `AGENTS.md:27`, `engine/Library.lua:230` | `tests/test_lua50_compatibility.py: test_no_luaplus_only_syntax` (без бинарника) | 4/4 источника согласны; игрового замера нет | **A-src** |
| E-41 | В стандартном Lua 5.0 нет не только операторов `%`/`#` и `goto`, но и целого ряда функций: `string.match`, `string.gmatch`, `table.unpack/pack/maxn`, `math.fmod`, `math.huge`, `select`, `module`, `load`, `rawlen`. Отказ бывает двух видов — на разборе (файл не импортируется) и на вызове (`attempt to call a nil value`), поэтому проверять надо оба | разбор: `game_28282304` (v28), v143…v157 (`%` в `ui.lua`); вызов: v121 (`math.fmod`), v148 (`string.match`) | `tests/test_lua50_compatibility.py` читает **архив**: разбор всех файлов настоящим Lua 5.0, список запрещённых вызовов 5.1 (работает без бинарника), сверка каждой пары «библиотека.функция» с 5.0; `tests/test_v158_lua50.py`, `tests/test_v159_lua50_api.py` | 23/23 файла архива + 27/27 вызовов | **A** (стоковая 5.0) / **B** (какие расширения даёт игровой LuaPlus) |
| E-43 | Переменные `for` в Lua 5.0 (и в Lua движка) **одни на все итерации**: объявляются до блока тела (`forbody → adjustlocalvars` перед `enterblock`). Замыкание, созданное в теле цикла и вызванное **после** него, видит не «свою» итерацию, а конечное состояние: у `for k,v in ipairs/pairs` — `nil` (`OP_TFORLOOP` пишет в переменные результат последнего вызова итератора), у `for i=1,n` — последнее значение `n` (`OP_FORLOOP` не меняет индекс при выходе). Lua 5.1 (Lupa в тестах) даёт каждой итерации свою переменную, поэтому mock такие обработчики не ловит | `ui.lua:2635` (строки траекторий: `index`=4 у всех четырёх — клик не выбирает вторую траекторию, скрин v172) и `ui.lua:2732` (иконки Move/Attack/Patrol: `definition`); `FAForever/lua-lang` `c331e24` `src/lparser.c:1041–1057`, `src/lvm.c:732–771`, `src/ldo.c:278–293` | запуск `docs/evidence/raw-extract/lua50-for-closures.lua` на стоковой Lua 5.0 (коммит из CI): `nil/nil nil/nil nil/nil`, `3 3 3`; с `local def=definition` в теле — `move/1 attack/2 patrol/3`; разбор — `docs/evidence/version-174-owner-ui-feedback.md` | исходник движка + стоковый прогон + игровой лог `game_28338422` (13/13 `trajectory_point_add` без `waypoint`, `click_failed` нет: в LuaPlus чтение поля у `nil` в обработчике не упало) | **A** |
| E-44 | `GetUnitsInRect(x0,z0,x1,z1)` на **пустом** прямоугольнике возвращает `nil`, а не `{}`: аннотация `engine/Sim.lua` даёт `Unit[] \| nil`, и все вызовы в `fa` читают `nil` как «юнитов нет» (`if units then … end`). `nil` — ответ, а не отказ; отказ вызова — это ошибка под `pcall` или не-таблица | FAF `engine/Sim.lua:707–711`; `lua/ScenarioFramework.lua:345–348, 367–369, 393–395, 1794–1800, 2317–2318`; `lua/sim/ScenarioUtilities.lua:1992–1993, 2019–2020`; `lua/SimUtils.lua:746–747` | `pickupTarget` (`runtime.lua`, v175): `nil` → `none`, исключение/не-таблица → `unreadable`; `tests/test_v175_audit.py` | `game_28338422`: 13/13 кликов по земле давали `trajectory_pin_unavailable reason=unreadable` (v173/v174 считали `nil` отказом); `game_28335609` — то же | **A-src** (семантика по исходникам `fa` + лог согласуется; прямого замера `{}`-vs-`nil` в игре нет) |
| E-45 | `ipairs` движка — **одна** C-функция и для старта, и для шага цикла: без второго аргумента возвращает тройку `(ipairs, t, 0)`, а при **любом** втором аргументе (число, таблица — тип не проверяется) работает как шаг и возвращает `(i, t[i])` либо ничего. Поэтому `for … in ipairs(f())`, где `f()` отдаёт несколько значений, передаёт второе значение как «шаг»: `for` получает число или `nil` вместо итератора и падает `loop over expected but got nil` (пустой список) или вызовом числа. Lua 5.1 в тестах лишний аргумент игнорирует и этого не ловит. `ipairs(nil)` — `bad argument #1`; `for … in nil` тоже падает (LuaPlus не прощает) | `runtime.lua:3109` (v175, `ExperimentalSuggest`: `ipairs(self:WaveSquads())`, а `WaveSquads` с v175 возвращает `(list, forming)`); `Draiget/scfa-re` `src/lua/LuaObjectBaseLib.inl` (`luaB_ipairs`), `src/lua/LuaObjectVm.inl` (`kOpTForPrep`: не вызываемое значение → `luaG_typeerror(… "loop over")`); `ThomasMonkman/rts-core-engine` `docs/research/probe-sweep-2026-11/api.md` (L3: `for k,v in nil do` падает) | страж `tools/check_fa_ipairs_arguments.py` (v175 → 5 находок, v176 → 0, самопроверка 19 форм); `tests/test_v176_audit.py`: движковый `ipairs` в harness — v175 падает на той же строке 3109, v176 отдаёт снимок | `game_28340317`: первая `status_failed` на tick 7272 (строка 5566, сразу после `experimental_registered id=83`), далее 45 предупреждений (одно на 100 тиков) и 525 `response=status_unavailable` до конца игры (`PSG-000538`); панель — «Не удалось обновить каталог» | **A-src** (исходники реконструкции движка + игровой лог согласуются; стоковая Lua 5.0 здесь не показатель — её `ipairs` возвращает отдельный итератор) |
| E-46 | `commandmode.OnCommandIssued(command)` (UI) вызывается движком **только** для приказов, выданных игроком из интерфейса: `UI_OnCommandIssued` строит объект команды и зовёт обработчик из путей `ISSUE_*`/`UserCommandIssue`; сим-приказы (`IssueMove`, `IssueAttack`, автоатака оружия, приказы ИИ) туда не попадают. Объект несёт `CommandType` (строка `UserCommandType`: `'Move'`, `'FormMove'`, `'AggressiveMove'`, `'Attack'`, `'Patrol'`…), `Clear` (`false` при Shift-очереди), `Units` (UserUnit[] самой команды), `Target{Type,Position,EntityId}`, `Blueprint`, `LuaParams`. Поэтому в сим-очереди нельзя отличить клик игрока от приказа движка, а UI-хук — можно; ритм кликов — правило владельца (v179) | `game_28341001` (v177): 227 `control_taken … was=type=10` у авиагруппы 6 без единого `order_hint_submit` рядом (интервалы 0/9 тиков), владелец ганшипам не приказывал; 80 `was=type=35` в тике 13299 ровно после одного `order_hint_submit ids=64` | `Draiget/scfa-re` `src/moho/sim/CWldSessionCommands.cpp` (`UI_OnCommandIssued` ~2477, `BuildUserScriptCommandObject` ~2327, вызовы из `ISSUE_*` ~1034/1135/2088), `src/moho/sim/UserCommandIssue.cpp` ~641/816/830/902; FAF `lua/ui/game/commandmode.lua` (`OnCommandIssued`, `UserCommandType`); v179: `tests/test_v179_audit.py` (хинт несёт `Units/CommandType/Clear/tick`; жест на harness) | 2/2 лога + реконструкция движка | **A** (поля `CommandType`/`Units` подтверждены в `game_28342505`: 633 `order_hint_submit … kind=Move/Patrol/Guard/BuildMobile/…`, 10 `player_order`) |
| E-47 | `table.getn` движка — это `luaL_getn` Lua 5.0: сначала поле `n`, потом **weak-таблица размеров** реестра, и только потом счёт до первого `nil`. `table.insert`, `table.remove` и `table.setn` записывают длину в эту таблицу (`luaL_setn`), и с этого момента прямое `t[table.getn(t)+1]=v` её **не двигает**: новый слот невидим для `getn`, `ipairs`, `table.concat`, `table.sort`, а следующее такое присваивание пишет в тот же слот. Lua 5.1 (Lupa в тестах) считает границу и ничего такого не показывает. `table.sort` длину не записывает | `trajectory.lua:634` (v141…v179, `trajectory_delete`: `table.remove(state.order, …)`, потом `state.order[size+1]=id` в `trajectory_create` — список пуст, тумблер отвечает `empty`), `trajectory.lua:731` (`t.groups` после снятия группы), `runtime.lua:7527` (окно кликов v179 замерзает после четвёртого клика), `runtime.lua:5189` (`g.waveSquads` после одного освобождения). Lua 5.0 `lauxlib.c:266–310` (`luaL_setn`/`luaL_getn`, `getsizes`), `ltablib.c` (`tinsert`/`tremove` зовут `luaL_setn`); `Draiget/scfa-re` `src/lua/LuaObjectVm.inl:95–175` (те же три источника длины), `src/lua/LuaObjectStringLib.inl:1177–1238` (`LuaTableInsert`, `LuaTableRemove`), `src/lua/LuaObjectTableMathLib.inl:198–199`, `tests/lua/LuaTableLibTests.cpp:3–5` | стоковая Lua 5.0 (`tests/test_v180_audit.py: StockLua50Tests`): v179 → `listed 0`, `toggle trajectory_invalid:empty`, `assigned false`; v180 → `listed 4`, `assigned true`; shim `tests/fa_lua.py` (`FaLuaRuntime`) совпадает с бинарником на 12 пробах и на обоих overlay; цепочка регрессии v180 (`tests/test_v180_regression.py`) идёт под shim; страж `tools/check_fa_table_length.py` (v179 → 4 таблицы, v180 → 0, самопроверка 13 форм) в `tests/test_lua50_compatibility.py` и `tests/test_v180_package.py` | `game_28342505` (v179): `trajectory_delete id=1` на строке 9016, затем четыре `trajectory_create` → `trajectory_ok` (9091/9240/9459/9618) и два `trajectory_toggle` → `trajectory_invalid reason=empty` (9399/9415), `tracks=0`; владелец: «траектория пропала» | **A** (исходники 5.0 + реконструкция движка + стоковый прогон + игровой лог) |
| E-48 | Память Lua 5.0 движка — одно 32-битное адресное пространство на весь процесс (потолок ≈1.5 ГБ, строка `Heap: порог / занято` раз в минуту; порог = `2 × занято` после полной сборки по `checkSizes`), и у неё две статьи расхода, которые тесты на Lupa не показывают: **vararg-вызов строит таблицу `arg` на каждый вызов** (160 байт; обёртка `D.Wrap` v181 стоила 1008 байт на вызов — пять `arg` и две сдвинутые таблицы — на каждом `own()`/`queue()` каждого юнита), и **таблица с ключом-юнитом без weak/prune/вытеснения держит юнит и всё, на что он ссылается, до конца партии** (`idleDepartures`: потолок 8192 съедали трупы, +0.87 МБ за 150 тиков churn в harness). `out of memory` — отказ одного клиента, сим-решение по нему — десинк | `game_28342505` (SCD v66: `scan failed: out of memory` на 1.501G/1.080G, 17 десинков; занятое +5.2 МБ/мин без единого падения; PSG без ошибок); SCD PR #63 (четыре механизма: churn замыканий, колбэки на объект, таблицы без prune, работа после OOM) | стоковая Lua 5.0 (`tests/test_v182_memory.py: StockLua50Cost` — 1008 → 336 байт), harness churn (`HeapPlateauAfterChurn`: v181 2.66→5.25 МБ за 4 раунда, v182 плато ~2 МБ), обход держателей с учётом `__mode` (`tools/memory_probe.py`); `docs/research/SCD-MEMORY-LEAK.md` | 1/1 лог + реконструкция движка + замеры | **A** (цена форм вызова и удержание) / **B** (вклад PSG в кучу той партии: прямого замера нет, в v182 добавлены `heap_kb`/`departures` в `[PSG_PERF] sim`) |

## 2. Карточки: как применять

### E-1. `type()` родной функции = `cfunction`
- **Замечено:** `game_28292578.log`: `warning: [PSG_PLAYTEST] group=1 event=influence_queue_rejected factory=11 reason=count_api_missing detail=cfunction`, затем `production status=off`.
- **Проверено:** `tests/test_v110_cfunction.py` подменяет `type()` так, что **любая** функция — `cfunction`, и требует работающий мод; в v110 печатается `api LOG=cfunction,…`.
- **Совпадения:** 1/1 игровой лог, контрпримеров нет; reference-source FAF подтверждает отдельный тип.
- **Применять:** любая проверка «это функция?» на значении из движка — только через `callable(v)` (`function` **или** `cfunction`). Для значений-таблиц с `__call` правило **не** покрыто (открытый вопрос O-1).

### E-2. `import()` возвращает окружение модуля
- **Замечено:** `game_28292236` — ни одной строки `[PSG_PERF]`, кроме `sim_init`: модуль «загрузился», но его `return M` никто не увидел.
- **Проверено:** mock-тест `sim_init status=ok` + аксессоры `GetPerf()`, `GetChainDiagnostics()`; **игрового подтверждения появления `[PSG_PERF] ui_frame` пока нет** (в обоих логах его глушил ещё и E-1).
- **Применять:** каждый модуль обязан отдавать глобальный аксессор; читать `import(...)` только через `rawget(module,'Accessor')`.

### E-3/E-4. Строгие глобалы и разные окружения
- **Замечено:** `game_28270502` — `route_diagnostics.lua(18)` в ошибке каждый кадр (~100 раз), `ui_observation=none` в каждом `no_route_source`.
- **Проверено:** после перехода на `snapshot.tick` и `rawget(_G,…)` в `game_28292578` — **0** `Error running OnFrame`.
- **Применять:** в UI-модулях нет сим-API; читать глобалы только `rawget(_G,'LOG')` и проверять наличие; отсутствие глобала — штатная ветка, а не исключение.

### E-5/E-6/E-7. Значения из движка не такие, как ожидается
- мёртвый handle бросает, а не возвращает `nil` (`game_28269179`);
- `IsUnitState('Idle')` — неверное перечисление (`game_28281570`);
- `EntityId` может быть строкой (`game_28280562`).
- **Применять:** каждое чтение — в `D.Pcall`, каждое сравнение id — через `SameEntityId`, состояние простоя — по пустой очереди и `Busy`, а не по `'Idle'`.

### E-8/E-9/E-15. Маршрут и Patrol
- сим-очередь фабрики Patrol не показывает; UI-очередь (`UserUnit`) показывает;
- движок сам ставит rally первой записью Patrol — не удалять её;
- «неизвестно» нельзя трактовать как «пусто».
- **Применять:** два источника + подтверждённый маршрут с журналом `route_kept`, `observe_*` (v110) и явными причинами отказа.

### E-10/E-11. Производство
- блокировка очереди до схода с пада морит слот — не блокировать;
- `IssueBuildFactory` при успехе может вернуть `nil` — судить по факту постройки, а не по handle.
  v183: во всех игровых логах ответ был `nil` (1071/1071), т.е. ожидание «handle завершён»
  в игре никогда не работало, а «следующий тип — после первого» на деле означало «когда
  очередь завода пуста». v183 заказывает все типы отряда за один проход; список handle-ов
  (`p.waiting={list={…}}`) — на случай движка, который их всё же выдаёт.
- **Применять:** «намерение → вызов → сверка по факту», без ретраев по таймеру на неопределённом результате.
  Сверка должна быть и **видимой**: v116 ведёт `handlelessPending[bp]` для
  заявок без дескриптора, списывает её теми же наблюдёнными стартами, что и
  `issued`, пишет `event=production_handleless_reconciled` и печатает
  `handleless={bp=n}` в `production status=`/`[PSG_RECOVERY]`; незакрытая
  часть не даёт выбросить журнал мёртвой фабрики
  (`tests/test_v116_lua50.py`, `docs/evidence/version-116-reconciliation.md`).

### E-12/E-13/E-14. Латчи и ожидание
- любой latch на транзиентном условии обязан переоцениваться каждый тик;
- нельзя возвращаться из тика раньше, чем выставлено «что именно ждём»;
- подтверждённый маршрут живёт до явного изменения, а не до истечения таймера.
- **Применять:** «замороженная группа» — это всегда баг мода, а не движка; в логе это `reason=<одно и то же>` часами.

### E-16/E-17/E-18. MAUI
- не делать контрол родителем самого себя (circular `Top`/`Bottom` → фатальный дамп);
- не обходить штатный `HandleEvent` — теряется `ButtonRelease`;
- не передавать пустую строку в `SetTexture` (`GetResource: Invalid name`).
- **Применять:** `Place()` проверяет `parent==child`; `HandleEvent` только оборачивается; путь иконки проверяется до вызова. Неполнота фикса E-18 — открытый вопрос O-2.

### E-31. Кто переопределяет blueprint-ы и как это доказать по логу
- FAF печатает два разных списка: лобби (`Active mods`, uids из `GpgNetSend GameMods`) и игру
  (`Active game mods for blueprint loading`) — порядок в них может отличаться;
- цепочка `Hooked /lua/system/Blueprints.lua with …` показывает только тех, кто реально
  переопределяет blueprint-ы, и идёт в порядке этого списка;
- строка `Blueprints Loading: modded files from "<Mod>"` доказывает, что мод применил свои файлы.
- **Применять:** прежде чем обвинять мод в «перебивании» чужого, сверить: (1) есть ли у него
  hook `system/Blueprints.lua`, (2) есть ли `modded files from "<Mod>"`, (3) в каком порядке идут
  чужие хуки. Отсутствие пункта (1) у мода означает, что стоимость/параметры blueprint-ов он
  менять не может по построению.

### E-32. Игровой LuaPlus и совместимость с Lua 5.0

Ревизия v112: отсутствие `math.huge` в логе не доказывает точную версию движка или отсутствие всех расширений LuaPlus. Lua 5.0 используется как консервативная база; см. `docs/evidence/version-112-lua-compat.md`. Полный измеренный состав библиотеки и замены — **E-41**; здесь остаётся только вывод про бесконечность и NaN. Компиляция стандартным интерпретатором проверяет синтаксис, но не подтверждает игровые API.
- в исследованной игровой среде отсутствовал `math.huge`; в стандартном Lua 5.0 также нет `table.pack` и `math.fmod`, а `math.mod` есть. Состав расширений других сборок LuaPlus требует отдельной проверки;
- проверка «значение не бесконечность» делается числовой границей (`x>4096`), NaN — через `x~=x`;
  `x==math.huge` в игре падает с `attempt to perform arithmetic on field 'huge' (a nil value)`.
- **Применять:** перед сборкой — прогон `tests/test_v111_lua50.py` и полного набора с `LUA50`;
  любое новое поле стандартной библиотеки сверять с таблицей E-41 (M-6).

### E-29/E-30. Кто играет и цена upvalue
- армию игрока в UI берём из `GetFocusArmy()`; `GetCurrentCommandSourceArmy()` годится только как подсказка и может залипнуть после смены стороны;
- 32 upvalue — не «стилистика»: превышение всплывает в игре как отказ импорта модуля, после которого ломаются и события движка.
- **Применять:** состояние мода — в таблице (`S`, `self`), а не в замыканиях; компиляция стандартной Lua 5.0 — обязательная проверка перед сборкой.

### E-26/E-27/E-28. Патруль как нативная очередь
- цикл патруля — это ротация очереди движком, а не «вечный приказ»: замыкать маршрут точкой P1 нельзя;
- одна точка патруля без соседей исчезает при завершении;
- `IssueFormPatrol` без валидной формации не двигает юниты и не даёт ручки на ноги маршрута.
- **Применять:** копию маршрута выдавать как `FormMove` для Move-шагов и `FormPatrol` для Patrol-шагов; успех проверять по факту (позиции/очередь), а не по возвращённому объекту.

### E-33. Числовые часы движка: `GetGameTime()` — строка

`GetGameTime()` объявлена в `engine/User.lua` как возвращающая **форматированную
строку**, а не число (`Returns a formatted string displaying the time the game
has been played`; FAF печатает её в UI: `ui/dialogs/score.lua:128`,
`ui/game/objectives2.lua:122`). Проверка `type(GetGameTime())=='number'` в игре
никогда не проходит. Чисел-секунд у движка несколько: `GetGameTimeSeconds()`
(игровое время, шаг раз в тик; `engine/Core.lua`), `GetSystemTimeSeconds()` и
`CurrentTime()` (стена; `engine/User.lua`), `GetSystemTimeSecondsOnlyForProfileUse()`
(sim-часы профилирования, которыми пользуется сам FAF `lua/SimCallbacks.lua`).
`os.clock` в игровом окружении может отсутствовать.

- **Замечено:** `game_28292730` — троттлинг order-hint в v111 не сработал ни
  разу (182 `order_hint_wrapper status=invoked`, **0** `repeated=` во всех 14
  логах) именно из-за `type(GetGameTime())=='number'`; `[PSG_PERF]` писал
  `clock=nil,available=false` → `Perf.Add/Since` no-op, `ui_work` без времён.
- **Применять:** для секундных интервалов/`Since()` брать wall-clock
  (`GetSystemTimeSeconds`/`CurrentTime`, в sim — `GetSystemTimeSecondsOnlyForProfileUse`),
  а `GetGameTime()` разбирать как `H:MM:SS`/`MM:SS`, если только он доступен;
  `GetGameTimeSeconds()` годится для игровых таймеров, но НЕ для замера
  стоимости внутри тика (шаг 1 тик → 0.00). Глобалы читать через
  `rawget(_G,…)`: окружение модуля пробрасывает в строгий `_G`, который бросает
  ошибку на отсутствующем имени.
- **Проверено:** `tests/test_v114_lua50.py` (моки + стандартный Lua 5.0);
  `docs/evidence/version-114-clock.md`. Достоверность **A** для типов API
  (`engine/User.lua`, FAF UI), **B** для конкретных имён, доступных в данной
  сборке LuaPlus.

### E-34. `math.mod` в Lua 5.0 — C `fmod`: остаток со знаком делимого

Lua 5.0 не имеет оператора `%` (не парсится; запрещён
`tests/test_lua50_compatibility.py`), а `math.mod(x,y)` — это C `fmod`:
остаток принимает знак делимого — **`math.mod(-3,8) == -3`**. Любая формула
`math.mod(a-b,n)` при `a<b` возвращает отрицательное число, и сравнение
`d < порог` срабатывает всегда. Окружение игры — Lua 5.0 (LuaPlus),
`lupa.lua51` воспроизводит ту же семантику.

- **Замечено:** `game_28300326` (v118): подбор кольцевых слотов считал
  `math.mod(cand-k,8)` — при занятых слотах `{1,4,7}` отрицательная
  «дистанция» блокировала все кандидаты → 58× `ring_slots_busy`, ни
  одного dispatch за ~10 минут, «ни один сквад не собрался»
  (`docs/evidence/version-119-ring-slot-deadlock.md`).
- **Применять:** сдвиги/дистанции по модулю считать знакобезопасно —
  `d=a-b; if d<0 then d=d+n end; if d>n/2 then d=n-d end` (без `%`);
  `math.mod` применять только к неотрицательным аргументам (паттерн
  `math.mod(x,n)+1` у курсоров — норма, x≥0).
- **Проверено:** `tests/test_v119_lua50.py` — регрессия на rally-118
  (вечный `ring_slots_busy`) и фикс на rally-119 (`slotClear`), стоковый
  Lua 5.0 (codeload `762c7370…`) и `lupa.lua51`. Достоверность **A**:
  семантика языка воспроизведена на двух интерпретаторах + игровое
  наблюдение.

### E-35. Очередь команд движка не гарантирована по форме: валидация снимка — построчная

Формой `GetCommandQueue()` владеет движок: числовые ключи могут содержать
дыры, рядом встречаются нечисловые ключи, у отдельных записей — битая
`position` (в том числе dict-форма `{x=,y=,z=}` вместо массива) или битый
`ID`. Целочисленные проверки на **всю** очередь (`k>n`, `entries~=n`,
код v100) отклоняют целую выборку из-за одной аномалии — для наблюдателя
это неотличимо от «игрок удалил маршрут», и группа навсегда теряет источник
маршрута.

- **Замечено:** `game_28300726` (v120): все **57** выборок авиа-завода —
  `status=invalid` (у наземных заводов — `ok`), `confirmedRoute` не
  сформировался, группа в `reason=no_route` ×262 до конца прогона
  (`docs/evidence/version-121-air-route-observation.md`). Точный триггер
  старый код не логировал — его отыщет ограниченный
  `WARN capture_invalid check=` из v121.
- **Применять:** engine-очереди собирать плотно (pairs → отсортированный
  dense-список) и валидировать запись за записью: битая запись исключает
  только себя; статус `empty` выставлять только когда полезных записей не
  было вовсе **и** аномалий нет (иначе `invalid`): `empty` в хранилище
  активно чистит `confirmedRoute` (контракт v103). Отказы — ограниченным
  WARN с контекстом, без молчаливого отклонения всей выборки.
- **Проверено:** `tests/test_v121_lua50.py` — 12 фикстур (дыры, лишние
  ключи, битые запись/позиция/ID, dict-позиция, троттлинг WARN), полный
  набор 1511 OK. Достоверность **B**: подтверждено mock-тестами;
  игровое подтверждение — следующий прогон (чек-лист в evidence v121).

### E-41. Стандартная библиотека Lua 5.0: два вида отказа — разбор и вызов

Движок — **Lua 5.0 «FAF version»** (LuaPlus 5.01 build 1081; см. E-42), и его
библиотека проверяема по исходникам: `FAForever/lua-lang` (списки `luaL_reg`) и
аннотация FAF `engine/Library.lua:225–262`. Набор допустимого в моде измерим:
23 файла архива и каждая пара «библиотека.функция» сверены со **стоковой**
Lua 5.0 (сборка CI, codeload `762c7370`, `Lua 5.0 Copyright (C) 1994-2003
Tecgraf, PUC-Rio`). Стоковая 5.0 — это подмножество движка по библиотеке:
всё, что проходит страж, движок примет. Обратное неверно, поэтому проверяем по
стоковой.

**Разбор (файл не импортируется вовсе, вместе с ним умирают все обработчики):**
нет оператора `%`, нет `#`, нет `goto`/`::метки::`, нет `+=`/`-=`, нет `//`, `~`,
`<<`, `>>`.

**Вызов (файл грузится, падает только сработавшая ветка): нет функций:**

| Нет в 5.0 | Замена |
| --- | --- |
| `string.match` | `string.find` с захватами: `local _,_,cap=string.find(s,pat)` |
| `string.gmatch` | `string.gfind` |
| `table.unpack` / `table.pack` | `unpack` / литерал или `table.getn` |
| `table.maxn` | счётный цикл |
| `math.fmod` | `math.mod` (это C `fmod`, знак делимого — см. E-34) |
| `math.huge` | числовая граница (`x>4096`), NaN — `x~=x` |
| `select` / `module` / `load` / `rawlen` | `arg`, таблица модуля вручную, `loadstring`, `table.getn` |

То же самое говорит движок: в `FAForever/lua-lang` списки `luaL_reg` содержат
`find`/`gfind` (без `match`/`gmatch`), `mod`/`pow` (без `fmod`/`huge`), `unpack`
(без `select`/`module`/`load`/`rawlen`); `engine/Library.lua` помечает имена 5.1
как `= nil`. Единственное расхождение — сам FAF использует `string.match` в
`lua/system/repr.lua:49`: либо ветка мёртвая, либо бинарник даёт больше. Поэтому
на `string.match` не полагаемся (v159 перевёл его на `string.find`).

Есть и работает: `math.mod`, `math.pow`, `math.pi`, `math.floor`, `string.find`,
`string.gfind`, `string.gsub`, `string.format` (включая `%q`), `string.rep`
(включая разделитель), `string.sub`, `table.getn/insert/remove/concat/sort/foreach`,
`unpack`, `loadstring/loadfile/dofile`, `require`, `newproxy`, `gcinfo`,
`os.clock/time/exit/getenv`, `io.open`, `coroutine.*`, `setfenv/getfenv`, `xpcall`,
`setmetatable`.

- **Замечено:** разбор — `game_28282304` (v28: `math.floor(id) % 11` в
  `SimCallbacks`); v143…v157 — `%` в `ui.lua`, из-за чего **вся панель мода в
  игре не поднималась** пятнадцать версий. Вызов — v121
  (`route_diagnostics.lua`: `math.fmod`), v148 (`runtime.lua`:
  `string.match` в ожидании проходимой траектории).
- **Почему не ловили:** тесты идут на `lupa.lua51`, где всё это есть (M-6);
  наборы `Lua50Tests` выполняются только при заданной `LUA50`, а локально её не
  задают; статический страж до v158 сканировал `mods/current` (заморожен на v82),
  то есть не видел ни одного оверлея, уходившего в архивы с v83.
- **Применять:** любое новое обращение к стандартной библиотеке — сначала
  посмотреть в таблицу выше; «прошло тесты» ничего не значит без `LUA50`.
  Перед коммитом: `LUA50=/tmp/lua50/lua python tools/run_checks.py full --jobs 4`
  (без `LUA50` раннер печатает предупреждение, что движковые проверки пропущены).
  Собрать бинарник: `curl -fsSL
  https://codeload.github.com/lua/lua/tar.gz/762c7370376dbd13cd8aeb4d8c8da0bb153269c3
  | tar xz`, затем `make lua`.
- **Проверено:** `tests/test_lua50_compatibility.py` (разбор архива, статический
  список запрещённых вызовов — работает без бинарника, динамическая сверка всех
  пар «библиотека.функция» с 5.0, и случай на `math.huge`, доказывающий, что
  проверка не пустая), `tests/test_v158_lua50.py`, `tests/test_v159_lua50_api.py`;
  `docs/evidence/version-158-lua50-modulo.md`,
  `docs/evidence/version-159-lua50-api.md`. Достоверность **A** для стоковой
  Lua 5.0 (измерено), **B** для состава расширений игрового LuaPlus (E-32
  показывает, что `math.huge` в конкретной сборке отсутствовал).

### E-42. Движок — Lua 5.0 «FAF version», а не стоковая 5.0

`FAForever/fa`, `docs/development-start-here/lua-syntax.md`: «In Supreme
Commander: Forged Alliance we have **LuaPlus version 5.01 with build number 1081
from February 2024**. This is not to be confused with Lua++». `AGENTS.md:27`:
«GPG-modified LuaPlus 5.0, not 5.1+». `engine/Library.lua:230`:
`_VERSION = "Lua 5.0.1"`. Исходники самой Lua движка — `FAForever/lua-lang`,
`HISTORY`, раздел «Changes from version 5.0 to FAF».

**Разбор отличается от стоковой 5.0 в обе стороны:**

| Конструкция | Стоковая 5.0 | Движок | Последствие для мода |
| --- | --- | --- | --- |
| `#` | ошибка | комментарий до конца строки (`llex.c:351`) | `#t` молча съедает остаток строки — хуже ошибки |
| `%` | ошибка | устаревший upvalue-синтаксис (`lparser.c:651`) | файл не грузится («global upvalues are obsolete») — так и было в v143…v157 |
| `^` | степень | **XOR** (`lparser.c:768`) | `x^2` — молча неверный результат; степень это `math.pow` |
| `& \| << >>` | ошибка | битовые (`lparser.c:778–779`) | код непереносим, тесты его не проверят |
| `!=`, `continue`, `0xNN` | ошибка | есть | то же |
| `s:sub(2)` | ошибка | работает (метатаблица строк) | код не соберётся на стоковой 5.0 |

**Применять:** код мода держим строго в подмножестве стоковой Lua 5.0 — тогда
движок его примет. Запрещённое синтаксис-множество проверяет
`tests/test_lua50_compatibility.py: test_no_luaplus_only_syntax` (работает без
бинарника): `%`, `#`, `^`, `&`, `|`, `<<`, `>>`, `!=`, `continue`, `0x`, `{&`.
Особенно `^`: это единственная конструкция, которая в игре не падает, а тихо
считает другое.

- **Источники:** `FAForever/fa` `d07fb4d` (`docs/development-start-here/lua-syntax.md`,
  `AGENTS.md:27`, `engine/Library.lua:225–262`), `FAForever/lua-lang` `c331e24`
  (`HISTORY`, `src/llex.c`, `src/lparser.c`, списки `luaL_reg`). Разбор —
  `docs/research/FAF-LUA-ENGINE.md`.
- **Проверено:** страж выше; игрового замера `_VERSION` и наличия имён в
  конкретном бинарнике нет — это открытый вопрос O-11. Достоверность **A-src**.

### E-43. Переменные цикла `for` общие для всех итераций: замыкание после цикла видит `nil` или последнее значение

- **Замечено:** `experiments/rally-173/PlatoonSquadGenerator/lua/ui.lua:2635–2637` —
  четыре строки списка траекторий создаются в `for index=1,4`, обработчик клика
  читает `index`; `ui.lua:2732–2745` — три иконки Move/Attack/Patrol создаются в
  `for index,definition in ipairs(waypointButtons)`, обработчик читает
  `definition.waypoint`. Владелец (скрины 2026-12-27/28): вторую траекторию нельзя
  выбрать кликом; на все иконки курсор — патруль, в списке у всех точек `Move`.
- **Почему:** в Lua 5.0 `forbody` вызывает `adjustlocalvars(ls,nvars)` **до**
  `enterblock` тела, то есть переменные цикла живут весь цикл и у всех итераций
  одна ячейка; `OP_CLOSE` для неё выполняется после цикла. К этому моменту
  `OP_TFORLOOP` уже записал в переменные результат последнего вызова итератора
  (`nil`), а `OP_FORLOOP` оставил в индексе последнее значение. Lua 5.1 вводит
  блок на каждую итерацию — поэтому Lupa в тестах показывает «правильные» значения.
- **Проверено:** стоковая Lua 5.0 (тот же коммит `762c737`, что собирает CI;
  скрипт `docs/evidence/raw-extract/lua50-for-closures.lua`): замыкания после `for k,v in ipairs` → `nil/nil`, после `for i=1,3` → `3 3 3`;
  с `local def=definition` внутри тела → `move/1 attack/2 patrol/3`. Исходник Lua
  движка `FAForever/lua-lang` `c331e24` (`src/lparser.c:1041–1057`,
  `src/lvm.c:732–771`, `src/ldo.c:278–293`) в этих местах совпадает со стоковой 5.0
  (добавлен только `continue`). Игровой лог `game_28338422` (v174, 2026-12-28):
  `click_failed` нет ни одного, а на все 13 `trajectory_point_add` сим отвечает
  `trajectory_pin_unavailable` — пин пробуется только при `waypoint` не `move`/не
  `patrol`, значит `data.waypoint` был `nil` во всех 13 случаях. Верна вторая ветка
  таблицы раздела B: в LuaPlus движка `definition.waypoint` при `definition==nil` не
  падает в этом обработчике, а `ArmTrajectoryPoint(t,nil)` ставит точку без типа
  (`docs/evidence/version-174-owner-ui-feedback.md`, «Лог 28338422»).
- **Применять:** в теле `for` любое замыкание, которое переживёт итерацию
  (обработчик кнопки, `ForkThread`, callback), читает только **локальные копии**
  переменных цикла (`local at=index`, `local def=definition`), а не сами
  переменные. Немедленно вызываемые `D.Pcall(function() … end)` внутри итерации
  безопасны. Страж — `tools/check_lua50_for_closures.py` (токенизатор: замыкание
  в теле `for`, читающее переменную цикла, не вызванное немедленно), подключён в
  `tests/test_lua50_compatibility.py`: на архиве v175 находок нет, на v174 ровно
  `ui.lua:2635` и `ui.lua:2732`. Исправлено в v175 локальными копиями
  (`local rowIndex=index`; `local slot,waypoint,key,texture=…`).

### E-44. `GetUnitsInRect` на пустом прямоугольнике возвращает `nil`, и это ответ «никого», а не отказ

- **Замечено:** `game_28335609` (v172) и `game_28338422` (v174): каждый клик по
  пустой земле при постановке точки давал `trajectory_pin_unavailable
  reason=unreadable` — 13 из 13 в `28338422`, хотя точка ставилась (`response=
  trajectory_ok`). `pickupTarget` (v173/v174) писал `unreadable` на любой не-таблице,
  включая `nil`.
- **Почему:** аннотация движка `engine/Sim.lua:707–711` — `GetUnitsInRect(...):
  Unit[] | nil`. Собственный код FAF нигде не отличает `nil` от пустого списка:
  `lua/ScenarioFramework.lua:345–348` (`local units = GetUnitsInRect(rect); if units
  then …`), 367–369, 393–395, 1794–1800, 2317–2318; `lua/sim/ScenarioUtilities.lua:
  1992–1993, 2019–2020`; `lua/SimUtils.lua:746–747`. То есть для движка «никого в
  прямоугольнике» и есть `nil`.
- **Проверено:** по исходникам `FAForever/fa` (все семь мест читаются одинаково) и
  по логам (ответ приходил на каждый клик, ошибок `pcall` не было). Прямого
  игрового замера «`{}` или `nil` на пустом месте» нет — отсюда A-src.
- **Применять:** под `pcall`: `not ok` → отказ; `nil` → пустой результат;
  `type~='table'` → отказ. В v175 так читает `pickupTarget` (`pin=none` вместо
  `unreadable`); остальные вызовы (`rally`-проверка, `BIND_ADOPT`, `succession`)
  уже трактовали `nil` как «пусто» или сознательно как «неизвестно» (оценка
  `possible` для подсказки панели — там `nil` ничего не меняет).

### E-45. `ipairs` движка — одна функция для старта и для шага: `ipairs(f())` с двумя результатами ломает цикл

- **Замечено:** `game_28340317` (v175). Tick 7272: зарегистрирован первый экспериментал
  (`experimental_registered id=83`, строка 5564), и через две строки — первая
  `status_failed: … runtime.lua(3109): loop over expected but got nil` в
  `ExperimentalSuggest` (путь `service.Publish`). Снимок армии с этого момента не
  собирался ни разу: 45 предупреждений (одно на 100 тиков), 525 ответов
  `status_unavailable`, последний `errorId=PSG-000538`; панель показывала «Не удалось
  обновить каталог», все правки траекторий выглядели потерянными. Краша не было.
- **Почему:** строка 3109 в v175 — `for _,squad in ipairs(self:WaveSquads()) do`, а
  `WaveSquads` с v175 возвращает два значения `(list, forming)`. Lua раскрывает
  последний аргумент вызова полностью, так что движок получил `ipairs(list, forming)`.
  В LuaPlus (реконструкция `Draiget/scfa-re`, `LuaObjectBaseLib.inl: luaB_ipairs`)
  `ipairs` — одна C-функция: без второго аргумента она возвращает тройку
  `(_G.ipairs, t, 0)`, а с любым вторым аргументом считает себя **шагом** цикла и
  возвращает `(i, t[i])` или ничего (`rawgeti`; нечисловой аргумент читается как 0).
  Список полных отрядов в тот момент был пуст, функция вернула «ничего», и `OP_TFORPREP`
  (`LuaObjectVm.inl: kOpTForPrep`) увидел `nil` на месте итератора →
  `luaG_typeerror(... "loop over")`. При непустом списке упало бы на вызове числа —
  в любом случае цикл не работает. Та же причина делает опасным `for … in nil`
  (L3 в `rts-core-engine` probe-sweep) — там это тоже «loop over expected but got nil».
- **Почему тесты не поймали:** стоковая Lua 5.0 и Lua 5.1 реализуют `ipairs` иначе —
  отдельная функция-итератор, лишний аргумент старта игнорируется. Harness на Lupa
  исполнял v175 без ошибки. Ловится либо статически, либо движковым `ipairs` в harness.
- **Проверено:** `tools/check_fa_ipairs_arguments.py` (v175 — 5 мест: `runtime.lua`
  3109, 3241, 3335, 7934 и `ui.lua` 2679 `ipairs(TrajectoryList())`; v176 — 0;
  `--self-test` — 19 форм); `tests/test_v176_audit.py` ставит в harness `ipairs`,
  повторяющий движок: v175 падает на строке 3109, v176 собирает снимок и рендерит
  панель. `mods/current` (v82) содержит один такой вызов (`runtime.lua:2280`,
  `ipairs(self:Route(g))`) — там `Route` возвращает одно значение, baseline не трогаем.
- **Применять:** внутри `ipairs(...)` — только одно значение: локальная переменная
  (`local list=self:WaveSquads()`), скобки `ipairs((f()))` или `f() or {}`; никогда не
  передавать в `ipairs` второй аргумент; список для `for in` всегда таблица
  (`or {}`). Страж `check_fa_ipairs_arguments.py` входит в `tests/test_v176_audit.py`
  и `tests/test_v176_package.py` (каждый `.lua` архива).

### E-46. `OnCommandIssued` в UI — только приказы игрока; сим-очередь клик от приказа движка не отличает

- **Замечено:** `game_28341001` (v177). У воздушной группы 6 (ганшипы) 227 строк
  `control_taken … source=foreign_queue was=type=10 n=1` с интервалами 0–9 тиков и без
  единого `order_hint_submit` поблизости; владелец (2026-12-29): ганшипам атаковать не
  приказывал, «точка визуально была в воздухе, игроку такое не провернуть». Это Attack
  самого движка (оружие берёт цель), и по очереди `GetCommandQueue()` он неотличим от
  клика игрока — v138 возвращал юнит каждый раз. Напротив, 80 `was=type=35` в тике
  13299 пришли ровно после одного `order_hint_submit ids=64` — один attack-move владельца.
- **Почему:** реконструкция движка (`Draiget/scfa-re`, `CWldSessionCommands.cpp`):
  `UI_OnCommandIssued(units, data, doClear)` вызывается из путей выдачи приказов
  интерфейсом (`ISSUE_*`, `UserCommandIssue.cpp`), строит Lua-объект
  (`BuildUserScriptCommandObject`: `Units`, `Blueprint`, `Target{Type,Position,EntityId}`,
  `LuaParams`, `CommandType` — лексема `EUnitCommandType`, `Clear`) и зовёт
  `import('/lua/ui/game/commandmode.lua').OnCommandIssued`. Сим-функции `Issue*` и
  автоатака оружия этим путём не идут. Список строк `CommandType` — `UserCommandType` в
  `commandmode.lua` FAF (`'Move'`, `'FormMove'`, `'AggressiveMove'`, `'FormAggressiveMove'`,
  `'Attack'`, `'Patrol'`, `'Stop'`…); `Clear=false` при Shift-очереди.
- **Применять:** признак «это игрок» берётся из UI-хука, а не из сим-очереди. v179
  передаёт в хинте `ids` самой команды (`command.Units`, до 256), `kind=CommandType`,
  `clear`, `tick`, и сим считает клики Move/FormMove по юниту: три за 15 тиков — приказ
  игрока (правило владельца), одиночная чужая очередь — движок. Игровое подтверждение —
  `game_28342505` (v179): 633 `order_hint_submit … kind=` с полями движка (`Move` 87,
  `BuildMobile` 64, `None` 61, `Guard` 36, `AggressiveMove` 30, `Patrol` 26, `Repair`,
  `Stop`, `Nuke`, `BuildFactory`, `Attack` 13, `Upgrade`, `FormAggressiveMove` 9,
  `Reclaim`, `Script`, `DestroySelf`; `ids=1…12`), 10 `player_order … clicks=3 window=15
  kind=Move`, 33 `player_click`; `kind=nil` (движок объект не заполнил) не встретился ни
  разу. Автоатака движка по-прежнему видна как `control_taken … was=type=10 … clicks=0`
  (131 строка, все у army=1); один attack-move игрока army=8 по 74 удержанным юнитам —
  `was=type=35 … clicks=0` ×74 в тике 29047 (по правилу v179 attack-move в жест не
  входит; вопрос владельцу — `TODO.md`, v180).

### E-47. `table.getn` движка помнит длину, записанную `table.insert`/`table.remove`: рост по индексу после них невидим

- **Замечено:** `game_28342505` (v179, первая партия владельца на v179). Army=1:
  `trajectory_delete id=1` (строка 9016), затем четыре `trajectory_create`, и на каждый
  — `trajectory_ok` (9091, 9240, 9459, 9618); два `trajectory_toggle value=true` —
  `trajectory_invalid reason=empty` (9399, 9415); в снимке `tracks=0`. Владелец: «список
  пуст, хотя уведомления отвечали "создано"; траектория пропала». У army=8 траектория
  «вроде работала, но нестабильно» — назначение группы после снятия другой невидимо
  для `Assigned`, группа идёт своим маршрутом.
- **Почему:** в Lua 5.0 (и в LuaPlus движка) `table.getn(t)` — `luaL_getn`: поле `n`,
  иначе weak-таблица размеров из реестра (`getsizes`), иначе счёт до первого `nil`.
  `table.insert`/`table.remove`/`table.setn` вызывают `luaL_setn`, которая **записывает**
  длину в эту таблицу. После одного `table.remove(state.order, i)` длина `state.order`
  зафиксирована как `N-1`; `state.order[size(state.order)+1]=id` пишет в слот `N`, но
  `getn` по-прежнему отвечает `N-1`, `Snapshot` обходит `1..N-1`, тумблер видит пустой
  список, а следующий `create` пишет **в тот же** слот `N`. Та же пара «библиотека +
  индекс» на одной таблице: `t.groups` (unassign через `table.remove`, assign по индексу),
  окно кликов v179 (`clicks[size+1]=at`, потом `table.remove(clicks,1)` — после четвёртого
  клика окно замерзает на первых трёх, жест «3 за 15 тиков» не распознаётся),
  `g.waveSquads` (рост по индексу, освобождение через `table.remove` — после одного
  `no_leader`/`wave_off` следующий удержанный отряд не считается и не освобождается).
  `table.sort` длину **не** записывает, `table.concat`/`ipairs`/`unpack` читают `getn`.
  Источники: Lua 5.0 `lauxlib.c:266–310` (`luaL_setn`, `luaL_getn`, `getsizes`),
  `ltablib.c` (`tinsert`, `tremove`); реконструкция движка `Draiget/scfa-re`
  `src/lua/LuaObjectVm.inl:95–175` (`luaL_setn`/`luaL_getn` с теми же тремя источниками),
  `src/lua/LuaObjectStringLib.inl:1177–1238` (`LuaTableInsert`: `luaL_getn` →
  `luaL_setn(n+1)`; `LuaTableRemove`: `luaL_getn` → `luaL_setn(n-1)` → сдвиг → `t[n]=nil`),
  `src/lua/LuaObjectTableMathLib.inl:198–199` (регистрация `insert`/`remove`),
  `tests/lua/LuaTableLibTests.cpp:3–5` («Lengths follow 5.0's luaL_getn: the `n` field,
  then the weak sizes table, then a count from 1 up to the first nil»).
- **Почему тесты не поймали:** Lua 5.1 (Lupa) считает границу массива каждый раз
  (`lua_objlen`), weak-таблицы размеров у неё нет. Код v141…v179 проходил все 527 тестов
  цепочки и на стоковой 5.0 падал на первой же последовательности «удалить → создать».
- **Проверено:** стоковая Lua 5.0 (сборка из `lua/lua` v5.0, `LUA50=/tmp/lua50/lua`) —
  `tests/test_v180_audit.py: StockLua50Tests`: v179 отвечает `listed 0`,
  `toggle trajectory_invalid:empty`, `assigned false`; v180 — `listed 4`, `assigned true`.
  Shim `tests/fa_lua.py` (`FA_TABLE_LENGTH_SHIM`, `FaLuaRuntime`) повторяет 5.0 в Lupa и
  совпадает с бинарником на 12 пробах (`remove+assign 0 2`, `again 0 3 nil`, `sort 2 1 3 0`,
  `concat a`…) и на обоих overlay; цепочка регрессии v180 (`tests/test_v180_regression.py`,
  529 тестов) идёт целиком под shim (`engine_length_semantics()`), и отдельный тест
  проверяет, что ни один модуль цепочки не остался на простом `LuaRuntime`. Страж
  `tools/check_fa_table_length.py` (токенизатор `check_lua50_for_closures`, области
  видимости локалей, `--self-test` — 13 форм): v179 → 4 таблицы (`runtime.lua:5131`
  `g.waveSquads`, `runtime.lua:7526` `clicks`, `trajectory.lua:187` `state.order`,
  `trajectory.lua:719` `t.groups`), v180 → 0, `mods/current` (v82) → 0; входит в
  `tests/test_lua50_compatibility.py` (новейший overlay) и `tests/test_v180_package.py`
  (каждый `.lua` архива).
- **Применять:** **одна таблица — один механизм.** Либо только `table.insert`/
  `table.remove` (тогда и рост — через `table.insert`), либо только присваивание по индексу
  и **пересборка** вместо удаления (`local kept={} … kept[size(kept)+1]=x … list=kept`).
  Удаление из середины списка, который растёт по индексу, — только пересборкой
  (`Without()` в `trajectory.lua`). `t[size(t)]=nil` после `table.remove` тоже не двигает
  записанную длину — не смешивать. `table.sort` безопасен в любой схеме. Новые места
  ловит страж; при разборе логов v180+ «создано, но списка нет» больше не должно быть.

### E-48. Память: `arg` на каждый vararg-вызов и таблицы с ключом-юнитом без чистки

- **Замечено:** `game_28342505` — `Heap:` 512/490 МБ на старте, 1537/1105 через 111 мин,
  `out of memory` на 1.501G/1.080G в потоке SCD (`domain 5 scan failed`), затем 17 десинков.
  Занятое росло на ≈5.2 МБ/мин и ни разу не падало больше чем на 20 МБ: это удержание, не
  мусор. SCD в PR #63 назвал четыре механизма (замыкание на каждое движковое чтение каждой
  структуры каждые 5 с; по два замыкания-колбэка на каждом здании; `AutoExcluded`/`ClearedPass`
  без prune и неразрушенные world-контролы; скан, продолжавший работать после OOM).
- **Почему это правило движка:** процесс 32-битный, Lua 5.0 (`checkSizes`: порог следующей
  сборки — удвоенное занятое, поэтому `Heap:` растёт ступенями удвоения и большая первая цифра
  сама по себе не симптом). В Lua 5.0 **каждый** вызов функции, объявленной как `function(...)`,
  создаёт таблицу `arg` (Lua 5.1 в Lupa — нет): обёртка `D.Wrap` v181 на вызов строила пять
  таких таблиц и две сдвинутые (`unpackValues`) — 1008 байт, и стояла на `own`, `queue`,
  `position`, `rallyKey`, `effectiveRally`, которые зовутся на каждый отслеживаемый юнит на
  каждом проходе (≈27 КБ на юнит за окно службы; больше, чем весь churn замыканий, который SCD
  лечил). Таблица, где ключ — юнит, без weak-режима, prune или вытеснения держит таблицу юнита и
  всё достижимое из неё до конца партии: `idleDepartures` (потолок 8192, без чистки) в harness
  держал 740 мёртвых из 2952 и давал +0.87 МБ после полной сборки за каждые 150 тиков; за ту
  партию через PSG прошёл 4721 юнит.
- **Проверено:** стоковая Lua 5.0 — `pcall(reader,x)` 0 байт, `pcall(function() … end)` 56,
  vararg-вызов 160, `M.Pcall` 336, `D.Wrap` v181 1008 → v182 336
  (`tests/test_v182_memory.py: StockLua50Cost`, `LupaCost`); harness с гибелью отправленных
  юнитов каждые 10 тиков — `HeapPlateauAfterChurn`: v181 2.66 → 3.52 → 4.39 → 5.25 МБ, v182
  2.07 → 1.93 → 2.06 → 1.96; обход держателей с учётом `__mode` и upvalue
  (`tools/memory_probe.py`, `Holders`/`Census`): после чистки сильных держателей мёртвых юнитов
  нет. Разбор целиком — `docs/research/SCD-MEMORY-LEAK.md`.
- **Применять:** (1) на горячем пути (на юнит, на тик/окно) — ни замыканий, ни vararg-обёрток:
  общие читатели `Pcall(reader, unit)`, фиксированная арность; (2) таблица с ключом- или
  значением-юнитом живёт только с weak-режимом (если по ней не принимаются сим-решения), с prune
  по `Dead`/возрасту **полным проходом** (порядок `pairs` на клиентах разный — удалять обязаны
  одно и то же) или с вытеснением; «потолок без чистки» — не защита; (3) каждый новый реестр —
  в `Methods:MemoryFootprint()`, релиз проходит `HeapPlateauAfterChurn`; (4) по памяти сим
  **ничего не решает** — `out of memory` и `gcinfo()` у клиентов разные, пауза/сброс по ним —
  десинк; цифры только пишутся: `[PSG_PERF] sim … heap_kb= gc_threshold_kb= … units= bindings=
  dispatched= departures=`. В логе v182+ `departures` не должен расти монотонно.

### E-19/E-20. Цена диагностики
- лог без бюджета — источник лага (41 МБ, 94154 ошибки);
- публикация payload на каждый приказ измеримо дорога (215 в сессии).
- **Применять:** бюджеты строк и «публиковать только при изменении»; диагностика не должна сама становиться нагрузкой.

### E-22/E-23. UI и снимок
- `S.snapshot` — это «что сейчас выделено», а не «что редактируется»;
- `state='none'` — не повод стирать открытый редактор.
- **Применять:** адресовать действия `draftGroup`/`groupId`, ответы коррелировать `requestId`, снимок без группы обновляет только армейские поля.

## 3. M — методические правила (не про движок, но про этот репозиторий)

| ID | Правило | Источник | Проверено | Достоверность |
| --- | --- | --- | --- | --- |
| M-1 | Молчание в логе ≠ отсутствие события: у каждого пропуска должна быть строка с причиной | `game_28292578` — ни одного `native_route_*` и ни одной причины | `observe_skip reason=…` в v110 + `test_v110_cfunction` | **A** |
| M-2 | Mock/Lupa подтверждает код, а не native-поведение | соглашение репозитория (`docs/development/FAF-MOD-PACKAGING.md`) | все `docs/evidence/*` | **A** |
| M-3 | Кандидат, воспроизведший уже наблюдавшийся отказ, не остаётся в `/tmp` | `TODO.md` («гипотеза ждала три сборки») | v110: правка в репозитории + тест | **A** |
| M-4 | Один номер ZIP — одно содержимое | `TODO.md`, исторические архивы v101/v102 | `tools/package_rally110_experiment.py` (`'x'`, отказ перезаписи) | **A** |
| M-5 | Флаг, который не снимается (например `dirty`), глушит всю остальную работу | `game_28292236` (редактор «грязный» навсегда → не уходил и семпл маршрута) | `test_v110_cfunction.test_saved_reply_clears_dirty…` | **A** |
| M-6 | Тесты идут на `lupa.lua51` (**Lua 5.1**), игра — на **Lua 5.0**: 5.1-only конструкции и функции (например `math.huge`, `string.match`) проходят весь набор тестов и падают в игре; каждое новое обращение к стандартной библиотеке проверяется на наличие в 5.0, а перед релизом обязателен прогон с `LUA50` | `game_28292730` против 1315 зелёных тестов v110; v143…v157 (`%`) и v121/v148 (`math.fmod`, `string.match`) против зелёных локальных прогонов | `tests/test_v111_lua50.py` снимает `math.huge`; `tests/test_lua50_compatibility.py` читает архив (E-41) | **A** |
| M-7 | `local` константа, объявленная в файле **после** функции, внутри неё — глобал с тем же именем, то есть `nil`; сравнение с ним падает (`attempt to compare number with nil`), а в `TickGroup` падение тихое: группа уходит в `g.paused`/`g.fault` и стоит до конца партии. Константы и локальные помощники объявлять выше первой использующей функции; в harness проверять `g.fault==nil` | v179 (первый прогон): `PLAYER_ORDER_GRACE` объявлена у `OrderHint` (~7200), читалась в keep-pass `TickGroup` (~5540) → `PSG-000001 … attempt to compare number with nil` | перенос констант к `TickGroup` (`runtime.lua` ~739); `tests/test_v179_audit.py` (`SourceTests`: позиция объявления раньше `TickGroup`) | **A** |
| M-8 | `unittest.TestSuite(suite)` **перебирает** переданный набор и добавляет его детей по одному: обёртка `OnV<N>(previous.load_tests(...))` теряет все вложенные обёртки, и живым остаётся только внешний `run`. Перегон «прежних наборов на новом коде» должен доказывать это изнутри (константы модулей и `boot.__defaults__` указывают на новый оверлей во время прогона), а обёртки вкладываются списком: `OnV181([suite])` | v160…v180: `test_v<N>_regression` гоняли унаследованные наборы v127…v159 на `rally-136`/`rally-155`/`rally-159`; нашлось в v181, когда смена правила (помощник возвращается, ячейки делимы) не уронила ни одного унаследованного теста | `tests/test_v181_regression.py` (`WrappersAreNested`, `REPLACED` поимённо); честный прогон v180 показал 23 устаревших ожидания | **A** |
| M-9 | Исследование памяти обязано исключать себя из измерения: пробник, который записывает каждую функцию из `pcall` в таблицу, сам удерживает замыкания и их upvalue-юниты (ложная «утечка» 5 МБ за раунд и ложные держатели `_G.pcallFunctions[...]`); обход «кто держит мёртвых» без учёта `__mode` называет weak-таблицу (`rt.seen`) держателем; `collectgarbage('count')` без двух полных сборок измеряет мусор, а не удержание; `debug.sethook`-профиль завышает абсолюты. Стоимость форм вызова мерить стоковой Lua 5.0 (Lupa не строит `arg`) | первый проход исследования SCD-утечки в PSG (2026-12-30): все три ошибки по очереди, вывод «`rt.seen` держит 2952» и «остаток не атрибутирован» оказались артефактами | `tools/memory_probe.py` (`recordPcall` только в окне, walker с `__mode` и upvalue, census по раундам); `docs/research/SCD-MEMORY-LEAK.md` §7 | **A** |

## 4. O — открытые вопросы (не выдавать за правила)

| ID | Вопрос | Что известно | Чего не хватает |
| --- | --- | --- | --- |
| O-1 | Принимает ли движок где-либо **callable tables** (`__call`) вместо функций | ранний harness v105 показывал, что только-`cfunction` недостаточно для сконструированных callable-table случаев | игрового наблюдения значения-таблицы на месте API нет |
| O-2 | Откуда остальные `GetResource: Invalid name` (25 строк в `game_28292578`) | guard v108 покрыл только `S.SetIcon` | трассы/счётчики по каждому источнику |
| O-3 | 8 строк `circular dependency in lazy evaluation` в v109-логе | trace — `control.lua`/`lazyvar.lua`, PSG не назван | привязка к конкретному контролу мода |
| O-4 | Реальный лаг | замер v107/v108 не работал (E-1/E-2). В `game_28292730` строки появились: `ui_frame fps=53.5 avg=18.70 max=406` в начале и `fps=27.0 avg=37.09 max=691` через 50 с, `over100=85`; 740 из 962 строк PSG были диагностикой order-hint (лог-спам убран в v111). Часы подтверждены в `game_28294802` (v114): `api types ... available=true,source=GetSystemTimeSeconds`, `[PSG_PERF] ui_work` с `render/apply/onframe` и `sim ... tick_total=` | нужен замер на v114+ с работающими часами: если `over33` остаётся высоким — искать в Render/маркерах, не в логе |
| O-5 | Стоимость оставшихся 138 `order_hint` | publish убран, SimCallback остался | замер по `[PSG_PERF] sim … hint#` |
| O-6 | save/load и multiplayer | не проверялись ни в одной версии | отдельный прогон |
| O-7 | Почему при включённом PSG игрок видит обычную (не низкую) цену апгрейдов ACU | в `game_28292578` мод «Low Commander Upgrades Costs» загрузил свои blueprint-ы (`Blueprints Loading: modded files from "Low Commander Upgrades Costs" mod`); у PSG нет hook `system/Blueprints.lua` и нет записей в `Blueprints`/`Enhancements`; лобби-список не совпадает с игровым | нужна пара сессий «с PSG / без PSG» с ценой апгрейда в UI и списком модов из лога |
| O-8 | Есть ли в UI тик симуляции `GameTick()` | объявлен в FAF `engine/User.lua:318`, FAF зовёт его в `ui/game/gamemain.lua:150`; v131 берёт из него метку UI-образца маршрута, запасной вариант — `snapshot.tick` (E-4 остаётся в силе: `GetGameTick` в UI нет) | строка лога с образцом, у которого возраст меньше 30 тиков при неизменном снимке |
| O-9 | Один ли `_G` у sim-частей разных модов | на этом держится обмен PSG ↔ SCD (`PSGFactoryBridge`, v131); в коде FAF все sim-модули грузит один `import` | `bridge=used` в логе партии с обоими модами |
| O-10 | Как выглядят круги, линии и значки мода на рельефе, издалека и на миникарте | FA-Binary-Patches `section/DrawFunc.cpp`: без проверки глубины, не тоньше 2 пикселей; `WorldMesh` с шейдером `RallyPoint` — как в `rallypoint.lua` | снимок из игры, `map_frame` в `[PSG_PERF]` |
| O-11 | Что именно даёт бинарник сверх описанного в исходниках `lua-lang` | синтаксис и библиотека описаны (E-42, E-41): `^` — XOR, `#` — комментарий, нет `string.match`/`math.fmod`/`math.huge`/`select`. Но сам FAF использует `string.match` в `lua/system/repr.lua:49` — либо ветка мёртвая, либо бинарник шире исходников. Из игры известно одно: `math.huge` в `game_28292730` отсутствовал (E-32) | один игровой прогон, печатающий `_VERSION` и наличие имён (`string.match`, `math.mod`, `math.pow`); до него код держим в рамках стоковой 5.0 |

## 5. Что менять в этом документе

- Новое правило добавляется только с полем «Замечено» (лог или `файл:строка`) и «Проверено».
- Если правило было в силе, а потом перестало подтверждаться — не удалять, а понизить достоверность и описать контрпример.
- Числа в «Совпадениях» пересчитывать по логам, а не по памяти; счётчики удобно брать так:
  `sed 's/\r$//' game_XXXXXXX.log | grep -c "<строка>"`.
