# Источник: spooky-db (Unit Database) — FAForever/spooky-db

- Приложение: <https://faforever.github.io/spooky-db/#/>; репозиторий <https://github.com/FAForever/spooky-db>
  (ветка `master`, коммит `06a153a317b9e19b4c0f1f7df605037ab4f0f54f`, 2024-06-17; данные
  обновляются workflow-ами). Лицензия по README — WTFPL. Снято 2026-12-30.
- `README.upstream.md` — README репозитория (байт в байт).
- `units-index.json` — `app/data/index.json` из репозитория (`version` = 3810, 503 юнита), переписан
  компактно (без отступов, 1 207 165 → ~720 000 байт); значения не менялись. Поля юнита: `Id`,
  `Categories`, `Description`, `General` (`UnitName`, `FactionName`, `Icon`, `Classification`),
  `Economy` (`BuildCostMass/Energy`, `BuildTime`, `BuildRate`), `Defense`, `Intel`, `Physics`,
  `Weapon[]`, `StrategicIconName`, `Display.Abilities`, `Veteran`, `Wreckage`.
- `units-index.tsv` — производная таблица (наша, сгенерирована из JSON): `Id`, `Faction`, `Tech`,
  `Layer`, `Factory`, `Description`, `UnitName`, `BuildCostMass`, `BuildCostEnergy`, `BuildTime`,
  `StrategicIcon`, `Categories`. 503 строки, 87 заводов (категория `FACTORY`). Удобно для grep по
  blueprint-ID при написании тестов/шаблонов.
- Альтернатива: Unit Database Rackover <https://unitdb.faforever.com/> (только ссылка).
