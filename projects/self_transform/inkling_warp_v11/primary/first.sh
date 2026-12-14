#!/bin/bash
# Same frozen per-group launches. Only the two secondary sizes move later.
set -euo pipefail
: "${CONTROL:?absolute path of the completed recurrent study}"
export CUDA_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' OMP_NUM_THREADS=6 MKL_NUM_THREADS=6 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false
export PYTHONPATH="$PWD"
(cd priority;sha256sum -c PRIMARY.sha256)
kind=$1
echo "[run-contract] run_name=iw11-$kind-first pairs_input_spec=panels.json resume_from=none resume_stage=none decode=binary eval_dataset_paths=panels.json,retain.json device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
for name in LOCK TRAIN;do sha256sum -c "$name.sha256";done
cmp TRAIN.sha256 "$CONTROL/LOCK.sha256"
case "$kind" in
  signed)
    expected=5cbdd9dc912aa2b44954959ba9ba031414c2ced76ab8cb190c2c6e5a2952939a
    ;;
  coupling)
    expected=20d2710fd53e6e06ee66fbd77e952fab8ac502d6e739f3e90d0aa8a59a1f6e57
    ;;
  query)
    expected=ba2760c474acda35ffd3a44885a4181e7b989bfc22658c7730c0c37d429f6e80
    sha256sum -c CS.sha256
    cmp CS.sha256 "$CS/LOCK.sha256"
    ;;
  *) exit 2;;
esac
echo "$expected  LOCK.sha256"|sha256sum -c -
source prepare.sh
python3 -B batches.py "$MODEL/tokenizer.json"|cmp - layout.json
python3 -B score_duel.py manifest.json "$CONTROL/fits.jsonl" "$CONTROL/results.jsonl"|cmp - "$CONTROL/verdict.json"
if [[ $kind == signed ]];then
    (cd reference;sha256sum -c MATCH.sha256)
    python3 -B score_duel.py manifest.json reference/fits.jsonl reference/results.jsonl|cmp - reference/verdict.json
    cmp reference/verdict.json "$CONTROL/verdict.json"
    python3 -B fixture.py|cmp - fixture.json
else
    sha256sum -c INTEGER.sha256
    cmp INTEGER.sha256 "$TESTED/LOCK.sha256"
    python3 -B priority/first.py signed "$CONTROL" "$TESTED"|cmp - "$TESTED/primary/verdict.json"
fi
if [[ $kind == query ]];then
    python3 -B priority/first.py coupling "$CONTROL" "$TESTED" "$CS"|cmp - "$CS/primary/verdict.json"
fi
test ! -e primary
mkdir -p runs
function require_inkling_headroom() {
    test "$(awk '/MemAvailable/ {print $2}' /proc/meminfo)" -gt 57671680
}
for g in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    key=$g
    case "$kind" in
        signed)
            key="$g-512"
            launch=(timeout 150m python3 -B experiment.py "$g" 512)
            verify=(python3 -B check_integer.py "$g" 512)
            ;;
        coupling)
            launch=(timeout 45m python3 -B train_five.py "$g")
            verify=(python3 -B trace_check.py runs "$g" panels.json)
            ;;
        query)
            launch=(timeout 60m python3 -B query_train.py "$g")
            verify=(python3 -B query_audit.py "$g" runs panels.json)
            ;;
    esac
    if [[ -e "runs/$key.receipt.json" ]];then
        "${verify[@]}"|cmp - "runs/$key.receipt.json"
        continue
    fi
    test ! -e "runs/$key"
    test ! -e "runs/$key.trace.jsonl"
    require_inkling_headroom
    echo "launch $key" "$(date -u)"
    nice -n 10 "${launch[@]}" >"runs/$key.trace.jsonl"
    "${verify[@]}" >"runs/$key.tmp"
    mv "runs/$key.tmp" "runs/$key.receipt.json"
    echo "recorded $key" "$(date -u)"
done
if [[ $kind == signed ]];then
    if [[ ! -e runs/stack.trace.jsonl ]];then
        require_inkling_headroom
        nice -n 10 timeout 12m python3 -B experiment.py stack >runs/stack.trace.jsonl
    fi
    python3 -B check_integer.py stack
fi
mkdir primary
case "$kind" in
    signed)
        python3 -B priority/first.py collect "$CONTROL" "$PWD" >primary/ledger.json
        python3 -B priority/first.py signed "$CONTROL" "$PWD" >primary/verdict.json
        ;;
    coupling)
        python3 -B priority/first.py coupling "$CONTROL" "$TESTED" "$PWD" >primary/verdict.json
        ;;
    query)
        python3 -B priority/first.py query "$CONTROL" "$TESTED" "$CS" "$PWD" >primary/verdict.json
        ;;
esac
date -u
