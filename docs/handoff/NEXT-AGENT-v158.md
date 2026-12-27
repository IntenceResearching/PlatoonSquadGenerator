# Контекст для следующего агента: v158

**В игре не запускалось.** v158 — это v157 плюс одна правка файла: `%` → `math.mod`
в `ui.lua`, потому что движок на Lua 5.0 и `%` там не разбирается. С v143 по v157
панель мода в игре не поднималась вовсе.

## Что читать

| Что | Где |
| --- | --- |
| Почему и как нашли | `docs/evidence/version-158-lua50-modulo.md` |
| Разбор релиза | `experiments/rally-158/NOTES.md` |
| Задачи | `TODO.md`, разделы «v158» и «2026-12-27 — проверки» |
| Правила движка | `docs/ENGINE-RULES.md`, `AGENTS.md` §3–§4 |
| Скорость проверок | `docs/evidence/tests-runtime-2026-12-27.md` |

## Грабли, на которые уже наступили

- **Локальный зелёный прогон ничего не говорит про движок.** Наборы Lua 5.0
  выполняются только с `LUA50`. `run_checks.py` теперь об этом печатает
  предупреждение, но правду говорит только прогон с бинарником:
  `LUA50=/tmp/lua50/lua python tools/run_checks.py full --jobs 2`.
- Собрать Lua 5.0 из исходников (как это делает CI):
  `curl -fsSL https://codeload.github.com/lua/lua/tar.gz/762c7370… | tar xz` и
  `make lua`.
- Статический страж `tests/test_lua50_compatibility.py` теперь сканирует
  новейший `experiments/rally-NNN`; если добавляете новый оверлей, он проверит и
  его — не отключайте это.
- `full` больше не запускает исторические перегоны `test_v<NNN>_regression`
  (это уровень `audit`). Перед коммитом достаточно
  `python tools/run_checks.py full --jobs 4`.
- Упаковщик архива работает в режиме `'x'`: перед сборкой `rm -f releases/…-158.zip`,
  после любой правки оверлея архив надо пересобрать (`verify()` побайтовый).

## Что дальше по плану

1. Скан эксперименталов по области (§11.3 `docs/design/TRAJECTORY.md`).
2. Фаза 3 траектории: маршрут сквада по точкам, `Precise`/`Alternate`,
   «Соединение».
3. Решения владельца: `HEAVY_OVERRIDE`, смешанный сквад, одна ПВО на группу или
   на каждого экспериментала.

## Как гонять

```sh
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install lupa
PYTHONPATH=tests /tmp/venv/bin/python -m unittest tests.test_v158_lua50 \
    tests.test_v158_package tests.test_v158_regression
LUA50=/tmp/lua50/lua python tools/run_checks.py full --jobs 4
```
