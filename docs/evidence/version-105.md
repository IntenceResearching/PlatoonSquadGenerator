# v105: глобальный режим влияния — mock- и package-евidence

## Статус и граница доказательств

v105 — экспериментальная кодовая/mock-итерация, **не release candidate**.
Native FAF в этом окружении не запускался. Пользовательский лог `game_28286243`
разобран отдельно ниже: он подтверждает один UI-дефект и отказ red-preflight,
но не доказывает ownership команд, save/load или синхронизацию клиентов.
Остальные результаты получены Lupa-моками и инспекцией ZIP.

Архив: `releases/PlatoonSquadGenerator-105.zip`.
Overlay: `experiments/rally-105/PlatoonSquadGenerator/`.
Baseline v82, v104 и `mods/current/` не перезаписывались.

## Реализованное поведение

- Один authoritative mode на runtime/human-army: green → yellow → red → green.
  Revision публикуется и в обычном snapshot, и в root-lost tombstone/Groups.
- Green сохраняет v104: nonempty manual queue даёт `production_queue_busy` при
  enrolment и `waiting_queue` без append при совпадающих manual build orders.
- Yellow/red резервируют всех собственных оставшихся после dispatch юнитов на
  следующий сквад, включая blueprint вне следующего шаблона. Такой не совпадающий
  резерв не участвует в dispatch и не закрывает дефицит другого blueprint.
- Совпадающий резерв учитывается в existing composition и вычитается из дефицита.
  Безопасные кандидаты идут к rally обычным bounded formation/ring staging, а не
  общей командой в одну координату.
- `queue_busy`, `ambiguous_stop`, `queue_unknown` и `idle_unknown` являются hard
  movement gate: `StageFactoryExit` не может обойти их обычным отбором batch.
  Пустой queue сам по себе не считается доказательством отсутствия ручного Stop.
- Explicit reserve waits перепроверяются round-robin не чаще раза в 30 тиков,
  максимум 16 native-проверок за проход. Естественно drained queue может снять
  wait; safe/staged записи не перезаписываются, generation/log меняются только
  при реальном снятии wait. Ambiguous Stop остаётся блокировкой.
- Перед возобновлением производства reserve recheck сбрасывает scan к базовому
  radius 5 и вызывает тот же `UpdateRallyScan`; рост остаётся штатным — до 1 за
  10 тиков, hard cap 60 (и дополнительно ограничен картой).
- Red append сохраняет native queue и ручные записи. Видимые build orders и
  собственные issued/active reservations учитываются отдельно, чтобы не считать
  один заказ дважды. Started orders проверены через start/built callbacks: после
  переноса reservation из `issued` в `active` повторный append не возникает.
- Red не вызывает `SetPaused` и `SetRepeatQueue`, не очищает queue и не сбрасывает
  unknown native result. Pause/repeat latch очищается только после fresh sim read
  уже внешне resolved state. Queue recovery требует `InfluenceLedgerQuiet` и два
  readable snapshot с интервалом не менее 10 тиков. Protective rally/plan/guard
  latch не имеют timer-based auto-clear. Unknown result не снимается в red даже
  когда issued/active формально drained, а другие юниты учтены; green сохраняет
  отдельный v104-путь. Замена такого ledger требует явного user resolution.

## UI и service

- На странице «Группы» четыре switch по 80 px помещены в page height 350, row
  y=320. Проверены правый/нижний края в обычном и narrow mock layout.
- На широкой странице редактора сохранены три прежних switch; v105 не добавляет
  туда duplicate Influence и не меняет их ряд.
- Influence request имеет requestId. После 5-секундного timeout поздний reply
  старого id не заменяет snapshot и не снимает pending более нового нажатия.
  Общий с plans_save счётчик id проверен отдельно: durable save-reply по-прежнему
  снимает pendingSave и разрешает следующее сохранение без duplicate apply.
- Order-hint marker читается/записывается через `rawget`/`rawset`: strict module
  globals не превращают проверку отсутствующего `psgOrderHint` в ошибку Create.
- При отказе red queue snapshot sim пишет throttled `influence_queue_rejected`
  с factory, точным `reason` и ограниченным `detail` (не чаще раза в 100 тиков
  на группу). Это диагностика следующего native-лога, не разрешение очереди.
- Overlay `lua/service.lua` сохраняет `groupId` для influence reply, поэтому
  root-lost tombstone не подменяется текущей группой. Source army авторизуется
  сервисом; spoofed `data.army` не выбирает другой runtime.
- Два human-army mock runtime переключаются независимо. Это не мультиплеерный тест.

## Выполненные проверки

1. `.venv/bin/python -m unittest discover -s tests -v`  
   **1165 tests, OK, 65.725 s**, exit 0. Печатные diagnostic-сообщения compare
   archives и `Repository layout OK` не были failing output.
2. Focused v105-набор входит в этот прогон: 21 influence/reserve/recovery тест,
   7 UI тестов, 3 service теста и 2 package теста (**33 итого**, отдельно OK в
   1.006 s). Новые тесты покрывают strict-globals order hook, точную причину
   queue rejection, отсутствие IssueBuildFactory при ошибке и log rate limit.
3. Отдельная overlay-выборка всех тестов из `test_playtest_runtime.py` и
   `test_manager_production.py`: **61 run, 59 OK, 2 ERROR**. Ошибки:
   - `test_existing_rally_relocation_preserves_old_unit_orders`;
   - `test_ambiguous_two_remaining_builds_are_not_automatically_reordered`.

   Те же два assertion-error воспроизведены в контрольном прогоне v104.
   Следовательно, они не введены v105, но здесь не исправлены и не объявляются
   passing. Две прежние ошибки
   `FileNotFoundError` для overlay `service.lua` после добавления файла исчезли;
   их поведение дополнительно покрыто тремя новыми service-тестами.
4. Packager создал ZIP в mode `x`; тест сверяет каждый файл с baseline+overlay,
   CRC через `ZipFile.testzip()`, UID 105 и отказ перезаписать существующий архив.

## Пользовательский native-лог game_28286243

- Клиент `2026.11.2`, game version `66`, **game type `coop`**; в партии загружено много
  сторонних gameplay/UI-модов. Это вне заявленной compatibility "one-human
  single-player skirmish", поэтому лог не позволяет изолировать модовый конфликт.
- Переключения yellow/red получили правильные reply (`influence_yellow`,
  `influence_red`). Четыре включения production завершились
  `production_queue_unknown` (строки лога 5573, 5641, 6489, 6516). Во всём логе
  нет `production_request` или `production_result`: новый заказ не выдавался.
- Рядом с отказами auto-scan видит пустую queue root и по одной Guard-записи у
  помощников. Старый формат лога не различает numeric `15` и string `"15"`,
  поэтому гипотеза о `command_type` **не доказана**. Неизвестно также, какой из
  root/helper snapshot отклонён и на каком именно check.
- Подтверждён отдельный дефект: `order_hint_install_failed` в `ui.lua:372`,
  `access to nonexistent global variable "psgOrderHint"`. Plain read Marker в
  strict module environment исправлен на `rawget`/`rawset` и покрыт mock-тестом.
- Обновлённый архив пишет `event=influence_queue_rejected reason=... detail=...`
  при отказе. Нужен один повторный red `production_enable` и новый полный лог;
  до появления reason причина queue-отказа не считается исправленной. Для чистой
  compatibility-проверки нужна отдельная one-human skirmish без других модов.

## Что обязательно проверить в игре

- Реальное соответствие `GetNumBuildOrders` и `GetCommandQueue`, особенно во время
  started build и propagation lag. Snapshot не доказывает provenance команды.
- Ручной Stop с пустой очередью, чужой nonempty queue, manual pause/repeat и
  explicit unlock. Автоматическое восстановление unknown history запрещено.
- Formation Move всех безопасных резервов, отсутствие Move для wait-состояний,
  повторный rally scan и отсутствие duplicate production.
- Кнопка, перенос/масштабирование UI, requestId при реальной задержке Sync,
  root-lost reply и `order_hint` через native hook.
- Save/load, несколько настоящих игроков и детерминизм. Двухармийный Lupa-мок
  этих свойств не доказывает.
