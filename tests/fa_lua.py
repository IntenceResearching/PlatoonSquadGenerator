"""Engine length semantics for the Lua 5.1 (lupa) harness -- ENGINE-RULES E-47.

The unit tests run on lupa's Lua 5.1, where `table.getn` is the border count
(`lua_objlen`).  Forged Alliance runs Lua 5.0, where `table.getn` is
`luaL_getn`: first the `n` field, then a weak *sizes* side table, and only then
a count up to the first nil.  `table.insert`, `table.remove` and `table.setn`
record the length in that side table (`luaL_setn`), after which a direct
`t[table.getn(t)+1] = v` is invisible to `table.getn` -- the recorded size never
moves again.  scfa-re: `src/lua/LuaObjectVm.inl` (`luaL_getn`, `luaL_setn`),
`src/lua/LuaObjectStringLib.inl` (`LuaTableInsert`, `LuaTableRemove`),
`tests/lua/LuaTableLibTests.cpp` ("Lengths follow 5.0's luaL_getn: the `n`
field, then the weak sizes table, then a count from 1 up to the first nil").

game_28342505 (v179): `trajectory_delete` went through `table.remove(state.order)`,
the next `trajectory_create` wrote `state.order[size+1]`; the snapshot stayed
empty, the switch answered `empty`, and the owner saw four "created" replies and
no trajectory.  On Lua 5.1 the same code passes every test.

`FA_TABLE_LENGTH_SHIM` installs the 5.0 behaviour into a 5.1 state so the harness
fails where the engine fails.  `FaLuaRuntime` is `lupa.lua51.LuaRuntime` with the
shim installed at creation; `engine_length_semantics()` patches every loaded test
module's `LuaRuntime` binding with it, so an inherited regression chain runs under
engine semantics without touching the older modules.
"""
import contextlib
import sys
from unittest.mock import patch

from lupa.lua51 import LuaRuntime

PLAIN_LUA_RUNTIME = LuaRuntime

FA_TABLE_LENGTH_SHIM = r'''
do
  -- Lua 5.0 / FA: `n` field, then the weak sizes table, then a count to the first nil.
  local sizes = setmetatable({}, {__mode = 'k'})
  local rawget, rawset, type, floor, select = rawget, rawset, type, math.floor, select
  local function recordedN(t)
    local n = rawget(t, 'n')
    if type(n) == 'number' and n >= 0 and n == floor(n) then return n end
    return nil
  end
  local function getn(t)
    if type(t) ~= 'table' then
      error("bad argument #1 to `getn' (table expected, got " .. type(t) .. ")", 3)
    end
    local n = recordedN(t)
    if n then return n end
    local s = sizes[t]
    if s then return s end
    local i = 1
    while rawget(t, i) ~= nil do i = i + 1 end
    return i - 1
  end
  local function setn(t, n)
    if recordedN(t) then rawset(t, 'n', n) else sizes[t] = n end
  end
  table.getn = getn
  table.setn = function(t, n)
    if type(t) ~= 'table' then
      error("bad argument #1 to `setn' (table expected, got " .. type(t) .. ")", 2)
    end
    setn(t, n)
  end
  table.insert = function(t, ...)
    if type(t) ~= 'table' then
      error("bad argument #1 to `insert' (table expected, got " .. type(t) .. ")", 2)
    end
    local argc = select('#', ...)
    local n = getn(t)
    local newn = n + 1
    local pos, value
    if argc <= 1 then
      pos = n + 1; value = (...)
    else
      pos = floor(tonumber((...)) or 0); value = select(2, ...)
      if pos > newn then newn = pos end
    end
    setn(t, newn)
    for i = newn - 1, pos, -1 do rawset(t, i + 1, rawget(t, i)) end
    rawset(t, pos, value)
  end
  table.remove = function(t, pos)
    if type(t) ~= 'table' then
      error("bad argument #1 to `remove' (table expected, got " .. type(t) .. ")", 2)
    end
    local n = getn(t)
    if pos == nil then pos = n else pos = floor(tonumber(pos) or 0) end
    if n <= 0 then return end  -- 5.0 `tremove`: no value at all for an empty table
    setn(t, n - 1)
    local value = rawget(t, pos)
    for i = pos, n - 1 do rawset(t, i, rawget(t, i + 1)) end
    rawset(t, n, nil)
    return value
  end
  -- sort, concat and unpack read luaL_getn in 5.0 as well.
  local sort, concat, unpackRaw = table.sort, table.concat, unpack
  table.sort = function(t, cmp)
    local n = getn(t)
    local tmp = {}
    for i = 1, n do tmp[i] = rawget(t, i) end
    if cmp then sort(tmp, cmp) else sort(tmp) end
    for i = 1, n do rawset(t, i, tmp[i]) end
  end
  table.concat = function(t, sep, i, j) return concat(t, sep, i or 1, j or getn(t)) end
  unpack = function(t, i, j) return unpackRaw(t, i or 1, j or getn(t)) end
  PSG_FA_TABLE_LENGTH_SHIM = true
end
'''


class FaLuaRuntime(LuaRuntime):
    """lupa's Lua 5.1 state with the engine's table-length semantics installed."""

    def __new__(cls, *args, **kwargs):
        runtime = super().__new__(cls, *args, **kwargs)
        runtime.execute(FA_TABLE_LENGTH_SHIM)
        return runtime


def modules_binding_lua_runtime():
    """Every loaded test module that imported lupa's plain LuaRuntime by name."""
    found = []
    for name, module in list(sys.modules.items()):
        if module is None or name == __name__ or name.split('.')[0] == 'lupa':
            continue
        try:
            bound = getattr(module, 'LuaRuntime', None)
        except Exception:  # pragma: no cover - exotic lazy modules
            continue
        if bound is PLAIN_LUA_RUNTIME:
            found.append(module)
    return found


@contextlib.contextmanager
def engine_length_semantics():
    """Run a block with every test module's `LuaRuntime` replaced by FaLuaRuntime."""
    with contextlib.ExitStack() as stack:
        for module in modules_binding_lua_runtime():
            stack.enter_context(patch.object(module, 'LuaRuntime', FaLuaRuntime))
        yield
