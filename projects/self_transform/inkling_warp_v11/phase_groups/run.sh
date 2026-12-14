#!/bin/bash
set -euo pipefail
bash lock.sh|cmp - LOCK.sha256
export PYTHONDONTWRITEBYTECODE=1 VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
start=$PWD
export PYTHONPATH="$start:$start/../phase_four:$start/../phase_prices"
work=$(mktemp -d)
cleanup() {
    for name in solve;do
        if test -f "$work/$name";then unlink "$work/$name";fi
    done
    rmdir "$work"
}
trap cleanup EXIT
test ! -e extensions.json
echo "[run-contract] run_name=iw11-phase-groups pairs_input_spec=LOCK.sha256 resume_from=none resume_stage=none decode=greedy eval_dataset_paths=finite device=cpu schedule=mixed_from_start runtime_mode=cpu sweep_mode=after_train"
nice -n 10 python3 -B index_two.py >extensions.json
nice -n 10 python3 -B driver.py|nice -n 10 c++ -x c++ -std=c++17 -Wall -Wextra -Werror -O3 - -o "$work/solve"
nice -n 10 python3 -B complete.py input|nice -n 10 "$work/solve" >products.txt
nice -n 10 python3 -B complete.py check >enumeration.json
nice -n 10 python3 -B check_prices.py >verdict.json
head -5 verdict.json
