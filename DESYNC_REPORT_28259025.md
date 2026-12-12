# Разбор десинка: логи game_28259025 (MacJoystick) и game_28259025salo (Salo2016)

Кооп-игра (x1ca_006), FAF **game version 3841**, оба клиента на **одном коммите**
`f643861f1a37c4f7d72d66582d7cd495c442a515`, Client 2026.11.2.

## TL;DR

Десинк **на входе в игру**, не в логике модов и не в твоём коде плятунов:

```
warning: Checksum for beat 0 mismatched: ...
warning: Desync at beat 1 tick 0.20000000298023
```

Beat 0 = состояние `RuleInit` (порядок модов, хуки, блюпринты). Дальше игра идёт
**23 минуты синхронно** (coop_prodt, десинк-проба и юнит-дампы совпадают бит-в-бит).
То есть расхождение целиком в фазе инициализации.

## 1. Главная причина: разный порядок sim-модов (баг FAF, исправлен после 3841)

Набор одинаковый (18/18 UID), а порядок разный ровно у двух модов:

```
[DESYNC_PROBE] order 2  25D57D85-...-BREW-BOATS00000001  (BrewLAN: Tea Party)   <- у MacJoystick
[DESYNC_PROBE] order 10 supreme_commander_domain_32     (Supreme Commander Domain)
                                vs
[DESYNC_PROBE] order 2  supreme_commander_domain_32
[DESYNC_PROBE] order 10 25D57D85-...-BREW-BOATS00000001
[DESYNC_PROBE] order-total n=18 h=375300096 (Mac) / 1997623296 (Salo)
```

Подтверждение в движке — порядок хуков simcallbacks разный:

| # | MacJoystick (game_28259025.log) | Salo2016 (…salo.log) |
|---|---|---|
| 1 | desync-probe | **faf-base-domains** |
| 2 | roguelikemode | desync-probe |
| 3 | **faf-base-domains** | roguelikemode |
| 4 | blackopsfaf-unleashed | blackopsfaf-unleashed |

Причина в FAF (код 3841): `lua/MODS.LUA -> ModTopSort()` обходил **хеш-таблицу**
`mods_to_sort` через `for uid in mods_to_sort`, а `GetActiveModsFiltered` заполняет её
в порядке итерации `AllMods()`. Для модов без `before`/`after` итоговый порядок
зависел от: **сколько модов установлено** (Mac — 349, Salo — 68) и как легли коллизии
хешей. Ровно этот баг описывает PR
[FAForever/fa#7410](https://github.com/FAForever/fa/pull/7410) “Make the sim mod load
order the same on every machine” (мердж 2026-11-15, в релиз 3841 **не вошёл**;
в 3841 всё ещё `for uid in mods_to_sort` и предупреждение “load order will be arbitrary”).

Поскольку порядок разный — Bp-хуки и `simcallbacks` выполняются в разном порядке,
порядок применения правок к юнитам разный -> другое состояние на старте.

**Фикс (любой из):**
- обновиться на FAF-билд, где есть #7410 (сейчас только `develop`);
- либо временно: у обоих игроков **одинаковый набор установленных модов** — тогда
  итерация хеша совпадает (это и есть смысл «одинаковых модов у всех»);
  проще всего у Mac почистить лишние (349 -> ~68), либо у Salo поставить недостающие;
- либо прописать в `mod_info.lua` явные `before`/`after` между
  `supreme_commander_domain_32` и `BREW-BOATS00000001` (Tea Party) в обоих модах.

## 2. Второй симптом: разное число modded-юнитов (333 vs 330)

```
Mac : Blueprints Loading... completed: 606 original, 333 modded, and 142 preset units
Salo: Blueprints Loading... completed: 606 original, 330 modded, and 142 preset units
```

`stats.UnitsMod` в `lua/system/Blueprints.lua` считается как прирост
`original_blueprints.Unit` до `PreModBlueprints`/`ModBlueprints` — то есть **сырые**
записи из bp-файлов, ещё без merge/dedup. Ошибок в логе при загрузке нет, значит
разница от того, что при разном порядке хуков `BlueprintLoader`/`merge` получил разный
набор распознанных BP id (некоторые файлы в разных модах пишут один и тот же unit id —
кто загрузился первым, тот и определил запись). Тот же корень -> п.1.

Косвенно это подтверждает и Roguelike:
`categories BaseAll=606` (Mac) vs `BaseAll=604` (Salo) — разные имена юнитов на выходе.

## 3. Что десинком НЕ является (проверено)

- `Count: 254` строк DESYNC_PROBE в каждом логе — совпадают.
- Дампы юнитов: 229 юнитов, **0 расхождений по id/бп/hp/mass/energy/buildtime/shield**.
- `end mods=18 units=229 h=1487765504` — **одинаковый хеш** у обоих.
- `state t300 units=240 h=1186824192` — одинаковый.
- `COOP_PRODT` (AI/плятуны) — 9464 строк, **diff = 0**, включая t=2227.7 на обоих.
- `Roguelike Mode` лог — идентичен, кроме тех же `BaseAll=606/604`.
- `NUM PROPS = 796` — одинаково.
- Ошибки `terranunits.lua(104) nonexistent global` — 42 и 42, симметрично.
- Ошибки `faf-base-domains/domain_visual_prototype.lua` (1645 строк) — только у Mac
  и только **после** выхода из игры (дамп с строки 23577, `Run time: 0h37m49s`);
  в игровом времени их 0. На десинк не влияют (и там же дамп `lazyvar/layouthelpers`).

## 4. Мелочи, которые не про десинк, но стоит починить

- `warning: Attempt to set game option by a non-host` (Salo, строка 688, `/difficulty`)
  — клиент пытается ставить опцию игры. Не смертельно, но стоит убрать из UI-мода.
- `Keybindings cannot find action "platoon_probe_start/stop/snapshot"` (Num1/2/3) —
  у Mac в keyactions нет этих экшенов; значит **плятун-проба на Num1/2/3 у Mac
  не сработает**. Если ждал от неё данных — добавляй `keyactions.lua` или переключи
  на другой триггер (на Salo они вообще не объявлены).
- `Hooked /loc/RU/strings_db.lua` есть только у Mac (RU-переводы модов) — влияние
  только на UI/локаль, не на sim.

## 5. Что делать дальше (по шагам)

1. Поставить `faf develop` (или дождаться релиза с #7410) и повторить ту же игру —
   если `order-total h` совпал и `Checksum for beat 0` зелёный, причина подтверждена.
2. Если нужен релизный 3841: выровнять **наборы установленных модов** у обоих
   (проще всего убрать у Mac ~280 лишних) — это меняет размер хеш-таблицы и заодно
   выравнивает порядок.
3. Дополнительно в `mod_info.lua` у `Supreme Commander Domain`/BrewLAN Tea Party
   прописать `after`/`before`, чтобы порядок не зависел от хеша вообще.
