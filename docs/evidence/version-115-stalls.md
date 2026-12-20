# v115 — repeat observation, защитные латчи и поворот патруля

## Что показал лог `game_28294802` (v114)

v114 подтвердила свои часы: `ready version=114`,
`api types ... available=true,source=GetSystemTimeSeconds`, `repeated=83` у
троттлера подсказок, `[PSG_PERF] ui_work` с `render/apply/onframe` и
`[PSG_PERF] sim ... tick_total=`. Но к концу матча **все три группы стояли**:

| строка в логе | число | где |
| --- | --- | --- |
| `production status=repeat_unknown blocked=repeat_unknown` | 24 | с тика 3250 до конца |
| `blocked reason=rally_changed` | 22 | группа 2 с тика 898 |
| `status=repeat_unknown blocked=guard_changed` | 3 | группа 3 с тика 3445 |
| `event=blocked reason=guard_changed` | 3 | тики 3535/3643/3751 |
| `dispatch_forgot reason=foreign` | 4 | 1969 / 2167 / 2860 / 3040 |

### 1. `repeat_unknown` навсегда

UI читал `u:IsRepeatQueue()` только как preflight-аргумент `production_enable`:
`ToggleProduction` (ui.lua) шлёт `args.nativeRepeat=u:IsRepeatQueue()`, а
`StartProduction` (runtime.lua) использует его лишь для проверки
`nativeRepeat~=false` и **не сохраняет**. `InfluenceRepeatState` затем смотрит
только в `PSGNativeRepeat`, который ставит хук `Unit.lua`
(`OnStartRepeatQueue/OnStopRepeatQueue`). Хук событийный: если игрок не
переключал repeat в этой игре, `PSGNativeRepeat` остаётся `nil`, и красный
режим при каждом тике ставит `blocked='repeat_unknown'`. В логе нет ни одного
`influence_repeat_recorded`/`influence_repeat_verified`, зато 24 строки
`status=repeat_unknown`.

Тест `test_v107_influence.test_repeat_unknown_is_not_success_and_can_recover_when_verified`
фиксирует, что аргумент `production_enable` **не** является доказательством
(запрос ≠ наблюдение). Поэтому в v115 добавлено отдельное **наблюдение**:
в секундный `native_route_observe` UI кладёт `sample.repeatQueue` (реальный
`IsRepeatQueue()` корня), sim пишет его в `root.PSGRepeatObserved`
(`ObserveRepeat`/`RecordNativeRepeat`), а `InfluenceRepeatState` читает
`PSGNativeRepeat` → `PSGRepeatObserved` → `IsRepeatQueue` → `nil`. Хук остаётся
приоритетным; `nil` по-прежнему `repeat_unknown` и запрещает заказ; id корня,
свежесть тика (≤120) и строгий `boolean` проверяются.

### 2. Защитные латчи не пересматривались

`rally_changed` (группа 2, тик 898, `native_rally_adopted unit=51`) и
`guard_changed` (группа 3, после `helper`-фабрик 6/7/8 и `revision=7→8` на тике
3445) ставились навсегда: `ProductionTick` их не снимал, а красный режим
`InfluenceProductionRecovery` их тоже не трогает (`hold` сохраняет более
серьёзный латч). В результате при `issued={}`, `tracked=0`, пустом журнале
группы заморожены до конца матча (E-12).

В v115 латч поднимается через `MarkProtectiveLatch(g,cause)` (запись
`{cause,tick}`), а `RecheckProtectiveLatch(g)` вызывается каждый тик перед
финальным `if p.blocked then`:
- не по времени: первые 100 тиков после латча он держится;
- очистка только после **положительного повторного чтения** на двух тиках
  (≥10 друг от друга) при `InfluenceLedgerQuiet(p)`:
  `rally_changed` — нативная точка сбора корня читается и равна
  `g.nativeRally` и `g.rally`; `guard_changed` — нет `guardConflict`, discovery
  не `conflict/scanning`, все связанные фабрики проходят `GuardValid`;
  `plan_changed` — `pendingPlans==nil`;
- латч, поставленный напрямую (`blocked=...` без `MarkProtectiveLatch`), не
  очищается автоматически никогда (это сохраняет
  `test_production_without_route` и `test_v107/v108` «не истекает по времени»);
- сильный латч (`unknown_result`, `unattributed_build`, …) защитным не
  перезаписывается.
После снятия — `event=production_latch_cleared cause=...`.

### 3. `hold()` перезаписывал видимый статус

В логе: `production status=repeat_unknown blocked=guard_changed`. Это
`InfluenceProductionRecovery.hold`: `p.status=cause` писал причину текущего
прохода (repeat), хотя `p.blocked` (реальный латч) не менялся. В v115
`p.status=p.blocked or cause`.

### 4. `dispatch_forgot reason=foreign` ×4

После `dispatch_recorded` (например тик 1897, 20 юнитов, 4 шага) через 30–70
тиков отряд забывался как `foreign`. В `AUTO_SCAN` видно, что полный отряд
держит **только наш маршрут**, но патрульная точка, которую движок переносит в
конец очереди при завершении цикла (E-26), сдвигает последовательность:
`queueProgress` требовал строгий «хвост» `steps[n-m+i]`, а сдвиг даёт
`foreign`. В v115 `queueStepMatches` + циклический поиск в `queueProgress`
возвращают `patrol_rotated` для любого непрерывного сдвига; такой юнит не
перевыдаётся (он уже за окном `DISPATCH_WINDOW_POINTS`) и не закрывает запись.
Остальной `foreign` теперь пишет `unit=<id> first=<type,x,z,n> live=N steps=M`.

### 5. Локализация

`lupa`-перепись всех 38 литералов `p.status=`/`p.blocked=`/`g.production.blocked=`
показала три ключа без перевода: `prod_influence_recovering`,
`prod_issued_no_handle`, `prod_pause_unknown` (`prod_repeat_unknown`
существовал). Добавлены (ru+en) плюс `prod_unresolved`.

## Проверки

- `tests/test_v115_lua50.py`: 16 тестов (см. README эксперимента).
- `tests/test_v115_package.py`: состав архива v115.
- `tests/test_v112_lua_compat.py` / `tests/test_v112_stock_lua50_execution.py`:
  `V115*`.
- Полный набор `LUA50=... python -m unittest discover -s tests`: **1405 OK**.
- `releases/PlatoonSquadGenerator-115.zip`: 23 файла, SHA-256
  `d896a1cec962e286b12d02752256e0ccc0ba5b2a4f9fd90b404e91184b5776a3`.

**Native FAF/SCFA не запускался.** В игре искать `observe group=... repeat=`,
`production_latch_cleared`, `dispatch_rotated`, `dispatch_forgot reason=foreign
unit=... first=...`, совпадение `status` и `blocked`.
