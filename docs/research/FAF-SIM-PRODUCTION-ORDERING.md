# Безопасная постановка производственных заказов из sim в FAF

**Дата:** 2026-12-13 (UTC)

**Статус:** исследование API и проектная рекомендация; рабочий код мода не менялся. Новый игровой прогон из этого исследования не выполнялся. Mock-тесты не считаются доказательством нативного поведения FAF.

**Дополнение 2026-12-15:** уточнено, что `SimCommand` — объявленный тип возвращаемого значения, а runtime-return `IssueBuildFactory` не подтверждён; см. [карту свидетельств](REPORT-FACTORY-BUILD-PROVENANCE.md).

## Краткий вывод

1. В FAF есть sim API для заказа конкретного blueprint и количества: `IssueToUnitBuildFactory(factory, blueprintID, count)` (одна фабрика) или `IssueBuildFactory({factory}, blueprintID, count)` (список фабрик). FAF-аннотация объявляет применение через один тик и результат типа `SimCommand`; runtime-возврат не подтверждён: в сравнительной RE-привязке `IssueBuildFactory` заканчивается `return 0`, а её соответствие FAF-клиенту неизвестно. См. [карту свидетельств о provenance](REPORT-FACTORY-BUILD-PROVENANCE.md). Наличие интерфейса и объявленного типа **не доказывает ни runtime-возврат handle, ни сохранение/порядок очереди**; это нужно проверять в установленном клиенте.
2. Sim-снимок очереди даёт тип команды и, для build-команд, blueprint, но не подтверждённый ID/владелец/источник команды. `GetNumBuildOrders` даёт только агрегат по категории. Текущую постройку следует учитывать через события и объект `built`, а не складывать вслепую с очередью или считать `UnitBeingBuilt` на любом снимке истиной.
3. Для фабрики, помогающей через Guard, видимый sim-список команд может содержать только Guard, пока сама фабрика строит юниты. Наблюдавшийся игровой прогон показывает параллельные старты у главной и помощника, но Lua-исходники не раскрывают нативное распределение заказов. Нельзя утверждать, что помощник получает буквальную копию очереди или предсказывать, какой тир выберет движок.
4. В опубликованном sim API не обнаружен способ пометить модовый заказ, получить его устойчивый ID и отменить только его. `IssueClearCommands` — массовая очистка, а не отмена одного принадлежащего моду заказа. Безопасная отмена «только наших» по имеющимся данным **не подтверждена**.
5. Повторение, разрешённое пользователем, нужно вести отдельным циклом мода: `сквад 1 × R → сквад 2 × R → … → начало списка`, где `R` — настроенное число последовательных запросов этого сквада. Отключение цикла прекращает **новые** запросы, но не отменяет уже выданные. Штатный repeat не трогать. При включённом или неизвестном штатном repeat новые модовые заказы следует блокировать: очередь фабрики может повторяться бесконечно, а способ пометить один заказ как «не повторять» не найден.
6. При неоднозначном результате выдачи, ручной правке/очереди, отмене, смене Guard, потере фабрики или пропуске события безопасное поведение — `SUSPENDED/UNKNOWN`, а не повторный заказ «недобора». Не очищать очередь, не менять repeat/pause/Guard и не искать юнитов по карте.

## 1. Область исследования и версии источников

Основной статический просмотр сделан по текущему публичному исходному снимку FAF `FAForever/fa` **`a68486dd8b2606f4f03a1337360160c520dc73d2`** (HEAD `develop`, 2026-12-12). Для сопоставления с уже имеющимися игровыми наблюдениями используется `FAForever/fa` **`f643861f1a37c4f7d72d66582d7cd495c442a515`** (changelog 3841, 2026-11-13). Опубликованный `FAForever/FA-Binary-Patches` на дату проверки — **`b8f962b56d62271301041801eb7390f1fd582135`**.

Это три разных вида свидетельств:

- `engine/*.lua` в `fa` — API-аннотации/заглушки интерфейсов, а не реализация нативной функции;
- `lua/sim/*.lua` — видимая Lua-логика FAF;
- `FA-Binary-Patches` — частичные хуки/структуры и адреса функций, не полный исходный код exe.

Предыдущие игровые логи `game-28257041` и `game-28257089` — реальные single-player наблюдения FAF build 3841, но с ограничениями, описанными в самих файлах; они **не** тестировали вызов `IssueBuildFactory` из этого мода. См. [одна фабрика](../evidence/game-28257041.md) и [главная + Guard-помощник](../evidence/game-28257089.md). Эти данные полезны только как наблюдения для конкретных матчей, не как гарантия всех клиентов/модов/сетевой игры.

## 2. Поддерживаемый API выдачи заказа

### 2.1. Сигнатуры

| Sim API | Определение | Что задаёт | Важная оговорка |
| --- | --- | --- | --- |
| `IssueBuildFactory(units, blueprintID, count) -> SimCommand` (объявленный тип) | [`engine/Sim.lua`, `a68486d`, строки 772–782](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L772-L782) | Группа `Unit[]`, строковый `blueprintID`, целый `count`; аннотация говорит «Orders factories to build a unit» и «Takes 1 tick to apply». | Реальный возврат не подтверждён; pinned RE binding заканчивается `return 0`, но его соответствие FAF-клиенту не установлено. Нет документированной связи handle с очередью/task/готовым unit и нет аргумента `clear`, ID заявки, владельца или per-order repeat.
| `IssueToUnitBuildFactory(unit, blueprintID, count) -> SimCommand` (объявленный тип) | [`lua/SimHooks.lua`, `a68486d`, строки 105–119](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimHooks.lua#L105-L119) | Удобная обёртка для одной фабрики; возвращает результат `IssueBuildFactory`. | Это только pass-through декларация, не независимое подтверждение runtime-результата. В комментарии прямо помечена как **несовместимая со Steam-версией**; это FAF-specific обёртка, а не общий UI API.
| `IsCommandDone(cmd) -> boolean` | [`engine/Sim.lua`, `a68486d`, строки 719–723](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L719-L723) | Проверяет, завершена ли обработка `SimCommand`. | Не описан как подтверждение, что нужная запись принята, не отвергнута ограничением или поставлена в ожидаемое место.

**Схематичный вызов, не проверенный в игре в этом исследовании:**

```lua
local factory = mainFactory
local blueprintID = 'uel0101'
local count = 2

if factory and not IsDestroyed(factory)
    and factory:CanBuild(blueprintID) then
    local simCommand = IssueToUnitBuildFactory(factory, blueprintID, count)
    -- Ожидать IsCommandDone(simCommand) и затем сверять наблюдения.
    -- Это не является подтверждением постановки/владения заказом.
end
```

Этот фрагмент иллюстрирует объявленную сигнатуру, а не проверенный runtime-контракт возвращаемого значения. Пока эксперимент не выполнен, код, который безусловно передаёт результат в `IsCommandDone`, не считать подтверждённым: подробности — в [отчёте о provenance и минимальном тесте](REPORT-FACTORY-BUILD-PROVENANCE.md).

`CanBuild(blueprintID)` документирован как проверка возможности фабрики строить заданный blueprint: [`engine/Sim/Unit.lua`, `a68486d`, строки 101–105](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L101-L105). Это полезный preflight для **конкретной** фабрики; он не обещает, что каждый связанный Guard-помощник может произвести заказ или что именно он получит следующую работу.

### 2.2. Примеры вызова в FAF

- AI-фабрика проверяет `factory:CanBuild(candidate)` и затем вызывает `IssueBuildFactory(units, candidate, 1)`: [`lua/aibrains/platoons/platoon-simple-factory.lua`, `a68486d`, строки 100–113](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/aibrains/platoons/platoon-simple-factory.lua#L100-L113).
- Восстановление factory orders сначала отдельно делает `IssueClearCommands(factories)`, затем вызывает `IssueBuildFactory(factories, buildUnitId, 1)`: [`lua/SimUtils.lua`, `a68486d`, строки 39–60](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimUtils.lua#L39-L60). Это пример специальной destructive-процедуры восстановления, **не** образец безопасного поведения мода.
- В sim API очистка описана отдельными функциями: `IssueClearCommands` очищает команды группы немедленно; `IssueClearFactoryCommands` очищает factory commands, **не затрагивая build queue**: [`engine/Sim.lua`, `a68486d`, строки 814–828](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L814-L828). Это подтверждает, что очистка и заказ — разные API-операции. Но отсутствие параметра `clear` у `IssueBuildFactory` и наличие примеров без предварительной очистки **не заменяют нативный тест**, что вызов сохраняет каждую возможную существующую ручную очередь.

`IssueBlueprintCommand(..., clear)` — API слоя **UI**, его optional `clear` по определению относится к UI-заказу: [`engine/User.lua`, `a68486d`, строки 865–891](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User.lua#L865-L891). Не подменять им sim-вызов и не путать `UserUnit` с sim `Unit`.

### 2.3. Вывод о безопасной добавке

Публичный sim API позволяет сформировать запрос «эта фабрика, этот blueprint, такое целое количество». Он **не** является документированным интерфейсом транзакционного редактирования очереди: нет подтверждённого runtime receipt с результатом, идентификатора записи или операции «добавить ровно эту заявку и позже отменить только её». Код примеров делает добавочную выдачу обычным способом, а удаление явно выполняется отдельной функцией; однако нативный код `IssueBuildFactory` недоступен в Lua-репозитории.

До игрового теста нельзя обещать, что уже существующая ручная очередь всегда сохранится и останется в неизменном порядке. В прототипе не вызывать ни `IssueClearCommands`, ни `IssueClearFactoryCommands`; при неизвестном поведении additive-вызова остановить выдачу и сообщить пользователю, не очищая/переписывая очередь.

## 3. Что можно прочитать о заказах, постройке и repeat

### 3.1. Симуляционная очередь

Sim API объявляет `Unit:GetCommandQueue() -> UnitCommand[]`, таблицу команд: [`engine/Sim/Unit.lua`, `a68486d`, schema `UnitCommand` строки 56–64](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L56-L64) и [метод строки 164–166](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L164-L166). Публикуемый набор полей sim-очереди зависит от FAF binary patch/version. FAF Lua оборачивает нативный getter, разрешает `targetId` в объект и для живой цели заменяет координаты её текущей позицией: [`lua/sim/Unit.lua`, `a68486d`, строки 5478–5496](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L5478-L5496). Поэтому это живой снимок/объекты, не неизменяемая запись о прошлом.

В FAF таблице типов `commandType == 7` обозначает `BuildFactory`: [`lua/sim/commands/shared.lua`, `a68486d`, строки 234–258](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/commands/shared.lua#L234-L258). Для построения blueprint — поле `blueprintId` (необязательное по аннотации `UnitCommand`). Патч sim getter показывает, какие поля он сериализует: `commandType`, `x/y/z`, `targetId?`, `blueprintId?`; [в `SimGetCommandQueue.cpp`, `b8f962b`, строки 3–19](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L19). Список типов команд находится там же, строки 22–61.

**Ограничения снимка:**

- В схеме и указанном участке бинарного патча нет поля `count`, source (`manual`/`mod`), mod token или устойчивого sim order ID. Отсутствие в опубликованном участке — ограничение проверенного интерфейса, не математическое доказательство, что в движке не существует никакого другого скрытого API. Отдельный `OrderIDOutput` patch добавляет `ID` в UI-вывод; он не добавляет его в sim queue. К тому же UI `UserUnit:GetCommandQueue()` для фабрики — rally queue. Поэтому UI ID нельзя считать ключом симуляционного build-заказа/селективной отмены.
- `_c_object` объявлен как userdata. Стабильность его равенства между снимками, повторами, клиентами и временем жизни не документирована; не использовать `tostring(userdata)`, указатель или очередь-инекс как ID заказа.
- `GetNumBuildOrders(category)` возвращает целое количество factory/engineer build orders, подходящих под категорию: [`engine/Sim/Unit.lua`, `a68486d`, строки 244–248](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L244-L248). Это не состав по blueprint, не число **модовых** заказов и не источник заказа.
- Не суммировать слепо `GetNumBuildOrders`, записи очереди, `UnitBeingBuilt` и callback-объект: частичная семантика того, включает ли snapshot активную голову/как native count отображается записями, не задана аннотациями. В предыдущем single-player логе на стартах видимая очередь содержала 8 записей, а её первая запись совпадала с начинаемым blueprint; это доказывает только конкретные наблюдения, не общий способ избежать двойного счёта ([`game-28257041.md`](../evidence/game-28257041.md)).
- UI API — иной слой: `UserUnit:GetCommandQueue()` у фабрики возвращает **rally point command queue**, не sim production queue: [`engine/User/UserUnit.lua`, `a68486d`, строки 130–132](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User/UserUnit.lua#L130-L132).

### 3.2. Текущая стройка и lifecycle callbacks

`GetNumBuildOrders` сам по себе не является доказанным сигналом активной работы для всей Guard-группы: FAF AI-проверка для Guard-фабрик использует `GetNumBuildOrders(...)` **и отдельно** `IsUnitState('Building')`: [`lua/aibrains/campaign-ai.lua`, `a68486d`, строки 758–775](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/aibrains/campaign-ai.lua#L758-L775). `UnitBeingBuilt` и deprecated `GetUnitBeingBuilt()` существуют, но это не устойчивый ID заказа: [`lua/sim/Unit.lua`, `a68486d`, поле около строки 188 и getter 5927–5932](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L5927-L5932).

Вызов `Unit.OnStartBuild(self, built, order)` передаёт сам строящийся объект. Базовый метод вызывает start callbacks, затем `StructureUnit.OnStartBuild` присваивает `self.UnitBeingBuilt = unitBeingBuilt`: [`lua/sim/Unit.lua`, `a68486d`, строки 3093–3168](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L3093-L3168) и [`lua/sim/units/StructureUnit.lua`, строки 595–600](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/StructureUnit.lua#L595-L600). Следовательно, в `AddOnStartBuildCallback` нужно брать параметр `built`, а не считать поле `UnitBeingBuilt` уже обновлённым. Это также наблюдалось в [логе одной фабрики](../evidence/game-28257041.md).

`OnStopBuild` вызывает `DoOnUnitBuiltCallbacks` до завершения фабричной обработки: [`lua/sim/Unit.lua`, строки 3173–3188](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L3173-L3188). Для фабрики `FactoryUnit.OnStopBuild` затем уничтожает объект, если его fraction меньше 1; при успешной наземной постройке в **том же тике** выдаёт move-off, после чего запускает `FinishBuildThread`: [`lua/sim/units/FactoryUnit.lua`, строки 132–165](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L132-L165). Поэтому callback `OnStopBuild`/`OnUnitBuilt` сам по себе не доказывает успешный финал: проверять живость, blueprint, владельца и `GetFractionComplete() == 1`; незавершённый объект не зачислять. И даже успешный callback не является сигналом, что безопасно переписывать команды готового юнита.

Для точного учёта полезны `AddOnStartBuildCallback` и `AddOnUnitBuiltCallback`, но callbacks сообщают builder + built object, не command ID: [`lua/sim/Unit.lua`, `a68486d`, строки 4587–4620](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L4587-L4620). У `ExternalFactoryUnit` тот же start/stop пересылается `Parent`-у, так что подписка на внешний объект и родителя может продублировать одно событие: [`lua/sim/units/ExternalFactoryUnit.lua`, `a68486d`, строки 119–152](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/ExternalFactoryUnit.lua#L119-L152). Дедуплицировать по `built.EntityId` и хранить terminal/tombstone состояние; если повторное использование ID или lifecycle неизвестны — приостанавливать учёт, не угадывать.

### 3.3. Штатный repeat: что доступно из sim

В симуляции объявлены только события `OnStartRepeatQueue` и `OnStopRepeatQueue`, описанные как включение/выключение «infinite build»: [`lua/sim/Unit.lua`, `a68486d`, строки 3236–3244](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L3236-L3244). Это события-переходы, не getter текущего значения и не номер/счётчик прохода.

Текущая булева проверка `UserUnit:IsRepeatQueue()` и действие UI `ProcessInfo('SetRepeatQueue', ...)` находятся в **UI UserUnit**, а не в sim `Unit`: [`engine/User/UserUnit.lua`, строки 266–278](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User/UserUnit.lua#L266-L278). UI строительства вызывает `SetRepeatQueue` при изменении checkbox и читает `IsRepeatQueue()` для отображения: [`lua/ui/game/construction.lua`, строки 1926–1958](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/ui/game/construction.lua#L1926-L1958). Это значение — только `true/false`, не число повторов.

**Следствия:**

- Из sim-снимка нельзя надёжно прочитать изначальный repeat, если мод подключился после включения; одних будущих start/stop-событий недостаточно для восстановления пропущенной истории. UI может прочитать `UserUnit:IsRepeatQueue()`, но для sim-решения это нужно передать подтверждённым синхронизированным callback при явном старте и сверять с последующими событиями. Один локальный/устаревший UI-снимок не является sim-истиной. В состоянии `unknown` запускать новые заказы нельзя.
- Публичные источники не описывают точное правило: включит ли движок новые записи, добавленные в уже работающую repeat-очередь, в следующий бесконечный оборот и когда именно. Считать такой заказ потенциально повторяемым — безопасная оценка риска, а не доказанная деталь native implementation.
- Нет per-order флага «не повторять» или конечного лимита повторов. Поэтому штатный repeat не может реализовать конечное число модовых комплектов без воздействия на настройки игрока.
- Цикл списка составов должен быть **собственным состоянием мода**. Нельзя реализовывать его переключением `SetRepeatQueue`, паузой или редактированием чужой очереди.

## 4. Factory-assist через Guard

### 4.1. Что подтверждает публичный код

`IssueFactoryAssist(units, target)` документирован как приказ группе фабрик помогать другой фабрике; `GetGuardedUnit()` и `GetGuards()` дают наблюдаемую связь: [`engine/Sim.lua`, `a68486d`, строки 847–854](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L847-L854), [`engine/Sim/Unit.lua`, строки 215–222](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L215-L222).

В игровом логе FAF build 3841 у помощника `209` в sim-очереди оставался один Guard (`commandType=15`) к главной `53`, тогда как у главной наблюдались `BuildFactory` записи. При этом обе фабрики независимо дали start/built callbacks и строили параллельно; пример — два одинаковых blueprint, начатых разными фабриками с разницей в два тика. См. [полный разбор наблюдений](../evidence/game-28257089.md). Это **игровое наблюдение одной партии**, с другими модами и без полного исходного снимка/проверки repeat; оно не устанавливает внутренний алгоритм.

`FactoryUnit.CalculateRollOffPoint` идёт по `GetGuardedUnit()` к конечной фабрике цепочки и использует её rally point: [`lua/sim/units/FactoryUnit.lua`, `a68486d`, строки 313–336](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L313-L336). Это доказательство поведения roll-off/rally для стандартной реализации, **не** доказательство того, какой build order выбирает помощник.

### 4.2. Что нельзя утверждать

В проверенных FAF Lua-файлах нет реализации, которая копирует production queue главной в Lua-очередь Guard-фабрики или явно выбирает за неё следующий blueprint. Наблюдавшаяся очередь помощника показывает Guard, а производство шло. Публичные патчи обозначают нативные `IssueFactoryAssist`/`IssueBuildFactory`, но не раскрывают алгоритм выполнения команды внутри exe. Поэтому по источникам не установлено:

- является ли внутреннее назначение помощнику копией, ссылкой, резервированием «следующей свободной» записи или другим механизмом;
- когда очередь главной меняется относительно start/finish и какой именно помощник забирает какую запись;
- как native scheduler учитывает helper с другой категорией/тирами, текущей постройкой, собственными командами или повторяемой очередью;
- гарантирует ли `GetNumBuildOrders` помощника видимость скрытой работы, связанной с основной фабрикой.

У помощника своя наблюдаемая Guard-команда; не считать его снимок очереди копией главной и **не отправлять ему вторую копию того же состава**. Практичная, но ещё требующая игрового теста модель — выдавать модовые заказы только одной явно выбранной главной фабрике и отдельно наблюдать все связанные фабрики/их callbacks. Это уменьшает двойную постановку от самого мода, не предсказывая скрытое распределение движка.

### 4.3. Доступный тир и валидность blueprint

`FactoryUnit.CheckBuildRestriction` проверяет общие ограничения и явно запрещает фабрике строить другой factory blueprint: [`lua/sim/units/FactoryUnit.lua`, `a68486d`, строки 299–311](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L299-L311). Для Support Factory `OnCreate` обновляет ограничения; завершение/уничтожение Research/HQ фабрики обновляет ограничения support factories: [`FactoryUnit.lua`, строки 44–83 и 172–188](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L44-L83), [`FactoryManagerBrainComponent.lua`, строки 112–145](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/aibrains/components/FactoryManagerBrainComponent.lua#L112-L145). Значит, доступность может зависеть от конкретного factory blueprint/HQ, а не только от надписи «T1/T2» на главной.

`factory:CanBuild(blueprintID)` — подходящий preflight перед каждой модовой заявкой. Он не отвечает, кто из Guards возьмёт заказ. Не выводить «доступный тир помощника» из Guard-связи, `GetNumBuildOrders` или одного `blueprintId` очереди. Комбинации main/assistant tiers, доступных HQ и blueprint необходимо проверить в игре; до этого отклонять состав, который нельзя подтвердить для главной, и ставить группу на паузу при изменении доступности. Мод не создаёт и не переставляет Guard-связи.

## 5. Таблица доказанных возможностей и ограничений

| Вопрос | Доказано исходниками/конкретным игровым наблюдением | Не доказано / безопасное ограничение |
| --- | --- | --- |
| Заказ точного blueprint/count из sim | FAF-аннотация объявляет `IssueBuildFactory(Unit[], string, integer) -> SimCommand`; однофабричная обёртка передаёт результат дальше. Примеры вызова есть в AI и `SimUtils`. | Runtime-return и native результат/порядок/сохранение очереди здесь не испытаны. Подтверждённого receipt с «успех/отказ» нет. Не считать mock успешной нативной проверкой.
| Чтение очереди | `GetCommandQueue()` и тип `BuildFactory=7`; в проверенном FAF patch видны `commandType`, `blueprintId?`, цель и координаты. | Нет подтверждённого source, order ID или `count` в описанном sim record; это не идентификатор модовых заявок и не гарантированно атомарный снимок.
| Текущая стройка | `OnStartBuild` передаёт `built`; callbacks доступны. `UnitBeingBuilt` обновляется позже базового start callback. | `GetNumBuildOrders` один не равен «активная постройка». `OnStopBuild` может быть отменой; callbacks не содержат ID команды.
| Repeat | UI getter — boolean; sim callbacks сообщают включение/выключение. | Нет sim getter в проверенной API-аннотации и нет числа повторений/пер-заказного исключения. При `true` или `unknown` не выдавать новые заказы.
| Guard-помощники | Есть `GetGuards/GetGuardedUnit`; один конкретный лог показывает Guard в очереди помощника и параллельное производство на двух фабриках. | Неизвестно, как именно native engine распределяет очередь, blueprint/count и тир; не отправлять помощникам дубли модового заказа.
| Чужие и модовые заказы | Можно локально сохранять намерение до вызова API; можно наблюдать видимые snapshots/events. | В очереди не установлен marker «mod/manual». Нельзя надёжно отменить только модовые; не очищать и не реконструировать очередь по diff.
| Повторы сквадов и список | Отдельный модовый курсор/счётчик может задавать последовательность повторов состава и цикл списка. | Это политика мода, не штатный repeat. Уже выданные команды после выключения цикла безопасно не отменить.
| Пауза/Guard | Есть read-only `IsPaused` и снимки Guard-связи. | Не менять от имени мода; Guard/pause не считать синхронизированными у всех помощников.

## 6. Проектная модель под согласованный контракт

Контракт пользователя, отражённый здесь (не новая реализация):

- один внешний запрос означает **ровно один** сквад заданного состава;
- повторы одного состава идут подряд, прежде чем перейти к следующему составу;
- после последнего состава модовый курсор возвращается к первому по умолчанию; цикл можно выключить;
- штатные ручные команды, repeat, pause и Guard не переписываются молча.

### 6.1. Порядок запросов

Для списка составов `S[1..N]` и количества повторов `R[i]` использовать собственный детерминированный курсор:

```text
S1 #1, S1 #2, … S1 #R[1], S2 #1, …, S2 #R[2], …, SN #R[N]
```

Если `cycle=true`, после `SN` следующий новый запрос — `S1`; если `cycle=false`, после `SN` новые запросы не создаются. Один запрос-сквад содержит по одному конечному числу заказов на blueprint из своего состава. Если, например, сквад требует `2×A + 1×B`, это один модовый transaction с последовательными `IssueToUnitBuildFactory(root, A, 2)` и `IssueToUnitBuildFactory(root, B, 1)`; отдельные native calls не являются атомарной транзакцией.

Прежде чем выдать первый подзаказ сквада, целиком проверить blueprint IDs, положительные конечные counts, `root:CanBuild(bp)`, владение/право на root, известный repeat `false`, отсутствие ошибки очереди/Guard и наличие свободного окна постановки. Если одна часть не проходит preflight — не выдавать частичный состав.

Для сохранения порядка модовых сквадов держать не более одного незакрытого сквад-запроса на группу (включая его ожидающие API calls, активные постройки и готовые зарезервированные юниты). Сначала последовательно обработать все копии текущего состава; следующий состав не начинать, пока предыдущие копии не разрешены. Это даёт обратное давление и не набивает бесконечный хвост при цикле. Оно не гарантирует native scheduling между несколькими фабриками.

Выключение модового цикла означает «не создать следующий запрос после текущих уже выданных заявок». Оно **не** означает удаление незавершённых orders. Уже поставленные команды остаются в очереди фабрики, пока игрок сам не решит, что с ними делать.

### 6.2. Ledger и защита от повторного недобора

Единственный точный счётчик для модовой модели — собственный ledger **намерений и наблюдавшихся объектов**, а не разность двух сырых снимков. Минимальные записи:

- `groupEpoch`: root EntityId, версия конфигурации и список фабрик, включённых наблюдаемой Guard-связью;
- `squadTicket`: уникальный локальный token, индекс состава, номер повторения, целевой multiset blueprint→count, состояние (`PREPARED`, `ISSUING`, `AWAIT_APPLY`, `IN_FLIGHT`, `COMPLETE`, `CANCELLED`, `UNKNOWN`);
- `suborder`: blueprint/count и локальный token, время вызова, возвращённый `SimCommand` (если есть), состояние применения/неопределённости;
- `buildByEntityId`: один lifecycle на построенный объект — builder ID, built ID, blueprint, owner, tick start/stop, epoch на start, статус (`BUILDING`, `COMPLETE`, `CANCELLED`, `UNATTRIBUTED`);
- `reservedUnits`: `EntityId -> squadTicket`; одна запись не может быть зарезервирована дважды или двумя группами.

Для текущего билета и blueprint `b`:

```text
shortage[b] = target[b]
             - ready_unique_and_reserved[b]
             - active_unique_builds[b]
             - issued_unstarted_commitments[b]
```

`issued_unstarted_commitments` увеличивается **до** вызова `IssueToUnitBuildFactory` и не освобождается при одном только истечении таймера. На `OnStartBuild` один однозначно сопоставленный commitment переходит в `active` по `built.EntityId`; на успешном stop тот же объект ровно один раз переходит в `ready`; при отмене он ровно один раз закрывается как `CANCELLED/UNKNOWN`. После каждого перехода ставится `lastReconciledEventId`, чтобы событие/повторный callback не применился дважды.

Не прибавлять один объект одновременно из `GetCommandQueue`, `GetNumBuildOrders`, `UnitBeingBuilt` и callback. Снимки очереди и счётчик — проверки согласованности/сигналы конфликта. Если неизвестно, относится ли видимый BuildFactory к текущему/уже активному/модово́му заказу, не считать его ни однозначно новым, ни отсутствующим: перейти в `UNKNOWN`, остановить выдачу и не создавать «недобор» снова на следующем тике.

Если на фабрике одновременно есть ручной и модовый заказ одного blueprint, callbacks и blueprint-список не дают доказанного способа сопоставить построенный юнит с источником. В строгом режиме такой объект — `UNATTRIBUTED`, пока игрок не подтвердит политику «любая постройка из выбранной группы может войти в этот сквад». Без такого решения он не зачисляется в точный модовый состав. Восстановление через world scan, ArmyPool или юнитов «рядом» запрещено.

## 7. Предлагаемая bounded reconciliation

Числа ниже — **начальные параметры дизайна для будущего прототипа**, не измеренные лимиты FAF и не доказательство производительности.

### 7.1. События и снимки

1. Зарегистрировать callbacks только на явно выбранном root и ограниченном наборе фабрик, обнаруженном обходом его Guard-графа (`GetGuards`/`GetGuardedUnit`). Фильтровать только допустимые factory classes и владельца/командные права. Не сканировать армию, карту, `GetUnitsAroundPoint` или неизвестные группы.
2. В callback записывать только короткое событие в sim FIFO: `GetGameTick()`, builder EntityId, built EntityId, blueprintId, fraction, owner, groupEpoch и start/stop. Не читать целые очереди, не выдавать новые команды, не менять команды объекта прямо в callback.
3. Каждые **10 sim ticks** запускать round-robin reconciliation. Обрабатывать максимум **16 событий на тик** и делать максимум **2 factory snapshot вызова на тик**; между тик-окнами сохранять очередь работы, не терять событие. Это предлагаемый бюджет, его нужно измерить на реальном FAF.
4. Для каждой фабрики snapshot включает `IsPaused`, `IsUnitState('Building')`, `GetNumBuildOrders(categories.ALLUNITS)`, `UnitBeingBuilt`/его безопасно проверяемый EntityId, `GetGuardedUnit`, и при необходимости `GetCommandQueue()`. Каждый результат помечать собственным tick; снимки разных фабрик не считать атомарными.
5. `GetCommandQueue()` не имеет paging/limit в объявленном API, поэтому чтение может материализовать всю очередь ещё до собственного loop. Перед ним проверять доступный агрегат `GetNumBuildOrders`; при превышении **64** или неизвестном/невалидном результате — не парсить/не выдавать новый заказ и сообщить `QUEUE_TOO_LARGE_OR_UNKNOWN`. Порог 64 — защитный предел прототипа, не лимит движка; вызов `GetCommandQueue` в принципе нельзя назвать строго ограниченным по размеру без нативного paged API.
6. Guard-граф обходить итеративно, с `visited` по EntityId, устойчивым порядком (сортировка ID) и round-robin бюджетом. Начальный ресурсный потолок, например **32 отслеживаемых фабрики на группу**, — только модовый safety ceiling; превышение ведёт к явному `SUSPENDED_GROUP_LIMIT`, а не к молчаливому пропуску ассистентов. Цикл/неразрешённая связь тоже приостанавливает группу.
7. FIFO событий имеет фиксированный high-water, например **128**; при переполнении — сразу `EVENT_OVERFLOW` и запрет новых заказов. Не удалять oldest silently и не пытаться «догнать» пропущенное поиском юнитов. Ledger хранит только текущие tickets и ещё зарезервированные/активные объекты; завершённые освобождённые записи можно компактировать после сохранения tombstone для дедупликации. Если tombstone ёмкость исчерпана — остановить учёт.
8. Только если native-проба подтвердит, что runtime действительно возвращает handle и `IsCommandDone` принимает его: не более **одного незавершённого `SimCommand`** на группу; новая подкоманда — не чаще одной на sim tick и только после проверки предыдущей. До такой проверки этот gate не считать доступным. Даже `IsCommandDone == true` не превращает результат в гарантированный receipt.

### 7.2. Когда запрещать новые заказы

Новая заявка разрешена только когда одновременно истинны все условия:

- группа `ACTIVE`, ownership/root и текущая конфигурация проверены;
- Guard-граф не изменился и не имеет цикла; члены текущей группы были проверены в пределах лимита устаревания;
- repeat достоверно `false` (не `unknown`); известный native toggle на `true` немедленно останавливает **новые** заявки;
- нет API вызова/результата `UNKNOWN`, переполнения events/ledger или неразрешённого отменённого заказа;
- ни одна часть сквада не провалила `CanBuild`, валидность blueprint/count или preflight;
- queue snapshot не сообщает неожиданное изменение, которое нельзя сопоставить; ручное изменение между опросами остаётся возможным, поэтому snapshot — не абсолютное доказательство;
- пользовательский цикл включён либо текущий билет ещё внутри согласованного `R`.

Если проверка не проходит — не вызывать ни повторный build order, ни `IssueClearCommands`, ни `SetRepeatQueue`, ни pause/Guard API. Выдать понятное состояние/причину в UI и дождаться пользователя.

## 8. Псевдокод предлагаемого автомата

Это алгоритмический sketch, не Lua-патч и не результат игрового теста.

```text
onUserStart(root, squadList, repeatCounts, cycleEnabled):
    validate ownership + command rights(root)
    discover bounded Guard graph from root; reject cycle/unknown member
    attach callbacks once per member
    initialize nativeRepeat = UNKNOWN unless a fresh UI read/event history proves false
    initialize groupEpoch += 1
    create ledger; do not adopt any map/army units
    if nativeRepeat != FALSE: state = SUSPENDED_REPEAT_UNKNOWN
    else: state = READY

onStartBuild(builder, built):
    enqueue bounded event {kind=START, builderId, builtId, bp, owner,
                          fraction, tick, epochAtStart}
    if callback duplicate for same builtId: event is idempotent

onUnitBuiltOrStop(builder, built):
    enqueue bounded event {kind=STOP, builderId, builtId, bp, owner,
                          fraction, tick, epochAtStart}
    -- STOP is not assumed to mean success; inspect fraction/live/owner later

reconcileOneGroup(group):
    consume up to EVENT_BUDGET events in deterministic order
    dedupe by built EntityId + lifecycle state
    apply START: if unique and membership/source match, move one unique reservation
                 from issued-unstarted to active; otherwise set UNATTRIBUTED/UNKNOWN
    apply STOP: if fraction == 1 and same tracked object is alive/allowed,
                move active -> ready exactly once
                else close active once as CANCELLED/UNKNOWN; do not auto-reissue
    poll at most FACTORY_SNAPSHOT_BUDGET known members, round-robin
    if destroyed/ownership changed/guard graph differs/repeat != FALSE/queue conflict:
        state = SUSPENDED(reason); return
    if any SimCommand remains unresolved: return
    if current squad ticket is not fully resolved: return
    if current ticket has copies remaining:
        choose next copy of the SAME composition
    else if next composition exists:
        advance to next composition
    else if cycleEnabled:
        cursor = first composition
    else:
        state = STOPPED_AFTER_LIST; return
    prepare exactly one squad ticket and preflight every blueprint/count
    for each stable blueprint entry in this ticket:
        reserve intent before API call
        pcall IssueToUnitBuildFactory(root, blueprint, count)
        if exception/nil/unexpected result:
            mark intent UNKNOWN; suspend; never retry automatically
        else:
            keep returned SimCommand; wait for IsCommandDone
            after done, request bounded observation
            if unique expected delta and no source/manual ambiguity:
                mark only as OBSERVED, not native-ID-owned
            else:
                mark UNKNOWN; suspend; never retry automatically
```

**Ключевой инвариант:** запрос с неопределённым ответом остаётся зарезервированным/неразрешённым. Повторная сверка не создаёт ту же потребность заново. Для возврата из `UNKNOWN` требуется явное пользовательское решение о ручной проверке/сбросе ledger, а не бесконечная компенсация каждый тик.

## 9. Сбои и безопасное восстановление

| Событие | Действие ledger/мода | Не делать |
| --- | --- | --- |
| Выдача вернула неизвестный результат, exception или команда не подтверждается | Сохранить intent в `UNKNOWN`, остановить новые выдачи, показать blueprint/count/root/tick. Возврат — только после явного решения пользователя/новой управляемой сессии. | Не повторять вызов, не очищать очередь «для синхронизации».
| `IsCommandDone == true`, но нет уникального наблюдаемого delta | Считать, что native command обработан, но не считать доказанной постановку/владение. `UNKNOWN`. | Не трактовать завершение SimCommand как гарантию заказа.
| Старт/stop дублирован внешней фабрикой и родителем | Дедупликация по `built.EntityId` и одному lifecycle; если соответствие не уникально — suspend обе затронутые записи. | Не добавлять два юнита к одному событию.
| Стройка остановлена при fraction < 1, объект уничтожен/передан | Закрыть активный объект единожды как `CANCELLED/UNKNOWN`; сохранить недобор как нерешённый. Пользователь может вручную подтвердить повтор. | Не считать stop завершением; не добавлять замену автоматически, пока команда/очередь не идентифицированы.
| Фабрика уничтожена/передана/апгрейдится | Удалить её из текущего наблюдаемого графа, увеличить epoch и приостановить группу; completion, не наблюдавшиеся ранее, не восстанавливать поиском. | Не переносить её pending orders на другой завод, не переключать pause/Guard/repeat.
| Guard изменился или граф обнаруживает новый root/цикл | Немедленно suspend; постройки, начатые в старом epoch, не переносить автоматически в новый. Завершённые объекты остаются зарезервированными только при однозначном старте. | Не переставлять Guard, не очищать queue помощников, не приписывать старую стройку новому root.
| Native repeat стал `true` во время сессии | Остановить новые заявки и явно сообщить, что уже поставленные заказы могут повторяться. Ждать ручного переключения repeat и последующей проверки состояния. | Не выключать repeat от имени игрока; безопасно отменить только модовые записи невозможно.
| Pause включена игроком | Не выдавать новых заказов, сохранять pending ledger до пользовательского решения; производство может просто ждать. | Не снимать pause и не считать timeout доказательством отказа.
| Снимок очереди отличается от ожидаемого / очередь была непустой до старта | `QUEUE_CONFLICT`; оставить всё как есть и показать снимок. Если пользователь явно разрешил additive mixed queue, всё равно не приписывать одинаковые blueprint конкретному источнику без доказательства. | Не «нормализовать» её diff-ом и не очищать ручную часть.
| Цикл списка выключен | Прекратить создание следующего squad ticket после уже выданного/обрабатываемого билета. | Не отменять/удалять уже поставленные заказы.
| Достигнут бюджет событий/фабрик/очереди | Suspend с причиной и high-water. Повторное включение — после явного reset/reconciliation. | Не отбрасывать события или Guard-фабрики молча.

## 10. Как тестировать до утверждения работоспособности

Ниже — план **нативных** игровых проверок на FAF, не объявление, что они уже пройдены. Для проверки `IssueBuildFactory` нужен отдельный чистый матч/карта и модовый диагностический вызов из sim; логи текущих mock-тестов не подходят. Зафиксировать FAF build, patch версии, включённые моды, действия пользователя и снимки до/после; сначала single-player, затем 2+ клиента. Не использовать боевую партию для тестирования потенциально бесконечного repeat.

| Сценарий | Действия на настоящем FAF | Что считать успешным результатом / остановкой |
| --- | --- | --- |
| 1. API и count | Одна главная фабрика, repeat выключен **игроком**, без ассистентов; по очереди вызвать count=1 и count=2 для валидного blueprint. Снимать sim queue, `GetNumBuildOrders`, `OnStartBuild/OnStopBuild`. | Однозначно установить число построек и отображение count в очереди; вызвать `IsCommandDone`. Любая неоднозначность означает `UNKNOWN`, не автоматический retry.
| 2. Сохранность ручного queue | До вызова вручную создать очередь `A,B`; затем добавить `C×2` через sim API, не передавая никакого clear. Наблюдать порядок/состав и repeat/pause/Guard до и после. | Ручные `A,B` и их порядок должны сохраниться, новый `C×2` добавиться ожидаемым образом, настройки не поменяться. Если нет — не включать функцию поверх ручной очереди.
| 3. Snapshot vs active | Снять очередь и count до старта, в `OnStartBuild`, в течение строительства, на stop/cancel, после finish. Отдельно повторить `A,A,B`; сверить `UnitBeingBuilt` с callback `built`. | Выяснить для этой версии, представлена ли текущая работа в очереди/count и когда. До закрытия не складывать эти поля аддитивно.
| 4. Штатный repeat | В sandbox сравнить добавление одного blueprint при repeat false и repeat true; дать достаточно циклов и остановить матч вручную. Не менять repeat кодом мода. | Установить, повторяются ли поздно добавленные записи и при каком событии. Любой бесконечный/неясный результат подтверждает блок выдачи при true/unknown.
| 5. Assist, свои очереди, тиры | Main и помощники отдельно T1/T2/T3, одинаковые и разные blueprint; проверить `GetCommandQueue`, `GetNumBuildOrders`, `GetGuardedUnit/GetGuards`, каждого builder callback и фактический blueprint. Начать с одного доступного/недоступного для helper blueprint; затем сменить tier/HQ. | Зафиксировать, какой factory строит каждый заказ и что видят snapshots. Успешный один случай не доказывает универсального scheduler; helper не получает дублирующий API order.
| 6. Manual vs mod / selective cancel | Сравнить ручную и модовую выдачу одинакового blueprint; отменить очередь одним штатным UI способом. Проверить sim snapshots/возможные IDs и доступность удаления одной записи из sim. | Если нет уникального источника+ID для обеих заявок, зафиксировать «селективная отмена не поддержана». `IssueClearCommands` нельзя считать успешным критерием.
| 7. Cancel, смерть, capture, Guard change | Отменить текущую стройку, уничтожить main/helper, передать/апгрейдить фабрику, переключить Guard между start и finish и между двумя reconciliation polls. | Проверить event order, fraction, дубли, owner, потерю событий и epoch. При неоднозначности менеджер только suspend; не компенсировать автоматически.
| 8. Непрерывность/сеть | Повторить контролируемый вариант при ручной постановке новых команд в очереди, pause/resume и на 2+ клиентах; проверить replay/desync. | Только после идентичного результата на поддерживаемых версиях можно говорить о runtime support; один mock или один single-player replay не подтверждает сетевую безопасность.

**Ранее существующие реальные пробы** подтверждают только следующее: на build 3841 очередь sim читалась; в конкретной партии helper имел видимую Guard-команду и обе фабрики выдавали события start/built. Они не выполняли mod-issued `IssueBuildFactory`, не измеряли его отказ/receipt, не проверяли repeat и не доказывают поддержку разных тиров или selective cancel. См. [ограничения лога 28257089](../evidence/game-28257089.md) и [лога 28257041](../evidence/game-28257041.md).

## 11. Ссылки на исходники и определения API (закреплены commit SHA)

### FAF `FAForever/fa` — `a68486dd8b2606f4f03a1337360160c520dc73d2` (2026-12-12)

- [`IssueBuildFactory`, `IsCommandDone`, clear API, `IssueFactoryAssist`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L719-L854)
- [`IssueToUnitBuildFactory` sim wrapper](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimHooks.lua#L105-L119)
- [`UnitCommand`, `GetCommandQueue`, `GetNumBuildOrders`, Guard/paused/CanBuild`](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/Unit.lua#L56-L64)
- [AI factory caller](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/aibrains/platoons/platoon-simple-factory.lua#L100-L113) and [explicit clear then factory rebuild](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimUtils.lua#L39-L60)
- [UI `UserUnit` repeat and factory rally queue API](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User/UserUnit.lua#L130-L132) / [repeat getter](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/User/UserUnit.lua#L266-L278)
- [Sim build callbacks/repeat callbacks/queue wrapper](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/Unit.lua#L3093-L3244)
- [Factory start/stop, cancellation, roll-off, restrictions](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L113-L165)
- [External factory forwards callbacks to parent](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/ExternalFactoryUnit.lua#L119-L152)
- [HQ-dependent support factory restrictions](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/aibrains/components/FactoryManagerBrainComponent.lua#L112-L145)

### FAF binary patches — `FAForever/FA-Binary-Patches` `b8f962b56d62271301041801eb7390f1fd582135`

- [Sim queue record fields and command type mapping](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L61)
- [UI `OrderIDOutput` patch source](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/OrderIDOutput.cpp#L1-L14) — UI output only; it is not a sim order ownership tag.
- [Published native function addresses, including `IssueBuildFactory`, `IsCommandDone`, `UnitGetCommandQueue`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L523-L619) — addresses establish registered native functions, not their full behavior.

---

**Итоговое решение для проектирования:** заказывать через один root, с preflight всех частей сквада и собственным курсором состава/цикла; не дублировать команды Guards; штатный repeat `false` должен быть достоверно установлен извне/прочитан, иначе выдачу блокировать. После каждой модовой заявки хранить intent до однозначного lifecycle результата. Любая неопределённость, ручное изменение, cancel, потеря фабрики или смена Guard останавливает дальнейшие заявки; ручную очередь, repeat, pause, Guard и неподтверждённые юниты мод не переписывает и не «исправляет» поиском по миру.
