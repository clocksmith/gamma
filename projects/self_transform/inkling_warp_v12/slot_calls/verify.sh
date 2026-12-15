#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
extra=""
if test "$#" != 0;then test "$#" = 1 && test "$1" = --outside || exit 2
else shasum -a 256 -c RECEIPT.sha256 >/dev/null
fi
bash lock.sh |cmp - LOCK.sha256
bash lock_rank.sh |cmp - FIT.sha256
(cd ..;shasum -a 256 -c slot_calls/RESTART.sha256 >/dev/null)
python3 -B call_schedule.py --veto outside slot-layout.json |cmp - veto.json
python3 -B external_table.py |cmp - OUTSIDE.md
if test "${WITH_TENSORS:-0}" = 1;then extra=--arrays;fi
if test "$#" = 1;then
    exec nice -n 15 python3 -B test_rank.py "$extra"
fi
nice -n 15 python3 -B test_rank.py "$extra"
shasum -a 256 -c FROZEN_FITS.sha256 >/dev/null
nice -n 15 python3 -B audit_restart.py "$extra" |cmp - audit.json
python3 -B restart_table.py |cmp - RANKS.md
echo 'Training and evaluation logs, all six frozen fits, original vetoes, retention and output counts checked.'
