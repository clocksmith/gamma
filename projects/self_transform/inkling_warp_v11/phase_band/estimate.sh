#!/bin/bash
set -euo pipefail
test ! -e generated.json
bash generated_lock.sh|cmp - GENERATED.sha256
source setup.sh
echo "[run-contract] run_name=iw11-phase-band-estimate pairs_input_spec=GENERATED.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=estimate_band.py device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
nice -n 10 python3 -B test_band.py
nice -n 10 python3 -B estimate_band.py
