#!/bin/bash
# Extend only the packet site checks, leaving the earlier frozen source untouched.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
trial_dir=$(mktemp -d)
export PATH_SEARCH="$trial_dir/trellis.so"
export PYTHONPATH=".:$trial_dir:../radius:../phase_path:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel"
finish_pivot(){
    for f in budget_map.py pt_packet.py trellis.so;do
        if test -f "$trial_dir/$f";then unlink "$trial_dir/$f";fi
    done
    rmdir "$trial_dir"
}
trap finish_pivot EXIT
python3 -B - "$trial_dir" <<'PY'
from pathlib import Path
import sys
for old in ['../complex_budget/budget_map.py','../phase_path/pt_packet.py']:
    s=Path(old).read_text()
    assert s.count('site in (11,17,23)')==1
    dest=Path(sys.argv[1])/Path(old).name
    dest.write_text(s.replace('site in (11,17,23)','site in (8,14,20)'))
PY
cc -std=c11 -O3 -ffp-contract=off -fno-fast-math -fPIC -shared -Wall -Wextra -Werror ../phase_path/search.c -o "$PATH_SEARCH" -lm
