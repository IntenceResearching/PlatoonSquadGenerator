# Источник: GitLab «Supreme Commander Content / Other / Audio»

- <https://gitlab.com/supreme-commander-forged-alliance/other/audio> (ветка `master`). Из песочницы
  GitLab недоступен — транскрибирован только `README.md` (`README.upstream.md`, 2026-12-30, через
  текстовый рендер страницы). Папки репозитория `tool/` (XACT из DirectX SDK Aug 2007), `vanilla/`
  (wavebank-информация оригинала без звуков), `template/`, `example/` (King of the Hill: `.xap`,
  `.xwb`, `.xsb`, `wav/`) и `images/` не копировались.
- Ключевое для мода: звуки лежат в `<mod>/sounds/` (регистр важен), играются на UI-стороне через
  `PlaySound(Sound{Bank=..., Cue=...})`; из Sim — через `Sync.Sounds` (см. `lua/UserSync.lua` в
  `../faforever-fa/lua/UserSync.lua`).
