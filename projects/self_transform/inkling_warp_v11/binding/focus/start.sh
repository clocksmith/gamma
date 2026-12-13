set -eu -o pipefail
echo "[run-contract] run_name=iw11-focus pairs_input_spec=none resume_from=none resume_stage=none decode=binary eval_dataset_paths=focus/input.jsonl device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c focus/lock.sha256
source prepare.sh
test ! -e focus/trace.jsonl
test ! -e focus/margins.jsonl
nice -n 10 timeout 30m python3 -B -m focus.run_focus >focus/trace.jsonl
