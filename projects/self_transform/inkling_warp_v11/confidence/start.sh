#!/bin/bash
set -euo pipefail
echo "[run-contract] run_name=iw11-confidence pairs_input_spec=none resume_from=none resume_stage=none decode=binary eval_dataset_paths=confidence/inputs.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c facts/lock.sha256
sha256sum -c confidence/lock.sha256
source prepare.sh
test ! -e confidence/trace.jsonl
test ! -e confidence/fit.jsonl
nice -n 10 timeout 45m python3 -B -m confidence.infer >confidence/trace.jsonl
(cd confidence; PYTHONPATH=.. python3 -B judge.py ../data.json fit.jsonl ../facts/margins.jsonl ../ceilings/bounds.json >verdict.json)
