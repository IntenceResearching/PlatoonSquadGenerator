# v117 — точные причины отказа rally-запроса и плотная база

**Дата:** 2026-12-20 · **Архив:** `releases/PlatoonSquadGenerator-117.zip`
**SHA-256:** `f18afb166007eec773ea69636b502ad82e6dbe3017de50188b07bf18a97ad5e5`
(23 файла, 157372 B; round-trip пересборка идентична байт-в-байт)

## Почему

Игровой лог `docs/playtests/logs/game_28297444.log` (Hanna Oasis / scmp_028,
2048×2048, движок 3841, мод **v116**): сквады собирались полностью
(`tracked=30/30`, `20/20`), производство работало (маркеры v115/v116 в логе:
`repeat_observed` ×3, `production_latch_cleared cause=plan_changed`,
`production_handleless_reconciled` ×7, `issued_no_handle` ×1), но **доставка
не началась ни разу**: 92× `event=assembly_target_wait reason=query_unknown`
(тики 1182…2892+), 0× `event=assembly_target`, панель «Ожидание: не удалось
проверить rally», `count=0/30 ready=0`.

Разбор (лог + код + ответы владельца):

- **Корень — лимит 256 в `selectRallyPoint`.** Проверка `count>256`
  выполняется **до** `free()`, то есть до проверки самой точки. Rally стоял
  в расчистке, но вокруг (шаблоны спавна, много стен) было >256 построек в
  квадрате ±90 → `'unknown'` → `query_unknown` → гейт
  `assemblyResolutionBlocked` навсегда закрывал стейджинг/формацию/диспатч
  (`stageNeeded=false; return` до всего этого кода).
- **Не регрессия v115/v116:** `resolveAssemblyRally`/`selectRallyPoint`
  идентичны v114 (diff пустой), лимит и прямоугольник существуют с релиза
  **v87** и не менялись. Латентное ограничение, вскрытое тестом на плотную
  застройку.
- **Остальные пять веток `query_unknown` исключены фактами лога:**
  карта 2048×2048 → границы в порядке; остовов/боёв у rally не было
  (ответ владельца) → исключение `EntityCategoryContains` маловероятно;
  движок 3841, как в старых успешных логах (`game_28294802` и др.) → формат
  `GetUnitsInRect` (чистый массив) не изменился; всего ≤804 сущностей в
  матче → ветка `entries>4096` недостижима.
- **M-1:** все шесть отказов логировались одним именем `query_unknown` —
  диагноз по логу был невозможен.

Ответы владельца (уточнения к логу): матч со читами, rally установлен **после**
появления застройки, шаблоны содержат много стен; патруль у инженеров —
унаследованный нативный хвост очереди (0 событий takeover/патруля от мода в
логе); красный режим переключался (`influence_cycle → influence_red`) и не
мог обойти гейт — его ветки (takeover/recovery/ledger) стоят **после** раннего
`return` и в `resolveAssemblyRally` не заходят.

## Что изменено

`lua/runtime.lua`:

1. **Сплит причин** в `resolveAssemblyRally` (каждый пропуск — своё имя):
   `query_rect` (GetUnitsInRect упал/не-таблица), `query_keys` (нечисловые
   ключи/дыры), `query_crowded` (>4096 сущностей; раньше это был
   `query_unknown`), `query_category` (исключение `EntityCategoryContains`),
   `select_too_many` (лимит препятствий), `select_invalid` (некорректная
   точка/границы/бокс), `height_unknown` (`checkedPoint`). `query_budget`,
   `bounds_unknown`, `unknown_size`, `target_occupied` не менялись.
2. **Фильтр нерелевантных построек** в `selectRallyPoint` (точный):
   кандидаты лежат в пределах 24 от rally, `free()` добавляет зазор 2 —
   бокс с `|dx|>halfX+26` или `|dz|>halfZ+26` не может задеть ни одну
   кандидатуру; пропуск такого бокса **эквивалентен** по решению
   (`original`/`relocated`/`occupied` не меняются).
3. **Лимит 256 → 4096** (совпадает с лимитом входа прямоугольника), причина
   `too_many` → `select_too_many`.
4. **Панель:** новые причины замаплены в `DISPATCH_WAIT_STATUS` на
   существующие строки (`dispatch_wait_unknown`/`dispatch_wait_crowded`) —
   новых ключей локализации нет.

## Проверки

- `tests/test_v117_lua50.py` (13): регрессия `game_28297444` (>256 построек
  вокруг свободной точки → `assembly_target` + `moveTo`, без `_wait`);
  контроль «постройка у точки → relocated»; эквивалентность фильтра
  (far-бокс не меняет исход, near-бокс детектит); каждая разбитая причина +
  `Snapshot.reason` панели; полнота текстов `dispatch_wait_*` в ru/en;
  **дискриминация**: тот же сценарий против rally-116 → `query_unknown`
  (тест доказывает, что регрессия-тест ловит старое поведение); поток на
  стоковом Lua 5.0 из архива.
- `tests/test_v117_package.py` (2): точная композиция 23 файлов (база v82 +
  overlay) + отказ перезаписи ZIP.
- `V117CompatibilityTests` / `V117StockLua50ExecutionTests` в
  `test_v112_lua_compat.py` / `test_v112_stock_lua50_execution.py`.
- Полный набор: `LUA50=/tmp/lua50/lua python -m unittest discover -s tests`
  → **1455 тестов OK** (~70 с; до правок — 1428).
- CI: `checks.yml` — cp/rm, packager, compare для 117.

**Native FAF/SCFA не запускался.** Mock/Lupa не доказывают поведение движка.

## Игровой чек-лист (следующий запуск) — **ПРОЙДЕН: `game_28298023`**

1. Одиночная сессия, плотная база (спавн шаблонов со стенами вокруг rally).
2. В `game.log`: `event=assembly_target` (без `_wait`) у обеих групп;
   отсутствие `assembly_target_wait reason=query_unknown` вообще.
3. Если отказ повторится — строка `reason=` называет конкретную ветку
   (`query_rect|query_keys|query_crowded|query_category|select_too_many|
   select_invalid|height_unknown`), что и закрывает M-1.
4. Маркеры v115/v116 остаются на месте (`repeat_observed`,
   `production_latch_cleared`, `production_handleless_reconciled`).

## Игровая проверка — `game_28298023` (2026-12-20)

Сессия: Hanna Oasis (`scmp_028`), version=117, Engine ver. 3841,
`Exit code: 0`; лог `docs/playtests/logs/game_28298023.log` (10853 строки).
Отзыв владельца: «мод наконец работает, даже не на красном моде».

- **Пункт 2:** `event=assembly_target` ×9 — **все `result=original`**
  (g1: тики 7363, 14284; g2: 7651, 9190, 10000, 11368, 12403, 13501,
  14806). `assembly_target_wait` ×0, `dispatch_wait_*` ×0,
  `query_unknown` ×0, `fault=`/`errorId` ×0.
- **Пункт 3:** не наступил — отказов ралли в сессии нет, новые имена
  причин не понадобились.
- **Пункт 4:** `repeat_observed` ×2, `production_handleless_reconciled` ×23 —
  на месте; `production_latch_cleared` ×0 — условный маркер не сработал
  (снятия латча в сессии не было).
- **Отправки:** `dispatch_recorded` ×12 → `dispatch_rotated` ×12 →
  `dispatch_forgot reason=window_passed` ×12 — все 12 сквадов ушли, и по
  всем 20 юнитов подтверждены патрульным разворотом (`runtime.lua:4091-4097`:
  запись закрывается, когда ни один юнит не остаётся в окне коррекции —
  штатный исход, не ошибка; `queueProgress` → `patrol_rotated`, E-26).
- **Нерегрессионное наблюдение:** стейджинг сквада g2 batch7 занял ~5
  игровых минут (тики 15301→17983, 16× `approach_timeout`,
  `stage_none … other_producer=7`, `STAGE_TIMEOUT=600`) — узел
  exit→approach, не связан с v117 (отказов ралли нет); разбор и план
  пошагового сужения таймингов — в TODO, раздел «v116 → v117».

## Ограничения

- Фильтр доказан эквивалентным для кандидатов ±24 и зазора 2 — это
  геометрия кода, а не измерение движка; в игре не проверялся.
- Лимит 4096 — эвристика ограниченной работы (E-19), не теоретический
  предел: база с >4096 постройками в ±90 даст `query_crowded` и паузу
  «слишком много объектов у rally».
- Наблюдение владельца «инженеры уехали по патрулю не в формации»
  объясняется пропущенным takeover (гейт), но отдельно не воспроизводилось —
  см. TODO.
