# v114 — часы троттлинга order-hint и часов perf

## Что показал лог `game_28292730`

В v111 одинаковые строки order-hint должны были схлопываться до одной строки в
30 с с суффиксом `repeated=N`. Пересчёт по всем 14 собранным логам
(`docs/playtests/logs/*.log`, `game_28263638.log`, `logs/game_28264023.log`):

| строка | число |
| --- | --- |
| `order_hint_wrapper status=invoked` в `game_28292730` | 182 |
| `order_hint_submit status=attempt` / `returned` | 164 / 164 |
| `order_hint_submit status=skipped reason=no_ids` | 18 |
| `repeated=` во всех 14 логах | **0** |

То есть троттлинг был мёртв: 182 приказа дали 182 строки `invoked` и ни одного
`repeated=`. Причина — часы. Троттлинг читал `GetGameTime()` и проверял
`type(value)=='number'`; движок объявляет `GetGameTime()` как возвращающую
форматированную **строку** (`engine/User.lua`: *Returns a formatted string
displaying the time the game has been played*; в FAF её печатают как
`elapsedTime:SetText(GetGameTime())`), поэтому проверка не проходила ни разу и
`now` оставался `nil`. При `now==nil` ветка схлопывания не срабатывает никогда.

Тот же лог показал, что у `[PSG_PERF]` не было числовых часов:

```
[PSG_PERF] ui_init win=1 version=110 clock=false
[PSG_PLAYTEST_UI] api types LOG=cfunction,WARN=cfunction,clock=nil,available=false
[PSG_PERF] sim_init status=ok path=/mods/platoonsquadgenerator api ...,clock=nil,available=false
```

`perf.lua` брал только `os.clock`. При `clock==nil` `Perf.Now()` возвращает
`nil`, а `Perf.Add/Since` — no-op, поэтому в `[PSG_PERF] ui_work` были только
счётчики (`sync#N`, `onframe` без времён), а в `[PSG_PERF] sim` отсутствовала
колонка `tick=` (только `publish#/hint#/publish_skip#/window#`). Это прямо
мешает вопросу O-4 (реальный лаг): времена `render/apply/onframe` не измерялись.

## Что изменено в v114

`lua/ui.lua` (`InstallOrderHint`):

- `OrderHintSeconds(value)` принимает число (кроме NaN) либо строку
  `H:MM:SS` / `MM:SS` и переводит её в секунды;
- `OrderHintNow()` перебирает числовые часы движка по порядку:
  `GetSystemTimeSeconds` (стена, UI), `CurrentTime` (то же самое),
  `GetGameTimeSeconds` (игровое время), и только затем `GetGameTime()`
  (число в старых моках или разобранная строка);
- каждый глобал читается через `rawget(_G, name)`: окружение модуля в FAF
  пробрасывает отсутствующие имена в строгий `_G`, который бросает ошибку;
- бросающий пробник обёрнут в `pcall` (не `D.Pcall`), чтобы не порождать
  `[PSG_CHAIN] errorId=` на каждый приказ при сломанных часах.

`lua/perf.lua`:

- `os.clock`, как и раньше, пробуется первым;
- при его отсутствии/нечисловом значении берутся wall-clock секунды движка:
  `GetSystemTimeSeconds`, `CurrentTime`, `GetSystemTimeSecondsOnlyForProfileUse`
  (последний — sim-часы, которыми пользуется сам FAF `lua/SimCallbacks.lua`);
- `GetGameTimeSeconds` намеренно НЕ является резервом для perf: он меняется раз
  в тик и останавливается на паузе, поэтому `Since()` внутри одного тика дал бы
  0.00 и скрыл измеряемую стоимость;
- в `ApiTypes()` добавлено `source=<имя часов|none>`.

`lua/ui.lua` (`IconButton`): путь текстуры проверяется так же, как в `S.SetIcon`
(E-18/O-2): пустая/нестроковая локация или имя не передаются в `SetTexture`.

Поведение производства, очередей, Guard и `commandType` не менялось:
`commandType~=15` в `StartProduction` — намеренное исключение записи `Guard (15)`
у фабрики-ассистента при пустой очереди корня; любая запись в очереди самого
корня (`rawequal(rec.object,g.root)`) по-прежнему даёт `production_queue_busy`.

## Проверки

- `tests/test_v114_lua50.py`: 22 теста — троттлинг с `GetSystemTimeSeconds`,
  `CurrentTime`, `GetGameTimeSeconds`, строковым `GetGameTime()`, число-`GetGameTime`,
  без часов, с бросающими часами (без error id), со строгим `_G`; perf с
  `os.clock`, с движковыми часами, с `cfunction`-часами, без часов, с нечисловыми
  часами; guard `IconButton`; на стандартном Lua 5.0 — троттлинг и perf-часы из
  архива v114.
- `tests/test_v114_package.py`: архив v114 = база v82 + overlay, 23 файла,
  содержит новые строки и прежние исправления.
- `tests/test_v112_lua_compat.py` / `test_v112_stock_lua50_execution.py`:
  добавлены `V114CompatibilityTests` / `V114StockLua50ExecutionTests`.
- Полный набор с `LUA50`: см. отчёт о прогоне ниже.
- `releases/PlatoonSquadGenerator-114.zip`: 23 файла, SHA-256
  `7ef86814c0520c2b53ed81362d3720e4188aa8f74948939d4013847a72875715`.

**Native FAF/SCFA не запускался.** Для игрового теста: отдельная одиночная
сессия с одной версией мода; в `game.log` искать
`api types ... available=true,source=GetSystemTimeSeconds`,
`[PSG_PERF] ui_work ... render=.. apply=.. onframe=..`,
`[PSG_PERF] sim ... tick=..` и `order_hint_wrapper status=invoked repeated=N`
при повторных приказах подряд. Multiplayer, save/load и чужие моды не доказаны.
