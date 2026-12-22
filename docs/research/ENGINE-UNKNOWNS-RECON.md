# Разведка: знает ли движок то, что PSG называет `unknown_*`

**Задание:** `docs/handoff/OUTSOURCE-ENGINE-UNKNOWNS-2026-12-22.md`.
**Код мода, ZIP, логи и чужие документы не менялись** — только этот отчёт.

**Источники**

| Источник | Версия | Роль |
|---|---|---|
| `FAForever/fa` | `f643861f1a37c4f7d72d66582d7cd495c442a515` (игра 3841, коммит партии) | первоисточник Lua |
| `Draiget/scfa-re` | `b0bf0d6d4acf4f4891f9205f09cef89e6f7d0197` | **реконструкция C++, не оригинал**; у авторских замен — комментарии в коде |
| `FAForever/FA-Binary-Patches` | HEAD `b8f962b56d62271301041801eb7390f1fd582135` (2026-11-11) | зафиксирован, содержимое **не изучалось** |
| Логи `docs/playtests/logs/28306922/` | три файла, счётчики идентичны (по 3617 `unknown_size`) | единственное наблюдение за игрой |

Подписи: **[факт]** — подтверждено двумя источниками или прямым наблюдением; **[реконструкция]** — только C++-реконструкция (один источник); **[гипотеза]**; **[не установлено]**.

---

## 1. Итог (полстраницы)

Движок в подавляющем большинстве случаев **знает ответ**, а мод спрашивает не так или считает известное «неизвестным»:

1. **Размер.** Движок дополняет нулевой Footprint (`ceil(SizeX/Z)`) и Skirt (`max(Skirt, Footprint)`) и пишет дополненные значения обратно в Lua-таблицу blueprint'а — `GetBlueprint()` отдает уже обработанное значение **[реконструкция, цепочка прослежена от начала до конца]**. Мод читает `Physics.SkirtSizeX/Z` и падает в `unknown_size` в трех случаях: (а) значение действительно `<=0`/`NaN`/`>90`, (б) чтение бросило исключение, (в) структура — **нулевой завод авианосца `<bp>ef`**, у которого нулевой размер — это **точный ответ движка «места не занимает»**, а не неизвестность. Ответ «ноль» надо **пропускать**, а не объявлять неизвестным.
2. **Позиция.** Уничтоженный объект: `GetPosition()` возвращает `{0,0,0}` (ловушка!), `GetBlueprint()` — `nil`, `GetEntityId`/`GetCollisionExtents`/`GetArmy`/`IsUnitState`/`GetCommandQueue` — бросают ошибку **[реконструкция; факт ошибки `GetEntityId` подтверждён логом: 12 строк `runtime.lua(1471)` + 55 `domain_visual_prototype.lua(7520)`]**. Расхождение E-5 объясняется тем, что текст ошибки общий для всех «FromLua»-чтений, а лога `game_28269179` в репозитории нет — какое именно чтение упало в E-5, **не установлено**.
3. **Судьба заказа и чужие постройки.** Здесь движок действительно **не хранит** нужного: запись очереди команд содержит только `commandType/x/y/z/targetId/blueprintId` — **provenance («кто заказал») нет** **[реконструкция]**, `IssueBuildFactory` **всегда** возвращает `nil` (115 из 115 вызовов в партии — `ok=true type=nil`) **[факт: лог + реконструкция]**, а состояние «юнит застрял» в `EUnitState` отсутствует (46 состояний, `Stuck` нет) **[реконструкция]**. Эти `unknown_*` остаются fail-closed, но их надо называть честно: не «неизвестно», а «движок не хранит источник» / «не наблюдается старт».
4. **Занятое место считать самому не нужно.** Из sim-Lua доступны `CAiBrain:CanBuildStructureAt` (занято ли место под здание, 3 стадии, документированное «may return false positives»), `NavUtils.CanPathTo` (проходимость по слою, дешёвая проверка по label'ам), `Unit:CanPathTo` (навигатор самого юнита). Всё детерминировано в симе.
5. **Из «неизвестного» движка в партии ничего нельзя вытащить по 3617 отказам напрямую** — мод не пишет ID объекта. Сильный кандидат `urs0303ef`/`<bp>ef` подтверждён механизмом (ef создаётся, `STRUCTURE+FACTORY`, размер 0, следует за носителем), но **прямого доказательства в логе нет**, и хронология не сходится полностью (см. 2.7) — это **гипотеза**, а не факт.

---

## 2. Шесть зацепок части A

### A1. Дополняет ли движок размеры и видит ли Lua дополненное? — **подтверждена [реконструкция]**

Цепочка (scfa-re `b0bf0d6`, пути от корня `src/moho/`):

1. FAF Lua: загрузка `lua/system/Blueprints.lua:1284–1310` — `PreModBlueprints → ModBlueprints → RunModBlueprintFunctions → PostModBlueprints → RegisterAllBlueprints` (:1307), дальше `original_blueprints=nil`; вызов `RegisterUnitBlueprint` на каждый юнит **[факт, fa f643861]**.
2. `sim/SimLuaFunctions.cpp:548–559` `RegisterUnitBlueprintFromState` → `CreateOrGetUnitBlueprintFromState` → `InitUnitBlueprintFromLua` (`SimLuaFunctions.cpp:448–463`):
   - `SCR_LuaBuildObject` — Lua → C++;
   - `blueprint->OnInitBlueprint()` — `entity/REntityBlueprint.cpp:128–143`: нулевой `Footprint.SizeX/Z = ceil(SizeX/Z)` (`RoundExtentUpToCellCount`, :90–95, это встроенный `ceil`); `resource/blueprints/RUnitBlueprint.cpp:464–465`: `SkirtSizeX = max(SkirtSizeX, Footprint.SizeX)` (и :456–462 — положительные `SkirtOffset` обнуляются);
   - **`SCR_RObjectToLuaMerge(resolved, luaBlueprint)`** (`lua/CScrLuaObjectFactory.cpp:1077–1148`) — рекурсивная запись C++-полей **обратно в ту же Lua-таблицу**. Это и есть write-back.
3. `sim/RRuleGameRules.cpp:516–546` `SynchronizeBlueprintTable` — копирует `__blueprints` из rules-состояния в root **один раз** (firstPublish), по ординалам.
4. `Entity:GetBlueprint()` = `RBlueprint::GetLuaBlueprint` (`resource/blueprints/RBlueprint.cpp:179–189`) — `__blueprints[ordinal]`, та самая слитая таблица.

**Итог:** Lua видит дополненные значения **[реконструкция]**. Тестов на write-back в репо нет, retail- exe не вскрывался — **для retail это остаётся одним источником**.

**Косвенные подтверждения (не заменяют второй источник):**
- `lua/sim/Unit.lua` `GetSkirtRect` (:419–431) читает `physics.SkirtOffsetX`, `physics.SkirtSizeX`, `footprint.SizeX` **без nil-проверок** — при отсутствии write-back арифметика с `nil` упала бы на бп без `SkirtOffsetX` (таких STRUCTURE/FACTORY в f643861 — 12, см. 2.2);
- `SimUtils.lua:594/606`, `utilities.lua:74`, `StructureUnit.lua:325/351` — ваниль вызывает `GetSkirtRect`/`SkirtSizeX` в горячих путях размещения и `FlattenSkirt`;
- `lua/system/UnitBlueprint.lua:1207–1209` — `---@field SkirtSizeX number` объявлен как обязательное поле;
- ~236 комментариев в `.bp` вида «Engine adds builder footprint max size and target skirt max size»;
- README `scfa-re` заявляет replay parity — **косвенно**, не доказательство write-back.

**Что именно не доказано:** идентичность поведения retail-exe; что merge покрывает `SkirtSizeX` именно у модовых (не ванильных) бп — модовые bp партии недоступны.

### A2. «Ноль» как точный ответ; подозреваемый `urs0303ef` — **механизм подтверждён, виновник — гипотеза**

**Факт (f643861):**

- `lua/system/blueprints-units.lua:711–783` `PostProcessUnitWithExternalFactory`: для каждого бп с полем `ExternalFactory` создаётся `<BlueprintId>ef` копией `zxa0002` (:714), с подстановкой Economy/иконок/категорий (:719–747).
- `units/ZXA0002/ZXA0002_unit.bp`: `Categories = STRUCTURE, TECH3, FACTORY, …, EXTERNALFACTORYUNIT, UNSPAWNABLE`; `SizeX/Y/Z = 0`, `Footprint.SizeX/Z = 0`, `OccupancyCaps = 0`, поля `Skirt*` отсутствуют.
- Список бп с `ExternalFactory` в `units/` — **ровно 7**: `UAA0310` (Czar), `UAS0303`, `UAS0401`, `UEL0401`, `UES0401`, `URS0303`, `XSS0303`. **`URA0303` и `UES0303` — без ExternalFactory** (проверено grep'ом по файлам).
- `lua/defaultcomponents.lua:848–905` `ExternalFactoryComponent`: :880 `blueprintIdExternalFactory = blueprint.BlueprintId .. 'ef'`, :902 `CreateUnitHPR(...)` — **ef-юнит создаётся в мире**, :903 `AttachTo(anchorUnit, -1)` — **прикрепляется к носителю** и следует за ним.
- `lua/sim/units/ExternalFactoryUnit.lua`: `CanTakeDamage=false`, `CanBeKilled=false`, mesh скрыт — «невидимый» завод.

**Что видит Lua и что считает движок для ef:**

- `OnInitBlueprint`: Footprint `ceil(0)=0`, Skirt `max(0,0)=0` → после write-back Lua видит `SkirtSizeX=0` (или `nil`, если поле не слито — оба варианта ловятся модом) → `rt:805` `x<=0` → `unknown_size`.
- Занятость: footprint-прямоугольник ef нулевой; движок сам отбрасывает такие в своей проверке занятости — `COGrid.cpp:2392+` `COGrid_RectHasBlockingUnit` требует `unitSkirtRect.x1 > unitSkirtRect.x0` (и по Z), т.е. вырожденный rect **не блокирует** **[реконструкция]**.
- **Виден ли ef в `GetUnitsInRect`?** Да, по реконструкции: коллизия строится из `SizeX/Y/Z` (`Entity.cpp:512–530` `BuildBlueprintCollisionBox`, extent = Size×0.5 → нулевой бокс), квантование `func_AABoxToRect` (`COGrid.cpp:2374–2386`) даёт `maxCell = (ceil(Max)+3)>>2` — даже для точки ширина rect ≥ 1 клетки, форма привязана в ячейку (`CollisionShape.h:35–36`) → gather её вернёт. **Один источник (реконструкция), не проверено на игре.**

**Правда ли, что такой объект «не занимает места и его надо просто не учитывать»?** — **Да, для нулевой площади** **[реконструкция, два независимых места кода: нулевой footprint-rect + проверка `x1>x0` в `COGrid_RectHasBlockingUnit`]**. Это не «неизвестность», а валидный нулевой ответ; мод должен пропускать объекты с нулевой площадью, а не останавливать сборку.

**Список ванильных STRUCTURE/FACTORY по Skirt (скан 606 `*_unit.bp`, 387 с STRUCTURE/FACTORY; `/tmp/bp_scan.json`):**

| Группа | Кол-во | IDs | Что посчитает движок → что увидит Lua |
|---|---|---|---|
| `SkirtSizeX` отсутствует | **3** | `XSC0001` (Seraphim Test Unit), `XSC9002` (Jammer Crystal), `ZXA0002` (Mobile Factory) | `max(0, fp)`: у XSC0001/XSC9002 fp=3 → **3**; у ZXA0002 fp=0 → **0** |
| `SkirtSizeX = 0` | **90** | `UEB5204` (Concrete) + `XEC8001–8020, XEC9001–9005/9008–9011, XRC8001–8020, XRC8101–8120, XSC8001–8020` (стены/декор) | `max(0, fp)` = **fp ≥ 1** → Lua видит ≥1, мод не падает |
| `SkirtSizeX > 90` | **0** | — | — |
| без `SkirtOffsetX` | **12** | те 3 + `DRLK005, UEC1904–1907, XRL0002–0005` | движок пишет `SkirtOffset=0` (clamp :456–462) → Lua видит 0 |
| `FACTORY` всего | 71 | skirt ванильных фабрик 8–15 | ок |

Все 93 «неудобных» бп, **кроме линии ZXA0002**, после write-back дают Lua `Skirt ≥ 1` → мод с ними не падает. Падает только нулевая линия (ZXA0002 и его ef-потомки) — либо бп, у которых fp тоже 0.

**Модовые юниты партии 28306922 (отдельно):** активные моды по логу (`game_28306922.log:1932–1960`): *Platoon Squad Generator v126, Campaign AI Overhaul, Low Commander Upgrades Costs, No Unit Cap, Roguelike Mode, 1.3x Build Range, Supreme Commander Domain*. Их `.bp` **недоступны** (нет в репозитории) → их Skirt/Size **не установлено**. Скан ванильных бп модовых покрыть не может — это отдельный открытый источник `unknown_size`.

### A3. «Нет позиции» и расхождение E-5 — **объяснено частично**

Два разных режима разрешения handle (scfa-re, `src/moho/script/CScriptEvent.cpp`):

- `SCR_FromLua_Entity` (:2338–2363): слот `SCR_ScriptObjectSlot` пуст/`=nullptr` → `luaL_error(kDestroyedGameObjectError)` — **бросает**.
- `SCR_FromLuaNoError_Entity` (:2436–2452): мёртвый/чужой → `nullptr` — **не бросает**.

Какой режим у какого вызова (все — реконструкция):

| Вызов | Тело | Мёртвый handle |
|---|---|---|
| `GetPosition()` | `SimLuaFunctions.cpp:2322–2345`, NoError | **`{0,0,0}`** (новая таблица нулевого Vector3) |
| `GetPositionXYZ()` | `SimLuaFunctions.cpp:2400+`, FromLua | ошибка |
| `Entity:GetBlueprint()` | `entity/EntityLuaFunctions.cpp:989–1003`, NoError | **`nil`** |
| `GetEntityId()` | `EntityLuaFunctions.cpp:2104–2120`, FromLua | ошибка |
| `GetCollisionExtents()` | `SimLuaFunctions.cpp:2456–2486`, FromLua | ошибка |
| `GetArmy()` | FromLua | ошибка |
| `GetFractionComplete()` | `EntityLuaFunctions.cpp:1665–1676`, FromLua | ошибка |
| `IsUnitState(name)` | `unit/core/UnitLuaGetters.cpp:1602–1624`, `SCR_FromLua_Unit` FromLua | ошибка |
| `GetCommandQueue()` | `UnitLuaGetters.cpp:1272–1303` | ошибка `kUnitGetCommandQueueInvalidUnitError` |
| `Unit:GetSkirtRect()` (Lua) | `lua/sim/Unit.lua:419–431` → `GetPositionXYZ` | ошибка |

**Факт по логу:** «Game object has been destroyed» в `game_28306922.log` — 70 строк: 55 × `domain_visual_prototype.lua(7520)` (мод Supreme Commander Domain), **12 × `runtime.lua(1471)` = `diagnosticId → GetEntityId()`** (traceback: фаза `upgrade_inherited`, `PSG_UPGRADE`), 1 × `runtime.lua(4547/4548)` = AutoScan `record.producer:GetEntityId()` на уничтоженном producer (`ID:101 BpName:xsl0201`), 2 × `faf_coop_kael(501)`. **Вывод: ритейл-функция `GetEntityId` бросает** — это подтверждает FromLua-ветку реконструкции.

**Расхождение E-5:** E-5 утверждает, что `GetBlueprint` бросает (`game_28269179`), реконструкция — что возвращает `nil`. Лога `game_28269179` **в репозитории нет** (в `docs/playtests/logs/` игр 28281053…28302961 и три каталога, 28269179 отсутствует) → **не установлено**, какое именно чтение упало в E-5. Наиболее вероятное объяснение **[гипотеза]**: текст ошибки `kDestroyedGameObjectError` общий для **всех** FromLua-чтений (`GetEntityId`, `GetArmy`, `GetPositionXYZ`, `GetCollisionExtents`, `GetFractionComplete`), и в E-5 в одном Pcall-блоке падало любое из них, а не `GetBlueprint`; альтернатива — retail отличается от реконструкции. Мод уже защищён симметрично (Pcall + nil-парды), правок по этой строке не требуется.

**Когда слот становится `nullptr` относительно колбэков `OnUnitDied/OnKilled`:** **не установлено** (порядок в retail не вскрывался) — в таблице ниже «умирает в этот тик» описан как «после того, как движок пометил handle мёртвым».

### A4. Альтернативы чтения размера — **подтверждены**

| Источник | Что возвращает | Падает где | Для ef (0×0) | Для `CollisionShape="None"` |
|---|---|---|---|---|
| `GetBlueprint().Physics.SkirtSizeX/Z` | число после write-back; 0 — точный ответ | `GetBlueprint` → `nil` у мёртвого (не падает, но `type(bp)~='table'` → reject) | 0 (fp тоже 0) | не зависит от коллизии |
| `Unit:GetSkirtRect()` (`Unit.lua:419–431`) | **4 числа** `x0,z0,x1,z1`, формула `pos - fp/2 + SkirtOffset + SkirtSize` | `GetPositionXYZ` бросает у мёртвого; `physics.SkirtOffsetX` — `nil`-арифметика, если бы не write-back | `x0==x1`, `z0==z1` — нулевой rect | не зависит |
| `Entity:GetCollisionExtents()` | `{Min,Max}` — **реальный** world-AABB из примитива (`Size*0.5` + `CollisionOffset`, `Entity.cpp:512–530`) | FromLua → ошибка у мёртвого | пустая таблица/без Min-Max (примитив нулевой) | примитива нет → **без `Min/Max`** (точный Lua-тип ответа — nil или пустая таблица — не установлен) |
| C++ `GetSkirtRect` (`RUnitBlueprint.cpp:653–685`) | ось-выровненный rect от центра footprint (`lrintf`→`int16`), **поворот не учитывается**; `SkirtSize==0` → fallback на footprint | не экспортится напрямую в Lua (Lua-версия выше рекалькулирует ту же формулу) | `x0==x1` | не зависит |
| `Footprint.SizeX/Z` (через bp) | клетки (после `ceil`) | то же, что bp | 0 | не зависит |
| `SizeX/Y/Z` (через bp) | метры | то же, что bp | 0 | не зависит |

**`CollisionShape = "None"`:** в ванильных units есть (1 бп + 4 вызова `SetCollisionShape('None')` в скриптах). Тогда `Entity:GetCollisionExtents()` не даст `Min/Max`, а `GetUnitsInRect` такой юнит **не вернёт** (нет примитива → `UpdateRect(nullptr)` → span снят, `Entity.cpp:497–510`) **[реконструкция]**. Для размера моду это значит: extents — не единственный источник, нужен fallback на `Footprint`.

### A5. Завышение препятствия квадратом с полудиагональю — **подтверждена**

- Движок (`RUnitBlueprint.cpp:653–685`): rect от центра footprint, **без поворота**, со смещением `SkirtOffset` (≤0), иначе fallback на footprint. Округление `lrintf` → границы по клеткам.
- Мод (`rt:808`): квадрат `half = sqrt(x²+z²)/2` вокруг центра — ориентационно-независимая обвязка.
- Сравнение (в клетках, один и тот же центр):

| Skirt (x×z) | Движок (rect без поворота) | Мод (квадрат) | Завышение |
|---|---|---|---|
| 12 × 15 | 12 × 15 = 180 | 19.2 × 19.2 = 368 | **≈ 2.05×** |
| s × s (квадрат) | s × s | (s·√2) × (s·√2) = 2s² | **ровно 2×** |
| 0 × 0 (ef) | 0 (вырожден) | 0 | 0 |

Мод **консервативно завышает** (квадрат покрывает любой поворот; движок-rect повёрнутого юнита не учитывает — при 45° расхождение в обе стороны, но мод в любом случае покрывает больше). Завышение **не является причиной `unknown_size`** (0×0 → 0); это причина ложных `target_occupied` (32 в партии) — мод считает место занятым там, где движок считает свободным. **Мод не «ошибается в занимаемости», он завышает — это осознанный консервативный выбор.**

### A6. Кто считает занятое место и что доступно из sim-Lua

**Движок:** статическая занятость — `STIMap::func_LocationIsFree` (`STIMap.cpp:3946`) → `OCCUPY_Check` (:3604): footprint+skirt rect, `OccupancyCapsOfFootprintAt` (:2568, caps=0 → 0); коллизии — `COGrid`/`EntityOccupationManager` (грид-ячейки 4×4, спаны по entity). Динамические препятствия при размещении здания — скан живых немобильных вражеских в юбке.

**Доступно из sim-Lua (всё — `fa f643861`):**

| Вызов | Ответ | Для кого верен | Цена / детерминизм |
|---|---|---|---|
| `ArmyBrains[army]:CanBuildStructureAt(bpId, location)` (`lua/aibrains/CAiBrain.lua:72`, тело `ai/CAiBrain.cpp:1477–1616`) | `true/false` — 3 стадии: LocationIsFree; зеркальные/нейтральные STRUCTURE; пересечение юбки с живыми **немобильными вражескими** (мобильные не блокируют) + резервы `mBuildStructureMap` | **здания** (по `BuildOnLayerCaps`: суша/море); воздуха нет; FAF-док: «May return false positives» | сеточный запрос — дёшево; детерминировано; нужен `ArmyBrains[army]` |
| `NavUtils.CanPathTo(layer, origin, dest)` (`lua/sim/NavUtils.lua:603–645`) | `true` / `false, 'Unpathable'` / `nil, <error>` — сравнение label'ов ячеек, **без A\*** | слои `Land, Water, Amphibious, Hover, Air` (`lua/shared/NavGenerator.lua:2–7`) | очень дёшево (2 lookup'а); детерминировано |
| `NavUtils.CanPathToCell` (:656), `DetailedPathTo` (:703), `PathTo` (:787) | то же/путь (A\*) | слои те же | A\* — дорого; бюджетировать |
| `Unit:CanPathTo(pos)` (`engine/Sim/Unit.lua:107–112`) | `bool, bestGoal` — навигатор самого юнита, **свой слой автоматически** | любой мобильный юнит | путьfinding — дорого; в моде уже бюджетируется (`pathProbe`, 8/тик, сертификат 900 тиков) |
| `GetUnitsInRect(x0,z0,x1,z1)` (`sim/SimLuaGetters.cpp:656/692–745`) | массив entity из collision-спанов (±90 → ~45×45 ячеек) или `nil` | юниты с коллизией; «unmarked» — временная bit-дедупликация, **не фильтр** | дёшево-средне; мод уже бюджетирует 8/тик |
| `Unit:GetCargo()` (см. раздел 4) | массив груза | транспорты | дёшево |

**Чего из sim-Lua нет:** прямого «занята ли клетка моим юнитом прямо сейчас» (это внутренний `OCCUPY`/`COGrid`) и «кто заказал команду». Лучший косвенный путь — `CanBuildStructureAt` для зданий и `Unit:CanPathTo`/`NavUtils` для проходимости.

### A7. Партия 28306922: 3617 отказов и что об этом говорит лог

**Факт (все три лога идентичны):**

- `reason=unknown_size` = **3617** = `event=assembly_target_wait` **3587** + `event=approach_wait` **30** (rt:803/805 — основной; rt:1236 — радиус; см. раздел 4).
- Только армии **1 и 6** (единственные, где есть группы PSG: 855 + 2114 строк `PSG_RECOVERY`). По группам: army1 — g2=495, g3=723, g4=546; army6 — g1=240, g2=70, g3=914, g4=599.
- Временные окна: army6 — tick 11372…44240; army1 — 18959…45743.
- **Противоречие непрерывности:** у army1 tick 4919–6035 (g1) — 32 × `target_occupied`, т.е. цикл размеров **проходил успешно** (площади читались) — «плохой» объект либо появился позже, либо был вне зоны. Отказы **не** сплошные с первой секунды.
- Носители: army6 собирал `ura0303` (Cybran carrier) PSG-ом с tick 7692 (**без ExternalFactory — ef не создаётся**) и `urs0303` (Seraphim carrier, **ef есть**) только с tick 33782; army1 через PSG носителей не собирал вовсе; `uaa0303` из каталогов — **Air Superiority Fighter**, не структура. Ручные/AI-постройки и спавн юнитов логом **не фиксируются** — отсутствие строки ≠ отсутствие события.
- Корреляция, которая есть: первые `unknown_size` army6 g3 (tick 11372) почти совпадают с первыми `AUTO_SCAN … attached=true` у той же группы (tick 11381, x=257.2 z=919.8 — зона ралли, авианосная группа) **[факт по логу]**.

**Вердикт «все ли 3617 объясняет `urs0303ef`» — гипотеза, не доказана:**

- **За:** механизм ef доказан (создание, категории, нулевые размеры, следование за носителем, видимость в `GetUnitsInRect`); отказы только у двух «авианных» армий; окно army6 g3 совпадает с активностью авианосной зоны; 3587 отказов — это каждая неудачная попытка `resolveAssemblyRally`, пока объект с битым/нулевым Skirt остаётся в rect ±90.
- **Против/не сходится:** первые отказы army1 (18959) и army6 (11372) **не подтверждены** наличием ef-носителя к этому моменту (PSG-сборки `urs0303` — только с 33782; `ura0303` — без ef); `target_occupied`-окно у army1 показывает, что offender не был в зоне всегда; модовые структуры (Supreme Commander Domain и др.) в зонах ралли — **не исключены и не проверены** (их bp недоступны).
- **Прямого доказательства нет:** мод не пишет ID объекта (см. раздел 6 — ровно для этого).

---

## 3. Таблица состояний объекта и ответов вызовов

Легенда: «ошибка» = Lua-исключение (ловится Pcall); позиция — что вернёт `GetPosition()`; bp — `Entity:GetBlueprint()`. Все значения — **[реконструкция]**, кроме отмеченного. `GetSkirtRect` — Lua-версия `Unit.lua:419–431`.

| Вызов | Живой | Строится (`BeingBuilt`) | В носителе (stored, `AttachTo`) | Прикреплён к родителю | Умирает в этот тик (handle уже мёртв) | Уничтожен |
|---|---|---|---|---|---|---|
| `GetPosition()` | `{x,y,z}` — кэш-таблица, **обновляется на месте** (не копировать!) | `{x,y,z}` (трансформ есть) | `{x,y,z}` = позиция носителя (attach-оффсет в `TransportAddToStorage` — identity, `CAiTransportImpl.cpp:1555`) | `{x,y,z}` (трансформ с оффсетом) | **`{0,0,0}`** — ловушка | **`{0,0,0}`** |
| `GetBlueprint()` | таблица (со write-back) | таблица | таблица | таблица | **`nil`** | **`nil`** |
| `GetEntityId()` | строка | строка | строка | строка | **ошибка** | **ошибка** (факт: лог) |
| `GetCollisionExtents()` | `{Min,Max}` (или без полей, если примитива нет) | `{Min,Max}` | не установлено (примитив обновляется трансформом; в гриде состоит ли attached — не проверено) | не установлено (то же) | **ошибка** | **ошибка** |
| `Unit:GetSkirtRect()` | 4 числа | 4 числа | 4 числа по позиции носителя | 4 числа | **ошибка** (через `GetPositionXYZ`) | **ошибка** |
| `Footprint` / `SizeX/Z` (через bp) | числа | числа | числа | числа | bp=`nil` → чтение поля падает в Lua | bp=`nil` |
| `GetFractionComplete()` | `mFractionComplete` (number) | доля 0…1 | число | число | **ошибка** | **ошибка** |
| `IsUnitState(name)` | bool; неверное имя → **ошибка** (E-6) | bool (`BeingBuilt`) | bool (`Attached` = true, `IUnit.h:14`) | bool | **ошибка** | **ошибка** |
| `GetCommandQueue()` | массив записей (только `commandType/x/y/z/targetId?/blueprintId?`) | то же (Build-записи) | не установлено | не установлено | **ошибка** | **ошибка** |
| `GetArmy()` | число | число | число | число | **ошибка** | **ошибка** |
| Виден в `GetUnitsInRect` | да (по collision-спану) | да | **не установлено** (attached может сниматься с грида) | не установлено | не установлено | нет |

Практическое следствие для мода: **признак мёртвого объекта — `GetBlueprint()==nil` (или `u.Dead`)**, но позиция при этом уже `{0,0,0}` — поэтому порядок чтения обязан быть «сначала bp, потом позиция, и позицию с нулём от нулевого bp не брать за настоящую» (раздел 5). Для stored-юнитов `GetPosition` валиден, но это позиция носителя — для «занятости ралли» её учитывать нельзя без оговорки.

---

## 4. Реестр всех `unknown` части B

Счётчики — `game_28306922.log` (два других лога идентичны). «Движок знает?» — ответ движка или **место обрыва пути**. Рекомендации: **читать прямо / переименовать / пропускать / оставить**.

| # | Имя, место в `rt` | Что мод хочет узнать | Что останавливает | Движок знает? | Что делать | В партии |
|---|---|---|---|---|---|---|
| 1 | `unknown_size` **rt:803** (Pcall `GetPosition/GetBlueprint/Physics`) | позиция+blueprint объекта | исключение чтения или `nil`/не-таблица | мёртвый handle: bp=`nil`, pos=`{0,0,0}` (A3); живой — всегда | **читать прямо**: bp=`nil` → объект мёртв → **пропускать** (не «неизвестно») | входит в 3587 |
| 2 | `unknown_size` **rt:805** (Skirt ≤0 / NaN / >90) | размер юбки | `x<=0` — мод считает ошибкой то, что движок знает (0 = не занимает); >90/NaN — битый bp | **да, точное число** (write-back, A1); 0 — точный ответ (A2) | **переименовать + ветвить**: `zero_area` → **пропускать**; `skirt_bad` (NaN/>90/не-число) → оставить fail-closed, но это битый bp, а не неизвестность | 3587 |
| 3 | `unknown_size` **rt:1236/1239** (approach), **rt:3521** (dispatch) | радиус строя | `stagingRadius()` > 30 (`rt:926–952`) — **размер при этом известен** | да: проблема в ограничении мода, не в знании | **переименовать** в `radius_too_large` (не «unknown»); размер читать не надо | 30 + 1194 строк `dispatch_wait_size` |
| 4 | `query_rect` **rt:783–784** | формат ответа `GetUnitsInRect` | ошибка/не-массив | в норме отдаёт массив или `nil` (пусто) | **оставить** (защита от аномалии API; это не «неизвестный размер») | 0 |
| 5 | `query_keys` **rt:790–792** | целочисленность ключей | дыры/нечисловые ключи | массив отдаётся плотным (реконструкция) | оставить | 0 |
| 6 | `query_category` **rt:800** | `EntityCategoryContains` | исключение категории | да | оставить | 0 |
| 7 | `query_crowded` **rt:789/796** | лимит 4096 | переполнение ответа | да (лимит мода) | оставить | 0 |
| 8 | `query_budget` **rt:772** | лимит 8 запросов/тик (`MAX_RALLY_QUERIES_PER_TICK`, rt:747) | бюджет мода | — | оставить | 0 (как отказ; бюджет срабатывает) |
| 9 | `bounds_unknown` **rt:814–817, 889–896** | границы карты (`ScenarioInfo.size/MapData/PlayableRect`) | кривые данные карты | да (конфиг карты) | оставить (честное «границы карты не прочитались») | 0 |
| 10 | `height_unknown` **rt:827–828** | высота точки (`checkedPoint`, `GetTerrainHeight`) | throw внутри Pcall; `checkedPoint` отбрасывает NaN/out-of-bounds (`rt:659–665`) | да | оставить (редчайший) | 0 |
| 11 | `guard_unknown` **rt:1760/4202/4806** | чтение Guard-хелперов (`GetGuards`, `DiscoverHelpers`) | сбой Pcall/`discoveryStatus` conflict/unavailable | FAF-функции есть; сбой — редкий | оставить | 0 |
| 12 | `pause_unknown` **rt:4036/4038/4214** | `IsPaused()` | не-boolean ответ | в норме всегда boolean (реконструкция) | оставить | 0 |
| 13 | `repeat_unknown` **rt:4025/4046** | `InfluenceRepeatState` | не-boolean | в норме boolean | оставить | 0 |
| 14 | `queue_unknown` **rt:2481/2531/3827–3832/4332/4346/4370** | снимок очереди фабрики | сбой чтения (`InfluenceQueueSnapshot`, `GetNumBuildOrders`, форма очереди) | **да, очередь читается** (`GetCommandQueue`, поля см. #17); ошибка — проблема чтения | **переименовать** в `queue_read_failed`; чтение очереди уже есть — оставить fail-closed | 0 (blocked) |
| 15 | `api_unavailable` **rt:4217** | наличие `IssueBuildFactory/IsCommandDone` | функций нет | в FAF всегда есть | оставить (мёртвый код) | 0 |
| 16 | `unknown_tick` **rt:3708/3775** | `GetGameTick()` | не-число | всегда число | оставить (мёртвый код) | 0 |
| 17 | `unknown_partial` **rt:1417/3554/3570** | маршрут собрался целиком | частичный результат шага | маршрут частично известен | **переименовать** в `route_partial` (не «unknown») | 0 |
| 18 | `handle_observation_unknown` **rt:4250** | `IsCommandDone(handle)` | сбой/не-boolean | handle в этой партии **никогда не существовал** (всегда nil, см. #19) → фактически мёртвый путь | оставить, отметить как мёртвый при nil-handle | 0 |
| 19 | **`unknown_result`** **rt:4164** (handle completed, `issued` не сошёлся, grace `UNMATCHED_GRACE_TICKS=600` rt:429/4160), **rt:4234** (тот же latch через `p.unmatchedAt`), **rt:4313** (`ISSUE_EXPIRY_TICKS=18000`, rt:528), **rt:4416** (Pcall упал; ветка `handle==0` мертва — см. #19-замечание), **rt:4818** (Pcall `ProductionTick`), ловушка | судьба конкретного заказа | заказ без handle: старт не наблюдался за grace; Pcall упал | **обрыв пути:** запись очереди не хранит provenance (см. #21); `IssueBuildFactory` **всегда nil** (115/115 в партии, `ok=true type=nil zero=false`); судьбу именно этого запроса при параллельных заказах доказать нельзя | **оставить latch** (защита от дублей), но честно: это «не наблюдается старт», не «движок не знает»; сверяться с очередью по `blueprintId` + `OnStartBuild/OnUnitBuilt/OnFailedToBuild` | 345 blocked / 349 status |
| 20 | **`unattributed_build`** **rt:1627** (старт не из нашего ledger), **rt:1668** (апгрейд не подтверждён), STICKY **rt:3866** | кто заказал начавшуюся постройку | старт есть, а в `p.issued[bp]` нет | **обрыв пути:** источника в записи очереди нет (#21); различимо только своим ledger'ом | rt:1627 — **оставить** (защита от чужого/игрокского заказа); rt:1668 — **переименовать** в `upgrade_unconfirmed` и **читать прямо**: `f:IsUnitState('Upgrading')`, `u.IsUpgrade`, `u:GetFractionComplete()==1` уже определены в коде | 533 |
| 21 | (основа #19/#20) `GetCommandQueue` — поля записи | provenance команды | **нет полей** источника/ID запроса: только `commandType/x/y/z/targetId?/blueprintId?` (`CUnitCommand.cpp:1234–1257`) | **обрыв пути** — движок не хранит | различать заказ мода только своим ledger'ом (`p.issued`) + наблюдением старта; в отчёте зафиксировано как ограничение движка | — |
| 22 | **`candidate_timeout`** **rt:3327/3356** | юнит застрял/не едет | прогресс `< 4` за `STAGE_TIMEOUT`, очередь пуста/не наша | **частично:** `IsUnitState('PathFinding'/'ProblemGettingToGoal'/'Attached')` (EUnitState, `IUnit.h:23–67` — 46 состояний, **«Stuck» нет**), `GetCommandQueue()`, `Unit:CanPathTo()` — есть; отдельного флага «застрял» — **нет** | **оставить имя** (timeout — честное), но в диагностику добавлять причину (queue/path state); см. §6 | 78 |
| 23 | **Груз носителя** (v126 не читается) | кто внутри, свой/чужой, выпустить только своего | — | **Чтение — да:** `Unit:GetCargo()` (`UnitLuaGetters.cpp:260–287`) → `TransportGetLoadedUnits(false)` (`CAiTransportImpl.cpp:567–596`): все attached, кроме `UPGRADE` и `Refueling` (на дозаправке в ответ **не попадают**); требует `AiTransport`, иначе ошибка «transport only». Свой/чужой — **нет поля** (обрыв: движок не хранит, кто погрузил) → пересечение с ledger'ом отряда. **Выпуск только своих — невозможен через приказ:** `IssueTransportUnloadSpecific(units, category, position)` (`engine/Sim.lua:1089–1096`, одиночный `IssueToUnitTransportUnloadSpecific(unit, category, position)` — `lua/SimHooks.lua:500`) выбирает груз **по blueprint-категории** (FAF-док «unload specific units by `categories`» + реконструкция тела: `CCommandLuaFunctionRegistrations.cpp:3368–3460`, фильтр `categorySet->Bits().Contains(blueprint->mBlueprintOrdinal)`); ID владельца в API нет → вместе с нашими вылетят чужие того же типа (категория гранулярнее «типа»: id blueprint'а — тоже категория, `RegisterBlueprintCategoryMembership`; но армии/владельца в категориях нет). **Нюанс:** сама команда `UNITCOMMAND_TransportUnloadSpecificUnits` внутри работает с **конкретным набором сущностей** (`CUnitUnloadUnits.cpp:162–173` — из набора команды берёт пассажиров с `GetTransportedBy()`), т.е. движок выборочно выгружать умеет, но наполнить набор по ID из Lua нельзя — Lua-обёртка кладёт туда всех, подошедших по категории. **Обход мимо приказа:** `Entity:DetachFrom([skipBallistic])` — сим-биндер на конкретную сущность (`EntityLuaFunctions.cpp:1420–1450`, `SCR_SimLuaInitSet`) открепляет именно этот юнит, но это неполная выгрузка: штатная (`TransportRemoveFromStorage`, `CAiTransportImpl.cpp:1561–1597`) дополнительно делает `RunScript('OnRemoveFromStorage')`, сброс `TransportedByRef`, **`mStoredUnits.Remove`** и выбор launch-point'а; обратной Lua-функции нет (есть только `AddUnitToStorage`, `engine/Sim/Unit.lua:85`) → без `mStoredUnits.Remove` слот хранения утекает (`TransportHasAvailableStorage` считает `mStoredUnits.Size()`, :1611–1620). Безопасен ли такой костыль — **не установлено**. **Остаётся автовыгрузка `AutoDeploy`:** приказ `RULEUCC_Transport` (UI-тумблер, `orders.lua:1064–1088`; объявление для CARRIER `blueprints-units.lua:763–777`), sim-потребитель один — `defaultcomponents.lua:967–970`: при `GetStat('AutoDeploy')==1` свежепостроенный юнит **не идёт в `AddUnitToStorage`**, а остаётся развёрнутым (`ShowBone`); уже хранимых стат не извлекает (другой sim-потребитель не найден) | чтение — **читать прямо**; выпуск по id штатно — **обрыв пути** (обёртка только по категории; `RemoveFromStorage` не экспортирован); способ — автовыгрузка; `DetachFrom` — непроверенный костыль | — |
| 24 | `ring_slots_busy` rt:1327, `other_assembly` rt:916, `outside_playable` rt:901, `departing/friendly/unselected_member_at_rally` rt:3525/5290 | не «unknown» | — | да | не трогать — имена внятные | 0 / 0 / 0 / 0 |
| 25 | статусы, не являющиеся unknown, но связанные: `issued_no_handle` rt:4439 | nil от `IssueBuildFactory` | — | **норма** (всегда nil) | оставить как статус; не путать с `unknown_result` | 31 |

**Дополнительные имена, встречающиеся в коде (не отдельные ветки):** `production_queue_unknown` (rt:3827–3832, `Msg`-эквивалент `queue_unknown` — строка #14); статус `waiting_handle_unknown` (rt:4246, наблюдение `IsCommandDone` — строка #18); легаси-алиас `query_unknown` (в `DISPATCH_WAIT_STATUS` rt:5289–5300 — тот же набор `query_*`, в v117 разнесён по веткам); статусы `dispatch_wait_unknown / dispatch_wait_crowded / dispatch_wait_bounds / dispatch_wait_size` — ровно те же причины, переименованные для фазы отправки (`dispatch_wait_size` = 1194 строки, входит в #3).

**Где мод называет «неизвестным» то, что он знает, но считает неподходящим:** #2 (ноль — точный ответ), #3 (размер известен, дело в лимите 30), #17 (маршрут частично известен), #20 rt:1668 (состояния апгрейда определены). **Где «неизвестно» = «движок не хранит»:** #19/#20/#21 (provenance), #22 (нет состояния «stuck»). **Где «неизвестно» = реальная аномалия API/данных:** #4–#12.

---

## 5. Рекомендуемый порядок чтения размера и позиции (псевдокод, ≤30 строк, без правки мода)

```lua
-- Читать размер и позицию объекта из GetUnitsInRect; возврат: (pos, w, h, src) | (nil, причина)
local function readStructureBox(u)
    local okBp, bp = Pcall(u.GetBlueprint, u)          -- мёртвый handle: nil, не ошибка
    if not okBp or type(bp) ~= 'table' then return nil, 'dead_or_unreadable' end  -- мёртвого ПРОПУСКАТЬ
    local okPos, pos = Pcall(u.GetPosition, u)         -- мёртвый: {0,0,0}; живой: кэш-таблица
    if not okPos or type(pos) ~= 'table' then return nil, 'pos_unreadable' end
    local ph = bp.Physics
    local sx, sz = ph and ph.SkirtSizeX, ph and ph.SkirtSizeZ
    if type(sx) == 'number' and sx == sx and type(sz) == 'number' and sz == sz then
        if sx <= 0 and sz <= 0 then return nil, 'zero_area'      -- ТОЧНЫЙ ответ «не занимает» → пропускать
        elseif sx > 0 and sx <= 90 and sz > 0 and sz <= 90 then
            return pos, sx, sz, 'skirt'                           -- write-back движка (A1)
        end                                                       -- иначе битый bp → ниже fallback
    end
    local okE, ext = Pcall(u.GetCollisionExtents, u)   -- реальные границы; мёртвый: ошибка
    if okE and type(ext) == 'table' and ext.Min and ext.Max then
        local w, d = ext.Max[1] - ext.Min[1], ext.Max[3] - ext.Min[3]
        if w > 0 and d > 0 then return pos, w, d, 'extents' end
    end
    local fp = bp.Footprint                             -- последний источник (оси, без поворота)
    if fp and (fp.SizeX or 0) > 0 and (fp.SizeZ or 0) > 0 then
        return pos, fp.SizeX, fp.SizeZ, 'footprint'
    end
    return nil, 'size_unreadable'                       -- только ТЕПЕРь это настоящая неизвестность
end
```

Правила: позиция читается **после** проверки bp (мёртвый → пропуск, а не `{0,0,0}` за точку); возвращённую кэш-таблицу `GetPosition` нельзя мутировать; `zero_area` — не ошибка, объект исключается из списка препятствий (но остаётся в диагностике, §6). Для радиуса подхода/отправки (rt:1236/3521) размер вообще не перечитывать — это ограничение `>30`, переименовать причину.

---

## 6. Минимальная диагностика: одна строка на объект

Чтобы объект больше не оставался безымянным, при отказе размера (и только при **первом** отказе для данного объекта в данном тике — дедуп по `EntityId`, не каждую ревизию) писать ровно одну строку:

```
[PSG_ASSEMBLY] tick=<T> army=<A> group=<G> event=size_unknown object=<EntityId> bp=<BlueprintId> obj_army=<N> pos=<x>,<y>,<z> skirt=<sx>x<sz> footprint=<fx>x<fz> ext=<w>x<d> src=<skirt|extents|footprint|none> reason=<dead|zero_area|skirt_bad|pos_unreadable|...>
```

Поля и зачем они:

| Поле | Ответ на вопрос |
|---|---|
| `object=<EntityId>` | **кто** виноват (прямое доказательство для/против `urs0303ef`) |
| `bp=<BlueprintId>` | ef опознаётся как `<bp>ef`; модовый bp — сразу виден |
| `obj_army=<N>` | чей это объект (свои/чужой/нейтральный) |
| `pos=<x,y,z>` | в зоне ли он был (сверка с ралли) |
| `skirt`, `footprint`, `ext` | какое значение видит мод и что реально считает движок |
| `src` | какой источник ответа сработал |
| `reason` | ветка (см. §4) |

Для производства — существующих строк достаточно, но к `unknown_result` добавить `factory_queue=<n>` и `queue_bp=<список blueprintId через запятую>` (из `GetCommandQueue`), чтобы видеть, что реально стоит в очереди фабрики. Для `candidate_timeout` — `state=<IsUnitState(...)>` и `queue=<commandType...>` той же строкой.

Все чтения — в существующий `ChainDiagnostics.Pcall`; одна строка = один объект = один тик, без спама.

---

## 7. Один короткий игровой сценарий (на все вопросы сразу)

Карта маленькая (≤256×256), 1v1, слабый ИИ, **только PSG из модов** (изолирует модовые bp), ~10–15 минут, без повтора длинных партий. Шаги, ожидаемая строка и что она докажет:

| # | Шаг | Ожидаемая строка (новые поля — §6) | Что докажет |
|---|---|---|---|
| 1 | Старт, T1-фабрика, включить отряд PSG у фабрики, дать собраться | `event=assembly_target_wait reason=target_occupied` или успешный resolve (без `unknown_size`) | базовый путь работает |
| 2 | Читами (`/give`) поставить в ±90 от ралли **`ueb5204` (Concrete, исходный Skirt=0)** | `event=size_unknown object=<id> bp=ueb5204 skirt=<1>x<1> src=skirt` | **A1 вживую**: если `skirt=1x1` — write-back работает; если `0x0` — write-back нет, A1 опровергнута для retail |
| 3 | Читами поставить **носитель с ExternalFactory** (`/give uas0303` или `urs0303`) так, чтобы он оказался в ±90 от ралли | `event=size_unknown object=<id> bp=uas0303ef skirt=0x0 reason=zero_area` | **A2 + виновник**: ef возвращается из `GetUnitsInRect`, его нулевой размер — причина; после правки по §5 строка станет `reason=zero_area` и сборка **не** встанет |
| 4 | Убить любой юнит в зоне и в том же окне прочитать его | `event=size_unknown object=<id> bp=<bp> pos=0,0,0 reason=dead` (или объект исчезнет из выборки) | **A3**: мёртвый → `GetBlueprint()==nil`, позиция `{0,0,0}`; пропуск вместо `unknown_size` |
| 5 | Заказать фабрикой юнит (уже есть в логе) | `event=production_result ok=true type=nil zero=false` + `event=production_handleless` | **E-11/§4 #19**: `IssueBuildFactory` всегда nil — уже подтверждено 115/115 |
| 6 | Очередь: выдать фабрике ручной заказ игрока, затем прочитать `GetCommandQueue` в диагностике | строка `factory_queue=… queue_bp=…` без полей источника | **§4 #21**: provenance в очереди нет — мод различает заказы только своим ledger'ом |
| 7 | Если есть носитель с самолётами: `GetCargo()` + `IssueTransportUnloadSpecific` с категорией нашего типа | `GetCargo` возвращает всех attached (свои + чужие); выгружаются **все** этого типа, а только наши — нет | **§4 #23**: чтение груза работает, выпуск по id невозможен (команда по категории) — остаётся автовыгрузка `AutoDeploy` |
| 8 | Пододвинуть носителя так, чтобы радиус строя превысил 30 | `approach_wait reason=radius_too_large` (после переименования) | **§4 #3**: причина не в размере |

Контрольный итог: за 10–15 минут ни один объект не остаётся без имени, и каждая из шести зацепок получает наблюдаемую строку. Если до шага 3 `unknown_size` уже не появляется — offender в этой игре был другой (модовый bp), и строка §6 это сразу покажет.

---

## 8. Правила для `ENGINE-RULES.md` (сам файл не менять)

Предлагаются следующие дополнения/правки (нумерация продолжает E-1…E-35, M-1…M-6):

**Новые E-правила:**

- **E-36. Мёртвый handle: позиция — ловушка, а не nil.** `GetPosition()` уничтоженного возвращает `{0,0,0}`, `GetBlueprint()` — `nil`, `GetEntityId/GetArmy/GetCollisionExtents/GetPositionXYZ/GetFractionComplete/IsUnitState/GetCommandQueue` — бросают (одинаковый текст `Game object has been destroyed`). *Источник:* реконструкция (`SimLuaFunctions.cpp:2322–2345`, `EntityLuaFunctions.cpp:989/1665/2104`, `CScriptEvent.cpp:2338–2363`) + лог (70 строк, из них 12 — `runtime.lua(1471)`). *Применять:* мёртвость определять по `GetBlueprint()==nil`/`u.Dead`, **позицию читать только после bp**, нулевую позицию не считать настоящей точкой.
- **E-37. E-5 уточнить:** текст ошибки общий для всех FromLua-чтений; какой именно вызов упал в `game_28269179` — **не установлено** (лога в репо нет); `GetBlueprint` по реконструкции возвращает `nil`, а не бросает. Статус E-5 — **A-наблюдение для `GetEntityId`**, для `GetBlueprint` — реконструкция.
- **E-38. Write-back blueprint-полей.** Движок дополняет Footprint `ceil(SizeX/Z)` и Skirt `max(Skirt,Footprint)` и записывает значения обратно в Lua-таблицу (`InitUnitBlueprintFromLua → SCR_RObjectToLuaMerge`, `SimLuaFunctions.cpp:448–463`, `CScrLuaObjectFactory.cpp:1077`); `GetBlueprint()` отдаёт слитую таблицу. *Статус:* реконструкция (один источник) + косвенные подтверждения FAF Lua (см. A1). *Применять:* читать `Physics.Skirt*` как пост-обработанные значения; не ждать «исходных».
- **E-39. Нулевой размер — ответ, а не неизвестность.** `Skirt<=0` при нулевом Footprint (ZXA0002 и ef-потомки `<bp>ef`) означает «объект не занимает места»: footprint-rect вырожден, движок не считает его блокирующим (`COGrid_RectHasBlockingUnit` требует `x1>x0`). *Применять:* такие объекты **пропускать** (`zero_area`), не останавливать сборку; `unknown_size` не смешивать с этой веткой.
- **E-40. `IssueBuildFactory` возвращает всегда `nil`.** Не «может вернуть nil при успехе» (текущий E-11), а **всегда**: функция не отдаёт значений ни при успехе, ни при ранних выходах (`CCommandLuaFunctionRegistrations.cpp:3148–3185`, `return 0`); `handle==0` невозможен. *Подтверждено:* реконструкция + лог (115/115 `ok=true type=nil zero=false`). ФАК-аннотация `engine/Sim.lua:781` (`---@return SimCommand`) расходится. *Применять:* судить по факту постройки (очередь + `OnStartBuild/OnUnitBuilt/OnFailedToBuild`), ветку `handle==0` считать мёртвым кодом.
- **E-41. В записи очереди команд нет provenance.** `GetCommandQueue` отдаёт только `commandType/x/y/z/targetId?/blueprintId?` (`CUnitCommand.cpp:1234–1257`), источника/ID запроса нет; `GetCurrentCommandSourceArmy` — индекс текущего источника, не привязка к записи (E-29). *Применять:* заказ мода отличать только своим ledger'ом; `unattributed_build` и `unknown_result` — читать как «не наблюдается старт/источник не хранится», а не «движок не знает».
- **E-42. Выгрузка из носителя — только по категории, не по юнитам.** `IssueTransportUnloadSpecific(units, category, position)` и `IssueToUnitTransportUnloadSpecific(unit, category, position)` принимают `EntityCategory` (`engine/Sim.lua:1089–1096`, `SimHooks.lua:500`; тело — `CCommandLuaFunctionRegistrations.cpp:3368–3460`, фильтр по blueprint-категории): выпустить «только свои» самолёты той же модели нельзя — вылетят и чужие; это ограничение сим-API, а не интерфейса (мод в том же положении, что и игрок). Обратной Lua-функции `RemoveFromStorage` нет (есть `AddUnitToStorage`); прямой `Entity:DetachFrom` открепляет конкретный юнит, но не снимает его с `mStoredUnits` — слот утекает (`CAiTransportImpl.cpp:1561–1620`), костыль не проверен. *Применять:* планировать выпуск через автовыгрузку `AutoDeploy` (`defaultcomponents.lua:967–970`); не обещать выпуск по ID.

**Новые M-правило:**

- **M-7. Одно имя причины — одно значение.** `unknown_size` сейчас означает три разные вещи (битый/непрочитанный bp, точный ноль, радиус>30). Причины-слова не должны быть общими; «неизвестно» — только для реально непрочитанного; «движок не хранит» и «лимит мода» — свои слова (`zero_area`, `radius_too_large`, `queue_read_failed`, `route_partial`).

**Правки существующих:**

- **E-11** — дополнить формулировкой E-40 («всегда nil», `handle==0` невозможен, ссылка на лог 115/115).
- **E-5** — уточнить по E-37 (общий текст ошибки; для `GetBlueprint` — реконструкция `nil`, статус источника не установлен).
- **E-6** (`IsUnitState`) — дополнить: для мёртвого юнита бросает раньше, чем проверяется имя (FromLua), т.е. неверное имя и мёртвый юнит — один и тот же класс ошибок под Pcall.

**Открытые, которые правило не закрывает:** поведение retail- exe относительно write-back (E-38) и точного тела `GetBlueprint` мёртвого (E-37) подтвердил бы только форк/патч-репозиторий `FAForever/FA-Binary-Patches` (закоммичен, не изучен) либо короткий тест из §7.
