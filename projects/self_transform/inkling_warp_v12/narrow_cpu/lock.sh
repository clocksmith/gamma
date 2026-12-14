#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
printf '%s\n' PLAN.md TRIAL.md BOUNDS.md registered.c registered.h wide.h synthetic.py test-arm.json \
  owner.py race.py audit_fast.py arm.json arm-verified.json build.sh stage.sh launch.sh lock.sh \
  ../narrow_merge/{cells.h,live.c,live.py,direct.json,schedule.json} \
  ../float_merge/{PLAN.md,recovery.h} \
  ../response/handoff.py ../generation/functions-run/rank4.bin ../workflows/policies-run/{A,B}/rank4.bin \
  ../decisions/decisions-run/rank4.bin | LC_ALL=C sort -u | while read -r k; do shasum -a 256 "$k"; done
