#!/bin/bash
set -euo pipefail
umask 077
echo "[run-contract] run_name=iw12-split-bits pairs_input_spec=functions.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=functions.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
test ! -e bank/test.csv
for f in LOCK.sha256 PUBLIC.sha256 TRAIN.sha256 LANGUAGE.sha256 GENERATION.sha256 INFERENCE.sha256 PRECISION.sha256 SPLIT.sha256;do sha256sum -c --quiet "$f";done
export OMP_DYNAMIC=false
source prepare.sh
PYTHON_BIN=$(command -v python3)
export LIFT=$PWD/libsplit_gqa.so GEN_TOKENIZER=$MODEL/tokenizer.json
export PYTHONPATH=$PWD/split_bits:$PWD/split_bits/src:$PWD/precision/residues:$PWD/precision:$PWD
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o "$LIFT"
IMAGES=$(mktemp -d)
export IMAGES
trap 'for f in "$IMAGES"/{prior.so,total.c,more.c,s23.so,s16.so,s9.so,b3.so,b7.so};do if test -f "$f";then unlink "$f";fi;done;rmdir "$IMAGES"' EXIT
bash split_bits/compile.sh "$IMAGES"
gcc -O3 -std=c11 -I. -shared -fPIC -Wall -Wextra -Werror -fsanitize=undefined -fsanitize-undefined-trap-on-error precision/residues/residue.c -o "$IMAGES/prior.so"
"$PYTHON_BIN" -B - <<'PY'
import torch,transformers,sys
print(sys.executable,torch.__version__,transformers.__version__,torch.cuda.is_available(),torch.cuda.device_count(),'DEVICE=cpu')
from run import model,root,tokenizer
import split_forward,full_lora,incremental,peft_session
from audit_split import prereq
from pathlib import Path
prereq(Path('split_bits'))
for cls in (incremental.wire(model),peft_session.install(model)):full_lora.install(model,cls)
PY
nice -n 15 "$PYTHON_BIN" -B split_bits/split_check.py --trials |cmp - split_bits/trials.json
if test "$#" = 1 && test "$1" = --checks;then exit 0;fi
test "$#" = 1 && test "$1" = --compare
"$PYTHON_BIN" -B judge_precision.py precision-run . |cmp - precision-verdict.json
test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
mkdir split-run
date -u
nice -n 10 timeout 110m "$PYTHON_BIN" -B -u split_bits/split_forward.py --compare > split-log.jsonl
nice -n 15 "$PYTHON_BIN" -B grade_functions.py --score split-run "$GEN_TOKENIZER"
"$PYTHON_BIN" -B split_bits/audit_split.py split-run . >split-verdict.json
date -u
