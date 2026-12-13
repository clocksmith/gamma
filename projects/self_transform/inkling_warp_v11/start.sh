set -euo pipefail
echo "[run-contract] run_name=iw11-enrollment pairs_input_spec=data.json:fit resume_from=none resume_stage=none decode=binary eval_dataset_paths=data.json:val device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
source prepare.sh
test ! -e margins.jsonl
test ! -e trace.jsonl
nice -n 10 timeout 65m python3 -B screen.py >trace.jsonl
