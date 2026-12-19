# v114 — часы троттлинга order-hint

**Статус: experimental ZIP для теста в игре, не release candidate. Native FAF/game для v114 не запускался.**
Архив: `releases/PlatoonSquadGenerator-114.zip`; UID: `platoon_squad_generator_114`; 23 файла.
В папке модов должен остаться **только один** PSG — папку v109 перед установкой удалить.

## Что показал присланный лог

В `game_28292578.log` v109 действительно загрузилась (`[PSG_PLAYTEST_UI] ready version=109`) и
сохранение состава сработало (`send action=plans_save group=1 draft=1` → `response=plans_saved`).
Дальше мод ничего не делал, и в логе видна причина:

```
warning: [PSG_PLAYTEST] group=1 event=influence_queue_rejected factory=11 reason=count_api_missing detail=cfunction
info: [PSG_PLAYTEST_UI] response=production_queue_unknown
info: [PSG_PLAYTEST] group=1 production status=off
info: [PSG_PLAYTEST] group=1 count=0/20 ready=0 tracked=0 reason=no_route
```

`detail=cfunction` — это и есть корень. В FAF/LuaPlus **движковые функции имеют тип
`cfunction`, а не `function`**. Мод проверял API через `type(x)=='function'` и поэтому
считал родные функции движка отсутствующими. Отсюда весь набор симптомов:

| Симптом в логе | Что на самом деле |
| --- | --- |
| `reason=count_api_missing detail=cfunction` → `production_queue_unknown` | `GetNumBuildOrders`/`GetCommandQueue` объявлены отсутствующими, жёлтый и красный режимы «Влияния» не могли запустить производство вообще |
| нет ни одной строки `[PSG_PERF] ui_frame` / `sim` / `ui_init` | `perf.lua` искал `type(LOG)=='function'`, не находил логгер и молча выбрасывал все отчёты (поэтому v107/v108 «ничего не измерили») |
| пустые иконки юнитов, не подсвечиваются кнопки | `S.SetIcon` и `ApplyLit` требовали `type(SetTexture)=='function'` |
| нет диагностики `[PSG_CHAIN]` | `chain_diagnostics.lua` по той же причине не находил логгер и `GetGameTick` |

## v114: троттлинг order-hint снова работает, perf получил часы

В v111 повторы одинаковых строк order-hint должны были схлопываться до одной
строки в 30 с с суффиксом `repeated=N`. В игровом логе `game_28292730` этого не
произошло: во всех 14 собранных логах **ноль** вхождений `repeated=`, а
`order_hint_wrapper status=invoked` встречается 182 раза. Причина: троттлинг
читал `GetGameTime()`, а движок объявляет эту функцию как возвращающую
форматированную **строку** (`engine/User.lua`: `Returns a formatted string
displaying the time the game has been played`), поэтому проверка
`type(value)=='number'` никогда не проходила и `now` оставался `nil`.

Следствие было двойным:

1. троттлинг был мёртв — каждая команда игрока писала три строки;
2. у `[PSG_PERF]` не было числовых часов: в логе
   `sim_init ... clock=nil,available=false`, `ui_init ... clock=false`,
   `api types ... clock=nil,available=false`. Из-за `clock==nil` все
   `Perf.Add/Since` — no-op, поэтому в `[PSG_PERF] ui_work` были только
   счётчики (`sync#N`), без времён `render/apply/onframe`, а `sim` без `tick=`.

В v114:

- `lua/ui.lua`, `InstallOrderHint`: время берётся из числовых часов движка —
  `GetSystemTimeSeconds` (стена, UI), `CurrentTime` (то же), `GetGameTimeSeconds`
  (игровое время), и только потом `GetGameTime()` (число в старых моках либо
  строка `H:MM:SS` / `MM:SS`, разобранная в секунды). Каждый глобал читается
  через `rawget(_G, ...)`: окружение модуля в FAF пробрасывает отсутствующие
  имена в строгий `_G`, который бросает ошибку вместо `nil`. Бросающий пробник
  обёрнут в `pcall` и не порождает `[PSG_CHAIN]` error id.
- `lua/perf.lua`: если `os.clock` нет или он не число, часы берутся из
  движковых wall-clock секунд — `GetSystemTimeSeconds`, `CurrentTime`,
  `GetSystemTimeSecondsOnlyForProfileUse` (последний — sim-часы, которыми
  пользуется сам FAF `lua/SimCallbacks.lua`). `GetGameTimeSeconds` намеренно
  НЕ используется как резерв: он меняется только раз в тик и останавливается
  на паузе, поэтому `Since()` внутри тика всегда был бы 0.00 и скрывал
  стоимость. В `[PSG_PLAYTEST_UI] api types` добавлен `source=<имя часов>`.
- `IconButton` проверяет путь текстуры так же, как `S.SetIcon` (E-18/O-2):
  пустой/нестроковый путь не передаётся в `SetTexture`.

Ожидаемые строки нового лога: `api types ... available=true,source=GetSystemTimeSeconds`,
`[PSG_PERF] ui_work ... render=.. apply=.. onframe=..`, `[PSG_PERF] sim ... tick_total=..`,
и `order_hint_wrapper status=invoked repeated=N` при повторных приказах.

## v113: восстановление order-hint

При повторной установке обработчика после ошибки журнал допускает исходную нативную функцию `cfunction`, как и при первой установке. Путь проверен на модели, но не в игре.

## v112: совместимость EntityId

В sim и UI проверка строковых EntityId использует `string.find` вместо отсутствующего в стандартном Lua 5.0 `string.match`. Поведение для чисел и десятичных строк не изменилось. Игровой тест обязателен: стандартный Lua и моки не воспроизводят FAF/LuaPlus полностью.

## Что изменено ранее

- Во всех модулях (`perf`, `chain_diagnostics`, `runtime`, `service`, `ui`) появился
  `callable(value)` = `type=='function' or type=='cfunction'`; все проверки родных API
  переведены на него. Поведение чисто Lua-функций не изменилось.
- `[PSG_PERF] sim_init` и `[PSG_PLAYTEST_UI] ready` теперь печатают фактические типы:
  `[PSG_PERF] sim_init status=ok path=... api LOG=cfunction,WARN=cfunction,clock=cfunction,available=true`.
  Следующий лог сразу покажет, попали ли мы в `cfunction`-ветку.
- Сохранение состава: ответ `plans_saved` теперь снимает признак «есть несохранённые
  изменения» по коррелированному `requestId`, а не по совпадению `S.snapshot.id`.
  В v108 именно это оставляло редактор «грязным» навсегда.
- Наблюдение маршрута больше не молчит:
  - UI пишет, **почему** образец не отправлен: `[PSG_PLAYTEST_UI] observe_skip reason=dirty|saving|opening|armed|no_group|no_entity|no_revision|state_off|no_plans|no_route_diagnostics` (не чаще раза в 10 с);
  - UI пишет, **что** отправлено: `[PSG_PLAYTEST_UI] observe group=1 status=ok route=3 revision=5`;
  - sim пишет приём: `[PSG_PLAYTEST] group=1 event=observe_received status=ok route=3 accepted=true expected=5 actual=5`.
- Диагностика `no_route_source` больше не врёт: вместо вечного `factory_queue=readable_empty`
  печатается `factory_route=route=N` / `unreadable`, плюс `sourceRevision` наблюдения.
- Если маршрута нет, кнопка шага пишет «Маршрут пуст: фабрике нужен Patrol (или Move).
  Это маршрут отряда», а не просто «Маршрут пуст».

## Что смотреть в новом логе

```
[PSG_PERF] sim_init status=ok path=/mods/platoonsquadgenerator api LOG=cfunction,...,available=true,source=GetSystemTimeSecondsOnlyForProfileUse
[PSG_PLAYTEST_UI] ready version=114
[PSG_PLAYTEST_UI] api types LOG=cfunction,WARN=cfunction,clock=cfunction,available=true,source=GetSystemTimeSeconds routeDiagnostics=table
[PSG_PLAYTEST_UI] order_hint_wrapper status=invoked repeated=4   <- при повторных приказах в пределах 30 с
[PSG_PLAYTEST_UI] observe group=1 status=ok route=3 revision=5
[PSG_PLAYTEST] group=1 event=observe_received status=ok route=3 accepted=true expected=5 actual=5
[PSG_PLAYTEST] request action=production_enable army=1
[PSG_PLAYTEST] group=1 production status=ready        <- раньше здесь было status=off
[PSG_PERF] ui_work win=5 sync#9 render=0.41/2.10 apply=0.12/0.40 onframe=0.08/0.30
[PSG_PERF] ui_frame frames=900 fps=29.9 avg_ms=33.4 ... tick=34560 session=302.4
```

- если снова увидишь `production_queue_unknown` — пришли строку рядом: теперь в ней будет
  `reason=` с настоящей причиной, а не «API отсутствует»;
- `observe_skip reason=...` скажет, почему наблюдение не уходит (например `no_plans`);
- `observe group=... status=empty` означает, что у фабрики нет Patrol/Move — маршрут
  нужно поставить, иначе отряды будут ждать в точке сбора.

## Ограничения

- Проверено mock/Lupa-тестами и сборкой архива; native LuaPlus, игра, save/load и
  multiplayer не запускались.
- Причина лага по-прежнему не измерена (в v107/v108 замер не работал именно из-за
  `cfunction`); теперь `[PSG_PERF]` строки обязаны появиться.

## v111 — что изменилось после game_28292730

Лог v110 подтвердил, что `cfunction`-фикс сработал: `order_hint_install status=installed`,
`native_route_accepted commands=10`, `[PSG_PERF] ui_frame` есть. Дальше он показал один
блокер:

```
[PSG_PLAYTEST] group=1 fault=action_failed: path=...InfluenceQueueSnapshot
  cause=runtime.lua(341): attempt to perform arithmetic on field `huge' (a nil value)
[PSG_PLAYTEST] group=1 count=0/25 ... reason=fault
[PSG_PLAYTEST] group=1 production status=off
```

Игра использует Lua **5.0**, где `math.huge` не существует (поле появилось в 5.1).
Проверка `commandType==math.huge` падала на любой фабрике, у которой в очереди был
хотя бы один приказ, — производство не стартовало вообще.

В v111:

1. границы числовых значений задаются литералом (`4096`), а не `math.huge`;
2. `catalogue_units=N` печатает и сами юниты: `catalogue=uel0101,...`;
3. строка дефицита говорит, что это дефицит, и может ли фабрика это строить:
   `missing_blueprint=uel0201 count=15 meaning=deficit_vs_arrived canBuild=false`;
4. повторяющиеся диагностические строки order-hint схлопываются до одной в 30 с
   (в v110 их было 740 из 962 всех строк лога).

Что смотреть в новом логе: `production status=active`, `blueprint=... missing=0`,
`[PSG_ASSEMBLY] event=dispatch`, и отсутствие `fault=`.
