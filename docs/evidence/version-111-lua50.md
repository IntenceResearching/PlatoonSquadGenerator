# v111 — разбор `game_28292730.log` (v110) и исправление

Источник: `game_28292730.log` (прислан пользователем, 453 789 байт), игра на
`platoon_squad_generator_110` (`ModsManager selected … (v110.0)`, лог 1763), 962 строки `PSG_`.

## Что v110 подтвердила

| ожидание v110 | строка в логе | вывод |
| --- | --- | --- |
| версия установлена | `2480 [PSG_PLAYTEST_UI] ready version=110` | ✓ |
| `cfunction`-фикс | `2481 api types LOG=cfunction,WARN=cfunction,clock=nil,available=false` | ✓ API найдены |
| order-hint ставится | `2479 order_hint_install status=installed` | закрывает O-1-подобный пробел v109 |
| hint доходит до сима | `2806 order_hint_submit status=attempt ids=1` → `2811 request action=order_hint army=1` | ✓ |
| `[PSG_PERF]` живёт | `2829 ui_frame frames=900 fps=53.5 avg_ms=18.70 … tick=-1 session=16.8` | закрывает O-4 |
| сохранение состава | `3864 send action=plans_save` → `3867 response=plans_saved` | ✓ |
| маршрут принят | `3870 group=1 event=native_route_accepted status=ok commands=10 route=9` | ✓ |

## Что было сломано (единственный блокер производства)

```
3873 warning: [PSG_PLAYTEST] group=1 fault=action_failed: [PSG_CHAIN] errorId=PSG-000001
   path=hook.SquadAssemblyPlaytest>service.Request>runtime.Methods.Action
        >runtime.Methods.StartProduction>runtime.Methods.InfluenceQueueSnapshot
   cause=…runtime.lua(341): attempt to perform arithmetic on field `huge' (a nil value)
3941 [PSG_PLAYTEST] group=1 count=0/25 ready=0 tracked=0 reason=fault
3942 [PSG_PLAYTEST] group=1 production status=off
3978 (то же для group=2, errorId=PSG-000002)
```

`math.huge` — поле **Lua 5.1**; игра запускает **Lua 5.0**, где его нет. Проверка
`commandType==math.huge` стояла в цикле по очереди фабрики, поэтому падала на **любой**
непустой очереди: `StartProduction` не доходил до выдачи приказов, обе группы оставались
`reason=fault`, `production status=off`, ни один юнит не был построен.

Почему это не поймали тесты: `lupa.lua51` — это Lua **5.1**, где `math.huge` есть.
1270+ зелёных тестов v107–v110 проверяли код в более новом рантайме, чем игра (M-6).

## Что изменено в v111

1. `runtime.lua`: вместо `commandType==math.huge` — числовая граница `commandType>4096`;
   NaN отсекается прежней проверкой `commandType~=commandType`, `±inf` не проходят границу.
2. `runtime.lua`: `catalogue_units=N` печатает и список юнитов (`catalogue=uel0101,…`, до 24).
3. `runtime.lua`: строка дефицита теперь `missing_blueprint=<bp> count=N meaning=deficit_vs_arrived canBuild=<true|false>`
   — в v110 `missing_blueprint=uel0201 count=15` читалось как «фабрика не умеет строить».
4. `ui.lua`: диагностика order-hint схлопывается по тексту, не чаще раза в 30 с, с
   `repeated=N`. В v110 это 740 строк из 962 — три записи в лог на каждый выданный приказ.
   Без читаемых часов (`GetGameTime`) троттлинг неактивен, предупреждения не глушатся.

## Как проверено

- `tests/test_v111_lua50.py` (10 тестов): `math.huge=nil` перед прогоном — пустая очередь,
  очередь с приказом, `production_enable` на непустой очереди, отказ для `1e30` и `0/0`;
  троттлинг (схлопывание, `repeated=`, инертность без часов, неглушение WARN);
  статический запрет `math.huge` в коде и наличие границы `commandType>4096`.
- Полный прогон: **1315 тестов OK** (66 s), включая `test_lua_engine_limits` на новом архиве
  (максимум upvalue — 30 из 32).
- Архив: `releases/PlatoonSquadGenerator-111.zip`, 153 349 байт, 23 файла,
  SHA-256 `fad73e7f21bad97a666015e1d228a89d41b42a6b1583c8b3c88fdcad7edaaee6`.

## Что осталось непроверенным

Native-прогон v111 (нужен следующий лог): `production status=active`, `blueprint=… missing=0`,
отсутствие `fault=`, и сколько строк `PSG_` теперь на сессию (ожидание: в разы меньше).
