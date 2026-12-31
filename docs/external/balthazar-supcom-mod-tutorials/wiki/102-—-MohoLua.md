**MohoLua** is the name given to the modified version of Lua 5.0 ran by *Supreme Commander*, Moho being the name of the *Supreme Commander* engine. It internally reports as `Lua 5.0.1` if you query `_VERSION`, and, for the most part, you can refer to [the official Lua 5.0 manual](https://www.lua.org/manual/5.0/) for use, however there are important differences outlined below.

## Additional syntax
The syntax additions are generally not recommended for actual use in code due to how they interact with external Lua tooling.

* `!=` is equivalent to `~=`; an inequality comparison.
* `#` is equivalent to `--`; the start of a short comment.
* `continue` is a statement comparable to `break`, but instead of finishing the loop, only finishes the current iteration, and proceeds to the next in the loop.

MohoLua also adds bitwise operators which are mostly the same as they would later appear in Lua 5.3, however it is important to note that **bitwise XOR replaces exponentiation** as `^`, necessitating the use of `math.pow`, rather than using `~`, and there is no unary NOT operator.

* `&` is bitwise AND
* `|` is bitwise OR
* `^` is bitwise XOR
* `>>` is bitwise right shift
* `<<` is bitwise left shift

## Differences with later Lua
As a Lua 5.0 derivative, tables can be iterated on without calling an iterator function (eg: `for k, v in t do`, where `t` is a table), however this is officially considered a deprecated but still supported Lua 4.0 feature, with `for k, v in pairs(t) do`, or `for i, v in ipairs(t) do` for indexed arrays, being recommended instead.

The `#` length operator was yet to be defined, added in Lua 5.1, with `table.getn` or `string.len` being required to be used instead for getting the lengths of tables and strings respectively, with `#` being defined as an alternative to `--`, a short comment.

| Lua 5.0       | Modern syntax  |Since|
|---------------|----------------|----|
|`table.getn(t)`|`#t`            |5.1|
|`string.gfind` |`string.gmatch` |5.1|
|`math.mod`     |`math.fmod`     |5.1|
|`math.log10`   |`math.log(n,10)`|5.2|
|`loadstring`   |`load`          |5.2|
|`unpack`       |`table.unpack`  |5.2|
