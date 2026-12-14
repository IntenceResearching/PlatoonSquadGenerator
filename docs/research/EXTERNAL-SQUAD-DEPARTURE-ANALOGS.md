# Внешние открытые аналоги: накопление продукции фабрик и формационная отправка сквада

**Дата:** 2026-12-13. **Статус:** исследовательский документ. Код мода не менялся; коммит добавляет только этот файл. Нативный FAF не запускался; ни один внешний кандидат в игре не проверялся.

**Задача:** найти реальные открытые реализации для FAF / Supreme Commander, которые накапливают продукцию фабрик и отправляют её полным отрядом по маршруту, и оценить их под пользовательский сценарий (штатный rally/Patrol основной фабрики как источник маршрута; помощники — фабрики с обычным Guard; точный blueprint/count состав; сохранение схода и подхода; ожидание полного сквада; native geometric formation; независимость от factory repeat; полное освобождение юнитов после отправки) без блокировки/стирания ручных приказов и без смены владения/AI control.

**Связанные документы репозитория:** `NATIVE-ROUTE-CONTRACT.md` (барьер удержания inherited Patrol), `PR-12-15-REVIEW.md` (замечания к PR14/15), `../development/IMPLEMENTATION.md` §4 (узел Patrol), PR #15 `research/FACTORY-ROUTE-INHERITANCE.md` (нативные API наследования), PR #14 `research/FAF-SIM-PRODUCTION-ORDERING.md` (безопасная выдача заказов).

## Как читать уровни доказательности

| Метка | Значение |
| --- | --- |
| **[И]** | Проверено исходниками: код прочитан в закреплённом SHA (клон репозитория в этой сессии) |
| **[З]** | Заявлено автором проекта (README/changelog/бейджи), нами не проверено |
| **[В]** | Проверено в игре: только собственные пробы этого репозитория (`../evidence/*`); внешние кандидаты не запускались |
| **[Г]** | Гипотеза / проектное предложение; требует нативной проверки по плану ниже |

## Методика поиска

Клонированы и прочитаны: `FAForever/fa@a68486dd`, `Draiget/faf-re@9ac977fb`, `relent0r/RNGAI`, `Uveso/AI-Uveso`, `LOUD-Project/Git-LOUD`, `maudlin27/M27AI`, `UnsilentMarLo/Sorian-Edit`, `HardlySoftly/DilliDalli`, `Azraeel/AI-Swarm`, `Garanas/fa-average-joe-ai`, `SupremeCommanderMaps/Genesis_of_the_Order_Survival`, `bwiemz/supcom-engine`, `ThomasMonkman/rts-core-engine`, `invictus-1/FA-Remaster`.

GitHub code search: `IssueFormPatrol`, `IssueFormMove`, `GrowthFormation`, `SetBlockCommandQueue`, `IssueToUnitFactoryRallyPoint`, `MoveOffFactory`, `OnStopBuild+IssuePatrol`, `GetRallyPoint`, `FormPlatoon+GetPlatoonUnits`, `AssignUnitToPlatoon`, `IssueBuildFactory`, `GetCommandQueue+IssueFormPatrol`; репозитории по «supreme commander mod squad/platoon/rally»; веб-поиск по FAF-сообществу.

**Ограничение покрытия:** форум faforever.com и FAF Mod Vault недоступны из среды этого исследования (сеть ограничена GitHub/pypi/npm). Vault-only моды без публичного репозитория кодом не читались; «не найдено» означает «не найдено в открытых репозиториях по указанным запросам».

## Итог в одном абзаце

Прямого аналога (player-owned юниты + штатный rally/Patrol фабрики как маршрут + ожидание полного сквада + формационная отправка + полное освобождение + сохранность ручных приказов) **в открытом коде не найдено**. Все реализации «накопить и увести отрядом» — либо AI-моды (нарушение требований о контроле и поиске), либо сценарии карт (чужие юниты, нет накопления), либо примитивы движка. Переносимое ядро: формационная отправка на обычном массиве юнитов (без platoon/AI), нативные Guard-помощники, staging-rally-идея AI, семантика dispatch-блока и замены ручных приказов из RE-исходников. Архитектура удержания «baseline + diff + блок в окне rally-подхода» — **гипотеза**, не найденная ни у кого и не проверенная в игре.

---

## 1. Таблица кандидатов

| Кандидат | Что реально делает | Соответствие сценарию | Лицензия / pin SHA |
| --- | --- | --- | --- |
| **FAForever/fa** (`lua/sim`, `lua/AI`, `FormationCommands`, `platoon.lua`) | Нативные примитивы: staging-rally фабрики, формационные приказы, AI-цикл «накопить→сформировать→отправить» | **Частично**: примитивы переносимы; AI-цикл — только с AI control | LICENSE на верхнем уровне отсутствует (проверено по дереву; `docs/LICENSE` — лицензия темы документации) / `a68486dd8b2606f4f03a1337360160c520dc73d2` |
| **Draiget/faf-re (scfa-re)** | RE-исходники движка: наследование маршрута, guard-очередь, блок dispatch, семантика ручных приказов | Не мод — **источник фактов** для архитектуры | Кастомная (дистрибуция ограничена подписанными релизами) / `9ac977fb45366896bd6cc0d47f92fa23118efee6` |
| **relent0r/RNGAI** | AI: `CanFormPlatoon/FormPlatoon` — двигательный pull юнитов по радиусу в шаблон, затем platoon-планы | **Нет** — AI control + поиск по радиусу (запрещённые «глобальный поиск» и смена контроля) | LICENSE-файла нет (все права у автора) / `88fecbc5be67bdab5a50a4dc2f091215d377d64f` |
| **Uveso/AI-Uveso** | AI: **никаких rally-очередей** («we use units on the fly»), накопление через former-сканы по радиусу; формации в `hook/platoon.lua` | **Нет** — AI control + радиус-скан; ценна идея «rally не единственный способ накопления» | LICENSE-файла нет / `d9507cc717ea0eaeb25be695a042c6b79fc9583d` |
| **LOUD-Project/Git-LOUD** | Полная игра: AI-rally = **одна точка staging** (`IssueClearFactoryCommands` + `IssueFactoryRallyPoint`), выход полного плауна `IssueFormPatrol` в `AttackFormation` | **Нет** как готовое решение (AI control), но **лучшая иллюстрация целевой архитектуры**: накопление без перехвата + формационный уход | LICENSE-файла нет / `8b7b3748a6eedb2971ebc812e9954aa1547d94be` |
| **maudlin27/M27AI** | Свой микро-менеджмент: собственные platoon-таблицы, `IssueFormMove(…, formation, angle)` по слотам, FactoryOverseer ведёт производство | **Нет** — AI control; образец «свой цикл поверх нативных Issue*» | **GPL-3.0** / `b6f1a44160b9d7ae38bd3570bc0de5ba487c0f0b` |
| **UnsilentMarLo/Sorian-Edit** | Хуки `Issue*` только для campaign-фильтра позиций/целей | Не про накопление; образец аккуратной обёртки Issue-функций | **MIT** / `080303c9e298f9374eaada06a703f8c6365b5309` |
| **HardlySoftly/DilliDalli (GammaAI)** | AI-фреймворк: обёртка `IssueBuildFactory`, проверка пустоты `GetCommandQueue` перед job'ой | **Нет** — AI; повторяет осторожность PR14 | Public domain (Unlicense-стиль) / `279f6a7f3dfc3d98939dd29867d17c0e88ec2a8f` |
| **SupremeCommanderMaps/Genesis_of_the_Order_Survival** (`Utilities/PlatoonOrders.lua`) | Карта-сценарий: **обычному массиву юнитов** — `IssueFormPatrol/IssueFormMove/… (Units, point, Formation, Number)` | Частично: доказывает, что формационный маршрут **не требует platoon/AI**; накопления нет; юниты сценарные | **CC BY-NC-SA 4.0** (некоммерчески; идея — да, код — осторожно) / `d03d9c8c8b51f8ce1c78e93efd21b32fb19e1cf8` |
| **bwiemz/supcom-engine (OpenSupCom)** | Переписывание движка Moho; тесты патруля/очередей; `docs/engine-api-gaps.md` фиксирует rally-семантику `UserUnit:GetCommandQueue` | Не мод; **стенд сверки семантики**, не доказательство для FAF exe | MIT / `875ac1e53aa289121b62d44267920fbecc44c6ab` |
| **ThomasMonkman/rts-core-engine** | Переписывание движка; пробы `probe_ai_platoon`, `probe_poolbuild`, `probe_offmappatrol`, `factory_rolloff_plain_move` | Не мод; тестовый стенд | GPL-3 / `91c8d2ad00d3a12f5d84f4b52e1257172edb6046` |
| **invictus-1/FA-Remaster** | Переписывание движка; `src/sim/commands.cpp` (семантика приказов, включая IssueFormPatrol) | Не мод; тестовый стенд | MIT / `2ec0c07eda8e0b98f943f1a9f9b6c2d54bc717b9` |
| **Azraeel/AI-Swarm**, **Garanas/fa-average-joe-ai**, **jaxxtrend/faf-dualgap-ai** | AI-моды той же семьи (PBM/Sorian): хуки ScenarioUtilities (`SetBlockCommandQueue(true)` для warp CDR), builders | **Нет** — AI control | AI-Swarm `037b536d…`, Average-Joe `a61a946e…` |
| **IntenceResearching/Supreme-Commander-Domain** (внутр.) | Token-tracked one-shot move; очистка только если очередь неизменна | Уже в `../design/PLAN.md`; релевантен требованию «полное освобождение» | см. репозиторий |

Социальное, не кодовое, подтверждение: обсуждение на r/supremecommander (2023) описывает ту же задачу и не ссылается ни на существующий мод (поиск **[З]**, не источник).

---

## 2. Разбор ключевых кандидатов

### 2.1 FAF core — staging-rally и формационный уход **[И]**

**Регистрация фабрик/продукции.** AI-менеджер фабрик ставит rally **одной точкой**: `IssueToUnitClearFactoryCommands(factory)` + `IssueToUnitFactoryRallyPoint(factory, rally)` — [FactoryBuilderManager L515–L560](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/FactoryBuilderManager.lua#L515-L560) (вызовы L521, L558); API: [`IssueFactoryRallyPoint` L858–L862](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim.lua#L858-L862), [`IssueToUnitFactoryRallyPoint` L217–L223](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/SimHooks.lua#L217-L223). Для AI-фабрик это легальная операция над собственной очередью; для фабрики игрока **замена/очистка rally-очереди запрещена условиями задачи**.

**Накопление и наследование.** Поскольку в rally-очереди только Move, юнит после схода идёт к точке и остаётся idle — накопление происходит нативно, без перехвата. Сход: [`FactoryUnit.OnStopBuild` L132–L166](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L132-L166) в том же тике выдаёт `IssueToUnitMoveOffFactory` (комментарий: «Moving off factory has to be issued this tick so that rally points are issued after it»).

**Отправка.** [`FormationCommands.GetAnglesForRoute(path, initialPosition)` L35](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/FormationCommands.lua#L35) + [`UnitsFormationOrder(units, fn, positions, angles, formation)` L88](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/FormationCommands.lua#L88) → в [`platoon.lua` L4171–L4186](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/platoon.lua#L4171-L4186) — `IssueFormPatrol` по всей петле (там же предупреждение: `IssueFormPatrol` без формации не двигает юнитов). Важно: `GetAnglesForRoute` по умолчанию ориентирует первую точку относительно последней — для открытого маршрута нужен явный `initialPosition` (комментарий в исходнике).

**Ручные приказы и очереди.** Core сам чинит **свои** очереди (`SetRallyPoint` → `IssueToUnitClearFactoryCommands`) — но только AI-фабрик. `SetBlockCommandQueue` используется самим core с явным снятием: [`CommanderWarpDelay` L534–L541](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/ScenarioUtilities.lua#L534-L541) + [`CommandUnit` unblock L191](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/CommandUnit.lua#L191); фабрика блокирует **свою** очередь на время roll-off ([FactoryUnit L271, L295](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/sim/units/FactoryUnit.lua#L271)). Паттерн «блок + явное снятие» легитимен в core, но окна блока у core всегда привязаны к lifecycle-событиям.

**Guard-помощники.** Нативны — см. 2.2.

**Освобождение.** [`CAiBrain:DisbandPlatoon` L109](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/CAiBrain.lua#L109), [`CPlatoon:DisbandOnIdle` L78](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/engine/Sim/CPlatoon.lua#L78) — но platoon-объект моду не нужен: см. 2.4.

**Ограничения.** AI-сборка плаунов идёт через `ArmyPool` + `GetUnitsAroundPoint`/`FormPlatoon` ([AttackManager L328–L382](https://github.com/FAForever/fa/blob/a68486dd8b2606f4f03a1337360160c520dc73d2/lua/AI/AttackManager.lua#L328-L382): `SetPlatoonFormationOverride`, `AssignUnitsToPlatoon(..., 'Attack', formation)`) — это ровно тот «поиск и захват», который запрещён; для player-owned не переносится. **Лицензия:** LICENSE отсутствует → переносить идеи/паттерны, код писать свой.

### 2.2 scfa-re (Draiget/faf-re) — факты, на которых стоит задача **[И]**

- **Наследование:** [`SnapshotFactoryCommandQueue` / `InheritQueuedCommandsTo` L216–L266](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L216-L266): копируются **те же WeakPtr-объекты команд** из rally-очереди фабрики (или охраняемой — `mRallyPointUnit`), кроме `TransportLoadUnits` для AIR/NAVAL; **опт-аута нет**; у мобильных фабрик наследование не происходит (early return). Вызов — сразу после Lua `OnStopBuild` ([L443–L445](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CFactoryBuildTask.cpp#L443-L445)).
- **Guard:** [`CUnitGuardTask` L1150–L1213](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/unit/tasks/CUnitGuardTask.cpp#L1150-L1213): ассистент строит из очереди **guarded**-фабрики, `CFactoryBuildTask::Create(this, blueprint, nullptr, guardedUnit)` — rally-источник = корень; **repeat читается у guarded** (`mRepeatQueue` guarded, не свой). Это подтверждает: Guard-помощники не требуют изменения контроля и дают наследование маршрута главной.
- **Блок dispatch:** [`IAiCommandDispatchImpl::Execute` L935–L946](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/ai/IAiCommandDispatchImpl.cpp#L935-L946): `UNITSTATE_BlockCommandQueue` → `tryDispatchHead` возвращает рано — **блокирует запуск следующей головной команды независимо от источника**; уже dispatched-команда продолжает выполняться. Окно «block во время выполнения rally-подхода» физически возможно, но и делает ручной приказ отложенным до снятия блока.
- **Семантика ручных приказов:** [`HandleEvent` L2629–L2636](https://github.com/Draiget/faf-re/blob/9ac977fb45366896bd6cc0d47f92fa23118efee6/src/moho/sim/CWldSessionCommands.cpp#L2629-L2636): `clearQueue = !queueModifier` — **обычный (без Shift) приказ заменяет очередь, Shift — добавляет**.

**Ограничения.** RE ≠ установленный exe; replay-parity — **[З]** автора. Для критичных узлов нужна живая сверка (см. §5).

### 2.3 AI-моды: RNGAI / AI-Uveso / LOUD / M27 **[И]**

- **RNGAI:** [`PlatoonFormManager.lua` L141–L143](https://github.com/relent0r/RNGAI/blob/88fecbc5be67bdab5a50a4dc2f091215d377d64f/lua/AI/BuilderFramework/PlatoonFormManager.lua#L141-L143): `poolPlatoon:CanFormPlatoon(template, 1, Location, radius)` → `FormPlatoon(...)` — двигательный pull юнитов из радиуса, когда шаблон собран; затем platoon-нить (AI). **Нарушает:** контроль AI + радиус-поиск. Лицензии нет → код не копировать.
- **AI-Uveso:** [`hook/lua/sim/FactoryBuilderManager.lua` L51–L60](https://github.com/Uveso/AI-Uveso/blob/d9507cc717ea0eaeb25be695a042c6b79fc9583d/hook/lua/sim/FactoryBuilderManager.lua#L51-L60): `SetRallyPoint` → no-op, «don't set any rally point, we use units on the fly» — чужой пример отказа от rally-наследования вообще. Для нас неприменимо (rally игрока — источник маршрута), но показывает: движок не заставляет использовать rally. Формации: `SetPlatoonFormationOverride('AttackFormation'/'NoFormation')` в `hook/platoon.lua` (L483–L650). Лицензии нет.
- **LOUD:** [`FactoryBuilderManager` L849–L851](https://github.com/LOUD-Project/Git-LOUD/blob/8b7b3748a6eedb2971ebc812e9954aa1547d94be/gamedata/lua/lua/sim/FactoryBuilderManager.lua#L849-L851) — staging-rally как в core; [`platoon.lua` `PlatoonPatrolPointAI` L5731–L5796](https://github.com/LOUD-Project/Git-LOUD/blob/8b7b3748a6eedb2971ebc812e9954aa1547d94be/gamedata/lua/lua/platoon.lua#L5731-L5796): `SetPlatoonFormationOverride(PlatoonFormation)` → `self:Stop()` → `IssueFormPatrol(units, v, PlatoonFormation, 0)` по точкам. Лучший «рецепт» накопление→формационный уход — но внутри AI-плауна. Лицензии нет.
- **M27AI:** собственный platoon-слой поверх нативных приказов: [`M27PlatoonUtilities.lua` L413](https://github.com/maudlin27/M27AI/blob/b6f1a44160b9d7ae38bd3570bc0de5ba487c0f0b/lua/AI/M27PlatoonUtilities.lua#L413) `IssueFormMove({oUnit}, tLocation, formation, angle)` (слот формации на одного юнита), FactoryOverseer ведёт учёт производства. Образец «свой учёт + нативные Issue*»; GPL-3 и AI-control.

**Guard-помощники:** ни один из этих модов не решает «помощники — фабрики под Guard на player-owned» иначе чем нативный shared queue (это core/re, 2.2).

### 2.4 Карты/сценарии: формация без platoon **[И]**

[`Genesis…/Utilities/PlatoonOrders.lua` L11–L43](https://github.com/SupremeCommanderMaps/Genesis_of_the_Order_Survival/blob/d03d9c8c8b51f8ce1c78e93efd21b32fb19e1cf8/Utilities/PlatoonOrders.lua#L11-L43): `IssueFormPatrol(Units, point, Formation, Number)` на **обычном массиве юнитов** (и `IssueFormMove/IssueFormAttack/IssueFormAggressiveMove` — всё семейство); так же `ScenarioFramework` (см. FAF wiki Mission Scripting **[З]** и код fa). **Вывод:** «полный сквад → native geometric formation» — чистый вызов `IssueForm*` на массиве, **не требует** platoon-объекта, AI-мозга и смены владения. Самый переносимый кусок. Лицензия карты CC BY-NC-SA 4.0 → копировать код не следует, паттерн — да.

### 2.5 Прочее **[И]**

- **Sorian-Edit** [`SimHooks.lua` L39–L55](https://github.com/UnsilentMarLo/Sorian-Edit/blob/080303c9e298f9374eaada06a703f8c6365b5309/mod/Sorian%20Edit/Hook/lua/SimHooks.lua#L39-L55): оборачивает `IssueMove/Patrol/FormPatrol/FactoryRallyPoint` только для campaign-границ — образец аккуратной обёртки Issue без ломания сигнатур; MIT.
- **DilliDalli** [`CommandInterface.lua` L11–L12](https://github.com/HardlySoftly/DilliDalli/blob/279f6a7f3dfc3d98939dd29867d17c0e88ec2a8f/lua/GammaAI/framework/CommandInterface.lua#L11-L12): обёртка `IssueBuildFactory`; `JobExecution.lua` L262/344 — проверка `GetCommandQueue()[1]` перед вмешательством («не трогай непустую очередь»); public domain.
- **AI-Swarm** [`ScenarioUtilities` hook L36](https://github.com/Azraeel/AI-Swarm/blob/037b536d9664c67459aa9cdceb08fd2ed1c2f4e7/AI-Swarm/hook/lua/sim/ScenarioUtilities.lua#L36): `cdrUnit:SetBlockCommandQueue(true)` — пример модового блока с ожидаемым снятием (warp CDR); не решение задачи.
- **Engine-стенды:** `bwiemz/supcom-engine` — MIT, [`docs/engine-api-gaps.md` L124](https://github.com/bwiemz/supcom-engine/blob/875ac1e53aa289121b62d44267920fbecc44c6ab/docs/engine-api-gaps.md#L124) фиксирует, что UI `GetCommandQueue` отдаёт rally-приказы фабрики; `rts-core-engine` (GPL-3) — пробы `probe_ai_platoon`, `probe_poolbuild`, `factory_rolloff_plain_move`; `FA-Remaster` (MIT) — `src/sim/commands.cpp`. Годятся для предсказания/сверки семантики до живого FAF, не как доказательство.

---

## 3. Лучший механизм и честный вывод

**Прямого аналога нет.** Существующие «накопить и увести» либо нарушают требования (AI control: RNGAI/Uveso/LOUD/M27/DilliDalli; радиус-захват: все они; чужие очереди: AI `SetRallyPoint` с `ClearFactoryCommands`), либо не имеют накопления (карты).

**Что переносимо без нарушений [И]:**

1. **Формационная отправка готова:** `IssueFormPatrol(unitArray, …)` + `GetAnglesForRoute` + `UnitsFormationOrder` работают на обычном массиве юнитов (карты, `ScenarioFramework`, `platoon.lua`) — не требуют platoon/AI/смены владения; после выдачи мод просто перестаёт трогать юнитов (Disband не нужен, раз platoon не создавался).
2. **Guard-помощники уже нативны** и не требуют вмешательства: shared queue корня, rally-источник = guarded, repeat = guarded (`CUnitGuardTask` L1150–L1213) **[И]**.
3. **Различение «свой/чужой приказ» — через baseline, а не одиночный снимок:** наследование копирует команды в момент рождения (один тик, сразу после Lua `OnStopBuild`) **[И]**; значит снимок очереди юнита на тик+1 = полный унаследованный набор; все дальнейшие изменения очереди (обычный приказ = полная замена, Shift = добавление — RE L2629–L2636 **[И]**) — ручное вмешательство и подлежат немедленному освобождению. Формулировка «по снимку нельзя отличить» верна для **одиночного** снимка; baseline + per-tick diff — рабочая гипотеза **[Г]** (нужна игра: поздние/повторные наследования, правки rally-очереди фабрики, исчезновение shared-объектов при удалении точки маршрута).
4. **Окно удержания:** dispatch-блок не останавливает уже выполняющуюся команду (RE L935–L946) **[И]** → схема: пока выполняется rally-подход (обнаруживается по поглощению move-off в baseline) → `SetBlockCommandQueue(true)` → юнит доезжает до rally и встаёт; патруль не стартует. Снятие — немедленное по diff'у (≤1 tick) или по сбору сквада. Core сам использует block с явным снятием (warp, roll-off) **[И]**.
5. **Полный сквад → копия маршрута:** UI-снимок маршрута с ID (уже реализован в v18 мода) → позиции точек → `GetAnglesForRoute(path, initialPosition)` → `UnitsFormationOrder(units, IssueFormPatrol, path, angles, formation)` → release.

**Чего нет ни у кого:** схема «baseline-diff + block-окно» не найдена ни в одном открытом проекте и никем не проверена **[Г]**. Альтернативы **без какого-либо блока/вмешательства в очередь не найдены**: у наследования нет опт-аута (RE **[И]**), точечного удаления из sim-очереди нет (PR15 **[И]**), замена/очистка rally-очереди запрещены условиями задачи. Если block-окно в игре окажется несовместимым с требованием «не откладывать» даже на 1 tick — честный выход: эскалация (согласовать уточнение требования либо отдельную engine-side возможность), а не маскировка.

---

## 4. Минимальный план прототипа и внутриигровых проверок

**Прототип (после согласования; нативная диагностика — по `NATIVE-ROUTE-CONTRACT.md` и D1–D6 PR15):**

1. **Диагностика до кода:** снимок sim-очереди кандидата на тиках 1 / после move-off / на подходе / в момент старта Patrol + одновременно ручные plain/Shift/Stop; отдельно Guard-помощник, AIR, NAVAL, внешняя фабрика. Не вызывать `DeleteCommand`/`SetBlockCommandQueue` «для пробы» — только чтение.
2. **Baseline:** на тик+1 после built сохранять value-снимок очереди (тип + координаты + targetId) как унаследованный набор; каждый tick — diff.
3. **Удержание:** как только move-off поглощён (head стал rally-подходом) → `SetBlockCommandQueue(true)`; юнит ждёт на rally.
4. **Освобождение:** любой diff ≠ baseline → немедленный `SetBlockCommandQueue(false)` + исключение юнита из сквада; по сбору состава → `IssueFormPatrol`-копия маршрута → полный release (прекратить все обращения к юниту).
5. **Производство:** оставить существующий ledger (v14/v21) — последовательность составов уже независима от repeat; проверить при repeat=true/unknown (блок по PR14).

**Внутриигровые проверки (single-player, фиксация build/логов):**

| Сценарий | Успех / стоп |
| --- | --- |
| rally+Patrol, 1 юнит: снимки очереди в 4 момента | ожидаемый состав baseline; юнит стоит на rally, Patrol не начался |
| обычный приказ игрока в каждом окне (до block, во время rally-подхода, во время блока) | приказ исполняется без потери; ≤1 tick задержки — зафиксировать честно; стоп-кейс: потеря приказа |
| Shift-приказ, Stop, смена Guard во время ожидания | не стирают/не замораживают; юнит покидает сквад |
| 2+ юнита, разные тиры; Guard-помощник (заказ из корня) | оба наследуют маршрут корня; уходят одним формационным отрядом; помощник не даёт второй маршрутной копии |
| AIR / NAVAL / внешняя экспериментальная | отдельные отметки «не проверено/специфика» |
| после отправки: 60 сек без действий мода | юниты патрулят по маршруту; мод не выдаёт ни одной команды |
| repeat on/off, pause, смерть/передача фабрики во время сбора | suspend, не «починка» очередей |
| 2+ клиента после одиночного | отсутствие desync; иначе — только SP с оговоркой |

Если пункт «обычный приказ во время блока» проваливается (задержка недопустима/теряется) — механизм отвергается, возврат к эскалации из §3; ничего не включать в сборку до зелёных строк (критерии — `../development/IMPLEMENTATION.md` §6).

---

## 5. Разделение доказательности (сводка)

- **[И] Проверено исходниками:** все permalink §2 (наследование/roll-off/Guard/repeat-флаг и guard-block в scfa-re; `clearQueue = !shift`; `SetBlockCommandQueue`-guard; staging-rally core/LOUD; `IssueFormPatrol` на массиве; `GetAnglesForRoute`/`UnitsFormationOrder`; `FormPlatoon`-pull RNGAI; no-rally AI-Uveso; отсутствие LICENSE-файлов fa/RNGAI/AI-Uveso/LOUD; лицензии M27, Sorian-Edit, DilliDalli, карты, scfa-re, supcom-engine, rts-core-engine, FA-Remaster); содержимое PR #11–#22 и документов `NATIVE-ROUTE-CONTRACT.md`, `IMPLEMENTATION.md`, `PR-12-15-REVIEW.md` (контрольный коммит `37321a1`).
- **[З] Заявлено автором:** replay-parity scfa-re; changelog-обещания AI-Uveso/RNGAI/M27; корректность probe-сценариев engine-стендов относительно реального FAF exe; reddit-обсуждение 2023.
- **[В] Проверено в игре:** только пробы этого репозитория (`../evidence/*`, уровни **[C]** в PR15). Внешние кандидаты в игре не запускались; нативный FAF в этой сессии не запускался.
- **[Г] Гипотезы:** baseline+diff-различение ручных приказов; окно блока на rally-подходе с ≤1-tick снятием; применимость `IssueFormPatrol`-копии на player-owned юнитах без platoon в точной конфигурации мода; отсутствие поздних/повторных наследований; поведение shared-объектов команд при удалении точки маршрута игроком. Всё это — предмет плана §4, не результат.
