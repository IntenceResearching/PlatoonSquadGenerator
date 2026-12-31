"""Find arrays that mix `table.insert`/`table.remove` with growth by index (ENGINE-RULES E-47).

The game's Lua 5.0 `table.getn` is `luaL_getn`: the `n` field, then a weak
*sizes* side table, then a count up to the first nil.  `table.insert`,
`table.remove` and `table.setn` record the length in that side table
(`luaL_setn`); from then on `table.getn` answers with the recorded number and a
direct `t[table.getn(t)+1] = v` is invisible to it -- the length never moves
again.  scfa-re: `src/lua/LuaObjectVm.inl` (`luaL_getn`, `luaL_setn`),
`src/lua/LuaObjectStringLib.inl` (`LuaTableRemove`: `luaL_setn(count - 1)`).

v179 shipped exactly that mix in `trajectory.lua`: `trajectory_delete` used
`table.remove(state.order, ...)`, `trajectory_create` wrote
`state.order[size(state.order)+1]`; after one deletion every created trajectory
was invisible (game_28342505, army 1: four `trajectory_ok` replies, an empty
list, `trajectory_invalid reason=empty`).  The same mix sat in `t.groups`
(unassign, then assign), in the v179 click window (`e.clicks`) and in
`g.waveSquads`.  Lua 5.1 in the harness counts the border, so only a static scan
-- or the engine-semantics shim in `tests/fa_lua.py` -- sees it.

The rule the scanner enforces: ONE array, ONE mechanism.  A table that is
passed to `table.insert`/`table.remove`/`table.setn` must not also be grown by
`t[size(t)+1] = v` (`size`, `table.getn`, `getn`, `count`), and vice versa.
Reading the length is always fine; `table.sort`, `ipairs`, `pairs` are fine.

How tables are matched:

* a dotted or indexed path (`state.order`, `g.waveSquads`, `self.groups`) is one
  table everywhere in the scanned text -- those are fields that live on;
* a plain name is resolved like Lua resolves it: to the innermost enclosing
  block (`function`, `if`, `for`, `while`, `do`, `repeat`) that declares it as a
  local or a parameter; a name nobody declares is a global.  Two locals of the
  same name in different blocks are different tables.

Usage: python tools/check_fa_table_length.py <file-or-folder>...
       python tools/check_fa_table_length.py --self-test
Exit status 1 when something is reported.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from check_lua50_for_closures import tokens  # noqa: E402  (same folder, same tokenizer)

LIB = {'insert', 'remove', 'setn'}
LENGTH_READERS = {'size', 'getn', 'count'}
PATH = re.compile(r'^[A-Za-z_][\w.\[\]\'":]*$')


class Scope:
    counter = 0

    def __init__(self, kind):
        Scope.counter += 1
        self.id = Scope.counter
        self.kind = kind
        self.names = set()


def declarations(toks):
    """scope key for every token position: the resolver for plain names.

    Walks the token stream once, keeping a stack of blocks and the locals each
    block declares.  Returns a function `resolve(index, name)` giving the key
    (`name@<scope id>` or `name@global`) the table named at toks[index] has.
    """
    stack = [Scope('file')]
    opened_at = {}   # token index -> list of Scope snapshots (stack copy) for resolution
    snapshots = []   # (index, tuple of scope objects) at every point the stack changed
    pending_do = 0   # `for`/`while` headers whose `do` must not open another block

    def snap(index):
        snapshots.append((index, tuple(stack)))

    snap(0)
    i = 0
    n = len(toks)
    while i < n:
        kind, value, _ = toks[i]
        if kind == 'name' and value == 'function':
            # `function a.b:c(params)` / `local function c(params)` / `function(params)`
            j = i + 1
            name_tokens = []
            while j < n and (toks[j][0] == 'name' or toks[j][1] in ('.', ':')) and toks[j][1] != '(':
                name_tokens.append(toks[j])
                j += 1
            if name_tokens and i > 0 and toks[i - 1][1] == 'local' and len(name_tokens) == 1:
                stack[-1].names.add(name_tokens[0][1])
            scope = Scope('function')
            if j < n and toks[j][1] == '(':
                k = j + 1
                while k < n and toks[k][1] != ')':
                    if toks[k][0] == 'name':
                        scope.names.add(toks[k][1])
                    k += 1
                j = k
            stack.append(scope)
            snap(i)
            i = j + 1
            continue
        if kind == 'name' and value == 'local':
            # `local a, b = ...` -- `local function` is handled above.
            j = i + 1
            if j < n and toks[j][1] == 'function':
                i += 1
                continue
            while j < n and toks[j][0] == 'name':
                stack[-1].names.add(toks[j][1])
                j += 1
                if j < n and toks[j][1] == ',':
                    j += 1
                else:
                    break
            i = j
            continue
        if kind == 'name' and value in ('for', 'while'):
            scope = Scope(value)
            if value == 'for':
                j = i + 1
                while j < n and toks[j][1] not in ('=', 'in'):
                    if toks[j][0] == 'name':
                        scope.names.add(toks[j][1])
                    j += 1
            stack.append(scope)
            pending_do += 1
            snap(i)
            i += 1
            continue
        if kind == 'name' and value == 'do':
            if pending_do:
                pending_do -= 1
            else:
                stack.append(Scope('do'))
                snap(i)
            i += 1
            continue
        if kind == 'name' and value in ('if', 'repeat'):
            stack.append(Scope(value))
            snap(i)
            i += 1
            continue
        if kind == 'name' and value in ('elseif', 'else'):
            if len(stack) > 1:
                stack.pop()
            stack.append(Scope('if'))
            snap(i)
            i += 1
            continue
        if kind == 'name' and value in ('end', 'until'):
            if len(stack) > 1:
                stack.pop()
            snap(i + 1)
            i += 1
            continue
        i += 1

    def resolve(index, name):
        # The stack as it was at the last change before `index`.
        low, high = 0, len(snapshots) - 1
        while low < high:
            mid = (low + high + 1) // 2
            if snapshots[mid][0] <= index:
                low = mid
            else:
                high = mid - 1
        for scope in reversed(snapshots[low][1]):
            if name in scope.names:
                return '%s@%d' % (name, scope.id)
        return name + '@global'

    return resolve


def path_before(toks, index):
    """The table path that ends right before toks[index]: `a`, `a.b`, `a[k].c`, or ''.

    Walks back alternating names and `.`/`:`/`[...]`; stops at anything else, so
    `return t.list` gives `t.list` and `x t.list` (two names in a row) gives
    `t.list` as well.
    """
    parts = []
    i = index - 1
    expect_name = True
    while i >= 0:
        kind, value, _ = toks[i]
        if expect_name:
            if kind == 'name':
                parts.append(value)
                expect_name = False
                i -= 1
                continue
            if value == ']':
                # skip the bracket group
                depth = 0
                group = []
                while i >= 0:
                    group.append(toks[i][1])
                    if toks[i][1] == ']':
                        depth += 1
                    elif toks[i][1] == '[':
                        depth -= 1
                        if depth == 0:
                            break
                    i -= 1
                parts.extend(group)
                i -= 1
                expect_name = True
                # after `]` the thing before must be a name or another `]`
                continue
            break
        if value in ('.', ':'):
            parts.append(value)
            expect_name = True
            i -= 1
            continue
        if value == ']':
            depth = 0
            group = []
            while i >= 0:
                group.append(toks[i][1])
                if toks[i][1] == ']':
                    depth += 1
                elif toks[i][1] == '[':
                    depth -= 1
                    if depth == 0:
                        break
                i -= 1
            parts.extend(group)
            i -= 1
            expect_name = True
            continue
        break
    parts.reverse()
    text = ''.join(parts)
    if text and text[0] in '.:[':
        return ''
    return text, i + 1


def first_argument(toks, start):
    """Text of the first argument of the call whose `(` is toks[start]."""
    depth = 0
    out = []
    for index in range(start, len(toks)):
        value = toks[index][1]
        if value in ('(', '[', '{'):
            depth += 1
            if depth > 1:
                out.append(value)
            continue
        if value in (')', ']', '}'):
            depth -= 1
            if depth == 0:
                break
            out.append(value)
            continue
        if value == ',' and depth == 1:
            break
        out.append(value)
    return ''.join(out)


def is_lib_call(toks, index):
    """`table.insert(` / `table.remove(` / `table.setn(` with toks[index] == the function name."""
    if index < 2 or toks[index][0] != 'name' or toks[index][1] not in LIB:
        return False
    if toks[index - 1][1] != '.' or toks[index - 2][1] != 'table':
        return False
    return index + 1 < len(toks) and toks[index + 1][1] == '('


def scan_text(text):
    """[(line, detail)] for every array that mixes the two mechanisms."""
    toks = tokens(text)
    resolve = declarations(toks)
    lib_uses = {}     # key -> [(line, 'table.insert')]
    index_uses = {}   # key -> [line]

    def key_for(path, index):
        if '.' in path or '[' in path or ':' in path:
            return path
        return resolve(index, path)

    for index, (kind, value, line) in enumerate(toks):
        if is_lib_call(toks, index):
            target = first_argument(toks, index + 1)
            if PATH.match(target):
                lib_uses.setdefault(key_for(target, index + 2), []).append((line, 'table.' + value))
            continue
        # t[size(t)+1]=  /  t[table.getn(t)+1]=
        if value != '[' or index == 0:
            continue
        found = path_before(toks, index)
        if not found:
            continue
        path, path_start = found
        j = index + 1
        if j + 1 < len(toks) and toks[j][1] == 'table' and toks[j + 1][1] == '.':
            j += 2
        if j >= len(toks) or toks[j][0] != 'name' or toks[j][1] not in LENGTH_READERS:
            continue
        if j + 1 >= len(toks) or toks[j + 1][1] != '(':
            continue
        inner = first_argument(toks, j + 1)
        if inner != path:
            continue
        depth = 0
        k = j + 1
        while k < len(toks):
            if toks[k][1] == '(':
                depth += 1
            elif toks[k][1] == ')':
                depth -= 1
                if depth == 0:
                    break
            k += 1
        rest = [t[1] for t in toks[k + 1:k + 5]]
        if rest[:4] == ['+', '1', ']', '=']:
            if k + 5 < len(toks) and toks[k + 5][1] == '=':
                continue  # `==` comparison, not an assignment
            index_uses.setdefault(key_for(path, path_start), []).append(line)
    findings = []
    for key in sorted(set(lib_uses) & set(index_uses)):
        name = key.split('@')[0]
        libs = ', '.join('%s:%d' % (fn, ln) for ln, fn in lib_uses[key])
        grows = ', '.join(str(ln) for ln in index_uses[key])
        for line in index_uses[key]:
            findings.append((line, '`%s` is grown by index here (lines %s) and passed to %s; '
                                   'on the engine `table.getn` keeps the length the library recorded -- '
                                   'use one mechanism (rebuild the list instead of table.remove, or table.insert everywhere)'
                             % (name, grows, libs)))
    return findings


def scan_path(path):
    """[(file, line, detail)] for a .lua file or every .lua file under a folder."""
    path = Path(path)
    files = sorted(path.rglob('*.lua')) if path.is_dir() else [path]
    out = []
    for file in files:
        for line, detail in scan_text(file.read_text(encoding='utf-8')):
            out.append((str(file), line, detail))
    return out


# (source, reported?) -- what the scanner must say about each shape.
SELF_TEST = [
    # the v179 shapes
    ('local function a(state,id)\n  state.list[id] = t\n  state.order[size(state.order) + 1] = id\nend\n'
     'local function b(state,t)\n  table.remove(state.order, 1)\nend', True),
    ('local function f(e,at)\n  local clicks=e.clicks\n  clicks[size(clicks)+1]=at\n'
     '  while size(clicks)>3 do table.remove(clicks,1) end\nend', True),
    ('function M:Hold(g)\n  g.waveSquads[table.getn(g.waveSquads)+1]={}\nend\n'
     'function M:Release(g)\n  table.remove(g.waveSquads,1)\nend', True),
    ('function M:Assign(t)\n  t.groups[size(t.groups)+1]=1\n  table.remove(t.groups, 1)\nend', True),
    # one mechanism each: fine
    ('function M:A(g)\n  table.insert(g.list,1)\n  table.remove(g.list,1)\nend', False),
    ('function M:B(g)\n  g.list[size(g.list)+1]=1\n  local kept={}\n  for _,x in ipairs(g.list) do kept[size(kept)+1]=x end\n  g.list=kept\nend', False),
    # same local name in two blocks: different tables
    ('local function a()\n  local list={}\n  list[size(list)+1]=1\nend\n'
     'local function b(list)\n  table.remove(list,1)\nend', False),
    ('function M:C()\n  local function MergeRows()\n    local rows={}\n    rows[size(rows)+1]=1\n    return rows\n  end\n'
     '  local rows={}\n  table.insert(rows,2)\nend', False),
    ('function M:D()\n  if x then local rows={} rows[size(rows)+1]=1 end\n'
     '  for i=1,2 do local rows={} table.insert(rows,1) end\nend', False),
    # the same local used in a nested closure is still one table
    ('local function a()\n  local list={}\n  Each(function(x) list[size(list)+1]=x end)\n  table.remove(list,1)\nend', True),
    # reading the length and sorting are not growth
    ('function M:E(g)\n  table.insert(g.list,1)\n  if size(g.list)+1==2 then end\n  table.sort(g.list)\nend', False),
    # `n` style counter growth is not matched (not this rule)
    ('function M:F(g)\n  g.n=g.n+1; g.list[g.n]=1\n  table.remove(g.list,1)\nend', False),
    # comments and strings do not count
    ('function M:G(g)\n  -- g.list[size(g.list)+1]=1\n  local s="table.remove(g.list,1)"\n  table.remove(g.list,1)\nend', False),
]


def self_test():
    """[] when every SELF_TEST shape is classified as listed; the mismatches otherwise."""
    out = []
    for source, expected in SELF_TEST:
        reported = bool(scan_text(source))
        if reported != expected:
            out.append((source, expected, reported))
    return out


def main(argv):
    if not argv or '-h' in argv or '--help' in argv:
        print(__doc__)
        return 2
    if argv == ['--self-test']:
        mismatches = self_test()
        for source, expected, reported in mismatches:
            print('self-test: %r expected reported=%s, got %s' % (source, expected, reported))
        print('self-test: %d shapes, %d mismatches' % (len(SELF_TEST), len(mismatches)))
        return 1 if mismatches else 0
    findings = []
    for item in argv:
        findings.extend(scan_path(item))
    for file, line, detail in findings:
        print('%s:%d: %s' % (file, line, detail))
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
