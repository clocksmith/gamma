#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../peft_live:../peft_check
shasum -a 256 -c RECEIPT.sha256
bash lock.sh|cmp - LOCK.sha256
(cd ../peft_live;shasum -a 256 -c SPECTRA.sha256 >/dev/null)
python3 -B compare_cx.py measured |cmp - verdict.json
python3 -B tables.py |cmp - TABLES.md
if [[ ${WITH_TENSORS:-0} == 1 ]];then python3 -B test_complex.py;fi
