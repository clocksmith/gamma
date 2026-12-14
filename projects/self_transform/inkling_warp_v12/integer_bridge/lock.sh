#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
printf '%s\n' PLAN.md GROUP.md PROOF.md CLOCK.md BEFORE.sha256 \
 oracle.py pooled.py grouped.json refusal.py refused.json bridge.c codec.h holder.py test_entry.c test_bridge.py \
 checked-mac.json trajectory.py audit.py audited.json clock.py evaluate.py macros.json mac/*.json \
 env.sh compile.sh verify.sh replay.sh launch.sh lock.sh \
 ../narrow_cpu/{registered.c,registered.h,wide.h,owner.py} \
 ../narrow_merge/{cells.h,live.c,live.py,direct.json,schedule.json} \
 ../float_merge/{PLAN.md,recovery.h,measured.json} \
 ../response/handoff.py ../generation/functions-run/rank4.bin ../workflows/policies-run/{A,B}/rank4.bin \
 ../decisions/decisions-run/rank4.bin | LC_ALL=C sort -u | while read -r k; do shasum -a 256 "$k"; done
