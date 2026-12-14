#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md FROZEN.md stage.sh collect.sh lock.sh capture_calls.py slot_data.py slot_score.py slot_words.py slot-layout.json |sed 's@  @  slot_calls/@'
printf '%s  POLICIES.sha256\n' "$(shasum -a 256 ../workflows/LOCK.sha256 |cut -d' ' -f1)"
printf '%s  policies-verdict.json\n' "$(shasum -a 256 ../workflows/policies-verdict.json |cut -d' ' -f1)"
