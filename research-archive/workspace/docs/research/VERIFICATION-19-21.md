# Независимая сверка исследований PR #19–#21 по закреплённым исходникам

**Дата:** 2026-12-13 (UTC).
**Статус:** сверка чтения исходников; нативная игра не запускалась.
**Проверяющий:** текущий агент (ветка `arena/495e8178-platoonsquadgenerator`).

Проверены утверждения PR #19 (`FAF-INHERITED-PATROL-HOLD.md`), PR #20
(`FACTORY-ROUTE-COMMAND-IDENTITY.md`), PR #21
(`EXTERNAL-SQUAD-DEPARTURE-ANALOGS.md`) и PR #15
(`FACTORY-ROUTE-INHERITANCE.md`) по pinned исходникам через
`gh api` (base64-декодирование `contents` на указанных SHA).
RE — не первичный exe; аннотации — не реализация. Ниже — только то, что
подтверждено чтением кода в этой сессии.

## Подтверждено

| Утверждение | Источник (pin) | Проверка |
| --- | --- | --- |
| `FactoryUnit.OnStopBuild`: родительский обработчик (built callbacks) → `IssueToUnitMoveOffFactory` (не-AIR) → `FinishBuildThread`; комментарий «Moving off factory has to be issued this tick so that rally points are issued after it»; AIR без move-off | `fa@f643861f` `lua/sim/units/FactoryUnit.lua` | Прочитан целиком (643 строки). Порядок и комментарий совпадают с PR #19 §«Цепочка вызовов» и PR #20 §3.2. |
| `FinishBuildThread`: `SetBlockCommandQueue(true)` на **фабрике**, `DetachFrom`, `RollingOffState` | тот же файл | Подтверждено. Блок — на фабрике, не на построенном юните. |
| Наследование engine-side после Lua `OnStopBuild`: `CFactoryBuildTask::Execute` (Waiting) → `mBuildHelper.OnStopBuild(true)` → `InheritQueuedCommandsTo(newUnit)`; `SnapshotFactoryCommandQueue` читает очередь `mRallyPointUnit` при наличии, иначе фабрики; `AddCommandToQueue(command)` с **тем же** `CUnitCommand*`; `TransportLoadUnits` отбрасывается для AIR/NAVAL; `InheritCommandsTo` подавляет ведущие Move (транспортный путь) | `faf-re@9ac977f` `src/moho/unit/tasks/CFactoryBuildTask.cpp` | Прочитан (602 строки). Все пункты PR #15 §4, PR #19 п.3, PR #20 §2 подтверждены. |
| Sim `GetCommandQueue` отдаёт только `commandType`, `x/y/z`, `targetId`, `blueprintId`; типы 1–39 (2=Move, 4=FormMove, 7=BuildFactory, 15=Guard, 16=Patrol, 18=FormPatrol, 35=AggressiveMove) | `FA-Binary-Patches@b8f962b` `section/SimGetCommandQueue.cpp` | Прочитан (62 строки). Поля совпадают с PR #15 §1 и PR #20 §2.1. `ID`/`cmd`/источника нет. |
| Бит `mUnknownFlag142` ставится ровно в двух местах: `IssueFactoryCommandToSelectedUnitsImpl` (фабричная rally-выдача) и `cfunc_IssueMoveOffFactoryL`; обычный `cfunc_IssueMoveL` его **не** ставит | `faf-re@9ac977f` `src/moho/sim/Sim.cpp` (строка 459), `src/moho/sim/CCommandLuaFunctionRegistrations.cpp` | Проверено grep + чтением контекста. Подтверждает PR #20 §1.7: бит отделяет фабричный конвейер (move-off + rally) от ручного приказа и sim-`IssueMove`, но не выгружен в Lua и не отличает move-off от первой точки rally. |
| `IssueClearCommands`: `ClearCommandQueue()` (вся очередь) + `AiAttacker->Stop()` | `faf-re@9ac977f` `CCommandLuaFunctionRegistrations.cpp` (`cfunc_IssueClearCommandsL`) | Подтверждено. Подтверждает PR #20 §3.1/§7.3: очистка стирает всё, включая ручной Stop. |
| `SetBlockCommandQueue`: ставит `UNITSTATE_BlockCommandQueue`; диспетчер `IAiCommandDispatchImpl::Execute` проверяет `IsUnitState(BlockCommandQueue)` без фильтра источника | `faf-re@9ac977f` `UnitLuaSetters.cpp` (строки 1996–2021), `IAiCommandDispatchImpl.cpp` (строки 935–946) | Подтверждено. Подтверждает PR #19, PR #20 §3.4 и `PR-12-15-REVIEW.md`: блок задерживает любой следующий приказ, включая ручной. Схема PR #15 §5.1 (`SetBlock` + `Clear`) недопустима. |
| `DeleteCommand`: `DecreaseCommandCount` → `CUnitCommand::DecreaseCount` удаляет команду у **всех** юнитов `mUnitSet` при нулевом счётчике | `faf-re@9ac977f` `UserLuaUnits.cpp` (строки 2162–2205), `CUnitCommand.cpp` (строки 1178–1220) | Подтверждено. Подтверждает PR #20 §3/§8.1: не unit-scoped, трогает фабрику тоже. |
| `ISSUE_RemoveCommandFromUnitQueue` / `Sim::RemoveCommandFromUnitQueue`: точное удаление одной записи одного юнита, но в `LuaCFuncs.h` Lua-биндинга **нет** (есть только `DeleteCommand` L1022, `UnitSetBlockCommandQueue` L447, `UnitGetCommandQueue` L523) | `faf-re@9ac977f` `CWldSessionCommands.cpp` (строки 1622–1680), `SimCommands.cpp` (строки 398–435); `FA-Binary-Patches@b8f962b` `include/LuaCFuncs.h` | Подтверждено grep по полному файлу (1230 строк). Подтверждает PR #20 §3.3/§11: адресное удаление существует в движке, но недоступно моду без бинарного патча. |
| `OnCommandIssued`: таблица содержит `Units`, `Blueprint`, `Target`, `LuaParams`, `CommandType`, `Clear` — **без** `ID`/`cmd`; вызывается из трёх мест после отправки | `faf-re@9ac977f` `CWldSessionCommands.cpp` (`BuildUserScriptCommandObject`, `UI_OnCommandIssued`, call sites L1399/L1495/L2447) | Подтверждено. Подтверждает PR #20 §4: не полный и не ранний observer, сопоставление с записью невозможно. |

## Не проверено в этой сессии (остаётся гипотезой/планом)

- `RolloffBody` завершается при освобождении площадки, а не прибытии к rally
  (PR #19 п.4) — цитата принята по ссылке, тело не читалось построчно.
- `GetCreator` у Guard-помощника указывает на охраняемую фабрику (PR #20 P7) —
  требует игровой пробы.
- Совпадение `_c_object` у копий (PR #20 P2) — вероятно по коду, не проверено в игре.
- Схема PR #21 «baseline + per-tick diff + блок в окне rally-подхода» —
  гипотеза [Г], ни у кого не найдена; даже если сработает, задержка ручного
  приказа на ≤1 tick нарушает требование «не задерживать». Не внедрялась.
- Внешние аналоги PR #21 (RNGAI, LOUD, M27 и др.) — SHA и пермалинки приняты
  по документу; повторное клонирование всех репозиториев в этой сессии не
  выполнялось. Вывод «прямого аналога нет» принят как [И] по документу,
  не перепроверен независимо.

## Вывод сверки

Консенсус PR #19 и PR #20 подтверждён: **безопасного механизма удержания
унаследованного хвоста в исследованных Lua API FAF нет**. PR #15 §5.1
отклоняется (нарушает ручные приказы без diff). PR #21 не предлагает
альтернативы без блока. Единственный существующий механизм удержания —
блок-окно PR #21 (baseline + суффикс-diff + `SetBlockCommandQueue`).

## Реализация в этой ветке (обновлено: блок-окно, согласовано пользователем)

Пользователь 2026-12-13 выбрал «замораживать на долю секунды», только
существующий движок. Реализовано блок-окно:

- `mods/current/PlatoonSquadGenerator/lua/runtime.lua`: снимок baseline на
  первом наблюдении (`captureBaseline`), заморозка на подходе к rally
  (`SetBlockCommandQueue(true)`), per-tick суффикс-diff (`queueClean`) с
  немедленным снятием при ручном вмешательстве, отправка только при
  blocked+clean в радиусе (unblock → clear → form), снятие блока при всех
  освобождениях без очистки очередей, диагностика
  `baseline_observed`/`hold_blocked`/`queue_observed`.
- `tests/test_manual_order_safety.py`: 11 mock-тестов (блок на подходе,
  отправка с clear, Stop/ручной Move/Shift освобождают без clear, гонка
  прерывает партию, disable/release снимают блок).
- `tests/test_playtest06.py`: тест «congested depart» обновлён под
  блок-окно (удержание + отправка без точного прибытия).
- `releases/PlatoonSquadGenerator-12.zip`: пересобран для CI
  (воспроизводимость). Версия не менялась.

**Ограничения:** ручной приказ в ту же точку rally неотличим от
унаследованного (PR #20 §2) — трактуется как унаследованный. Задержка
ручного приказа во время блока ≤1 service tick. Нативная проверка в FAF
не выполнялась; mock-тесты не доказывают поведение движка.

**Перенос на v22 (PR #18) выполнен 2026-12-13:** блок-окно применено к
`runtime.lua` v22 (Squad/Fabric Managers, редактор, наблюдение маршрута,
деcoupled-производство, AutoScan). Все освобождения снимают блок
(`UnblockAll` в Advance/SavePlans/rally/disable/plans_delete/ClearSquads,
unblock в release_move и перед dispatch). Mock-тесты: 445.
`releases/PlatoonSquadGenerator-22.zip` пересобран. Нативная проверка
в FAF не выполнялась.
