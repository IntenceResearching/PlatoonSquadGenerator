#!/usr/bin/env bash
# Run the RR-estimates stress scenes on rts-core-engine (headless, flat out).
#
# Prerequisites (any one engine source):
#   RTS_ENGINE_BIN=/path/to/rts-core-engine       prebuilt release binary, or
#   RTS_ENGINE_DIR=/path/to/rts-core-engine       checkout built via cargo, or
#   cargo in PATH + a checkout in ../rts-core-engine (sibling of this repo)
# FAF data: the engine auto-finds the FAF client install; or point RTS_FA at a
# FAForever/fa checkout and RTS_GAME_DIR at a Forged Alliance install.
#
# Usage: ./run.sh [variant ...]     (default: all)
# Env:   RR_TICKS=3000  RR_SEED=1337
set -euo pipefail
cd "$(dirname "$0")"
HERE="$PWD"

python3 gen_rr_bench.py >/dev/null

ENGINE_CMD=()
if [ -n "${RTS_ENGINE_BIN:-}" ]; then
    ENGINE_CMD=("$RTS_ENGINE_BIN")
elif [ -n "${RTS_ENGINE_DIR:-}" ] && [ -f "${RTS_ENGINE_DIR}/Cargo.toml" ]; then
    ENGINE_CMD=(cargo run --release --quiet --manifest-path "$RTS_ENGINE_DIR/Cargo.toml" --)
elif command -v cargo >/dev/null 2>&1; then
    for cand in ../rts-core-engine ../../rts-core-engine /tmp/rts-core-engine; do
        if [ -f "$cand/Cargo.toml" ]; then
            ENGINE_CMD=(cargo run --release --quiet --manifest-path "$cand/Cargo.toml" --)
            break
        fi
    done
fi
if [ ${#ENGINE_CMD[@]} -eq 0 ]; then
    echo "error: no engine found. Set RTS_ENGINE_BIN=/path/to/binary (release download)" >&2
    echo "       or RTS_ENGINE_DIR=/path/to/checkout (built with cargo), or put a" >&2
    echo "       rts-core-engine checkout next to this repo with cargo in PATH." >&2
    exit 1
fi

EXTRA=()
[ -n "${RTS_FA:-}" ] && EXTRA+=(--fa "$RTS_FA")
[ -n "${RTS_GAME_DIR:-}" ] && EXTRA+=(--game-dir "$RTS_GAME_DIR")
TICKS="${RR_TICKS:-3000}"
SEED="${RR_SEED:-1337}"

VARIANTS=("$@")
if [ ${#VARIANTS[@]} -eq 0 ]; then
    VARIANTS=(rr_vanilla rr_compacted rebels_rest curve_1000 curve_2000 curve_3000 curve_6000)
fi

mkdir -p logs
for v in "${VARIANTS[@]}"; do
    echo "=== $v (ticks $TICKS) ==="
    "${ENGINE_CMD[@]}" --headless --no-ai --armies 0 --seed "$SEED" \
        --vault "$HERE/vault" \
        --map /maps/rr_bench/rr_bench_scenario.lua \
        --script "$HERE/scenes/$v.lua" \
        --ticks "$TICKS" --log "$HERE/logs/$v.log" "${EXTRA[@]}" \
        || echo "  !! engine exited nonzero for $v (see logs/$v.log)"
done

python3 parse_results.py logs
