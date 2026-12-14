#!/bin/bash
set -euo pipefail
: "$STUDY" "$SLOT_INPUTS"
S="$STUDY"/inkling_warp_v12/slot_calls
mkdir -p slot_calls
cp "$S"/{PLAN.md,FROZEN.md,stage.sh,collect.sh,lock.sh,capture_calls.py,slot_data.py,slot_score.py,slot_words.py,slot-layout.json} slot_calls/
cp "$S"/../workflows/policies-verdict.json .
cp "$SLOT_INPUTS" slot_calls/slot-inputs.json
cp "$S"/LOCK.sha256 SLOT_BASE.sha256
shasum -a 256 -c SLOT_BASE.sha256
