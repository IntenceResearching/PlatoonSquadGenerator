# v135: native route ID collisions и журнал refusal

Дата: 2026-12-23. Основание: открытые пункты TODO о потере маршрута при слитых ID команд
и о недостающих причинах в журнале. Код: `experiments/rally-135`; сборка:
`releases/PlatoonSquadGenerator-135.zip`.

## Что изменено в коде

`ObserveNativeRoute` больше не отвергает весь валидный маршрут только из-за повтора `c.ID`.
Гипотеза, требующая native-проверки: FAF/LuaPlus может хранить command ID в single-precision
Lua number, и у источника с номером больше нуля соседние значения могут совпасть. ID остаётся
diагностическим полем, а не идентификатором выдаваемого приказа. Проверки типа ID, координаты,
типа команды, freshness и revision сохранены.

Добавлены ограниченные причины отказа образца: `group_fault`, `no_plans`, `observation_throttled`,
`status`, `commands_type`, `command_count`, `command_keys`, `command_entry`, `command_id`,
`command_point`, `route_empty`, `move_only`, а также `revision_conflict` при отсутствии expected revision.
Accepted-строка содержит `duplicate_ids=`. Отказ `command_id` содержит bounded `index=` и `id=`,
`command_point` — `index=`/`id=`, `command_keys` — bounded `key=`. Accepted и rejected журнал имеют
отдельный бюджет в 300 тиков, поэтому refusal не заглушает accepted-диагностику. В `ObserveLog`,
`Fail`, `submitted_batch` и `count=`
добавлен army; в `Fail`, `submitted_batch` и bounded `revision_conflict` — factory. Входные текстовые значения
в новых native-route/revision полях логируются через bounded scalar-формат. Поведение production/dispatch не меняется, кроме исправления
приёма маршрута с совпавшими ID.

## Что намеренно не изменено

- Маршрут из одних Move всё ещё отклоняется с `reason=move_only`: нужно решение владельца о том,
  как отличить его от штатного move-off. Это не скрыто mock-тестом.
- Общая строка `member_dropped reason=keep_pass` ещё не получила per-drop причину; конкретные
  release-события остаются в журнале.
- AutoInitiateAttackCommand, свои заказы/`unattributed_build`, пустая grid группы и остальные
  native-only пункты TODO не меняются без доказательств/решения владельца.

## Проверено на модели

- `tests/test_v135_route.py`: **8 тестов, OK** — non-host source accepted, full squad dispatched,
  invalid ID rejected with bounded `index=`/`id=`, Move and FormMove-only rejection reasons,
  malformed-sample reasons, inactive/throttled reasons, missing revision and bounded long status,
  revision conflict army/factory.
- Focused `test_v135_tiers test_v135_ui test_v135_regression test_v135_route`: **254 теста, OK**.
- Related `test_v135_route test_manager_execution test_v131_succession`: **79 тестов, OK**.
- `test_v135_package`: **3 теста, OK**.
- Полный `LUA50=/tmp/lua50 /tmp/venv/bin/python -m unittest discover -s tests -v`:
  **2910 тестов, OK (expected failures=4)**. Четыре expected failure — исторические тесты
  stale rally-131, а не новые отказы v135.
- `runtime.lua` компилируется стандартным `/tmp/lua50`; changed modules проходят существующие
  Lua 5.0 regression classes.

## Архив

- 25 entries, `testzip=None`, exact baseline+overlay проверен `test_v135_package.py`.
- SHA-256: `d551e97fae2ce2e7fe863dffa2d157a3fa20c029c3c92665f2630fca86edac9e`.
- Финальный неопубликованный draft пересобран после source freeze; существующие ZIP v133/v134
  не перезаписывались, их SHA-256 проверены до и после сборки.

## Не проверено в игре

FAF/SCFA, non-host native route, multiplayer и save/load не запускались. Нужен игровой прогон
с маршрутом не хостом: accepted route и `duplicate_ids=` должны подтвердить исправление; отказы
должны содержать причину, а army/factory/`revision_conflict` — быть видимы в логах всех игроков.
Mock-тесты и stock Lua 5.0 не являются native-подтверждением.
