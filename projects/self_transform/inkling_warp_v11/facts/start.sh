set -euo pipefail
echo "[run-contract] run_name=iw11-fact-control pairs_input_spec=none resume_from=none resume_stage=none decode=binary eval_dataset_paths=facts/inputs.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c facts/lock.sha256
source prepare.sh
test ! -e facts/margins.jsonl
test ! -e facts/trace.jsonl
nice -n 10 timeout 45m python3 -B -m facts.infer >facts/trace.jsonl
