#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-individual-lora pairs_input_spec=panels.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=panels.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
source prepare.sh
python3 -B batches.py "$MODEL/tokenizer.json" |cmp - layout.json
mkdir -p runs
for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    if [[ -e "runs/$g.receipt.json" ]];then
        python3 -B check_control.py "$g" |cmp - "runs/$g.receipt.json"
        continue
    fi
    test ! -e "runs/$g"
    test ! -e "runs/$g.trace.jsonl"
    test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
    echo "launch $g" "$(date -u)"
    nice -n 10 timeout 180m python3 -B train.py "$g" >"runs/$g.trace.jsonl"
    python3 -B check_control.py "$g" >"runs/$g.tmp"
    mv "runs/$g.tmp" "runs/$g.receipt.json"
    echo "recorded $g" "$(date -u)"
done
python3 -B collect.py runs .
python3 -B score_duel.py manifest.json fits.jsonl results.jsonl >verdict.json
