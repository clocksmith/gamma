#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
echo "[run-contract] run_name=iw11-signed pairs_input_spec=panels.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=panels.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
sha256sum -c LOCK.sha256
sha256sum -c TRAIN.sha256
source prepare.sh
test -e reference/verdict.json
(cd reference;sha256sum -c MATCH.sha256)
python3 -B score_duel.py manifest.json reference/fits.jsonl reference/results.jsonl|cmp - reference/verdict.json
python3 -B batches.py "$MODEL/tokenizer.json" |cmp - layout.json
python3 -B fixture.py |cmp - fixture.json
mkdir -p runs
function require_inkling_headroom() {
    test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
}
for size in 512 1024 2048;do
    for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
        key="$g-$size"
        if [[ -e "runs/$key.receipt.json" ]];then
            python3 -B check_integer.py "$g" "$size" |cmp - "runs/$key.receipt.json"
            continue
        fi
        test ! -e "runs/$key"
        test ! -e "runs/$key.trace.jsonl"
        require_inkling_headroom
        echo "launch $key" "$(date -u)"
        nice -n 10 timeout 150m python3 -B experiment.py "$g" "$size" >"runs/$key.trace.jsonl"
        python3 -B check_integer.py "$g" "$size" >"runs/$key.tmp"
        mv "runs/$key.tmp" "runs/$key.receipt.json"
        echo "recorded $key" "$(date -u)"
    done
    if [[ $size == 512 ]];then
        if [[ ! -e runs/stack.trace.jsonl ]];then
            require_inkling_headroom
            nice -n 10 timeout 12m python3 -B experiment.py stack >runs/stack.trace.jsonl
        fi
        python3 -B check_integer.py stack
    fi
done
python3 -B check_integer.py all runs . reference >ledger.json
python3 -B score_signed.py manifest.json reference/fits.jsonl reference/results.jsonl predictions.jsonl retention.jsonl >verdict.json
