# v173 post-candidate investigation: ring arrival, hold and membership

Дата: 2026-12-28. Исходный случай — владелец report по скриншоту 08 и
`logs/game_238023_28335609.log` (v172). Владелец уточнил, что это **не SACU**;
blueprint из лога не используется для идентификации этого юнита.

Это разбор **post-candidate исходника v173**, а не новый numbered release.
`releases/PlatoonSquadGenerator-173-candidate.zip` был пересобран в коммите `4ff53e1`
и совпадает с текущим payload; это не заменяет native FAF playtest. Mock/Lupa и stock
Lua 5.0 не заменяют native FAF playtest.

## Что видно в исходном логе

| Tick | Наблюдение | Что можно, а чего нельзя делать из него |
|---:|---|---|
| 9340 | `production_request blueprint=ual0103 count=1 plan=2` | Это deficit request **до** `start unit=52` на tick 9341; он не может быть ответом на drop на tick 9448. Blueprint здесь — только производственная запись ледгера, не идентификация юнита. |
| 9403 | `factory_exit unit=52 producer=8` | Подтверждает выход из завода, но не причину последующего движения. |
| 9412, 9421, 9430, 9439 | `approach_ended ... ring=true`, сразу после каждого — `displaced_retry retry=1..4` | Подтверждает цикл ring acceptance → displacement retry. Не доказывает, что юнит сам выбрал patrol. |
| 9448 | `approach_ended ... ring=true`, затем `displaced_release unit=52 retries=5 queue_ours=true` и `member_dropped reason=keep_pass count=1 units=52` | Это явная потеря membership по решению guard, а не доказанная гибель объекта. |
| 9448–9736 | `candidate_released`, `tracked=11`; нового `production_request` для этого deficit в логе нет | Лог не показывает немедленную «лишнюю» постройку после drop. |
| 9772–9790 | снова `approach_issued`/`approach_ended` для unit 52; поздние строки не имеют `after=...`, а `exit_to_observed=unknown`; затем `composition_ready units=12` и dispatch | Согласуется с idle re-claim того же объекта, но явного claim-события в логе нет. Нельзя утверждать физическую потерю или замену без native evidence. |
| 9799 | `production_request blueprint=ual0104 count=10 plan=3` после dispatch batch 3 | Это следующая production request после dispatch. По одному присутствию `ual0104` нельзя сделать вывод, что это замена unit 52 или «лишняя» постройка. |

Скриншот 08 показывает карту с rally/trajectory и артиллерией, но сам по себе не
устанавливает приказ, который вызвал движение. Для окончательного native вывода нужен
новый лог с теми же действиями, entity/factory queue, membership и production до/после.

## Подтверждённый mock дефект

В `runtime.lua` ring acceptance (v130) снимает собственный Move юнита внутри
расширяющегося rally radius и помечает его `staged`. Позднее в том же `TickGroup`
displacement-guard сравнивает позицию с `e.arrivalPoint` — клеткой юнита — с пределом
`max(20, arrivalRadius+10)`. Если юнит засчитан по ring **вне своей клетки**, guard
считает это смещением и начинает retry. Повторные ring acceptance не сбрасывают счётчик:
после `STAGE_RETRY_LIMIT=4` следует release на пятой итерации, `member_dropped` и
deficit production.

Отдельный land-mock с неполным squad воспроизвёл эту же последовательность:

```text
approach_ended ... ring=true
displaced_retry ... retry=1
approach_ended ... ring=true
displaced_retry ... retry=2
...
displaced_release ... retries=5 queue_ours=true
member_dropped reason=keep_pass ...
```

В полном mock squad dispatch мог бы скрыть guard, поэтому в регрессии один tracked
member намеренно остаётся не готовым. Generic land blueprint используется только для
обычной grid-модели; он не идентифицирует юнит из replay.

## Исправление в post-candidate v173 source

- При ring-clear сохраняются `stage.ringPoint` и `stage.ringRadius` — зона, которая
  обосновала acceptance.
- Если acceptance произошло именно по ring, а не `Grid.At` у клетки, сохраняется
  `e.ringArrival`. Displacement-guard использует эту rally-zone с прежним запасом 10,
  вместо сравнения valid ring arrival с клеткой.
- Обычный `Grid.At`/landing acceptance не получает эту расширенную зону.
- `ringArrival` сбрасывается при новом staging, `Grid.Requeue`, Control takeover и смене
  rally. Сильное смещение за zone по-прежнему попадает в `displaced_retry`.
- В самом ring-фиксе trajectory controls, обычное dragging и stock Alt
  attack-move не изменялись. Assist не добавлен в trajectory path. Последующие
  picker/cursor/Escape правки описаны в `version-173-layout.md`.

## Проверки

- `tests/test_v173_ring.py`: **3 OK** — ring arrival остаётся staged без retry/drop;
  severe displacement всё ещё retry’ится; rally move сбрасывает zone.
- Дискриминация на сохранённой копии до правки: тот же тест падает, member не остаётся
  staged; это intentional red reproduction, не passing native evidence.
- Focused v173 suite после picker/pin регрессий: **614 OK** (`test_v173_ring`,
  layout, audit, panel, package и inherited regression).
- Полный `tools/run_checks.py full --jobs 2 --slowest 12` после последующих
  picker/pin правок: **4049 ok, 0 skipped, 9 expected failures, 0 broken across
  271 modules in 91.1 s**.
- `runtime.lua` компилируется stock Lua 5.0.

## Что ещё не доказано

**Native FAF verification остаётся обязательной и unchecked.** Mock не воспроизводит
native pathing, collisions, patrol rotation или точный приказ игрока. Он подтверждает
mod-side mechanism, способный дать observed retry/drop chain, но не доказывает причину
каждого native movement и не доказывает alleged extra production. Numbered v173 release
не создан; повторная перезапись candidate без нового запроса и native evidence не выполняется.
