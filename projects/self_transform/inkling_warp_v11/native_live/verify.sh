#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B select_live.py ../native_joint |cmp - eligible.json
here="$PWD"
export STUDY=$(cd ../..;pwd)
pack=$(mktemp -d)
trap 'rm -rf "$pack"' EXIT
(
  cd "$pack"
  bash "$here/stage.sh"
  for manifest in LOCK LOOP PUBLIC TRAIN;do shasum -a 256 -c "$manifest.sha256" >/dev/null;done
  python3 -B test_live.py
  python3 -B live_grade.py "$here/observed" "$here/../native_joint/measured" |cmp - "$here/observed/verdict.json"
  export PYTHONPATH="$PWD"
  python3 -B "$here/live_tables.py" "$here/observed" "$here/../native_joint/measured" |cmp - "$here/TABLES.md"
  if [[ "${WITH_TENSORS:-0}" == 1 ]];then
      export CELLS_LIB="$pack/cells.so"
      export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
      cc -std=c11 -O3 -Wall -Wextra -Werror -fno-fast-math -ffp-contract=off -fPIC -shared native_joint/strip.c native_joint/paths.c -o "$CELLS_LIB" -lm
      nice -n 10 python3 -B test_live.py --arrays
  fi
)
