# rally-165 — точка, закреплённая за юнитом

Оверлей v165 собран из v164 без новых модулей: те же 20 файлов, `uid`
`platoon_squad_generator_165`, `version = 165`. Архив —
`releases/PlatoonSquadGenerator-165.zip` (305 239 B), сверен побайтово упаковщиком
`tools/package_rally165_experiment.py`.

## Зачем версия

Владелец закрыл последний вопрос фазы 5 («закрепление»): если движок позволяет —
делать как в игре, с отслеживанием живучести и снятием точки при гибели; если нет —
не давать кликать конкретную цель вовсе. Alt+click («атаковать всё по пути») не
трогать: у него нет цели, значит и отменять нечего.

Движок позволяет (`engine/Sim.lua`: `IssueFormAttack(units, target: Unit, …)`;
`engine/Core.lua`: `GetUnitById`; `engine/Sim/Entity.lua`: `BeenDestroyed`), поэтому
сделано «как в игре».

## Что изменилось

| Файл | Правка |
| --- | --- |
| `lua/trajectory.lua` | четвёртый элемент точки = закрепление, `CopyTarget`, шаг `attack`/`repair` с целью, `Module.ReleasePin` |
| `lua/runtime.lua` | выбор юнита под кликом (`pickupTarget`), живучесть (`livePinUnit`, раз в 30 тиков, не больше 8), приказ по юниту в выдаче и в коррекции, `IssueRepair`, сверка очереди по цели, `TRAJECTORY_PIN_*` |
| `lua/ui.lua` | Alt+click уходит движку, режим точки не гаснет |

Полный разбор с метками доказательности — `docs/evidence/version-165-pin.md`.

## Границы

- модель не трогает движок: все вопросы о живучести — в рантайме;
- без `GetUnitById`/`GetUnitsInRect` закрепления нет вообще, точки работают как
  раньше, в лог — `trajectory_pin_unavailable`;
- погибшая цель снимается, а не подменяется похожей;
- в игре не запускалось.

## Проверки

```
tests/test_v165_pin.py          17 OK
tests/test_v165_package.py      10 OK
tests/test_v165_regression.py   наборы v143…v164 на коде v165, OK
Lua 5.0                         все lua/*.lua компилируются
```

Игровой чек-лист — `docs/playtests/CHECKLIST-v163.md`, раздел 11.
