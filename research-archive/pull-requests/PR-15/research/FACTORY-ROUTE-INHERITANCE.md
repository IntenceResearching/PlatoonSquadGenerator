# Наследование маршрута фабрики юнитами: нативные API FAF

**Статус:** исследовательский документ. Рабочий код мода (`PlatoonSquadGenerator/`, `SquadAssembly/`) не изменялся; все находки относятся к нативному движку и открытым исходникам FAF.

**Целевой сценарий (требование):** игрок обычными командами задаёт фабрике rally и последующий Patrol; юнит штатно выходит с фабрики и идёт к rally; он **не должен** самостоятельно уходить дальше по Patrol до сборки полного сквада; собранный сквад получает копию фабричного маршрута через нативные формационные приказы; после выпуска мод больше не управляет этими юнитами.

## Как читать этот документ

Каждый вывод помечен уровнем доказательности:

| Метка | Что означает |
| --- | --- |
| **[A]** | Доказано по исходникам/аннотациям FAF: `FAForever/fa` (Lua и `engine/`-определения) и `FAForever/FA-Binary-Patches` (патчи exe) |
| **[B]** | Доказано по восстановленным исходникам движка `Draiget/faf-re` (scfa-re) — reverse-engineering движка Moho с адресами функций оригинального бинарника и заявленной побитовой replay-parity с ритейл/FAF. Не первичный exe и не проект FAF; для критичных решений требует живой игровой сверки (см. «Ограничения») |
| **[C]** | Факт игровых проб этого репозитория (`evidence/`, `FactoryProbeAuto*`) — реальные игровые логи FAF, санитизированные |
| **[D]** | Предположение/гипотеза или непроверенное утверждение. Не использовать как факт |

### Источники и закреплённые версии

| Источник | Commit SHA | Роль |
| --- | --- | --- |
| [FAForever/fa](https://github.com/FAForever/fa/tree/a68486dd8b2606f4f03a1337360160c520dc73d2) | `a68486dd8b2606f4f03a1337360160c520dc73d2` | Игровой Lua FAF и аннотации engine API |
| [FAForever/FA-Binary-Patches](https://github.com/FAForever/FA-Binary-Patches/tree/b8f962b56d62271301041801eb7390f1fd582135) | `b8f962b56d62271301041801eb7390f1fd582135` | Патчи/декомпиляция exe: поля очередей, список Lua-функций движка |
| [Draiget/faf-re](https://github.com/Draiget/faf-re/tree/9ac977fb45366896bd6cc0d47f92fa23118efee6) (scfa-re, переименован 2026-12-08) | `9ac977fb45366896bd6cc0d47f92fa23118efee6` | Восстановленные исходники движка Moho (с адресами 0x…) |
| Пробы этого репозитория | ветка `arena/0a51cd2a-platoonsquadgenerator` | Игровые наблюдения: `evidence/game-28259819.md`, `evidence/raw-extract/*.probe.txt` |

Ссылки на строки далее даются для этих SHA. Список типов команд (1–39) в `fa` помечен как «определён движком», см. [FA-Binary-Patches PR #22](https://github.com/FAForever/FA-Binary-Patches/pull/22).

---

## 1. Модель движка: у фабрики две разные очереди

**[A+B] У фабрики физически две независимые структуры, и это главное разделение документа:**

1. **Обычная очередь команд юнита** (`Unit::CommandQueue`, `vector<WeakPtr<CUnitCommand>>`) — то, что в sim-Lua возвращает `Unit:GetCommandQueue()`. Для фабрики здесь лежат **заказы строительства** `BuildFactory` (commandType `7`) с `blueprintId`, а также прочие команды, например `Guard` (`15`) у ассистента. Доказательства:
   - sim `Unit:GetCommandQueue()` возвращает именно `unit->CommandQueue->mCommandVec`: [faf-re `src/moho/unit/core/UnitLuaGetters.cpp#L1455-L1496`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaGetters.cpp#L1455-L1496) (`cfunc_UnitGetCommandQueueL`, 0x006CE280). **[B]**
   - Реальные игровые снимки фабрик: `queue=7:url0107,7:url0106` (заказы постройки) и `queue=15:urb0101` (Guard у фабрики-ассистента): **[C]** [`evidence/raw-extract/game-28257089.probe.txt`](../evidence/raw-extract/game-28257089.probe.txt), формат строки описан в `FactoryProbeAuto11/lua/sim/auto_probe.lua` (обход `item.commandType: item.blueprintId`).
   - Аннотация `UnitCommand` с полями `commandType`, `x/y/z`, `targetId`, `blueprintId`, `_c_object`: [fa `engine/Sim/Unit.lua#L56-L64`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L56-L64); реально заполняемые поля подтверждены патчем [FA-Binary-Patches `section/SimGetCommandQueue.cpp#L3-L19`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L19) (те же типы 1–39 в комментарии там же, строки 21–59). **[A]**

2. **Rally-очередь («factory command queue»)** — маршрут игрока: Move/Patrol (и ferry-заказы). Хранится отдельно: `CAiBuilder::mFactoryCommands` (`vector<WeakPtr<CUnitCommand>>`): [faf-re `src/moho/ai/CAiBuilderImpl.cpp#L480-L483`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/CAiBuilderImpl.cpp#L480-L483) (`BuilderGetFactoryCommandQueue`, 0x0059F470), тип хранилища — там же, строки 41–61. **[B]**
   - В неё попадают приказы игрока: движок разделяет выделение по категории `RALLYPOINT` и шлёт приказ фабрикам отдельным «factory command»-путём: [faf-re `src/moho/sim/CWldSessionCommands.cpp#L517-L532`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L517-L532) (`SplitSelectionByRallyPointCategory`) и [`#L1917-L1975`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L1917-L1975) (`IssueMoveOrderForDrag`: для rally-единиц — `ISSUE_FactoryCommand` с `Move`/`AggressiveMove`; для остальных — `Move`/`FormMove`). **[B]**
   - Категории подтверждены синтаксисом FAF: `FACTORY` — «Replaces the unit's command queue with the rally point orders. Also gives it a default rally point order upon creation» (для UI-объектов юнита; см. §2), `RALLYPOINT` — «Causes orders given to the unit to be added to the rally point queue»: [fa `engine/Core/Categories.lua#L96-L98`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Core/Categories.lua#L96-L98) и [`#L166-L168`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Core/Categories.lua#L166-L168). У игровых фабрик обе категории: [fa `units/UEB0101/UEB0101_unit.bp#L22-L42`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/units/UEB0101/UEB0101_unit.bp#L22-L42) (`FACTORY`, `RALLYPOINT`), command caps фабрики включают `RULEUCC_Move`/`RULEUCC_Patrol` — фабрика легально принимает Move и Patrol: там же, `General.CommandCaps`. **[A]**
   - Два отдельных API подтверждают разделение и в Lua: `IssueClearFactoryCommands(factories)` — «Clears out all commands issued on the group of factories **without affecting the build queue**»: [fa `engine/Sim.lua#L822-L830`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L822-L830); в движке он зовёт именно `BuilderClearFactoryCommandQueue()`: [faf-re `src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1886-L1904`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1886-L1904) (0x006F2580). А `IssueClearCommands(units)` чистит `unit->CommandQueue` (`ClearCommandQueue()`): [faf-re `src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1086-L1137`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1086-L1137) (0x006F1950) и rally-очередь фабрики **не** трогает. **[A+B]**

**Какие commandType реально бывают в маршруте.** Типы команд — таблица 1–39 ([fa `lua/sim/commands/shared.lua#L22-L60`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/commands/shared.lua#L22-L60), `UnitQueueDataToCommand` — там же, [строки 237+](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/commands/shared.lua#L237)). В rally-очереди по коду движка встречаются как минимум: `Move` (2) и `AggressiveMove` (35) от ввода мышью ([faf-re `CWldSessionCommands.cpp#L1930-L1974`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L1930-L1974)), `Patrol` (16) от patrol-ввода (arm `RULEUCC_Patrol` обрабатывает и парную rally-половину: [там же, `#L260-L345`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L260-L345)), `TransportLoadUnits` (22) от ferry-маршрутов (валидация и удаление «протухших» ferry-заказов: [faf-re `src/moho/ai/CAiBuilderImpl.cpp#L407-L436`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/CAiBuilderImpl.cpp#L407-L436)). Стартовая точка по умолчанию создаётся как `Move` (2): [там же `#L347-L391`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/CAiBuilderImpl.cpp#L347-L391). **[B]** Точный набор типов для ввода «rally + последующий Patrol» в живой игре не снимался — **[D]**, проверяется диагностическим сценарием D2 (§10).

---

## 2. Q1. Как прочитать полный маршрут фабрики отдельно от очереди строительства

### Sim-сторона: полного чтения НЕТ

**[A+B] Доказано: sim-Lua не может прочитать полный rally-маршрут фабрики.** `Unit:GetCommandQueue()` возвращает обычную очередь (стройка/Guard), а не rally-очередь (§1). Единственный rally-геттер в sim — [`Unit:GetRallyPoint()`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L259-L263) («Returns the rally point for the factory», `Vector`). Его реальная семантика по движку:

- возвращает позицию **первого** приказа rally-очереди (`BuilderGetFactoryCommand(0)`), либо `nil`, если юнит не фабрика/очередь пуста: [faf-re `src/moho/unit/core/UnitLuaGetters.cpp#L3026-L3054`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaGetters.cpp#L3026-L3054) (`cfunc_UnitGetRallyPointL`, 0x006D0650). **[B]**
- если rally-очередь ещё пуста, движок подставляет стартовую точку из blueprint `Economy.InitialRallyX/Z` (дефолты X=0, Z=5, повёрнутые по ориентации фабрики): [faf-re `src/moho/ai/CAiBuilderImpl.cpp#L347-L391`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/CAiBuilderImpl.cpp#L347-L391) и [faf-re `src/moho/resource/blueprints/RUnitBlueprint.cpp#L350-L351`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/resource/blueprints/RUnitBlueprint.cpp#L350-L351); поля описаны и в FAF: [fa `engine/Core/Blueprints/UnitBlueprint.lua#L750-L753`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Core/Blueprints/UnitBlueprint.lua#L750-L753). **[A+B]**
- `GetRallyPoint()` **только читает** (не создаёт стартовую точку) — так исправляли десинк от UI-вызова геттера; см. [FAF PR #6578](https://github.com/FAForever/fa/pull/6578) (merge `135e4a089367529d30ab0e4bb45011fb7a3955a8`) и faf-re по ссылке выше. **[A+B]**

Остальные точки маршрута (Patrol-колена, второй и последующие Move) через sim-Lua недоступны: другого API в `engine/Sim/Unit.lua` нет (полный список методов юнита — там же), в списке Lua-функций движка нет ничего похожего на «get factory queue» ([FA-Binary-Patches `include/LuaCFuncs.h#L523-L589`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L523-L589)). **[A]** Не додумывать альтернативы: sim-чтения маршрута нет.

### UI-сторона: маршрут читается целиком

**[A+B] `UserUnit:GetCommandQueue()` у юнита с категорией `FACTORY` возвращает rally-очередь**, а не обычную:

- Аннотация FAF: [fa `engine/User/UserUnit.lua#L129-L132`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User/UserUnit.lua#L129-L132) — «If the unit has the `FACTORY` category, returns the rally point command queue»; поведение категории `FACTORY` ввёл тот же [PR #6578](https://github.com/FAForever/fa/pull/6578) (баг Megalith: `GetCommandQueue` возвращал rally-очередь скрытой фабрики вместо команд самого юнита; см. changelog [fa `lua/ui/lobby/changelog/generated/2025-02-14-3818.lua#L275`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ui/lobby/changelog/generated/2025-02-14-3818.lua#L275)). **[A]**
- В движке это `SelectActiveQueue`: если у юнита есть factory-очередь, Lua получает её; иначе — обычную: [faf-re `src/moho/unit/core/UserUnitLua.cpp#L194-L202`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L194-L202) и [`#L2506-L2560`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2506-L2560) (`cfunc_UserUnitGetCommandQueueL`, 0x008C5480). **[B]**
- Реальная структура записи — `UICommandInfo` с полями `type` (строковое имя команды, например `'Move'`), `ID`, `position`: [fa `engine/User/UserUnit.lua#L75-L78`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User/UserUnit.lua#L75-L78). В движке каждая строка — `{ID = helper->mConstantData.cmd, type = <лексика EUnitCommandType>, position = <цель>}`: [faf-re `UserUnitLua.cpp#L2537-L2550`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2537-L2550) (ключи `ID`/`type`/`position` — [там же `#L105-L118`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L105-L118)). **[A+B]**
- Игровой код это подтверждает: `lua/ui/game/rallypoint.lua` читает у выбранной фабрики `unit:GetCommandQueue()` и рисует маркер по **последней** команде очереди («Shows the first command in the queue for selected factories»): [fa `lua/ui/game/rallypoint.lua#L1-L33`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ui/game/rallypoint.lua#L1-L33). **[A]**

Очередь строительства UI читает отдельным API (`SetCurrentFactoryForQueueDisplay`, `IncreaseBuildCountInQueue`, `DecreaseBuildCountInQueue` — [FA-Binary-Patches `include/LuaCFuncs.h#L982-L985`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L982-L985)); маршруту она не мешает. **[A]**

### Вывод Q1

| Задача | Sim-Lua | UI-Lua |
| --- | --- | --- |
| Полный маршрут фабрики (rally + Patrol …) | **Нет API.** Только `GetRallyPoint()` — первая точка | **`UserUnit:GetCommandQueue()`** фабрики: `ID`/`type`/`position` всей rally-очереди |
| Очередь строительства | `Unit:GetCommandQueue()`: записи `BuildFactory` (7) с `blueprintId` (+ Guard 15 и др.) | `SetCurrentFactoryForQueueDisplay` и др. |
| Разделение структур | доказано: `Unit::CommandQueue` ≠ `AiBuilder::mFactoryCommands` | доказано: `GetCommandQueue` возвращает factory-очередь при её наличии |

Практическое следствие для сценария: **маршрут нужно читать на UI-стороне мода и передавать в sim** через существующий канал UI→sim (или принимать решения в UI-слое). Sim-слой сам маршрут фабрики не увидит. Степень «отдельно от очереди строительства» полная: это разные объекты движка. **[A+B]**

---

## 3. Q2. `GetRallyPoint`, `GetCommandQueue` и API фабричных команд — сравнение

| API | Сторона | Что делает на самом деле | Источник |
| --- | --- | --- | --- |
| `Unit:GetCommandQueue()` | sim | Lua-копия обычной очереди юнита (`Unit::CommandQueue`): для фабрики — заказы строительства (7) и прочие команды (15, …); поля `commandType`, `x/y/z`, `targetId`, `blueprintId`, `_c_object` | [fa `engine/Sim/Unit.lua#L163-L167`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L163-L167); [faf-re `UnitLuaGetters.cpp#L1455-L1496`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaGetters.cpp#L1455-L1496); патч [FA-Binary-Patches `SimGetCommandQueue.cpp#L3-L19`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L19) |
| `Unit:GetRallyPoint()` | sim | Позиция **первой** команды rally-очереди (или стартовая InitialRally при пустой очереди); `nil` для не-фабрики. Не отдаёт остальные точки | [fa `engine/Sim/Unit.lua#L259-L263`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L259-L263); [faf-re `UnitLuaGetters.cpp#L3026-L3054`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaGetters.cpp#L3026-L3054) |
| `IssueFactoryRallyPoint(units, position)` | sim | Добавляет `Move` (один общий command id на весь вызов) в rally-очередь каждой фабрики (`BuilderAddFactoryCommand(cmd, -1)`); **не** трогает очередь строительства | [fa `engine/Sim.lua#L856-L863`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L856-L863); [faf-re `src/moho/sim/Sim.cpp#L408-L468`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/Sim.cpp#L408-L468) (0x006F14D0, общий `issuedCommand`) |
| `IssueClearFactoryCommands(factories)` | sim | Полностью очищает **rally-очередь** (`BuilderClearFactoryCommandQueue`); очередь строительства не трогает. Штатный паттерн «сменить rally»: clear + `IssueFactoryRallyPoint` (так делает AI: [fa `lua/sim/FactoryBuilderManager.lua#L512-L557`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/FactoryBuilderManager.lua#L512-L557)) | [fa `engine/Sim.lua#L822-L830`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L822-L830); [faf-re `CCommandLuaFunctionRegistrations.cpp#L1886-L1904`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1886-L1904) |
| `IssueMoveOffFactory(units, position)` | sim | Выдаёт `Move` с **особым флагом move-off-factory lane** — штатную команду схода с площадки. Её создаёт `FactoryUnit.OnStopBuild` в том же тике, что и завершение постройки | [fa `engine/Sim.lua#L937-L944`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L937-L944); [faf-re `CCommandLuaFunctionRegistrations.cpp#L1906-L1930`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1906-L1930) (0x006F29D0) |
| `IssueFactoryAssist(units, target)` | sim | Команда «фабрика ассистит фабрику»; в обычной очереди ассистента появляется `Guard` (15) — см. игровые снимки **[C]** | [fa `engine/Sim.lua#L848-L855`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L848-L855) |
| `UserUnit:GetCommandQueue()` | UI | У `FACTORY` — rally-очередь (`ID`/`type`/`position`); у остальных — обычную. Это **чтение** того, что игрок видит как маршрут | см. §2 |
| `DeleteCommand(commandId)` | UI | **Не точечное удаление записи.** Декремент счётчика пакетной команды игрока (`DecreaseCommandCount(cmd, 1)`); см. Q4 | [fa `engine/User.lua#L256-L260`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User.lua#L256-L260); [faf-re `src/moho/sim/UserLuaUnits.cpp#L2169-L2203`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/UserLuaUnits.cpp#L2169-L2203) (0x00843FA0) |
| `IsCommandDone(cmd)` | sim | `true`, если handle команды уже мёртв/просрочен (объект команды уничтожен) | [fa `engine/Sim.lua#L719-L722`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L719-L722); [faf-re `CCommandLuaFunctionRegistrations.cpp#L1064-L1084`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L1064-L1084) |
| `SetBlockCommandQueue(block)` | sim | Ставит `UNITSTATE_BlockCommandQueue` (42); диспетчер команд **не стартует новую команду из очереди**, пока флаг стоит (текущая задача не прерывается) | [fa `engine/Sim/Unit.lua#L505-L510`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L505-L510); [faf-re `src/moho/ai/IAiCommandDispatchImpl.cpp#L935-L946`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L935-L946) |
| `IssueClearCommands(units)` | sim | `ClearCommandQueue()` обычной очереди каждого юнита (+ останавливает AI-атакер); rally-очередь фабрик не трогает | см. выше |

Однострочные обёртки `IssueToUnit*` (`IssueToUnitMoveOffFactory`, `IssueToUnitClearFactoryCommands`, `IssueToUnitFactoryRallyPoint` и т.д.) — просто варианты для одного юнита: [fa `lua/SimHooks.lua#L165-L172`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimHooks.lua#L165-L172), [`#L215-L223`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimHooks.lua#L215-L223), [`#L280-L288`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimHooks.lua#L280-L288). **[A]**

---

## 4. Q3. Когда и как маршрут наследуется новым юнитом

**Точная цепочка при завершении постройки (штатный BuildFactory, не Upgrade):**

1. Задача постройки `CFactoryBuildTask::Execute` (0x005FA790) завершает прогресс и **синхронно вызывает Lua `OnStopBuild`** (`mBuildHelper.OnStopBuild(true)`): [faf-re `src/moho/unit/tasks/CFactoryBuildTask.cpp#L328-L390`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L328-L390). **[B]**
2. Внутри Lua-колбэка `FactoryUnit.OnStopBuild` движок/штатный код **в этом же тике** выдаёт построенному юниту `IssueToUnitMoveOffFactory` (кроме авиации), с комментарием: «Moving off factory has to be issued this tick **so that rally points are issued after it**»: [fa `lua/sim/units/FactoryUnit.lua#L143-L165`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L143-L165) (комментарий — строка 151, вызов — 161). **[A]**
3. Сразу после возврата из Lua-колбэка, **в том же тике**, движок копирует rally-очередь на нового юнита: `InheritQueuedCommandsTo(newUnit)` (0x005FA340) — по одной команде через `AddCommandToQueue(command)`, **те же самые объекты команд** (общие command id): [faf-re `src/moho/unit/tasks/CFactoryBuildTask.cpp#L234-L277`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L234-L277). Порядок вызовов внутри `Execute` — `OnStopBuild` (строка 384) → выбор транспорта/цепочки guard (391–441) → `InheritCommandsTo`/`InheritQueuedCommandsTo` (443/445). **[B]**
   - Вариант `InheritCommandsTo` (0x005FA550) отличается только тем, что **подавляет ведущую серию Move** (для загрузки в транспорт, чтобы юнит не уехал до погрузки): [там же `#L279-L318`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L279-L318). **[B]**
   - Если у задачи постройки есть «rally-единица» (см. Q7 про Guard-помощников), копируется rally-очередь **именно её**: `SnapshotFactoryCommandQueue` читает `mRallyPointUnit->AiBuilder->BuilderGetFactoryCommandQueue()` вместо своей: [там же `#L209-L232`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L209-L232). **[B]**
   - Записи `TransportLoadUnits` не копируются построенным AIR/NAVAL юнитам: [там же `#L260-L271`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L260-L271). **[B]**

**Эмпирическое подтверждение тайминга — [C]** [`evidence/game-28259819.md`](../evidence/game-28259819.md) (проба Auto 10, реальная партия FAF):

- внутри built-callback очередь **построенного** юнита была пуста во всех 82 снимках (снимок сделан до штатной команды схода/ралли — так и задокументировано в `FactoryProbeAuto10/TESTING.md`);
- на фактическом возрасте 2 ticks наземные юниты имели очередь `2,2` (43 из 81; у всех 32 юнитов наземных пар 204/80), авиация — `2` (38 из 38, пары авиафабрик 320/223);
- к 80 ticks часть юнитов была пуста (дошли и «съели» Move), у части команды оставались.

Интерпретация **[B+C]**: у наземного юнита в очереди стоят штатный move-off (`2`, специальная move-off-factory lane — faf-re `CCommandLuaFunctionRegistrations.cpp#L1906-L1930`) и унаследованный `Move` (2) к rally; у авиации move-off отсутствует (комментарий `FactoryUnit.lua:152-153` — «Air units don't need the move order since they fly off the factory by themselves») и остаётся один унаследованный `2`. Что из этого первый move-off, а что rally — по одним номерам типов не установлено **[D]** (диагностический сценарий D1, §10).

**Вывод Q3:** наследование происходит **engine-side, сразу после Lua-колбэка `OnStopBuild` в том же тике**, после штатной команды схода (MoveOff). Окно для мода: в самом built-callback очередь ещё пуста — вмешиваться в неё бессмысленно; фактические приказы появляются ≤2 ticks спустя. Отдельно: `FinishBuildThread` (detach юнита, анимация) идёт позже и на наследование не влияет: [fa `lua/sim/units/FactoryUnit.lua#L269-L296`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L269-L296). **[A+B+C]**

---

## 5. Q4. Можно ли удалить только хвост после rally, сохранив штатный выход и подход

### Прямой ответ

**[A+B] Sim-Lua не имеет API для точечного удаления одной команды из очереди юнита.** В движке такие операции есть (`CUnitCommand::RemoveUnit`, `CAiBuilderImpl::BuilderRemoveFactoryCommand` — [faf-re `src/moho/ai/CAiBuilderImpl.cpp#L572-L583`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/CAiBuilderImpl.cpp#L572-L583)), но в Lua они не выгружены: из Issue-API доступны только `IssueClearCommands` (всю обычную очередь) и `IssueClearFactoryCommands` (rally-очередь фабрики) — перечень функций движка [FA-Binary-Patches `include/LuaCFuncs.h`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h), плюс `IsCommandDone`. Другого нет.

**UI `DeleteCommand(commandId)` тоже не является точечным удалением записи из очереди юнита.** По движку он ищет command-issue-helper игрока по id и шлёт `DecreaseCommandCount(cmd, 1)` — декремент счётчика пакетной команды (для build-заказов это убавление количества постройки), а не «удалить k-ю запись у юнита X»: [faf-re `src/moho/sim/UserLuaUnits.cpp#L2169-L2203`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/UserLuaUnits.cpp#L2169-L2203). Поскольку унаследованные копии **разделяют** command id с rally-командами фабрики (§4, п.3), эффект `DeleteCommand` на такие общие команды не установлен и как способ подрезать хвост одного юнита **не доказан** **[D]**.

**[B] Вывод: гарантированного способа удалить ровно хвост после rally, оставив штатные MoveOff и подход к rally, нет.** Это ответ на вопрос прямо, без обходных формулировок.

### Что реально доступно (обходные схемы, требуют проверки)

1. **«Заморозить» очередь на подходе и очистить хвост в момент сбора.** `SetBlockCommandQueue(true)` не даёт диспетчеру стартовать **следующую** команду ([faf-re `IAiCommandDispatchImpl.cpp#L935-L946`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L935-L946)); текущий Move к rally при этом завершается штатно. Когда юнит стоит на rally, его очередь содержит **только хвост** (штатный MoveOff и Move к rally уже потреблены и удалены диспетчером — непатрульные команды при завершении удаляются: [там же `#L1025-L1044`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L1025-L1044)). Тогда `IssueClearCommands` в момент выпуска сквада удаляет **только хвост**, повторный Move к rally не нужен, выход и подход — штатные. Схема **[B]**-обоснована по коду движка, в живой игре не проверена **[D]**; гонки (опоздал с блокировкой — юнит уже шагнул по Patrol) требуют отдельной обработки.
2. **`IssueStop` / `IssueClearCommands` с приходом на rally «по факту».** Очистка очереди, когда юнит уже на rally, также равносильна удалению хвоста; но окно между «дошёл до rally» и «ушёл по Patrol» может быть меньше тика — надёжность не доказана **[D]**.
3. Полностью штатный наследованный маршрут оставить нетронутым и не удерживать юнитов (отказ от пункта 3 сценария) — в пределах этого документа отмечается только как граничный вариант.

Повторный `IssueMove` к rally (вариант текущего рабочего мода) сознательно не предлагается: требование сценария его исключает.

---

## 6. Q5. Как отличить унаследованный маршрут от приказа игрока

**Прямой ответ: надёжного sim-способа нет.** Доказательная часть:

- Записи очереди не несут источника приказа: поля `commandType`, `x/y/z`, `targetId`, `blueprintId`, `_c_object` ([fa `engine/Sim/Unit.lua#L56-L64`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L56-L64); патч [FA-Binary-Patches `SimGetCommandQueue.cpp#L3-L19`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L19)). Тип команды (`Move`/`Patrol`) одинаков и для наследованного, и для выданного игроком.
- `GetCurrentCommandSource()` описывает активный источник **в момент обработки команды**, а не свойство лежащей в очереди записи: [fa `engine/Sim.lua#L618-L628`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L618-L628); ретроспективно «кто выдал» он не восстанавливается.
- Тайминг («появилось ≤2 ticks после built — значит унаследованное») — **эвристика** **[D]**: игрок может отдать приказ в то же окно; очередь меняется между опросами (см. ограничения [`evidence/game-28259819.md`](../evidence/game-28259819.md)).

**Кандидат (не доказан вживую): сравнение `ID` на UI-стороне.** Унаследованные копии **разделяют** командный объект и command id с rally-записями фабрики (§4, п.3): [faf-re `CFactoryBuildTask.cpp#L260-L275`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L260-L275), общий id на весь вызов выдачи — [faf-re `src/moho/sim/Sim.cpp#L443-L456`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/Sim.cpp#L443-L456). UI-очередь юнита отдаёт `ID` каждой записи ([faf-re `UserUnitLua.cpp#L2537-L2542`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitLua.cpp#L2537-L2542)). Схема различения: снимок `ID` rally-очереди фабрики на момент выпуска; запись маршрута юнита с `ID` из этого множества — унаследованная; с другим `ID` — поздний приказ игрока/мода. Оговорки **[D]**: (1) модель общих id установлена по RE-коду, не в живом клиенте FAF; (2) при смене rally на фабрике старые id исчезают из её очереди, но копии у юнитов остаются; (3) сим-выданные модом команды получают свои id из sim command DB. Проверяется сценарием D3.

**Вывод Q5:** sim — надёжного различения нет, это нужно явно зафиксировать в контракте мода; UI — кандидат через `ID`, требует игровой проверки до использования.

---

## 7. Q6. Как воспроизвести несколько Move/Patrol в формации, включая замыкание Patrol

### Штатный паттерн FAF

Канонический код уже есть в игре — маршрут platoon'а в формации: [`lua/ScenarioFramework.lua#L548-L572`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ScenarioFramework.lua#L548-L572) (`PlatoonPatrolRoute`: «Since the patrol has no end, the angles are gonna be the same for all squads») и [`lua/platoon.lua#L4166-L4187`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/platoon.lua#L4166-L4187) (`IssuePatrolAlongRoute`):

```lua
-- исследовательский псевдокод, не код мода
local angles = FormationCommands.GetAnglesForRoute(route)  -- без initialPosition
for i, pos in ipairs(route) do
    IssueFormPatrol(units, pos, formation, angles[i])
end
```

- `GetAnglesForRoute(path, initialPosition)` считает ориентацию каждой точки от предыдущей; **без `initialPosition` угол первой точки считается от последней** — это и есть ориентационное замыкание петли: [fa `lua/sim/FormationCommands.lua#L35-L52`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/FormationCommands.lua#L35-L52) (строка 43: `positions[k - 1] or initialPosition or positions[count]`). Для Move-этапа первая точка, наоборот, считается от текущей позиции сквада (см. `PlatoonMoveRoute`, [там же `ScenarioFramework.lua#L530-L546`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ScenarioFramework.lua#L530-L546)). **[A]**
- `UnitsFormationOrder(units, fn, positions, angles, formation)` проходит маршрут, выдавая `IssueFormMove`/`IssueFormPatrol`/`IssueFormAggressiveMove` на каждую точку: [fa `lua/sim/FormationCommands.lua#L67-L97`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/FormationCommands.lua#L67-L97). `degrees` — ориентация строя: юг 0, восток 90: [fa `engine/Sim.lua#L872-L907`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L872-L907). **[A]**
- Валидные имена формаций: `'AttackFormation' | 'GrowthFormation' | 'NoFormation' | 'None' | 'none'`: [fa `lua/formations.lua#L13`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/formations.lua#L13). **[A]**

### Замыкание Patrol — делает движок, отдельную «возвратную» точку добавлять НЕ нужно

**[B]** Цикл патруля — нативная ротация очереди: когда нога `Patrol` (16) или `FormPatrol` (18) завершена и в очереди есть ещё команды, диспетчер **переносит завершённую команду в конец очереди** (`MoveFirstCommandToBackOfQueue`), а не удаляет её; непатрульные команды при завершении удаляются: [faf-re `src/moho/ai/IAiCommandDispatchImpl.cpp#L983-L1044`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L983-L1044) (адреса 0x00598EC3–0x00599023). Отсюда:

- последовательность `FormPatrol(P1)…FormPatrol(Pn)` образует цикл P1→…→Pn→P1 «сама» — как и shift-очередь patrol-точек игрока;
- явно замыкать маршрут повторной точкой P1 **не нужно** (иначе P1 получится дважды в цикле);
- Move-этапы потребляются и в цикл не возвращаются: `Move(R)` + `P1..Pn` даёт R→P1→…→Pn→P1→…;
- одиночная patrol-команда без соседей в очереди при завершении **удаляется** (там же, ветка `GetNextCommand() == nullptr`) — не моделировать «вечный патруль на одну точку» одной командой; для копии маршрута это не проблема, т.к. точек ≥2 по условию. **[B]**

### Ловушки

- **`IssueFormPatrol` с `'NoFormation'`/невалидной формацией не двигает юниты вообще** — прямой комментарий в коде FAF: [fa `lua/platoon.lua#L4169-L4176`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/platoon.lua#L4169-L4176). Использовать `GrowthFormation`/`AttackFormation` либо неформационные `IssueMove`/`IssuePatrol`. **[A]**
- `IssueFormPatrol` **не возвращает `SimCommand`** — ручек `IsCommandDone` на ноги маршрута нет; `UnitsFormationOrder` для patrol вернёт пустой список: [fa `engine/Sim.lua#L904-L913`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L904-L913), [fa `lua/sim/FormationCommands.lua#L76-L78`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/FormationCommands.lua#L76-L78). Частичное применение серии приказов не исключено (см. `REPORT-MANUAL-ORDERS.md`, п.6); после частичного сбоя повторять всю серию автоматически нельзя без отдельной схемы. **[A]**
- Нативный шаблон «перечитать очередь и выдать заново» — `lua/sim/commands/copy-queue.lua` (`CopyOrders`, [строки 36–90](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/commands/copy-queue.lua#L36-L90)) и `Unit.ReissueCommandQueue` ([fa `lua/sim/Unit.lua#L4806-L4833`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L4806-L4833)): они читают `GetCommandQueue()` (обычную очередь) и переигрывают через `UnitQueueDataToCommand`. Для **формационной** копии маршрута фабрики они не годятся напрямую (нет формации; `FormMove`/`FormPatrol` там отыгрываются неформационными `IssueMove`/`IssuePatrol` — [fa `lua/sim/commands/shared.lua#L237-L299`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/commands/shared.lua#L237-L299)), но подтверждают общий принцип: очередь = список, который можно переиграть по записям. **[A]**

### Рекомендуемая форма копии маршрута для сценария

Собранный сквад стоит на rally (Move-этап потреблен); копия маршрута = те же шаги, что UI прочитал с фабрики: `IssueFormMove` для Move-шагов, `IssueFormPatrol` для Patrol-шагов, углы из `GetAnglesForRoute` (замыкание петли и ориентация — нативные). После выдачи мод отпускает юнитов: никаких `SetBlockCommandQueue(true)` не остаётся, никаких скрытых callback — пункт 5 сценария выполняется «нулевым» действием. **[A+B]**

---

## 8. Q7. Воздушные, морские, мобильные/экспериментальные фабрики, Guard-помощники

### Наземные фабрики (`FactoryUnit`)

`OnStopBuild` выдаёт `IssueToUnitMoveOffFactory` всем построенным, **кроме AIR**; точка схода (`CalculateRollOffPoint`) выбирается из blueprint `Physics.RollOffPoints` ближе всего к rally ([fa `lua/sim/units/FactoryUnit.lua#L314-L365`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L314-L365)); фабрика блокирует свою очередь до физического освобождения площадки (`RolloffBody`, [там же `#L392-L415`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L392-L415)). **[A]** Гейты (`QuantumGateUnit`) — наследник `FactoryUnit`, без особенностей: [fa `lua/sim/units/QuantumGateUnit.lua`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/QuantumGateUnit.lua). **[A]**

### Авиация

- MoveOff **не выдаётся**: «Air units don't need the move order since they fly off the factory by themselves»: [fa `lua/sim/units/FactoryUnit.lua#L150-L161`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L150-L161). **[A]**
- В очереди унаследованный маршрут появляется сразу: у построенных AIR юнитов на 2 ticks — один `2` против `2,2` у наземных: **[C]** [`evidence/game-28259819.md`](../evidence/game-28259819.md).
- Записи `TransportLoadUnits` (ferry) в наследованный маршрут AIR/NAVAL юнитам не копируются **[B]** (§4); фактический эффект ferry-маршрутов на авиацию/море в живой игре не проверялся **[D]**.

### Морские фабрики (`SeaFactoryUnit`)

- Своя `CalculateRollOffPoint` при blueprint-флаге `Physics.ComputeRollOffPoint` (иначе штатная): [fa `lua/sim/units/SeaFactoryUnit.lua#L17-L68`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/SeaFactoryUnit.lua#L17-L68); поля `ComputeRollOffPoint`/`CorrectNavalRollOffPoints` — [fa `engine/Core/Blueprints/UnitBlueprint.lua#L1136`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Core/Blueprints/UnitBlueprint.lua#L1136), [`#L1232`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Core/Blueprints/UnitBlueprint.lua#L1232). **[A]**
- У морских фабрик rally «под собой» через `Unit:CalculateWorldPositionFromRelative` — «Used for naval factories to set rally point under them»: [fa `engine/Sim/Unit.lua#L93-L98`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L93-L98). Исторически rally моря игнорировались в campaign/co-op — фикс [FAF #5155](https://github.com/FAForever/fa/pull/5155) (changelog [fa `lua/ui/lobby/changelog/generated/2023-06-27-3760.lua#L36`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ui/lobby/changelog/generated/2023-06-27-3760.lua#L36)). **[A]**
- Корабли (не AIR) MoveOff получают — общий путь `FactoryUnit.OnStopBuild`. **[A+B]**

### Мобильные/экспериментальные фабрики (Fatboy, Megalith, авианосцы, CZAR)

- FAF реализует их через **скрытый модуль внешней фабрики** `ExternalFactoryUnit` (blueprint на базе `zxa0002`, категории `STRUCTURE`, `FACTORY`, `RALLYPOINT`, `EXTERNALFACTORYUNIT`): [fa `lua/system/blueprints-units.lua#L709-L753`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/system/blueprints-units.lua#L709-L753), [fa `units/ZXA0002/ZXA0002_unit.bp#L2-L15`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/units/ZXA0002/ZXA0002_unit.bp#L2-L15). Игрок управляет модулем отдельно, «в том числе задавая rally» (changelog FAF 3771: [fa `lua/ui/lobby/changelog/generated/2023-10-29-3771.lua#L70-L73`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ui/lobby/changelog/generated/2023-10-29-3771.lua#L70-L73)). **[A]**
- Строит именно модуль: его Lua `OnStartBuild`/`OnStopBuild` продублированы на родителя (для модов возможны двойные события — уже отмечено в `REPORT-EXACT-FACTORY-CYCLE.md`), а `CalculateRollOffPoint` делегирует родителю: [fa `lua/sim/units/ExternalFactoryUnit.lua#L122-L145`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/ExternalFactoryUnit.lua#L122-L145), [`#L171-L173`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/ExternalFactoryUnit.lua#L171-L173). **[A]**
- **Важно:** `ExternalFactoryUnit` наследует `Unit`, а не `FactoryUnit`, поэтому штатный `IssueToUnitMoveOffFactory` в его `OnStopBuild` **не выполняется** — у наследуемого маршрута нет move-off-колена **[A]** (сравнить [fa `FactoryUnit.lua#L143-L165`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L143-L165) и `ExternalFactoryUnit.lua#L139-L152`).
- Наследование rally-очереди модуля его юнитам **происходит**: guard в движке «мобильная фабрика ничего не передаёт» срабатывает по `IsMobile()` строителя ([faf-re `src/moho/unit/tasks/CFactoryBuildTask.cpp#L246-L251`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L246-L251)); `IsMobile()` = `Physics.MotionType` из blueprint ([faf-re `src/moho/unit/core/UserUnitCore.cpp#L1574-L1578`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UserUnitCore.cpp#L1574-L1578)), а у базы модуля `MotionType = "RULEUMT_None"` ([fa `units/ZXA0002/ZXA0002_unit.bp#L78`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/units/ZXA0002/ZXA0002_unit.bp#L78)). Итог: у скрытого модуля наследование **включено**; «мобильная фабрика не передаёт маршрут» относится к случаю, когда строит сам мобильный юнит. **[B]** Для живой игры вывод требует сверки **[D]** (сценарий D5).
- У модулей рейдит и UI-связка: `GetCommandQueue` у Megalith возвращал rally-очередь скрытой фабрики — пофикшено удалением `FACTORY` с самого мобильного юнита: [FAF PR #6578](https://github.com/FAForever/fa/pull/6578) (files: `units/XRL0403/XRL0403_unit.bp`), changelog [2025-02-14-3818.lua#L275](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ui/lobby/changelog/generated/2025-02-14-3818.lua#L275). При выборе «главной фабрики» для мода это надо учитывать: у мобильных систем маршрутом владеет модуль, не родитель. **[A]**
- Авианосцы: класс `AircraftCarrier` (море + транспорт), производство авиации — через тот же механизм внешней фабрики; в `FactoryUnit.CheckBuildRestriction` отмечено, что носители имеют категорию `FACTORY`: [fa `lua/sim/units/FactoryUnit.lua#L297-L303`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L297-L303). **[A]**

### Guard-помощники (фабрика ассистит фабрику)

- В sim-очереди ассистента — `Guard` (15) (игровые снимки **[C]**: `queue=15:urb0101` в [`evidence/raw-extract/game-28257089.probe.txt`](../evidence/raw-extract/game-28257089.probe.txt)); команда — `IssueGuard`/`IssueFactoryAssist` **[A]**.
- Постройка идёт из **очереди охраняемой фабрики** («Factory Sharing the queue of another factory»): движок берёт `BuildFactory`-запись из очереди guarded-фабрики и создаёт задачу постройки **с rally-источником = охраняемая фабрика** (`CFactoryBuildTask::Create(this, blueprint, nullptr, guardedUnit)`): [faf-re `src/moho/unit/tasks/CUnitGuardTask.cpp#L1165-L1212`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1165-L1212). Соответственно такой юнит наследует маршрут **охраняемой (корневой) фабрики** (§4, `SnapshotFactoryCommandQueue`). Постройки из **своей** очереди ассистента (`CFactoryBuildTask::Create(this, blueprint, command, nullptr)`, [там же `#L1158`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1158)) наследуют rally-очередь **самого ассистента**. Повтор (repeat) при shared-постройке читается у **охраняемой** фабрики (комментарий там же). **[B]**
- Lua-уровень это повторяет для направления схода: `CalculateRollOffPoint` идёт по цепочке `GetGuardedUnit()` до корневой фабрики и берёт её `GetRallyPoint()`: [fa `lua/sim/units/FactoryUnit.lua#L322-L338`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L322-L338) — то есть «свой» `GetRallyPoint()` у ассистента существует, но для roll-off его заменяют на rally корня. **[A+B]**
- В игре пары главная/ассистент наблюдались (204/80, 320/223 и др.), но **какому** rally следовали ассистентские юниты, пробы не фиксировали **[D]** (сценарий D4).

### Прочее, влияющее на сценарий

- **Upgrade фабрики** переносит rally-очередь на новую фабрику вместе с очередью команд (`NotifyUpgrade`): [faf-re `src/moho/unit/core/UnitLuaFunctions.cpp#L1606-L1683`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/core/UnitLuaFunctions.cpp#L1606-L1683). **[B]**
- **Repeat** фабрики переиспользует build-запись (сброс счётчика + ротация в конец очереди) — наследование маршрута идёт при каждом завершении: [faf-re `IAiCommandDispatchImpl.cpp#L1005-L1023`](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L1005-L1023). **[B]**
- Ограничение «restricted unit» в `Unit.OnStartBuild` чистит обе очереди фабрики (`IssueToUnitClearFactoryCommands` + `IssueToUnitClearCommands`): [fa `lua/sim/Unit.lua#L3092-L3105`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L3092-L3105) — подтверждает независимость структур. **[A]**

---

## 9. Итоговая сводка выводов

| # | Вывод | Уровень |
| --- | --- | --- |
| 1 | У фабрики две очереди: строительства (`Unit::CommandQueue`, в sim — `GetCommandQueue`) и rally-маршрута (`AiBuilder::mFactoryCommands`) | **A+B+C** |
| 2 | Полный маршрут в sim-Lua не читается; только `GetRallyPoint()` (первая точка, либо InitialRally) | **A+B** |
| 3 | Полный маршрут читается в UI: `UserUnit:GetCommandQueue()` фабрики (`ID`/`type`/`position`) | **A+B** |
| 4 | Наследование маршрута — engine-side сразу после Lua `OnStopBuild` того же тика, после штатного MoveOff (кроме AIR); копируются те же объекты команд (общие id) | **B (порядок подтверждён и комментарием A, и пробами C)** |
| 5 | Точечного удаления хвоста после rally из sim нет; UI `DeleteCommand` — декремент пакетной команды, не точечное удаление | **A+B** |
| 6 | Рабочая схема удержания: `SetBlockCommandQueue(true)` на подходе → `IssueClearCommands` в момент сбора (останётся только хвост) → формационная копия → разблокировать; без повторного Move к rally | **B, вживую не проверено (D)** |
| 7 | Надёжного sim-различения «унаследовано / приказ игрока» нет — это нужно прямо фиксировать в контракте мода | **A+B** |
| 8 | Кандидат различения — сравнение UI-`ID` с id rally-очереди фабрики | **B-модель, D-проверка** |
| 9 | Несколько Move/Patrol в формации: `UnitsFormationOrder` + `GetAnglesForRoute`; замыкание петли — нативная ротация очереди, явно не добавлять | **A+B** |
| 10 | `IssueFormPatrol` без формации не двигает юниты и не возвращает `SimCommand` | **A** |
| 11 | AIR — без move-off; NAVAL — своя roll-off-геометрия; внешние фабрики (мобильные/экспериментальные) строят скрытым модулем без move-off, маршрут наследуется от модуля (проверить вживую) | **A+B (модульный кейс — D-сверка)** |
| 12 | Guard-помощники: юниты из shared-очереди наследуют маршрут охраняемой фабрики, из своей — свой | **B (D-сверка)** |

---

## 10. Минимальные диагностические сценарии (план, НЕ выполнено)

Ниже — воспроизводимые одиночные тесты для закрытия пунктов **[D]**. Это **план проверки**, а не состоявшиеся проверки движка; никакой mock или стенд их не заменяет. Каждый — новая одиночная партия, один sim-мод-пробник в стиле `FactoryProbeAuto*`, без автоотправки и без сетевых игр.

**D1. Состав наследованной очереди и move-off.** Наземная фабрика, rally + две Patrol-точки; один юнит. Пробник в built-callback и на возрасте 2/10/30/80 тиков пишет `commandType`, `x/y/z`, `targetId` первых 4 команд юнита.
*Ожидаемый лог:* в callback `queue=empty`; на 2 тиках две записи `2:...` — первая с точкой вблизи roll-off-точки фабрики (move-off), вторая — координаты rally; на 10+ — `16`-записи координат Patrol-точек. Авиация: одна `2` координат rally. Навигация: у морских — своя roll-off-точка.
*Что доказывает:* точную раскладку `2,2` и порядок колен (снимки v10 давали только типы).

**D2. Типы rally-очереди фабрики.** UI-пробник: после «rally + Shift-Patrol ×2» печатает `UserUnit:GetCommandQueue()` фабрики; sim-пробник параллельно печатает `GetCommandQueue()` и `GetRallyPoint()` той же фабрики.
*Ожидаемый лог:* UI — записи `type=Move`, `type=Patrol`… с `ID` и `position`; sim — только `7:`/`15:`-записи и `GetRallyPoint` = первая точка маршрута.
*Что доказывает:* §2 (sim не видит маршрут; какие `type` у реального ввода).

**D3. Общие `ID`.** Одновременно с D1: печатать UI-`ID` записей построенного юнита и UI-`ID` rally-очереди фабрики.
*Ожидаемый лог:* набор `ID` унаследованных записей юнита ⊆ набора `ID` фабрики; после добавления игроком нового приказа юниту — его `ID` вне набора.
*Что доказывает/опровергает:* кандидата из Q5.

**D4. Guard-помощник.** Главная A с маршрутом M1; ассистент B под Guard к A со своим маршрутом M2. Заказать A постройку X (общая очередь) и B — постройку Y (своя).
*Ожидаемый лог:* построенный из общего заказа X идёт по M1; Y — по M2.
*Что доказывает:* §8 (rallyPointUnit=guardedUnit).

**D5. Удержание на rally (SetBlockCommandQueue).** Повтор D1; на подходе к rally поставить юниту `SetBlockCommandQueue(true)`.
*Ожидаемый лог:* юнит завершает Move к rally и стоит; очередь сохраняет Patrol-хвост; после `IssueClearCommands` очередь пуста; после выдачи `IssueFormPatrol`-маршрута и `SetBlockCommandQueue(false)` сквад уходит по маршруту и петляет P1↔P2.
*Что доказывает:* схему §5 и замыкание patrol §7.

**D6. Внешняя фабрика.** Fatboy (или носитель) с заданным на модуле маршрутом; проконтролировать очередь построенного юнита (ожидание: наследованный маршрут **без** move-off-колена).

---

## 11. Ограничения

1. **scfa-re — не первичный источник.** Это независимый RE-проект (восстановленные исходники движка Moho с адресами функций оригинального бинарника и заявленной побитовой replay-parity на реальных реплеях FAF; см. README/LEGAL проекта). Он не аффилирован с FAF; факты уровня **[B]** статистически согласованы со всеми **[A]** и **[C]** материалами этого документа, но не перепроверялись нами запуском движка. Для критичных узлов (удержание хвоста, ID-фингерпринт, поведение внешних фабрик) обязательны игровые сверки D1–D6.
2. **Настоящая среда FAF здесь не запускалась.** Игровые данные — только опубликованные пробы этого репозитория (`evidence/`); полные логи приватны. Диагностические сценарии §10 не выполнялись.
3. **Мульттиплеер/lockstep.** Все выводы о чтении безопасны с точки зрения симуляции (геттеры не меняют состояние; исключение — исторический баг `GetRallyPoint`, исправленный в FAF). Любые Issue-вызовы и UI-команды (`DeleteCommand`) участвуют в сетевом протоколе; сценарий документа по-прежнему предназначен для одиночной партии до отдельной проверки сети.
4. **Повторный Move к rally** как средство удержания не предлагается — требование сценария; схема §5.1 единственная из рассмотренных, которая его не требует, но она не проверена вживую.
5. Документ не исчерпывает undocumented API движка: перечень Lua-функций взят из [FA-Binary-Patches `LuaCFuncs.h`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h) и faf-re; иных способов чтения/редактирования rally-очереди из Lua не найдено, но ненахождение не доказательство отсутствия.
