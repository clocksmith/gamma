#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
echo "[run-contract] run_name=iw11-pt01 pairs_input_spec=pt_train.samples resume_from=none resume_stage=none decode=Viterbi eval_dataset_paths=PCG64-8085731 device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
bash synthetic_lock.sh | cmp - SYNTHETIC.sha256
test ! -e learned
source setup.sh
python3 -B test_path.py
python3 -u -B pt_train.py learned
python3 -B pt_check.py learned |tee synthetic.json
