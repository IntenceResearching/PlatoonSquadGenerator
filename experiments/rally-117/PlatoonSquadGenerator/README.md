# v117 — точные причины отказа проверки rally и плотная база

**Статус: experimental ZIP для теста в игре, не release candidate. Native FAF/game для v117 не запускался.**
Архив: `releases/PlatoonSquadGenerator-117.zip`; UID: `platoon_squad_generator_117`; 23 файла.
В папке модов должен остаться **только один** PSG — папку v116 перед установкой удалить.

## Почему v117

Игровой лог `docs/playtests/logs/game_28297444.log` (Hanna Oasis, v116):
сквады собирались (30/30, 20/20), но **доставка не начиналась ни разу** —
92 строки `event=assembly_target_wait reason=query_unknown` с тика 1182 до
конца матча, ни одного `event=assembly_target`, панель висела на
«Ожидание: не удалось проверить rally». Разбор лога и кода (diff v114↔v116
— путь не менялся; лимит и прямоугольник существуют с релиза v87):

- **корень — лимит 256 в `selectRallyPoint`**: проверка `count>256`
  выполняется **до** `free()`, то есть до проверки самой точки. rally был
  в расчистке, но вокруг (шаблоны спавна, много стен) стояло >256 построек
  в квадрате ±90 → `'unknown'` → `query_unknown` → навсегда. Остальные пять
  веток `query_unknown` исключены фактами лога: карта 2048×2048 (границы в
  порядке), остовов не было, движок 3841 как в старых успешных логах, всего
  ≤804 сущностей (ветка `>4096` недостижима);
- **все фиксы v115/v116 в этом же логе отработали** (`repeat_observed` ×3,
  `production_latch_cleared`, `production_handleless_reconciled` ×7) — это
  не регрессия v115/v116, а латентное ограничение v87, вскрытое тестом
  на плотную застройку;
- `query_unknown` — общее имя для **шести разных отказов** (правило M-1:
  каждый пропуск логирует свою причину), диагноз по логу был невозможен.

## Что изменено в v117

`lua/runtime.lua`:

- **Точный сплит причин** в `resolveAssemblyRally`:
  `query_rect` (запрос GetUnitsInRect упал/вернул не-таблицу),
  `query_keys` (нечисловые ключи/дыры в массиве), `query_crowded`
  (>4096 сущностей в прямоугольнике), `query_category` (исключение
  `EntityCategoryContains`), `select_too_many` (лимит препятствий),
  `select_invalid` (некорректная точка/границы/бокс в `selectRallyPoint`),
  `height_unknown` (`checkedPoint`). Старые имена `query_budget`,
  `bounds_unknown`, `unknown_size`, `target_occupied` не менялись.
- **Фильтр нерелевантных построек** в `selectRallyPoint` (точный):
  кандидаты лежат в пределах 24 от rally, `free()` добавляет зазор 2 —
  бокс, дальний край которого дальше `half+26`, не может задеть ни одну
  кандидатуру. Пропуск такого бокса **эквивалентен** по решению
  (`original`/`relocated`/`occupied` не меняются), но стоимость в плотной
  базе ограничена.
- **Лимит 256 → 4096** (совпадает с лимитом входа прямоугольника) с
  собственной причиной `too_many` → `select_too_many`.
- **Панель**: новые причины замаплены на существующие строки
  (`dispatch_wait_unknown` / `dispatch_wait_crowded`) — без новых ключей
  локализации.

Что **не** менялось: гейт `assemblyResolutionBlocked` по-прежнему не
пропускает движение к непроверенной точке (E-11), красный режим его не
обходит, формация по-прежнему выдаётся только при диспатче.

## Что смотреть в новом логе

```
[PSG_ASSEMBLY] ... event=assembly_target_wait reason=query_rect|query_keys|query_crowded|query_category|select_too_many|select_invalid|height_unknown
[PSG_ASSEMBLY] ... event=assembly_target ... result=original|relocated
```

- В плотной базе с расчисткой под rally ожидается **`assembly_target` c
  `result=original`** (тот же сценарий, что в `game_28297444`, где был
  вечный `query_unknown`);
- если отказ повторится — строка `reason=` теперь называет конкретную
  ветку, а не `query_unknown`;
- маркеры v115/v116 остаются: `repeat_observed`,
  `production_latch_cleared`, `production_handleless_reconciled`,
  `handleless={bp=n}`.

## Что изменено ранее

- v116: реконсиляция `issued` для заявок без дескриптора; см.
  `docs/evidence/version-116-reconciliation.md`.
- v115: repeat-наблюдение, перепроверка защитных латчей, поворот патруля;
  см. `docs/evidence/version-115-stalls.md`.
- v114: числовые часы для троттлинга order-hint и `[PSG_PERF]`; см.
  `docs/evidence/version-114-clock.md`.

## Проверки (mock/Lupa, не игровое доказательство)

- `tests/test_v117_lua50.py`: регрессия `game_28297444` (>256 построек
  вокруг свободной точки → разрешение успешное), эквивалентность фильтра
  (дальние постройки не влияют, ближние детектят занятость), каждая
  разбитая причина + маппинг панели, компиляция стандартным Lua 5.0.
- `tests/test_v117_package.py`: архив v117 = база v82 + overlay, 23 файла.
- `tests/test_v112_lua_compat.py` / `test_v112_stock_lua50_execution.py`:
  `V117CompatibilityTests` / `V117StockLua50ExecutionTests`.
- Полный набор с `LUA50`: см. `docs/evidence/version-117-dense-rally.md`.

**Native FAF/SCFA не запускался.** Для игрового теста: одиночная сессия на
плотной базе (спавн шаблонов со стенами вокруг rally), в `game.log` искать
`event=assembly_target` (без `_wait`) и отсутствие
`assembly_target_wait reason=` в этой группе. Multiplayer, save/load и
чужие моды не доказаны.
