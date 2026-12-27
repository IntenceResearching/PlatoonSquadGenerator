# rally-163 — save/load и смешанный сквад

Оверлей v163: тот же состав файлов, что у v162, без новых модулей.

## Что изменилось против v162

| Файл | Что |
| --- | --- |
| `lua/trajectory.lua` | `PSGTrajectorySession` в `ScenarioInfo` (на армию), `AttachSession`, `Sync`, `Confirm`; `lost` в снапшоте; `TrajectoryState` пишет `trajectory_lost`, `TrajectoryAction` — `Sync` и `trajectory_restored` |

`runtime.lua`, `experimental.lua`, `heavy.lua` — байт в байт из v162 (кроме версии
и имён глобалов).

## Почему отметка, а не восстановление

Восстановить траектории нечем: их нет ни в файле сохранения в нашем формате, ни в
снапшоте. §8 требует не угадывать, а честно выключиться и ждать игрока. Отметка в
таблице сценария — единственное, что загрузка точно сохраняет, поэтому она и стала
доказательством «раньше здесь были траектории».

## Находка

Первая версия отметки затирала саму себя: `AttachSession` ставил `lost`, а затем
безусловно писал `count = 0` в отметку — на следующей загрузке потеря выглядела бы
как «ничего не было». Поймал тест
`test_the_loss_is_not_written_over_before_the_player_confirms`; теперь потерянная
модель не пишет поверх доказательства.

## Проверки

```
tests/test_v163_save_load_and_split.py   17 OK
tests/test_v163_package.py                9 OK
tests/test_v163_regression.py           527 OK (skipped=9)
LUA50=/tmp/lua50/lua tools/run_checks.py full --jobs 2   — см. отчёт коммита
```

## В игре не запускалось

Главный пункт — сохранение и загрузка партии с траекториями. Ожидаемые строки:
`trajectory_lost reason=save_load count=N`, затем `trajectory_restored`.
