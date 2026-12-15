#!/bin/bash
# Reproduce the numerical procedure without deliberately interrupting it.
set -euo pipefail
umask 077
test ! -e slot-ranks && test ! -e call-log.jsonl || exit 2
bash slot_calls/rank.sh --checks
echo "[run-contract] run_name=iw12-32-calls-replay pairs_input_spec=slot_calls/slot-inputs.json:fit resume_from=none resume_stage=none decode=greedy eval_dataset_paths=slot_calls/slot-inputs.json:dev,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c --quiet slot_calls/RESTART.sha256
source prepare.sh
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
export LIFT=$PWD/libdeskrank.so
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
python3 -B slot_calls/resume_evaluation.py "$work/cache"
export PYTHONPATH=$work/cache:$PWD/slot_calls:$PWD
python3 -P -B - <<'PY'
from run import tokenizer,Paths
import fit_calls,stream12
data,plan=fit_calls.permitted(tokenizer)
prepared,_=fit_calls.prompts(tokenizer,data)
for group,batches in plan['requests'].items():
    for rec in batches:
        seqs=[prepared[group][k] for k in rec['keys']]
        stream12.Shared(Paths(seqs),seqs,fit_calls.LIMIT)
PY
mkdir slot-ranks
nice -n 10 timeout 11h python3 -P -B -u slot_calls/fit_calls.py --ranks >call-log.jsonl
