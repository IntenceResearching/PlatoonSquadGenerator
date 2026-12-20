# Логи игровых тестов

Сырые логи FAF, присланные владельцем проекта во время сессий разработки v93–v98.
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

## Важно

- Логи **не санитизированы**: в них есть никнейм игрока и локальные пути Windows.
  В репозиторий они добавлены по прямому указанию владельца проекта.
- Это единственные «сырые» данные о поведении мода в движке. Всё остальное —
  mock-тесты, которые моделируют движок и потому уже дважды пропустили реальные
  ошибки (`IsUnitState('Idle')`, `nil`-дескриптор у `IssueBuildFactory`).
- При разборе искать: `[PSG_ASSEMBLY]`, `[PSG_PLAYTEST]`, `[PSG_RECOVERY]`,
  `[PSG_AUTO_SCAN]`, `[PSG_BUILD]`, `[PSG_FACTORY_DIAG]`.
