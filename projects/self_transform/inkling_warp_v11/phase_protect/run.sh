#!/bin/bash
set -euo pipefail
test ! -e structures.json
test ! -e rates.json
bash lock.sh|cmp - LOCK.sha256
source setup.sh
echo "[run-contract] run_name=iw11-phase-protect pairs_input_spec=LOCK.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=graphs.py device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
nice -n 10 python3 -B test_graph.py
nice -n 10 python3 -B -u choose_graph.py
