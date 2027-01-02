# v194 — вода для траектории: поверхность воды выше рельефа, а не рельеф ниже нуля

**Статус: в игре не проверялось.** Архив `releases/PlatoonSquadGenerator-194.zip`
(оверлей `experiments/rally-194`; от v193 отличаются `lua/runtime.lua`,
`lua/trajectory.lua`, `lua/localization.lua` (одна пара подписей), `mod_info.lua`,
`README.md` §5). Повод — лог владельца `game_238023_28361825.log` (PSG v193,
`faf_coop_fort_clarke_assault.v0021`, 55 минут, вылет движка по памяти — см. §4).

## 1. Что было в логе

Владелец лога — армия 8 (`runtime=2`, 739 строк `send action=… army=8`), напарник —
армия 1 (`runtime=1`). У обоих по одной морской группе на собственной морской
траектории, и **ни одна из них не отправилась ни разу**:

| Группа | Состав | Дошла до | Что писал сим |
| --- | --- | --- | --- |
| армия 1, группа 4 | `xss0201×10, xss0202×2, xss0302×2, xss0304×6` | `20/20 dispatch_ready` | `trajectory_route_unfit units=20 point=1 reason=point_dry:1 kind=water categories=water motion=none` — 8 раз (тики 30827–33194), `dispatch_recorded` нет |
| армия 8, группа 3 | `qts0201/qts0302`, шаблон 12 | `11/12 waiting_units` | то же, `motion=water` — 3 раза (31628, 31934, 33122) |

Причина `point_dry:1` («первая точка — суша») при точке, поставленной в море.

В партии 28353737 (v191, `x1ca_coop_002`) морская группа владельца (армия 6,
группа 3, `ues*`) уходила 5 раз — но **по собственному маршруту завода**
(`route_submitting … steps=4`), без траектории: проверка проходимости её не
касалась. Противоречия нет.

## 2. Причина

`lua/trajectory.lua` с v147 считает точку водой, когда источник высоты отрицателен
(`Wet`: `env.Terrain(x,z) < 0`; то же в `WaterCounts` для счётчика панели и в
`WaterOnly` для правила v149). Сим подавал в `env.Terrain` голый `GetTerrainHeight`
(три места в `runtime.lua`: проход маршрутизации, экран слияния `SquadWalksMerge`,
`AdjustTemplate`; и `Methods:TrajectoryTerrain` для снапшота панели).

Но в FA карта высот не бывает отрицательной: вода — это **поверхность над
рельефом**. `engine/Sim.lua`: `GetSurfaceHeight` «takes water into account»,
`GetTerrainHeight` «ignores water surface». Так уже читает карту сам мод —
`landscapeIsWater` (v124, `GetSurfaceHeight > GetTerrainHeight`) для клеток ралли —
и так читает её FAF: `lua/sim/NavGenerator.lua` считает `depth = surface − terrain`,
суша — `depth ≤ 0`, проход для кораблей — `depth ≥ MinWaterDepthNaval = 1.5`.
Маркеры обеих карт (`fca_save.lua`, `x1ca002_save.lua`) — все с `y > 0`.

Следствия (все с v147/v164, не замечены, потому что морские группы ходили по
маршрутам заводов):

- каждая морская точка — «суша» → `point_dry` для любого корабля на траектории;
- `point_wet` для наземных не срабатывал никогда;
- панель показывала `вода 0` для морской траектории (подсказка «Море: выкл» v164
  не появлялась);
- правило v149 «траектория целиком на воде» не исполнялось ни разу — а в том
  виде, как написано, оно оставляло в заказе только амфибий: морскому отряду на
  его морской траектории оно опустошило бы заказ.

Воспроизведено зондом на харнесе `test_playtest_runtime` с настоящими модулями
v193: три морские точки при дне `12` под водой `17.5` — снапшот `water=0 dry=3`,
`trajectory_route_unfit point_dry:1 kind=water`, `sent=0`; при дне `−10` —
`water=3 dry=0`, `dispatch_recorded`. На v194 при дне `12`/воде `17.5` —
`water=3 dry=0`, `dispatch_recorded units=2 steps=4`.

## 3. Что делает v194

Контракт модели не меняется (отрицательно = под водой); меняется то, что ей
подают.

1. **Один источник** (`runtime.lua`, `trajectoryTerrain(x,z)` рядом с
   `landscapeIsWater`): `GetTerrainHeight − GetSurfaceHeight`, если поверхность
   выше рельефа, иначе сам рельеф; оба вызова через `D.Pcall`, без
   `GetSurfaceHeight` (харнес, старый клиент) — рельеф, как прежде.
   `trajectoryEnv()` подставляется во все три места; `Methods:TrajectoryTerrain`
   в `trajectory.lua` читает так же (`rawget(_G,'GetSurfaceHeight')`).
2. **Осадка корабля** (`trajectory.lua`): `Module.MIN_NAVAL_DEPTH = 1.5` — из
   `NavGenerator.lua` FAF. Для `kind=water` точка подходит, если хотя бы одна
   проба квадрата юнита (центр и четыре смещения на радиус из `Footprint`) лежит
   на глубине ≥ 1.5; мелководье у берега для корабля — суша (`point_dry`), для
   танка — по-прежнему вода (`point_wet`, порог `< 0` не тронут). Счётчик панели
   и `WaterOnly` считают водой любую глубину > 0.
3. **`RULEUMT_SurfacingSub` → вода** по типу движения (лог: `motion=none` для
   `xss0201`; по категории `NAVAL` класс и раньше был `water`, конфликта нет).
4. **Правило v149** (`AdjustTemplate`) прочитано, как написано владельцем: на
   траектории целиком по воде корабли и авиация остаются в заказе как есть,
   амфибии/ховеры удваиваются только если из заказа действительно выпали
   наземные, состав без наземных не трогается вовсе (морской отряд — прежде
   всего). Строка `trajectory_water_only` получила `dropped=N`.
5. **Лог**: `trajectory_route_unfit … x= z= terrain= surface=` — высоты той точки,
   по которой вынесен вердикт; подпись строки точки для морских — «суша или
   мелководье для морских» / «dry land or shallows for naval units».

Что **не** менялось: `PointHeight` (y точки по-прежнему `GetTerrainHeight`; на
воде пин рисуется по дну — отдельный вопрос v174), сетка ралли (уже верная),
фильтры и классы юнитов.

## 4. Вылет движка в том же логе — не PSG

`Exit code: 1`, `Engine ver. 3841`, тик 33495 (00:55:35):
`ACCESS_VIOLATION Write to 0x061EF000 — Out of memory/Alloc error` на
`LUA Main thread`. Heap движка 512M → 800M (00:25:41, `SetPlayableArea`
528,12–1008,800) → 992M (00:35:58, `SetPlayableArea` 284,12–1008,1008) →
1.406G/1015.6M к вылету; `Desync` нет. У PSG: сим-куча 120→204 МБ на 8 групп /
78 юнитов / 284 отправки, UI-куча 72–103 МБ, один `warning`
(`rally_unreachable`), сим не создаёт сущностей. Чужие ошибки в логе:
`layouthelpers.lua(371) attempt to call field 'Top' (nil)` (13 раз, только у
владельца, есть и в партиях без PSG-событий — сторонний UI-мод; также
`reui.score scoreboard.lua(284)`), CAO `Unable to find file
/lua/scenarioutilities.lua`, `customfunctions.lua(45)`, `OnDamage ues0401 yield
across C-call`. 32-битный движок упёрся в адресное пространство при расширении
игровой зоны кооп-карты.

## 5. Проверки

| Набор | Что |
| --- | --- |
| `tests/test_v194_water_surface.py` (20) | модель: дно `12` — `point_dry:1`, `12 − 17.5` — проходит; `MIN_NAVAL_DEPTH` 1.5 (глубина 1 — `point_dry:2`, ровно 1.5 — проходит; для танка глубина 1 — `point_wet:2`); глубокая вода в квадрате 8-клеточного корабля достаточна; `WaterOnly` по тому же знаку; `RULEUMT_SurfacingSub` — `water` без конфликта. Рантайм с настоящими модулями: морской отряд на дне `12` под водой `17.5` уходит (`dispatch_recorded`, снапшот `water=3 dry=0`), на суше ждёт и пишет `x=100 z=300 terrain=12 surface=12`, заказ `ship:2` не тронут и `trajectory_water_only` нет; мелководье (глубина 1) на второй точке — `point_dry:2` с `surface=13`; танк на мокрой точке — `point_wet:2`; наземный заказ на водной траектории — `trajectory_water_only_no_amphibious`, заказ цел; `tank+hover+ship` → `hover:2,ship:1`, `dropped=1`; точка ушла на сушу — состав игрока вернулся. Текст: один `trajectoryTerrain`, `trajectoryEnv()` в трёх местах, `Terrain=function(x,z)` не осталось, литералы v149 на месте |
| `tests/test_v194_package.py` (26) | архив равен собранному набору; проверки v175…v193 сохранены (байт-в-байт `trajectory.lua` с v184/v185/v187 снят — его пинит новая проба); новая проба текста рантайма, модели, подписей, README; Lua 5.0 `loadfile` и лимит upvalue |
| `tests/test_v194_render.py` (143) | случаи v182…v193 на оверлее v194; `ui.lua` и слои байт в байт с v193; дифф `localization.lua` — ровно одна пара подписей; три пин-пробы `localization.lua` (v191–v193) заменены |
| `tests/test_v194_regression.py` (588) | вся цепочка на оверлее v194; `REPLACED` — одна проба v147 (чтение террейна внутри блока маршрутизации переехало в общий `trajectoryTerrain`) |
| гейт `tools/nondet_scan.py` | пути v194, 0 открытых находок |

## 6. Что проверить в игре

1. Морская группа, траектория из 2–3 точек в море, группа назначена: в списке
   траекторий `вода N` равно числу точек; после сбора — `trajectory_route … steps=`
   и `dispatch_recorded`, отряд идёт по точкам.
2. Точка в полосе прибоя (по колено): строка точки «не пройти: суша или
   мелководье для морских», в логе `trajectory_route_unfit … reason=point_dry:N
   terrain=… surface=…` с разницей меньше 1.5; сдвинуть точку глубже — отряд
   уходит.
3. Наземная группа с точкой в воде: «не пройти: вода для наземных», `point_wet:N`;
   амфибии/ховеры того же отряда уходят (`trajectory_route_split`).
4. Наземная группа с траекторией целиком по воде: `trajectory_water_only
   dropped=N`, в заказе остаются амфибии ×2 (и корабли/авиация как есть);
   сдвинуть точку на сушу — заказ возвращается.
5. Корабли Серафим (`xss0201`, `RULEUMT_SurfacingSub`): в `trajectory_route_unfit`
   / `_split` `motion=water`, не `none`.
