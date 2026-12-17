"""Inspect every Lua 5.1 bytecode prototype without executing game scripts.

FAF reported a 32-upvalue compiler limit; stock Lua 5.1 used by Lupa permits
60. This scanner inspects nested function prototypes, not just the module
chunk, and reports any over-limit function. It does not emulate FAF's parser.
"""
from dataclasses import dataclass
from pathlib import Path
import struct
from lupa.lua51 import LuaRuntime

@dataclass(frozen=True)
class Prototype:
    line: int
    last_line: int
    upvalues: int

class Reader:
    def __init__(self, data):
        self.data=data
        if data[:4] != b'\x1bLua' or data[4] != 0x51 or data[5] != 0:
            raise ValueError('expected Lua 5.1 binary chunk')
        self.endian='<' if data[6] else '>'
        self.intsize,self.sizet,self.insize,self.numsize=data[7:11]
        if self.intsize not in (4,8) or self.sizet not in (4,8) or self.insize not in (4,8):
            raise ValueError('unsupported Lua binary sizes')
        self.pos=12

    def take(self,n):
        if n<0 or self.pos+n>len(self.data): raise ValueError('truncated chunk')
        result=self.data[self.pos:self.pos+n]; self.pos+=n; return result

    def uint(self,n):
        return int.from_bytes(self.take(n), 'little' if self.endian=='<' else 'big')

    def integer(self): return self.uint(self.intsize)
    def string(self): self.take(self.uint(self.sizet))

    def proto(self, result):
        self.string()
        line,last=self.integer(),self.integer()
        nups=self.uint(1); self.take(3)
        result.append(Prototype(line,last,nups))
        self.take(self.integer()*self.insize)
        for _ in range(self.integer()):
            tag=self.uint(1)
            if tag==0: pass
            elif tag==1: self.take(1)
            elif tag==3: self.take(self.numsize)
            elif tag==4: self.string()
            else: raise ValueError(f'unknown Lua constant tag {tag}')
        for _ in range(self.integer()): self.proto(result)
        self.take(self.integer()*self.intsize)
        for _ in range(self.integer()):
            self.string(); self.take(2*self.intsize)
        for _ in range(self.integer()): self.string()


def inspect_source(source: bytes):
    lua=LuaRuntime(encoding=None)
    compiled=lua.eval(b'function(s) local f,e=loadstring(s); if not f then error(e) end; return string.dump(f) end')(source)
    reader=Reader(compiled); result=[]; reader.proto(result)
    if reader.pos != len(compiled): raise ValueError('extra data in Lua chunk')
    return result


def check_file(path, limit=32):
    path=Path(path)
    return [p for p in inspect_source(path.read_bytes()) if p.upvalues>limit]

if __name__=='__main__':
    import sys
    if len(sys.argv)<2: raise SystemExit('usage: python check_lua51_upvalues.py FILE...')
    failed=False
    for name in sys.argv[1:]:
        for p in check_file(name):
            print(f'{name}:{p.line}-{p.last_line}: {p.upvalues} upvalues (max 32)')
            failed=True
    raise SystemExit(1 if failed else 0)
