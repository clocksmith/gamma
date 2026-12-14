#!/bin/bash
set -euo pipefail
v=$STUDY/inkling_warp_v12
cp "$v"/residue_cpu/{PLAN.md,lock.sh,start.sh,stage.sh,covered.c,fine_cpu.py,check_fine.py,race.py,judge_race.py,mac-check.json,LOCK.sha256} .
cp "$v"/packed_cpu/{vector.c,checked.py} "$v"/siblings/{gqa_pair.c,group_ops.py} "$v"/gqa_cpu/{packed_gqa.c,engine_gqa.py,measure_gqa.py,verify_gqa.py,test_engine.py} "$v"/inference/{merge12.py,live_menu.py} "$v"/residues/{residue.c,site_runtime.py,observed.jsonl} "$v"/lifts/{cycle.inc,pair.c,program12.py} "$v"/stress/trials.json "$v"/residue_device/guard_device.py "$v"/hybrid/pipe_gqa.py "$v"/doppler/generate12.py "$v"/response/{handoff.py,domain.json} "$v"/punctuation/images.json .
mkdir -p functions-run
cp "$v"/generation/functions-run/{sibling,cross,real,no-both,q2,shift}.bin functions-run/
shasum -a 256 -c LOCK.sha256
