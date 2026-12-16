# FAF: геометрия стоянки у rally — размеры, коллизии и поиск места

**Дата:** 2026-12-16 · **Статус:** исследование (аутсорс-задание «Размеры, коллизии и поиск стоянки»)
**Модель задачи:** группа (сквад), собранная фабрикой, должна вставать на стоянку вблизи rally-точки
фабрики так, чтобы (а) не перекрывать проход фабрики и соседние сквады, (б) учитывать реальные размеры
юнитов и чужую занятость, (в) корректно вести себя у воды, гор и на плотной базе. Rally — главный
ориентир; уезжать далеко от него нельзя.

**Источники (зафиксированные снимки):**

| Репозиторий | Коммит | Характер |
|---|---|---|
| [FAForever/fa](https://github.com/FAForever/fa) | `0cd0b45` | актуальный FAF (движковые аннотации + Lua) |
| [Draiget/scfa-re](https://github.com/Draiget/scfa-re) | `5272103b` | **реконструкция** исходников движка SCFA — не оригинал, все выводы помечены «по реконструкции» |
| [FAForever/FA-Binary-Patches](https://github.com/FAForever/FA-Binary-Patches) | `b8f962b5` (2026-11-11) | форк-патчи движка FAF |
| [IntenceResearching/PlatoonSquadGenerator](https://github.com/IntenceResearching/PlatoonSquadGenerator) | `7e30aac2` (v82, коммит вне веток) | целевая ветка мода с заготовкой staging |

**Рамки (из ТЗ — действуют как ограничения решения):** не строить свой pathfinding и свою сетку
слотов; не рекрутировать юниты, стоящие у фабрики, и инженеров; не перехватывать ручные приказы
игрока; не перестраивать очередь фабрики; не вмешиваться в уже отправленные сквады; не добавлять
тики, сканы всей карты и лавину логов. Логи чужих игр не публикуются — вся диагностика ниже
описана на собственных тестовых сценариях.

---

## 1. Карта API: что чем измеряется

Пермалинки — на зафиксированные коммиты. «Стоимость» — порядок величины одного вызова.
«Сеть» — где выполняется и реплицируется ли. «Мод-юниты» — как ведут себя юниты из других модов
(кастомные блюпринты).

### 1.1. Запросы мира (кто где стоит)

| API | Где | Что реально возвращает | Гарантии / неизвестное | Стоимость | Сеть | Мод-юниты |
|---|---|---|---|---|---|---|
| `GetUnitsInRect(rect\|x0,y0,x1,z1)` | [`engine/Sim.lua:701`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L701) | `Unit[]` либо `nil`, если пусто | Гарантия: только юниты, чья коллизия попадает в rect. Неизвестное: включаются ли юниты со снятой коллизией (`SetCollisionShape('None')`), транспортируемые, недостроенные. По реконструкции обход идёт по occupancy-гриду ячейками 4 wu ([`COGrid.cpp:54`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/COGrid.cpp#L54), [`GatherUnmarkedInRect:989`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/COGrid.cpp#L989)) | O(площадь rect / 16 ячеек): rect 100×100 wu ≈ 625 ячеек | sim, без репликации | Любой `Unit` с коллизией; `nil` при ошибке аргументов ([`GetUnitsInRectL:656`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/SimLuaGetters.cpp#L656) — строго 1–4 арг.) |
| `GetEntitiesInRect(rect)` | [`engine/Sim.lua:630`](https://github/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L630) | все сущности, включая props/обломки | Дополняет `GetUnitsInRect` тем, что не является `Unit` | O(площадь rect) | sim | props модов тоже видны |
| `GetReclaimablesInRect(rect)` | [`engine/Sim.lua:656`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L656) | руда/обломки (`ReclaimObject[]`/`Wreckage[]`) | **Точнее для обломков**, чем визуальный бокс; см. [`lua/SimUtils.lua:668`](https://github.com/FAForever/fa/blob/0cd0b45/lua/SimUtils.lua#L668) | O(площадь rect) | sim | обломки мод-юнитов видны |
| `EntityCategoryCountAroundPosition(cat, list, center, radius)` | [`engine/Sim.lua:570`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L570) | число из **переданного списка** с `dist²<r²` | **НЕ запрос к миру** — кружок по уже найденным юнитам. Кругового запроса юнитов в Sim API нет вообще | O(len(list)) | sim | — |
| `GetEntityById(id)` | [`engine/Sim.lua:637`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L637) | сущность или nil | nil после смерти/удаления | O(1) | sim | — |

**Практический вывод:** «что стоит в прямоугольнике» = `GetUnitsInRect` (юниты) + `GetReclaimablesInRect`
(обломки как мягкие препятствия). Круговой выборки нет — кандидатов точки стоянки оцениваем
прямоугольниками пятна группы, а не радиусами.

### 1.2. Геометрия и размеры юнита

| API | Где | Что реально возвращает | Гарантии / неизвестное | Стоимость | Сеть | Мод-юниты |
|---|---|---|---|---|---|---|
| `Entity:GetCollisionExtents()` | [`engine/Sim/Entity.lua:193`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Entity.lua#L193) | `{Min=…, Max=…}` — **мировой AABB** коллизии | Это именно коллизия (hitbox), не footprint. У юнита со снятой коллизией поведение неизвестно (проверять) | O(1) | sim | Форма может быть `Box`/`Sphere` (r = SizeX·0.5 по реконструкции [`Entity.cpp:2728`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/entity/Entity.cpp#L2728))/`None` — AABB остаётся валидным представлением |
| `Entity:GetPosition` / `GetPositionXYZ` | [`Entity.lua:250`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Entity.lua#L250) / [`:258`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Entity.lua#L258) | `Vector` / три числа | Точка центра (для бокса — центр смещён на `SizeY/2` вверх, [`BuildBlueprintCollisionBox:510`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/entity/Entity.cpp#L510)) | O(1) | sim | — |
| `Unit:GetBlueprint()` → `bp.Footprint.{SizeX,SizeZ,SizeMax}` | [`engine/Sim/Unit.lua:151`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L151), [`engine/Core/Blueprints/EntityBlueprint.lua:100–107`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core/Blueprints/EntityBlueprint.lua#L100-L107) | footprint в «слотах» (формациях); движковая формула переводит слоты в wu как `maxFoot + 2` (см. §1.5), т.е. 1 слот ≈ 1 wu + запас 2 wu (по комментарию движка; структура слота — [`SFootprint.h:35–80`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/SFootprint.h#L35-L80) — по реконструкции) | `SizeX/SizeZ` по умолчанию = `ceil(bp.SizeX/SizeZ)`; `SizeMax` **гарантированно** добавляется постпроцессингом всем блюпринтам ([`blueprints-units.lua:371–372`](https://github.com/FAForever/fa/blob/0cd0b45/lua/system/blueprints-units.lua#L371-L372)); воздух «санируется»: бомбер 4, ганшип 3, иначе 2 с клампом 2/3/4 ([`:265–289`](https://github.com/FAForever/fa/blob/0cd0b45/lua/system/blueprints-units.lua#L265-L289)) | O(1) | bp статичен после загрузки | **Работает для всех модов** — постпроцессинг применяется к каждому загруженному блюпринту; но кастомный `Footprint` мода сохраняется как есть |
| `bp.Physics.{SkirtSizeX,SkirtSizeZ,SkirtOffsetX,SkirtOffsetZ}` | [`engine/Core/Blueprints/UnitBlueprint.lua:1253–1259`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core/Blueprints/UnitBlueprint.lua#L1253-L1259) | «строительная юбка» (строящиеся здания) | Должна быть ≥ footprint; у мобильных обычно дефолт | O(1) | — | Дефолт вычисляется дамми-юнитами спауна ([`Blueprints.lua:1050–1052`](https://github.com/FAForever/fa/blob/0cd0b45/lua/system/Blueprints.lua#L1050-L1052): `GetSkirt = max(Skirt, Foot)`) |
| `Unit:GetSkirtRect()` | [`lua/sim/Unit.lua:443–454`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/Unit.lua#L443-L454) | `x0, y0, x1, z1` (y0 — дно) | Уже применяется как готовый rect для `GetUnitsInRect` ([`SimUtils.lua:680`](https://github.com/FAForever/fa/blob/0cd0b45/lua/SimUtils.lua#L680)) | O(1) | sim | — |
| `bp.SizeX/Y/Z`, `bp.CollisionShape`, `bp.CollisionOffset*` | [`EntityBlueprint.lua:21`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core/Blueprints/EntityBlueprint.lua#L21) / [`:92–94`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core/Blueprints/EntityBlueprint.lua#L92-L94) | физический размер/форма | Коллизия выравнивается до `max(Size, skirtExtent)` ([`UnitCollision.inl:17–24`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/unit/core/UnitCollision.inl#L17-L24), по реконструкции) | O(1) | — | Санитайзер коллизий: `SizeX/Z ≥ 0.1·speed`, `SizeY ≥ 0.5` ([`blueprints-units.lua:307–336`](https://github.com/FAForever/fa/blob/0cd0b45/lua/system/blueprints-units.lua#L307-L336)) |

**Важно про единицы.** `Footprint.SizeX/SizeZ/SizeMax` — целые «слоты» (огриды формаций).
Мировая ширина слота формации = `maxFoot + 2` **wu** — это фундаментальный масштаб FAF
([`formations.lua:814`](https://github.com/FAForever/fa/blob/0cd0b45/lua/formations.lua#L814),
[`categorizeUnits.lua:298–301`](https://github.com/FAForever/fa/blob/0cd0b45/lua/shared/formations/categorizeUnits.lua#L298-L301);
по реконструкции [`ComputeRunScriptOffset:2554–2570`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L2554-L2570)
и [`mMaxSize:2893`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L2893):
`mMaxSize = max(SizeX,SizeZ)` среди участников, для воздуха — среднее). Пример: танк UEL0201
`Footprint 1×1` (физически `SizeX=0.7, SizeZ=1.1`, [`units/UEL0201`](https://github.com/FAForever/fa/blob/0cd0b45/units/UEL0201/UEL0201_unit.bp)) —
слот формации 1×1, шаг сетки 3 wu.

### 1.3. Навигация и рельеф

| API | Где | Что реально возвращает | Гарантии / неизвестное | Стоимость | Сеть | Мод-юниты |
|---|---|---|---|---|---|---|
| `NavUtils.CanPathTo(layer, origin, dest)` | [`lua/sim/NavUtils.lua:603`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L603) | `true` либо `nil, msg` (`'NotGenerated'\|'InvalidLayer'\|'OriginOutsideMap'\|'OriginUnpathable'\|'DestinationOutsideMap'\|'DestinationUnpathable'\|'Unpathable'\|'SystemError'`) | Гарантия только «существует ли связность по nav-листвам»; **не** учитывает текущую занятость юнитами. `nil` ≠ «пройти нельзя физически», это «нет пути по мешу» | O(обход листьев пути) | sim | Слой берётся из `MotionType`/слоя юнита, не из категорий |
| `NavUtils.PathTo` / `DetailedPathTo` | [`:787`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L787) / [`:703`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L703) | `Vector[]` позиций, `count`, `distance`; либо `nil, msg` | `DetailedPathTo` предпочитает широкие листья (`thresholdLeafSize` ≥4 огридов по умолчанию) — полезно для крупных групп | O(длина пути) | sim | — |
| `NavUtils.IsGenerated()` / `Generate()` | [`:138`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L138) / [`:143`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L143) | bool / генерация | **Nav-меш строится только при наличии AI-мозгов** (`NavUtils.Generate` ← OnBeginSession). В чистом MP без ИИ меша может не быть → фолбэк на `Unit:CanPathTo` | генерация одноразовая | sim | — |
| `Unit:CanPathTo(position)` / `CanPathToRect(rect)` | [`engine/Sim/Unit.lua:111`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L111) / [`:118`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L118) | `bool, bestGoal` | Движковая проверка: цель расширяется до footprint-прямоугольника вокруг точки; если юнит сам не влезает в сетку (`FitsAt==0`) — `false` ([`CanPathToL:2896–2953`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/unit/core/UnitLuaGetters.cpp#L2896-L2953), по реконструкции). **Учитывает занятость** — комплемент к `NavUtils` | O(1)-O(путь) | sim | Использует footprint юнита → мод-юниты с необычным footprint учитываются корректно |
| `GetSurfaceHeight(x,z)` vs `GetTerrainHeight(x,z)` | [`engine/Sim.lua:664`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L664) / [`:677`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L677) | высота поверхности / рельефа | **Surface учитывает воду, Terrain — игнорирует.** Вода ⇔ `Surface > Terrain + 0.25` (приём v82) | O(1) | sim | — |
| `GetTerrainType(x,z)` | [`:684`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L684) | тип грунта | Косметика; на проходимость влияет только через текстуры | O(1) | sim | — |
| `NavUtils.GetPositionsInRadius` / `IsInPlayableArea` / `GetLabel` | [`:1129`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L1129) / [`:1491`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L1491) / [`:1016`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavUtils.lua#L1016) | позиции/флаг/метка листа | Готовая выборка позиций без своей сетки — легальный источник кандидатов | O(n) | sim | — |
| Параметры nav-генерации | [`NavGenerator.lua:41/45/49`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/NavGenerator.lua#L41-L49) | `MaxHeightDifference=0.75`, `MaxWaterDepthAmphibious=25`, `MinWaterDepthNaval=1.5` | Объясняют «гора/вода»: что меш считает обрывом и глубиной | — | — | — |
| Слои footprint-спеков | [`lua/footprints.lua:1–6`](https://github.com/FAForever/fa/blob/0cd0b45/lua/footprints.lua#L1-L6) | `LAND 0x01, SEABED 0x02, SUB 0x04, WATER 0x08, AIR 0x10, ORBIT 0x20` | Слои загружаются только через [`RuleInit.lua:31`](https://github.com/FAForever/fa/blob/0cd0b45/lua/RuleInit.lua#L31) (`doscript '/lua/footprints.lua'`) | — | — | — |
| Примеры спеков | [`footprints.lua:30–32,53`](https://github.com/FAForever/fa/blob/0cd0b45/lua/footprints.lua#L30-L53) | `Vehicle1x1/2x2` (`MaxWaterDepth 0.05`, `MaxSlope 0.75`), `Vehicle5x5` (`Flags=IgnoreStructures`), `Amphibious*` (`MaxWaterDepth 25`), `Water11x11` (`MinWaterDepth 1.5`) | Определяют, «влезет ли» юнит в данную точку по воде/склону | — | — | Спеки — глобальные, юниты модов их наследуют |

### 1.4. Очередь приказов и формации

| API | Где | Что реально возвращает | Гарантии / неизвестное | Стоимость | Сеть | Мод-юниты |
|---|---|---|---|---|---|---|
| `Unit:GetCommandQueue()` | [`engine/Sim/Unit.lua:166`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L166) | `UnitCommand[]` (позиции/цели) | Без ID команд в стоке. **С FA-Binary-Patches** очередь дополняется `commandType, x, y, z, targetId, blueprintId` ([`SimGetCommandQueue.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b5/section/SimGetCommandQueue.cpp)) — этого достаточно для `queueIsOurMove`-сверок | O(длина очереди) | sim | — |
| `UserUnit:GetCommandQueue()` (UI) | [`engine/User/UserUnit.lua:132`](https://github.com/FAForever/fa/blob/0cd0b45/engine/User/UserUnit.lua#L132) | очередь наблюдения | С патчем — поле `ID` ([`OrderIDOutput.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b5/section/OrderIDOutput.cpp)) — для UI-наблюдений; **в sim ID нет** | — | через репликацию наблюдения | — |
| `IsCommandDone(command)` | [`engine/Sim.lua:722`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L722) | bool | По реконструкции [`:916`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L916): `command == nullptr` — «хэндл истёк», **не «прибыл»**. Для групповой `FormMove` приходится подтверждать прибытие самому (см. §3.7) | O(1) | sim | — |
| `IssueFormMove/FormPatrol/FormAttack/FormAggressiveMove(units, pos, formation, degrees)` | [`engine/Sim.lua:880–908`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L880-L908) | ничего (`Does NOT return SimCommand`) | `degrees` — ориентация прибытия (юг=0°, восток=90°). Стационарные фабрики исключаются из состава ([`IssueFormCommandWithFormation:381`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L381)). Формация движка масштабируется `SetScale(unk4C=1.0)` ([`PackFormCommandOrientationLanes:366–381`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L366-L381)) | O(n) | sim | Любые подвижные юниты |
| `IssueClearCommands(units)` / `IssueStop(units)` | [`Sim.lua:818`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L818) / [`:1041`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L1041) | — | `IssueClearCommands` снимает всю очередь (в т.ч. чужие ручные приказы — применять только к своим новым сквадам!) | O(n) | sim | — |
| `Unit:GetRallyPoint()` | [`engine/Sim/Unit.lua:262`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L262) | `Vector` | Главный ориентир модели | O(1) | sim | — |
| `Unit:GetNavigator()` | [`engine/Sim/Unit.lua:234`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L234) | `CAiNavigatorImpl` либо **nil** для immobile | Методы `HasGoodPath`, `GetStatus` (0 Idle/1 Thinking/2 Steering), `AtGoal`, `GetGoalPos` — готовые признаки «движется/застрял» ([`src/moho/ai/`](https://github.com/Draiget/scfa-re/tree/5272103b/src/moho/ai) — по реконструкции) | O(1) | sim | — |
| `Unit:GetCurrentLayer()` / `GetCurrentMoveLocation()` / `IsMoving()` / `IsIdleState()` | [`Unit.lua:183`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L183) / [`:188`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L188) / [`:381–391`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim/Unit.lua#L381-L391) | слой / текущая цель движения / bool | Слой кэшируется при `OnLayerChanged` | O(1) | sim | — |
| `SetCollisionShape('None')` + `DisallowCollisions = true` | [`lua/SimUtils.lua:680–684`](https://github.com/FAForever/fa/blob/0cd0b45/lua/SimUtils.lua#L680-L684), [`lua/sim/Unit.lua:3154–3156`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/Unit.lua#L3154-L3156), [`:1771–1775`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/Unit.lua#L1771-L1775) | — | Так движок **снимает коллизию** у обломков при перестройке, у достроенных апгрейдов и у мёртвых. Чтение чужого состояния законно; самим снимать коллизии чужим объектам **нельзя** (это вмешательство) | O(1) | sim | — |
| `Rect(x0,y0,x1,z1)` | [`engine/Core.lua:380`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core.lua#L380) | rect-таблица | Удобная обёртка для запросов | O(1) | — | — |
| `IsAlly/IsEnemy/IsDestroyed` | [`Core.lua:271/283/277`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core.lua#L271) | bool | `IsDestroyed` — «C-side destroyed/de-allocated»; фильтр мёртвых для §3.2 | O(1) | sim | — |
| `EntityCategoryContains/FilterDown` | [`Core.lua:162/177`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core.lua#L162) | bool / отфильтрованный список | Категорийная фильтрация без ID-хардкода — работает с мод-юнитами | O(n) | sim | — |

### 1.5. Размеры группы: как FAF считает «пятно» формации

Готовый масштаб (не своя сетка — используем движковые константы):

| Факт | Где | Значение |
|---|---|---|
| Мировой шаг сетки формации = `maxFoot + 2` wu | [`formations.lua:814`](https://github.com/FAForever/fa/blob/0cd0b45/lua/formations.lua#L814), [`categorizeUnits.lua:298–301`](https://github.com/FAForever/fa/blob/0cd0b45/lua/shared/formations/categorizeUnits.lua#L298-L301) | e.g. `SizeMax=1` → шаг 3 wu |
| Ширина сетки `GrowthFormation` | [`categorizeUnits.lua:294`](https://github.com/FAForever/fa/blob/0cd0b45/lua/shared/formations/categorizeUnits.lua#L294) | 3..8 колонок (зап. [`Lua:233–251`](https://github.com/FAForever/fa/blob/0cd0b45/lua/shared/formations/categorizeUnits.lua#L233-L251): Land `2.75/2/2.25`, Air `1.3/2/1`, Sea `1.75/4/1.15`) |
| `mMaxSize` формации | [по реконструкции `:2893`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L2893) | `max(SizeX,SizeZ)`; воздух — среднее |
| Масштаб RunScript-смещений | [по реконструкции `:2554–2570`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L2554-L2570) | `×mScale(=1.0) × поворот × (mMaxSize + 2)` |
| Спираль подмены слота | [по реконструкции `FindSlotFor:3879–3907`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L3879-L3907) | ≤2000 проб квадратной спиралью; air/Guard/mScale<1 — мимо слотов |
| Проверка «слот свободен» | [по реконструкции `FormationSlotIsFree:1105`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L1105) + [`PosIsFree:3942`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L3942) | `FitsAt ∧ CanMoveAt ∧ IsWithin(maxSize) ∧ PosIsFree` (по слоям) |
| Порог «прибыл» формации | [по реконструкции `:3754`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L3754) | `max(mMaxSize·2, speed·0.25..0.67)` |

**Оценочные спаны (мок-прогон реального `formations.lua` в Lua 5.2; мир ≈ слот-спан × (maxFoot+2)):**

| Состав | GrowthFormation | AttackFormation |
|---|---|---|
| 4 × UEL0201 (1×1) | ≈ 3×0 слота ≈ 9×0 wu | — |
| 10 × UEL0201 | ≈ 3×2 слота ≈ 9×6 wu | — |
| 20 × UEL0201 | ≈ 4×3 слота ≈ **12×9 wu** | ≈ 9×1 слота ≈ 27×3 wu |
| 8 танков + 4 бота | ≈ 3×2 слота ≈ 9×6 wu | — |
| 12 × UAA0203 (воздух, foot=2) | ≈ 4.12×2.75 слота ≈ **16.5×11 wu** | ≈ 38.5×5.5 слота ≈ **154×22 wu** |

Мок — оценка (трансляция LuaPlus→5.2 + эмуляция категорий), множитель `maxFoot+2` подтверждён
реконструкцией движка; игровые замеры — по плану §4. Ключевой следствие: **пятно стоянки группы
растёт как √n по площади** (компактный рост), а нелинейно — `stagingRadius` v82 (`max(5, largest·√n·0.9+3)`)
уже использует эту природу.

---

## 2. Оценка кандидатов стоянки: три варианта

Общая рамка (без своей сетки слотов): кандидаты — конечный набор точек вокруг rally; для каждой
оценивается «влезает ли пятно группы», «свободно ли от чужих», «достижимо ли»; победитель
ранжируется, группа удерживается на выбранной точке с локальными **резервами** (только своих
сквадов, без глобального состояния). Пятно группы = bbox из §1.5 плюс юнит-отступы
(`max(Size, skirtExtent)` по каждому юниту — читать `GetCollisionExtents`, не строить свою сетку).

### Вариант A — «Радиальные кандидаты + прямоугольный тест» (базовый, дешёвый)

- **Кандидаты:** до 8 фиксированных смещений по кругу радиуса `R = min(30, r_group·2 + 4)` вокруг
  rally + центр (как v82 [`STAGE_OFFSETS:228`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L228),
  [`stagingRadius:238`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L238));
  при `includeCenter` — до 25 точек (сгущение к центру).
- **Тест точки:** (1) `GetUnitsInRect(rect пятна + margin)` — чужие/любые юниты → штраф по числу и
  «важности» (стройка/фабрика > мобильные); (2) `GetReclaimablesInRect` — обломки как мягкий штраф;
  (3) вода (`Surface−Terrain > 0.25`) — стоп-фактор для сухопутных; (4) `Unit:CanPathTo` лидера —
  достижимость (комплемент: `NavUtils.CanPathTo`, если меш есть).
- **Ранжирование:** `score = w1·занятость + w2·дистанция(rally→точка) + w3·проход фабрики (dist до
  roll-off) + w4·вода/уклон`. Побеждает минимум; при полной занятости — минимум штрафа, не отказ.
- **Стоимость:** ≤1 `GetUnitsInRect` + ≤1 `GetReclaimablesInRect` + ≤1 `CanPathTo` на кандидата;
  ≤25 кандидатов на группу; path-проверки из бюджета `PATH_CHECKS_PER_TICK = 8`
  ([`:257`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L257)).
- **Минус:** прямоугольник группы грубее поэлементного AABB (пустые углы считаются занятыми).

### Вариант B — «Поэлементный AABB по юнитам группы» (точный, средний)

- Как A, но вместо одного rect пятна — по каждому юниту группы его AABB в позиции-кандидата
  (позиция = `точка + смещение юнита в формации`; смещения можно получить из готового прогона
  `GrowthFormation` — Lua-функция [`formations.lua:698`](https://github.com/FAForever/fa/blob/0cd0b45/lua/formations.lua#L698),
  уже прогнана моком §1.5; это **не** своя сетка, а переиспользование движковой).
- Пересечение «AABB юнита группы» × «AABB чужого из `GetUnitsInRect`» — попадание; дальше то же
  ранжирование.
- **Стоимость:** 1 `GetUnitsInRect` по bbox пятна + O(n·m) парных тестов (n ≤ 20, m ≤ 30 → ≤600
  сравнений — дёшево, без дополнительных запросов мира).
- **Плюс:** убирает «ложную занятость» пустых углов; минус — нужен стабильный порядок юнитов для
  сопоставления со смещениями (сортировка по EntityId).

### Вариант C — «Мягкий скоринг с кольцами расширения» (для плотной базы)

- Как B, но при `score_min > порога` не отказ, а **расширение радиуса** следующим кольцом
  (`R, R+8, R+16`, максимум 3 кольца), с штрафом `+distance`; итоговая точка может легально
  перекрывать чужих **мобильных** (они растолкаются), но никогда — фабрики, стоящих/строящихся,
  и проход фабрики.
- Резервы соседей: `stagingReservations` v82 ([`:220`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L220))
  с сепарацией `r1+r2+2` — два сквада не возьмут одну точку; запись резерва — **до** отправки
  приказа (v82 уже пишет `'staging'` до `IssueFormMove`, `StageFactoryExit:462–521`).
- Это единственный вариант, где «занято» — не бинарный стоп.

### Бюджет и верхние границы (норматив)

| Лимит | Значение | Источник/обоснование |
|---|---|---|
| Кандидатов на группу | ≤ 25 (8 смещений + центр + уплотнение) | v82 `includeCenter`→25; спираль движка ограничена 2000 пробами, нам хватает порядка меньше |
| Групп в обработке за тик | ≤ 8 | v82 `STAGE_MAX_BATCH:225` |
| Path-проверок за тик (все группы) | ≤ 8 | `PATH_CHECKS_PER_TICK:257`; сертификат пути живёт 900 тиков (`PATH_CERTIFICATE_TICKS:258`) |
| Запросов мира за тик | ≤ 8 групп × (1–2 rect) = ≤ 16 `GetUnitsInRect`-класса вызовов | rect-запросы дешёвые (§1.1); **никаких** сканов всей карты |
| Зонирование | группа не уезжает дальше `min(30, r·2+4)` от rally; `>30` → отказ `oversized` | v82 `stagingRadius:238`; ТЗ «нельзя уезжать далеко» |
| Переоценка | каждые 30 тиков, резерв `expires = tick+150` | v82 `STAGE_INTERVAL:222`, dispatch `:1387` |

### Почему плотная база не блокирует всё

1. **Мягкий скоринг, а не «стоп при occupied>0»** (вариант C): при полной занятости выбирается
   наименьшее из зол, а не отказ.
2. **Статичные и мобильные взвешены по-разному**: чужие мобильные, стоящие у нашей rally, —
   временное явление (они уедут); штраф за них ниже, чем за стройку/фабрику.
3. **Фолбэк без смены rally**: если ни один кандидат не прошёл порог — группа остаётся в
   `held`/продолжает отъезд от фабрики (`STAGE_DELAY=30`, `STAGE_TIMEOUT=600`), rally **не**
   переносится и очередь фабрики **не** трогается.
4. **Локальные резервы** предотвращают взаимные наезды сквадов без глобальных сканов —
   сложность константна на группу.
5. **Воздух не соревнуется за землю** (разные слои `FormationSlotIsFree`) — плотность земли не
   блокирует авиа-сквады.

---

## 3. Контрпримеры: что модель видит, что делает, чего не знает

### 3.1. Ложная «свободная область»

- **Видит:** `GetUnitsInRect(rect пятна)` пуст.
- **Но там:** обломки/камни (`GetEntitiesInRect`/`GetReclaimablesInRect` — юниты их не показывают);
  юнит с коллизией `'None'` (недостроенный апгрейд [`Unit.lua:3154–3156`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/Unit.lua#L3154-L3156),
  мёртвый [`:1771–1775`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/Unit.lua#L1771-L1775) — но они *наоборот* не мешают);
  юнит в трюме транспорта; недостроенное здание малого footprint, но большой `SkirtSize`
  ([`UnitBlueprint.lua:1256–1259`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Core/Blueprints/UnitBlueprint.lua#L1256-L1259)).
- **Делает:** назначает точку → формация приходит и толкается/встаёт вплотную.
- **Не знает:** содержимое обломков и «пустых» коллизий. **Компенсация:** добавить
  `GetReclaimablesInRect` мягким штрафом (0.5× от юнита), учитывать `SkirtSize` для строящихся.

### 3.2. Ложная «занятость»

- **Видит:** в rect — юнит (например, мёртвый ещё не удалён из выборки, `IsDestroyed` уже true;
  или со снятой коллизией при апгрейде).
- **Делает:** штрафует точку, уходит от rally (нарушение ТЗ «нельзя далеко»).
- **Не знает:** что коллизия снята (`DisallowCollisions=true`) и место физически свободно.
- **Компенсация:** фильтровать `IsDestroyed(u) or u.Dead` и юниты с `GetFractionComplete < 1`
  **в фазе чтения** (не трогая их); вес строящихся — ниже стоящих.

### 3.3. Два соседних сквада

- **Видит:** оба сквада у одной rally (смежные фабрики), оба ищут стоянку в один тик.
- **Гонка:** если резерв пишется после отправки приказа — оба выбирают одну точку.
- **Не знает:** о планах соседа вне общего состояния.
- **Компенсация:** атомарный порядок «резерв → приказ» (v82 пишет `'staging'` ДО `IssueFormMove`,
  `StageFactoryExit:462–521`); сепарация резервов `r1+r2+2`; при конфликте второй сквад берёт
  следующий кандидат (курсор `STAGE_OFFSETS` со сдвигом по group-индексу — без глобального скана).

### 3.4. Помощники с разными заводами

- **Видит:** у чужой/своей фабрики стоят ассистенты (инженеры, стоящие юниты), рядом — их
  собственные сквады с другой rally.
- **Делает (по ТЗ-запретам):** **не рекрутирует** стоящих у фабрики и инженеров; их считает
  препятствием; чужих не трогает; свои отправленные сквады не переназначает.
- **Не знает:** уедут ли стоящие (roll-off) через 5 тиков или стоят навсегда.
- **Компенсация:** стоящие у фабрики — «мягкое» препятствие с коротким горизонтом (переоценка
  через `STAGE_INTERVAL=30`); стоянка группы не должна перекрывать roll-off-направление
  (`CalculateRollOffPoint`, [`FactoryUnit.lua:314`](https://github.com/FAForever/fa/blob/0cd0b45/lua/sim/units/FactoryUnit.lua#L314)).

### 3.5. Динамический объект

- **Видит:** снимок занятости в момент оценки; патруль/транзитный сквад пересекает зону через
  20 тиков.
- **Не знает:** будущих траекторий чужих; знает только `IsMoving`/`bp.Physics.MaxSpeed`.
- **Компенсация:** для движущихся (`IsMoving`) — запас `0.5 · MaxSpeed · horizon(30 тиков)` на
  каждую сторону rect теста; резерв `expires=tick+150` → переоценка точки, если она «протухла».

### 3.6. Гора и вода

- **Видит:** `NavUtils.CanPathTo → 'DestinationUnpathable'` для горы; `Surface > Terrain + 0.25`
  для воды.
- **Не знает:** пройдёт ли конкретный юнит группы (amphibious vs vehicle: `MaxWaterDepth 25` vs
  `0.05`, [`footprints.lua:30–32`](https://github.com/FAForever/fa/blob/0cd0b45/lua/footprints.lua#L30-L32));
  для смешанных групп (амфибия + лодка) единой «сухопутной» точки нет.
- **Компенсация:** тест точки — по **худшему** юниту группы (фильтр по слоям/спекам), либо
  раздельные стоянки по слоям (`FormationSlotIsFree` тоже layer-раздельный). Для «высокой» точки —
  `Unit:CanPathTo` каждого слоя представителя; NavUtils-меш при отсутствии AI-мозгов недоступен —
  фолбэк на `Unit:CanPathTo` (§1.3).

### 3.7. Ручной Stop (и вообще ручные приказы)

- **Видит:** очередь группы изменилась не-нашим приказом (сверка `queueIsOurMove`/бейзлайна,
  [v82 `:118–150`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L118-L150);
  сток-очередь без ID — сравниваем типы/позиции; с FA-Binary-Patches — `commandType/x/y/z`).
- **Делает:** отпускает группу (`playerOverride` [v82 `:139`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L139)),
  освобождает резерв; **не** тянет юнитов обратно; при смене rally — отпускает все `g.units`
  (`native_rally_adopted`, [v82 `:1162–1193`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L1162-L1193)).
- **Не знает:** намерений игрока; `IsCommandDone` не равен «прибыл» (§1.4) — прибытие подтверждаем
  дистанцией/`GetCurrentMoveLocation`, как v82 (`settle`, `departure age≥20∧dist≥36`, таймаут 600).
- **Закон ТЗ:** ручные приказы не перехватываются и очередь фабрики не перестраивается — модель
  живёт только со своими сквадами и своим отправлением.

---

## 4. План проверок

### 4.1. Mock-регрессии (быстрые, без игры)

1. **Спаны формаций** (Python + `lupa`, трансляция LuaPlus→5.2 — готовый стенд `run4.py`-типа):
   зафиксировать таблицу §1.5 как регрессию; добавить составы: 20 UEL0201, 8+4 смешанный,
   12 UAA0203, 20×UEL0303 (foot=1.2→2), UEL0401 (foot 5, `SizeMax=5`); критерий опровержения
   модели спана — расхождение с игровым замером > 25% (тогда множитель `maxFoot+2` пересматривается).
2. **Геометрия кандидатов** (чистый Python, без Lua): сетка занятости 100×100 wu, фикстуры
   «фабрика у обрыва», «2 сквада», «плотная база» — проверить выбор точки, лимиты (25 кандидатов,
   8/тик) и неизменность rally.
3. **Существующие 545 тестов мода** — прогнать после любых правок
   (`cd tests && PYTHONPATH=/tmp/pylib:. python3 -m unittest discover -s . -p 'test_*.py'`;
   без `lupa` — 37 ImportError, это ожидаемо).

### 4.2. Игровые тесты (SP, затем MP/replay)

Сценарии один-в-один из §3 (на своей карте: перешеек, вода у rally, склон, плотная застройка):

| # | Сценарий | Критерий успеха |
|---|---|---|
| 1 | Обломки/камни на предполагаемой стоянке | точка смещается, юниты не толкаются > 30 тиков |
| 2 | Мёртвый/апгрейд-юнит в зоне | точка не уходит от rally > допуска (12 wu) |
| 3 | Две смежные фабрики, одновременный выпуск | резервы не пересекаются (`r1+r2+2`), обе группы у своих rally |
| 4 | Ассистенты у чужой фабрики | ни один ассистент не рекрутирован, очередь фабрики не изменена |
| 5 | Патруль через зону стоянки | переоценка в `STAGE_INTERVAL`, без зацикливания приказов |
| 6 | Rally у воды/склона, смешанная группа | вода исключена; `CanPathTo` подтверждён для худшего юнита |
| 7 | Ручной Stop в момент стейджа | группа отпущена, резерв освобождён, повторных приказов нет |

**Критерии опровержения (гипотеза «staging улучшает» отвергается, если):**
- в ≥3 из 5 replays группа стоит на проходе фабрики > 30 тиков;
- rally «уплывает»: расстояние группы до rally > 12 wu более 10% времени наблюдения;
- смен стейджа > 5 на группу за 600 тиков (зацикливание приказов);
- расхождение MP-клиентов по итоговому положению (sim-состояние должно быть детерминированным —
  replay-воспроизводимость обязательна).

**Диагностика — ограниченная (ТЗ):** одна строка лога на событие стейджа (выбор точки, конфликт
резерва, таймаут), без дампов позиций; только собственные тестовые игры; чужие логи не публикуются.

**Производительность:** профиль по бюджетам §2 (≤8 path/тик, ≤16 rect-запросов/тик, ≤8 групп/тик);
замер на 3-минутном сценарии «6 фабрик, непрерывный выпуск» — суммарное время Lua-тиков мода не
растёт с числом чужих юнитов на карте (иначе есть скрытый скан).

### 4.3. MP/replay

- То же, что SP, но 2 игрока: синхронность (staging работает только в sim — клиентские
  наблюдения не участвуют), реплей воспроизводим побитово по логам событий.
- Отдельно: игрок с более слабым ПК не должен влиять на выбор точек (никаких UI-вызовов в логике).

---

## 5. Реализуемость: мод против патча движка

### 5.1. Модом в текущем FAF — да, с оговорками

| Нужно | Мод-API | Оговорка |
|---|---|---|
| Размеры юнитов/группы | `GetBlueprint().Footprint.SizeMax`, `GetCollisionExtents` + готовые спаны формаций | Свою сетку слотов строить не нужно (и запрещено) — переиспользуем `GrowthFormation`/константы `maxFoot+2` |
| Занятость | `GetUnitsInRect` + `GetReclaimablesInRect` | Нет кругового запроса — работаем rect-ами пятна (это и есть бюджет) |
| Достижимость | `Unit:CanPathTo` (+ `NavUtils`, если меш есть) | Без AI-мозгов меша нет — обязателен фолбэк |
| Резервы сквадов | sim-таблица мода (`stagingReservations`) | Локальная, без глобальных сканов |
| Своя очередь приказов | `IssueFormMove` и др. | **Не** трогать очередь фабрики и ручные приказы — только свои отправленные сквады |
| Идентичность приказов | сток-очередь без ID | Сверка по типам/позициям (`queueIsOurMove`); это уже работает в v82 |
| Прибытие/остановка | `GetCurrentMoveLocation`, дистанции, `GetNavigator().AtGoal` | `IsCommandDone` ≠ «прибыл» (§1.4) — детектор прибытия свой, по дистанции |

**Всё, что требует ТЗ, реализуемо модом.** v82 уже содержит каркас: `stagingReservations`
([`:220`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L220)),
`pathProbe` с бюджетом [`:257–328`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L257-L328),
`safeStagingPoint` [`:329–461`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L329-L461),
`StageFactoryExit` [`:462–521`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L462-L521),
`Tick`-бюджет [`:1808+`](https://github.com/IntenceResearching/PlatoonSquadGenerator/blob/7e30aac2/mods/current/PlatoonSquadGenerator/lua/runtime.lua#L1808).

### 5.2. Патч движка — только для точности/диагностики

FA-Forever/FA-Binary-Patches (`b8f962b5`) даёт: `commandType/x/y/z/targetId/blueprintId` в sim-очереди
([`SimGetCommandQueue.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b5/section/SimGetCommandQueue.cpp)),
`ID` в UI-очереди ([`OrderIDOutput.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b5/section/OrderIDOutput.cpp)),
`ForceAltFootprint` ([`EntityGetFootprint.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b5/section/EntityGetFootprint.cpp)),
`SetNavigatorPersonalPosMaxDistance` ([`PathfindingTweaks.cpp`](https://github.com/FAForever/FA-Binary-Patches/blob/b8f962b5/section/PathfindingTweaks.cpp);
в FAF он уже алиасится — [`simInit.lua:602–603`](https://github.com/FAForever/fa/blob/0cd0b45/lua/simInit.lua#L602-L603) ставит 9999).
Но: патч требует форка/обновления клиента, а ТЗ-функционал от него не зависит — очереди и так
достаточно для `queueIsOurMove`. Патч оправдан позже, если mock/игровые тесты покажут, что сверка
по позициям ложно срабатывает (§4, критерии опровержения).

### 5.3. Рекомендация следующего шага

1. **Взять вариант A (+ элементы C) и встроить в v82-каркас**: `safeStagingPoint` дополнить
   мягким скорингом (обломки, движущиеся, строящиеся), сохраняя лимиты §2 и порядок
   «резерв → приказ». Без новых тиков и глобальных сканов.
2. **Прогнать mock-регрессии §4.1** (спаны + геометрия) — они дешёвые и сразу проверяют
   «пятно группы».
3. **Сыграть 7 сценариев §3** (SP, потом MP/replay), сверить с критериями опровержения.
4. **И только затем** — вопрос точности (`ID` команд, `ForceAltFootprint`) через FA-Binary-Patches.

Не делать: свою сетку слотов, свой pathfinding, глобальные сканы, перехват ручных приказов,
перестройку очереди фабрики, вмешательство в отправленные сквады.

---

## Приложение. Ключевые цитаты (быстрая навигация)

- Масштаб слота: [`formations.lua:814`](https://github.com/FAForever/fa/blob/0cd0b45/lua/formations.lua#L814)
  `ringSpacing = (smallestFootprint + 2) / (largestFootprint + 2) -- A distance of 1 in formation coordinates is translated to (largestFootprint + 2) world units.`
- Медианный размер сетки: [`categorizeUnits.lua:286`](https://github.com/FAForever/fa/blob/0cd0b45/lua/shared/formations/categorizeUnits.lua#L286)
  `smallestFootprints[group] = fs -- Base the grid size on the median unit size to avoid a few small units shrinking a formation of large untis`
- Footprint по умолчанию: [`Blueprints.lua:1050`](https://github.com/FAForever/fa/blob/0cd0b45/lua/system/Blueprints.lua#L1050)
  `local function GetFoot(bp, axis) return math.ceil(bp.Footprint and bp.Footprint[axis] or bp[axis] or 1) end`
- Вода: [`engine/Sim.lua:664/677`](https://github.com/FAForever/fa/blob/0cd0b45/engine/Sim.lua#L664) —
  `GetSurfaceHeight` (учитывает воду) против `GetTerrainHeight` (игнорирует).
- Коллизия расширяется до юбки: [`UnitCollision.inl:20–24`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/unit/core/UnitCollision.inl#L20-L24)
  `skirtExtentX = fabs(SkirtOffsetX) + SkirtSizeX; Extent = 0.5 * max(SizeX, skirtExtentX)` (по реконструкции).
- Прибытие формации: [`CAiFormationInstance.cpp:3754`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/ai/CAiFormationInstance.cpp#L3754)
  `arrivalThreshold = max(mMaxSize * 2, speed * 0.25..0.67)` (по реконструкции).
- `IsCommandDone`: [`CCommandLuaFunctionRegistrations.cpp:916`](https://github.com/Draiget/scfa-re/blob/5272103b/src/moho/sim/CCommandLuaFunctionRegistrations.cpp#L916)
  `lua_pushboolean(state->m_state, command == nullptr);` — «хэндл истёк», не «прибыл» (по реконструкции).
