# Сборки мода

Здесь лежат ZIP-сборки Platoon Squad Generator. **Скачивать нужно последнюю по номеру**, а
не по дате файла: имя всегда `PlatoonSquadGenerator-<номер>.zip`, внутри постоянная папка
`PlatoonSquadGenerator/`.

**Сейчас последняя: [версия 167](PlatoonSquadGenerator-167.zip)** — 306 875 Б, UID
`platoon_squad_generator_167`. В ней: раскладка панели без наложений (v166) и «Выбор» по
эскизу владельца (v167).

Предыдущие рядом, если нужна конкретная:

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
включительно — они хранятся всегда) и **80 новых** (начиная с 84). По правилу
[`docs/development/REPOSITORY.md`](../docs/development/REPOSITORY.md) новых должно быть не
больше 10; автоматической очистки нет, удаление опубликованной сборки — отдельный
проверенный шаг, поэтому здесь лежит больше. Это решение владельца, а не ошибка упаковщика.

GitHub Releases и тегов в репозитории нет: «релиз» здесь — это файл в этой папке в ветке
`main`. Прямая ссылка на последнюю сборку:

```
https://github.com/IntenceResearching/PlatoonSquadGenerator/raw/main/releases/PlatoonSquadGenerator-167.zip
```

[Правило хранения и сборки](../docs/development/REPOSITORY.md).
