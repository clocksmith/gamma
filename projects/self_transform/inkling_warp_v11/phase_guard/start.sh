#!/bin/bash
set -euo pipefail
export QUERY="$(cd ../iw11-query;pwd)" PYTHONDONTWRITEBYTECODE=1
test -s "$QUERY/primary/verdict.json"
cmp QUERY.sha256 "$QUERY/LOCK.sha256"
for name in LOCK QUERY CS INTEGER TRAIN;do sha256sum -c "$name.sha256">/dev/null;done
echo "[run-contract] run_name=iw11-guard pairs_input_spec=panels.json resume_from=$QUERY/runs resume_stage=completed_query_lora decode=binary eval_dataset_paths=panels.json,retain.json,guard/additional.json device=cpu schedule=closed_form runtime_mode=cpu sweep_mode=after_train"
source prepare.sh
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir observed
nice -n 10 timeout 75m python3 -B guard_probes.py >observed/progress.jsonl
python3 -B guard_judge.py observed "$QUERY" manifest.json retain.json guard/additional.json >observed/verdict.json
