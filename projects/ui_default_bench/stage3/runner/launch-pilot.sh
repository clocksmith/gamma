#!/usr/bin/env bash
# Runs the Stage 3 calibration pilot (1 matched v2/r2 pair per verified agent).
# Waits when host load per core exceeds maxLoadPerCoreAtLaunch; stops immediately
# on any unreconciled spend or provider cap block.
#
#   bash stage3/runner/launch-pilot.sh opus neon sol
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="${STAGE3_STATE:-$HOME/.local/state/deco/ui-bench-stage3}"
LOGS="$STATE/logs"
mkdir -p "$LOGS"
RETRY_SLEEP="${STAGE3_RETRY_SLEEP_SECONDS:-60}"
agents=("$@")
if [ "${#agents[@]}" -eq 0 ]; then agents=(opus neon sol); fi

run_chain() {
  local agent="$1" arm="$2" rep="$3" status
  local log="$LOGS/chain-${agent}-${arm}-${rep}.log"
  for try in $(seq 1 240); do
    node "$HERE/run.mjs" chain --agent "$agent" --arm "$arm" --rep "$rep" >>"$log" 2>&1
    status=$?
    if [ "$status" -eq 0 ] && tail -n 20 "$log" | grep -q 'chainOutcome'; then return 0; fi
    if [ "$status" -eq 3 ]; then sleep "$RETRY_SLEEP"; continue; fi
    echo "$(date -u +%FT%TZ) chain ${agent}-${arm}-${rep} stopped with status $status; see $log"
    return 1
  done
  echo "$(date -u +%FT%TZ) chain ${agent}-${arm}-${rep} gave up waiting for a quiet machine"
  return 1
}

stopped=0
for agent in "${agents[@]}"; do
  echo "$(date -u +%FT%TZ) pilot agent=$agent (paired v2 vs r2)"
  for arm in v2 r2; do
    run_chain "$agent" "$arm" 1 || stopped=$((stopped + 1))
  done
done

echo "$(date -u +%FT%TZ) pilot finished; chains stopped without result: $stopped"
node "$HERE/run.mjs" report
[ "$stopped" -eq 0 ] || exit 2
