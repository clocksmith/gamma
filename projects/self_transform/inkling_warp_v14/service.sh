#!/usr/bin/env bash
# Recreate the pinned v12 read-only CPU runtime. Run from a full Gamma checkout.
set -euo pipefail
umask 077
runner=$(cd "$(dirname "$0")" && pwd)
study=$(dirname "$runner")
v12="$study/inkling_warp_v12"
v11="$study/inkling_warp_v11"
: "${1:?Provide a fresh service directory}"
mkdir "$1"
cd "$1"
cp "$study"/inkling_warp_v9/fast.c "$study"/inkling_warp_v9/basis/{engine.py,transpose.c} .
cp "$study"/inkling_warp_v10/{build.py,map.py,prompts.json,run.py,train.json} .
cp "$study"/inkling_cpu_v1/cpu.py .
cp "$study"/inkling_cpu_v1/check.mjs .
cp "$v11"/peft_check/compare.py "$v11"/peft_live/{public_data.py,peft_grid.py,peft_session.py} .
cp "$v11"/duel/batches.py .
cp "$v11"/signed/retain.json "$v12"/teachers/{corpus.py,measure.py} .
cp "$v12"/workflows/{check_policy.py,policy_data.py,run_policy.py,scenes.py} .
cp "$v12"/languages/{full_lora.py,inventory.json,lang_inputs.py,languages.json,play_language.py,reader12.py,routed.c,semantics.py,translate.py} .
cp "$v12"/learn/{derivative.py,backprop.py,factor12.py} "$v12"/turns/{incremental.py,read_cases.py} .
cp "$v12"/generation/{stream12.py,target_loss.py,learn_seq.py} .
cp "$v12"/siblings/{compact.py,group_fit.py,group_ops.py,gqa_pair.c} "$v12"/lifts/{gqa.py,pair.c,cycle.inc,program12.py} .
sha256sum -c --quiet "$runner/BUILD.sha256"
: "${MODEL:?Provide the absolute checkpoint directory}" "${BLAKE:?Provide Doppler src/storage/blake3.js}"
echo "8b10e1697b9eac0c479c7aff1f4789bf4226f98f7c4b6f26cc55052723f57985  $BLAKE" | sha256sum -c --quiet
nice -n 10 node check.mjs "$MODEL" "$BLAKE" >verified.json
echo "93959caade7c69681635b4e9b3befd0b2e9a9f40a5f3de3a969550992ea1d32d  verified.json" | sha256sum -c --quiet
"${PYTHON_BIN:-python3}" -B build.py
"${PYTHON_BIN:-python3}" -B map.py
for k in fast transpose
do
    gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror "$k.c" -lm -o "$k.so"
done
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror routed.c -o routed.so
gcc -O3 -std=c11 -march=native -fopenmp -shared -fPIC -Wall -Wextra -Werror gqa_pair.c -o libdeskrank.so
sha256sum -c --quiet "$runner/SERVICE.sha256"
