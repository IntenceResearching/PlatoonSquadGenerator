# v108 — диагностическая сборка «почему лагает» (исправленный замер)

**Статус: experimental diagnostic ZIP, не release candidate. Native FAF/game для v108 не запускался.**
Архив: `releases/PlatoonSquadGenerator-108.zip`; UID: `platoon_squad_generator_108`; 23 файла.
Устанавливать отдельно от других версий (в папке модов должен остаться только один PSG).

## Что исправлено относительно v107

Прогон `game_28292236.log` показал, что v107 **ничего не измерил**: в логе нет ни одной
строки `[PSG_PERF]`, потому что FAF `import()` возвращает *окружение модуля*, а не таблицу,
которую файл возвращает. `local M={}` внутри `perf.lua` был невидим, все три потребителя
(`service.lua`, `runtime.lua`, `ui.lua`) молча уходили в no-op.

- Теперь perf берётся через `GetPerf()` (как `probe.lua` в этом же моде), с fallback на
  окружение и на no-op;
- при загрузке всегда пишется одна строка: `[PSG_PERF] sim_init status=ok|unavailable` и
  `[PSG_PERF] ui_init ...`. То есть следующий лог не может снова оказаться «немым»;
- в строке `ui_frame` теперь есть `tick=` (последний применённый сим-тик) и `session=`
  (реальное время клиента) — по ним видно фактическую скорость симуляции.

## Что ещё изменено

- **Подсказки о приказах больше не публикуются.** В `game_28292236.log` **215**
  `request action=order_hint`: каждый выданный приказ (в том числе на каждый юнит в
  формации) отправлял SimCallback, а обработчик строил полный снимок (`Snapshot` +
  `Counters` + `Groups`), сериализовал `Sync` и перерисовывал панель. UI ответ на подсказку
  не ждёт, поэтому v108 только помечает записи и возвращается.
- `S.SetIcon` не передаёт пустой путь в `SetTexture` (в логе есть
  `GetResource: Invalid name ""`), пишет один ограниченный warning `icon_path_empty`.
- `Place` не пытается поставить контрол родителем самому себе (в конце присланного лога
  фатальный дамп с circular `Top`/`Bottom` lazy var) и один раз логирует
  `place_self_parent`, если такой вызов всё же произойдёт.

Игровая логика (сбор, маршрут, «Влияние», авто-производство, order-hint, маркеры,
счётчики) не менялась.

## Что смотреть в новом логе

```
[PSG_PERF] sim_init status=ok path=/mods/platoonsquadgenerator
[PSG_PERF] ui_init version=108 clock=true
[PSG_PERF] sim win=1 groups=1 window#300 tick=0.42/3.10 runtime=0.30/2.20
payload=0.11/1.40 signature=0.05/0.30 publish=0.12/1.50 publish#2 publish_skip#28
hint#57 observe#0 groups_scan=0.05/1.10 autoscan=0.02/0.40 ... tick_total=0.42/3.10
[PSG_PERF] ui_frame frames=900 fps=29.9 avg_ms=33.4 max_ms=210.0 over33=41 over50=12 over100=1
tick=34560 session=302.4
[PSG_PERF] slow_frame dt_ms=340.0 frame=1
```

- `ui_frame` — здоровье кадров клиента (не мода): `fps`, `over100` = число кадров дольше
  100 мс;
- `tick=` и `session=` — скорость симуляции: `Δtick / (10 × Δsession)` ≈ множитель скорости
  игры. В присланном логе он был **≈5.35×** (59 игровых минут за 11 реальных);
- `sim` — стоимость самого мода: `tick_total`, `runtime`, `groups_scan`, `publish`,
  `signature`, `payload`;
- `ui_work` — `sync/apply/render/markers/counters`;
- `hint#` / `observe#` — сколько подсказок и наблюдений пришло (теперь без публикации).

Лимиты прежние: 120 строк-отчётов и 12 `slow_frame` на сессию.

## Ограничения

- Проверено mock/Lupa-тестами и упаковкой; native LuaPlus, игра, save/load и multiplayer
  не запускались.
- Сборка измеряет и убирает лишнюю работу, но не является исправлением лага: вывод о
  причине делается по следующему полному `game.log`.
