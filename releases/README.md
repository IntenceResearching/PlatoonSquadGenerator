# Сборки мода

Здесь лежат ZIP-сборки Platoon Squad Generator. **Скачивать нужно последнюю по номеру**, а
не по дате файла: имя нумерованного релиза всегда `PlatoonSquadGenerator-<номер>.zip`, внутри
постоянная папка `PlatoonSquadGenerator/`. Playtest-кандидаты с суффиксом `-candidate.zip`
не являются релизами и не участвуют в нумерованной retention-проверке.

**Сейчас последняя по номеру: [версия 175](PlatoonSquadGenerator-175.zip).**
Ответ на лог партии 28338422 (v174): иконки Move/Attack/Patrol и выбор строки
траектории (E-43), выбор новой траектории после «Создать», отказ включения без
траекторий, волна «Ударного отряда» только с полными отрядами и лидером, здания с
категорией EXPERIMENTAL не считаются лидерами, эксперименталы ищутся строго в
нарисованной зоне (вне её — не регистрируются, без зоны — не ищутся),
`GetUnitsInRect` → `nil` читается как «никого» (E-44). Архив содержит 30 файлов, отличается от v174 семью
(`README.md`, `experimental/localization/runtime/trajectory/ui.lua`, `mod_info.lua`);
SHA-256: `af7be2e38e079bab1badee5346c6668c5906bfe15b0c89e03b44478f0d15adfd`.
Нативный FAF playtest не выполнен — что проверять, перечислено в `TODO.md`
(раздел v175). Mock/Lupa и stock Lua 5.0 не заменяют проверку в игре.

Предыдущая numbered версия: [174](PlatoonSquadGenerator-174.zip) — тот же payload,
что `173-candidate`, отличие только `mod_info.lua`; разобрана по логу 28338422
(`docs/evidence/version-174-owner-ui-feedback.md`).

Playtest-кандидат: [v173 candidate](PlatoonSquadGenerator-173-candidate.zip).
Он пересобран в коммите `4ff53e1` и совпадает с текущим составленным payload v173;
SHA-256: `5311ba76f645e8fcd8565d09cc5b5a738c2b82d4c26e57b3b926d9c1c142f6c8`.
Это отдельный незавершённый ZIP, не нативно проверенный релиз. Архив v174 имеет тот
же 30-файловый payload, и отличается от candidate только UID/номером в `mod_info.lua`;
его SHA-256: `b0a6cc3b88c9452648be860befc6ad2fb21c2d6e2cfa9470d1d08fbfde140169`.

Предыдущая numbered версия: [172](PlatoonSquadGenerator-172.zip) — исправлены
проекция курсора и обработка событий, проверки ввода и runtime-состояния, а также
сканирование, очередь и слияние отрядов; небезопасные состояния отклоняются.
Опубликованные архивы предыдущих версий не изменялись. В игре версия 172 не проверялась:
mock/Lupa и stock Lua 5.0 это не заменяют.

Предыдущая: [171](PlatoonSquadGenerator-171.zip) — исправлены три вызова nil-global
из-за forward reference (`quarantineDepartures`, `Distance`, `livePinUnit`).

Предыдущая: [170](PlatoonSquadGenerator-170.zip) — ячейки «Выбора» скрываются
вместе со своей под-вкладкой.

Предыдущие рядом, если нужна конкретная:

- [169](PlatoonSquadGenerator-169.zip) — панель снова собирается после исправления подписи ячейки;
- [168](PlatoonSquadGenerator-168.zip) — карточка мода и README для игрока (панель в ней ломается так же, как в 167);
- [167](PlatoonSquadGenerator-167.zip) — «Выбор» по эскизу владельца (не берите: «Траектория» падает);
- [166](PlatoonSquadGenerator-166.zip) — раскладка панели без наложений;
- [165](PlatoonSquadGenerator-165.zip) — закрепление точки за юнитом (в этой версии
  строки «Траектории» ещё наезжают друг на друга);
- [164](PlatoonSquadGenerator-164.zip) — тэги, честные пропуски, бюджет прохода.

Установка: распаковать так, чтобы получилась папка `mods/PlatoonSquadGenerator/` в
`Documents/My Games/Supreme Commander Forged Alliance/mods/`. Это сим-мод — нужен у всех
игроков партии. Одной включённой версии достаточно: старые копии лучше выключить или
убрать, иначе две версии пишут в лог одновременно.

## Сколько здесь файлов

`python tools/check_repository_layout.py` сообщает: **12 исторических** (версии до 83
включительно — они хранятся всегда) и **86 новых** (начиная с 84). По правилу
[`docs/development/REPOSITORY.md`](../docs/development/REPOSITORY.md) новых должно быть не
больше 10; автоматической очистки нет, удаление опубликованной сборки — отдельный
проверенный шаг, поэтому здесь лежит больше. Это решение владельца, а не ошибка упаковщика.

GitHub Releases и тегов в репозитории нет: «релиз» здесь — это файл в этой папке в ветке
`main`. Прямая ссылка на последнюю сборку:

```
https://github.com/IntenceResearching/PlatoonSquadGenerator/raw/main/releases/PlatoonSquadGenerator-175.zip
```

[Правило хранения и сборки](../docs/development/REPOSITORY.md).
