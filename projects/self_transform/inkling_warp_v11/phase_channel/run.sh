#!/bin/bash
set -euo pipefail
test ! -e trial.json
test ! -e frozen.json
bash lock.sh |cmp - LOCK.sha256
source setup.sh
echo "[run-contract] run_name=iw11-phase-channel pairs_input_spec=LOCK.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=learn.py device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
nice -n 10 python3 -B limits.py |cmp - limits.json
nice -n 10 python3 -B check_bound.py
nice -n 10 python3 -B test_turn.py
nice -n 10 python3 -B -u learn.py
nice -n 10 python3 -B reference.py
