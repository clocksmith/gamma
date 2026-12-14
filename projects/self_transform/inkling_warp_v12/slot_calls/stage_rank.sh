#!/bin/bash
set -euo pipefail
: "$STUDY"
D="$STUDY/inkling_warp_v12/slot_calls"
test -f SLOT_BASE.sha256
cp "$D"/{RANK.md,rank.sh,stage_rank.sh,lock_rank.sh,call_schedule.py,rank_factors.py,fit_calls.py,schedule.json,input-proof.json,veto.json} slot_calls/
cp "$D"/FIT.sha256 SLOT_FIT.sha256
shasum -a 256 -c SLOT_FIT.sha256
