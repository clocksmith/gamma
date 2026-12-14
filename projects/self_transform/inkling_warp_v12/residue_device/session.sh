#!/bin/bash
set -euo pipefail
umask 077
: "$DOPPLER_DIR" "$WEBGPU_DIR" "$CHECK_ROOT"
echo "[run-contract] run_name=iw12-residue-session pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for file in LOCK PUBLIC TRAIN LANGUAGE GENERATION HYBRID PRECISION SESSION;do sha256sum -c --quiet "$file.sha256";done
test ! -e bank/test.csv
test ! -e residue-device-run
python3 -B judge_precision.py precision-run .|cmp - precision-verdict.json
export VK_DRIVER_FILES=/usr/share/vulkan/icd.d/lvp_icd.json VK_ICD_FILENAMES=/usr/share/vulkan/icd.d/lvp_icd.json
export SMALL="$CHECK_ROOT/frozen.so" LP_NUM_THREADS=3
(
 cd "$CHECK_ROOT"
 sha256sum -c --quiet LOCK.sha256
 python3 -B judge_guard.py guard.jsonl|cmp - guard.json
 python3 -B build_shader.py
 gcc -O3 -std=c11 -Werror -Wall -Wextra -fPIC -shared -fsanitize=undefined -fsanitize-undefined-trap-on-error residue.c -o "$SMALL"
)
source prepare.sh
export PYTHONPATH="$CHECK_ROOT:$PWD"
PYTHON_BIN=$(command -v python3)
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
import residue_session,audit_residue
PY
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir residue-device-run
date -u
nice -n 10 timeout 30m "$PYTHON_BIN" -B -u residue_session.py --projection >residue-device-log.jsonl
"$PYTHON_BIN" -B grade_functions.py --score residue-device-run "$MODEL/tokenizer.json"
"$PYTHON_BIN" -B audit_residue.py residue-device-run . >residue-device-verdict.json
date -u
