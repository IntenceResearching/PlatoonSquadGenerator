# Отчёт о работе: v107 → v111 (2026-12-19)

Отчёт по сессии: что просили, что нашли, что выпущено, чем проверено и что осталось.
Всё, на что ссылается отчёт, лежит в этом же репозитории.

---

## 1. Короткое резюме

| | |
| --- | --- |
| Выпущено сборок | **5** (v107, v108, v109, v110, v111) |
| Главные находки | `type()` родной функции = `cfunction` (v110); игра на **Lua 5.0**, где нет `math.huge` (v111) |
| Текущая сборка | **v111** — `releases/PlatoonSquadGenerator-111.zip`, UID `platoon_squad_generator_111` |
| Скачать v111 | https://github.com/IntenceResearching/PlatoonSquadGenerator/raw/d6cdbc8/releases/PlatoonSquadGenerator-111.zip |
| Тесты | **1315 OK** (полный `unittest discover`), включая 10 новых тестов v111 |
| Документы | `docs/ENGINE-RULES.md` (32 правила E, 6 M, 7 O), `AGENTS.md`, `docs/evidence/version-11x-*.md` |
| Открыто | native-прогон v111; реальный источник лага; save/load и multiplayer |

---

## 2. Что просили и что сделано

### 2.1 Почему `cfunction` не починили в v107–v109
Найдено в разборе v105, но правка ждала три сборки. Причина — процессная: кандидат был
замечен локально и оставлен в `/tmp`, а не в следующей сборке. Записано правилом в `TODO.md`
и `docs/ENGINE-RULES.md` (M-3, «кандидат не живёт в `/tmp`»).

### 2.2 Документ по квиркам движка
`docs/ENGINE-RULES.md` — первичный документ репозитория (помечено в `AGENTS.md`).
Для каждого пункта: где замечено (лог и/или `файл:строка`), чем проверено, сколько
наблюдений совпало, достоверность A/B/C. Плюс методические правила M и открытые вопросы O,
которые нельзя выдавать за правила.

### 2.3 Почему «Low Commander Upgrades Costs» выглядел выключенным
Ответ (правило E-31, вопрос O-7): **PSG не может влиять на цену апгрейдов ACU.**
- в пакете PSG нет `hook/lua/system/Blueprints.lua`, нет `ModBlueprints` и записей в `Blueprints`/`Enhancements`;
- лог `game_28292578` показывает, что мод цен **загрузился**: `Blueprints Loading: modded files from "Low Commander Upgrades Costs" mod`;
- цепочка `Hooked /lua/system/Blueprints.lua` содержит только `commander aa`, `low commander upgrades costs`, `x1.3 build range` — и её порядок от установки PSG не менялся;
- все хуки PSG — обёртки, всегда вызывающие `previous`; команды PSG выдаёт только юнитам отряда, а ACU (`COMMAND`, не `MOBILE`) в отряд не попадает.
Что могло помешать именно «начать» апгрейд: перехват клика в мире, когда взведён выбор ралли
(`ui.lua`), и чужой рантайм-пересчёт цен у кампанийных модов (`Supreme Commander Domain`,
`Campaign AI Overhaul`, Roguelike). Полный состав модов той сессии — в §4.

### 2.4 Блокер производства, найденный по логу v110 → исправлен в v111
`game_28292730` подтвердил, что `cfunction`-фикс работает, и показал единственную причину,
по которой не шло производство:

```
[PSG_PLAYTEST] group=1 fault=action_failed: path=…StartProduction>…InfluenceQueueSnapshot
   cause=…runtime.lua(341): attempt to perform arithmetic on field 'huge' (a nil value)
[PSG_PLAYTEST] group=1 count=0/25 … reason=fault
[PSG_PLAYTEST] group=1 production status=off        (group=2 — то же)
```

Игра запускает **Lua 5.0**, а `math.huge` появился в **5.1**. Проверка стояла в цикле по
очереди фабрики, поэтому падала на любой непустой очереди: `StartProduction` не доходил до
выдачи приказов. Тесты этого не видели, потому что `lupa.lua51` — это Lua 5.1 (правило M-6).

---

## 3. Выпущенные сборки

| Версия | Размер | SHA-256 (начало) | Что делает | Разбор |
| --- | --- | --- | --- | --- |
| v107 | 146 758 | `3eff76c85622907e` | замер вклада PSG в лаг вместо догадок | `docs/evidence/version-107-perf.md` |
| v108 | 147 896 | `4c749ca0c148a070` | тихая загрузка perf-модуля, отказ от публикации order-hint | `docs/evidence/version-108-perf.md` |
| v109 | 148 563 | `d8067b46c50366b9` | `plans_save` адресуется черновой группе редактора | `docs/evidence/version-109*.md` |
| v110 | 151 211 | `1491d96487dae816` | `callable()` = `function` **или** `cfunction`; причина пропуска семпла маршрута | `docs/evidence/version-110-cfunction.md` |
| **v111** | **153 349** | **`fad73e7f21bad97a`** | **числовая граница вместо `math.huge`; имя юнитов каталога; дефицит с `canBuild`; троттлинг лога** | `docs/evidence/version-111-lua50.md` |

Полные хеши: v111 — `fad73e7f21bad97a666015e1d228a89d41b42a6b1583c8b3c88fdcad7edaaee6`, 23 файла.

Скачивание v111 (неизменяемый коммит):

```
https://github.com/IntenceResearching/PlatoonSquadGenerator/raw/d6cdbc8/releases/PlatoonSquadGenerator-111.zip
```

Установка: удалить старую папку мода в `mods`, распаковать как `mods\platoonsquadgenerator`,
в лобби выбрать v111.

---

## 4. Состав модов в проблемной сессии (`game_28292578`, v109)

Сим-моды (в порядке загрузки blueprint-ов): `Supreme Commander Domain` v61, `Campaign AI Overhaul` v50,
`No Unit Cap` v03, `Commander AA cabability` v01, `Roguelike Mode` v31,
`Low Commander Upgrades Costs` v01 (`edf9fefc-…`), `1.3x Build Range` v01 (`c836c55e-…`),
`Platoon Squad Generator v109`.
UI/прочие: Selection Cost UI v09, ReUI + ReUI.ActionsPanel, Redux Strategic Icons 2K, TeamMouse,
Calibers 4k ACU & SACU Icons, coop, faf-base-domains, cameratrace, supremeeconomy, missile panel,
instant assist, buildrangepreview, rings-for-all.

---

## 5. Что проверено и чем

- **Игровые логи** (сохранены в репозитории): `docs/playtests/logs/game_28292578.log` (v109),
  `docs/playtests/logs/game_28292730.log` (v110). Сырые логи не переписываются, только читаются.
- **Тесты**: `python -m unittest discover -s tests` → **1315 тестов OK** (66 с).
  Новое в v111 — `tests/test_v111_lua50.py`: прогон с `math.huge=nil` (как в игре), пустая и
  непустая очередь, `production_enable` на непустой очереди, отказ для `1e30` и `0/0`,
  троттлинг лога (схлопывание, `repeated=`, инертность без часов, неглушение WARN),
  статический запрет `math.huge` и наличие границы `commandType>4096`.
- **Лимит upvalue**: `tests/test_lua_engine_limits.py` на новом архиве — максимум 30 из 32.
- **Честная оговорка**: mock/Lupa подтверждает код, а не native-поведение (M-2). Поэтому
  v111 ждёт игрового лога.

---

## 6. Что ждём в следующем логе v111

```
[PSG_PLAYTEST] group=1 production status=active
[PSG_PLAYTEST] group=1 blueprint=… missing=0
[PSG_PLAYTEST] group=1 missing_blueprint=… meaning=deficit_vs_arrived canBuild=true
(отсутствие fault=)
[PSG_PERF] ui_frame  … over33=…   ← сравнить с v110 (over100=85)
```
Плюс общее число строк `PSG_` — в v110 их было 962, из них 740 диагностика order-hint.

---

## 7. Открытые вопросы (не выдавать за решённое)

- **O-4 реальный лаг**: v110 показал `fps=53.5 avg_ms=18.7` в начале и `fps=27.0 avg_ms=37.1`,
  `max_ms=691`, `over100=85` через 50 с. Лог-спам убран в v111; если `over33` останется высоким,
  искать в `Render`, маркерах и счётчиках.
- **O-5** стоимость оставшихся `order_hint` (замер по `[PSG_PERF] sim … hint#`).
- **O-6** save/load и multiplayer — не проверялись ни в одной версии.
- **O-2/O-3** остаточные `GetResource: Invalid name` и `circular dependency` (PSG в трассах не назван).
- **O-7** цена апгрейдов ACU: нужен прогон «с PSG / без PSG» на одной карте с одним набором модов.

---

## 8. Где что лежит

| Что | Путь |
| --- | --- |
| Первичный документ по движку | `docs/ENGINE-RULES.md` |
| Обязательный порядок чтения для агента | `AGENTS.md` |
| Правила работы и открытые задачи | `TODO.md` |
| Разборы игровых прогонов | `docs/evidence/version-10x.md`, `version-110-cfunction.md`, `version-111-lua50.md` |
| Сырые логи прогонов | `docs/playtests/logs/` |
| Исходник текущей сборки | `experiments/rally-111/PlatoonSquadGenerator/` |
| Упаковщик текущей сборки | `tools/package_rally111_experiment.py` |
| Архивы | `releases/PlatoonSquadGenerator-*.zip` |
| Тесты | `tests/` (1315) |
