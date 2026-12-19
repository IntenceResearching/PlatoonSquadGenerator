# v108: разбор прогона v107 и исправленный замер

Локальная дата: 2026-12-19. Источник данных — присланный владельцем
`game_28292236.log` (341717 байт, 3949 строк, версия мода **v107**, карта
`scca_coop_e01.v0024`, режим coop, `GameSpeed adjustable`, 25 модов включая
`faf-sim-speed-balancer`). Это experimental source/ZIP evidence, не release и не
native confirmation.

## 1. Главный результат: v107 ничего не измерил

В логе **ноль** строк `[PSG_PERF]` (`grep -c PSG_PERF` → 0), при том что мод
загрузился (`[PSG_PLAYTEST_UI] ready version=107`, строка 2630) и работал
(`[PSG_AUTO_SCAN]`, `[PSG_ASSEMBLY]`, 311 строк PSG всего).

Причина найдена в коде, а не в конфигурации: FAF `import()` возвращает
**окружение модуля**, а не таблицу, которую файл возвращает. В `perf.lua` вся
реализация лежала в `local M={...}`; в окружении видны только глобалы, то есть
`GetPerf`. Все три потребителя читали результат `import` напрямую:

```lua
local ok,module=D.Pcall(import,location .. '/lua/perf.lua')
if ok and type(module)=='table' and type(rawget(module,'Add'))=='function' then Perf=module end
```

`rawget(module,'Add')` → `nil` → молчаливый no-op. Это тот же урок, который уже
записан в `hook/lua/SimCallbacks.lua` про `probe.lua`: «FAF import() returns the
module ENVIRONMENT, not the return value». Тест-харнесс этого не ловил, потому
что `lua.execute()` возвращает именно возвращённую таблицу.

## 2. Что показал сам лог (полезное помимо perf)

### 2.1 Ошибок мода нет

- `241` строка с `PSG`-логами, из них ни одной `error`/`failed`/`disabled`.
- Ошибки в логе — чужие: 64+44 `ReUI.Options.Opt is deprecated`, 7 `ReUI.Loader`,
  5 `Evaluating LazyVar failed`, 21 `Error resolving bank 'E01_VO'`.
- Классического «лага от мода» (per-frame traceback storm) **нет**: за всю сессию
  только 5 LazyVar-warning, а не 94 154, как в старом `game_28263638.log` (v09).

### 2.2 Подсказки о приказах: 215 публикаций на пустом месте

`grep -c "request action=order_hint"` → **215**. Каждая подсказка — это
SimCallback → `service.Request` → `rt:Action` → и, в v107, полный `Publish()`:
`Snapshot` + `Counters` + `Groups` + присваивание `Sync` (сериализация в UI) +
`S.Render()` панели. UI на подсказку не отвечает и её не ждёт.

`Publish` в v107 нечем было подавить: `entry.requestId`/`entry.message` форсируют
публикацию. Итог — 215 лишних снимков, 215 `Sync`-пакетов и 215 перерисовок за
сессию, сконцентрированных в моменты интенсивных приказов.

### 2.3 Скорость симуляции была ≈5.35×

Пары `Session time` / `Game time` (46 сэмплов): `00:05:18 → 00:16:22` реального
времени против `00:00:00 → 00:59:14` игрового, отношение **5.35×**. В логе
установлен мод `faf-sim-speed-balancer` и `GameSpeed=adjustable`.

Что это значит для диагностики: при 5× сим-тик наступает в 5 раз чаще за секунду
реального времени. Любая работа «раз в 10 тиков» (наш `Runtime:Tick`) и любая
публикация выполняются в 5 раз плотнее, а сетевой обмен усиливается так же.
Потеря времени по сэмплам при этом ≤1 с, то есть движок в среднем держал темп —
«лагало» могло быть на уровне кадров, а не сим-тиков, и в v107 это измерить не
удалось.

### 2.4 Фатальный дамп в конце лога

Запись обрывается дампом BugSplat: `lazyvar.lua(86)` ← `control.lua(38/39)`
← `layouthelpers.lua(318/371)` — circular `Top`/`Bottom` lazy var, «attempt to
call field `Right`/`Top` (a nil value)». Перед этим 5 раз `GetResource: Invalid
name ""` / `Can't find texture ""`. Принадлежность контрола PSG из лога **не
устанавливается**: в трейсе нет ни одного файла мода, а `GetResource ""` может
давать любой мод. Поэтому в v108 добавлены две дешёвые защиты и один
диагностический маркер (`icon_path_empty`, `place_self_parent`), чтобы следующий
лог либо подтвердил, либо исключил мод.

## 3. Изменения v108

| Файл | Изменение |
|---|---|
| `lua/service.lua` | perf через `GetPerf()`; `[PSG_PERF] sim_init status=ok/unavailable` один раз; `order_hint` и `native_route_observe` больше не публикуют payload, только считаются (`hint#`, `observe#`) |
| `lua/runtime.lua` | perf через `GetPerf()` (без новых upvalue) |
| `lua/ui.lua` | perf через `GetPerf()`; `ui_init` теперь всегда пишется; `ui_frame` дополнен `tick=`/`session=` для расчёта скорости; `S.SetIcon` не передаёт пустой путь; `Place` не ставит контрол родителем самому себе и логирует `place_self_parent` |
| `lua/perf.lua` | `FrameReport(prefix, extra)` — контекст скорости в той же строке |

Игровые решения, очередь, маршрут и Influence не менялись.

## 4. Проверки

| Проверка | Результат |
|---|---|
| Focused v108 (`service`, `ui`, `package`, `chain_diagnostics`, `chain_coverage`, `influence`, `perf`) | **80/80 OK** |
| Полный `python -m unittest discover -s tests` | **1290 run, 1290 OK** |
| `tests/lua51_prototypes.py` | runtime 250 proto / max 30 upvalue, ui 150 / 22, service 18 / 8, perf 17 / 3 |
| ZIP | 23 файла, 147896 байт, SHA-256 `4c749ca0c148a0707334c7f4efc1aee1ec68aa91154ef89b9a1613b44d41fcbc`, CRC OK |

Новые регрессии, закрывающие именно провал v107:

1. `import()` в тесте возвращает **окружение** (`{GetPerf=function() return M end}`),
   как в FAF, а не таблицу; проверяется, что 300 сим-окон дают ровно одну строку
   `[PSG_PERF] sim win=1 ... tick_total=...` и одну `sim_init status=ok`.
2. Если окружение не отдаёт ни `GetPerf`, ни `Add`, в логе обязана появиться
   `sim_init status=unavailable` — «немого» лога больше быть не может.
3. `order_hint` и `native_route_observe` не меняют `Sync.SquadAssemblyPlaytest`,
   а следующий реальный `Request` публикует как обычно.

## 5. Ограничения

- Native FAF/LuaPlus, игра, save/load и multiplayer в этой сессии не запускались;
  все проверки — mock/Lupa и упаковка.
- Присланный лог — фрагмент (11 реальных минут при 59 игровых), в нём нет FPS и
  профайлера движка, поэтому причину «лагало» он не доказывает.
- `os.clock()` даёт CPU-время процесса; `ui_frame` отражает клиент целиком.

## 6. Следующий шаг

Прогон v108 в том же режиме (та же карта/моды/скорость) и полный `game.log`.
Решение по строкам:

- `ui_frame over100=0`, `fps≈30` при жалобе → лаг не в кадре мода;
- `ui_work apply/render/markers/counters` в единицах мс → виноват UI мода, видно часть;
- `sim tick_total` ≫ 5 мс или высокий `groups_scan` → дорогая сим-часть; при 5×
  скорости это ожидаемо умножается на 5, тогда следующий шаг — бюджетирование
  обхода групп/юнитов отдельной версией;
- `hint#` показывает реальную частоту приказов; при большом `publish#` рядом —
  публикации всё ещё форсируются;
- `place_self_parent` / `icon_path_empty` в новом логе → дамп LazyVar наш, и это
  отдельная задача с точным адресом.
