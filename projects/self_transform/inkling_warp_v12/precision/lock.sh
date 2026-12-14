#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md start.sh stage.sh lock.sh |sed 's@  @  precision/@'
shasum -a 256 {precision_math,run_precision,test_precision,judge_precision}.py
shasum -a 256 ../residues/{enumerate_codes.py,expect.py,residue.c,site_runtime.py} ../lifts/cycle.inc|sed 's@  ../@  precision/@'
shasum -a 256 ../residues/observed.jsonl ../response/{domain.json,handoff.py}|sed 's@  ../[^/]*/@  precision/@'
printf '%s  INFERENCE.sha256\n' "$(shasum -a 256 ../inference/LOCK.sha256|cut -d' ' -f1)"
