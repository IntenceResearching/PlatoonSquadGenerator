# v138: переключатель «Контроль»

`PlatoonSquadGenerator/` в этой папке — оверлей v138. Он собран **из v136**
(`cp -r experiments/rally-136 experiments/rally-138`) и затем изменён: правки
только в `mod_info.lua`, `runtime.lua`, `service.lua`, `ui.lua`,
`localization.lua` и `README.md`.

## Почему из v136, а не из v137

Владелец поставил условие 2026-12-26: «Версию строить из v136 и только.» В v137
есть изменения автоатаки (`AutoAttackCandidate`, `RememberOrderHint`,
`engine_auto_attack_kept`), которые не проходили игровую проверку и в этот
эксперимент не входят. `tests/test_v138_package.py` следит за этим: маркеров
v137 в архиве быть не должно.

## Что изменено

- `runtime.lua`: `ControlEnabled` / `SetControl`, ревизия режима, действия
  `control_toggle` и `control_set`, поля `controlOn` / `controlRevision` во всех
  снапшотах строк групп, `ControlTakeover`, `RememberReleased`, `ReadoptReleased`
  и ветвление трёх прежних точек release по режиму.
- `service.lua`: `control_toggle` / `control_set` — глобальные действия армии,
  как `influence_cycle` / `influence_set`; адрес группы сохраняется для ответа.
- `ui.lua`: пятый переключатель «Контроль» на странице групп. Четыре прежних
  сжаты с 80 до 68 px (`x` = 4/72/140/208/276), новый — 276. Нажатие уходит с
  `expectedControlRevision` и `value`, привязывается к `requestId`, повторное
  нажатие до ответа игнорируется, ожидание истекает через 5 с. Цвет: зелёный
  ВКЛ, красный ВЫКЛ, серый — значение неизвестно.
- `localization.lua`: ключи `control_toggle`, `control_short`, `control_on`,
  `control_off`, `control_starting`, `control_stopping`,
  `control_revision_conflict`, `invalid_control`, `tip_control_toggle` (ru + en).

## Что считается «стандартом старта формации»

Захват не изобретает новую команду: он очищает очередь юнита, оставляет его в
отряде и возвращает на своё место, после чего отряд идёт обычным путём —
`staged` → полный состав → штатная патрульная/мув-команда. Именно это и
проверяет `test_the_squad_receives_the_standard_patrol_after_a_takeover`.

## Чем проверено

- `tests/test_v138_control.py` (22 теста): модельные решения runtime и панель на
  mock Maui.
- `tests/test_v138_regression.py`: все прежние наборы v127…v137 на коде v138.
- `tests/test_v138_package.py`: состав ZIP, карточка мода, отсутствие кода v137,
  запрет перезаписи архива.
- `tools/package_rally138_experiment.py` — упаковщик и `verify`.

## Чего здесь нет

- Игровой проверки нет: «забрать из любой ситуации» опирается на
  `IssueClearCommands` и на то, как native-очередь юнита в бою реагирует на
  очистку. Это проверяется только в игре.
- `mods/current` не тронут: он остаётся на v82, как и после прошлых версий.
