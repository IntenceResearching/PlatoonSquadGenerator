"""Find closures that read a `for` loop variable (ENGINE-RULES E-43).

The game's Lua (LuaPlus 5.0) keeps ONE loop variable for every iteration of a
`for`: a closure made in the body and called after the loop reads `nil` after
`for k, v in ...` and the last value after `for i = a, b`.  Lua 5.1 (the lupa
harness) gives every iteration a fresh variable, so the harness cannot see the
difference.  The game can: in v174 every waypoint icon armed a typeless point
and the second trajectory row could not be selected (game_28338422).

FAF's own guide states the rule: "Closures made in a loop share the loop
variable, and after a `for ... in` loop it reads `nil`.  Copy it to a `local`
inside the loop."  A local declared in the body is closed at the end of each
iteration, so a copy is safe.

This scanner reports every `function` literal inside a `for` body that reads
one of that loop's variables without an inner `local` of the same name in
between.  Closures handed straight to a call that runs them before it returns
(`pcall`, `Pcall`, `ApplyFunction`, `table.sort`, ...) are exempt: the loop
variable is still alive while they run.  Everything else -- a handler, a
`ForkThread` body, a function stored in a table -- is reported.

Usage: python tools/check_lua50_for_closures.py [--immediate name,...] <file-or-folder>...
``--immediate`` adds project wrappers that run their function argument at once
(this repository: ``read``, the pcall shell in succession.lua).
Exit status 1 when something is reported.
"""
import re
import sys
from pathlib import Path

# Callees that run the function argument to completion before returning.  A
# loop variable is still valid during such a call, so the closure is harmless.
IMMEDIATE_CALLEES = {
    'pcall', 'xpcall', 'Pcall', 'ApplyFunction', 'sort', 'foreach', 'foreachi',
    'gsub', 'Each', 'ForEach',
}

TOKEN = re.compile(r'''
    (?P<ws>\s+)
  | (?P<comment>--\[(?P<ceq>=*)\[.*?\](?P=ceq)\]|--[^\n]*)
  | (?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\[(?P<seq>=*)\[.*?\](?P=seq)\])
  | (?P<number>0[xX][0-9A-Fa-f]+|\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)
  | (?P<name>[A-Za-z_]\w*)
  | (?P<op>\.\.\.|\.\.|==|~=|<=|>=|!=|<<|>>|[-+*/%^#=<>(){}\[\];:,.&|])
''', re.S | re.X)

BLOCK_OPENERS = {'if', 'while', 'do', 'repeat', 'function', 'for'}


def tokens(text):
    """(kind, value, line) for every meaningful token; comments and blanks dropped."""
    out = []
    pos, line = 0, 1
    while pos < len(text):
        match = TOKEN.match(text, pos)
        if not match:
            raise ValueError('cannot tokenize at line %d: %r' % (line, text[pos:pos + 20]))
        kind = match.lastgroup
        value = match.group(0)
        if kind in ('ceq', 'seq'):
            kind = 'comment' if match.group('comment') else 'string'
        if kind not in ('ws', 'comment'):
            out.append((kind, value, line))
        line += value.count('\n')
        pos = match.end()
    return out


class Frame:
    def __init__(self, kind, line, loop_vars=(), params=()):
        self.kind = kind            # 'for', 'function', 'block'
        self.line = line
        self.loop_vars = set(loop_vars)
        self.locals = set(params)   # names declared local inside this frame
        self.immediate = False      # function literal handed to an immediate callee


def callee_before(toks, index):
    """Name of the function the literal at toks[index] is an argument of, or None.

    Walks back over the argument list to the unmatched `(` and reads the
    identifier in front of it.  `x.y.z(` and `x:y(` resolve to `z` / `y`.
    """
    depth = 0
    i = index - 1
    while i >= 0:
        kind, value, _ = toks[i]
        if kind == 'op' and value in (')', ']', '}'):
            depth += 1
        elif kind == 'op' and value in ('(', '[', '{'):
            if depth == 0:
                if value != '(':
                    return None
                if i >= 1 and toks[i - 1][0] == 'name':
                    return toks[i - 1][1]
                return None
            depth -= 1
        elif depth == 0 and kind == 'name' and value in ('function', 'end', 'do', 'then', 'else', 'return', 'local'):
            return None
        elif depth == 0 and kind == 'op' and value in (';',):
            return None
        i -= 1
    return None


def scan_text(text, label):
    toks = tokens(text)
    stack = []
    findings = []
    i = 0
    n = len(toks)

    def shadowed(name, upto):
        """Is `name` redeclared local in a frame inside the `for` frame `upto`?"""
        for frame in stack[upto + 1:]:
            if name in frame.locals:
                return True
        return False

    def enclosing_for_for(name):
        """Index of the innermost `for` frame owning `name`, with a function in between."""
        seen_function = False
        for idx in range(len(stack) - 1, -1, -1):
            frame = stack[idx]
            if frame.kind == 'function':
                if frame.immediate:
                    # An immediate callee runs the closure now; a loop variable
                    # read inside it is fine.  Keep looking only for outer
                    # deferred functions.
                    if name in frame.locals:
                        return None
                    continue
                if name in frame.locals:
                    return None
                seen_function = True
                continue
            if name in frame.locals:
                return None
            if frame.kind == 'for' and name in frame.loop_vars:
                return idx if seen_function else None
        return None

    while i < n:
        kind, value, line = toks[i]
        if kind == 'name':
            if value == 'for':
                names = []
                j = i + 1
                while j < n and not (toks[j][0] == 'name' and toks[j][1] in ('in',)) \
                        and not (toks[j][0] == 'op' and toks[j][1] == '='):
                    if toks[j][0] == 'name':
                        names.append(toks[j][1])
                    j += 1
                # the header expressions are reads in the enclosing scope
                while j < n and not (toks[j][0] == 'name' and toks[j][1] == 'do'):
                    if toks[j][0] == 'name' and not (
                            toks[j - 1][0] == 'op' and toks[j - 1][1] in ('.', ':')):
                        idx = enclosing_for_for(toks[j][1])
                        if idx is not None:
                            findings.append((label, toks[j][2], toks[j][1], stack[idx].line))
                    j += 1
                stack.append(Frame('for', line, loop_vars=names))
                i = j + 1
                continue
            if value == 'function':
                params = []
                j = i + 1
                # optional name: function a.b:c(
                while j < n and not (toks[j][0] == 'op' and toks[j][1] == '('):
                    j += 1
                k = j + 1
                while k < n and not (toks[k][0] == 'op' and toks[k][1] == ')'):
                    if toks[k][0] == 'name':
                        params.append(toks[k][1])
                    k += 1
                frame = Frame('function', line, params=params)
                frame.immediate = callee_before(toks, i) in IMMEDIATE_CALLEES
                # `local function name` declares `name` in the enclosing frame
                if i >= 1 and toks[i - 1][0] == 'name' and toks[i - 1][1] == 'local' and stack:
                    stack[-1].locals.add(toks[i + 1][1])
                stack.append(frame)
                i = k + 1
                continue
            if value == 'local':
                # `local a, b = ...` (`local function` is handled above).  The
                # right-hand side is evaluated before the new names exist, so
                # `local index = index` inside a handler still reads the loop
                # variable: check plain identifiers right after `=` first.
                j = i + 1
                names = []
                if j < n and toks[j][0] == 'name' and toks[j][1] == 'function':
                    i += 1
                    continue
                while j < n and toks[j][0] == 'name':
                    names.append(toks[j][1])
                    j += 1
                    if j < n and toks[j][0] == 'op' and toks[j][1] == ',':
                        j += 1
                        continue
                    break
                if j < n and toks[j][0] == 'op' and toks[j][1] == '=':
                    k = j + 1
                    while k < n and toks[k][0] == 'name' and toks[k][1] not in BLOCK_OPENERS:
                        idx = enclosing_for_for(toks[k][1])
                        if idx is not None:
                            findings.append((label, toks[k][2], toks[k][1], stack[idx].line))
                        k += 1
                        if k < n and toks[k][0] == 'op' and toks[k][1] == ',':
                            k += 1
                            continue
                        break
                    if stack:
                        stack[-1].locals.update(names)
                    i = k
                    continue
                if stack:
                    stack[-1].locals.update(names)
                i = j
                continue
            if value in ('if', 'while', 'do', 'repeat'):
                # `do` after `for`/`while` header is consumed there; a bare `do`
                # opens a block.
                if value == 'while':
                    j = i + 1
                    while j < n and not (toks[j][0] == 'name' and toks[j][1] == 'do'):
                        if toks[j][0] == 'name':
                            idx = enclosing_for_for(toks[j][1])
                            if idx is not None:
                                findings.append((label, toks[j][2], toks[j][1], stack[idx].line))
                        j += 1
                    stack.append(Frame('block', line))
                    i = j + 1
                    continue
                stack.append(Frame('block', line))
                i += 1
                continue
            if value in ('end', 'until'):
                if stack:
                    stack.pop()
                if value == 'until':
                    # condition tokens belong to the finished block; scan them plainly
                    pass
                i += 1
                continue
            if value in ('then', 'else', 'elseif', 'in', 'and', 'or', 'not', 'nil', 'true',
                         'false', 'return', 'break', 'continue'):
                i += 1
                continue
            # a plain identifier read (or field name after `.`/`:` -- skip those)
            if i >= 1 and toks[i - 1][0] == 'op' and toks[i - 1][1] in ('.', ':'):
                i += 1
                continue
            idx = enclosing_for_for(value)
            if idx is not None:
                findings.append((label, line, value, stack[idx].line))
            i += 1
            continue
        i += 1
    return findings


def scan_path(path):
    path = Path(path)
    files = sorted(path.rglob('*.lua')) if path.is_dir() else [path]
    findings = []
    for file in files:
        findings.extend(scan_text(file.read_text(encoding='utf-8', errors='replace'), str(file)))
    return findings


def main(argv):
    argv = list(argv)
    if argv and argv[0] == '--immediate':
        IMMEDIATE_CALLEES.update(name for name in argv[1].split(',') if name)
        argv = argv[2:]
    if not argv:
        print(__doc__)
        return 2
    findings = []
    for arg in argv:
        findings.extend(scan_path(arg))
    for label, line, name, for_line in findings:
        print('%s:%d: closure reads loop variable `%s` of the for at line %d '
              '(E-43: copy it to a local inside the loop)' % (label, line, name, for_line))
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
