# FAF-helpers — ресурсы по моддингу FAF: ссылки и локальные снимки

Список ресурсов, который Balthazar выложил в Discord 21.08.2021 (и который в текущей редакции живёт на
странице вики [Modding — General](https://wiki.faforever.com/en/Development/Modding)), собран здесь в
одном месте: **каждая ссылка + что это + где лежит локальная копия в репозитории**. Снимки сняты
**2026-12-30** и лежат в [`docs/external/`](docs/external/) — в каждой папке есть `SOURCE.md` с
репозиторием/коммитом/датой/лицензией и перечнем отличий от оригинала (если они есть).

Статусы: **снимок** — материал скопирован в репозиторий; **транскрипция** — страница была недоступна
для скачивания, текст переписан в markdown без потерь; **ссылка** — только ссылка (копировать нечего
или нельзя).

> Снимки — справочные копии для чтения, в релизные zip мода они не входят. Лицензии у источников
> разные (см. `SOURCE.md`); у части источников лицензия не указана. Для включения чужого кода в мод
> это не основание — только для изучения.

## 1. Сводная таблица

| № | Ссылка Balthazar | Что это | Снимок в репозитории | Статус |
| --- | --- | --- | --- | --- |
| 1 | <https://wiki.faforever.com/en/Development/Vault/Rules> | правила vault (карты и моды) | `docs/external/faf-wiki/Development/Vault/Rules.md`, `Guidelines.md`, `Vault.md`; лицензия — `docs/external/vault/vault-license.md` | снимок + транскрипция |
| 2 | <https://github.com/The-Balthazar/SupCom-Mod-Tutorials/wiki> | «Getting Started» — учебник Balthazar по sim-модам | `docs/external/balthazar-supcom-mod-tutorials/wiki/` (10 страниц) + `examples/` (3 мода-примера) | снимок |
| 3 | <https://wiki.faforever.com/t/modding?lang=en> | все страницы вики с тегом `modding` | `docs/external/faf-wiki/Development/**` (31 файл, перечень в §3) | снимок |
| 4 | <https://github.com/FAForever/fa> | игровой репозиторий FAF (hooking, load order) | `docs/external/faforever-fa/` — `lua/MODS.LUA`, `lua/system/import.lua`, `lua/system/Blueprints.lua`, `init*.lua`, `engine/**`, `docs/**`, `setup/**`, выборка `lua/` | снимок (выборка) |
| 5 | <https://forums.faforever.com/viewtopic.php?f=88&t=18359> | гайд Azraeel «What Makes AI?» | `docs/external/forum/azraeel-what-makes-ai-2019.md` | транскрипция |
| 6 | <https://gitlab.com/supreme-commander-forged-alliance/other/audio> | как делать звуковые банки (XACT) для карт/модов | `docs/external/gitlab-audio/README.upstream.md` | транскрипция README |
| 7 | <https://supcom.fandom.com/wiki/LUADOC_1.5.3599> | LUADOC 1.5.3599 — список функций движка | та же таблица на FAF-вики: `docs/external/faf-wiki/Development/Modding/LUADOC.md`; расширенная — `LUAGLOBALS.md` | снимок (через FAF-вики) |
| 8 | <https://gist.github.com/HardlySoftly/fc4945cf6fb99e1f8f0e1b8fbb023971> | moho reference в JSON (1745 функций, 72 пространства) | `docs/external/hardlysoftly-moho-reference/moho_reference.json` | снимок |
| 9 | <https://supcom.fandom.com/wiki/Blueprint> | формат unit-blueprint | порт на FAF-вики: `docs/external/faf-wiki/Development/Modding/Blueprints.md`; современная типизированная версия — `docs/external/faforever-fa/engine/Core/Blueprints/UnitBlueprint.lua` | снимок (через FAF-вики) |
| 10 | <https://supcom.fandom.com/wiki/Blueprint/Weapon> | оружие в blueprint | порт: `docs/external/faf-wiki/Development/Modding/Weapon.md`; `engine/Core/Blueprints/WeaponBlueprint.lua` | снимок (через FAF-вики) |
| 11 | <https://faforever.github.io/spooky-db/#/> | Unit DB (spooky) | `docs/external/spooky-db/units-index.json` (503 юнита, версия данных 3810) + наша таблица `units-index.tsv` + `README.upstream.md` | снимок данных |
| 12 | <https://www.uuidgenerator.net/> | генератор UID для `mod_info.lua` | — (любой UUID v4; в тестах репо UID проверяется как строка) | ссылка |
| 13 | <https://github.com/Exotic-Retard/SupCom_Import_Export_Blender/tree/Blender2.79> | Blender 2.79: импорт/экспорт `.scm`/`.sca` | `docs/external/tools/Blender-ExoticRetard-Blender2.79-README.md` | снимок README |
| 14 | <https://github.com/Oygron/SupCom_Import_Export_Blender/tree/74f4929ecafeafa2a89dac0cfe631c77eb7d445a> | Blender 2.80 | `docs/external/tools/Blender-Oygron-2.80-README.md` | снимок README |
| 15 | <https://github.com/Exotic-Retard/SupCom_Import_Export_Blender> | Blender 4.1+/4.2 LTS | `docs/external/tools/Blender-ExoticRetard-master-README.md` | снимок README |
| 16 | <https://github.com/Solstice245/scstudio> | Blender 3.0 (scstudio) | `docs/external/tools/scstudio-README.md` | снимок README |
| 17 | <https://github.com/BlackYps/FAF-Icon-Generator> | GIMP-скрипт для стратегических иконок | `docs/external/tools/FAF-Icon-Generator-README.md`, `FAF-Icon-Generator-icon_generator.py` | снимок README + скрипт |
| 18 | <https://forum.faforever.com/topic/2373/ai-development-guide-and-m27ai-v1-devlog> | AI Development Guide и девлог M27AI | `docs/external/forum/m27ai-devlog-topic-2373-first-post.md`; сам гайд — Google Docs (недоступен, ссылки внутри) | транскрипция первого поста |

Дополнительно с той же страницы вики «Modding — General» (редакция 2026-03-20), чего нет в списке 2021 года:

| Ссылка | Что это | В репозитории |
| --- | --- | --- |
| <https://wiki.faforever.com/en/Development/Modding/Modding> | «Modding — Introduction»: как оформить мод и хукать файлы | `docs/external/faf-wiki/Development/Modding/Modding.md` |
| <https://github.com/FAForever/fa/blob/develop/setup/setup-english.md> | настройка среды разработки (есть и `setup-russian.md`) | `docs/external/faforever-fa/setup/` |
| <https://github.com/FAForever/fa/blob/develop/lua/MODS.LUA> | официальная справка: формат мода, load order, blueprint merge, подмена иконок, UI-скины, AI lobby options | `docs/external/faforever-fa/lua/MODS.LUA` |
| <https://www.youtube.com/watch?v=SYfb_XhH25si> | Robotnik's Basic Modding Tutorial (видео ~20 мин) | ссылка |
| <https://wiki.faforever.com/en/Development/Modding/Creating-UI-Mods> | UI-моды: что хукать, откуда данные, hotkeys | `docs/external/faf-wiki/Development/Modding/Creating-UI-Mods.md` |
| <https://wiki.faforever.com/en/Development/Modding/Creating-models> | модели, текстуры, траки, анимация | `…/Creating-models.md` |
| <https://wiki.faforever.com/en/Development/Missions/Mission-Scripting> | скриптинг миссий (примеры аудио/видео) | `…/Missions/Mission-Scripting.md` |
| <https://github.com/FAForever/fa/blob/develop/engine/Core/Blueprints/UnitBlueprint.lua>, `WeaponBlueprint.lua` | типизированная документация blueprint-ов | `docs/external/faforever-fa/engine/Core/Blueprints/` |
| <https://unitdb.faforever.com/> | Unit Database (Rackover) | ссылка |
| <https://github.com/FAForever/fa-lua-vscode-extension> | IntelliSense FAF Lua для VS Code (упомянут в Tips for Modding Efficiently) | ссылка |
| <https://github.com/4z0t/faf-ui-mods> | современные UI-моды 4z0t (пример стиля кода) | ссылка |
| ModBootstrap mod | мод-заготовка с test loop — **только в vault** (`/Development/Modding/ModBootstrap-mod`) | описание: `…/Modding/ModBootstrap-mod.md` |
| <https://wiki.faforever.com/en/Development/Console_Commands> | консольные команды | `docs/external/faf-wiki/Development/Console_Commands.md` |

## 2. Правила vault — что важно для PSG

Источник: `docs/external/faf-wiki/Development/Vault/Rules.md` (ред. 2026-12-08), `Guidelines.md`,
`docs/external/vault/vault-license.md`.

- Нарушения → санкции загрузившему и скрытие контента.
- Контент — под [FAF vault license](docs/external/vault/vault-license.md) или свободнее (у репо —
  MIT, это свободнее; при загрузке автор дополнительно даёт FAF безотзывную лицензию на
  использование/изменение ради совместимости и продвижения FAF).
- **В имени мода не должно быть номера версии** (`PlatoonSquadGenerator-183.zip` на GitHub — нормально,
  поле `name` в `mod_info.lua` — без версии; `version` — целое, каждая загрузка больше предыдущей;
  `uid` — новый на каждую версию; см. Balthazar 101 и `MODS.LUA`).
- Полная атрибуция всех участников и включённого чужого контента.
- **AI-generated или AI-assisted контент должен быть видимо раскрыт** — для этого мода это
  обязательный пункт описания/README при загрузке в vault.
- Guidelines: имя и описание не вводят в заблуждение; тестовые сборки в vault не класть (и удалять);
  моды не копируют неизменённые файлы игры, а ссылаются на них; большие файлы должны того стоить.
- В `AGENTS.md` §4 «Источники» уже есть ссылки на Rules/Guidelines; здесь — локальные копии.

## 3. Страницы FAF-вики с тегом `modding` (и соседние), снятые из `FAForever/wiki-pages`

Копии в `docs/external/faf-wiki/Development/…` (коммит `84e1630`, 2026-12-30). Перечень с тегом:

- `Modding/Blueprints.md` — Blueprints · `Game-Development/Command-Line-Switches.md` — ключи запуска ·
  `Modding/Creating-models.md` — Creating Models · `Modding/Creating-UI-Mods.md` — Creating UI Mods ·
  `Development.md` — Creation & Development · `Modding/LUAGLOBALS.md` — FA Lua Globals ·
  `Shaders/overview.md` — Shaders · `Modding/LUADOC.md` — LUADOC 1.5.3599 · `Modding/Mod-test-loop.md`
  — Mod Test Loop · `Modding/ModBootstrap-mod.md` — ModBootstrap mod · `Modding.md` — Modding (General)
  · `Modding/Modding.md` — Modding (Introduction) · `Modding/Tips-for-Modding-Efficiently.md`.
- Соседние (без тега, но из того же раздела): `Modding/Weapon.md`, `Modding/Modding_Emitters.md`,
  `Modding/Shaders.md`, `Vault.md`, `Vault/Rules.md`, `Vault/Guidelines.md`, `AI/AI-Modding.md`,
  `AI/Custom-AIs.md`, `Console_Commands.md`, `Game-Development/FAF-Development.md`,
  `Game-Development/Bug-Reporting-and-Testing.md`, `Introduction-to-development.md`,
  `Contributing-To-FAF.md`, `Running-the-game-multiple-times.md`, `Shaders/terrain-shaders.md`,
  `Missions/Mission-Scripting.md`.

Самое полезное для PSG из этих страниц:

- **Хуки = конкатенация файлов** (`Modding/Modding.md`): `hook/lua/.../file.lua` дописывается в конец
  оригинала; деструктивный хук — та же функция, конструктивный — `local old = Fn; function Fn(...) old(...) ... end`,
  лучше внутри `do ... end` (Balthazar 202.2), чтобы `old` не утёк другим модам.
- **UI-моды** (`Creating-UI-Mods.md`): новый элемент UI — хук `CreateUI` в `lua/ui/game/gamemain.lua`;
  `UserSync.lua` хукать не нужно — `AddOnSyncHashedCallback(fn, "Категория", "MyMod_Id")`; код
  выносить в отдельный модуль (`import`), оборачивать в `pcall`, минимум работы при импорте;
  `__moduleinfo.OnDirty/OnReload` для перезагрузки; hotkeys через `keymapper.SetUserKeyAction`;
  выделение — `OnSelectionChanged`, `Hidden`/`SetIgnoreSelection`.
- **Цикл тестирования** (`Mod-test-loop.md`, `Tips-for-Modding-Efficiently.md`,
  `Command-Line-Switches.md`): запуск с `/EnableDiskWatch` (+ `/log`, `/showlog`, `/map`, `/nomovie`),
  файл-тест, который переимпортируется каждый такт; `F9` — лог; `LOG/SPEW/WARN`.
- **Sim ↔ UI**: `SimCallbacks.lua` (UI → Sim), `UserSync.lua` / `Sync` (Sim → UI); UI видит только
  свои юниты и то, что прислал Sim.
- **Отличия Lua FAF** (`Modding/Modding.md`, `faforever-fa/docs/development-start-here/lua-syntax.md`):
  `#` — комментарий, длина — `table.getn`; `for k, v in t do` без `pairs`; см. `docs/ENGINE-RULES.md`.

## 4. FAForever/fa — hooking и load order (снимок `docs/external/faforever-fa/`, коммит `fc8e91e`)

- `lua/MODS.LUA` — документ-справка от FAF: все поля `mod_info.lua` (`before`/`after` — порядок
  применения, `requires`/`requiresNames`, `ui_only`, `exclusive`, `conflicts`, `icon`, `mountpoints`),
  как работает хук (`:155`), `ModBlueprints` и merge (`:244–247`), подмена стратегических иконок
  (`:341`), **топологическая сортировка модов по `before`/`after`** с детерминированным порядком по
  UID (`:601–`), типы модов (`:389`).
- `lua/system/import.lua` — `import()`, кэш модулей, `__moduleinfo`, применение `/hook/` файлов.
- `lua/system/Blueprints.lua` — загрузка `.bp`, `Merge = true`, производные `BlueprintId`, `ModBlueprints`.
- `init.lua`, `init_shared.lua`, `init_faf.lua`, `init_data.md` — порядок монтирования `.scd`/`.nx2`,
  куда монтируются папки модов (`/mods/<name>/`), как FAF выбирает активные моды.
- `engine/` — **типизированный LUADOC**: `Sim.lua` (`IssueBuildFactory(units, blueprintID, count)`,
  `IssueFactoryRallyPoint`, `IssueClearFactoryCommands`, …), `Sim/Unit.lua` (`GetRallyPoint`,
  `GetCommandQueue`, …), `Sim/CPlatoon.lua`, `Sim/CAiBrain.lua`, `User.lua`, `User/UserUnit.lua`,
  `Core.lua`, `Core/Categories.lua`, `Core/Blueprints/*`.
  **Осторожно:** аннотации описывают намерение, не поведение: `Sim.lua:793–802` обещает
  `---@return SimCommand`, а во всех наших игровых логах `IssueBuildFactory` возвращал `nil`
  (1073/1073, правило E-11 в `docs/ENGINE-RULES.md`). Аннотации — подсказка, лог — факт.
- `lua/sim/units/FactoryUnit.lua`, `lua/sim/Unit.lua`, `lua/sim/FactoryBuilderManager.lua`,
  `lua/platoon.lua`, `lua/aibrain.lua` — как сама игра и её AI работают с заводами, очередью и ралли.
- `lua/SimCallbacks.lua`, `lua/UserSync.lua`, `lua/SessionInit.lua`, `lua/simInit.lua` — мост UI↔Sim и
  старт сессии; `lua/ui/game/gamemain.lua`, `selection.lua`, `construction.lua` — точки входа UI.
- `AGENTS.md`, `CONTRIBUTING.md`, `annotation.md`, `docs/development-start-here/*` — соглашения FAF,
  Lua-контексты, отладчик, как читать `---@` аннотации; `setup/setup-russian.md` — настройка среды
  по-русски.

## 5. AI-гайды

- **Azraeel, «What Makes AI?»** (2019–2020) — `docs/external/forum/azraeel-what-makes-ai-2019.md`:
  Basetemplates → AIBuilders/AIBuilderGroups (с Build Conditions из `lua/editor/*BuildConditions.lua`)
  → PlatoonFormers → Platoon Templates (min/max юнитов, формация, категории) → plans; expansions;
  пример фабричного билдера с `GreaterThanEconStorageRatio`.
- **maudlin27, AI Development Guide / M27AI devlog** — `docs/external/forum/m27ai-devlog-topic-2373-first-post.md`:
  ссылки на Google Docs гайда и девлога, GitHub <https://github.com/maudlin27/M27AI> (GPL-3.0; для
  PSG интересны `lua/AI/M27FactoryOverseer.lua`, `M27PlatoonFormer.lua`, `M27PlatoonUtilities.lua`,
  `hook/lua/sim/FactoryBuilderManager.lua`), M28AI devlog. Версия v19 девлога — «Rally points».
- **Вики «AI Modding»** — `docs/external/faf-wiki/Development/AI/AI-Modding.md` (66 КБ, современное
  описание той же архитектуры), «Custom AIs» — как подключать кастомные AI в лобби.

## 6. Справочники функций движка — какой когда брать

| Источник | Формат | Когда |
| --- | --- | --- |
| `faforever-fa/engine/**` | Lua с `---@` аннотациями (типы, параметры, «takes N ticks») | основной: сигнатуры и типы |
| `faf-wiki/Development/Modding/LUAGLOBALS.md` | таблица NS/Class/Function/Description (1248 строк) | быстрый grep по имени, в т. ч. User/UI-классы `CMaui*` |
| `faf-wiki/Development/Modding/LUADOC.md` (= fandom LUADOC 1.5.3599) | список «имя / INFO:» по пространствам | исторический оригинал GPG |
| `hardlysoftly-moho-reference/moho_reference.json` | JSON | машинная проверка «есть ли такая функция» |
| `spooky-db/units-index.tsv` / `.json` | таблица/JSON юнитов | blueprint-ID, категории, стоимость, заводы (`FACTORY`) |

## 7. Как обновить снимки

```bash
# FAF wiki (git-зеркало Wiki.js)
git clone --depth 1 --filter=blob:none --sparse https://github.com/FAForever/wiki-pages.git
cd wiki-pages && git sparse-checkout set --no-cone '/Development.md' '/Development/**'
# FAForever/fa — только нужные пути
git clone --depth 1 --filter=blob:none --sparse https://github.com/FAForever/fa.git
cd fa && git sparse-checkout set --no-cone '/docs/*.md' '/docs/development/**' '/docs/development-start-here/**' \
  '/engine/**' '/lua/MODS.LUA' '/lua/system/*.lua' '/init*.lua' '/setup/**' '/AGENTS.md' '/annotation.md' '/init_data.md'
# Balthazar
git clone --depth 1 https://github.com/The-Balthazar/SupCom-Mod-Tutorials.wiki.git
git clone --depth 1 https://github.com/The-Balthazar/SupCom-Mod-Tutorials.git
# gist и spooky-db через GitHub API
gh api gists/fc4945cf6fb99e1f8f0e1b8fbb023971 --jq '.files[].content' > moho_reference.json
gh api -H "Accept: application/vnd.github.raw" repos/FAForever/spooky-db/contents/app/data/index.json
```

Форумы, Google Docs и GitLab из песочницы недоступны (белый список хостов) — их тексты снимались через
текстовый рендер страниц и переписаны вручную; при обновлении сверять с оригиналом по ссылкам выше.
