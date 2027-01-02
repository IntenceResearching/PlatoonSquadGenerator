# Патчи DESYNC-FIX для соседних репозиториев — архив, не транспорт

Серии коммитов (`git format-patch`) с работой агента в репозиториях, куда у него нет
прав записи. Лежат здесь как **документация того, что и как было изменено** (полный
дифф каждой зоны, сообщения коммитов, тесты), чтобы по ним читать и сверять, — **не
для `git am`**:

| репозиторий | база серии | состояние | что делать с серией |
| --- | --- | --- | --- |
| `Campaign-AI-Overhaul` (CAO, v50) | `7fc82f4` | работа уже целиком в `main` CAO по ветке | ничего: повторное применение задублирует коммиты или упадёт на конфликтах |
| `Supreme-Commander-Domain` (SCD, v66) | `331070e` | `main` SCD ушёл вперёд (v67–v73) | не применять поверх v66 — это потеряет содержимое v67–v73; зоны переносятся на актуальное дерево вручную, по `REPORT.md` (файл:строки, «почему», тест) |

Порядок внутри серии — по номеру файла (это порядок зон из `PROMPT-CODE-CHANGES.md` §7:
Z0 → Z12 → Z1/Z2 → Z4 → Z3 → Z11 для SCD; Z0 → Z12 → Z5 → Z6 для CAO).

Как серии проверялись на своих базах (для воспроизведения результата из `REPORT.md`,
а не как шаг внедрения):

* SCD: `python3 -m unittest discover -s tests` и
  `python3 tools/nondet_scan.py lua/sim hook/lua/SimCallbacks.lua desync-probe/lua/sim desync-probe/hook/lua/SimCallbacks.lua --allowlist tools/nondet_allowlist.txt --fail-on=all --strict-allowlist`;
* CAO: `python3 -m unittest discover -s coop-ai-audit/tests -t coop-ai-audit/tests`
  (тесты CAO читают мод по пути `Coop_AI_Mod/` — нужен симлинк `Coop_AI_Mod -> Campaign_AI_Overhaul`)
  и шаг из `.github/workflows/nondet-gate.yml`.

Тесты используют `lupa` (`pip install lupa==2.8`).

## Часть PSG — не патч, а сама ветка

Зоны PSG (Z0, Z8, Z9, Z12) лежат в этом репозитории: оверлей
`experiments/rally-189/PlatoonSquadGenerator/` (v189), сканер `tools/nondet_scan.py` с
`tools/nondet_allowlist.txt`, шаг `Desync pattern gate` в `.github/workflows/checks.yml`,
тесты `tests/test_v189_*.py` и `tests/test_nondet_scan.py`. Отчёт о выполнении по всем
трём репозиториям (формат §8 ТЗ) — [REPORT.md](REPORT.md).
