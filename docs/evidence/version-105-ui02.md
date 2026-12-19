# UI-02: order-hint installation, partial assignment и diagnostics (v105)

> **Historical snapshot.** Этот отчёт фиксирует incremental UI-02 на remote `59d606f`
> и его тогдашний scope без новой сборки. После разделения артефактов v105 restored to
> its historical ZIP, а UI-02 перенесён в отдельный experimental v106. Текущие состав,
> проверки и archive hash: `docs/evidence/version-106-ui02.md`. Утверждение
> «новая сборка не выпускается» ниже относится только к оригинальному scope этого отчёта.

Локальная дата проверки: 2026-12-18. Это source-only experimental change и evidence
для отдельного PR, не release и не native FAF confirmation. PR не мерджится, старый
`releases/PlatoonSquadGenerator-105.zip` не изменяется, новая сборка не выпускается.

## Базы и граница diff

- Base branch для PR: `main`, base commit
  `5f0739d7ed54141a0533db152648665db555a405`.
- Непосредственный parent/incremental base именно UI-02:
  `ab696a99e051836726d7003a46b5bafd791fef29` (`Add recursive chain diagnostics to
  v105`). Предыдущие commits этой же branch: `5bad1ae` и `9a44380`.
- Поэтому GitHub PR к `main` содержит и уже опубликованные в branch v105 commits,
  а incremental UI-02 diff ниже и в PR description сравнивается именно с `ab696a9`.
  Эти две границы нельзя смешивать.
- Incremental UI-02 files: `lua/ui.lua`, `lua/chain_diagnostics.lua`,
  `tests/test_v105_ui.py`, `tests/test_v105_chain_diagnostics.py` и этот отчёт.
  Остальные pre-existing modified/untracked v105 files не включаются в UI-02 delta.
- Полный incremental diff воспроизводится командой
  `git diff --full-index ab696a99e051836726d7003a46b5bafd791fef29..HEAD -- experiments/rally-105/PlatoonSquadGenerator/lua/ui.lua experiments/rally-105/PlatoonSquadGenerator/lua/chain_diagnostics.lua tests/test_v105_ui.py tests/test_v105_chain_diagnostics.py docs/evidence/version-105-ui02.md`.
  Полный diff всего PR доступен в GitHub **Files changed**; в PR description также
  приложен incremental diff, если его размер позволяет GitHub body limit.

## 1. Воспроизведение до правки

`/tmp/ui02_repro.py` извлекал реальный `InstallOrderHint` из working-tree
`experiments/rally-105/PlatoonSquadGenerator/lua/ui.lua` и выполнял его с реальным
`chain_diagnostics.lua` в Lupa.

| Сценарий | До правки | Последствие |
|---|---|---|
| `D.Wrap` бросает error | `ok1=false`, `marker1=true`; retry возвращал `ok2=true`, но `wrapCalls=1` | Marker опубликован слишком рано, retry ошибочно skip |
| `D.Wrap` возвращает `nil` | `ok1=true`, `marker1=true`, `handlerNil1=true` | Previous handler стёрт без диагностики |
| assignment handler бросает error | `ok1=false`, marker уже `true`; после снятия refusal raw handler отсутствует | Retry блокируется marker |
| strict module + rawget/rawset control | install/reinstall OK, previousCalls=1, callbacks=1, result=42 | RAW-доступ сам работает; дефект в порядке публикации |

Отдельный FAF Lua source probe до kernel fix показал `D.Wrap` values `n=7` вместо
6, empty result `n=1` вместо 0 и error path с оставшимся `depth=1` на отсутствующем
`string.match`. В `FAForever/lua-lang` hidden `arg.n` и one-argument `unpack(list)`
объясняют потерю range; `string.find` доступен, `string.match` отсутствует.

### Новый partial-assignment repro перед этим PR

Три новых регрессии сначала запущены против пре-PR кода; результат сохранён в
`/tmp/ui02-partial-before.txt`: **3 run, 3 FAIL**:

1. wrapper присвоен, subsequent handler readback бросает error — wrapper остаётся
   активным (`handlerAfterFailure==original` ложно);
2. wrapper присвоен, запись `psgOrderHint` бросает error — wrapper также остаётся
   активным;
3. marker write и последующий rollback отклонены — нет retry journal; повторная
   установка может обернуть уже установленный wrapper и дублировать hint.

Это именно частичная установка, а не ранее проверенный refusal до assignment.

## 2. Изменения

### `lua/ui.lua`: atomic installation и idempotent retry

Сохранены `GetSelectedUnits`, лимит 64 ID, `SimCallback(...,true)`, `command.Units`,
periodic checks и все influence/reserve/production branches. Порядок установки:

1. import и проверка module/handler;
2. rawget installed marker и отдельного `psgOrderHintPending` journal;
3. создание wrapper в локальную `wrapped`, проверка `type(wrapped)=='function'`;
4. rawset/readback journal с exact `previous` и `wrapped` **до** assignment;
5. protected assignment и rawget readback module field `OnCommandIssued`;
6. только после успешного readback rawset и readback `psgOrderHint=true`;
7. cleanup pending journal и log `installed`.

`psgOrderHintPending` — не installed marker. Если assignment уже произошёл, но
readback или marker write/readback failed, protected rollback пытается восстановить
`previous` и очистить marker. Journal намеренно сохраняется после failed attempt:
retry использует ту же пару `previous/wrapped`, а не создаёт вложенный wrapper.
Если rollback тоже отклонён, log получает `status=rollback_failed`, `installed` не
пишется, journal сохраняется; частично активный handler прямо виден в log и не
объявляется успешно откаченным. При следующем retry journal позволяет завершить
установку без duplicate wrapper. Конфликт journal с неизвестным current handler
останавливает установку fail-closed.

Если marker уже опубликован, а остался journal после cleanup failure, reload только
завершает cleanup/skip; повторного wrapping нет. Stale marker beside restored
previous handler очищается только при валидном matching journal.

Наблюдаемые события: `installed`, `skipped reason=marker_present/unavailable`,
`retrying reason=pending/stale_marker`, `rolled_back journal=retained`,
`rollback_failed`, `wrapper status=invoked`, `submit status=attempt/returned/failed`
и `no_ids`. `returned` означает только return из `SimCallback`, не прием sim.

### `lua/chain_diagnostics.lua`

`unpackValues` использует direct `nativeUnpack(values,1,last)` для полного range с
совпадающим `values.n` (без лишней copy), иначе копирует requested range в table с
явным `n`. Это согласует FAF Lua 5.0 one-argument unpack и Lua 5.1/LuaPlus ranged
unpack, сохраняя nil/trailing nil, false, multiple/empty returns и protected status.
`string.match` в kernel заменён на `string.find` с captures; marker-anywhere
semantics сохранена.

### Тесты

`tests/test_v105_ui.py` добавляет пять partial-install регрессий: handler readback
error, marker write error, marker readback error, refused rollback с последующим
retry и journal cleanup failure после опубликованного marker. Первые три основных
случая были воспроизведены до fix; две дополнительные граничные ветки добавлены
после него. Проверяются restoration,
отсутствие ложного installed marker, retained/cleared journal, exactly one wrap,
one previous call, one callback и один attempt/returned. Старые assignment tests
теперь учитывают дополнительный rollback assignment (3 calls вместо 2); assertions
на handler, marker и callbacks не ослаблены. `test_v105_chain_diagnostics.py`
сохраняет trailing-nil/hidden-`arg.n` и FAF unpack regressions.

## 3. Результаты после правки

### Python/Lupa

- Partial-install class: **11/11 OK** (`/tmp/ui02-partial-after2.txt`); до fix было
  **3/3 FAIL** для трех основных новых случаев.
- Focused v105: **61/61 OK, 1.144 s** (`/tmp/ui02-focused-pr-final.txt`):
  `test_v105_ui`, `test_v105_chain_diagnostics`, `test_v105_chain_coverage`,
  `test_v105_service`, `test_v105_influence`.
- Полный `unittest discover -s tests`: **1195 run, 1194 OK, 1 FAIL, 64.339 s**
  (`/tmp/ui02-full-pr-final.txt`).
- Direct overlay: **61 run, 59 OK, 2 ERROR** (`/tmp/ui02-overlay-pr.txt`).
  Отдельный two-test comparison даёт одинаковые 2 ERROR на v104 и v105
  (`/tmp/ui02-two-104-pr.txt`, `/tmp/ui02-two-105-pr.txt`):
  `test_existing_rally_relocation_preserves_old_unit_orders` и
  `test_ambiguous_two_remaining_builds_are_not_automatically_reordered`.
  Они не скрыты и не объявляются passing или новыми UI-02 регрессиями.

### Объяснение единственного full-suite FAIL

`test_v105_package.V105ArchiveTests.test_exact_composition` сравнивает каждый source
файл с historical ZIP. Он падает на `lua/chain_diagnostics.lua`, потому что ZIP
намеренно не rebuild: в ZIP старый 5173-byte diagnostics, в working tree новый
5811-byte diagnostics. Это expected stale-artifact composition failure, не observed
gameplay regression и не зелёный full run. `test_refuses_overwrite` проходит.

SHA-256 старого ZIP до и после проверки остается
`6b3e254e8c4ad2cd98767a62b47a8c7f00532c40fdfd6cd68bbd20afc9000213`.
Source↔ZIP различаются ровно intended `lua/ui.lua` и `lua/chain_diagnostics.lua`;
`runtime.lua` и `service.lua` совпадают. Текущие source hashes:

- `ui.lua`: 102446 bytes, SHA-256
  `d0d39428a9da785a07c8bfa060af000825f95918fd62b446a169849fc668627e`;
- `chain_diagnostics.lua`: 5811 bytes, SHA-256
  `6c46f0cbccdd94ef1cb6c8b1f461199759d42dcd6f1321801dd1502b25522a42`.

Перед любым будущим игровым archive нужен отдельный deliberate experimental rebuild
и repeat package comparison; здесь он не выполнялся.

### FAF compiler/interpreter probes

- `.cache/lua-lang/bin/luac -p` успешно для `chain_diagnostics.lua`, `ui.lua`,
  `service.lua`, `runtime.lua`, `hook/lua/SimCallbacks.lua`.
- Kernel: `FAF_KERNEL_OK values=6 pcall=7 false=1 nil=1 empty=0 nestedId=PSG-000001 depth=0 errors=2`.
- Ordinary UI/retry probes: marker/reload, previous=1, callbacks=1, result=42,
  depth=0; THROW/NIL/ASSIGN retry pass.
- Новые FAF partial probes (`/tmp/ui02-faf-partial.txt`):
  - `READBACK ok1=false restored=true marker1=nil journal1=table ok2=true journal2=nil wraps=1 previous=1 callbacks=1 result=42 depth=0`;
  - `MARKER ok1=false restored=true marker1=nil journal1=table ok2=true journal2=nil wraps=1 previous=1 callbacks=1 result=42 depth=0`;
  - `ROLLBACK ok1=false partial=true marker1=nil journal1=table rollbackFailed=1 installed1=0 ok2=true wraps=1 previous=1 callbacks=1 result=42 depth=0`.

Это независимый FAF Lua interpreter и моки engine API, не native game/LuaPlus proof.

### Происхождение и версия `FAF luac`

Инструмент собран локально из официального source clone
`https://github.com/FAForever/lua-lang.git`, branch `lua-5.0`, commit
`c331e2493e7a3f6c652296fef67bde93622ca1c8` (commit subject: `Modernize container to
make it compatible with GitHub actions again`). Бинарники:
`.cache/lua-lang/bin/luac` и `bin/lua`; это не системный Lua и не native FAF engine.

Фактический вывод `.cache/lua-lang/bin/luac -v`:

```text
FAF Lua 5.0-0  Copyright (C) 1994-2006 Tecgraf, PUC-Rio
Modified 2021 by Askaholic
```

В `include/lua.h` того же commit заданы `LUA_VERSION "FAF Lua 5.0-0"` и
`LUA_MODIFIED "Modified 2021 by Askaholic"`. README проекта описывает FAF Lua как
modified Lua, имитирующую GPG/SCFA language changes; она не заменяет engine.
SHA-256 проверенного `luac`:
`2203e0a1a167bd3ecad5cbf1c3a80fd8ece66fd6c4c0395eada1363dc9218f7d`.
Для source comparison отдельно inspected `jjensen/luaplus51-all` commit
`cfefcff0d116a2a0a6bfbb1a648b1d61e0b4e570`; это не запуск native LuaPlus.

### Upvalues и WaitTicks

После final UI edit Lupa prototype scan: UI max **22**, diagnostics **9**, runtime
**30**, service **6**. `InstallOrderHint` имеет 1 upvalue, rollback helper 6;
существующий Create остаётся 22. Runtime source идентичен ZIP baseline, запас
runtime **30/32 (2 slots)**. FAF `luac -p` также прошёл.

Единственный production `WaitTicks` в v105 — `lua/service.lua:98`: unwrapped
`ForkThread` shell → `WaitTicks(10)` → wrapped non-yielding `tickBody` →
`runtime.Methods.Tick` и transitive protected calls. Новых runtime captures и
`WaitTicks` внутри `D.Wrap`/`D.Pcall` нет.

## 4. Границы доказательств и игровой checklist

Local sim path остаётся mark-only: `orderHint` сопоставляет `data.ids` с dispatch
records и ставит `checkNow=true`; он не issue/mutate order. Официальный FAF
`commandmode.lua` и source reconstruction не доказывают доставку каждого native
queue path. Native FAF/LuaPlus binary, multiplayer, save/load и реальная игра здесь
не запускались.

Если позже будет отдельно собран experimental archive, fresh one-human skirmish без
других модов должен проверить: ordinary Move; sending without interference; route
change и queue reorder; manual orders только части squad; air group/autoattack.
Фиксировать `order_hint_install`, `retrying`, `rolled_back`, `rollback_failed`,
`wrapper invoked`, `submit attempt/returned`, `[PSG_CHAIN]`, `dispatch_hint` и native
warnings. Остановить тест при чужих/duplicate orders, неожиданной очистке queue,
`too many upvalues`, hook initialization failure или подозрении на desync.
