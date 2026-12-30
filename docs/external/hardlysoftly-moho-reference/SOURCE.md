# Источник: gist HardlySoftly — moho_reference.json

- <https://gist.github.com/HardlySoftly/fc4945cf6fb99e1f8f0e1b8fbb023971> — «A parsed and formatted
  version of the moho reference data you can dump out to console from a mod (Supreme Commander Forged
  Alliance)». Автор HardlySoftly, обновлено 2021-04-25. Raw-ревизия:
  `https://gist.githubusercontent.com/HardlySoftly/fc4945cf6fb99e1f8f0e1b8fbb023971/raw/de22708613402453c1ac09e0c49c7b9b926dd543/moho_reference.json`
- Снято 2026-12-30 через GitHub API (содержимое gist), байт в байт (142 388 байт). Лицензия не указана.
- Формат: JSON `{ "<namespace>": { "<функция>": "INFO: сигнатура/описание" } }` — 72 пространства
  (`Sim.<global>`, `Sim.Unit`, `Sim.CPlatoon`, `Sim.CAiBrain`, `User.<global>`, `Core.<global>` …),
  1745 функций. Это те же данные, что в LUADOC/LUAGLOBALS, но машинно-читаемые: удобно для проверки
  «существует ли функция X в движке» (см. `tools/` и `docs/ENGINE-RULES.md`).
