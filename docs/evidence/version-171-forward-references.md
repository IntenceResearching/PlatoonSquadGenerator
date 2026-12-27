# v171: три вызова nil-global из-за forward reference

**Статус:** код и архив собраны, mock/Lupa и stock Lua 5.0 проверки зелёные;
**в FAF не запускалось**. Это не доказательство native-поведения.

## Что найдено

При аудите предыдущих версий newest → oldest нашёлся класс дефектов, который
пропускали source-only тесты: локальная функция объявлялась **после** функции,
которая её вызывает. В Lua такой вызов до declarations читается как глобальная
переменная; в модовом окружении она nil, и вызов падает.

| Дефект | Где в v170 | Когда появился | Затронутые версии |
| --- | --- | --- | --- |
| `quarantineDepartures(objects)` до `local function quarantineDepartures` | `runtime.lua:3366` против `:3743` | **v153** | v153…v170 |
| `Distance(origin, a.center)` до `local function Distance` | `experimental.lua:104` против `:120` | **v156** | v156…v170 |
| `livePinUnit(pinTarget.id, …)` до `local function livePinUnit` | `runtime.lua:5389` против `:6502` | **v165** | v165…v170 |

В v170 все три дефекта присутствуют одновременно. В v164…v156 остаются первые
два, в v155…v153 — только `quarantineDepartures`. В v152, v151, v150, v149 и
v148 в этом классе forward-reference вызовов локальных функций ошибок нет;
пять чистых версий подряд — остановка аудита по этому классу.

Ложные срабатывания сканера вручную отбракованы: например, `queue` в `unitIdle`
— локальная переменная внутри функции, а не вызов более позднего top-level
`local function queue`.

## Воспроизведение на v170 (Lupa)

Все три сценария выполнены на настоящем коде `experiments/rally-170`:

* `ExperimentalWaveTick` с готовым планом волны падает с
  `attempt to call global 'quarantineDepartures' (a nil value)`;
* `Module.Order` с равными id и `from` падает с
  `attempt to call global 'Distance' (a nil value)`;
* отправка траектории с закреплённым шагом в `TickGroup` заканчивается
  `g.fault=… attempt to call global 'livePinUnit' (a nil value)` и `g.sent=0`.

Это mock-воспроизведение, а не игровой лог FAF.

## Что изменила v171

* `lua/runtime.lua`: добавлены `local quarantineDepartures` и `local livePinUnit`
  до более ранних вызовов; определения записываются в эти локальные переменные.
* `lua/experimental.lua`: добавлен `local Distance` до `Module.Order`; определение
  записывается в эту локальную переменную.
* `mod_info.lua`: только `uid=platoon_squad_generator_171`, `version=171`;
  версияные имена кэшей в `runtime.lua` — `PSGComposition171`, `PSGSacu171`,
  `PSGExperimental171`.

Опубликованные ZIP и исходники v153…v170 не перезаписывались.

## Проверки

* `tests/test_v171_forward_references.py` — **8 OK**: три source-guard и три
  динамических сценария на v171 плюс три discriminator-теста на v170.
* `tests/test_v171_regression.py` — **527 OK**.
* `tests/test_v171_package.py` — **9 OK**; архив побайтово совпадает с упаковщиком.
* stock Lua 5.0 (`/tmp/psg-lua50/lua-5.0/lua`, собран из `lua/lua` tag `v5.0`):
  все файлы оверлея компилируются; до сборки полного прогона не было `test_v171_package`,
  после сборки полный прогон с `LUA50` — **3894 OK, 0 skipped, 4 expected failures,
  0 broken** (260 модулей, 4 jobs).
* `tests/test_lua50_compatibility.py` — archive parse/library checks OK.

## Что ещё не проверено

* Native FAF/LuaPlus: нужен игровой прогон v171; mock и stock Lua 5.0 его не
  заменяют.
* Отдельный кандидат по клику без `GetUnitById` (point pins через
  `GetUnitsInRect`) не относится к этим трём дефектам и не считается доказанным
  native-багом; он остаётся вне этой правки.
