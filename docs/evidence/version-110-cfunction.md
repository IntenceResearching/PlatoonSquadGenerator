# v110 — разбор `game_28292578.log` (v109) и исправление

## Что в логе было верно

- `[PSG_PLAYTEST_UI] ready version=109` — загрузилась именно v109.
- `[PSG_PLAYTEST_UI] send action=plans_save group=2 draft=2 selected=12 request=3`
  → `[PSG_PLAYTEST] request action=plans_save army=1` → `[PSG_PLAYTEST_UI] response=plans_saved`.
  То есть фикс адресации v109 в игре сработал: состав сохраняется, в том числе когда выделение
  уже не совпадает с группой. Второе сохранение группы 1 — то же (`request=4` → `plans_saved`).

## Что в логе было сломано

```
warning: [PSG_PLAYTEST] group=1 event=influence_queue_rejected factory=11 reason=count_api_missing detail=cfunction
info: [PSG_PLAYTEST_UI] response=production_queue_unknown
info: [PSG_PLAYTEST] group=1 production status=off
info: [PSG_PLAYTEST] group=1 count=0/20 ready=0 tracked=0 reason=no_route
```

`detail=cfunction` — ключ. В FAF/LuaPlus тип родных функций равен `cfunction`, а мод
проверял API через `type(x)=='function'`. Отсюда:

| симптом | причина |
| --- | --- |
| `production_queue_unknown` в жёлтом/красном режиме, производство `off` | `InfluenceQueueSnapshot` считал `GetNumBuildOrders`/`GetCommandQueue` отсутствующими |
| `[PSG_PERF]`: только `sim_init`, ни `ui_init`, ни `sim`, ни `ui_frame` | `perf.lua` не находил `LOG` (`type(LOG)=='function'` → false) и молча выбрасывал отчёты |
| нет иконок юнитов, не подсвечиваются кнопки | `S.SetIcon`/`ApplyLit` требовали `type(SetTexture)=='function'` |
| нет линий `[PSG_CHAIN]` | `chain_diagnostics.lua` не находил ни логгер, ни `GetGameTick` |
| `no_route_source ... factory_queue=readable_empty` | строка печатала константу, а не реальное чтение очереди |
| ни одного `native_route_*` события | UI-семплер маршрута пропускался без объяснения |

## Что сделано в v110

1. `callable(v)` = `type=='function' or type=='cfunction'` во всех модулях overlay;
   все проверки родных API (включая `GetNumBuildOrders`, `GetCommandQueue`, `IsRepeatQueue`,
   `GetGuards`, `SetTexture`/`ApplyTextures`, `LOG`/`WARN`, `os.clock`, `GetGameTick`) на него переведены.
2. `[PSG_PERF] sim_init ... api LOG=...,WARN=...,clock=...,available=...` и
   `[PSG_PLAYTEST_UI] api types ...` — видно, в какую ветку попал клиент.
3. UI-семплер маршрута логирует `observe_skip reason=...` (не чаще раза в 10 с) и
   `observe group=… status=… route=… revision=…`; sim логирует
   `event=observe_received ... accepted=… expected=… actual=…`.
4. `no_route_source` печатает `factory_route=route=N|unreadable` и ревизии наблюдения.
5. Ответ `plans_saved` снимает `dirty` по `requestId`, а не по совпадению `S.snapshot.id`
   (в v108 это оставляло редактор «грязным» навсегда и глушило семплер).
6. `Render` не падает на плане без `formation` (`T(nil)` убивал весь кадр).
7. Кнопка шага при пустом маршруте пишет «Маршрут пуст: фабрике нужен Patrol (или Move)».

## Проверки

- `unittest discover -s tests` — **1305 tests OK** (68 с), в том числе новый
  `tests/test_v110_cfunction.py` (7 тестов: `type()` возвращает `cfunction` для всех функций,
  а мод обязан работать) и `tests/test_v110_package.py`.
- Игра, native LuaPlus, save/load, multiplayer не запускались: подтверждение — только по
  следующему `game.log`.
