# v84: инвентаризация подстановочного прогона

Текущий итог после разбора: **922 passed, 2 skipped, 98 subtests passed** в обычном, runtime-only и full-overlay прогонах. Исторические архивы v82/v83 сравниваются с отдельной временной копией исходной базы v82; они не проверяют ZIP v84. Политика расширения rally, повтор Move по opt-in и обработка застревания остаются незавершёнными.

Дата: 2026-12-16. Исходный эксперимент: `3584f10`, runtime без изменений;
тесты дополнены проверками ненулевой работы, старые архивы восстановлены.

Воспроизведение: установить `tests/requirements.txt`, `pytest` и
`pytest-subtests`, затем `PYTHONPATH=.cache/review-deps python
 tools/check_v84_substitution.py` (путь PYTHONPATH зависит от установки). Скрипт
копирует репозиторий во временный каталог и заменяет **только runtime** в
`mods/current` файлом v84. UI, локализация, метаданные и остальная база
остаются v82. Это не полная сборка v84. Тесты, явно открывающие другие файлы,
могут проверять другие версии. Код выхода pytest сохраняется.

Исходный результат до исправления observer: **58 failed, 797 passed, 2 skipped, 74 subtests passed**. Обычный
прогон тогда: **855 passed, 2 skipped, 74 subtests passed**. После изменения
observer и восьми новых тестов: обычный прогон **863 passed, 2 skipped, 74 subtests passed**;
подстановка runtime **58 failed, 805 passed, 2 skipped, 74 subtests passed**.
После добавления диагностики и пяти тестов: обычный прогон **868 passed, 2 skipped,
74 subtests passed**, подстановка runtime **58 failed, 810 passed, 2 skipped,
74 subtests passed**. После добавления нагрузочных mock-сценариев: обычный
прогон **873 passed, 2 skipped, 89 subtests passed**, подстановка runtime
**58 failed, 815 passed, 2 skipped, 89 subtests passed**. Список 58 падений
совпадает с предыдущим прогоном; детали нагрузки — `V84-MOCK-QUERY-LOAD.md`.
После консервативного изменения обработки Patrol и добавления тестов/проверки
состава: обычный прогон **879 passed, 2 skipped, 89 subtests passed**;
подстановка runtime **59 failed, 820 passed, 2 skipped, 89 subtests passed**.
Добавилось одно падение `test_stock_exit_is_never_touched_before_the_unit_leaves`,
разобранное ниже; остальные 58 совпадают. После исправления таймаута native handle
и трёх дополнительных тестов: **882 passed, 2 skipped, 89 subtests passed** в
обычном наборе; runtime-only — **59 failed, 823 passed, 2 skipped, 89 subtests
passed**. После защиты nil/нулевого/ошибочного native issue и дополнительных
сценариев: **884 passed, 2 skipped, 92 subtests passed** в обычном наборе;
runtime-only — **60 failed, 824 passed, 2 skipped, 92 subtests passed**.
Добавилось только `tests/test_manager_production.py::ManagerProductionTests::test_ambiguous_two_remaining_builds_are_not_automatically_reordered`:
оно ожидает повторный автоматический заказ после совпадающих starts при nil
handle; v84 теперь сохраняет неопределённость, поскольку происхождение starts
не доказано. Позже тест адаптирован к обоим вариантам: v82 продолжает после starts,
v84 удерживает блокировку при неизвестном native issue. Отдельные v84 mock-тесты
в `test_v84_unknown_issue.py` требуют удержания для nil, zero и ошибки, и
обнаруживают мутацию снятия latch. См. `V84-PRODUCTION-STATE-MATRIX.md`.
После изменения проверки квоты на подходе, retired ledger и блокировки Guard:
обычный набор — **896 passed, 2 skipped, 92 subtests passed**; runtime-only —
**60 failed, 836 passed, 2 skipped, 92 subtests passed**. Список падений не
изменился. Пропуски — отсутствующий
архив v84; архив не создавался. Версия pytest и плагинов может влиять на
отображение результатов. Никаких выводов об игре, multiplayer или replay.

Таблица — инвентаризация, а не завершённый анализ причин: категория «проверить»
означает, что сбой может включать и устаревшую модель, и действующий инвариант;
**дефект либо его отсутствие не установлены**. Не переименовывать и не удалять
эти тесты до разбора трасс и переноса защитных утверждений. Если в таблице
сказано «runtime», фикстура читает подставленный файл; это не утверждение, что
каждая ветка исполняет именно изменённый код. Испытание архива не исполняет
runtime, а сравнивает байты.

| Тест | Что загружено / предварительная область | Статус |
|---|---|---|
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_air_squad_does_not_treat_mobile_ground_as_solid_occupancy` | runtime; геометрия, подход, лимиты и препятствия | разобран: старый тест ожидал dispatch в первый тик; v84 отдельно ожидает прибытия. Тест дополнен имитацией прибытия после реальной команды, v84-регрессии — `tests/test_v84_air_occupancy.py`; это mock, не игровая проверка |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_all_units_checked_with_bounded_work_over_multiple_ticks` | runtime; геометрия, подход, лимиты и препятствия | разобран: 20 наземных юнитов проверяются партиями 8/8/4; v84 отправляет каждую проверенную партию на подход и ждёт наблюдаемого прибытия. Тест дополнен проверкой личности каждого и порядка проверка-команда, негативный сценарий — `tests/test_v84_bounded_path_checks.py`; это mock, не гарантия реального пути |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_changed_member_invalidates_partial_path_checks` | runtime; геометрия, подход, лимиты и препятствия | разобран: v82 хранит частично проверенный состав из 12, v84 сразу отдаёт проверенную партию до 8 и не переотправляет сдвинувшегося. Ручное уменьшение бюджета в `tests/test_v84_bounded_path_checks.py` отдельно проверяет сброс старой проверки до выдачи команды; это искусственно вызванное состояние |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_current_scenario_rectangle_and_physical_map_intersection` | runtime; геометрия, подход, лимиты и препятствия | разобран: v82 ищет соседнюю точку у края, v84 проверяет расчётный радиус вокруг точного rally и ожидает при выходе за границу. Проверки четырёх краёв, пересечения прямоугольников, актуального MapData и повторной проверки перед отправкой — `tests/test_v84_playable_bounds.py`; реальный габарит формации не подтверждён |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_dispatch_finds_clear_intermediate_point_near_rally` | runtime; геометрия, подход, лимиты и препятствия | разобран: v82 выбирает доступную соседнюю точку, v84 не ищет её и ждёт очистки прямого rally. В `tests/test_v84_direct_rally_safety.py` проверены повторное ожидание, ручное освобождение, отсутствие команд постороннему и новая преграда перед отправкой; ожидание может быть бесконечным |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_dispatch_remains_local_after_expansion` | runtime; геометрия, подход, лимиты и препятствия | разобран: v84 ждёт наблюдаемого прибытия к rally до отправки, а не отправляет в первый тик. `tests/test_v84_direct_rally_safety.py` дополнительно моделирует реальное изменение прямоугольника, проверяет точный rally и передачу маршрута после прибытия; движение смоделировано вручную |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_dispatch_stays_near_rally_at_initial_and_expanded_boundaries` | runtime; геометрия, подход, лимиты и препятствия | разобран: v84 сначала направляет участников к точному rally и ждёт их наблюдаемого прибытия. Тест проверяет цель и границы, затем имитирует завершение выданного Move. Отдельный mock в `tests/test_v84_playable_bounds.py` действительно расширяет область и проверяет неперехват первого сквада |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_full_squad_waits_if_destination_occupied` | runtime; геометрия, подход, лимиты и препятствия | разобран: лишние мобильные юниты не блокируют v84, собственные строения пока блокируют. Тест проверяет ожидание на строении, нетронутую очередь и прогресс после освобождения; сборка v84 ждёт наблюдаемого прибытия. Реальная коллизия не подтверждена |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_incomplete_units_move_once_and_wait_for_arrival` | runtime; геометрия, подход, лимиты и препятствия | разобран: после появления последнего участника v84 ждёт его подхода, вместо немедленной отправки по v82. Дополнительный mock `tests/test_v84_batch_arrival_gates.py` проверяет отсутствие повторов/ранней отправки и полный состав, включая случай позиции у rally с непустой очередью |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_native_path_probe_cannot_mutate_saved_or_issued_destination` | runtime; геометрия, подход, лимиты и препятствия | разобран: native mock меняет аргумент CanPathTo на 999; проверяется неизменность сохранённого rally и каждой выданной цели, полный состав после наблюдаемого прибытия. Антипример: передача общего point вместо копии обнаружена мутацией |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_one_hundred_light_units_can_dispatch_when_area_is_clear` | runtime; геометрия, подход, лимиты и препятствия | разобран: v84 проверяет и ведёт 100 участников партиями максимум по 8, ожидает наблюдаемого прибытия и выдаёт обе маршрутные команды ровно полному составу. Антипример: batch=100 обнаружен мутацией; размер глобального бюджета движка и реальная стоимость не доказаны |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_other_runtimes_reserve_separate_destinations` | runtime; геометрия, подход, лимиты и препятствия | разобран: v82 выбирает отдельные точки, v84 задерживает вторую группу на пересекающемся точном rally, пока первый подход активен, затем разрешает подход. Антипример: снятие проверки перекрытия claim обнаружено мутацией. Это не резервирование неизвестных idle при расширении поиска |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_stage_targets_producer_neighborhood_even_with_distant_root_rally` | runtime; геометрия, подход, лимиты и препятствия | разобран: v82 использует локальную точку у производителя, v84 ведёт к точному удалённому rally и ждёт прибытия; тест проверяет цель, команду только нужному юниту и отсутствие отправки неполного состава. Антипример: цель вне локального staging и вне точного rally не проходит. Реальный маршрут не моделируется |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_twenty_units_progress_when_one_checked_unit_is_pushed_aside` | runtime; геометрия, подход, лимиты и препятствия | разобран: v82 перепроверяет сдвинутого до выдачи команды; v84 уже командовал первой партии и не повторяет команду сдвинутому. Проверено по одному approach каждому из 20 и последующая отправка после имитации прибытия; антипример — повтор команды или отсутствие участника |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_unknown_or_errored_path_never_issues_orders` | runtime; геометрия, подход, лимиты и препятствия | разобран: nil и ошибка path query не дают команд; после восстановления пути v84 направляет к rally и ждёт прибытия. Антипример: трактовка неизвестного результата как успешного обнаружена мутацией |
| `tests/test_factory_exit_staging.py::FactoryExitStagingTests::test_unreachable_candidate_advances_to_another_without_ordering_it` | runtime; геометрия, подход, лимиты и препятствия | разобран: v82 перебирает локальные точки, v84 повторно проверяет точный rally и ожидает, пока путь станет доступен; затем проверены подход и отправка. Антипример: игнорирование false обнаружено мутацией. Реальная доступность пути не доказана |
| `tests/test_factory_route.py::FactoryRouteTests::test_aggressive_move_dispatched_as_formaggressivemove` | runtime; маршрут и отправка | разобран: после прибытия проверены точка, тип FormAggressiveMove, порядок и состав. Замена на FormMove обнаружена мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_attack_ground_command_dispatched_as_formattack` | runtime; маршрут и отправка | разобран: после прибытия проверены две FormAttack с координатами, порядок и состав. Замена на FormMove обнаружена мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_cache_does_not_override_deleted_route` | runtime; маршрут и отправка | разобран: после отправки первого сквада удалённый маршрут не используется для второго; восстановление нового маршрута позволяет отправку без команд первому. После enrollment специально восстановлена сохранённая копия старого cache, чтобы проверить саму защиту от него; мутация повторного использования cache обнаружена |
| `tests/test_factory_route.py::FactoryRouteTests::test_cache_does_not_override_fresh_factory_route` | runtime; маршрут и отправка | разобран: второй сквад следует свежему маршруту, не старому кэшу; первый остаётся нетронутым. В окне подхода в тесте искусственно восстанавливается копия старого кэша. Антипример: приоритет кэша над фабрикой обнаружен мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_dispatched_squad_orders_not_redirected` | runtime; маршрут и отправка | разобран: отправленные участники удаляются из текущей группы; при смене маршрута их очереди и число clear/calls не меняются. Антипример: отказ удалить участников после отправки обнаружен мутацией; реальный ручной приказ моделируется очередью |
| `tests/test_factory_route.py::FactoryRouteTests::test_entity_targeted_attack_skipped_not_converted` | runtime; маршрут и отправка | разобран: атака с entity target пропускается, соседние patrol сохраняют порядок, точки и состав. Антипример: преобразование entity-атаки в ground attack обнаружено мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_factory_queue_unreadable_falls_through_to_baseline` | runtime; маршрут и отправка | разобран: при недоступной очереди фабрики и отсутствии сильнейших данных используется свежая исходная очередь юнитов; проверены типы, порядок и состав. Антипример: отключение baseline обнаружено мутацией. Не доказывает корректность устаревшей очереди |
| `tests/test_factory_route.py::FactoryRouteTests::test_first_patrol_point_at_rally_preserved` | runtime; маршрут и отправка | разобран: первая patrol-точка у rally сохраняется наряду с дальнейшими точками, после реального в mock завершения подхода; проверены типы и состав. Антипример: удаление patrol у rally обнаружено мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_full_deletion_all_sources_empty_squad_waits` | runtime; маршрут и отправка | разобран: после первой отправки пустая sim-очередь, устаревшая UI-наблюдаемая очередь и отсутствие baseline не дают вторую отправку; первому скваду новые команды не выдаются. Антипример: принятие устаревшего UI обнаружено мутацией; это не доказывает реальное удаление маршрута в движке |
| `tests/test_factory_route.py::FactoryRouteTests::test_mixed_route_preserves_order_and_types` | runtime; маршрут и отправка | разобран: после подхода проверены типы, порядок и координаты Patrol, Attack и AggressiveMove и точный состав. Антипример: замена Attack на Move обнаружена мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_patrol_point_order_and_coordinates_preserved` | runtime; маршрут и отправка | разобран: после подхода четыре точки патруля сохраняют порядок и координаты, состав не меняется. Антипример: обратный проход очереди обнаружен мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_post_dispatch_route_reported_via_cache` | runtime; маршрут и отправка | разобран: проверены сохранение двух точек в cache после dispatch и чтение ещё доступного live route. Дополнительный тест test_post_dispatch_baseline_cache_reports_without_live_route доказывает доступ к cache при отсутствии live route, если исходный маршрут взят из baseline: при удалении cache маршрут пуст. Для исчезновения ранее наблюдавшегося live route эта проверка не обещает cache fallback. Мутации удаления cache и fallback обнаружены |
| `tests/test_factory_route.py::FactoryRouteTests::test_route_change_one_tick_before_dispatch` | runtime; маршрут и отправка | разобран: для v84 маршрут меняется после подхода и за тик до отправки; новые точки и порядок проверяются на фактически выданных командах. Антипример: повторное использование устаревшего кэша обнаружено мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_route_point_removed_before_dispatch` | runtime; маршрут и отправка | разобран: удалённая точка 300 не выдаётся, точки 100 и 200 и состав сохранены после подхода. Антипример: использование устаревшего маршрута обнаружено мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_sequence_one_group_formmove_then_route` | runtime; маршрут и отправка | разобран: mock получает ровно один групповой Move к rally и два Patrol; в v84 Move относится к подходу и маршрут ждёт прибытия. Антипример: дублирование Patrol обнаружено мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_sim_queue_empty_but_ui_observation_has_route_dispatches` | runtime; маршрут и отправка | разобран: при пустой sim-очереди свежий UI-маршрут позволяет отправку после наблюдаемого подхода; проверены две точки и состав. Антипример: игнорирование UI обнаружено мутацией; mock не подтверждает поведение UI в игре |
| `tests/test_factory_route.py::FactoryRouteTests::test_stale_ui_observation_not_used` | runtime; маршрут и отправка | разобран: устаревший UI-маршрут не используется, при доступном свежем baseline берутся его точки; состав и типы сохранены. Антипример: принятие устаревшего UI обнаружено мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_two_squads_route_change_between_dispatches` | runtime; маршрут и отправка | разобран: первый сквад получает точки 100/110, второй 200/210; первому не выдаются новые команды и не очищается очередь. В окно подхода второго искусственно возвращена копия старого кэша; приоритет старого кэша обнаружен мутацией |
| `tests/test_factory_route.py::FactoryRouteTests::test_unsupported_command_type_skipped_not_converted` | runtime; маршрут и отправка | разобран: неподдерживаемый тип 15 с target и без него пропускается, две допустимые точки и состав сохраняются. Антипример: преобразование type 15 в Move обнаружено мутацией |
| `tests/test_manual_order_safety.py::NativeFormationDispatchTests::test_destination_stays_inside_playable_area_near_corner` | runtime; состав, формация и ручные действия | разобран: v82 выбирает допустимую точку рядом; v84 ждёт, если расчётный радиус точного rally пересекает границу, и продолжает при безопасном rally. Мутация отказа учитывать радиус обнаружена; реальная формация не моделируется |
| `tests/test_manual_order_safety.py::NativeFormationDispatchTests::test_dispatch_uses_one_group_issueformmove_to_rally` | runtime; состав, формация и ручные действия | разобран: в mock оба участника получают один Move к rally; в v84 это подход, после которого отправка ждёт наблюдаемого прибытия. Антипример: ограничение batch до одного обнаружено мутацией |
| `tests/test_manual_order_safety.py::NativeFormationDispatchTests::test_formation_destinations_are_reserved_and_scale_with_blueprint` | runtime; состав, формация и ручные действия | разобран: v82 использует различные точки, v84 повторно использует точный rally и не командует уже отправленным. Отдельный v84 mock `test_larger_blueprint_radius_blocks_near_edge_until_room_is_available` проверяет влияние габарита на расчётный радиус и восстановление после расширения границы; игнорирование размеров обнаружено мутацией. Прежнее название не означает резервирование отдельных точек в v84; межгрупповые claims проверяются отдельно |
| `tests/test_manual_order_safety.py::NativeFormationDispatchTests::test_group_composition_matches_template` | runtime; состав, формация и ручные действия | разобран: состав из двух участников проверен на каждом вызове и выведен из буфера после отправки. Сверхквотные и иные типы отдельно проверены в `tests/test_v84_approach_quota_safety.py`; мутация снятия лимита выбора обнаружена этим тестом |
| `tests/test_manual_order_safety.py::NativeFormationDispatchTests::test_patrol_queued_after_formmove_with_route_coordinates` | runtime; состав, формация и ручные действия | разобран: после Move к rally проверены координаты и порядок команд маршрута, полный состав и отсутствие преждевременной отправки v84. Замена Patrol на Move обнаружена мутацией |
| `tests/test_manual_order_safety.py::NativeFormationDispatchTests::test_units_held_until_squad_complete` | runtime; состав, формация и ручные действия | разобран: один готовый юнит не отправляется до полного состава; новый участник в v84 может подходить к rally, после наблюдаемого прибытия маршрут выдаётся полному составу. Мутация снятия проверки состава обнаружена |
| `tests/test_native_route_recovery.py::ProductionReadinessTests::test_unknown_queue_release_stops_orders_without_touching_player_command` | runtime; производство и ручная команда | разобран: тот же импортированный тест, что в test_production_without_route. При завершённых и учтённых handle v84 заказывает ровно одну замену не перезаписывая ручную команду. В отдельном `test_foreign_release_waits_for_confirmed_handle_before_replacement` восполнение запрещено при незавершённом handle; мутация раннего разблокирования обнаружена |
| `tests/test_native_route_recovery.py::NativeRouteRecoveryTests::test_a_unit_in_its_slot_stays_counted` | runtime; маршрут и прибытие | разобран: в v84 подходящий участник считается прибывшим только после наблюдения окончания выданного Move; небольшое смещение сохраняет счёт, неполный состав не отправляется. Мутация преждевременного учёта обнаружена |
| `tests/test_native_route_recovery.py::NativeRouteRecoveryTests::test_arrival_is_latched_once_the_unit_is_on_its_slot` | runtime; маршрут и прибытие | разобран: в v84 один участник прибывает раньше второго и после небольшого смещения остаётся учтённым без повторных команд. Прибытие не гарантируется навсегда: отдельный test_severely_displaced_arrived_member_is_released_not_redirected проверяет освобождение при сильном смещении. Мутации слишком строгого и отсутствующего порога обнаружены |
| `tests/test_native_route_recovery.py::NativeRouteRecoveryTests::test_squad_dispatches_along_native_route_without_editor_route` | runtime; маршрут и прибытие | разобран: mock содержит одинаковые native Patrol в живой очереди фабрики и очередях участников; приоритет фактически у очереди фабрики. v84 ждёт наблюдаемого прибытия перед отправкой, затем сохраняет первую точку rally и координаты остальных. Удаление первой точки обнаружено мутацией; реальный маршрут не подтверждён |
| `tests/test_playtest06.py::NativeRallyTests::test_congested_units_are_held_not_individually_moved` | runtime; жизненный цикл и отправка | разобран: два рядом стоящих участника в mock получают групповой Move, в v84 затем ожидается прибытие и маршрут. Мутация разбиения на одиночные команды обнаружена; реальную пробку тест не моделирует |
| `tests/test_playtest07.py::SimplifiedAssemblyTests::test_each_plan_can_use_own_route` | runtime; жизненный цикл и отправка | разобран: после подхода выбран маршрут плана, а не общий. Мутация игнорирования route плана обнаружена |
| `tests/test_playtest07.py::SimplifiedAssemblyTests::test_power_running_factory_then_route_auto_starts_without_pause` | runtime; жизненный цикл и отправка | разобран: работающая фабрика остаётся незапаузенной, после наблюдаемого подхода оба участника получают маршрут; mock не доказывает игровой UI |
| `tests/test_playtest07.py::SimplifiedAssemblyTests::test_service_numeric_registry_publishes_catalogue_and_visible_error_on_failure` | runtime; жизненный цикл и отправка | разобран: каталог числового реестра публикуется; ошибка явно инъецируется в Snapshot, потому что v84 защищает некоторые GetBlueprint. Мутация подавления status_unavailable обнаружена |
| `tests/test_playtest_package.py::PlaytestPackageTests::test_archive_matches_sources_and_contains_only_playtest_mod` | архив v82 против подставленного runtime v84 | разобран: архив v82 побайтно сравнивается с временной копией исходного v82 до подстановки, а не с v84. Изменение скопированного исходника обнаружено; это не тест архива v84 |
| `tests/test_playtest_runtime.py::PlaytestRuntimeTests::test_existing_rally_relocation_preserves_old_unit_orders` | runtime; жизненный цикл и отправка | разобран: старый подход или пустая held-очередь сохраняются при переносе rally, участник освобождается без новых команд/clear. Мутация очистки старой очереди обнаружена |
| `tests/test_playtest_runtime.py::PlaytestRuntimeTests::test_fault_in_one_group_does_not_stop_other` | runtime; жизненный цикл и отправка | разобран: потеря первой фабрики фиксирует ошибку первой группы, вторая после mock-прибытия отправляет полный состав. Мутация прекращения runtime tick на ошибке другой группы обнаружена |
| `tests/test_playtest_runtime.py::PlaytestRuntimeTests::test_full_cycle_two_batches_no_reclaim_or_repeat_changes` | runtime; жизненный цикл и отправка | разобран: две партии отправляются после прибытия; очереди и состав первой не трогаются последующими Move/Patrol или clear, фабрика не изменяется. Мутация сохранения отправленных записей в буфере обнаружена |
| `tests/test_playtest_runtime.py::PlaytestRuntimeTests::test_incomplete_batch_waits` | runtime; жизненный цикл и отправка | разобран: участник может получать Move на подход, однако после его наблюдаемого прибытия неполный сквад не отправляется. Мутация пропуска проверки состава обнаружена |
| `tests/test_playtest_runtime.py::PlaytestRuntimeTests::test_native_partial_error_never_retried` | runtime; жизненный цикл и отправка | разобран: после mock-прибытия Patrol намеренно выбрасывает ошибку, группы fault и удаление выбранных участников подтверждены; счётчик попыток и список команд/очисток не растут при последующих тиках. Мутация игнорирования ошибки обнаружена |
| `tests/test_playtest_runtime.py::PlaytestRuntimeTests::test_release_and_replacement_without_stopping_factory` | runtime; жизненный цикл и отправка | разобран: обычное освобождение не чистит и не заменяет старую очередь, ручной приказ после него не меняется; два заменяющих участника отправляются полным составом. Мутация очистки при release обнаружена |
| `tests/test_production_without_route.py::ProductionReadinessTests::test_unknown_queue_release_stops_orders_without_touching_player_command` | runtime; производство и ручная команда | разобран: v82 продолжает блокировать, v84 после известных завершённых handle восполняет ровно один deficit и не изменяет ручной приказ. Зависимый v84 mock удерживает блокировку до подтверждения handle; nil/zero/error остаются отдельной неизвестностью |
| `tests/test_recovery_diagnostics.py::OccupancyDiagnosticsTests::test_bounded_sample_does_not_command_obstacle` | runtime; диагностика препятствия | разобран: собственное строение по-прежнему блокирует в обоих runtime, очередь и команды не меняются; диагностика остаётся ограниченной и повторяется после интервала. Старый PSG_OCCUPANCY заменён на v84 approach_wait; снятие блокировки строения обнаружено мутацией |

## Разбор первой ошибки маршрутных тестов (19 строк)

При повторном прогоне все 19 строк `test_factory_route.py` впервые падают на
`g.sent == 1`: фактически `0`. Это происходит **до** проверок маршрута. В
старом mock ожидалась отправка в тот же тик; v84 сначала запрашивает подход и
ожидает наблюдаемого прибытия. В тестах ниже `drive()` искусственно меняет
позицию; проверки не подтверждают прибытие в FAF. Оригинальные тесты не менялись.
Названия ниже относятся к `tests/test_v84_audit_followup.py` (A) и
`tests/test_v84_route_observer_progress.py` (O). Сопоставление описывает именно
указанное покрытие, а не полную эквивалентность исходного сценария.

| Исходный сценарий (`test_factory_route.py`) | Повтор после моделируемого прибытия / остаётся |
|---|---|
| `test_aggressive_move_dispatched_as_formaggressivemove` | A `test_route_types_positions_and_order_after_actual_approach`, вариант AggressiveMove |
| `test_attack_ground_command_dispatched_as_formattack` | A `test_route_types_positions_and_order_after_actual_approach`, Attack |
| `test_cache_does_not_override_deleted_route` | A `test_cache_cannot_override_deleted_route` |
| `test_cache_does_not_override_fresh_factory_route` | A `test_next_batch_uses_current_route_and_never_redirects_previous` |
| `test_dispatched_squad_orders_not_redirected` | A `test_next_batch_uses_current_route_and_never_redirects_previous`; O `test_new_ui_observation_does_not_redirect_a_sent_batch` |
| `test_entity_targeted_attack_skipped_not_converted` | A `test_route_types_positions_and_order_after_actual_approach`, вариант entity target |
| `test_factory_queue_unreadable_falls_through_to_baseline` | A `test_unreadable_factory_and_stale_ui_fall_back_to_unit_baseline`; свежесть baseline ограничена |
| `test_first_patrol_point_at_rally_preserved` | A `test_route_types_positions_and_order_after_actual_approach`, вариант с rally |
| `test_full_deletion_all_sources_empty_squad_waits` | A `test_deleted_route_stale_ui_after_first_dispatch` |
| `test_mixed_route_preserves_order_and_types` | A `test_route_types_positions_and_order_after_actual_approach`, смешанный маршрут |
| `test_patrol_point_order_and_coordinates_preserved` | A `test_route_types_positions_and_order_after_actual_approach`, четыре patrol; O `test_updated_observation_during_approach_dispatches_latest_route` проверяет x/y/z |
| `test_post_dispatch_route_reported_via_cache` | O `test_live_sim_route_remains_reported_after_dispatch_then_clear_is_not_resurrected`: пока sim-очередь непуста, отчёт содержит маршрут; после её очистки старая запись не восстанавливается. Исходный тест не доказывал использование именно cache |
| `test_route_change_one_tick_before_dispatch` | A `test_change_or_remove_waypoint_during_approach` |
| `test_route_point_removed_before_dispatch` | A `test_change_or_remove_waypoint_during_approach` |
| `test_sequence_one_group_formmove_then_route` | A `test_route_types_positions_and_order_after_actual_approach`: одна партия в этом mock; единство для всех партий не обещается |
| `test_sim_queue_empty_but_ui_observation_has_route_dispatches` | A `test_fresh_ui_route_used_when_sim_queue_has_no_route`; O `test_updated_observation_during_approach_dispatches_latest_route` использует валидируемый Action |
| `test_stale_ui_observation_not_used` | A `test_unreadable_factory_and_stale_ui_fall_back_to_unit_baseline`; только при свежем baseline |
| `test_two_squads_route_change_between_dispatches` | A `test_next_batch_uses_current_route_and_never_redirects_previous` |
| `test_unsupported_command_type_skipped_not_converted` | A `test_route_types_positions_and_order_after_actual_approach`, Guard/Stop и неизвестная команда |

## Первые ошибки проверок геометрии (16 строк)

В этих результатах ошибка Lua может содержать составное `assert`: она не
показывает, какая именно его часть неверна. Поэтому это разбор первого места
сбоя и сопоставление с независимыми mock, **не** заключение, что все опасные
сценарии закрыты. Старые тесты сохранены. A — `tests/test_v84_audit_followup.py`,
R — `tests/test_rally_assembly_v84.py`.

| Сценарий (`test_factory_exit_staging.py`) | Первое не выполненное утверждение | Анализ и покрытие |
|---|---|---|
| `test_air_squad_does_not_treat_mobile_ground_as_solid_occupancy` | `sent==1` вместе с очередью постороннего | A `test_air_ground_structure_separation` проверяет подход и наблюдаемое mock-прибытие одного воздушного; полный путь двух ещё требует отдельной проверки. |
| `test_all_units_checked_with_bounded_work_over_multiple_ticks` | на tick 50 `sent==1` и `pathCalls==20` | A `test_departed_members_path_checked_each_once_in_batches` и `test_100_members_progress_batches_and_dispatch`; тайминг и размер партии другие. |
| `test_changed_member_invalidates_partial_path_checks` | на tick 40 `sent==1` и `pathCalls==13` | A `test_stage_checked_member_moves_after_issued` проверяет перемещение после выдачи и прогресс, но не идентичный сдвиг до завершения проверки. |
| `test_current_scenario_rectangle_and_physical_map_intersection` | после расширения ожидается `sent==1` у края 48,48 | A `test_current_playable_area_precedence_then_recovery`: ожидание около края и прогресс к 40,40; радиус эвристический. |
| `test_dispatch_finds_clear_intermediate_point_near_rally` | `sent==1` и ровно два запроса | Поиск боковой точки противоречит прямому rally; A `test_occupied_blocker_waits_then_nil_empty_allows_progress` сохраняет защиту постороннего и прогресс после очистки. |
| `test_dispatch_remains_local_after_expansion` | `sent==1` и расстояние до rally | Первая отправка без моделирования прибытия; прямой целевой rally покрыт R `test_remote_guard_moves_to_player_rally_before_direct_route`, не идентичные границы. |
| `test_dispatch_stays_near_rally_at_initial_and_expanded_boundaries` | `sent==1` и наличие target | Ожидание немедленной отправки; R `test_estimated_radius_must_fit_bounds_for_approach_and_dispatch` и A `test_current_playable_area_precedence_then_recovery` проверяют части ограничений, физический проход не доказан. |
| `test_full_squad_waits_if_destination_occupied` | `sent==0`, две единицы и ровно 25 запросов | Число 25 относится к прежнему поиску; A `test_occupied_blocker_waits_then_nil_empty_allows_progress` проверяет запрос, отсутствие команды и последующий прогресс. |
| `test_incomplete_units_move_once_and_wait_for_arrival` | счётчик `dispatchCalls` ожидает 1, получено 0 | A `test_incomplete_then_complete_no_reissue` проверяет отдельный подход, ожидание и отправку; старый фильтр считал групповые вызовы по-разному. |
| `test_native_path_probe_cannot_mutate_saved_or_issued_destination` | `sent==1` и координаты первого вызова | A `test_mutating_path_argument_does_not_move_saved_rally`: для одного участника сохранены цель и прогресс; прогон с 20 отдельными изменяющими аргумент участниками ещё нужен. |
| `test_one_hundred_light_units_can_dispatch_when_area_is_clear` | `sent==1` и нет fault | A `test_100_members_progress_batches_and_dispatch` моделирует прибытие 13 порций и реальную выдачу маршрута; одна общая formation-команда не гарантируется. |
| `test_other_runtimes_reserve_separate_destinations` | обе группы одновременно имеют `stage` | Старое требование отдельных боковых целей несовместимо с прямым rally; R содержит проверки ожидания конкурирующей группы. Безопасная координация нескольких партий остаётся блокером. |
| `test_stage_targets_producer_neighborhood_even_with_distant_root_rally` | цель возле Guard вместо удалённого rally | Прямо противоречит цели v84; R `test_remote_guard_moves_to_player_rally_before_direct_route` проверяет путь к rally и последующую отправку. |
| `test_twenty_units_progress_when_one_checked_unit_is_pushed_aside` | на tick 50 `sent==1` и `pathCalls==21` | A `test_stage_checked_member_moves_after_issued` покрывает смещение после issuance; до issuance и старое точное число повторных проверок остаются открытыми. |
| `test_unknown_or_errored_path_never_issues_orders` | после восстановления path API на tick 90 ожидается `sent==1` | A `test_path_unavailable_and_recovery` проверяет nil/ошибку/false, запрет команды и последующий подход и mock-прибытие. |
| `test_unreachable_candidate_advances_to_another_without_ordering_it` | `sent==1` и два path probe | Перебор боковых целей больше не является контрактом; A `test_path_unavailable_and_recovery` проверяет отказ при недостижимом rally и прогресс после исправления API. |

## Обнаруженное расхождение: пустой UI-образец

В `3584f10` `ObserveNativeRoute` возвращался при любой пустой route до записи
наблюдения. Поэтому проверка `test_fresh_empty_ui_observation_blocks_inherited_old_route`
с ручной записью `g.nativeObservation` не проверяла реальный путь данных. В mock
новый пустой образец после непустого оставлял прежний маршрут активным в течение
окна свежести. Изменён **только experimental runtime**: валидный более новый
`status=empty` сохраняется и до истечения свежести запрещает fallback к старому UI
маршруту и baseline; непустой маршрут sim остаётся приоритетным. `unavailable`,
`unsupported`, невалидные данные и отброшенные entity-команды сами по себе не
превращаются обработчиком в пустой образец. Отдельно проверено, что фактический
`route_diagnostics.CaptureFactory` возвращает `empty`, когда в UI очереди только
Build, и что этот результат доходит до обработчика.

**Ограничение:** CaptureFactory также возвращает `empty`, если все команды
неподдерживаемые; пустой UI read может означать временно скрытую очередь, а не
ручное удаление маршрута. Следовательно, политика сознательно предпочитает
ожидание потенциально устаревшей отправке и способна затормозить сборку (включая
исторический сценарий 28269236). Новая непустая выборка восстанавливает прогресс
в mock. Это не доказывает надёжную детекцию удаления, поведение игры или частоту
ложных ожиданий; нужна диагностика и игровая проверка. Автоматическое стирание
сохранённых команд фабрики не выполняется.

## Новое падение после консервативного Patrol

`test_playtest_runtime.py::PlaytestRuntimeTests::test_stock_exit_is_never_touched_before_the_unit_leaves`
первоначально подтверждает отсутствие команд при прикреплении и на площадке.
Затем тест заменяет наблюдавшуюся очередь на несоответствующий baseline
`{commandType=16}` и ожидает ровно один `IssueClearCommands`. Теперь юнит с
необъяснимым Patrol освобождается, поэтому очисток ноль. Это намеренное
изменение ожидания: по queue одному нельзя доказать, что новая команда пришла
от фабрики, а не игрока. `tests/test_v84_manual_patrol.py` дополнительно
проверяет, что изменённый Patrol сохраняется, и что совпадающий набор
унаследованных команд может вращаться; в реальной игре валидность ID и полнота
первого снимка не доказаны. Важное ограничение: если фабрика действительно
меняет наследованную очередь, новое правило может освободить юнит и задержать
сквад. Сценарий выхода без вмешательства по-прежнему покрывается существующими
test_stock... до места падения и специализированными тестами v84; сам старый
тест адаптирован к обеим политикам и не переименован: дополнительно проверяет
тождество очереди и отсутствие clear на площадке и при прикреплении. Мутация
разрешения захвата прикреплённого юнита обнаружена. Это не реализует отдельный
opt-in для существующего exit-nudge; тот остаётся открытым несоответствием.

## Следующие шаги

- Для каждой строки найти первое не выполненное утверждение и минимальную
  воспроизводимую причину; выделить защитные негативные регрессии и повторить
  позитивный сценарий с моделируемым прибытием, а не только возвратом команды.
- Дополнительно подставить весь overlay и проверить состав/зависимости отдельно:
  этот запуск намеренно сопоставим с прежним runtime-only экспериментом.
- Реальные callbacks, прохождение, визуальное построение и ручной Stop требуют
  исследования и игровых испытаний. Выпуск остаётся заблокированным.

## Ещё два исторических метаданных/архивных результата full-overlay

- `tests/test_playtest_package.py::PlaytestPackageTests::test_public_metadata_identifies_author_and_describes_gameplay` проверяет метаданные v82 в исходной временной базе, а не metadata v84; отдельный preflight проверяет UID/version overlay.
- `tests/test_rally_assembly_v83.py::RallyAssemblyTests::test_archive_other_files_match_v82_baseline` побайтно сравнивает неизменённые fallback-файлы архива v83 с исходной временной базой v82. Повреждение `lua/service.lua` в этой копии обнаружено тестом.

Оба теста относятся к историческим архивам, не к будущему архиву v84.
