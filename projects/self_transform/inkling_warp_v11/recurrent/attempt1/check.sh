set -euo pipefail
echo "[run-contract] run_name=iw11-graph-check pairs_input_spec=train.json:intake:0:2 resume_from=none resume_stage=none decode=binary eval_dataset_paths=train.json:intake:0:2 device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c recurrent/check.sha256
source prepare.sh
test ! -e recurrent/check.jsonl
nice -n 10 timeout 12m python3 -B -m recurrent.check >recurrent/check.jsonl
