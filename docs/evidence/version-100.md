# v100: ошибка глобальной переменной в повторе смещённого юнита

Экспериментальная сборка `releases/PlatoonSquadGenerator-100.zip` (UID
`platoon_squad_generator_100`). Не релиз. Проверено mock-тестами и логом
`game_28281786` (v99). В игре v100 не проверена.

## Что показал лог `game_28281786` (v99)

- Счёт 7/20 из v98 больше не воспроизводится: группа 2 дошла до `20/20 ready`.
  Батчи шли с `rally_src=producer`. Это подтверждение правки v99 в игре.
- Группа 1 упала на тике 1247:
  `warning: [PSG_PLAYTEST] group=1 fault=... runtime.lua(2415): access to nonexistent global variable "tick"`.
- Группа 2 на тике 1472 сбросила все 20 юнитов: `member_dropped reason=cycle_released count=20`
  при `reason=no_route`. Причина по логу не определена (метка была общей).
- Игра закрыта (`event=killed` в конце лога).

## Причина fault

В ветке `displaced_retry` (проверка смещения у ралли) стояло `e.heldTick=tick`.
`tick` объявлен локально в другом блоке, поэтому здесь это глобальная переменная.
Строка появилась вместе с повтором смещённых юнитов и есть в v98.

## Что сделано

1. `e.heldTick=tick` → `e.heldTick=GetGameTick()`.
2. Метка общего прохода проверки: `cycle_released` → `keep_pass`.
3. `tests/test_v100_displacement_retry.py`: включает строгое чтение глобальных
   переменных (как в игре) и проходит ветку `displaced_retry`.
   - на v99: `LuaError: access to nonexistent global variable "tick"` (воспроизводит лог);
   - на v100: проходит.
4. `tests/test_v99_per_factory_rally.py` обновлён под метку `keep_pass`.

## Не проверено / ждём в логе

- Причина сброса всех 20 юнитов группы 2 на тике 1472 (`keep_pass`). Нужны
  per-unit события рядом с этой строкой из лога v100.
- `reason=no_route` у группы 2 при 20/20 ready (маршрут фабрики не виден).
- Воздушные допуски, проверка перед отправкой по общему центру.
