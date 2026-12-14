#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh|cmp - LOCK.sha256
d=$(mktemp -d)
trap 'for f in "$d"/{functions.json,retain.json,functions-run,precision};do if test -L "$f";then unlink "$f";fi;done;rmdir "$d"' EXIT
ln -s "$PWD"/../generation/functions.json "$d/functions.json"
ln -s "$PWD"/../generation/functions-run "$d/functions-run"
ln -s "$PWD"/../residues "$d/precision"
ln -s "$PWD"/../../inkling_warp_v11/signed/retain.json "$d/retain.json"
export PYTHONPATH=../generation:../inference
python3 -B judge_precision.py precision-run "$d"|cmp - precision-verdict.json
python3 -B tabulate_precision.py |cmp - TABLES.md
echo 'Recomputed projection and logit errors, full functions and eight returns from saved receipts.'
