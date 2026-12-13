#!/bin/bash
set -euo pipefail
shasum -a 256 fit_step.py pair_map.py train_five.py window.py trace_check.py decision_check.py test_{decisions,fit_step,pair_map,window}.py smoke_fit.py smoke_pipe.py
shasum -a 256 PLAN.md PLAN.sha256 stage.sh start.sh lock.sh |sed 's@  @  cs/@'
prev=$(shasum -a 256 ../signed/LOCK.sha256|cut -d' ' -f1)
printf '%s  INTEGER.sha256\n' "$prev"
