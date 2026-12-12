#!/usr/bin/env python3
"""Mechanical verification of FactoryProbe extracts (no game claims beyond the data)."""
import re, itertools, sys, os

BASE = os.path.dirname(os.path.abspath(__file__))

def parse(path):
    ev = []
    for line in open(path, encoding='utf-8', errors='replace'):
        line = line.strip()
        if not line.startswith('[PSG_PROBE] event='):
            continue
        d = {}
        for k, v in re.findall(r'(\w+)=([^\s]+)', line):
            d[k] = v
        q = re.search(r'queue=(\S+)', line)
        qlist = []
        if q and q.group(1) not in ('empty', 'unavailable'):
            for item in q.group(1).split(','):
                if item == 'TRUNCATED':
                    d['truncated'] = '1'
                    continue
                t, _, bp = item.partition(':')
                qlist.append((t, bp))
        d['qlist'] = qlist
        ev.append(d)
    return ev

def moves(src, dst):
    """Minimal number of 'remove-at-position-k, append-at-tail' moves.
    target must equal [kept subsequence of src] + [moved elements]. Return (m, tail) or None."""
    n = len(src)
    if sorted(src) != sorted(dst):
        return None
    if src == dst:
        return (0, [])
    # longest prefix of dst that is a subsequence of src = kept part
    best = 0
    def rec(si, di, matched):
        nonlocal best
        if di == len(dst):
            best = max(best, matched)
            return
        for j in range(si, n):
            if src[j] == dst[di]:
                rec(j + 1, di + 1, matched + 1)
        best = max(best, matched)
    rec(0, 0, 0)
    return (n - best, dst[best:])

def analyze(name, path):
    ev = parse(path)
    print(f'=== {name}: {len(ev)} events ===')
    counts = {}
    for d in ev:
        key = (d.get('factory'), d.get('event'))
        counts[key] = counts.get(key, 0) + 1
    for k in sorted(counts):
        print('  count', k, counts[k])

    # 1) head == built_bp at every start_build_callback with a nonempty queue
    bad = 0
    for d in ev:
        if d['event'] == 'start_build_callback' and d['qlist']:
            if d['qlist'][0][1] != d.get('built_bp'):
                bad += 1
                print('  HEAD-MISMATCH', d.get('tick'), d.get('factory'), d['qlist'][0], d.get('built_bp'))
    print(f'  head==built_bp at starts: mismatches={bad}')

    # 2) transitions per factory
    per = {}
    for d in ev:
        per.setdefault(d['factory'], []).append(d)
    for f, lst in per.items():
        print(f'  -- factory {f} transitions --')
        for a, b in zip(lst, lst[1:]):
            if a['qlist'] is None or b['qlist'] is None:
                continue
            if a['qlist'] == b['qlist']:
                print(f"     t{a['tick']}->{b['tick']} {a['event'][:5]}->{b['event'][:5]}: unchanged n={len(a['qlist'])}")
                continue
            mv = moves(a['qlist'], b['qlist'])
            added = len(b['qlist']) != len(a['qlist'])
            desc = f'{mv[0]} move(s), tail={mv[1]}' if mv is not None else 'NON-DECOMPOSABLE'
            print(f"     t{a['tick']}->{b['tick']} {a['event'][:5]}->{b['event'][:5]}: n {len(a['qlist'])}->{len(b['qlist'])} "
                  f"{desc}{' SIZE-CHANGE(player?)' if added else ''}")

    # 3) roll-off gap: built tick -> next start tick on same factory
    for f, lst in per.items():
        gaps = []
        for a, b in zip(lst, lst[1:]):
            if a['event'] == 'unit_built_callback' and b['event'] == 'start_build_callback':
                gaps.append(int(b['tick']) - int(a['tick']))
        if gaps:
            print(f'  factory {f}: gaps built->next start: {gaps}')

for name in ('28257041', '28257059', '28257089'):
    analyze(name, os.path.join(BASE, f'game-{name}.probe.txt'))
    print()
