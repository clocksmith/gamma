#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 PLAN.md schedule.json PROOF.md cells.h test_cells.c challenge.py direct.py finite.json freeze.sh \
  ../float_merge/{recovery.h,measured.json,control.py,PLAN.md,LOCK.sha256} \
  ../response/domain.json ../response/handoff.py ../generation/functions-run/rank4.bin \
  ../workflows/policies-run/{A,B}/rank4.bin ../decisions/decisions-run/rank4.bin
