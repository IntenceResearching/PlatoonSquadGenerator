# What Makes AI? [A Guide On Learning Supcom AI]

- Источник: старый форум FAF (phpBB, read-only архив):
  <https://forums.faforever.com/viewtopic.php?f=88&t=18359> (раздел «AI modifications», f=88).
- Автор: Azraeel (FAF: Azraeelian-Angel), разработчик Swarm AI. Два поста: 04 Nov 2019 03:22 (`#p179415`)
  и 26 Apr 2020 17:17 (`#p183610`).
- Снято 2026-12-30 через текстовый рендер страницы; картинки — внешние ссылки на imgur, в репозиторий
  не скачивались (нет доступа), приводятся как ссылки. Текст автора сохранён дословно (англ.), включая
  опечатки; форумная обвязка (подписи, аватары, «Who is online») убрана.

---

## Post 1 — Azraeel, 04 Nov 2019, 03:22

Supreme Commander AI

Supreme Commander AI is very unique, You never get one behavior out of it. A Simple line change in the
code can make the AI act completely different. A Lot Of People don't know, How AI Truly Works in
Supcom... So Today I Will Be Explaining :)

Lets start off with the basics

Supreme Commander AI works through LUA Code. These AI's work through Basetemplates, That grabs
AIBuilders and AIBuilderGroups... AIBuilderGroups hold the information to build units, structures,
defenses, and more! Priority is also important is decides what the AI does first!

AIBuilders look like this: ![Image](https://i.imgur.com/BMUbLC1.png)

AIBuilders have Build Conditions that are programmed from the Editor File that holds the
UnitCountBuildConditions.lua or EconomyBuildConditions.lua and etc

These affect when these Units, Structures, and etc are Built and why they are built. Builders can
adaptive to if the enemy has "This or That." Example: If You set the Builder to build a Factory when
the enemy has more factories then your ai does, or Building SMD when Nuke Launcher Spotted...

Next is Platoonformers... PlatoonFormers take Units, Structures, and etc and makes them do stuff like
Attacking Building and more. They basically order units to do stuff...

Here is an Example: ![Image](https://i.imgur.com/jR9xi6L.png)

This is a raid platoon, it does from Mass Marker to Mass Marker Looking for Enemy Mexes To Raid... It
avoids bases in a radius and tries to skirt around and raid the enemy. It can also hold mexes to stop
enemy from recapturing them.

Next is Platoon Templates... Platoon Templates are what can get assigned to the Platoon that the
PlatoonFormer has assigned to it. It also has the plan of how it behaves. Plans are what are used to
make it think.

Here is an Example: ![Image](https://i.imgur.com/t8l3a9e.png)

Platoon Templates can have min and max number of units assigned to that Platoon. They can assign use a
formation like Attack or Growth. It can also pick from Categories of units like Indirectfire units or
directfire units.

Expansions

Expansions are good for expanding swarm's eco and land. Expansions are entirely different bases that
act on there own. They have there own Basetemplates and everything. Expansions can be very useful to
the ai. Note: All Start Markers are counted as Expansions ;) . Engineers can set up these expansions
using builders like this.

![Image](https://i.imgur.com/DqKF7pa.png)

Expansions can have many requirements and have tons of builderdata.

```lua
BuildStructures = {
    'T1LandFactory',
    'T1Radar',
```

Determines what the engineer that sets up the base builds. Only the First Engineer!

```lua
LocationType = 'LocationType',
ThreatMin = -1000,
ThreatMax = 100,
ThreatRings = 1,
```

This determines if the engineer will go there, it will not go there if the threat is high :D. Meaning
if units are there, the engineer will not go there.

Examples of AI Builders

![Image](https://i.imgur.com/85KDokZ.png)

This is a simple Land AI Builder that Allows him to build Tanks. He can have 25 Tanks in the Pool. The
Pool holds all units that are currently not in a Platoon. This can allow him to use the Function

```lua
{ UCBC, 'PoolLessAtLocation', { 'LocationType', 25, categories.DIRECTFIRE * categories.LAND }},
```

To Get a Ratio of Tanks to Artillery and AA, this allows him to not overbuild AA or Artillery compared
to Tanks.

I'll be updating this with more and more information as time goes on :shock:

Ссылки из подписи автора: тема Swarm AI <https://forums.faforever.com/viewtopic.php?f=88&t=18142>;
Discord AI-Development <https://discord.gg/ChRfhB3>.

## Post 2 — Azraeel, 26 Apr 2020, 17:17

AI Builders

![Image](https://i.imgur.com/R5Gkyf8.png)

This is a standard Factory Builder. All AIs Have These Standard Factory Builders. My AI (Swarm) Can
build up to 12 Factories in the Main base. Any extra factories will be built in Expansions. This allows
him not to spam too factories, and also allows him to keep his base more clean.

He uses a storageratio to build these factories, For Example.

```lua
{ EBC, 'GreaterThanEconStorageRatio', { 0.5, 0.30}},
```

He can have 5% of the mass bar filled and 30% of the total energy bar filled and he can build one of
these factories.

---

## Куда это ведёт в коде FAF (ориентир для PSG)

- `lua/editor/UnitCountBuildConditions.lua`, `lua/editor/EconomyBuildConditions.lua` — условия
  билдеров (в FAForever/fa; в этот снимок не копировались).
- `lua/platoon.lua` (копия: `../faforever-fa/lua/platoon.lua`) — поведения платунов («plans»).
- `lua/sim/FactoryBuilderManager.lua` (копия: `../faforever-fa/lua/sim/FactoryBuilderManager.lua`) —
  как AI ставит юниты в очередь заводов; полезно сравнивать с `IssueBuildFactory` в PSG.
- Современное описание той же архитектуры — страница вики «AI Modding»:
  `../faf-wiki/Development/AI/AI-Modding.md`.
