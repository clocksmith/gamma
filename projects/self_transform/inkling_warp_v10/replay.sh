#!/bin/bash
# Run in a clean, disposable directory on a Linux AVX512 host.
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
: "${MODEL:?directory containing verified Inkling text shards}"
test -z "$(ls -A)"
src="$STUDY/inkling_warp_v10"
cp "$src"/{*.py,*.sh,*.sha256,PLAN.md,prompts.json,train.json,validation.json} .
mkdir cp01
cp "$src"/cp01/{*.py,*.sh,*.sha256,PLAN.md,MECHANICS.md,data.json,tasks.json} cp01/
cp "$STUDY"/inkling_cpu_v1/{expert.c,cpu.py,receipt/verified.json} .
cp "$STUDY"/inkling_warp_v9/{fast.c,basis/engine.py,basis/transpose.c} .
cp "$STUDY"/inkling_warp_v8/cases.json .
sha256sum -c SOURCE.sha256
for kernel in fast transpose;do
    gcc -O3 -march=native -fopenmp -fPIC -shared -Wall -Werror "$kernel.c" -lm -o "$kernel.so"
done
bash retry.sh
python3 -B judge.py prompts.json train.json validation.json predictions.jsonl > verdict.json
python3 -B receipts.py >cost.json
python3 -B ordering.py >ordering.json
python3 -B report.py > TABLES.md
bash cp01/start.sh
python3 -B cp01/tokenize_fit.py >cp01/ids.json
cd cp01
python3 -B score.py data.json scores.jsonl >verdict.json
python3 -B account.py >account.json
python3 -B table.py >TABLES.md
python3 -B size.py >bytes.json
