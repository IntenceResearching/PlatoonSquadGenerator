"""Find `ipairs(...)` calls that can hand the game's `ipairs` a second argument (ENGINE-RULES E-45).

The game's Lua (LuaPlus 5.0, `luaB_ipairs` in the engine) is ONE function for the
first call and for every step of the loop.  The first call returns the iterator
triple only when it is called with exactly one argument; the moment a second
argument exists -- whatever its type -- `ipairs` runs its step branch and returns
`(index, t[index])` or nothing at all.  The generic `for` then reads a number or
nil where the iterator should be and raises `loop over expected but got nil`.

A multi-value expression inside `ipairs(...)` does exactly that:

    for _, s in ipairs(self:WaveSquads()) do   -- WaveSquads returns (list, forming)

shipped in v175 and failed on the first registered experimental
(game_28340317, tick 7272, runtime.lua:3109): every snapshot from then on was a
`status_failed`, and the panel said "Не удалось обновить каталог".

Lua 5.1 in the harness ignores the extra argument, so only a static scan sees
it.  This scanner reports every `ipairs(` whose argument list

* has more than one argument, or
* is a single expression that may produce several values: a bare call
  (`f()`, `a.b()`, `a:b()`, `f{}`, `f''`) or `...`.

Anything that truncates to one value is accepted: a parenthesised call
`ipairs((f()))`, `f() or {}`, `x and f()`, an index `f().items`, a constructor.

Usage: python tools/check_fa_ipairs_arguments.py <file-or-folder>...
       python tools/check_fa_ipairs_arguments.py --self-test
Exit status 1 when something is reported.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from check_lua50_for_closures import tokens  # noqa: E402  (same folder, same tokenizer)

KEYWORDS = {
    'and', 'break', 'do', 'else', 'elseif', 'end', 'false', 'for', 'function', 'if',
    'in', 'local', 'nil', 'not', 'or', 'repeat', 'return', 'then', 'true', 'until',
    'while', 'continue',
}
BINARY = {'and', 'or', '..', '+', '-', '*', '/', '%', '^', '==', '~=', '!=', '<', '<=', '>', '>='}
OPENERS = {'(': ')', '[': ']', '{': '}'}
CLOSERS = {')', ']', '}'}


def argument_lists(toks, start):
    """Split the tokens of the call opened at toks[start] == '(' into arguments.

    Returns (arguments, index_of_closing_paren); arguments is a list of token
    lists.  Nested brackets stay inside their argument untouched.
    """
    depth = 0
    args = [[]]
    for index in range(start, len(toks)):
        value = toks[index][1]
        if value in OPENERS:
            depth += 1
            if depth > 1:
                args[-1].append(toks[index])
            continue
        if value in CLOSERS:
            depth -= 1
            if depth == 0:
                return args, index
            args[-1].append(toks[index])
            continue
        if value == ',' and depth == 1:
            args.append([])
            continue
        args[-1].append(toks[index])
    return args, len(toks) - 1


def top_level(expr):
    """Tokens of `expr` that are not inside brackets, with their positions."""
    depth = 0
    out = []
    for position, tok in enumerate(expr):
        value = tok[1]
        if value in CLOSERS:
            depth -= 1
        if depth == 0:
            out.append((position, tok))
        if value in OPENERS:
            depth += 1
    return out


def is_callee(tok):
    """Can the token right before an opening bracket be the thing that is called?"""
    kind, value = tok[0], tok[1]
    if kind == 'name':
        return value not in KEYWORDS
    return kind == 'string' or value in (')', ']', '}')


def multi_valued(expr):
    """Reason the single argument can produce several values, or None."""
    if not expr:
        return None
    level = top_level(expr)
    # A binary operator or a leading unary operator makes the whole thing one value.
    for position, tok in level:
        if position == 0 and tok[1] in ('not', '-', '#'):
            return None
        if position > 0 and tok[1] in BINARY:
            return None
    last_position, last = level[-1]
    if last[1] == '...':
        return 'a vararg expression'
    if last[1] in (')', '}') or last[0] == 'string':
        # Find the opening bracket of the trailing group (strings have none).
        if last[0] == 'string':
            open_position = last_position
        else:
            depth = 0
            open_position = None
            for position in range(len(expr) - 1, -1, -1):
                value = expr[position][1]
                if value in CLOSERS:
                    depth += 1
                elif value in OPENERS:
                    depth -= 1
                    if depth == 0:
                        open_position = position
                        break
            if open_position is None:
                return None
        if open_position == 0:
            return None  # `(f())`, `{...}`, `'text'`: already one value
        before = expr[open_position - 1]
        if is_callee(before):
            return 'a call `%s`' % ''.join(t[1] for t in expr[:open_position]).strip()
    return None


def scan_text(text):
    """[(line, detail)] for every risky `ipairs(` in the Lua source text."""
    toks = tokens(text)
    findings = []
    for index, (kind, value, line) in enumerate(toks):
        if kind != 'name' or value != 'ipairs':
            continue
        if index + 1 >= len(toks) or toks[index + 1][1] != '(':
            continue
        if index > 0 and toks[index - 1][1] in ('.', ':', 'function'):
            continue
        args, _ = argument_lists(toks, index + 1)
        args = [arg for arg in args if arg]
        if len(args) > 1:
            findings.append((line, 'ipairs called with %d arguments; the game treats the second as a step index' % len(args)))
            continue
        if not args:
            continue
        reason = multi_valued(args[0])
        if reason:
            findings.append((line, 'ipairs receives %s that may return several values; take one value: `ipairs((...))` or a local' % reason))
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
    ('for _,s in ipairs(self:WaveSquads()) do end', True),
    ('for _,s in ipairs(f()) do end', True),
    ('for _,s in ipairs(a.b()) do end', True),
    ('for _,s in ipairs(f{}) do end', True),
    ("for _,s in ipairs(f'x') do end", True),
    ('local function g(...) for _,s in ipairs(...) do end end', True),
    ('for _,s in ipairs(t,1) do end', True),
    ('for _,s in ipairs((f())) do end', False),
    ('for _,s in ipairs(f() or {}) do end', False),
    ('for _,s in ipairs(x and f()) do end', False),
    ('for _,s in ipairs(t) do end', False),
    ('for _,s in ipairs(t.items) do end', False),
    ('for _,s in ipairs(f().items) do end', False),
    ('for _,s in ipairs(f()[1]) do end', False),
    ('for _,s in ipairs({f()}) do end', False),
    ('for _,s in ipairs(self.list or {}) do end', False),
    ('local r=obj.ipairs(f())', False),
    ('local r=obj:ipairs(f())', False),
    ('-- ipairs(f()) in a comment\nlocal s="ipairs(f())"', False),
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
