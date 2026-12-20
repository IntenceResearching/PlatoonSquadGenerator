# v115 — repeat observation, protective-latch recheck, dispatch rotation

**Статус: experimental ZIP для теста в игре, не release candidate. Native FAF/game для v115 не запускался.**
Архив: `releases/PlatoonSquadGenerator-115.zip`; UID: `platoon_squad_generator_115`; 23 файла.
В папке модов должен остаться **только один** PSG — папку v114 перед установкой удалить.

## Что показал присланный лог `game_28294802` (v114)

v114 действительно загрузилась и исправила свои часы: в логе есть
`[PSG_PLAYTEST_UI] ready version=114`,
`api types ... available=true,source=GetSystemTimeSeconds`, `repeated=83` у
троттлера подсказок и колонка `ui_work`/`tick_total` у `[PSG_PERF]`. Но к концу
матча **все три группы стояли**, и по логу видно почему:

| Симптом | Число строк | Причина |
| --- | --- | --- |
| `status=repeat_unknown blocked=repeat_unknown` | с тика 3250 до конца | UI читал `IsRepeatQueue()` только как параметр `production_enable`; sim его выбрасывал, а хук повтора срабатывает только на *переход* — его в этой игре не было |
| `blocked=rally_changed` у группы 2 | с тика 898 до конца | «защитный» latch не пересматривался никогда |
| `blocked=guard_changed` у группы 3 | с тика 3445 до конца | тот же latch; при этом `status` печатал `repeat_unknown` — `hold()` перезаписывал видимый статус |
| `dispatch_forgot reason=foreign` | 4 раза (1969/2167/2860/3040) | после отправки полный отряд держал только наш Patrol, но патрульная точка повернулась в конец очереди (E-26) → очередь уже не «хвост» маршрута |
| `missing status` | `prod_influence_recovering`, `prod_issued_no_handle`, `prod_pause_unknown` | ключей не было ни в ru, ни в en |

## Что изменено в v115

`lua/ui.lua` (секундная выборка `native_route_observe`):

- дополнительно читается штатный чекбокс повтора фабрики-корня
  (`factory:IsRepeatQueue()`, только UI-метод) и отправляется как
  `sample.repeatQueue`; в лог добавлено `repeat=<true|false|nil>` в строку
  `observe group=...`;
- это **наблюдение**, а не подтверждение запроса: аргумент `production_enable`
  по-прежнему не считается доказательством (`test_v107_influence`).

`lua/runtime.lua`:

- `ObserveRepeat(g,data)` + `RecordNativeRepeat(g,value)` — запись наблюдения в
  `root.PSGRepeatObserved` (отдельное поле, **никогда** не перезаписывает
  `PSGNativeRepeat` от хука). `InfluenceRepeatState` теперь читает
  `PSGNativeRepeat` (хук) → `PSGRepeatObserved` (наблюдение UI,
  `source=ui_observed`) → `IsRepeatQueue` (если sim-метод есть) → `nil`.
  `nil` по-прежнему означает `repeat_unknown` и запрещает заказ.
  Принимаются только совпадающий id корня, свежий тик (≤ `UI_ROUTE_STALE_TICKS`)
  и строго boolean.
- `MarkProtectiveLatch(g,cause)` / `RecheckProtectiveLatch(g)` — латчи
  `rally_changed`/`plan_changed`/`guard_changed` теперь поднимаются через
  запись условия (`{cause, tick}`) и **перепроверяются** каждый тик
  `ProductionTick`. Очистка только после положительного повторного чтения на
  **двух** тиках с интервалом ≥10 и только при «тихом» журнале заявок
  (`InfluenceLedgerQuiet`):
  - `rally_changed`: нативная точка сбора корня читается и равна принятой и
    нашей записи (`g.nativeRally`/`g.rally`); окно ожидания ≥100 тиков;
  - `guard_changed`: нет `guardConflict`, discovery не `conflict`/`scanning`,
    каждая связанная фабрика проходит `GuardValid` и не имеет pending/upgrade;
  - `plan_changed`: нет `pendingPlans`.
  Латч, поставленный напрямую (`blocked=...` без `MarkProtectiveLatch`, как в
  тестах и старых сохранениях), по-прежнему **не** очищается по времени.
  Более сильный латч (`unknown_result`, `unattributed_build`, …) защитным
  `MarkProtectiveLatch` не перезаписывается.
- `InfluenceProductionRecovery.hold(cause)`: `p.status=p.blocked or cause` —
  видимый статус больше не противоречит латчу, который реально держит группу
  (`status=guard_changed`, а не `repeat_unknown`).
- `queueProgress` / `CheckDispatchRecord`: очередь, являющаяся **циклическим
  сдвигом** выданных шагов маршрута, возвращает `patrol_rotated` (E-26). Такой
  юнит не считается чужим приказом и **не** перевыдаётся (он уже за окном
  коррекции); запись не закрывается из-за него. Итог — `dispatch_rotated`
  (один раз на запись) вместо `dispatch_forgot reason=foreign`.
- Настоящий `foreign` теперь пишет диагностику: `unit=<id> first=<type/x/z/n>
  live=<N> steps=<N>` — по следующему логу можно будет судить о причине.
- `lua/localization.lua`: добавлены `prod_influence_recovering`,
  `prod_issued_no_handle`, `prod_pause_unknown`, `prod_unresolved` (ru и en).

## Что смотреть в новом логе

```
[PSG_PLAYTEST_UI] observe group=1 status=ok route=3 repeat=false revision=5
[PSG_PLAYTEST] group=1 production status=waiting_squad blocked=nil issued={} waiting=false ...
[PSG_PLAYTEST] group=1 production status=waiting_queue blocked=guard_changed ...   <- статус совпадает с латчем
[PSG_ASSEMBLY] ... event=dispatch_rotated units=12 steps=4
[PSG_ASSEMBLY] ... event=dispatch_forgot reason=foreign unit=103 first=type=2,x=999,z=999,n=1 live=20 steps=4
[PSG_PLAYTEST] group=1 production status=repeat_unknown blocked=repeat_unknown ...  <- только если repeat реально не прочитан
```

- если в логе снова `status=repeat_unknown` при работающем UI — ищи рядом
  `observe group=...`: если `repeat=nil`, значит фабрика не отдала
  `IsRepeatQueue` (или она не нашлась в `ResolveEntity`); если `repeat=false`,
  а статус не изменился — это ошибка, присылай лог;
- `dispatch_forgot reason=foreign unit=... first=...` покажет, что именно было
  в очереди (ручной приказ игрока, `type=4` stage, `type=15` guard и т.д.);
- `production_latch_cleared cause=...` — момент снятия защитного латча.

## Что изменено ранее

- v114: числовые часы для троттлинга order-hint и `[PSG_PERF]`; см.
  `docs/evidence/version-114-clock.md`.
- v112/v113: `string.match` → `string.find`, восстановление order-hint.

## Проверки (mock/Lupa, не игровое доказательство)

- `tests/test_v115_lua50.py`: 16 тестов — repeat-наблюдение (снятие
  `repeat_unknown`, отказ при `true`, приоритет хука, проверка id/тика/типа),
  защитные латчи (снятие после положительного чтения, «не по времени» для
  напрямую поставленных, ожидание при занятом журнале, `guard_changed`,
  `plan_changed`, сильный латч не перезаписывается, `hold` показывает латч),
  `patrol_rotated` (не foreign, не перевыдаётся, `dispatch_rotated`), диагностика
  `foreign`, полнота ключей локализации для всех `p.status`/`p.blocked`.
- `tests/test_v115_package.py`: архив v115 = база v82 + overlay, 23 файла.
- `tests/test_v112_lua_compat.py` / `test_v112_stock_lua50_execution.py`:
  `V115CompatibilityTests` / `V115StockLua50ExecutionTests`.
- Полный набор с `LUA50`: **1405 тестов OK**.
- `releases/PlatoonSquadGenerator-115.zip`: 23 файла (SHA-256 в
  `docs/evidence/version-115-stalls.md`).

**Native FAF/SCFA не запускался.** Для игрового теста: отдельная одиночная
сессия с одной версией мода; в `game.log` искать `observe group=... repeat=`,
`production_latch_cleared`, `dispatch_rotated`, `dispatch_forgot reason=foreign
unit=... first=...`, и что `production status=...` совпадает с `blocked=...`.
Multiplayer, save/load и чужие моды не доказаны.
