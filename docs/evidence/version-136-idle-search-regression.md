# v136: mock-baseline wait-then-search и ClaimIdleCandidates

Дата: 2026-12-23. Целевой код — локальный
`experiments/rally-136/PlatoonSquadGenerator`, а не `mods/current`
(метаданные v82) и не архив v137. В этой части работы runtime не изменён:
добавлена регрессия текущего поведения и зафиксированы границы подтверждения.

## Что проверено

`tests/test_v136_idle_search.py` загружает локальную v136 через переиспользуемый
`tests/v127_fixture.py`: его имя и значение `MOD127` по умолчанию не определяют
загруженную сборку. В тесте явно присваивается
`v127.MOD127 = experiments/rally-136/PlatoonSquadGenerator`.

Два mock-сценария проверяют решения мода:

1. Пока нет отслеженного участника с наблюдением `held/staged` на своей ячейке,
   `UpdateRallyScan` остаётся в `waiting_first_arrival`, радиус остаётся 5, world
   query не выполняется. Прямой `ClaimIdleCandidates` возвращает `unavailable`,
   `claimed=0`; число учтённых юнитов не меняется.
2. После первого подтверждённого прибытия при неполном составе поиск расширяется
   от 5 на 1 каждые 10 тиков. На тиках 10–100 радиус доходит до 14, статус
   производства — `idle_search_no_candidates`, замена заказа не выдаётся. При
   тике 110 радиус 15 охватывает кандидата: статус —
   `idle_search_claimed`, в группе появляется второй юнит с `idleClaim`, но
   `IssueBuildFactory` и очередь кандидата не меняются. На тике 120 mock-наблюдение
   даёт `rallySearch.status=found`, `found=2`.

Это воспроизводит уже существующий порядок: `UpdateRallyScan` ждёт unresolved
производство и подтверждения завершения для неполного состава; после первого
прибытия расширяет поиск; production path вызывает `automaticIdleSearch` только
в `searching`/`capped` и до решения о замене заказа. При `no_candidates` заказ
разрешён только на `capped`. Новый тест фиксирует этот baseline, а не доказывает,
что он оптимален или безопасен для произвольного idle-юнита.

## Результаты после синхронизации с remote

Команда: `PYTHONPATH=/tmp/psg-test-deps:tests python3 -m unittest …`.

- `tests.test_v136_idle_search`: **2 tests, OK**.
- `tests.test_v84_rally_scan_expansion tests.test_v84_atomic_idle_claim`:
  **34 tests, OK**.
- `tests.test_v129_surplus.PlayerOrdersTests.test_surplus_with_a_player_order_is_left_alone`:
  **1 test, OK** — контроль приоритета настоящего приказа игрока сохранён.
- `tests.test_v136_regression tests.test_v136_map tests.test_v136_route_visibility
  tests.test_v136_tiers`: **278 tests, OK, 9 skipped**.
- `tests.test_v129_playtest_defects.AutoAttackTests`: **2 tests, OK,
  1 expected failure**. Контроль приказа игрока проходит; ожидаемый defect
  собственной автоатаки не считается исправленным.
- Полный discovery-набор: **3190 tests, OK, 116 skipped, 4 expected failures**.

## Что ещё не подтверждено

Мир, производственные события и world query в этих тестах — mock. Результаты
проверяют только решения Lua-мода. Они не проверяют native FAF pathing,
происхождение команд, фактическое прибытие, безопасный подбор или реальное
закрепление юнита, а также save/load, replay и multiplayer. Дополнительный
ad hoc mock-прогон дошёл до `composition_ready`, `route_submitted` и mock `MOVE`,
но это не native-доставка и не заменяет playtest.

Нужен отдельный игровой сценарий с подходящей воздушной группой: наблюдать
расширение радиуса/status, отсутствие лишнего `IssueBuildFactory` до claim,
фактический подбор и дальнейшее staging/dispatch по логам всех игроков. Пока
нативная проверка не выполнена, пункт TODO остаётся открытым.

## Auto-attack: граница исследования

Auto-attack не входит в активный фикс idle-search. Загруженные логи
`28320264` (replay), `28324437`, `28324937` и `28325002` не образуют чистое
v136/v137 A/B; `28322116` записан при неактивном PSG. Корреляции очереди,
координат, подсказок и `commandType=10` не доказывают native provenance.
Поэтому старый неподтверждённый draft с `AutoAttackCandidate` и расширением
UI order hint в этот PR не включен; нужны отдельное решение владельца и
native-проверка приоритета игрока.
