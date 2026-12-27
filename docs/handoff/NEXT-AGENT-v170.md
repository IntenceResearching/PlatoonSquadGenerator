# Контекст для следующего агента: v170

Дата: 2026-12-27. Ветка: `arena/6cc5d275-platoonsquadgenerator`, PR #92 слит в
`main` (`c9c62af`, v169); работа v170 — в PR #93. **Новых игровых партий не было:**
в игре не запускалось ничего из v139…v170.

## Что читать

| Что | Где |
| --- | --- |
| Задачи и игровые проверки | `TODO.md` (блоки v160…v170 сверху) |
| Разбор последних снимков владельца | `docs/evidence/version-169-panel-crash.md`, `docs/evidence/version-170-subtabs.md` |
| Самые снимки | `docs/evidence/owner-2026-12-27-trajectory-pile.png`, `docs/evidence/owner-2026-12-27-no-sim-answer.png` |
| Правила движка | `docs/ENGINE-RULES.md` |
| Правила работы в репозитории | `AGENTS.md` §3 (в т.ч. «правка UI проверяется запуском»), §4 (тексты), §5 (README мода) |
| Игровой чек-лист одной партии | `docs/playtests/CHECKLIST-v163.md` |

## Что сделано в этой сессии (v160 → v170)

| Версия | Что |
| --- | --- |
| v160 | Скан эксперименталов по области §11.3 |
| v161 | Фаза 3: маршрут сквада по точкам, `precise`/`alternate`, соединение |
| v162 | Поиск цели/поведение §11.5.2, §3.1, §12 |
| v163 | Сохранение/загрузка состояния, §8, §12 п.1; чек-лист `CHECKLIST-v163.md` |
| v164 | Тэги движка в отказе, `unit_skipped`, `groups_budget`, вода |
| v165 | Фаза 5: закрепление точки за юнитом, снятие при гибели |
| v166 | Раскладка панели: строки не накладываются, `S.trajectorySubControls` + `SubVisible`, `FitLabel` |
| v167 | Селектор «Выбор» по эскизу владельца, `check_ui_layout.py` читает пулы ячеек |
| v168 | Тексты: карточка `mod_info.lua` и README мода — только функционал |
| v169 | Панель снова собирается: `w` была глобальной nil, страница «Траектория» падала в `ui.Create` |
| v170 | Ячейки «Выбора» скрываются вместе со своей под-вкладкой |

## Два снимка владельца 2026-12-27

Оба лежат в `docs/evidence/` и оба уже отражены в `TODO.md` — не «открывать заново»,
а закрывать по плану ниже.

1. **`owner-2026-12-27-trajectory-pile.png`** (страница «Траектория», свалка,
   «Ошибка кнопки: Траектория»). Это **два** дефекта: (а) обрыв сборки страницы на
   `w` = nil (закрыт в v169), (б) шесть ячеек «Выбора» не были отданы под-вкладке и
   висели поверх «Точек» и «Зоны» (закрыт в v170). Пункты в `TODO.md`: v169 и v170,
   а исходный — v166 «Кнопки зоны и точки не скрывались по под-вкладкам никогда».
2. **`owner-2026-12-27-no-sim-answer.png`** (страница «Группы», список пуст,
   «Нет ответа игры за 5 секунд…»). Это **не** раскладка: пункт `TODO.md` v166
   `[нужен game_*.log]` — панель не получает ответов от сима. Пока нет лога партии,
   делать нечего: смотреть `[PSG_PLAYTEST] hook_initialization_failed`,
   `[PSG_PLAYTEST] request`/`request_failed`, наличие любых строк `[PSG`.

## Исправленные ошибочные данные (важно: я сам их и породил)

- `releases/README.md` после v168 числил 168 рабочей сборкой. **Неверно:** v167 и
  v168 падают на создании «Траектории» (`attempt to perform arithmetic on global 'w'`),
  игроку их брать нельзя. Исправлено в v169.
- Первый разбор снимка №1 («все страницы разом») объяснял свалку **только** обрывом
  `ui.Create`. Неполно: обрыв объясняет отсутствие `PagesVisible`, но после починки
  сборки ячейки «Выбора» продолжали лежать поверх других под-вкладок (снимок №2 —
  уже после v169). Исправлено в `TODO.md` (пункт «уточнение по снимку») и v170.
- `tools/check_ui_layout.py` на v167–v169 печатал `overlaps: 0`, и это вводило в
  заблуждение: чекер **статический**, он знает, что наборы под-вкладок
  взаимоисключающие, и не проверяет, что код реально скрывает чужой набор.
  Авторитет теперь — запуск панели (`tests/test_v170_render.py`).
- `docs/README.md` указывал на `NEXT-AGENT-v157.md` как актуальный контекст — теперь
  на этот файл.

## Что подтверждено запуском (не в игре)

- `tests/test_v169_render.py` (7): панель поднимается на заглушках Maui, все вкладки и
  под-вкладки открываются, пустой и заполненный снимок; v168 обязана не подняться.
- `tests/test_v170_render.py` (5): на всех вкладках и под-вкладках **видимые** контролы
  не пересекаются. На v169 тот же тест даёт 2 наложения на «Точках» и 17 на «Зоне».
- `LUA50=/tmp/lua50/lua python tools/run_checks.py full --jobs 2` — ворота.
- Архив `releases/PlatoonSquadGenerator-170.zip`, uid `platoon_squad_generator_170`,
  20 файлов, как в v164…v169.

## Что делать дальше (по порядку)

1. Игровая партия по `docs/playtests/CHECKLIST-v163.md` на v170: «Траектория» (`Точки`,
   `Группы`, `Зона`, `Выбор`), «Выбор» по эскизу, «Контроль», пять маркеров лога
   (`trajectory_route … mode=precise steps=4`, `experimental_aa rule=one_per_group`,
   `trajectory_pin_released … reason=dead`, `groups_budget …`, `unit_skipped reason=…`).
2. `game.log` этой партии — он же закроет вопрос по снимку №2 (сим не отвечает).
3. Вопросы владельцу, на которые нужен его ответ: слот в «Выборе» должен раскрывать
   список свободных экспериментов? «Контроль» включён по умолчанию? автоатака в
   публикуемой сборке? «кто мешает» убирать после проверки?
4. Нагрузка при нескольких игроках и нативные проверки v107…v170 — не сделаны.

## Как гонять

```sh
python3 -m venv /tmp/venv && /tmp/venv/bin/pip install lupa pillow
PYTHONPATH=tests /tmp/venv/bin/python -m unittest test_v170_render test_v170_layout \
    test_v170_package test_v170_regression
PYTHONPATH=tools /tmp/venv/bin/python tools/check_ui_layout.py \
    experiments/rally-170/PlatoonSquadGenerator/lua/ui.lua     # overlaps: 0
LUA50=/tmp/lua50/lua PYTHONPATH=tools /tmp/venv/bin/python tools/run_checks.py full --jobs 2
```

### Собрать Lua 5.0 (в песочнице нет готового)

`www.lua.org` недоступен, но есть зеркало на GitHub: тег `v5.0` в `lua/lua`. В нём
**нет** `Makefile` и `linit.c` — это заглушка с текстом «This module is now obsolete».
Поэтому:

```sh
curl -sL https://codeload.github.com/lua/lua/tar.gz/refs/tags/v5.0 | tar xz
cd lua-5.0
# переписать linit.c своей luaL_openlibs: base, table, io, string, math, debug, loadlib
gcc -O2 -w -o lua *.c -lm -ldl && mkdir -p /tmp/lua50 && cp lua /tmp/lua50/lua
/tmp/lua50/lua -v     # Lua 5.0  Copyright (C) 1994-2003 Tecgraf, PUC-Rio
```

### Ловушка песочницы: git может откатиться

Рабочая копия иногда восстанавливается на базовый коммит, а вся работа остаётся
**незакоммиченными файлами** (при этом `origin/main` содержит уже слитые версии).
Проверять `git log --oneline -3` и `git status`; выравнивать так:

```sh
git reset --mixed origin/main   # HEAD → main, файлы на месте
```

`git merge origin/main` в таком состоянии падает: `refusing to merge unrelated
histories`. `gh pr merge --delete-branch` переключает на `main` — после него
`git merge --ff-only origin/main` и `git push`.
