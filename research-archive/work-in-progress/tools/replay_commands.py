#!/usr/bin/env python3
"""Print a narrow, sanitized replay command timeline; does not simulate FAF.

Install tools/requirements.txt. Only selected factory IDs and explicitly named
callbacks are displayed; chat, player names, coordinates and other arguments
are intentionally omitted. The parsed values are input commands, not proof of
how the engine executed them. Replay parser version/semantics are external.
"""
import argparse
from pathlib import Path
from fafreplay import Parser, commands, extract_scfa


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('replay', type=Path)
    cli.add_argument('--units', type=int, nargs='+', required=True)
    cli.add_argument('--start', type=int, default=0)
    cli.add_argument('--end', type=int, default=2**31 - 1)
    args = cli.parse_args()
    with args.replay.open('rb') as replay:
        payload = extract_scfa(replay)
    selected = [getattr(commands, n) for n in commands.NAMES if hasattr(commands, n)]
    parsed = Parser(commands=selected, save_commands=True).parse(payload)
    tick = 0
    totals = {}
    targets = set(args.units)
    for cmd in parsed['body']['commands']:
        name = cmd['name']
        if name == 'Advance':
            tick += cmd['ticks']
            continue
        if not args.start <= tick <= args.end:
            continue
        totals[name] = totals.get(name, 0) + 1
        if name == 'LuaSimCallback' and cmd['func'] in {
            'PlatoonProbeStart', 'PlatoonProbeSnapshot', 'PlatoonProbeStop', 'ValidateAssist'
        }:
            print(tick, name, cmd['func'], 'selection=', cmd.get('selection'))
        elif name in ('IssueCommand', 'IssueFactoryCommand') and targets.intersection(cmd.get('entity_ids', [])):
            target = cmd.get('target')
            target_id = target.get('id') if isinstance(target, dict) else None
            print(tick, name, 'units=', cmd.get('entity_ids'), 'id=', cmd.get('id'),
                  'type=', cmd.get('type'), 'blueprint=', cmd.get('blueprint'), 'target_id=', target_id)
        elif name == 'ProcessInfoPair' and cmd.get('unit') in targets and cmd.get('arg1') in ('SetPaused', 'SetRepeatQueue'):
            print(tick, name, 'unit=', cmd.get('unit'), cmd.get('arg1'), cmd.get('arg2'))
        elif name in ('IncreaseCommandCount', 'DecreaseCommandCount', 'RemoveCommandFromQueue', 'SetCommandTarget', 'SetCommandType', 'SetCommandCells'):
            # Print event type, not unverified structure or user-supplied data.
            print(tick, name, '(details omitted; inspect manually)')
    print('command_counts=', dict(sorted(totals.items())))
    print('replay_end_tick=', parsed['body']['sim']['tick'])
    print('NOTE: This is a filtered command stream, not a sim execution trace.')


if __name__ == '__main__':
    main()
