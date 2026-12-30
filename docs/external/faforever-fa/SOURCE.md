# Источник: FAForever/fa (игровой репозиторий FAF) — выборка файлов

- Репозиторий: <https://github.com/FAForever/fa>, ветка `develop`,
  коммит `fc8e91e45cae1b6e9c623cd71e0185fd6f188e67` (2026-12-29 17:55 −08:00). Снято 2026-12-30,
  пути сохранены как в репозитории, файлы скопированы байт в байт.
- Лицензия: в корне репозитория файла LICENSE нет (`docs/LICENSE` — MIT темы just-the-docs, не кода);
  код FAF — модификации Lua-слоя игры GPG/THQ Nordic. Скопировано как справочный снимок для чтения,
  **не для включения в релиз мода**.

Что взято и зачем:

| Путь | Зачем |
| --- | --- |
| `AGENTS.md`, `CONTRIBUTING.md`, `README.md`, `README-russian.md` | соглашения проекта: хуки, load order, стиль, как работать с репо |
| `annotation.md` | как размечены типы (`---@class`, `---@param`) — ключ к чтению `engine/` |
| `init_data.md`, `init.lua`, `init_shared.lua`, `init_faf.lua`, `mod_info.lua` | порядок монтирования `.scd`/`.nx2`/модов, что такое init-файл FAF |
| `lua/MODS.LUA` | **официальная справка по формату модов**: mod_info, load order (`before`/`after`), blueprint merge, подмена стратегических иконок, UI-скины, AI lobby options |
| `lua/system/import.lua` | механизм `import()` и хуков (`/hook/...` — конкатенация), `__moduleinfo`, disk watch |
| `lua/system/Blueprints.lua` | загрузка blueprint-ов, `ModBlueprints`, merge, derived ID |
| `lua/system/class.lua`, `config.lua`, `repr.lua`, `utils.lua` | класс-система FAF Lua, `repr`/`table.*`-утилиты |
| `lua/SessionInit.lua`, `lua/simInit.lua`, `lua/SimCallbacks.lua`, `lua/UserSync.lua` | старт сессии, мост UI→Sim (`SimCallback`) и Sim→UI (`Sync`) |
| `lua/sim/Unit.lua`, `lua/sim/units/FactoryUnit.lua`, `StructureUnit.lua`, `MobileUnit.lua` | базовый юнит и заводы: `OnStartBuild`/`OnStopBuild`, ралли, очередь, `GetRallyPoint` |
| `lua/sim/FactoryBuilderManager.lua`, `lua/aibrain.lua`, `lua/platoon.lua`, `lua/defaultunits.lua` | как AI FAF ставит юниты в очередь и водит платуны |
| `lua/ui/game/gamemain.lua`, `selection.lua`, `construction.lua` | точки входа UI-модов (`CreateUI`, `OnSelectionChanged`), панель очереди завода |
| `lua/keymap/keybindResources.md` | где лежат хоткеи |
| `engine/**` (`Sim.lua`, `User.lua`, `Core.lua`, `Enums.lua`, `Library.lua`, `moho.lua`, `Sim/*`, `User/*`, `Core/*`, `Core/Blueprints/*`) | **типизированная документация движка** — современный LUADOC: все глобальные функции Sim/User/Core и классы moho (`CPlatoon`, `CAiBrain`, `Unit`, `UserUnit`, …), `UnitBlueprint.lua`/`WeaponBlueprint.lua` — поля blueprint-ов |
| `docs/*.md`, `docs/development/**`, `docs/development-start-here/**` | сайт документации FAF: окружение разработки, Lua-контексты, отладчик, анализ крашей |
| `setup/setup-english.md`, `setup/setup-russian.md`, `setup/bin/*` | гайд по настройке среды разработки (есть русская версия) и локальный запуск игры из репозитория |

Не копировалось: `units/` (blueprint-ы), `lua/AI/**`, `lua/editor/**`, `lua/platoontemplates.lua`, медиа,
остальной `lua/` (~10 МБ). Их всегда можно взять по коммиту выше.
