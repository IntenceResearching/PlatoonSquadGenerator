"""Minimal Lua 5.1 dump reader used to enforce FAF's 32-upvalue limit.

This inspects bytecode prototypes; it does not execute the mod or validate FAF.
"""
from pathlib import Path
from lupa.lua51 import LuaRuntime


class _Reader:
    def __init__(self, data):
        self.data = data
        self.pos = 0
        self.prototypes = []

    def take(self, count):
        result = self.data[self.pos:self.pos + count]
        if len(result) != count:
            raise ValueError('truncated Lua 5.1 dump')
        self.pos += count
        return result

    def uint(self, size):
        return int.from_bytes(self.take(size), 'little')

    def string(self):
        size = self.uint(self.size_t)
        if size == 0:
            return None
        return self.take(size)[:-1]

    def prototype(self, depth=0):
        source = self.string()
        line = self.uint(self.int)
        last_line = self.uint(self.int)
        nups = self.uint(1)
        params = self.uint(1)
        vararg = self.uint(1)
        stack = self.uint(1)
        self.prototypes.append({
            'source': source, 'line': line, 'last_line': last_line,
            'nups': nups, 'params': params, 'vararg': vararg,
            'stack': stack, 'depth': depth,
        })
        code = self.uint(self.int)
        self.take(code * self.instruction)
        constants = self.uint(self.int)
        for _ in range(constants):
            kind = self.uint(1)
            if kind == 0:  # nil
                pass
            elif kind == 1:  # boolean
                self.take(1)
            elif kind == 3:  # number
                self.take(self.number)
            elif kind == 4:  # string
                self.string()
            else:
                raise ValueError(f'unsupported Lua constant type {kind}')
        children = self.uint(self.int)
        for _ in range(children):
            self.prototype(depth + 1)
        lines = self.uint(self.int)
        self.take(lines * self.int)
        locvars = self.uint(self.int)
        for _ in range(locvars):
            self.string()
            self.take(2 * self.int)
        upvalues = self.uint(self.int)
        for _ in range(upvalues):
            self.string()


def prototypes(source):
    """Return every prototype in a Lua 5.1 source chunk, including nested ones."""
    if isinstance(source, Path):
        source = source.read_bytes()
    elif isinstance(source, str):
        source = source.encode('utf-8')
    lua = LuaRuntime(encoding=None)
    fn = lua.eval('loadstring')(source)
    if not fn:
        raise ValueError('Lua 5.1 compilation failed')
    data = lua.eval('string.dump')(fn)
    if data[:4] != b'\x1bLua' or data[4] != 0x51 or data[5] != 0:
        raise ValueError('expected a Lua 5.1 bytecode dump')
    reader = _Reader(data)
    reader.pos = 6
    if reader.uint(1) != 1:
        raise ValueError('only little-endian Lua 5.1 dumps are supported')
    reader.int = reader.uint(1)
    reader.size_t = reader.uint(1)
    reader.instruction = reader.uint(1)
    reader.number = reader.uint(1)
    reader.uint(1)  # integral-number flag
    reader.prototype()
    if reader.pos != len(data):
        raise ValueError('trailing or misaligned Lua 5.1 bytecode')
    return reader.prototypes
