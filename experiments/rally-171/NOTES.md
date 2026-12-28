# v171 — заметки сборки

Исправление трёх дефектов области видимости Lua, найденных при аудите предыдущих
версий newest → oldest. Опубликованные архивы v153…v170 не изменялись.

* `lua/runtime.lua`: `quarantineDepartures` и `livePinUnit` объявлены локальными
  до более ранних вызовов (`ExperimentalWaveTick` и отправка закреплённого шага
  в `TickGroup`); их определения теперь присваивают эти локальные переменные.
* `lua/experimental.lua`: `Distance` объявлен до `Module.Order`, поэтому tie-break
  по расстоянию не читает nil-global.

По версиям дефекты появились так: `quarantineDepartures` — v153,
`Distance` — v156, `livePinUnit` — v165. В v170 присутствуют все три.

Проверки: `tests/test_v171_forward_references.py` (8 OK, включая дискриминацию
на v170), `tests/test_v171_regression.py` (527 OK), полный прогон с настоящим
Lua 5.0 после сборки архива — 3894 OK, 4 ожидаемых падения, 0 broken.
Архив: `releases/PlatoonSquadGenerator-171.zip`.

Это mock/Lupa и stock Lua 5.0 проверки, а не доказательство native FAF-поведения.
В игре версия не запускалась.
