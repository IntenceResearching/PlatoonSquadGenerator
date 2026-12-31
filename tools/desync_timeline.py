#!/usr/bin/env python3
"""Desync triage for FAF game logs (and optionally the .fafreplay of the game).

Usage:
    python3 tools/desync_timeline.py game_A.log game_B.log [game_C.log ...]
    python3 tools/desync_timeline.py --replay 28347755.fafreplay game_A.log game_B.log

What it prints, without any interpretation:

1. per log: client/game version, the ``Active game mods for blueprint loading``
   order, the first ``Checksum for beat N mismatched`` line and the number of
   mismatches per peer;
2. whether the sim-mod set, the sim-mod order and the set of sim-side hooks
   (``Hooked /lua/... with /mods/...``) are the same in every log;
3. the match/mismatch runs of checksum beats (every 50 beats) as seen by the
   first log; a run of matches between two mismatches is only meaningful when
   the sim was not paused, which the replay section can tell;
4. the first difference between the sim-side ``[PSG_*]`` lines of every pair of
   logs (``[PSG_PERF]`` and ``[PSG_PLAYTEST_UI]`` are client-local and skipped),
   and the first reorder of Supreme Commander Domain lines, both with the
   closest preceding PSG ``tick=``;
5. with ``--replay`` (needs ``pip install faf-replay-parser``): pause/resume
   commands, every ``VerifyChecksum`` around the first mismatch with the odd
   client, and every player command between the last matching and the first
   mismatching checksum (TeamMouse ``OnPlayerQuery`` and PSG ``focus`` /
   ``native_route_observe`` callbacks are skipped as noise).

FAF hashes, per checksum beat, every army's economy, the entities that moved
(ID, health, position, orientation, velocity) and the RNG state; beat 0 also
covers the blueprint values (FAForever/fa, agents/system.md). The exact field
that differs is only visible with the engine's ``/synclog <folder>`` command
line option, which this script cannot replace.
"""
import argparse
import collections
import difflib
import os
import re
import sys

MISMATCH = re.compile(r'Checksum for beat (\d+) mismatched: ([0-9a-f]+) \(sim\) != ([0-9a-f]+) \(([^)]*)\)')
DESYNC = re.compile(r'Desync at beat (\d+) tick ([0-9.]+)')
TICK = re.compile(r'\btick=(\d+)\b')
HOOK = re.compile(r'Hooked (/\S+) with /mods/([^/]+)/')
MODLINE = re.compile(r'^info:\s+"([^"]+)"\s+v(\S+)\s+\(([^)]+)\)')
GAMETIME = re.compile(r'Game time: (\d\d:\d\d:\d\d)')
SIM_PREFIX = ('info: [PSG_', 'warning: [PSG_')
LOCAL_PSG = ('[PSG_PERF]', '[PSG_PLAYTEST_UI]')
UI_PATHS = ('/lua/ui/', '/keymap/', '/skins/', '%USER%', '/loc/', '/lua/maui/', 'uiutil')
SCD_LOCAL = ('view mode is now', 'draw mode', 'rectangle request', 'activity mode',
             'domain mode', 'delete mode', 'by MacJoystick')


def read_lines(path):
    with open(path, encoding='utf-8', errors='replace') as handle:
        return [line.rstrip('\r\n') for line in handle]


class Log:
    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)
        self.lines = read_lines(path)
        self.client_version = self.game_version = None
        self.mods = []            # (name, version, uid) in blueprint-loading order
        self.hooks = set()        # (path, mod folder) for sim-side hooks
        self.mismatches = []      # (lineno, beat, mine, theirs, peer)
        self.desyncs = []         # (lineno, beat, seconds)
        self.psg = []             # (lineno, tick, text) sim-side PSG lines
        self.scd = []             # (lineno, tick, text) Supreme Commander Domain sim lines
        self.last_game_time = None
        self._scan()

    def _scan(self):
        in_mods = False
        tick = 0
        for index, line in enumerate(self.lines, 1):
            if line.startswith('info: Client version:'):
                self.client_version = line.split(':', 2)[2].strip()
            elif line.startswith('info: Game version:'):
                self.game_version = line.split(':', 2)[2].strip()
            elif 'Active game mods for blueprint loading' in line:
                in_mods = True
                continue
            if in_mods:
                found = MODLINE.match(line)
                if found:
                    self.mods.append(found.groups())
                    continue
                in_mods = False
            hook = HOOK.search(line)
            if hook and not any(part in hook.group(1) for part in UI_PATHS):
                self.hooks.add((hook.group(1).lower(), hook.group(2)))
            found = MISMATCH.search(line)
            if found:
                beat, mine, theirs, peer = found.groups()
                self.mismatches.append((index, int(beat), mine, theirs, peer))
            found = DESYNC.search(line)
            if found:
                self.desyncs.append((index, int(found.group(1)), float(found.group(2))))
            found = GAMETIME.search(line)
            if found:
                self.last_game_time = found.group(1)
            has_tick = TICK.search(line)
            local = any(tag in line for tag in LOCAL_PSG)
            if has_tick and not local:
                tick = int(has_tick.group(1))
            if line.startswith(SIM_PREFIX) and not local:
                self.psg.append((index, tick, line.split(' ', 1)[1]))
            if 'Supreme Commander Domain' in line and not any(tag in line for tag in SCD_LOCAL):
                self.scd.append((index, tick, line.split('Supreme Commander Domain', 1)[1].strip()))

    def first_mismatch(self):
        return self.mismatches[0] if self.mismatches else None

    def mismatch_beats(self):
        return sorted(set(item[1] for item in self.mismatches))


def print_header(logs):
    print('=' * 78)
    print('1. Logs')
    for log in logs:
        print(f'- {log.name}: client {log.client_version}, game {log.game_version}, '
              f'last game time {log.last_game_time}, {len(log.lines)} lines')
        first = log.first_mismatch()
        if first:
            lineno, beat, mine, theirs, peer = first
            print(f'  first mismatch: line {lineno}, beat {beat}, own {mine[:8]}… vs {theirs[:8]}… ({peer})')
            per_peer = collections.Counter(item[4] for item in log.mismatches)
            print('  mismatches per peer: ' + ', '.join(f'{peer} {count}' for peer, count in per_peer.items()))
        else:
            print('  no checksum mismatch in this log')
        if log.desyncs:
            lineno, beat, seconds = log.desyncs[0]
            print(f'  first "Desync at beat": line {lineno}, beat {beat}, game second {seconds:.1f}')
        print('  sim mods (blueprint loading order):')
        for name, version, uid in log.mods:
            print(f'    {name} v{version} ({uid})')


def print_mod_comparison(logs):
    print('=' * 78)
    print('2. Sim mods and sim-side hooks')
    uid_sets = [set(uid for _, _, uid in log.mods) for log in logs]
    print('- same sim-mod set in every log: ' + ('yes' if all(s == uid_sets[0] for s in uid_sets) else 'NO'))
    orders = [[uid for _, _, uid in log.mods] for log in logs]
    print('- same sim-mod order in every log: ' + ('yes' if all(o == orders[0] for o in orders) else 'NO'))
    if not all(o == orders[0] for o in orders):
        for log, order in zip(logs, orders):
            print(f'    {log.name}: ' + ' > '.join(order))
    hooks = [log.hooks for log in logs]
    print('- same sim-side hook set in every log: ' + ('yes' if all(h == hooks[0] for h in hooks) else 'NO'))
    if not all(h == hooks[0] for h in hooks):
        union = set().union(*hooks)
        for item in sorted(union):
            missing = [log.name for log, h in zip(logs, hooks) if item not in h]
            if missing:
                print(f'    {item[0]} <- {item[1]} missing in: {", ".join(missing)}')
    shared = collections.defaultdict(list)
    for path, mod in sorted(hooks[0]):
        shared[path].append(mod)
    multi = {path: mods for path, mods in shared.items() if len(mods) > 1}
    if multi:
        print('- sim files hooked by several mods (order of application follows the mod order):')
        for path, mods in sorted(multi.items()):
            print(f'    {path}: {", ".join(mods)}')


def print_runs(log, period=50, limit_beats=None):
    print('=' * 78)
    print(f'3. Checksum runs seen by {log.name} (X = mismatch, . = match, {period} beats per checksum)')
    beats = log.mismatch_beats()
    if not beats:
        print('- nothing to show')
        return
    first, last = beats[0], beats[-1]
    if limit_beats:
        last = min(last, first + limit_beats)
    bad = set(beats)
    runs = []
    for beat in range(first, last + 1, period):
        state = 'X' if beat in bad else '.'
        if runs and runs[-1][0] == state:
            runs[-1][2] = beat
        else:
            runs.append([state, beat, beat])
    for state, start, end in runs:
        count = (end - start) // period + 1
        print(f'  {state} beats {start}-{end} ({count})')
    print('  A "." run right after the first mismatch can be the pause of the desync dialog;'
          ' check the replay section before reading it as a re-convergence.')


def first_difference(a, b):
    """First opcode of a SequenceMatcher over two lists of (lineno, tick, text)."""
    xs = [item[2] for item in a]
    ys = [item[2] for item in b]
    matcher = difflib.SequenceMatcher(None, xs, ys, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag != 'equal':
            return tag, i1, i2, j1, j2
    return None


def print_line_divergence(logs):
    print('=' * 78)
    print('4. First difference of sim-side lines between logs')
    for i in range(len(logs)):
        for j in range(i + 1, len(logs)):
            a, b = logs[i], logs[j]
            print(f'- {a.name} vs {b.name}')
            found = first_difference(a.psg, b.psg)
            if found is None:
                print(f'    PSG sim lines: identical ({len(a.psg)} vs {len(b.psg)} lines)')
            else:
                tag, i1, i2, j1, j2 = found
                la = a.psg[i1] if i1 < len(a.psg) else a.psg[-1]
                lb = b.psg[j1] if j1 < len(b.psg) else b.psg[-1]
                print(f'    PSG sim lines: {len(a.psg)} vs {len(b.psg)}, first {tag} at '
                      f'{a.name} line {la[0]} (tick {la[1]}) / {b.name} line {lb[0]} (tick {lb[1]})')
                for item in a.psg[i1:i2][:2]:
                    print(f'      {a.name}: {item[2][:150]}')
                for item in b.psg[j1:j2][:2]:
                    print(f'      {b.name}: {item[2][:150]}')
            found = first_difference(a.scd, b.scd)
            if found is None:
                print(f'    SCD sim lines: identical ({len(a.scd)} vs {len(b.scd)} lines)')
            else:
                tag, i1, i2, j1, j2 = found
                la = a.scd[i1] if i1 < len(a.scd) else a.scd[-1]
                lb = b.scd[j1] if j1 < len(b.scd) else b.scd[-1]
                print(f'    SCD sim lines: {len(a.scd)} vs {len(b.scd)}, first {tag} at '
                      f'{a.name} line {la[0]} (tick {la[1]}) / {b.name} line {lb[0]} (tick {lb[1]})')
                for item in a.scd[i1:i2][:3]:
                    print(f'      {a.name}: {item[2][:150]}')
                for item in b.scd[j1:j2][:3]:
                    print(f'      {b.name}: {item[2][:150]}')
                reorders = count_reorders(a.scd, b.scd)
                print(f'    SCD lines present in both but in a different order: {reorders}'
                      ' (a machine-dependent iteration order; harmless by itself)')


def count_reorders(a, b):
    xs = [item[2] for item in a]
    ys = [item[2] for item in b]
    matcher = difflib.SequenceMatcher(None, xs, ys, autojunk=False)
    removed = collections.Counter()
    added = collections.Counter()
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag in ('replace', 'delete'):
            removed.update(xs[i1:i2])
        if tag in ('replace', 'insert'):
            added.update(ys[j1:j2])
    return sum((removed & added).values())


def load_replay(path):
    try:
        from fafreplay import Parser, commands, extract_scfa
    except ImportError:
        print('  faf-replay-parser is not installed: pip install faf-replay-parser')
        return None
    with open(path, 'rb') as handle:
        if path.endswith('.scfareplay'):
            data = handle.read()
        else:
            data = extract_scfa(handle)
    wanted = [commands.Advance, commands.VerifyChecksum, commands.LuaSimCallback,
              commands.SetCommandSource, commands.IssueCommand, commands.IssueFactoryCommand,
              commands.RequestPause, commands.Resume, commands.EndGame]
    parser = Parser(commands=wanted, save_commands=True, limit=None, stop_on_desync=False)
    return parser.parse(data)


def short(value, width=120):
    text = repr(value)
    return text if len(text) <= width else text[:width] + '…'


# UnitCommandType of the engine as the FAF replay parser exposes it.
COMMAND_TYPES = {0: 'None', 1: 'Stop', 2: 'Move', 4: 'FormMove', 7: 'BuildFactory', 8: 'BuildMobile',
                 9: 'BuildAssist', 10: 'Attack', 11: 'FormAttack', 15: 'Guard', 16: 'Patrol',
                 18: 'FormPatrol', 19: 'Reclaim', 20: 'Repair', 21: 'Capture', 27: 'Upgrade',
                 28: 'Script', 34: 'OverCharge', 35: 'AggressiveMove', 36: 'FormAggressiveMove'}


def command_type(value):
    return f'{value}={COMMAND_TYPES[value]}' if value in COMMAND_TYPES else str(value)


def print_replay(path, noise_funcs, noise_actions):
    print('=' * 78)
    print(f'5. Replay {os.path.basename(path)}')
    parsed = load_replay(path)
    if parsed is None:
        return
    header = parsed['header']
    armies = header.get('armies') or {}
    names = {}
    for key, army in (armies.items() if isinstance(armies, dict) else enumerate(armies)):
        if isinstance(army, dict) and army.get('Human'):
            name = army.get('PlayerName')
            names[key] = name.decode() if isinstance(name, bytes) else str(name)
    print('- command sources (replay index: player): ' + ', '.join(f'{k}: {v}' for k, v in sorted(names.items())))
    beat = 0
    source = None
    checksums = collections.defaultdict(dict)
    checksum_beat = {}
    pauses = []
    timeline = []   # (beat, source, command)
    for command in parsed['body']['commands']:
        kind = command['name']
        if kind == 'Advance':
            beat += command['ticks']
            continue
        if kind == 'SetCommandSource':
            source = command['id']
            continue
        if kind == 'VerifyChecksum':
            checksums[command['tick']][source] = command['digest'].hex()
            checksum_beat.setdefault(command['tick'], beat)
        elif kind in ('RequestPause', 'Resume', 'EndGame'):
            pauses.append((beat, source, kind))
        timeline.append((beat, source, command))
    print('- pause/resume commands (beat, source, command): ' + ', '.join(f'{b}:{s}:{k}' for b, s, k in pauses))
    print('  Beats keep counting while the game is paused; identical digests on consecutive'
          ' beats mean a frozen sim, not a re-convergence.')
    ordered = sorted(checksums)
    expected = len(names) or max(len(v) for v in checksums.values())
    seen_odd = set()
    windows = []
    for key in ordered:
        values = checksums[key]
        if len(values) < 2 or len(set(values.values())) == 1:
            continue
        counts = collections.Counter(values.values())
        odd = tuple(sorted(s for s, v in values.items() if counts[v] == 1 and len(values) >= 3))
        if odd not in seen_odd:
            seen_odd.add(odd)
            windows.append((key, odd))
    if not windows:
        print('- every VerifyChecksum agrees')
        return
    for first, odd in windows:
        label = ', '.join(f'{s} ({names.get(s, "?")})' for s in odd) if odd else 'no single odd source'
        print(f'- first checksum where the odd source is {label}: beat {first}')
        print('  beat  | digest per source (first 8 hex) | odd source')
        for key in ordered:
            if key < first - 150 or key > first + 150:
                continue
            values = checksums[key]
            counts = collections.Counter(values.values())
            odd_here = [s for s, v in values.items() if counts[v] == 1 and len(values) >= 3]
            marker = 'match' if len(set(values.values())) == 1 and len(values) >= expected else 'MISMATCH'
            cells = ' '.join(f'{s}:{v[:8]}' for s, v in sorted(values.items()))
            odd_text = f'odd={",".join(str(s) for s in odd_here)}' if odd_here and marker == 'MISMATCH' else ''
            print(f'  {key:6} | {cells} | {marker} {odd_text}')
        previous = max((k for k in ordered if k < first), default=first - 50)
        print(f'  player commands between checksum {previous} and {first} (noise skipped;'
              f' "tick" inside PSG orderHint is the sender\'s own game tick):')
        for b, s, command in timeline:
            if b < checksum_beat.get(previous, previous) or b > checksum_beat.get(first, first):
                continue
            kind = command['name']
            if kind == 'LuaSimCallback':
                func = command['func']
                if func in noise_funcs:
                    continue
                args = command['args']
                action = args.get('action') if isinstance(args, dict) else None
                if isinstance(action, bytes):
                    action = action.decode(errors='replace')
                if action in noise_actions:
                    continue
                print(f'    {b} src {s} ({names.get(s, "?")}) {func} {action or ""} {short(args)}')
            elif kind in ('IssueCommand', 'IssueFactoryCommand'):
                print(f'    {b} src {s} ({names.get(s, "?")}) {kind} type={command_type(command.get("type"))} '
                      f'units={command.get("entity_ids")} bp={command.get("blueprint")!r} target={short(command.get("target"), 80)}')
            elif kind == 'VerifyChecksum':
                print(f'    {b} src {s} VerifyChecksum {command["tick"]} {command["digest"].hex()[:8]}')
            else:
                print(f'    {b} src {s} {kind}')


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('logs', nargs='+', help='game_*.log files of the same game, one per client')
    parser.add_argument('--replay', help='.fafreplay or .scfareplay of the game (optional)')
    parser.add_argument('--runs-limit', type=int, default=6000,
                        help='how many beats after the first mismatch to show in section 3 (default 6000)')
    args = parser.parse_args(argv)
    logs = [Log(path) for path in args.logs]
    print_header(logs)
    if len(logs) > 1:
        print_mod_comparison(logs)
    print_runs(logs[0], limit_beats=args.runs_limit)
    if len(logs) > 1:
        print_line_divergence(logs)
    if args.replay:
        print_replay(args.replay, noise_funcs={'OnPlayerQuery', 'SharePaintingBrushStroke'},
                     noise_actions={'focus', 'native_route_observe'})
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
