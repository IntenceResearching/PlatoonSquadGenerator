# Отчёт «что выяснено» по логу game_28268836

Дата: 2026-12-13. Ветка `arena/495e8178-platoonsquadgenerator`.

## 1. Состояние репозитория и окружения

- Локальный git-указатель был отстающим: HEAD `877f20f` (merge PR #17), удалённая ветка — `5df9931` (v37). Указатель выровнен на `origin/arena/495e8178-platoonsquadgenerator` (`5df9931`).
- Рабочее дерево совпадает с `5df9931` байт в байт: 191 файл в коммите, 0 расхождений по хеш-объектам, 0 лишних untracked-файлов. После `git reset --mixed` дерево чистое.
- `5df9931` = «probe: diagnostic module for group formation semantics (v37)»; предыдущие: `0cb1025` (research), `6613f61` (v36).
- `.venv` пересоздан (`python3 -m venv .venv`; системный pip — PEP 668); `lupa 2.8` установлена. Юнит-тесты после установки lupa **не перезапускались** (до установки: FAILED errors=36, layout OK 10/10 релизов).

## 2. Версия и uid

- `releases/PlatoonSquadGenerator-37.zip` → `mod_info.lua`: uid = `platoon_squad_generator_37`, version = 37.
- В логе игры (стр. ~1737): `v37 (platoon_squad_generator_36)` — version=37, но uid=`..._36`.
- Вывод: у пользователя в игре стоит копия с version=37 и старым uid `_36`, либо другой zip. **Не доказано, что установлен наш zip v37.**

## 3. Проба (probe)

- `PSG_PROBE` в логе = 0. Модуль пробы в игре **не запускался ни разу**.
- Эксперимент по `IsCommandDone` для групповой `IssueFormMove` остаётся невыполненным.

## 4. Работа мода в штатном режиме — события

| Событие | Кол-во |
|---|---|
| start | 42 |
| squad_taken_over | 41 |
| collected_waiting_exit | 41 |
| baseline_observed | 41 |
| ready_at_native_rally | 39 |
| squad_unit_in_position | 38 |
| external_queue_released | 20 |
| native_route_accepted | 17 |
| production_request | 7 |
| squad_slot_reissued | 6 |
| production_unblocked | 6 |
| squad_slot_accepted | 1 |
| **native_rally_adopted** | **0** |
| **rally_changed** | **0** |
| **factory_rally_set** | **0** |
| **fault=** | **0** |

- Отправлен ровно **один** батч: `submitted_batch=1 units=20 template=1`.
- Готовность росла: `bel0307:0/8→8/8`, `bel0308:0/6→6/6`, `del0204:0/6→5/6`, затем `submitted_batch=1 units=20`; после — `ready` сбросился до `bel0307:1/8`.
- Радиус во всех ready-строках = `22.627416610718`.

## 5. UI-действия пользователя

- `action=focus` × 36, `plans_save` × 1, `power` × 1, `production_disable` × 1, `production_enable` × 2.
- **`action=rally` отсутствует.** Пользователь не задавал модовый rally через UI в этой сессии.

## 6. Геометрия слотов (LogGeometry)

- `SLOT_SPACING_M=8`, `SLOT_TOLERANCE_M=3`, `SLOT_GRID_COLS=5` (runtime.lua).
- Во всех geometry-строках: `layout=grid cols=5 gap=8 gap_exact=true`.
- `extent`: `0x0` ×28, `8x0`, `16x0` ×2, `24x0`, `32x0` ×5, `32x8` ×5, `32x16` ×3, `32x24` ×4.
- `radius`: `0` (n=0/1), `8`, `16`, `17.888544082642`, `22.627416610718`.
- Контракт `gap_exact=true` подтверждён для всех ненулевых размеров.

## 7. Фактические позиции юнитов в фазе rally

- 30 юнитов «осели» (позиция стабильна < 0.5 м между соседними сэмплами).
- x: 120.68 … 160.24; z: 125.69 … 149.45.
- Кластеры x (округл. до 1 м): 121, 122, 124, 129, 136, 137, 138, 144, 145, 152, 153, 155, 160.
- Кластеры z: 126, 128, 133, 134, 135, 138, 140, 141, 142, 149.
- Расстояние ближайшего соседа (NN): min 0.0 м, median 0.7 м, max 8.0 м.
- Пар ближе 3 м: 22; ближе 4 м: 22.
- Отклонение от ближайшего узла сетки 8 м: median 5.17 м; > 3.0 м — 27 из 30.

## 8. Мобильная фабрика (entity=3)

- Двигается: путь 137.00,128.24 → … → 198.49,87.87 (24 зафиксированные позиции).
- `near_rally`: false → true на tick 1247.
- Фазы: exit 104, factory 66, rally 139.
- Очередь фабрики: **155 записей, все type=7 (BuildFactory)**. Type=4 (FormMove), type=18 (FormPatrol) и прочие — отсутствуют.
- `producer=3`, `count` до 8, `truncated=true` при переполнении.
- Модовый rally (`IssueFactoryRallyPoint` через `action=='rally'`, runtime.lua:1651) **не вызывался** — нет `action=rally` и нет `factory_rally_set`.
- Adoption-ветка (runtime.lua:841–856: `g.root:GetRallyPoint()`, 3 сэмпла, порог 1 м) **не сработала** — `native_rally_adopted=0`.

## 9. FAF API (установлено по исходникам FAForever/fa)

- `GetRallyPoint()` — `engine/Sim/Unit.lua:262`.
- `IssueFactoryRallyPoint` — `engine/Sim.lua`; `IssueToUnitFactoryRallyPoint` — `lua/SimHooks.lua:221`.
- `SetRallyPoint` — только в `lua/sim/FactoryBuilderManager.lua` и `lua/aibrains/campaign-ai.lua`.
- Fatboy `XEB2402` (`units/XEB2402/XEB2402_Script.lua`): `GetRallyPoint()` используется **только для спутника** (стр. 101 `IssueToUnitMove(satellite, self:GetRallyPoint())`).
- `FactoryUnit.lua`: `CalculateRollOffPoint` (:317–358) читает rally фабрики/guarded unit; guarded-focus :336.
- `lua/ui/game/rallypoint.lua`: фильтрует выборку по `categories.STRUCTURE * categories.FACTORY`, показывает последнюю команду в очереди как маркер rally. **Мобильная фабрика (не STRUCTURE) в этот фильтр не попадает.**
- `FactoryBuilderManager.lua`: есть поток `RallyPointMonitor`, хранит `self.RallyPoint`.

## 10. Нерешённые вопросы (без вывода)

- Почему у пользователя uid `_36` при version=37 — не установлено.
- Как пользователь задавал модовый rally, если `action=rally` в UI-логе нет — не установлено.
- Почему модовые юниты ехали к первой rally-точке при движущейся фабрике — причина не установлена (adoption не сработала; модовый rally не вызывался).
- Проверка `IsCommandDone` для групповой `IssueFormMove` — не проведена (проба не запускалась).
