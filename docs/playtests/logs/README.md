# Логи игровых тестов

Сырые логи FAF, присланные владельцем проекта во время сессий разработки v93–v120.
Лежат здесь как первичный источник: по ним найдены все поломки последних версий.

| Файл | Версия мода | Что этот лог показал | Разбор |
| --- | --- | --- | --- |
| `game_28281053.log` | до v93 | группа, которая ничего не собирает, неотличима от зависшего мода | `docs/evidence/version-90.md` |
| `game_28281071.log` | до v93 | состояние производства не видно в сводке | `docs/evidence/version-90.md` |
| `game_28281130.log` | v93 | отряд «неполный», хотя юниты живы | `docs/evidence/version-93.md` |
| `game_28281252.log` | v93 | переключатель повтора показывал ВЫКЛ при включённом значении | `docs/evidence/version-93.md` |
| `game_28281447.log` | v95 | `production_result ok=true type=nil` → группа встала навсегда на `unknown_result` | `docs/evidence/version-97.md` |
| `game_28281570.log` | v97 | `fault=Invalid enum value Idle` (обе группы), `reason=no_route` до конца, воздушная группа собрала 20 юнитов, а учла 7 | `docs/evidence/version-98.md`, `docs/handoff/NEXT-AGENT.md` |
| `game_28281786.log` | v99 | `runtime.lua(2415): access to nonexistent global variable "tick"` в `TickGroup` на тике 1247 | `docs/evidence/version-100.md` |
| `game_28281854.log` | v99 | группа 2: `uel0201 3/15`, `uel0106 0/15`; группа 1 `12/20 reason=no_route` с ~1600 до конца | `docs/evidence/version-99.md` |
| `game_28281947.log` | v101 | группа 2 (наземный завод): 5 юнитов вышли около тика 1300–1400, команда к ралли пришла на 4482 (`TickGroup` выходил до `stageNeeded` при `no_route`) | `docs/evidence/version-102.md` |
| `game_28282026.log` | v102 | воздушный батч uea0103 ×10 полный (10/10) на тике ~2987, отослан на 9215: ~6200 тиков `no_route`, `ui_observation age` до 5607; `route_kept` ещё не существовал | `docs/evidence/version-103.md`, `docs/handoff/NEXT-AGENT-v103.md` |
| `game_28292578.log` | v109 | `influence_queue_rejected … detail=cfunction` (отказ производства), 138 запросов `order_hint` без `order_hint_install status=`, ни одной `[PSG_PERF] ui_frame`; полный список сим-модов и `Hooked /lua/system/Blueprints.lua` — три командирских мода | `docs/evidence/version-110-cfunction.md`, `docs/ENGINE-RULES.md` E-31/O-7 |
| `game_28292730.log` | v110 | `cfunction`-фикс подтверждён (`api types LOG=cfunction`, `order_hint_install status=installed`, `native_route_accepted commands=10`, `[PSG_PERF] ui_frame`), но производство стояло: `fault=… runtime.lua(341): attempt to perform arithmetic on field 'huge'`, `reason=fault`, `production status=off` (обе группы) | `docs/evidence/version-111-lua50.md` |
| `game_28294802.log` | v114 | часы v114 подтверждены (`ready version=114`, `source=GetSystemTimeSeconds`, `repeated=83`, `[PSG_PERF] sim … tick_total=`), но все три группы встали: `production status=repeat_unknown blocked=repeat_unknown` с тика 3250, `blocked reason=rally_changed` (гр. 2 с 898), `status=repeat_unknown blocked=guard_changed` (гр. 3 с 3445), 4× `dispatch_forgot reason=foreign` | `docs/evidence/version-115-stalls.md` |
| `game_28297444.log` | v116 | зависание доставки на плотной базе (Hanna Oasis): 92× `assembly_target_wait reason=query_unknown` (тики 1182…2892+), ни одного `event=assembly_target`, сквады собраны (30/30, 20/20) — корень: лимит 256 в `selectRallyPoint` **до** проверки точки; открытые вопросы v116 закрыты, сплит причин → v117 | `docs/evidence/version-117-dense-rally.md` |
| `game_28298023.log` | v117 | подтверждение v117: 9× `event=assembly_target` все `result=original`, 0 `_wait`/`query_unknown`/`fault=`; `window_passed` ×12 — штатное закрытие отправок (все юниты развернулись по патрулю). Сквад g2 batch7 стоял в стейджинге тики 15301→17983 (~5 мин, сериальные заходы 26/28/30, 16× `approach_timeout`, `other_producer=7`) — драйвер v118 (параллельные заходы); гипотеза «отряд создан после стопа» подтверждена только для карточного цикла шаблона (ожидаемо при `production off`) | `docs/evidence/version-117-dense-rally.md`, `docs/evidence/version-118-parallel-approach.md` |
| `game_28300326.log` | v118 | **провал v118**: ни один сквад не собрался — 6× `approach_submitting` (слоты {1,4,7} у обеих групп), затем 58× `approach_wait reason=ring_slots_busy` (тики 1920→5052), доехали 17 из 45 юнитов, `dispatch_*`=0, `waiting_squad` вечно; гейт `flights=2` работал, Lua-ошибок нет. Корень: `math.mod` = C `fmod` → отрицательный остаток в дистанции слота блокировал всё кольцо → фикс v119 (знакобезопасная дистанция + фаза 3) | `docs/evidence/version-119-ring-slot-deadlock.md` |
| `game_28301389.log` | v122 | **чек-лист v122 зелёный** (`approach_timeout`=0 — `STAGE_TIMEOUT=300` не сработал ни разу, `ring_slots_busy`/`approach_abandoned`/`stage_timeout_released`=0, `route_kept`=134, `capture_invalid`=0; 14 `dispatch_recorded`). Ответ на «13/15??»: g1 template5 `count=13/15` = **3/5 uea0101 + 10/10 uea0102**, `waiting_units` 11072 тиков, производство заблокировано `candidate_released` (×100; потери не доливаются). Прочее: g3 `tracked=50 arrived=2` (48 не доехали, `sent`=0), g1 template2 `38/40`; 7 пойманных `Game object has been destroyed` в `PSG_UPGRADE` (первый прогон с апгрейдами фабрик, только exit-dump FAF); `other_producer=1` ×16 — сигнал шага 3. Полный разбор: `docs/playtests/analysis-game_28301389.md` | `docs/playtests/analysis-game_28301389.md`, `docs/evidence/version-122-staging-timeouts.md` |
| `game_28300726.log` | v120 | **чек-лист v119 зелёный** (`ring_slots_busy`=0, `fault=`=0, `dispatch_recorded` ×19, `phase=3`→`approach_ended`), харденинг v120 без дефектов (`import_err=`/`counter_disabled`/`marker_disabled`=0); но авиа-группа (g3) — `count=15/15 ready=15` и **262× `reason=no_route`** до конца: все 57 выборок `CaptureFactory` — `invalid`, маршрут жил только в 120-тиковых baseline-окнах, патруль завода пропал ~8167–9350 → фикс v121 (построчный парс очереди + `exitRoute`) | `docs/evidence/version-121-air-route-observation.md`, `docs/reports/WORK-REPORT-2026-12-20.md` §11 |
| `game_28310352.log` | v128 | 50 фрегатов + 25 заказанных игроком: отряд застрял на 45/50, затем учёт упал до 16/50, `blocked=candidate_released` до конца; ралли вплотную к морскому заводу даёт `rally_unreachable`; поздняя смена ралли (`Лог:17576`) совпала с падением 45→16 | `docs/evidence/version-129-player-orders.md` |

## Важно

- Логи **не санитизированы**: в них есть никнейм игрока и локальные пути Windows.
  В репозиторий они добавлены по прямому указанию владельца проекта.
- Это единственные «сырые» данные о поведении мода в движке. Всё остальное —
  mock-тесты, которые моделируют движок и потому уже дважды пропустили реальные
  ошибки (`IsUnitState('Idle')`, `nil`-дескриптор у `IssueBuildFactory`).
- При разборе искать: `[PSG_ASSEMBLY]`, `[PSG_PLAYTEST]`, `[PSG_RECOVERY]`,
  `[PSG_AUTO_SCAN]`, `[PSG_BUILD]`, `[PSG_FACTORY_DIAG]`.
