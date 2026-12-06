#!/bin/bash
# Launches every Stage 2 chain: one round per repetition, the arms of a round
# side by side, with the arm that starts first rotating between rounds. A chain
# refused because the machine is busy is tried again; any other stop is left
# as it is for the operator to read.
#
#   bash stage2/runner/launch.sh v1 v2 r1
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
STATE="${STAGE2_STATE:-$HOME/.local/state/deco/ui-bench-stage2}"
LOGS="$STATE/logs"
mkdir -p "$LOGS"
arms=("$@")
reps="$(node -e "console.log(JSON.parse(require('fs').readFileSync('$HERE/../stage2.json','utf8')).chainsPerArm)")"

run_chain() {
  local arm="$1" rep="$2" log="$LOGS/chain-$1-$2.log"
  for try in $(seq 1 240); do
    node "$HERE/run.mjs" chain --arm "$arm" --rep "$rep" >>"$log" 2>&1
    if tail -n 20 "$log" | grep -q 'chainBrokeAt'; then return 0; fi
    if tail -n 20 "$log" | grep -q 'Machine too busy'; then sleep 60; continue; fi
    echo "$(date -u +%FT%TZ) chain $arm-$rep stopped; see $log"
    return 1
  done
  echo "$(date -u +%FT%TZ) chain $arm-$rep gave up waiting for a quiet machine"
  return 1
}

for rep in $(seq 1 "$reps"); do
  echo "$(date -u +%FT%TZ) round $rep"
  for i in "${!arms[@]}"; do
    arm="${arms[$(( (i + rep - 1) % ${#arms[@]} ))]}"
    run_chain "$arm" "$rep" &
    sleep 20
  done
  wait
  grep -h 'chainBrokeAt' "$LOGS"/chain-*-"$rep".log
done
echo "$(date -u +%FT%TZ) all rounds done"
node "$HERE/run.mjs" plan
