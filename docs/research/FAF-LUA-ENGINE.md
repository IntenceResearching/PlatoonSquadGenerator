# Движок игры: Lua 5.0 «FAF version» (LuaPlus 5.01) — что это значит для мода

**Статус: reference-source, не игровой замер.** Всё ниже — из исходников FAF и из
документации FAF, а не из лога. Игрового подтверждения у пунктов нет, кроме
отдельно отмеченных.

## Что за движок

- `FAForever/fa`, `docs/development-start-here/lua-syntax.md`: «In Supreme
  Commander: Forged Alliance we have **LuaPlus version 5.01 with build number
  1081 from February 2024**… not to be confused with Lua++». Там же: «Moho was
  made in 5.0».
- `FAForever/fa`, `AGENTS.md:27`: «GPG-modified **LuaPlus 5.0**, not 5.1+».
- `FAForever/fa`, `engine/Library.lua:230`: `_VERSION = "Lua 5.0.1"`.
- `FAForever/lua-lang` (репозиторий самой используемой движком Lua, README:
  «This is a modified version of Lua which imitates the changes made by Gas
  Powered Games (GPG)»), `HISTORY`, первые строки «Changes from version 5.0 to
  FAF»:

  ```
  + hexidecimal number literals
  + new keyword `continue'
  + new inequality operator: !=
  + new single line comment: # ...
  + new binary operators &, |, << and >>
  + operator ^ means xor instead of pow
  + metatable for strings pointing at `string' library
  ```

Вывод: **разбор — не стоковая 5.0**. Движок принимает синтаксис, которого нет в
стандартной 5.0, и одновременно **не** имеет части того, что есть в 5.1.

## Чем движок отличается от стоковой 5.0 (разбор)

| Конструкция | Стоковая 5.0 | Движок SCFA | Чем опасно |
| --- | --- | --- | --- |
| `#` | ошибка разбора | **комментарий до конца строки** (`lua-lang/src/llex.c:351`) | `#t` не «длина», а комментарий: остаток строки молча исчезает. Это хуже ошибки |
| `%` | ошибка разбора | ошибки нет, но это **устаревший upvalue-синтаксис** (`lparser.c:651`), не остаток | `a % b` в игре не считается: файл не грузится (`global upvalues are obsolete`) |
| `^` | степень | **XOR** (`lparser.c:768`) | `x^2` не квадрат: молча неверный результат вместо падения |
| `&`, `\|`, `<<`, `>>` | ошибка разбора | битовые операторы (`lparser.c:778-779`) | код перестаёт быть переносимым, тесты на 5.1/5.0 его не проверят |
| `!=` | ошибка разбора | синоним `~=` | то же |
| `continue` | ошибка разбора | ключевое слово | то же |
| `0xNN` | ошибка разбора | шестнадцатеричные литералы | то же |
| `s:sub(2)` | ошибка (у строк нет метатаблицы) | работает: у строк метатаблица на `string` | код на стоковой 5.0 не соберётся |

## Чем движок отличается от 5.1 (библиотека)

`FAForever/lua-lang` регистрирует ровно это (списки `luaL_reg`):

- `string`: `len, sub, lower, upper, char, rep, byte, format, dump, find, gfind,
  gsub, lualex` — **нет `match`, нет `gmatch`**;
- `math`: `abs, sin, cos, tan, asin, acos, atan, atan2, ceil, floor, mod, frexp,
  ldexp, sqrt, min, max, log, log10, exp, deg, pow, rad, random, randomseed` —
  **нет `fmod`, нет `huge`**, есть нестандартный `pow` (`^` — это XOR, степень
  берётся `math.pow`);
- base: `error, getmetatable, setmetatable, getfenv, setfenv, next, ipairs,
  pairs, print, tonumber, tostring, type, assert, unpack, rawequal, rawget,
  rawset, pcall, xpcall, collectgarbage, gcinfo, loadfile, dofile, loadstring,
  require` — **нет `select`, нет `module`, нет `load`, нет `rawlen`**.

То же подтверждает аннотация FAF `engine/Library.lua` («Version discrepancies»,
строки 225–262): имена 5.1 (`string.match`, `string.gmatch`, `math.fmod`,
`table.maxn`…) помечены `= nil`, а 5.0-имена (`math.mod`, `string.gfind`,
`table.getn`) объявлены.

## Известное расхождение внутри самого FAF

FAF-код `lua/system/repr.lua:49` (`local match = string.match`) и
`lua/ui/uiutil.lua:994` используют `string.match`, хотя и исходники движка, и
аннотации FAF говорят, что его нет. Либо эти ветки у FAF мёртвые, либо бинарник
(LuaPlus build 1081) даёт больше, чем описано. Для мода вывод один: **на
`string.match` не полагаться** — и это ровно то, что сделано в v159
(`string.find` с захватами).

## Что из этого следует для мода

1. **Сборка под стоковую 5.0 — это подмножество**, и она безопасна: всё, что
   проходит страж, движок примет. Обратное неверно.
2. **`^` запрещён**: в игре это XOR, ошибку никто не увидит. Степень — `math.pow`.
3. **`#` запрещён**: в игре это комментарий, то есть молчаливая потеря кода.
4. **`string.match`, `string.gmatch`, `math.fmod`, `math.huge`, `select`,
   `module`, `load`, `rawlen`, `table.unpack/pack/maxn` не использовать** —
   замены в правиле E-41 `docs/ENGINE-RULES.md`.
5. Расширениями движка (`continue`, `!=`, битовые, hex, `s:sub()`) **не
   пользоваться**: тесты идут на Lua 5.1/стоковой 5.0 и такой код не проверят.
   Это проверяет `tests/test_lua50_compatibility.py`.

## Чем это проверено

- `tests/test_lua50_compatibility.py` — статический список запрещённого
  синтаксиса и вызовов (работает **без** бинарника) + разбор архива настоящей
  стоковой 5.0 + сверка каждой пары «библиотека.функция» с 5.0.
- `tests/test_v158_lua50.py`, `tests/test_v159_lua50_api.py` — что именно
  правилось.
- Источники: `FAForever/fa` (`d07fb4d`), `FAForever/lua-lang` (`c331e24`).

## Чего здесь нет

- Игрового замера `_VERSION` и наличия имён в конкретном бинарнике. Чтобы
  закрыть это, нужен прогон, печатающий одну строку вида
  `api _VERSION=Lua 5.0.1 string.match=nil,math.mod=cfunction,math.pow=cfunction`.
- Списка того, что FAF допатчивает в бинарник поверх `lua-lang`.
