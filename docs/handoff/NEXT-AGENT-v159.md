# Контекст для следующего агента: v159

**В игре не запускалось.** v158 вернул сборку в Lua 5.0 (убрал `%`), v159 убрал
последние два вызова 5.1, которые проходят разбор и падают только на вызове:
`string.match` → `string.find`, `math.fmod` → `math.mod`.

## Что читать

| Что | Где |
| --- | --- |
| Аудит всего архива | `docs/evidence/version-159-lua50-api.md` |
| Разбор релиза | `experiments/rally-159/NOTES.md` |
| Задачи | `TODO.md`, разделы v158, v159 и «2026-12-27 — проверки» |
| Правила движка | `docs/ENGINE-RULES.md`, `AGENTS.md` §3–§4 |

## Что не забыть

- **Страж читает архив, а не папки.** `tests/test_lua50_compatibility.py`
  разбирает 23 файла из `releases/PlatoonSquadGenerator-<newest>.zip`, проверяет
  список запрещённых вызовов 5.1 и сверяет **каждую** пару
  «библиотека.функция» с настоящим Lua 5.0. Без `LUA50` работают только
  статические половины — раннер об этом печатает предупреждение.
- Lua 5.0 не имеет: `string.match`, `string.gmatch`, `table.unpack/pack/maxn`,
  `math.fmod`, `math.huge`, `rawlen`, `utf8`, `select`, `module`, `load`,
  операторов `%`, `#`, `goto`, `//`, `~`, `<<`, `>>`. Замены: `string.find` с
  захватами, `math.mod`, `unpack`, `table.getn`, арифметика вместо остатка.
- Собрать Lua 5.0 для проверок:
  `curl -fsSL https://codeload.github.com/lua/lua/tar.gz/762c7370… | tar xz`,
  затем `make lua`; прогон: `LUA50=/tmp/lua50/lua python tools/run_checks.py full --jobs 4`.
- `full` не запускает исторические перегоны (это `audit`); упаковщик работает в
  режиме `'x'` — перед пересборкой `rm -f releases/…-159.zip`.

## Что дальше по плану

1. Скан эксперименталов по области (§11.3 `docs/design/TRAJECTORY.md`).
2. Фаза 3 траектории: маршрут сквада по точкам, `Precise`/`Alternate`,
   «Соединение».
3. Решения владельца: `HEAVY_OVERRIDE`, смешанный сквад, одна ПВО на группу или
   на каждого экспериментала.

## Как гонять

```sh
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install lupa
PYTHONPATH=tests /tmp/venv/bin/python -m unittest tests.test_v159_lua50_api \
    tests.test_v159_package tests.test_v159_regression
LUA50=/tmp/lua50/lua python tools/run_checks.py full --jobs 4
```
