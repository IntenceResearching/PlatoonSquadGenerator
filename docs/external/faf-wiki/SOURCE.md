# Источник: FAF Wiki (wiki.faforever.com) — git-зеркало `FAForever/wiki-pages`

- Репозиторий: <https://github.com/FAForever/wiki-pages>, ветка `main`,
  коммит `84e1630804bd38cb4ee0b9619872ee8a0ee243ba` (2026-12-30 03:10 UTC). Снято 2026-12-30.
- Это исходники страниц Wiki.js; файл `X/Y.md` = страница `https://wiki.faforever.com/en/X/Y`.
  Шапка (front matter) каждой страницы содержит дату последней правки. Относительные ссылки вида
  `/Learning/...` и `/images/...` ведут на вики, не внутрь репозитория.
- Лицензия: в репозитории `wiki-pages` файла LICENSE нет; материалы — документация сообщества FAF,
  скопированы как справочный снимок (не входят в релизные zip мода).
- Отличия от оригинала: `Development/Modding/LUAGLOBALS.md` — схлопнуты пробелы-выравнивание внутри
  ячеек markdown-таблицы (1 018 113 → ~117 000 байт), содержимое ячеек не менялось. Остальные файлы
  скопированы байт в байт. Картинки (кроме `images/modding/sim-ui.png`) не копировались.
- Дубликаты в корне вики (`Modding/Blueprints.md` и т. п., более старые редакции) не брались — только
  актуальные `Development/...`.

| Файл | Страница вики | Зачем |
| --- | --- | --- |
| `Development.md` | /Development | индекс раздела Creation & Development |
| `Development/Modding.md` | /Development/Modding | «Modding — General»: тот самый список ссылок, который Balthazar дал в Discord, в текущей редакции (2026-03) |
| `Development/Modding/Modding.md` | /Development/Modding/Modding | введение: mod_info, хуки (конкатенация файлов), Sim/UI, SimCallbacks/UserSync, LazyVars |
| `Development/Modding/LUADOC.md` | /Development/Modding/LUADOC | LUADOC 1.5.3599 (та же таблица, что на supcom.fandom.com/wiki/LUADOC_1.5.3599) |
| `Development/Modding/LUAGLOBALS.md` | /Development/Modding/LUAGLOBALS | FA.LUA.GLOBALS — все глобальные/классовые функции движка с описаниями |
| `Development/Modding/Blueprints.md` | /Development/Modding/Blueprints | формат unit-blueprint (порт fandom «Blueprint») |
| `Development/Modding/Weapon.md` | /Development/Modding/Weapon | оружие в blueprint (порт fandom «Blueprint/Weapon») |
| `Development/Modding/Creating-UI-Mods.md` | /Development/Modding/Creating-UI-Mods | что хукать в UI (`CreateUI`), Sync-таблица, hotkeys, selection |
| `Development/Modding/Mod-test-loop.md`, `ModBootstrap-mod.md` | … | цикл тестирования с `/EnableDiskWatch` |
| `Development/Modding/Tips-for-Modding-Efficiently.md` | … | `/EnableDiskWatch`, логи, советы |
| `Development/Modding/Creating-models.md`, `Modding_Emitters.md`, `Shaders.md` | … | модели, эмиттеры, шейдеры |
| `Development/Vault.md`, `Development/Vault/Rules.md`, `Development/Vault/Guidelines.md` | /Development/Vault/* | правила и рекомендации vault |
| `Development/AI/AI-Modding.md`, `Development/AI/Custom-AIs.md` | /Development/AI/* | архитектура AI (builders, platoons), установка кастомных AI |
| `Development/Console_Commands.md` | /Development/Console_Commands | консольные команды |
| `Development/Game-Development/Command-Line-Switches.md` | … | ключи запуска (`/EnableDiskWatch`, `/log`, `/showlog`, `/map`, …) |
| `Development/Game-Development/FAF-Development.md`, `Bug-Reporting-and-Testing.md` | … | как устроена разработка FAF, как репортить |
| `Development/Introduction-to-development.md`, `Contributing-To-FAF.md`, `Running-the-game-multiple-times.md` | … | общие страницы раздела |
| `Development/Shaders/overview.md`, `terrain-shaders.md` | … | шейдеры (с тегом modding) |
| `Development/Missions/Mission-Scripting.md` | /Development/Missions/Mission-Scripting | скриптинг миссий (ссылка «Creating Audio/Video» со страницы Modding) |
| `images/modding/sim-ui.png` | — | схема Sim/UI из страницы Modding |
