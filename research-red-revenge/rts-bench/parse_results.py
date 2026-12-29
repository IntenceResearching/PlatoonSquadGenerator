#!/usr/bin/env python3
"""Parse rts-core-engine headless logs (`stage ms/tick:` every 1000 ticks)
into a comparison table. Windows before tick 2000 are the spawn+march phase
and are excluded; the measured window is tick>=2000 (battle joined).

Usage: python3 parse_results.py [logdir]   (default ./logs) -> RESULTS.md
"""
import glob
import os
import re
import sys

STAGE_RE = re.compile(r"stage ms/tick:\s*(.*)")
KV_RE = re.compile(r"([A-Za-z]+)=([0-9.]+)")
TICK_RE = re.compile(r"tick[= ](\d+)")
ENT_RE = re.compile(r"rr_est variant=\s*(\S+)\s+structures=\s*(\d+)\s+mobiles=\s*(\d+)")
ALIVE_RE = re.compile(r"mobiles alive (\d+)")


def parse_log(path):
    windows = []  # (end_tick, {stage: ms})
    entities = None
    alive_last = None
    idx = 0
    with open(path, errors="ignore") as f:
        for line in f:
            m = ENT_RE.search(line)
            if m:
                entities = (int(m.group(2)), int(m.group(3)))
            m = ALIVE_RE.search(line)
            if m:
                alive_last = int(m.group(1))
            m = STAGE_RE.search(line)
            if m:
                idx += 1
                tm = TICK_RE.search(line.split("stage ms/tick:")[0])
                end_tick = int(tm.group(1)) if tm else idx * 1000
                stages = {k: float(v) for k, v in KV_RE.findall(m.group(1).split("|")[0])}
                if stages:
                    windows.append((end_tick, stages))
    measured = [(t, s) for t, s in windows if t >= 2000] or windows
    if not measured:
        return None
    stage_names = sorted({k for _, s in measured for k in s},
                         key=lambda k: -sum(s.get(k, 0.0) for _, s in measured))
    mean = {k: sum(s.get(k, 0.0) for _, s in measured) / len(measured) for k in stage_names}
    total = sum(mean.values())
    n_struct, n_mob = entities if entities else (None, None)
    return dict(windows=len(measured), total_ms=total, mean=mean,
                entities=(n_struct + n_mob if n_struct is not None else None),
                alive=alive_last)


def main():
    logdir = sys.argv[1] if len(sys.argv) > 1 else "logs"
    rows = []
    for path in sorted(glob.glob(os.path.join(logdir, "*.log"))):
        name = os.path.splitext(os.path.basename(path))[0]
        r = parse_log(path)
        if r is None:
            print(f"{name}: no stage windows found (engine did not run?)")
            continue
        r["name"] = name
        rows.append(r)
    if not rows:
        print("no usable logs in", logdir)
        return
    rows.sort(key=lambda r: (r["entities"] or 0))

    lines = ["# RR estimates on rts-core-engine — measured windows (tick>=2000)",
             "", "ms/tick is sim wall time per 0.1s tick; realtime needs <=100 ms/tick.",
             "`ticks/s flat-out` = 1000/ms-per-tick. Ratios between variants on the",
             "same machine are the testable prediction (absolute FAF numbers differ:",
             "this engine is multicore fixed-point Rust, FAF is the 2007 binary).",
             "",
             "| variant | entities | mobiles alive (last) | ms/tick | ticks/s | % realtime |",
             "|---|---:|---:|---:|---:|---:|"]
    for r in rows:
        total = r["total_ms"]
        lines.append(
            f"| {r['name']} | {r['entities']} | {r['alive']} | {total:.2f} "
            f"| {1000.0/total:.1f} | {min(100.0, 10000.0/total):.0f}% |")
    lines += ["", "## Stage breakdown (mean ms/tick, measured windows)", "",
              "| variant | " + " | ".join(k for k in rows[0]["mean"]) + " |",
              "|---|" + "---:|" * len(rows[0]["mean"])]
    all_stages = list(rows[0]["mean"].keys())
    for r in rows:
        cells = " | ".join(f"{r['mean'].get(k, 0.0):.2f}" for k in all_stages)
        lines.append(f"| {r['name']} | {cells} |")
    out = "\n".join(lines) + "\n"
    print(out)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "RESULTS.md"), "w") as f:
        f.write(out)


if __name__ == "__main__":
    main()
