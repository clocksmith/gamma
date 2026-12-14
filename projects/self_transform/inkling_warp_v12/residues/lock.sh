#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md codes.json test.json lock.sh run.sh residue.c {enumerate_codes,measure_codes,site_runtime,expect}.py \
  ../response/{handoff.py,domain.json} ../lifts/{program12.py,pair.c,cycle.inc} ../siblings/{group_ops,compact}.py \
  ../inference/{full.json,live_menu.py,merge12.py} ../gqa_cpu/{test_engine,engine_gqa}.py ../packed_cpu/checked.py \
  ../generation/functions-run/{sibling,cross,real,shift,no-both,q2}.bin ../punctuation/images.json
