# Контекст для следующего агента: после v157

v157 закрыла §10 (одинокий САКУ вливается в ближайший отряд) и микро-правило
«экспериментал ждёт тир повыше в пределах двух отрядов». Ничего из v139…v157 в
игре не запускалось.

## Где что

| Что | Где |
| --- | --- |
| Архив | `releases/PlatoonSquadGenerator-157.zip` |
| Упаковщик | `tools/package_rally157_experiment.py` (**девять** аддитивных модулей: добавился `lua/sacu.lua`) |
| Дерево | `experiments/rally-157/PlatoonSquadGenerator` |
| Разбор | `experiments/rally-157/NOTES.md` |
| Отчёт | `docs/evidence/version-157-sacu.md` |
| Задачи | `TODO.md`, раздел «v157» |

## Подводные камни

- Новый модуль — это **три** правки в упаковщике (`ADDITIVE`, `OVERLAY_FILES`) и
  загрузка в `runtime.lua` с заглушкой для harness.
- `Choose`/`Alone`/`NoTarget` возвращают **два** значения: в Python берите `[0]`
  или распаковывайте.
- Перенос юнита в чужой отряд обязан добавить его блюпринт в `target.required`,
  иначе `Wanted`/`Advance` снимет его как лишнего.
- Версия — `PSG<Module>157` в `runtime.lua` и цепочка алиасов в регрессиях.
- Упаковщик `mode 'x'`: `rm -f` перед сборкой, пересборка после правки overlay.

## Открыто

- `HEAVY_OVERRIDE` — 3–5 блюпринтов от владельца (список пуст).
- «х2» амфибий буквально, `Radius=0` в `Select`, `GetListOfUnits`, `RULEUMT_*`,
  `IsIdleState`, габарит экспериментала в `AttackFormation`, вода и мосты для
  слитого фронта, сохранение/загрузка, мультиплеер.
- Проверить в игре: САКУ всех рас, перенос юнита между отрядами, тир вживую.

## Как гонять

```sh
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install lupa
PYTHONPATH=tests /tmp/venv/bin/python -m unittest tests.test_v157_sacu \
    tests.test_v157_package tests.test_v157_regression
/tmp/venv/bin/python tools/run_checks.py full
```
