# Контекст для следующего агента: v154 и что осталось

Дата: 2026-12-27. Ветка `arena/d586f8f3-platoonsquadgenerator` (база `c1be6f0`,
это merge PR #69 с v153). Последняя сборка:
`releases/PlatoonSquadGenerator-154.zip` (276 969 байт), упаковщик
`tools/package_rally154_experiment.py`. Разбор — `experiments/rally-154/NOTES.md`,
отчёт — `docs/evidence/version-154-merge.md`.

**Важно:** в игре **не запускалось ничего из v139…v154**. Всё, что ниже, —
модельные проверки и чтение файлов, не игровые наблюдения.

## Что сделано в v154

| Пункт | Как закрыт | Где |
| --- | --- | --- |
| Два ближайших отряда (§11.1) | `Module.Leads` (расстояние до центра, при равенстве меньший номер, непроходящий отряд пропускается) + `Module.Merge` | `lua/experimental.lua` |
| Запись слияния | `{lead, squads, distance, state, since}`, `state` = `merging`/`led` | `Module.Merge` |
| Отказы | `lead`, `stack`, `same`, `squads` — целиком, с причиной в логе | `Module.Merge`, `Module.MergeIndex` |
| Конец слияния | `dead`, `manual`, `disabled`, `unreachable` | `Module.Split`, `Methods:ExperimentalMergeTick` |
| Формация (§11.2) | `wide`/`column` → `AttackFormation`/`GrowthFormation`, по умолчанию широкий фронт, через план в приказ | `Module.Formation`, `Module.Plan`, `Methods:ExperimentalWaveTick` |
| Кнопки | `experimental_merge`, `experimental_split`, `experimental_formation` с ревизией | `lua/ui.lua`, `lua/runtime.lua` |
| Волна | ведомые отряды первыми (`merged`), формация в подписи волны — смена переиздаёт приказ | `Methods:WaveSquads`, `experimentalWaveSignature` |

Попутная правка: `Module.Leads` брал центр только из `center`, а строка реестра
несёт `position`; без этого слияние не находило ни одного отряда.

## Правила владельца, которые нельзя терять

- В созданной игроком зоне **idle** экспериментал забирается в бой и ждёт отряды;
  опознание — **idle ИЛИ в области**.
- **Пока экспериментал не опознан точно — отряды не резервируются**
  (`no_experimental`); нет готовых отрядов — `no_squads`.
- Забор 1…5 (авто **2**), эксперименталов **до трёх**, «массированная атака» — три
  экспериментала и пять отрядов **всего**, одной формацией.
- Формация — тот же выбор, что у обычного отряда, стандарт — **широкий фронт**
  («никогда колонна» владелец смягчил до «по базе»).
- Регистрация экспериментала — **действие игрока** (кнопка), не автозахват.
- Документация и отчёты по-русски, без `ledger`/`tick`; подсказки мода ru/en без
  номеров версий и тестовых партий; архив — только ссылкой в репозитории.
- Слово `preset` в коде и UI запрещено (владелец отверг «пресеты формации»).

## Что осталось

1. **Выбор конкретного экспериментала** из списка в панели: сейчас кнопка берёт
   первого опознанного по возрастанию id.
2. **Полный поюнитный проход §4** при выборе отряда для слияния: сейчас только
   «есть свой маршрут и нет `trajectoryUnfit`».
3. **Игровая проверка** чек-листа v153 и v154 (оба в `TODO.md`): зона, счётчик,
   один приказ, слияние двух ближайших, отказ `stack`, раскол по `dead`, смена
   формации в следующем приказе.
4. Не реализован лог `experimental_above_plan` из `TRAJECTORY.md` §11.4 (открыт с
   v152).

## Грабли этого круга (не повторять)

- **Стенд подменяет модель заглушкой.** В `tests/v127_fixture.py` и
  `test_playtest_runtime.py` `runtime.lua` грузится без `__active_mods` и без
  глобала `PSGExperimental<версия>`, поэтому работает усечённая таблица: действия
  вроде `experimental_merge` отвечают отказом, а `ExperimentalQualified()` пуст
  даже при заполненном реестре. Поведенческий тест требует выставить глобал **до**
  загрузки `runtime.lua` и дать стенду `__active_mods` с uid мода.
- **`PSGComposition<N>` фатален.** `runtime.lua` читает
  `rawget(_G,'PSGComposition<N>')`, где `N` — версия мода; стенды публикуют имя по
  номеру из `mod_info.lua`. Забыли поднять номер — сотни ошибок
  `PSG composition unavailable`. `PSGTrajectory*`/`PSGHeavy*`/`PSGExperimental*`
  деградируют молча, композиция — нет.
- **Тексты ховеров считаются по кнопкам.** Каждая `Button(parent,'key'…)` требует и
  заголовок `key`, и тело `tip_key` в обоих языках — даже если подпись меняется в
  рендере.
- **lupa:** `unpack_returned_tuples=True` разворачивает Lua-мультизначение в
  несколько Python-значений, поэтому `record, reason = Model.Merge(...)` падает на
  успехе; в тестах модель зовут через Lua-обёртку, возвращающую таблицу. Python
  dict как аргумент Lua-функции становится **userdata**, а не таблицей — строить
  таблицы надо в Lua или через `lua.table_from`.
- Упаковщики пишут в режиме `'x'` → `rm -f releases/…zip` перед пересборкой.
- `tools/check_repository_layout.py` держит `PRESERVE_THROUGH = 83`; старые сборки
  не удалять.

## Как проверять

```bash
/tmp/venv/bin/pip install lupa          # если venv пропал
PYTHONPATH=tests /tmp/venv/bin/python -m unittest tests.test_v154_merge
PYTHONPATH=tests /tmp/venv/bin/python -m unittest tests.test_v154_package tests.test_v154_regression
/tmp/venv/bin/python tools/run_checks.py full
```

Последний полный прогон (v154): **9610 ok, 269 skipped, 4 ожидаемых, 0 broken**, 806 с.
Наборы v153 — 36/31/452 на коде v154.

## Открытые вопросы «в игре»

- Приходят ли `RULEUMT_*` для эксперименталов (открыто с v150).
- Отвечает ли `IsIdleState` так, как ждёт правило опознания.
- Наблюдается ли `GetListOfUnits` в симуляции мода; при отказе скан уходит на
  `GetUnitsInRect` и пишет `source=rect`.
- Учитывает ли `AttackFormation` габарит экспериментала (открыто с v152).
- Переживает ли слитый фронт воду и мосты; ширина строя (`Radius=0`) в проверке
  проходимости не участвует.
