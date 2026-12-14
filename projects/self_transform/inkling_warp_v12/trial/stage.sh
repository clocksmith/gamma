#!/bin/bash
set -euo pipefail
: "$STUDY"
test -f LOCK.sha256
src=$STUDY/inkling_warp_v12/trial
mkdir trial
cp "$src"/{PLAN.md,stage.sh,start.sh,lock.sh} trial/
cp "$src"/{trial12.py,audit_trial.py,check_trial.py} .
cp "$src/LOCK.sha256" TRIAL.sha256
shasum -a 256 -c TRIAL.sha256
