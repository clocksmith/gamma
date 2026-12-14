#!/bin/bash
set -euo pipefail
echo "[run-contract] run_name=iw11-permit pairs_input_spec=data.json:fit resume_from=none resume_stage=none decode=binary eval_dataset_paths=data.json:val device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
source prepare.sh
python3 -B make.py |cmp - data.json
python3 -B certify.py |cmp - geometry.json
python3 -B test_permit.py
python3 -B permit.py layout "$MODEL/tokenizer.json" |cmp - layout.json
test ! -e text.jsonl
test ! -e margins.jsonl
test ! -e trace.jsonl
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
python3 -B permit.py text >text.jsonl
nice -n 10 timeout 35m python3 -B permit.py run >trace.jsonl
python3 -B count.py >verdict.json
