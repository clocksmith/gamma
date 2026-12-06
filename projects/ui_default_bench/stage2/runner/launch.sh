#!/bin/bash
# Launches every Stage 2 chain: one round per repetition, the arms of a round
# side by side, with the arm that starts first rotating between rounds. A chain
# refused because the machine is busy is tried again. Any other stop is counted,
# and the script exits 2 if any chain ended without a result.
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
  local arm="$1" rep="$2" log="$LOGS/chain-$1-$2.log" status
  for try in $(seq 1 240); do
    node "$HERE/run.mjs" chain --arm "$arm" --rep "$rep" >>"$log" 2>&1
    status=$?
    if [ "$status" -eq 0 ] && tail -n 20 "$log" | grep -q 'chainBrokeAt'; then return 0; fi
    if [ "$status" -eq 3 ]; then sleep 60; continue; fi
    echo "$(date -u +%FT%TZ) chain $arm-$rep stopped with status $status; see $log"
    return 1
  done
  echo "$(date -u +%FT%TZ) chain $arm-$rep gave up waiting for a quiet machine"
  return 1
}

stopped=0
for rep in $(seq 1 "$reps"); do
  echo "$(date -u +%FT%TZ) round $rep"
  pids=()
  for i in "${!arms[@]}"; do
    arm="${arms[$(( (i + rep - 1) % ${#arms[@]} ))]}"
    run_chain "$arm" "$rep" &
    pids+=("$!")
    sleep 20
  done
  for pid in "${pids[@]}"; do wait "$pid" || stopped=$((stopped + 1)); done
  grep -h 'chainBrokeAt' "$LOGS"/chain-*-"$rep".log
done
echo "$(date -u +%FT%TZ) all rounds done; chains that stopped without a result: $stopped"
node "$HERE/run.mjs" plan
# A chain that did not end in a result is a harness fault, never a silent pass.
[ "$stopped" -eq 0 ] || exit 2
