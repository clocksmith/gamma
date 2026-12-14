#!/bin/bash
set -euo pipefail
shasum -a 256 RANK.md rank.sh stage_rank.sh lock_rank.sh call_schedule.py rank_factors.py fit_calls.py schedule.json input-proof.json veto.json |sed 's@  @  slot_calls/@'
printf '%s  SLOT_BASE.sha256\n' "$(shasum -a 256 LOCK.sha256 |cut -d' ' -f1)"
