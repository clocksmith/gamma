#!/bin/bash
set -euo pipefail
: "${CONTROL:?absolute path to current output controls}"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-recurrent-query pairs_input_spec=panels.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=panels.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c TRAIN.sha256
cmp TRAIN.sha256 "$CONTROL/LOCK.sha256"
source prepare.sh
python3 -B batches.py "$MODEL/tokenizer.json" |cmp - layout.json
mkdir -p reference runs
for g in "$@";do
    case "$g" in
        solo-S2|binding-S2|solo-S4|binding-S4|binding-S1) ;;
        *) exit 2 ;;
    esac
    trace=$g.trace.jsonl
    meta=$g.receipt.json
    python3 -B -c 'import json,sys,check_control
from pathlib import Path
print(json.dumps(check_control.check(sys.argv[1],Path(sys.argv[2])/"runs"),indent=2,allow_nan=False))' "$g" "$CONTROL" |cmp - "$CONTROL/runs/$meta"
    if [[ ! -f reference/$meta ]];then
        cp -R "$CONTROL/runs/$g" "$CONTROL/runs/$trace" "$CONTROL/runs/$meta" reference/
    fi
    diff -r "reference/$g" "$CONTROL/runs/$g"
    cmp "reference/$trace" "$CONTROL/runs/$trace"
    cmp "reference/$meta" "$CONTROL/runs/$meta"
    if [[ "$(python3 -B -c 'import json,sys;print(json.load(open(sys.argv[1]))["arms"]["svd_lora"]["ordered"])' "reference/$meta")" -ge 22 ]];then
        echo "ineligible $g"
        continue
    fi
    if [[ ! -f runs/$meta ]];then
        test ! -e "runs/$g"
        test ! -e "runs/$trace"
        test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
        echo "launch $g" "$(date -u)"
        nice -n 10 timeout 120m python3 -B q17_train.py "$g" >"runs/$trace"
        python3 -B q17_score.py "$g" runs reference . >"runs/$g.tmp"
        mv "runs/$g.tmp" "runs/$meta"
        echo "recorded $g" "$(date -u)"
    fi
    python3 -B q17_score.py "$g" runs reference . |cmp - "runs/$meta"
done
