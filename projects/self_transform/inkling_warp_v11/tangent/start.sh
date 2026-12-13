#!/bin/bash
set -euo pipefail
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
: "${CS:?absolute path of the completed paired study}"
test -s "$CS/verdict.json"
cmp CS.sha256 "$CS/LOCK.sha256"
echo "[run-contract] run_name=iw11-score-projection pairs_input_spec=fitting.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=training-only device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for name in LOCK CS INTEGER TRAIN;do sha256sum -c "$name.sha256";done
source prepare.sh
mkdir -p traces
for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    test ! -e "traces/$g.jsonl"
    test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
    echo "launch $g" "$(date -u)"
    nice -n 10 timeout 30m python3 -B probe.py "$g" >"traces/$g.jsonl"
    python3 -B -c "import adjudicate as a; a.validate('$g',a.Path('traces/$g.jsonl'))"
    echo "recorded $g" "$(date -u)"
done
python3 -B adjudicate.py traces >verdict.json
