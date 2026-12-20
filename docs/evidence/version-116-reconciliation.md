# v116 — реконсиляция `issued` для заявок без дескриптора

Экспериментальная сборка `releases/PlatoonSquadGenerator-116.zip` (UID
`platoon_squad_generator_116`). Не релиз: проверено mock/Lupa-тестами и
компиляцией/исполнением на стандартном Lua 5.0, в движке — нет.

## Откуда работа

Последний комментарий к PR #43 (v115, коммит `4163f96`) оставил открытым:
«реконсиляция `issued` для `prod_issued_no_handle` — счётчик выдач без
дескриптора пока только показывается, не сверяется», плюс не обновлённый
`docs/ENGINE-RULES.md` и непроверенную в игре v115.

## Что было не так

Правило **E-11**: успешный `IssueBuildFactory` в этом движке возвращает
обычную команду — `ok=true, handle=nil` (`game_28281447`, `v97`). Такая
заявка не опрашивается, и до v116:

- судьба резерва `p.issued[bp]` видна только по факту списания на старте,
  но **позитивного факта сверки в логе не было**: когда все юниты
  handleless-заказа стартовали, строки не появлялось — счётчик `p.handleless`
  просто накапливался и никем не читался;
- ни периодическая строка `production status=...`, ни
  `[PSG_RECOVERY] event=blocked` не показывали, сколько юнитов без
  дескриптора ещё не подтверждено стартами: в `game_28281786` видно
  `status=issued_no_handle issued={uel0104=13}` — а какая часть заказа
  уже доехала, из строки непонятно;
- `retireDeadQuietLedger` не знал про этот вид резерва и мог выбросить
  журнал мёртвой фабрики с несвёрнутой handleless-частью (защита
  недостижима в нормальном потоке — инвариант `≤ issued` — но не была
  зафиксирована кодом).

Отрицательный путь (v97) не менялся: без стартов в окне
`UNMATCHED_GRACE_TICKS = 600` резерв уходит в `unknown_result` и вслепую
не перевыдаётся.

## Что сделано в v116

`experiments/rally-116/PlatoonSquadGenerator/lua/runtime.lua`:

1. **`p.handlelessPending[bp]`** — резерв юнитов, заказанных без
   дескриптора: `+= n` в ветке `handle==nil` (вместе с `p.issued`),
   инициализируется вместе с журналом производства
   (`g.production={... handlelessPending={}}`).
2. **Сверка по факту:** в обработчике старта `AddOnStartBuildCallback`, там
   где `p.issued[bp] -= 1`, резерв списывается тоже; на нуле — одна строка
   `event=production_handleless_reconciled blueprint=<bp>`. Инвариант
   `handlelessPending[bp] ≤ issued[bp]` сохраняется на каждой операции
   (инкремент вместе, списание в том же порядке).
3. **Видимость:** периодическая строка
   `production status=... issued={...} handleless={bp=n}` и
   `[PSG_RECOVERY] event=blocked ... handleless={bp=n}` — незакрытая сверка
   видна в логе, а не подразумевается. Пустой набор печатается как `handleless={}`.
4. **Не умирать молча:** `retireDeadQuietLedger` отклоняет журнал, пока
   `handlelessPending` не пуст.

Что не менялось: окно ожидания и `unknown_result`, красный queue-кредит
(`queued[bp] ≥ issued[bp]`), зелёное правило пустой очереди,
`unattributed_build`, `issuedCalls`, статусы и локализация.

## Проверки

- `LUA50=/tmp/lua50/lua python -m unittest discover -s tests` →
  **1428 тестов OK** (~71 с); до правок было 1405 OK.
- `tests/test_v116_lua50.py` (9 тестов): учёт и сверка по стартам
  (`production_handleless_reconciled` ровно один раз), инвариант `≤ issued`,
  поле `handleless={}` в статусной строке и в blocked-диагностике,
  «нет стартов в окне → `unknown_result` без перевыдачи», «нет второго
  заказа при ожидающем резерве», отказ retire для несвёрнутого резерва и
  успешный retire после сверки; один тест гоняет полный сценарий на
  **стандартном Lua 5.0** (`LUA50`), не на lupa 5.1.
- `tests/test_v116_package.py`: архив = база v82 + overlay, 23 файла,
  маркеры v116 и выжившие маркеры v114/v115 на месте; отказ перезаписи.
- `V116CompatibilityTests` / `V116StockLua50ExecutionTests`: без
  5.1-only API, компиляция всех файлов архива и generic-сценарии на
  стоковом Lua 5.0.
- Round-trip CI для 82–116 шагом `.github/workflows/checks.yml`
  (копия → пересборка → `compare_archives.py`).

## Архив

- `releases/PlatoonSquadGenerator-116.zip`: 23 файла, 156 323 байт,
  SHA-256 `a7516a0fbcfe1d4883ea21dfbc637b124fdfff44391f07a5832d29ae64b4cb43`.

## Как проверить в игре

1. Удалить папку предыдущего PSG, установить только
   `PlatoonSquadGenerator-116.zip`.
2. Одиночная партия; группа с планом из одного-двух типов юнитов.
3. В `game.log` искать:
   - `event=production_handleless blueprint=... count=N` — заявка без
     дескриптора выдана;
   - `handleless={bp=N}` в `production status=` и `[PSG_RECOVERY]` —
     резерв виден, пока не сверен;
   - `event=production_handleless_reconciled blueprint=...` — позитивная
     сверка по стартам;
   - маркеры v115: `observe group=... repeat=`,
     `production_latch_cleared`, `dispatch_rotated`,
     `dispatch_forgot reason=foreign unit=... first=...`;
   - маркеры v114: `api types ... available=true,source=GetSystemTimeSeconds`,
     `repeated=N`, `[PSG_PERF] ... tick=`.
4. Ожидаемый отказ тоже видим: если стартов нет ~10 с, в логе
   `event=blocked reason=unknown_result` с `handleless={bp=N}` и без
   повторного `production_request` того же батча.

## Границы

- Native FAF/SCFA не запускался; mock/Lupa не доказывает поведение движка
  (M-2). В игре не подтверждены ни `IssueBuildFactory → nil` в этой сборке,
  ни поведение в multiplayer/save-load (O-6).
- Атрибуция стартов агрегированная: юниты в `issued` неразличимы, сверка
  утверждает «наблюдено не меньше handleless-части стартов», а не
  принадлежность конкретного заказа.
