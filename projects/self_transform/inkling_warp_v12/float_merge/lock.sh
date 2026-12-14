#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 PLAN.md PROOF.md change.c recovery.h control.py measure_float.py finite.py finite.json lock.sh \
  ../response/domain.json ../response/handoff.py ../generation/functions-run/rank4.bin \
  ../workflows/policies-run/{A,B}/rank4.bin ../decisions/decisions-run/rank4.bin
