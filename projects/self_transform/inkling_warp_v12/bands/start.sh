#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-direct-session pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for f in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 INFERENCE.sha256 PRECISION.sha256 SPLIT.sha256 BAND.sha256;do sha256sum -c --quiet "$f";done
export OMP_DYNAMIC=false
source prepare.sh
export LIFT=$PWD/libband_gqa.so GEN_TOKENIZER=$MODEL/tokenizer.json DIRECT=$PWD/libdirect_band.so
export PYTHONPATH=$PWD/bands:$PWD/split_bits:$PWD/split_bits/src:$PWD/precision/residues:$PWD/precision:$PWD
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
gcc -O3 -std=c11 -I. -Ibands -shared -fPIC -Wall -Wextra -Werror -fsanitize=undefined -fsanitize-undefined-trap-on-error bands/direct.c -o "$DIRECT"
python3 -B - <<'PY'
import torch
from run import model,root,tokenizer
from directory import api
import band_forward,full_lora,incremental,peft_session
print(torch.__version__,torch.get_num_threads(),torch.cuda.is_available())
api()
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
PY
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --direct
python3 -B split_bits/audit_split.py split-run . |cmp - split-verdict.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir band-run
date -u
nice -n 10 timeout 45m python3 -B -u bands/band_forward.py --direct > band-log.jsonl
nice -n 15 python3 -B grade_functions.py --score band-run "$GEN_TOKENIZER"
python3 -B bands/judge_band.py band-run . >band-verdict.json
date -u
