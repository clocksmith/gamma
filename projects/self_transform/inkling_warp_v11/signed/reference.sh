#!/bin/bash
# Run from the CPU stage. Only consume complete, independently rescored LoRA endpoints.
set -euo pipefail
: "${CONTROL:?absolute path of a completed duel run}"
test ! -e reference
cmp TRAIN.sha256 "$CONTROL/LOCK.sha256"
python3 -B score_duel.py manifest.json "$CONTROL/fits.jsonl" "$CONTROL/results.jsonl" |cmp - "$CONTROL/verdict.json"
for group in solo-S2 binding-S2 solo-S4 binding-S4 binding-S1;do
    python3 -B -c 'from pathlib import Path
import check_control,sys,json
print(json.dumps(check_control.check(sys.argv[1],Path(sys.argv[2])/"runs"),indent=2,allow_nan=False))' "$group" "$CONTROL" |cmp - "$CONTROL/runs/$group.receipt.json"
done
mkdir reference
cp -R "$CONTROL"/{fits.jsonl,results.jsonl,verdict.json,runs} reference/
(cd reference;find . -type f ! -name MATCH.sha256 |LC_ALL=C sort |xargs sha256sum > MATCH.sha256)
