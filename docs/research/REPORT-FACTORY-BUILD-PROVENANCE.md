# Связь `IssueBuildFactory` с построенным юнитом: карта свидетельств

**Дата:** 2026-12-15 (UTC).

**Статус:** исследование API и план эксперимента. Код мода не менялся; в настоящем FAF-клиенте эксперимент не запускался.

## Краткий ответ

В проверенных публичных FAF API и callbacks **не найден подтверждённый сквозной ключ**, который связывает конкретный вызов `IssueBuildFactory` (или его команду) с конкретным построенным юнитом — тем более когда несколько Guard-фабрик начинают один и тот же blueprint параллельно.

При этом есть полезные, но более узкие связи:

- `OnStartBuild` / `OnUnitBuilt` дают объект строящегося юнита и фабрику, на которой сработало событие. Это позволяет наблюдать **кто сейчас строит какой объект**.
- FAF-аннотация объявляет, что `IssueBuildFactory` возвращает `SimCommand`, а `IsCommandDone` принимает такой handle. Но сама декларация не показывает, что handle является ID записи очереди, ID factory task или присутствует в build-callback. Сравнительная RE-реализация `IssueBuildFactory` расходится с этим контрактом и ничего не возвращает; привязка RE к установленной FAF-версии не подтверждена.
- UI `UserUnit:GetCreator()` и ID из UI-очереди — интерфейсы другого слоя. В проверенных источниках нет моста от них к sim build task/callback.
- В RE-коде Guard-путь может создать `CFactoryBuildTask` без ссылки на исходную `CUnitCommand`. Это полезная гипотеза для сценария параллельного производства, но **не доказательство поведения FAF retail**.

Итог: вывод — **«надёжная атрибуция не подтверждена»**, а не «невозможна». Сопоставление только по blueprint, count, времени, позиции или видимой очереди не считать доказательством происхождения; при неоднозначности для PSG сохранять `unknown` и не включать объект автоматически в состав.

## Объём и закреплённые версии

| Источник | SHA | Что использовано / ограничения |
| --- | --- | --- |
| [FAForever/fa](https://github.com/FAForever/fa/tree/e4c8ec9b9c229f6226dda662bb0290bfb3021e94) | `e4c8ec9b9c229f6226dda662bb0290bfb3021e94` | FAF Lua и декларации `engine/*.lua`. Декларации описывают API, но не являются исходником native exe. |
| [FAForever/FA-Binary-Patches](https://github.com/FAForever/FA-Binary-Patches/tree/b8f962b56d62271301041801eb7390f1fd582135) | `b8f962b56d62271301041801eb7390f1fd582135` | Опубликованные участки binary patches и перечень Lua bindings; не полный исходник движка. Отдельно просмотрен коммит `b05e3304fe27c807ccdb1e7eb933213f4908166c`. |
| [Draiget/scfa-re](https://github.com/Draiget/scfa-re/tree/ec0340ded7040e0282842082b10a8078fa6d5180) | `ec0340ded7040e0282842082b10a8078fa6d5180` | Сравнительная reverse-engineering реконструкция. Не shipped source и не подтверждение поведения конкретного FAF-клиента; исходный код RE в PSG не копировался. |
| [PlatoonSquadGenerator v64](https://github.com/IntenceResearching/PlatoonSquadGenerator/tree/b9c841fff0df0ca3bec2b37d24f96459fd8324b7) | `b9c841fff0df0ca3bec2b37d24f96459fd8324b7` | Просмотрен через Git без checkout как целевой снимок мода. Тесты используют mock API; в этом исследовании native-игра не запускалась. |

Issues/PR просмотрены **точечно**, по найденным темам factory queue, Guard/assist и queue annotations; это не полный аудит FAF issue tracker.

## Карта свидетельств

### 1. `IssueBuildFactory` handle: объявлен, но его сквозная семантика неизвестна

В закреплённой FAF-аннотации `SimCommand` — пустой класс без описанных полей; `IsCommandDone(cmd)` принимает его и отвечает, закончена ли команда. `IssueBuildFactory(units, blueprintID, count)` описан как команда для фабрик, применяемая через один тик, и аннотирован как возвращающий `SimCommand`. Однофабричная обёртка `IssueToUnitBuildFactory` просто возвращает результат `IssueBuildFactory`.

- [`SimCommand`, `IsCommandDone`, `IssueBuildFactory`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/Sim.lua#L4-L7) · [`IsCommandDone`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/Sim.lua#L719-L723) · [`IssueBuildFactory`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/Sim.lua#L772-L782)
- [Wrapper `IssueToUnitBuildFactory`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/SimHooks.lua#L105-L119)
- [Опубликованные адреса native-функций](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/include/LuaCFuncs.h#L580-L620) подтверждают наличие bindings, но не возвращаемое значение или семантику handle.

**Расхождение, оставшееся открытым.** В [RE-фрагменте `cfunc_IssueBuildFactoryL`](https://github.com/Draiget/scfa-re/blob/ec0340ded7040e0282842082b10a8078fa6d5180/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L3803-L3859) аргументы разбираются, `count` копий команды отправляются через dispatch, а функция заканчивается `return 0`. В этой реализации binding не возвращает Lua-результат. Не установлено, что RE-вызов и FAF-аннотация описывают одну и ту же версию/привязку; поэтому нельзя переносить `return 0` на FAF, но и считать аннотацию runtime-проверкой нельзя.

Даже если конкретный FAF-клиент действительно возвращает handle, доступная декларация не говорит, что это ID одной записи, что для `count > 1` существует handle на каждый продукт, что handle совпадает с `_c_object` записи `GetCommandQueue`, или что callback передаст его далее. `IsCommandDone == true` само по себе не называет готовый юнит и не доказывает, что каждый ожидаемый build-start состоялся.

### 2. Build callbacks дают пару «строитель — объект», но не ID исходной команды

В `Unit.OnStartBuild(self, built, order)` есть builder (`self`), объект `built` и строка `order`. Внутри базового метода FAF вызываются registered callbacks только с `built`, а затем Brain callback получает `(self, built, order)`. Реализация `DoUnitCallbacks` показывает точную форму вызова registered callback: `cb(self, param)`. Следовательно, `AddOnStartBuildCallback` получает `(builder, built)`, **без `order`, task ID или command ID**.

- [`Unit.OnStartBuild` и Brain callback](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/Unit.lua#L3089-L3167)
- [`DoUnitCallbacks(self, type, param)`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/Unit.lua#L4445-L4462) · [`AddOnStartBuildCallback`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/Unit.lua#L4587-L4599)

`OnStopBuild(self, built, order)` вызывает `DoOnUnitBuiltCallbacks(built)`, чьи registered callbacks тоже получают только `(builder, built)`; `Brain:OnUnitStopBuild` получает строку `order`, но не task/command ID. Для фабрики базовый stop/built callback исполняется **до** проверки незавершённого результата: `FactoryUnit.OnStopBuild` затем уничтожает живой объект, если его fraction меньше 1. Поэтому callback с названием `OnUnitBuilt` не равен безусловному сигналу готовности; для теста отдельно записывать жив ли объект и `GetFractionComplete() == 1`.

- [`Unit.OnStopBuild` и `DoOnUnitBuiltCallbacks`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/Unit.lua#L3170-L3188) · [аргументы registered built callback](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/Unit.lua#L4606-L4624)
- [Фабричный stop: уничтожение незавершённого результата и штатный roll-off](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/units/FactoryUnit.lua#L128-L165)

`StructureUnit.OnStartBuild` вызывает базовый метод (и, значит, build callback), а `self.UnitBeingBuilt` записывает **после** него. В callback использовать переданный `built`, а не полагаться на то, что поле фабрики уже обновлено. `ExternalFactoryUnit` пересылает start/stop родителю; если тест включает такие wrapper-юниты, подписка одновременно на wrapper и Parent может дать повтор одного события.

- [Порядок вызова и обновления `UnitBeingBuilt`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/units/StructureUnit.lua#L591-L600) · [пересылка событий внешней фабрикой](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/units/ExternalFactoryUnit.lua#L119-L152)

### 3. Creator, builder, focus и Guard — полезные связи, но не происхождение заказа

Когда создаваемый юнит получает `OnStartBeingBuilt(self, builder, layer)`, FAF Lua сохраняет `self.originalBuilder = builder`. Это ссылка на builder, переданный в lifecycle, а не ID `IssueBuildFactory` или конкретного слота очереди. Sim API также документирует текущий `GetFocusUnit()`, `GetGuardedUnit()` и `GetGuards()`; они полезны для наблюдения текущего фокуса/связи, но не дают историю того, какая заявка породила объект.

- [`originalBuilder` устанавливается из builder callback`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/Unit.lua#L2570-L2588)
- [Sim getters для focus и Guard-связей](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/Sim/Unit.lua#L196-L223)

`UserUnit:GetCreator()` объявлен в UI API и возвращает `UserUnit`; это не sim-метод в проверенном файле и не задокументирован как build-order/task ID. По той же причине UI `GetCreator` нельзя автоматически отождествлять с `originalBuilder` или использовать как сквозной ключ в sim.

- [UI `UserUnit:GetCreator` и UI factory queue](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/User/UserUnit.lua#L130-L138)

### 4. Sim-очередь, UI-очередь и command ID не образуют доказанный мост

FAF-аннотация sim `UnitCommand` перечисляет `_c_object` (как `userdata`), `blueprintId`, `commandType`, цель и координаты; семантика `_c_object` как стабильного order ID или как handle, возвращаемого `IssueBuildFactory`, в аннотации не определена. Lua-обёртка `Unit:GetCommandQueue()` читает native sim queue и лишь разрешает `targetId` в объект/координаты.

- [Sim `UnitCommand` schema](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/Sim/Unit.lua#L56-L64) · [обёртка sim `GetCommandQueue`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/sim/Unit.lua#L5478-L5496)
- [Патч, формирующий поля sim queue snapshot](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b56d62271301041801eb7390f1fd582135/section/SimGetCommandQueue.cpp#L3-L20) показывает поля, записываемые этим фрагментом; это не исчерпывающая гарантия всех полей других версий.

UI `UserUnit:GetCommandQueue()` для фабрики документирован как rally queue. UI `DeleteCommand(commandId)` получает ID из массива пользовательских команд. FA-Binary-Patches отдельно добавляет поле `ID` в UI queue output; найденный код не показывает передачу этого значения в sim build task или `OnStartBuild` callback.

- [UI factory queue / `UserUnit:GetCreator`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/User/UserUnit.lua#L130-L138) · [UI command ID](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/engine/User.lua#L256-L260)
- [FA-Binary-Patches commit: добавление `ID` в UI `GetCommandQueue`](https://github.com/FAForever/FA-Binary-Patches/commit/b05e3304fe27c807ccdb1e7eb933213f4908166c) · [вставка поля `ID`](https://github.com/FAForever/FA-Binary-Patches/blob/b05e3304fe27c807ccdb1e7eb933213f4908166c/section/OrderIDOutput.cpp#L1-L15)
- [UI `UserCommand` record](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/ui/game/commandmode.lua#L70-L82) содержит тип, blueprint, цель, clear и список user-units, но не ID; [обработчик `OnCommandIssued`](https://github.com/FAForever/fa/blob/e4c8ec9b9c229f6226dda662bb0290bfb3021e94/lua/ui/game/commandmode.lua#L690-L703) остаётся UI-событием, не sim build callback.

### 5. Что добавляет проверка Guard-пути в RE — и чего она не доказывает

В pinned RE обычный owner-queue путь выбирает `CUnitCommand` и передаёт его в `CFactoryBuildTask::Create`. Отдельная ветка, читающая очередь guarded factory, потребляет её слот и вызывает `CFactoryBuildTask::Create(this, blueprint, nullptr, guardedUnit)`. В структуре factory task действительно есть weak link на `CUnitCommand`, который в этой ветке передаётся как null.

- [Guard: owner queue и guarded-unit queue paths](https://github.com/Draiget/scfa-re/blob/ec0340ded7040e0282842082b10a8078fa6d5180/src/moho/unit/tasks/CUnitGuardTask.cpp#L1130-L1212)
- [`CFactoryBuildTask::Create` и поле weak command reference](https://github.com/Draiget/scfa-re/blob/ec0340ded7040e0282842082b10a8078fa6d5180/src/moho/unit/tasks/CFactoryBuildTask.h#L118-L152)
- [RE sim `GetCommandQueue` читает обычный `CommandQueue`](https://github.com/Draiget/scfa-re/blob/ec0340ded7040e0282842082b10a8078fa6d5180/src/moho/unit/core/UnitLuaGetters.cpp#L1455-L1495) · [отдельный `AiBuilder` factory queue](https://github.com/Draiget/scfa-re/blob/ec0340ded7040e0282842082b10a8078fa6d5180/src/moho/ai/CAiBuilderImpl.cpp#L407-L483)

Это делает опасным предположение, что у каждого параллельного Guard-built юнита обязательно есть тот же command pointer, что у исходного заказа главной фабрики. Но вывод относится только к этой RE-реконструкции. Без совпадения версии и прямого игрового теста его нельзя объявлять фактом FAF runtime.

## Issues, PR и внутренние документы

| Источник | Результат чтения и граница вывода |
| --- | --- |
| [FAF #6716](https://github.com/FAForever/fa/issues/6716), особенно [комментарий maintainer](https://github.com/FAForever/fa/issues/6716#issuecomment-2792518508) | Обсуждает отдельные factory-rally API; `unit:GetCommandQueue` даёт build orders, но не rally queue. Подтверждает различие UI/rally и sim queue, но не происхождение готового юнита. |
| [FAF #3608](https://github.com/FAForever/fa/issues/3608#issuecomment-993491812) | Комментарий говорит, что движок применяет изменение от Guard/assist до Lua-уведомления, поэтому этот UI-путь нельзя перехватить заранее. Это ограниченный вывод про assist, не универсальный command ID. |
| [FAF #6874](https://github.com/FAForever/fa/issues/6874) | Описывает сброс upgrade progress при отмене assist у фабрики; полезно учитывать смену Guard/assist как lifecycle disruption, но ID не добавляет. |
| [FAF #1736](https://github.com/FAForever/fa/issues/1736) | Старый отчёт о странных factory-assist queue entries; закрыт из-за отсутствия воспроизведения. Не доказательство текущей семантики. |
| [FAF PR #6212](https://github.com/FAForever/fa/pull/6212) | Аннотирует `UnitCommand`, включая `_c_object`, и UI `DeleteCommand`; дополнительных build task/callback ID не вводит. |
| [FAF PR #6692](https://github.com/FAForever/fa/pull/6692) и [#6912](https://github.com/FAForever/fa/pull/6912) | Фиксы factory queue/lifecycle после upgrade/cancel; не связывают команду с продуктом. Имеют значение для тестов остановки/отмены. |
| [FAF PR #7007](https://github.com/FAForever/fa/pull/7007) | Закрытая без merge идея настройки передачи assist; не является новым API provenance. |
| [FA-Binary-Patches #51](https://github.com/FAForever/FA-Binary-Patches/issues/51) | Обсуждает информацию о подсвеченной UI-команде. Не задаёт мост к sim build task. |

Имеющиеся внутренние отчёты [FAF-SIM-PRODUCTION-ORDERING](FAF-SIM-PRODUCTION-ORDERING.md), [MANUAL-ORDERS](REPORT-MANUAL-ORDERS.md) и [EXACT-FACTORY-CYCLE](REPORT-EXACT-FACTORY-CYCLE.md) уже предупреждают о неизвестном происхождении, Guard scheduler и неоднозначных повторяемых проходах. Этот документ уточняет отдельную неопределённость: **runtime-контракт возвращаемого `IssueBuildFactory` handle** и отсутствие подтверждённого перехода от него к callback-юниту.

## Применение к PSG v64

В проверенном [v64 `runtime.lua`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/b9c841fff0df0ca3bec2b37d24f96459fd8324b7/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L387-L435) `OnStartBuild` сопоставляется с `p.issued[blueprint]`, после чего учитывается callback-объект; отдельно вызов хранит `p.waiting = handle` и ждёт `IsCommandDone` ([выдача и ожидание](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/b9c841fff0df0ca3bec2b37d24f96459fd8324b7/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L1288-L1306), [проверка handle](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/b9c841fff0df0ca3bec2b37d24f96459fd8324b7/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L1215-L1238)). В callback не передаётся этот handle; reconcile по одинаковому blueprint и числу заявок — это счётный ledger, а не native identity. При одновременных одинаковых blueprint от root, Guard, ручной очереди или другого механизма такой счётчик сам по себе не доказывает, какая заявка породила объект.

Mock suite моделирует `IssueBuildFactory` как Lua-функцию, возвращающую таблицу `{done=...}`; её заголовок прямо говорит, что это **не native FAF proof**. Тест Guard-помощника вручную создаёт fake build events и проверяет отсутствие дублирования заказов, но не проверяет связь native handle с реальным unit callback.

- [Mock handle](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/b9c841fff0df0ca3bec2b37d24f96459fd8324b7/tests/test_manager_production.py#L1-L22)
- [Mock Guard-тест](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/b9c841fff0df0ca3bec2b37d24f96459fd8324b7/tests/test_manager_production.py#L173-L178)

Это не обесценивает тесты: они проверяют state machine и fail-closed ledger при заданных mock-предпосылках. Они не могут подтвердить возвращаемое значение C binding или нативную атрибуцию factory tasks.

## Минимальный нативный эксперимент

**Цель:** найти повторяемое отношение между конкретным вызовом/handle, конкретным factory task и конкретным `built` объектом при одновременном выпуске одинакового blueprint root-фабрикой и Guard-помощником. Не проверять только «заказ в итоге закончился».

### Подготовка и фиксация

1. Использовать отдельный одноразовый single-player матч и диагностический мод/ветку, не боевую сборку PSG. Записать точный FAF build, версию binary patches, карты и список модов.
2. Выбрать один валидный медленно строящийся mobile blueprint, который обе фабрики заведомо могут строить. Repeat выключен; обе фабрики unpaused; у root и helper нет посторонней production/rally-команды. Helper подключить обычным Guard через UI и записать `GetGuardedUnit()` / `GetGuards()`.
3. Подписать `AddOnStartBuildCallback` и `AddOnUnitBuiltCallback` отдельно на root и helper. Callback фиксирует свой builder (`self`) и переданный `built`; не ожидать от него `order` или command ID. Если внешний factory wrapper дублирует событие, дедуплицировать по entity ID, не теряя исходный builder.
4. Не очищать очереди, не переключать repeat/pause/Guard из пробника и не переотправлять заказ автоматически. Все вызовы — только в одноразовой тестовой партии.

### Прогон A: контроль одного заказа без помощника

1. С root без Guard вызвать ровно `h0 = IssueBuildFactory({root}, bp, 1)`.
2. В момент вызова и каждый тик до stop/build callback записывать: `type(h0)`, `h0 == nil`; успешность/результат `pcall(IsCommandDone, h0)`; root EntityId; queue snapshot с `commandType`, `blueprintId`, `_c_object`; `GetFocusUnit()`; start/stop callback с `built` EntityId, blueprint, `GetFractionComplete()`, `Dead` и `originalBuilder`.
3. В безопасном диагностическом сравнении попробовать `rawequal`/`==` между `h0` и `_c_object` записей очереди через `pcall`. Записывать только булев результат, не сериализовать адреса userdata.

Этот шаг отдельно выясняет: возвращается ли вообще handle на фактическом клиенте; принимает ли его `IsCommandDone`; и наблюдается ли прямое равенство с queue userdata. Он не считается доказательством связи handle с output unit без следующего шага.

### Прогон B: две одинаковые заявки при Guard-параллелизме

1. В новой чистой партии или после полного сброса fixture подключить helper к root. Вызвать `h1 = IssueBuildFactory({root}, bp, 1)` и дождаться start root. Пока первый юнит ещё строится, вызвать `h2 = IssueBuildFactory({root}, bp, 1)`. Это создаёт две отдельные API-заявки одного blueprint, но **не предполагает**, что движок сохранит их как две разные записи очереди; не полагается и на трактовку `count > 1` как per-unit handle.
2. Дождаться, чтобы callbacks подтвердили фактическое перекрытие строек: root и helper одновременно строят два разных `built` EntityId. Если этого не произошло, прогон не проверяет параллельный Guard-path — результат считать **неопределённым**, а не отрицательным.
3. На обоих производителях писать те же поля и очереди; для каждого непустого `h_i` каждый тик выполнять `pcall(IsCommandDone, h_i)`. Зафиксировать, есть ли прямая устойчивая связь `h1`/`h2` ↔ queue `_c_object` и какое публичное событие/поле затем передаёт этот же ключ к каждому callback `built`.
4. Считать output завершённым только когда callback-объект жив и `GetFractionComplete() == 1`; `OnUnitBuilt` alone недостаточно для отменённого partial build.

**Положительный результат** допускается только если обнаружится повторяемый идентификатор или документируемый инвариант, который при двух одинаковых одновременных задачах однозначно связывает каждую заявку/handle с конкретным `built` объектом, включая helper. Совпадения blueprint, последовательности callbacks, позиции или близкого времени недостаточно. Если handle отсутствует, его сравнение не связывается с callback/unit, либо остаются две возможные перестановки `h1/h2 → built`, вывод остаётся `unknown`; это не доказывает невозможность undocumented API, но блокирует использование текущей гипотезы в PSG.

### Проверки после успешной базовой гипотезы

Только если найден явный candidate key: повторить с двумя helper-фабриками; разными factory tiers/blueprints; count>1; ручным таким же build order; cancel до и после старта; reorder/clear игроком; repeat включением/выключением; pause/resume; сменой Guard. Убедиться, что отменённый unit не засчитывается и что порядок событий не меняет сопоставление. Для сетевого использования повторить на двух клиентах и проверить одинаковое sim-решение. Эти случаи не заменяются mock-тестами.

## Решение до проведения теста

1. Считать доступным наблюдением только **фактического builder и конкретный built unit**, если оба пришли из callbacks; это может помочь диагностике и учёту объекта.
2. Не трактовать `SimCommand`, `IsCommandDone`, UI `ID`, `GetCreator`, `_c_object`, `GetFocusUnit` или blueprint count как эквивалентный ключ без конкретно подтверждённого моста.
3. При параллельных одинаковых заказах, внешнем/manual заказе, пропущенном событии, отмене или неоднозначном совпадении — `unknown`; не включать юнит в squad и не выдавать замену только на основании догадки.
4. До native-прогона не объявлять проблему решённой и не утверждать её невозможность. Статический вывод и план теста закреплены; сам эксперимент **не проводился**.
