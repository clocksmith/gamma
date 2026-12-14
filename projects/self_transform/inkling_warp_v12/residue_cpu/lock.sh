#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md lock.sh start.sh stage.sh covered.c fine_cpu.py check_fine.py race.py judge_race.py mac-check.json
shasum -a 256 ../packed_cpu/{vector.c,checked.py} ../siblings/{gqa_pair.c,group_ops.py} ../gqa_cpu/{packed_gqa.c,engine_gqa.py,measure_gqa.py,verify_gqa.py,test_engine.py} ../inference/{merge12.py,live_menu.py} ../residues/{residue.c,site_runtime.py,observed.jsonl} ../lifts/{cycle.inc,pair.c,program12.py} ../stress/trials.json ../residue_device/guard_device.py ../hybrid/pipe_gqa.py ../doppler/generate12.py ../response/{handoff.py,domain.json} ../punctuation/images.json ../generation/functions-run/{sibling,cross,real,no-both,q2,shift}.bin |sed -E 's@  ../[^/]*/@  @'
