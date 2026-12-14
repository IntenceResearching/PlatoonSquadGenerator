# Идентичность фабричного маршрута и адресный отказ от унаследованного хвоста

**Дата:** 2026-12-13 (UTC).
**Статус:** исследование; рабочий код мода (`mods/current/PlatoonSquadGenerator/`, `mods/legacy/*`) не изменялся, коммитов в рабочие ветки нет.
**Нативная игра не запускалась.** Всё ниже — чтение закреплённых исходников + уже опубликованных игровых проб репозитория.

## Что уже сделано (чтобы не дублировать)

| PR | Где лежит | Что закрыто | Чего в нём нет |
| --- | --- | --- | --- |
| #15 (`c87cc23`) | `research/FACTORY-ROUTE-INHERITANCE.md` | Две очереди фабрики; инхерит engine-side после `OnStopBuild`; UI `ID` как кандидат; Q1–Q7 | нет анализа `RemoveCommandFromUnitQueue`/`Interface`-плейаута переупорядочивания, нет плана «ноль затронутых ручных приказов», нет разбора `OnCommandIssued` по путям ввода |
| #14 (`4f6ba40`) | `research/FAF-SIM-PRODUCTION-ORDERING.md` | `IssueBuildFactory`, ledger намерений, bounded reconciliation, Guard-помощники | не про маршрут юнита после постройки |
| #3/#2/#1 (merged/closed) | `docs/research/RECON*`, `REPORT*` | Очередь строительства, `_c_object`, repeat, ассист | не про удержание хвоста |
| main `docs/research/PR-12-15-REVIEW.md` | ревью | Запрет рекомендовать `SetBlockCommandQueue` без решения ручных приказов | — |

Ниже — только то, чего в перечисленном нет, с новыми фактами из `faf-re` и `FA-Binary-Patches`.

## Источники и версии

| Источник | SHA | Роль |
| --- | --- | --- |
| [FAForever/fa](https://github.com/FAForever/fa/tree/a68486dd8b2606f4f03a1337360160c520dc73d2) | `a68486dd8b2606f4f03a1337360160c520dc73d2` (HEAD develop на дату) | игровой Lua + аннотации `engine/` |
| [FAForever/FA-Binary-Patches](https://github.com/FAForever/FA-Binary-Patches/tree/b8f962b56d62271301041801eb7390f1fd582135) | `b8f962b56d62271301041801eb7390f1fd582135` | список Lua-функций движка, поля очереди |
| [Draiget/faf-re](https://github.com/Draiget/faf-re/tree/9ac977fb45366896bd6cc0d47f92fa23118efee6) | `9ac977fb45366896bd6cc0d47f92fa23118efee6` (переименован из scfa-re) | RE-исходники движка Moho |

Уровни: **[A]** FAF Lua/аннотации, **[B]** faf-re (RE, не первичный exe), **[C]** игровые логи репозитория, **[D]** гипотеза/план.

**Про версию пользователя.** `f643861f1a37c4f7d72d66582d7cd495c442a515` (build 3841) в `fa` недоступен как объект для сверки отсюда; проверка сделана по `a68486d`, как в PR 14/15. Всё, что ниже помечено **[B]**, относится к RE-снимку, а не к установленному exe. Отдельно: в проверенном `faf-re` есть код, помеченный как «engine addition (`ui_QueueReorder`)» — правка очереди мышью, которой в retail не было. Это RE-проект, он моделирует более новый движок, чем 3841, поэтому такие куски помечены **[B, версия под вопросом]** и в выводы не входят.

---

## 1. Ответ кратко

1. **Идентичность есть, но не в том слое, где она нужна.** Engine хранит у каждой команды два разных числа: **session-wide `CmdId`** (`mConstDat.cmd`, он же `ID` в UI-очереди) и **`mInstanceSerial`** (`CmdId`, монотонный счётчик из `Sim`) — [faf-re `CUnitCommand.h#L340-L365`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.h#L340-L365), присвоение — [`CUnitCommand.cpp#L536-L545`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L536-L545). Копии унаследованного маршрута **не являются новыми командами**: `InheritQueuedCommandsTo`/`InheritCommandsTo` вызывают `AddCommandToQueue(command)` с тем же указателем [`CFactoryBuildTask.cpp#L234-L318`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L234-L318). Значит все параметры, включая `mInstanceSerial`, у них **идентичны** ручной копии того же приказа — сравнивать нечего. **[A+B]**
2. **Sim-Lua всё ещё не видит ни одного из этих двух чисел.** В результирующую Lua-таблицу `Unit:GetCommandQueue()` пишутся только `commandType`, `x/y/z`, `targetId`, `blueprintId` ([`CUnitCommand.cpp#L1467-L1490`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L1467-L1490), патч [`SimGetCommandQueue.cpp#L3-L19`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L19)). `_c_object` — это сам script-object **той же** `CUnitCommand`, поэтому его равенство у фабрики и у юнита ожидаемо, но это [`D`]: одинаковость объектов не отвечает на вопрос «кто приказал». **[A+B]**
3. **Появился настоящий unit-scoped API, но он живёт в UI и по одному юниту.** `Moho::ISSUE_RemoveCommandFromUnitQueue(helper, unit)` — `RemoveCommandFromUnitQueue(cmdId, entityId)` → `Sim::RemoveCommandFromUnitQueue` ([`CWldSessionCommands.cpp#L1622-L1680`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L1622-L1680), [`SimCommands.cpp#L398-L435`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/SimCommands.cpp#L398-L435)). В **Lua 3841 он не выгружен**: в `LuaCFuncs.h` его нет, есть только `DeleteCommand` ([`LuaCFuncs.h#L1022`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L1022)). **[A+B]**
4. **Адресно снять хвост, не тронув ни одного ручного приказа, из sim-Lua нельзя.** `IssueClearCommands` чистит **весь** `CommandQueue` юнита [`CCommandLuaFunctionRegistrations.cpp#L1102-L1140`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1102-L1140); `DeleteCommand` — это **уменьшение счётчика** команды (все юниты команды, все клиенты) [`UserLuaUnits.cpp#L2160-L2205`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/UserLuaUnits.cpp#L2160-L2205), [`CUnitCommand.cpp#L1178-L1220`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L1178-L1220). **[A+B]**
5. **`SetBlockCommandQueue` не спасает**: флаг проверяется в диспетчере независимо от источника [`IAiCommandDispatchImpl.cpp#L935-L947`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L935-L947), а `UnitSetBlockCommandQueue` — глобальный `UNITSTATE_BlockCommandQueue` юнита [`UnitLuaSetters.cpp#L1996-L2021`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaSetters.cpp#L1996-L2021). Всё, что игрок поставит на заблокированного юнита, тоже не поедет, а если приказ был с `clear`, он уже стёр очередь **до** блокировки. **[A+B]**
6. **UI `OnCommandIssued` не является ни полным, ни достаточно ранним observer'ом.** Вызывается из `UI_OnCommandIssued` после отправки (не до) и только из трёх мест; при `notifyUi=false` (движковый путь переупорядочивания) не вызывается вовсе [`CWldSessionCommands.cpp#L2835-L2900`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2835-L2900), [`UserQueueReorder.cpp#L207-L215`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ui/UserQueueReorder.cpp#L207-L215). Более того, в проверенном коде у `OnCommandIssued` **нет** `ID`/`cmd`-поля: только `Units`, `Blueprint`, `Target`, `LuaParams`, `CommandType`, `Clear` [`CWldSessionCommands.cpp#L2678-L2765`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2678-L2765). Значит «поймать ручной приказ и пометить его» через это событие нельзя без дополнительной догадки. **[A+B]**
7. **Ближайший найденный маркер происхождения — бит `mUnknownFlag142`, и он действительно отделяет фабричный конвейер от ручного приказа, но не выгружен в Lua.** В проверенном RE-коде он ставится ровно в двух местах: (а) в Lua-биндинге `IssueMoveOffFactory` — [`IssueMoveOffFactory`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1969-L1987); (б) в sim-реализации **фабричной** выдачи (rally-очередь) — [`Sim.cpp`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/Sim.cpp#L454-L462). Обычный `IssueMove` из sim-Lua флаг **не** ставит: [`cfunc_IssueMoveL`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L2389-L2400) — вызов `IssueCommandToSelectedUnits`, после которого флаг не выставляется. Приказ, выданный игроком через UI, попадает в sim через `ISSUE_Command` → `Sim::IssueCommand`, и в этом пути флаг тоже не ставится [`ISSUE_Command`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/UserCommandIssue.cpp#L771-L1030). Семантика флага — «перевычислять цель команды из её же target, если она последняя в очереди» [`CUnitMoveTask.cpp`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitMoveTask.cpp#L428-L437); он сериализуется [`CUnitCommand.cpp`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L684) и [`CUnitCommand.cpp`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L762).

   Значение для задачи: **это и есть тот отсутствующий сигнал — но отсутствует не бит, а его экспорт.** Бит отделяет «move-off + фабричный rally» от «ручного приказа игрока» и от «приказа мода из sim». Ограничения: (а) в Lua он не выгружен — в `LuaCFuncs.h` нет ни одного геттера по нему; (б) унаследованная копия — тот же объект, значит бит у неё сохраняется (это плюс); (в) он не отличает move-off от первой точки rally — оба `true`, так что «оставить сход, снять хвост» по нему не решается; (г) семантика проверена только в RE-снимке, для exe 3841 не подтверждена. **[B]**

**Итог.** Различие «фабричный конвейер vs ручной приказ» в движке **есть** (бит `mUnknownFlag142`), но: (1) в Lua он не выгружен; (2) он не различает move-off и первую точку rally, поэтому «оставить сход, снять хвост» по нему не решается; (3) связь «копия ↔ конкретная запись фабрики» отсутствует вовсе, потому что копия и оригинал — один объект команды. То есть отсутствует не «признак фабричного», а **экспорт этого признака в Lua плюс гранулярность ниже уровня команды**.

---

## 2. Q1. Есть ли command ID/handle, связывающий маршрут с его копиями

### 2.1. Два числа на команду, оба недоступны sim-Lua

| Поле | Смысл | Где | Доступно из sim-Lua |
| --- | --- | --- | --- |
| `mConstDat.cmd` (`CmdId`) | session-wide id команды; его отдаёт UI `UserUnit:GetCommandQueue()[i].ID`; его принимает `DeleteCommand` | [`SSTICommandConstantData.h#L18-L22`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/command/SSTICommandConstantData.h#L18-L22), UI-выгрузка [`UserUnitLua.cpp#L2532-L2548`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2532-L2548) | нет |
| `mInstanceSerial` (`CmdId`) | монотонный счётчик экземпляров команды из `Sim::mReserved98C`; используется для упорядочивания patrol-цепочек | [`CUnitCommand.cpp#L536-L545`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L536-L545), потребитель [`CUnitCommandQueue.cpp#L396-L404`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommandQueue.cpp#L396-L404) | нет |
| `_c_object` (userdata на `CUnitCommand`) | сам script-object команды | [`CObject.h#L13-L31`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/CObject.h#L13-L31) | да, но только через `==` |

Ключевой момент: обе копии (фабричная запись и запись у юнита) — **один и тот же** `CUnitCommand*`. `AddCommandToQueue` не клонирует команду; она лишь добавляет юнита в `mUnitSet` команды и weak-ссылку в очередь [`CUnitCommandQueue.cpp#L364-L409`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommandQueue.cpp#L364-L409), [`CUnitCommand.cpp#L855-L880`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L855-L880). Поэтому `mInstanceSerial` у копий один, и **он не различает** «пришло с фабрики» vs «игрок дал такой же Move этому юниту»: вторая команда получит новую запись и новый `cmd`, но если игрок дал приказ с тем же `clear=false`, это просто другая команда с другим `cmd`.

Следствие для мода: даже если бы `ID` был доступен в sim, «наследованная = чей `cmd` встречается в rally-очереди фабрики» работает лишь до тех пор, пока фабрика не сменила маршрут, и **не отличает** случай «игрок дал юниту ровно ту же точку, что и последняя точка фабрики» — оба приказа будут разными командами с разными `cmd`, но по координате/типу идентичны. Это и есть тот контрпример, который делает `ID`-эвристику из PR 15 недостаточной (см. §6.3).

### 2.2. Сигнал есть у `CreateUnitForScript` — но его роль ещё меньше

В `faf-re` у юнита сохраняется реплицируемое поле `mCreator` (entity id творца, сентинел `0xF0000000` = «нет творца») — [`UserUnitCore.cpp#L1440-L1470`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitCore.cpp#L1440-L1470), и `Unit::GetCreator` [`Unit.h#L1843-L1849`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/Unit.h#L1843-L1849). Это даёт «кто построил», но не «какой приказ унаследовал». Отдельно, из того же места: если творец принадлежит категории `FACTORY`, новый юнит **наследует членство в selection set фабрики** — [`UserUnitCore.cpp#L1459-L1478`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitCore.cpp#L1459-L1478). Это ванильное поведение и ещё один контрпример (§8.8): игрок, у которого фабрика выделена, получает новорождённого уже выделенным, и его следующий приказ по выделению попадёт и в него. Для мода это **единственный** доступный (в UI, `UserUnit:GetCreator`, [`UserUnitLua.cpp#L2260-L2285`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2260-L2285)) сигнал «этот юнит наш по фабрике-родителю», и именно его стоит использовать для отбора юнитов **вместо** эвристик по времени/координате. Но `GetCreator` не отвечает на «какая запись его очереди — наследство».

---

## 3. Q2. Можно ли безопасно адресно снять/приостановить только наследованный хвост

### 3.1. Что есть в sim-Lua

| API | Что реально делает | Годность |
| --- | --- | --- |
| `IssueClearCommands(units)` | `ClearCommandQueue()` + `AiAttacker->Stop()` для **всего** юнита | только всё сразу |
| `Unit:SetBlockCommandQueue(b)` | ставит `UNITSTATE_BlockCommandQueue` юниту | блокирует **любой** следующий приказ, включая ручной; текущий не прерывает |
| `IsCommandDone(cmd)` | проверка «командный объект уже мёртв» | не даёт управления |
| `Unit:GetCommandQueue()` | копия полей | нет `cmd`, нет источника |

Источники: [`CCommandLuaFunctionRegistrations.cpp#L1102-L1140`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1102-L1140), [`UnitLuaSetters.cpp#L1996-L2021`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaSetters.cpp#L1996-L2021), [`CCommandLuaFunctionRegistrations.cpp#L1060-L1085`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1060-L1085), [`UnitLuaGetters.cpp#L1455-L1500`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaGetters.cpp#L1455-L1500). **[A+B]**

### 3.2. Почему «сохранить rolloff и подход» ещё не значит «тронуть только хвост»

В `FactoryUnit.OnStopBuild` штатный move-off выдаётся **тем же API** `IssueToUnitMoveOffFactory`, что доступен моду, и именно в этом тике, а инхерит идёт сразу после возврата из Lua [`FactoryUnit.lua#L143-L165`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L143-L165), [`CFactoryBuildTask.cpp#L371-L450`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L371-L450). Отличить «move-off» от «первой точки маршрута» по sim-полям нельзя: и то и другое `commandType=2` (Move), и даже флаг `mUnknownFlag142` у move-off стоит (выставляется в его Lua-обвязке) — то есть **не отличает** штатный сход от ручного приказа игрока. **[B]**

Практически это значит: любое «удалить первые k записей, оставить остальные» построено на `commandType`/координатах — ровно то, что запрещено ограничениями задания (совпадение типа/координат).

### 3.3. Что появилось в RE-коде и почему это не готовое решение

`ISSUE_RemoveCommandFromUnitQueue` — адресное удаление **одной** записи **одного** юнита ([`CWldSessionCommands.cpp#L1622-L1680`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L1622-L1680)). Есть также движковый переупорядочиватель очереди `moho::queue_reorder` (`ui_QueueReorder`), который шлёт **обычные** команды потока команд — `CMDST_RemoveCommandFromQueue` и `CMDST_IssueCommand` с `mIndex`, без новых opcode'ов ([`QueueReorderPlan.h#L13-L45`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ui/QueueReorderPlan.h#L13-L45), [`UserQueueReorder.cpp#L196-L233`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ui/UserQueueReorder.cpp#L196-L233)). Это **[B, версия под вопросом]**: помечено как engine addition, в `fa`-Lua для 3841 соответствующих вызовов нет.

Из этого следует важное, чего нет в PR 15: **адресное удаление записи очереди принципиально возможно и уже используется игрой** (Shift+Ctrl+ПКМ по приказу в проверенном коде — [`CUIWorldViewEvents.cpp#L3588-L3606`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ui/CUIWorldViewEvents.cpp#L3588-L3606)). Но в Lua это не выгружено, а значит мод не может им воспользоваться без бинарного патча (что выходит за рамки мода). Если в вашей сборке такой API окажется, это меняет вывод — см. диагностическую пробу P3.

### 3.4. Отдельно: `SetBlockCommandQueue(true)` на подходе

Даже если бы это работало по таймингу, это нарушает требование «не задерживать ручной приказ»: заблокированный юнит не примет ни Stop, ни Move, ни Guard. Кроме того, `IssueClearCommands` в момент сбора стирает **всё**, что игрок успел поставить после подхода. Это и есть причина, по которой ревью `PR-12-15-REVIEW.md` запретило схему §5.1 из PR 15. **Не предлагаю.**

---

## 4. Q3. UI `OnCommandIssued` и другие observer'ы

### 4.1. Что покрывает и когда срабатывает

`OnCommandIssued` вызывается **движком**, не Lua-хуком: `UI_OnCommandIssued(units, commandIssueData, clear)` строит Lua-таблицу и вызывает `commandmode.lua:OnCommandIssued` ([`CWldSessionCommands.cpp#L2835-L2872`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2835-L2872)). Точки вызова в проверенном коде:

| # | Откуда | Когда | `notifyUi` |
| --- | --- | --- | --- |
| 1 | `ISSUE_Command` (обычные приказы: Move/Attack/Guard/Patrol/…) | **после** `sSimDriver->IssueCommand(...)` и публикации helper'а | параметр, по умолчанию `true` |
| 2 | `ISSUE_FactoryCommand` (rally-очередь) | после `IssueFactoryCommand` и добавления в factory-очередь | параметр |
| 3 | `DispatchBuildCommandMode` (постройка) | при легальной установке (включая драг), с `CommandType=None` + `Blueprint` | параметр |
| — | `queue_reorder` (движковое переупорядочивание) | **не вызывается** (`notifyUi=false`) | — |

Источники: [`CWldSessionCommands.cpp#L1380-L1400`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L1380-L1400), [`#L1485-L1498`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L1485-L1498), [`#L2420-L2450`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2420-L2450), [`UserQueueReorder.cpp#L207-L215`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ui/UserQueueReorder.cpp#L207-L215). **[A+B]**

Покрытие по путям ввода (в терминах ограничений задания):

| Путь | `OnCommandIssued` | Замечание |
| --- | --- | --- |
| Мышь ПКМ по земле / сущности, включая attack-move (`A`+ПКМ) | да, arm `DispatchOrderCommandMode` → `IssueMoveOrderForDrag`/`IssueAttackMoveToGround`/`IssueOrderAtEntity` | — |
| Drag с «patrol-restart» (Move→Patrol) | частично: `RestartMoveCommandAsPatrol` переписывает хвост **до** нового issue, но сама функция вызывается из `HandleEvent`, а не из Lua | наблюдатель увидит только итоговые приказы, не промежуточные |
| Shift-очередь | да (`Clear=false` в таблице) | но нет `ID`, нельзя сопоставить с записью |
| Stop, Guard, transport (load/unload/ferry) | да (`ISSUE_Command`) | — |
| Горячие клавиши (Hotbuild/кейбиндинги) — те, что идут через `IssueCommand`/`IssueUnitCommand`/`IssueBlueprintCommand` | да, потому что это те же `ISSUE_Command` | — |
| Горячие клавиши, идущие **напрямую через sim-Lua** (`IssueMove` и т.п. из ключевых действий) | **нет**: sim-Lua не проходит через UI-плейаут | критично для модов, которые выдают приказы из sim |
| Постройка/upgrade из UI | да, `CommandType=None` + `Blueprint` | это не приказ юниту на движение |
| Редактирование очереди (удаление/перестановка) | **нет** (`notifyUi=false`) | — |
| Приказы других модов, выданные из UI через `IssueUnitCommand` | да | — |
| Приказы других модов из sim | **нет** | — |

### 4.2. Можно ли по событию пометить запись

По содержимому события — **нет**: в таблице нет `ID`/`cmd` ([`#L2678-L2765`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2678-L2765)). Единственный Lua-доступный `ID` — через `UserUnit:GetCommandQueue()` уже **после** события (и то там `ID` — из helper'а UI-очереди, [`UserUnitLua.cpp#L2540-L2544`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2540-L2544)). То есть «поймать приказ» превращается в «после факта угадать, какая из N записей новая», а на Shift-очереди и на быстрых приказах это ненадёжно. **[D]**

### 4.3. Как передать событие в sim и какие гонки это даёт

Обычный канал — `SimCallback({Func=..., Args=...})`, доставка следующим тиком; ограничение: `Args` должен быть простым Lua-типом, юнит передаётся `addUnitSelection` (в моде это уже используется — `hook/lua/SimCallbacks.lua`).

Гонки, которые нужно принять в дизайн:

1. **Приказ игрока и выпуск сквада в одном тике.** UI-событие дойдёт до sim как минимум на тик позже; sim-тик сборки может выполниться раньше и снять `IssueClearCommands` — ручной приказ, отданный в этом интервале, будет стёрт. Это ровно то, что запрещено. Никакой последовательности «сначала observer, потом очистка» из Lua не построить, потому что UI и sim — разные тики.
2. **`clear=true` уже всё стёр.** Если игрок дал приказ без Shift, движок очистил очередь **до** `UI_OnCommandIssued`; восстановить «что было» нельзя, а sim-мод уже потерял свои записи.
3. **Порядок «событие → QueueChanged».** `InsertCommandToQueue` эмитит `UCQS_CommandInserted`, фабричное добавление — нет (это не `CUnitCommandQueue`).
4. **Моды, работающие из sim.** Их приказы не попадут в `OnCommandIssued` вовсе.
5. **Ре-энтрантность.** `OnCommandIssued` вызывается через `callback.Call_Object` без `pcall`-контракта для Lua — ошибка Lua в обработчике логируется движком (`Warnf`), но выполнение движковой выдачи уже завершено.

---

## 5. Q4. FAF-Binary-Patches и RE: где искать

Что есть в `b8f962b` (проверено):

- `DeleteCommand` (0x843F20) — единственная queue-mutating функция UE-уровня (`LuaCFuncs.h#L1022`).
- `SetCurrentFactoryForQueueDisplay`/`IncreaseBuildCountInQueue`/`DecreaseBuildCountInQueue` (0x836360/0x8366C0/0x836900) — очередь строительства, не маршрут.
- `UnitSetBlockCommandQueue` (0x6C6570), `UnitGetCommandQueue` (0x6CE200), `UnitPrintCommandQueue` (0x6CE420).
- **`RemoveCommandFromUnitQueue` отсутствует** как Lua-функция движка.

Где смотреть дальше, если понадобится: `faf-re` восстанавливает `ISTIDriver` vtable (slot «CMDST_RemoveCommandFromQueue» → [`ISTIDriver.h#L168-L175`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/ISTIDriver.h#L168-L175)), `CDecoder::DecodeRemoveCommandFromQueue` ([`CDecoder.cpp#L639-L648`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/misc/CDecoder.cpp#L639-L648)) и `Sim::RemoveCommandFromUnitQueue`. Вывод: **opcode and API уже существуют в движке**, но нет **Lua-биндинга**, доступного моду.

Второй потенциальный путь: `Sim::DecreaseCommandCount` **в отличие от `RemoveCommandFromUnitQueue`** не unit-scoped и не удаляет запись — он уменьшает счётчик [`SimCommands.cpp#L321-L330`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/SimCommands.cpp#L321-L330). Это **не** средство снятия хвоста.

---

## 6. Q5. Cleanup: смерть, смена владельца, снятие Guard, clear/remove группы, отключение мода

Разбираю по пунктам, что реально доступно:

| Событие | Доступный сигнал | Что можно сделать без нарушения ограничений |
| --- | --- | --- |
| Смерть юнита | `Dead`/`IsDead()`, `GetFractionComplete`, `AddUnitCallback(..., 'OnKilled')` | снять юнита из собственного буфера; **не** трогать очередь |
| Смена владельца (capture/transfer) | `GetArmy()` не совпал | выкинуть из буфера, не пытаться вернуть |
| Снятие Guard у фабрики-помощника | `GetGuardedUnit()` на тике | приостановить группу (`FAULT`), не пытаться продолжить с новой связью (у нас уже так в `GuardValid`) |
| Уничтожение фабрики | `OnKilled`/`Dead` | приостановить группу; считать маршрут недействительным |
| Clear/remove группы в UI мода | явное действие игрока | снять буфер, не трогать `IssueClearCommands` |
| Отключение мода (`enabled=false`) | — | снять буфер и не выдавать приказов; **не** чистить очередь юнитов: они уже ушли или идут штатно |
| Смертью/захватом самого юнита маршрут не «возвращается» | — | ничего |

Важно: чистка «по факту смерти/смены владельца» может быть реализована **без** `IssueClearCommands`, потому что чистить нужно только собственные записи мода, а не очередь юнита. И тут же контрпример: если игрок дал юниту `Guard` на другой юнит и мод не заметил события, юнит уйдёт по Guard, а мод будет считать его «у нас». Единственный более-менее надёжный индикатор — изменение очереди (`GetCommandQueue()`), но он доступен только для sim-типа и, как уже установлено, не отличает источник. **[D]**

---

## 7. Предлагаемый протокол и разбор гонок

Ниже — протокол, который **не требует** сигнала происхождения и **не трогает** ничего, что игрок мог дать. Он не решает задачу «отправить сквад native formation по копии штатного маршрута» полностью — он её **ограничивает** случаем, когда ручных приказов не было (см. §7.4).

### 7.1. Наблюдение вместо управления

1. **Регистрация при построении.** В `AddOnUnitBuiltCallback` фабрики (для Guard-помощника — на охраняемую фабрику, см. §8) сохранять `{built, creator=root, tick}`. Это единственная точка, где **нет** необходимости угадывать: built-callback уже даёт объект [`FactoryUnit.lua#L132-L143`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L132-L143), [`Unit.lua#L4587-L4620`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L4587-L4620). Текущий `runtime.lua` уже так делает.
2. **Не выдавать юниту ни одной команды до сбора.** Ни Move, ни Patrol, ни SetBlock, ни `IssueForm*`. Это единственный способ гарантировать, что «обычные приказы игрока всегда доступны»: мод просто не в очереди.
3. **Считать юнита готовым к сбору по `GetCreator()==root` + живой + `distance` до rally.** Никаких эвристик по `commandType`/координате. Сейчас в `runtime.lua` функция `rallyQueue` применяет фильтр по `commandType==2 or 4` и близости к rally — это допустимо как **чтение**, но не как повод `IssueClearCommands` (см. §7.3).
4. **Сбор и отправка.** При наборе полного состава — `IssueFormPatrol`/`IssueFormMove` **без** предварительного `IssueClearCommands`, **только если** очередь каждого выбранного юнита пуста **или** содержит исключительно записи, за которые мод ручается (см. §7.2). Иначе — не отправлять этот юнит и показать причину.

### 7.2. Что считать «за мод ручается»

Здесь единственный доступный признак — **собственные записи мода**. Значит:

- запись, которую мод сам только что выдал (IssueForm*), можно опознать по факту выдачи (мод знает tick и точки);
- запись, унаследованную от фабрики, опознать нельзя (см. §2);
- запись, данную игроком, опознать нельзя.

Следовательно, безопасное правило: **если очередь юнита непуста в момент сбора — не отправлять, а собрать заново/показать «ждём»**. Это не блокирует ручной приказ: он **уже** выполняется; мод лишь не отправляет этого юнита в formation, потому что не может гарантировать, что не перепишет ручное. Сквад пополнится следующим юнитом. Это соответствует требованию «не стирать ручное», ценой задержки формирования отряда.

### 7.3. Почему не годится `IssueClearCommands(chosen)` из текущего кода

`runtime.lua:342` (`IssueClearCommands(chosen)` перед `IssueFormPatrol/IssueFormMove`) стирает **всю** очередь выбранных. (Второй вызов — `runtime.lua:509` — находится в явном действии игрока `release_move` и ограничением не нарушается: комментарий в коде фиксирует, что это осознанная замена приказов.) Из §2 следует, что выбранные юниты прошли фильтр `rallyQueue`, то есть их очередь — одна Move-запись к rally. Но между тем, как `rallyQueue` прочитан, и вызовом `IssueClearCommands` проходит несколько инструкций Lua **в том же тике**, а ручной приказ игрока мог прийти с **предыдущего** тика и не успеть превратиться в наблюдаемый Move; или игрок мог дать `Stop` (тип 1), который `rallyQueue` вообще не считает «своим» и **не** снимает с выбора (в `rallyQueue` при `size(q)~=1` возвращается `false`, но `size(q)==1` с типом 1 → `false` — значит, исключение произойдёт, но только в этом тике). Также `IssueClearCommands` снимает `AiAttacker->Stop()` — побочный эффект на боевую задачу. **Вывод: текущий код мода уже нарушает ограничение в этом месте.** Это не предложение, а фиксация факта для разработчика.

### 7.4. Гонки

| # | Гонка | Влияние | Что можно гарантировать |
| --- | --- | --- | --- |
| R1 | Игрок дал приказ в тик сбора после чтения очереди | ручной приказ стёрт `IssueClearCommands` | только отказ от `IssueClearCommands` |
| R2 | Игрок дал приказ, который движок уже применил с `clear=true` (без Shift) | очередь юнита уже очищена; мод видит пустую и отправляет своего | игрок теряет очередь; мод не виноват, но и не должен «досылать» свою |
| R3 | Приказ дан через sim-мод | `OnCommandIssued` не сработает | не полагаться на UI-observer для решений |
| R4 | Shift-очередь | в событии нет `ID`, нельзя сопоставить | не сопоставлять |
| R5 | `UI_OnCommandIssued` вызывается уже после sim-driver'а | к моменту события всё отправлено | только читать, не «предотвращать» |
| R6 | Драг с `patrol-restart` | движок переписывает хвост сам | не вмешиваться; считать «очередь изменилась» |
| R7 | Guard/transport на юните | юнит уйдёт не по нашему маршруту | отбрасывать по `IsUnitState` (Guarding), не по очереди |
| R8 | Смена `GetGuardedUnit` у фабрики-помощника | маршрут теперь другой | приостановить группу (уже реализовано) |

### 7.5. Что **не** предлагается

- `SetBlockCommandQueue` — блокирует и ручное (см. §3.4).
- `IssueClearCommands` в момент сбора — стирает всё (§7.3).
- `DeleteCommand` как «снять хвост» — уменьшает счётчик и убирает запись у **всех** юнитов, у которых она есть ([`CUnitCommand.cpp#L1178-L1220`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L1178-L1220), [`cfunc_DeleteCommandL`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/UserLuaUnits.cpp#L2160-L2205)); также это правка чужой (`player-wide`) команды.
- `UI_OnCommandIssued` как «предотвращение» — вызывается после факта (§4.1).

---

## 8. Контрпримеры, нарушающие безопасность

1. **Два юнита, один `cmd`.** Один и тот же Move-объект лежит у фабрики и у юнита. `DeleteCommand(cmd)` уберёт запись **и** у фабрики (если там ещё есть), потому что helper и `CUnitCommand` — один объект. Это нарушает «не менять фабричную очередь».
2. **Игрок дал юниту Move на ту же точку, что последняя точка маршрута.** `rallyQueue` вернёт `true`, `IssueClearCommands` снесёт ручное.
3. **Stop (тип 1) не входит в `rallyQueue`.** Если он пришёл в тик сбора после чтения — он уже в очереди, `IssueClearCommands` его снесёт.
4. **Shift-очередь Patrol из 3 точек** у новорождённого: `size(q)>1` → `rallyQueue` вернёт `false` — юнит не выбран, но **и** не отброшен: `Mетrics:arrived` его не считает, сквад ждёт бесконечно. Это не ошибка безопасности, но пробел в поведении.
5. **`A` + ПКМ (attack-move)** по земле у юнита: приходит `AggressiveMove` (35), `rallyQueue` не считает его своим (`commandType` не 2/4), юнит отбрасывается — хорошо. Но ручной `Move` (2) **принимается** — плохо (§8.2).
6. **Полный `clear` игрока** (ПКМ без Shift) на юните: очередь пуста; мод считает «свободен» и шлёт `IssueForm*`. Это перезапишет **намерение** игрока (он хотел отправить этого юнита в другое место, а мод его забирает). Это ещё один довод за §7.2: «пустая очередь» — не доказательство отсутствия ручного приказа.
7. **`OnCommandIssued` и мод-приказ.** Если мод выдал `IssueMove` из sim, UI-событие не появится; если выдал из UI через `IssueUnitCommand`, появится и UI-мод увидит «свой» приказ как чужой — при попытке «запомнить ручные» получим ложное срабатывание.
8. **Новорождённый уже в selection set фабрики.** §2.2: если фабрика была выделена, юнит наследует её членство в selection set. Игрок, отдавший приказ «по выделению», затронет и его — мод не должен трактовать это как «юнит свободен, потому что ему никто не приказывал».

---

## 9. Минимальные диагностические пробы

Все пробы — в одиночной партии, без автоотправки, на чистом моде-пробнике в стиле `FactoryProbeAuto*`; лог — только санитизированные агрегаты. Каждая проба **опровергает** конкретную гипотезу, а не «проверяет всё».

**P1. `cmd` vs `mInstanceSerial` через UI.** После постройки юнита: UI-очередь фабрики (rally) и UI-очередь юнита должны показать одинаковые `ID` у наследованных записей. Затем дать юниту **вручную** Move в ту же точку и снять `ID` снова.
*Ожидание:* новый `ID` отличается от набора фабрики. *Опровергает:* гипотезу «по `ID` можно отличить ручной приказ от наследства» — если после `clear` от игрока запись получает тот же `ID` (что маловероятно, но проверяется).

**P2. `_c_object` vs `ID`.** В UI один раз сохранить `_c_object` записи юнита и записи фабрики, сравнить `==`, затем сравнить с `ID`. *Опровергает:* гипотезу «`_c_object` не совпадает у копий» (ожидание: совпадает); и «`ID` стабилен после `DecreaseBuildCountInQueue`» — не проверяется здесь.

**P3. `RemoveCommandFromUnitQueue` в Lua 3841.** В `simInit` проверить `type(IssueRemoveCommandFromUnitQueue)` (и `type(RemoveCommandFromUnitQueue)`), вывести только булево. *Опровергает:* гипотезу «это API выгружен и доступен моду». Ожидание по `LuaCFuncs.h#L1022`: `nil`, если в сборке ничего не добавлено.

**P4. `OnCommandIssued` покрытие.** Захватить событие, пройти 8 сценариев: ПКМ по земле; Shift+ПКМ × 2; A+ПКМ; S (Stop); G+ПКМ (Guard); F (Ferry) на транспорте; загрузка в транспорт; постройка из UI. Для каждого — записать `CommandType`, `Clear`, число `Units` и **наличие** поля `ID`/`cmd`.
*Опровергает:* гипотезу «событие содержит идентификатор записи» и «событие приходит до симуляции» (проверяется по тику относительно sim-callback'а).

**P5. Мод из sim. ** Другой sim-мод (или тот же мод через `IssueMove`) выдаёт приказ юниту; проверить, пришёл ли `OnCommandIssued`. *Опровергает:* гипотезу «UI-observer видит все приказы».

**P6. Пустая очередь и ручной Stop.** Игрок даёт `Stop` на юните ровно в тик сбора (по кнопке на UI-моде, чтобы попасть в окно), проверить, стёрся ли `Stop`. *Опровергает/подтверждает:* гонку R1.

**P7. `GetCreator`.** Проверить, что `UserUnit:GetCreator()` у юнита из Guard-помощника возвращает **охраняемую** фабрику, а не помощника (это подтвердит §8 в PR 15 / `CUnitGuardTask` из `faf-re`). *Опровергает:* гипотезу «creator = фактический builder».

**P9. `mUnknownFlag142` через `_c_object`.** Гипотеза: `_c_object` — это `CUnitCommand`, и в сборке 3841 поля `mInstanceSerial`/`mUnknownFlag142` лежат по тем же смещениям, что в `faf-re`. Проверка **только чтением**: в `simInit` взять `Unit:GetCommandQueue()` юнита, у которого есть move-off, и вывести `type(q[1]._c_object)`; затем сравнить `tostring` первых ~0x110 байт с эталонной последовательностью (счётчик, затем bool). Это **не** готовая техника — она зависит от версии exe, — но она даёт ответ «есть ли вообще путь», а не «кажется ли». *Опровергает:* гипотезу «бит недоступен даже косвенно».

**P8. Внешняя фабрика.** Fatboy/авианосец: проверить, что `GetCreator` у юнита = скрытый модуль, а не сам Fatboy (влияет на отбор).

---

## 10. Что API гарантирует, а что только предполагается

**Гарантирует (по коду/аннотациям):**
- `Unit:GetCommandQueue()` не содержит `ID`, `cmd`, `mInstanceSerial`, источника.
- Наследованные копии — те же объекты команд, что у фабрики.
- `IssueClearCommands` — весь `CommandQueue` юнита; `DeleteCommand` — счётчик+запись у всех юнитов с ним.
- `SetBlockCommandQueue` — `UNITSTATE_BlockCommandQueue`, действует на любой следующий приказ.
- UI `ID` берётся из helper'а; `UserUnit:GetCommandQueue` фабрики = rally-очередь.
- `OnCommandIssued` вызывается из `ISSUE_Command`/`ISSUE_FactoryCommand`/`DispatchBuildCommandMode`, **после** отправки.

**Предполагает (нужна игра):**
- Что `_c_object` у копий совпадает (`==`) — вероятно, но не проверено.
- Что `mInstanceSerial` не меняется при инхерите — по коду не меняется, но не проверено.
- Что в вашей сборке 3841 есть `RemoveCommandFromUnitQueue`-Lua — по `LuaCFuncs.h` нет.
- Что UI-событие покрывает все hotkey-пути **вашей** сборки — по коду `hotbuild` идёт через `IssueCommand`, но сторонние моды могут идти через sim.
- Что `GetCreator` у Guard-помощника указывает на охраняемую фабрику.

---

## 11. Что отсутствует (точная формулировка)

Отсутствует **экспорт в Lua бита `mUnknownFlag142`** (фабричный конвейер vs ручной приказ) — в движке такой бит есть (§1, п.7), в Lua-биндингах его нет. И отсутствует **гранулярность ниже уровня команды**: движок не хранит, какая запись фабрики породила какую копию, потому что копия — это тот же объект команды.

Отсутствует **unit-scoped удаление записи очереди из sim-Lua**: `RemoveCommandFromUnitQueue` есть в движке и используется UI (Shift+Ctrl+ПКМ в проверенном RE-коде), но в `FA-Binary-Patches b8f962b` Lua-биндинга нет. С ним задача «оставить move-off/подход, снять хвост» решалась бы **без** бита `mUnknownFlag142` — но только если индекс снимаемой записи известен, а он известен лишь приблизительно (`commandType`/координата), т.е. упирается в то же ограничение задания.

Отсутствует **Lua-поле `cmd`/`ID` в `OnCommandIssued`**: событие содержит `Units`, `Blueprint`, `Target`, `LuaParams`, `CommandType`, `Clear`, но не идентификатор записи.

Это не утверждение «невозможно вообще»: возможные пути — (а) бинарный патч, выгружающий `RemoveCommandFromUnitQueue` в Lua (вне рамок мода), (б) изменение самой модели мода (см. §7), (в) появление поля `cmd` в `OnCommandIssued` в новых сборках. Каждый требует отдельной проверки.

---

## 12. Ссылки

- `fa` `a68486d`:
  - [`lua/ui/game/commandmode.lua#L693-L730`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ui/game/commandmode.lua#L693-L730) — `OnCommandIssued`, `command.Clear`, `command.Units`
  - [`engine/User.lua#L256-L260`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User.lua#L256-L260) — `DeleteCommand`
  - [`engine/User/UserUnit.lua#L129-L140`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User/UserUnit.lua#L129-L140) — `GetCommandQueue` (rally для FACTORY) и `GetCreator`
  - [`engine/Sim/Unit.lua#L56-L64`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L56-L64) — `UnitCommand`
  - [`lua/sim/units/FactoryUnit.lua#L143-L165`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L143-L165) — move-off, порядок с инхеритом
  - [`lua/sim/Unit.lua#L4587-L4620`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L4587-L4620) — callback'и start/built
- `FA-Binary-Patches` `b8f962b`:
  - [`section/SimGetCommandQueue.cpp#L3-L19`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L19)
  - [`include/LuaCFuncs.h#L447`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L447) (`UnitSetBlockCommandQueue`), [`#L523`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L523) (`UnitGetCommandQueue`), [`#L1022`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L1022) (`DeleteCommand`), [`#L1219`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L1219) (`UserUnitGetCommandQueue`)
  - [`include/CObject.h#L13-L31`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/CObject.h#L13-L31) — `_c_object`
- `faf-re` `9ac977f`:
  - [`src/moho/unit/CUnitCommand.h#L340-L365`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.h#L340-L365) — `mInstanceSerial`, `mConstDat`
  - [`src/moho/unit/CUnitCommand.cpp#L536-L545`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L536-L545) — присвоение `mInstanceSerial`
  - [`src/moho/unit/CUnitCommand.cpp#L1467-L1490`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L1467-L1490) — `SimGetCommandQueueInsert`
  - [`src/moho/unit/tasks/CFactoryBuildTask.cpp#L234-L318`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L234-L318) — инхерит тех же объектов
  - [`src/moho/unit/CUnitCommandQueue.cpp#L364-L409`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommandQueue.cpp#L364-L409) — `AddCommandToQueue`/`InsertCommandToQueue`
  - [`src/moho/ai/IAiCommandDispatchImpl.cpp#L935-L947`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L935-L947) — `UNITSTATE_BlockCommandQueue` в диспетчере
  - [`src/moho/unit/core/UnitLuaSetters.cpp#L1996-L2021`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaSetters.cpp#L1996-L2021) — `UnitSetBlockCommandQueue`
  - [`src/moho/sim/CWldSessionCommands.cpp#L1622-L1680`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L1622-L1680) — `ISSUE_RemoveCommandFromUnitQueue`
  - [`src/moho/sim/SimCommands.cpp#L398-L435`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/SimCommands.cpp#L398-L435) — `Sim::RemoveCommandFromUnitQueue`
  - [`src/moho/sim/UserLuaUnits.cpp#L2160-L2205`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/UserLuaUnits.cpp#L2160-L2205) — `DeleteCommand` → `DecreaseCommandCount`
  - [`src/moho/unit/CUnitCommand.cpp#L1178-L1220`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/CUnitCommand.cpp#L1178-L1220) — `DecreaseCount` (удаление у всех юнитов команды)
  - [`src/moho/sim/CWldSessionCommands.cpp#L2678-L2765`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2678-L2765) — поля Lua-объекта события
  - [`src/moho/sim/CWldSessionCommands.cpp#L2835-L2900`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2835-L2900) — `UI_OnCommandIssued`
  - [`src/moho/ui/QueueReorderPlan.h#L13-L45`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ui/QueueReorderPlan.h#L13-L45) и [`UserQueueReorder.cpp#L196-L233`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ui/UserQueueReorder.cpp#L196-L233) — engine addition очереди
  - [`src/moho/unit/tasks/CUnitMoveTask.cpp#L401-L437`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitMoveTask.cpp#L401-L437) — `mUnknownFlag142`
  - [`src/moho/sim/Sim.cpp#L455-L460`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/Sim.cpp#L455-L460) и [`CCommandLuaFunctionRegistrations.cpp#L1984`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1984) — установка `mUnknownFlag142`
  - [`src/moho/unit/core/UserUnitLua.cpp#L2260-L2285`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2260-L2285) — `UserUnit:GetCreator`
  - [`src/moho/unit/core/UserUnitLua.cpp#L2506-L2560`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2506-L2560) — `UserUnit:GetCommandQueue`, `ID`/`type`/`position`

## 13. Соответствие ограничениям задания

| Ограничение | Статус |
| --- | --- |
| Обычные приказы доступны, не блокируются и не стираются | **нарушено текущим `runtime.lua:342`**; протокол §7 этого не делает (`runtime.lua:509` — явное действие игрока, допустимо) |
| Не очищать очередь по типу/координате/времени | текущий `rallyQueue` + `IssueClearCommands` = ровно это; в протоколе §7 — нет |
| Не менять фабричную очередь/repeat/Guard/rally | протокол §7 только читает; `IssueClearFactoryCommands` остаётся только в явной ручной настройке rally |
| Не player-wide удаление без охвата | `DeleteCommand` исключён (§7.5) |
| Не присваивать посторонних | `GetCreator` + собственная регистрация built; без world scan |
