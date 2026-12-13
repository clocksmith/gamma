#!/bin/bash
set -euo pipefail
echo "[run-contract] run_name=iw10-ablation pairs_input_spec=none resume_from=none resume_stage=none decode=binary eval_dataset_paths=validation.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
test ! -e trace.jsonl
test ! -e ablation.jsonl
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
source prepare.sh
nice -n 10 timeout 20m python3 -B ablate.py >trace.jsonl
python3 -B score_joint.py validation.json predictions.jsonl ablation.jsonl >verdict.json
