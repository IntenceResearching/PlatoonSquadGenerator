# v116 — реконсиляция `issued` для заявок без дескриптора

**Статус: experimental ZIP для теста в игре, не release candidate. Native FAF/game для v116 не запускался.**
Архив: `releases/PlatoonSquadGenerator-116.zip`; UID: `platoon_squad_generator_116`; 23 файла.
В папке модов должен остаться **только один** PSG — папку v115 перед установкой удалить.

## Почему v116

Последний комментарий к PR #43 (v115) оставил открытым пункт:
«реконсиляция `issued` для `prod_issued_no_handle` — счётчик выдач без
дескриптора пока только показывается, не сверяется».

Движок отдаёт успешный `IssueBuildFactory` без дескриптора (`ok=true,
handle=nil`, правило **E-11**), поэтому судьбу такой заявки нельзя опросить:
статус `issued_no_handle` и счётчик `handleless` накапливались, но:

- в логе не было **позитивного** факта сверки — когда заявленные юниты
  реально стартовали, резерв просто «исчезал» из `issued`;
- незакрытую заявку было не отличить от закрытой: ни периодическая строка
  `production status=...`, ни `[PSG_RECOVERY] event=blocked` не показывали,
  сколько юнитов без дескриптора ещё не подтверждено стартами;
- мёртвый «тихий» журнал (`retireDeadQuietLedger`) не знал про эти резервы.

Отрицательный путь v97/v115 не менялся: без стартов в окне `UNMATCHED_GRACE_TICKS`
(600 тиков) резерв уходит в `unknown_result` и вслепую не перевыдаётся.

## Что изменено в v116

`lua/runtime.lua`:

- **`p.handlelessPending[bp]`** — резерв юнитов, заказанных без дескриптора.
  Создаётся при `issued_no_handle` (`+= n` вместе с `p.issued`) и инициализируется
  вместе с журналом производства.
- **Сверка по факту:** в том же месте, где старт будущего юнита списывает
  `p.issued[bp]`, он списывает и `handlelessPending[bp]`. Когда вся
  handleless-часть по blueprint сведена к нулю — одна строка
  `event=production_handleless_reconciled blueprint=<bp>`. Инвариант
  `handlelessPending[bp] ≤ issued[bp]` сохраняется на каждом шаге.
- **Видимость:** периодическая строка
  `production status=... issued={...} handleless={bp=n}` и диагностическая
  `[PSG_RECOVERY] event=blocked ... handleless={bp=n}` — незакрытая сверка
  видна в логе, а не подразумевается.
- **Не умирать молча:** `retireDeadQuietLedger` не выбрасывает журнал
  фабрики, пока `handlelessPending` не пуст.

Что **не** менялось: окно ожидания и `unknown_result`, красный
queue-кредит (`queued[bp] ≥ issued[bp]`), зелёное правило пустой очереди,
`unattributed_build` для стартов без резерва, `issuedCalls` и статусы.

## Что смотреть в новом логе

```
[PSG_PLAYTEST] group=1 event=production_handleless blueprint=ual0106 count=10
[PSG_PLAYTEST] group=1 production status=... issued={ual0106=10} handleless={ual0106=10} ...
[PSG_PLAYTEST] group=1 event=production_handleless_reconciled blueprint=ual0106
[PSG_RECOVERY] ... event=blocked reason=... issued=... handleless={...} ...
```

- `production_handleless_reconciled` — позитивная сверка: заявка без
  дескриптора доехала до стартов; после неё `handleless={}` пуст.
- `handleless={bp=n}` с растущим `n` при живом `issued={}` — стартов нет,
  ждём окно и `unknown_result` (это уже видели в `game_28281786`:
  `status=issued_no_handle issued={uel0104=13}`).
- маркеры v115 остаются: `observe group=... repeat=`,
  `production_latch_cleared`, `dispatch_rotated`,
  `dispatch_forgot reason=foreign unit=... first=...`.

## Что изменено ранее

- v115: repeat-наблюдение, перепроверка защитных латчей, поворот патруля;
  см. `docs/evidence/version-115-stalls.md`.
- v114: числовые часы для троттлинга order-hint и `[PSG_PERF]`; см.
  `docs/evidence/version-114-clock.md`.
- v112/v113: `string.match` → `string.find`, восстановление order-hint.

## Проверки (mock/Lupa, не игровое доказательство)

- `tests/test_v116_lua50.py`: реконсиляция handleless-резерва (списание по
  стартам, `production_handleless_reconciled`, инвариант `≤ issued`, окно
  без стартов → `unknown_result`, поле `handleless={}` в статусе), компиляция
  стандартным Lua 5.0.
- `tests/test_v116_package.py`: архив v116 = база v82 + overlay, 23 файла.
- `tests/test_v112_lua_compat.py` / `test_v112_stock_lua50_execution.py`:
  `V116CompatibilityTests` / `V116StockLua50ExecutionTests`.
- Полный набор с `LUA50`: **1428 тестов OK** (до правок — 1405).
- `releases/PlatoonSquadGenerator-116.zip`: 23 файла (SHA-256 в
  `docs/evidence/version-116-reconciliation.md`).

**Native FAF/SCFA не запускался.** Для игрового теста: отдельная одиночная
сессия с одной версией мода; в `game.log` искать
`event=production_handleless_reconciled`, `handleless={...}` в строках
`production status=` и `[PSG_RECOVERY]`, плюс маркеры v115 выше.
Multiplayer, save/load и чужие моды не доказаны.
