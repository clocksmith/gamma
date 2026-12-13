#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
: "${CONTROL:?completed two-site study}"
: "${TESTED:?completed signed study}"
: "${CS:?completed paired study}"
test -s "$CS/verdict.json"
echo "[run-contract] run_name=iw11-query pairs_input_spec=panels.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=panels.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for name in LOCK CS INTEGER TRAIN;do sha256sum -c "$name.sha256";done
cmp CS.sha256 "$CS/LOCK.sha256"
cmp INTEGER.sha256 "$TESTED/LOCK.sha256"
cmp TRAIN.sha256 "$CONTROL/LOCK.sha256"
source prepare.sh
python3 -B decision_check.py "$CS/runs" "$CONTROL" "$TESTED" manifest.json retain.json|cmp - "$CS/verdict.json"
python3 -B batches.py "$MODEL/tokenizer.json" |cmp - layout.json
mkdir -p runs
for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    if [[ -s "runs/$g.receipt.json" ]];then
        python3 -B query_audit.py "$g" runs panels.json|cmp - "runs/$g.receipt.json"
        continue
    fi
    test ! -e "runs/$g"
    test ! -e "runs/$g.trace.jsonl"
    test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
    echo "launch $g" "$(date -u)"
    nice -n 10 timeout 60m python3 -B query_train.py "$g" >"runs/$g.trace.jsonl"
    python3 -B query_audit.py "$g" runs panels.json >"runs/$g.tmp"
    mv "runs/$g.tmp" "runs/$g.receipt.json"
    echo "recorded $g" "$(date -u)"
done
python3 -B query_score.py runs "$CONTROL" "$TESTED" "$CS" >verdict.json
