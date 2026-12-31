#!/usr/bin/env python3
"""Static gate for non-deterministic patterns in the Sim layer of FAF mods (Z12).

Lockstep simulation breaks when a Sim module depends on something that differs
between clients: the address of an object (``tostring(unit)`` in a comparator or
as a table key), an unsynchronised random source, wall-clock time, UI state, or
"the first match" of a scan over ``__active_mods`` (whose order differs between
clients, REPORT.md §3-§4). The scanner applies one regular expression per rule to
every code line (Lua comments are stripped first) of the paths it is given and
fails when a finding is not covered by the allowlist.

Usage::

    python3 nondet_scan.py <sim path>... --allowlist tools/nondet_allowlist.txt --fail-on=all

Allowlist format (one finding per line, ``|``-separated, ``#`` comments)::

    RULE | relative/path.lua | substring of the code line | why this is not a defect

An entry covers a finding when the rule and the path match and the substring
occurs in the stripped code line. Line numbers are deliberately not part of the
key, so an unrelated edit above the line does not invalidate the entry; unused
entries are reported (and fail the gate when ``--strict-allowlist`` is given).

Outputs ``<out>/nondet.json`` (rule, file, line, text, allowed, justification)
and ``<out>/nondet.md``. Exit status: 0 clean, 1 findings not allowed under
``--fail-on``, 2 usage error (unknown rule, missing path without
``--ignore-missing``, unreadable allowlist entry).
"""
import argparse
import json
import os
import re
import sys

RULES = (
    ("SORT-TOSTRING", r"tostring\s*\([^)]*\)\s*[<>]",
     "tostring as a comparison operand (sort comparators)"),
    ("KEY-TOSTRING", r"\[\s*tostring\s*\(",
     "tostring as a table key"),
    ("RNG-MATH", r"math\.random\s*\(|randomseed",
     "unsynchronised random source"),
    ("CLOCK-OS", r"\bos\.(time|clock|date)\s*\(",
     "wall clock"),
    ("CLOCK-SYSTEM", r"GetSystemTimeSeconds|GetRealTimeSeconds|GetFrameTimeSeconds",
     "engine wall clock"),
    ("BRIDGE-UI-IMPORT", r"import\s*\(\s*['\"]/lua/ui/",
     "UI import inside a Sim path"),
    ("ACTIVE-MODS-PAIRS", r"pairs\s*\(\s*__active_mods",
     "self lookup by first match over __active_mods"),
)
RULE_NAMES = tuple(name for name, _, _ in RULES)
COMPILED = tuple((name, re.compile(pattern), what) for name, pattern, what in RULES)


def strip_comments(lines):
    """Yield (number, code) with Lua comments removed.

    Handles ``--`` line comments, ``--[[ ... ]]`` / ``--[==[ ... ]==]`` block
    comments and keeps ``--`` that sits inside a quoted string. Strings are
    tracked only within a line, which is what the mods use.
    """
    block_close = None
    for number, raw in enumerate(lines, start=1):
        line = raw.rstrip("\n")
        out = []
        index = 0
        quote = None
        length = len(line)
        while index < length:
            if block_close is not None:
                close = line.find(block_close, index)
                if close < 0:
                    index = length
                    break
                index = close + len(block_close)
                block_close = None
                continue
            char = line[index]
            if quote:
                out.append(char)
                if char == "\\" and index + 1 < length:
                    out.append(line[index + 1])
                    index += 2
                    continue
                if char == quote:
                    quote = None
                index += 1
                continue
            if char in ("'", '"'):
                quote = char
                out.append(char)
                index += 1
                continue
            if line.startswith("--", index):
                match = re.match(r"--\[(=*)\[", line[index:])
                if match:
                    block_close = "]" + match.group(1) + "]"
                    index += match.end()
                    continue
                break
            out.append(char)
            index += 1
        yield number, "".join(out)


def usage_error(message):
    print("nondet_scan: " + message, file=sys.stderr)
    sys.exit(2)


def iter_files(paths, ignore_missing):
    missing = []
    files = []
    for path in paths:
        if os.path.isdir(path):
            for root, _, names in os.walk(path):
                for name in sorted(names):
                    if name.lower().endswith(".lua"):
                        files.append(os.path.join(root, name))
        elif os.path.isfile(path):
            files.append(path)
        else:
            missing.append(path)
    if missing and not ignore_missing:
        usage_error("missing path(s): %s" % ", ".join(missing))
    return sorted(set(files)), missing


def load_allowlist(path):
    entries = []
    if not path:
        return entries
    with open(path, encoding="utf-8") as handle:
        for number, raw in enumerate(handle, start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = [part.strip() for part in line.split("|")]
            if len(parts) < 4 or parts[0] not in RULE_NAMES or not parts[2] or not parts[3]:
                usage_error("bad allowlist line %d: %s" % (number, line))
            entries.append({"rule": parts[0], "path": parts[1].replace("\\", "/"),
                            "fragment": parts[2], "why": "|".join(parts[3:]),
                            "line": number, "used": 0})
    return entries


def relative(path, root):
    try:
        rel = os.path.relpath(path, root)
    except ValueError:
        rel = path
    return rel.replace("\\", "/")


def scan(paths, allowlist, root, ignore_missing=False):
    files, missing = iter_files(paths, ignore_missing)
    findings = []
    for path in files:
        rel = relative(path, root)
        with open(path, encoding="utf-8", errors="replace") as handle:
            lines = handle.readlines()
        for number, code in strip_comments(lines):
            if not code.strip():
                continue
            for name, regex, _ in COMPILED:
                if not regex.search(code):
                    continue
                allowed = None
                for entry in allowlist:
                    if entry["rule"] == name and entry["path"] == rel and entry["fragment"] in code:
                        entry["used"] += 1
                        allowed = entry
                        break
                findings.append({
                    "rule": name, "file": rel, "line": number,
                    "text": lines[number - 1].rstrip("\n").strip(),
                    "allowed": allowed is not None,
                    "justification": allowed["why"] if allowed else "",
                })
    return findings, files, missing


def render_markdown(findings, files, missing, unused):
    out = ["# Non-determinism scan", "",
           "files scanned: %d; findings: %d (allowed: %d, open: %d)" % (
               len(files), len(findings), sum(1 for f in findings if f["allowed"]),
               sum(1 for f in findings if not f["allowed"])), ""]
    if missing:
        out += ["missing paths: " + ", ".join(missing), ""]
    out += ["| rule | file:line | allowed | text |", "| --- | --- | --- | --- |"]
    for finding in findings:
        out.append("| %s | %s:%d | %s | `%s` |" % (
            finding["rule"], finding["file"], finding["line"],
            "yes" if finding["allowed"] else "**no**",
            finding["text"].replace("|", "\\|")))
    if unused:
        out += ["", "unused allowlist entries:"]
        out += ["- line %d: %s | %s | %s" % (e["line"], e["rule"], e["path"], e["fragment"])
                for e in unused]
    return "\n".join(out) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="+", help="Sim files or directories to scan")
    parser.add_argument("--allowlist", default=None, help="allowlist file (see module doc)")
    parser.add_argument("--fail-on", default="all",
                        help="'all', 'none' or a comma-separated list of rules that fail the gate")
    parser.add_argument("--out", default="out", help="directory for nondet.json / nondet.md")
    parser.add_argument("--root", default=os.getcwd(), help="paths in the report are relative to this")
    parser.add_argument("--ignore-missing", action="store_true", help="missing paths are reported, not fatal")
    parser.add_argument("--strict-allowlist", action="store_true", help="unused allowlist entries fail the gate")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    if args.fail_on == "all":
        failing = set(RULE_NAMES)
    elif args.fail_on == "none":
        failing = set()
    else:
        failing = set(part.strip() for part in args.fail_on.split(",") if part.strip())
        unknown = failing - set(RULE_NAMES)
        if unknown:
            usage_error("unknown rule(s) in --fail-on: %s" % ", ".join(sorted(unknown)))

    allowlist = load_allowlist(args.allowlist)
    root = os.path.abspath(args.root)
    findings, files, missing = scan(args.paths, allowlist, root, args.ignore_missing)
    unused = [entry for entry in allowlist if entry["used"] == 0]

    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "nondet.json"), "w", encoding="utf-8") as handle:
        json.dump({"files": len(files), "missing": missing, "findings": findings,
                   "unused_allowlist": [{k: e[k] for k in ("rule", "path", "fragment", "line")} for e in unused]},
                  handle, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "nondet.md"), "w", encoding="utf-8") as handle:
        handle.write(render_markdown(findings, files, missing, unused))

    open_findings = [f for f in findings if not f["allowed"] and f["rule"] in failing]
    if not args.quiet:
        for finding in findings:
            print("%s %s:%d%s: %s" % (finding["rule"], finding["file"], finding["line"],
                                       " (allowed)" if finding["allowed"] else "", finding["text"]))
        for entry in unused:
            print("UNUSED-ALLOWLIST line %d: %s | %s | %s" % (entry["line"], entry["rule"], entry["path"], entry["fragment"]))
        print("nondet_scan: %d file(s), %d finding(s), %d open under --fail-on=%s" % (
            len(files), len(findings), len(open_findings), args.fail_on))
    if open_findings or (args.strict_allowlist and unused):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
