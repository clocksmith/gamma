set -euo pipefail
echo "[run-contract] run_name=v10-archived-after-update pairs_input_spec=train.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=train.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c archive/lock.sha256
source prepare.sh
test ! -e archive/trace.jsonl
nice -n 10 timeout 12m python3 -B -m archive.rescore >archive/trace.jsonl
