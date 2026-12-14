#!/bin/bash
set -euo pipefail
shasum -a 256 tile.c schedule.py schedule.json pins.py half_replay.py serving.py live_stream.py score_stream.py test_resident.py
shasum -a 256 PLAN.md stage.sh start.sh lock.sh |sed 's@  @  in_place/@'
(cd ../signed;shasum -a 256 lattice.py retain.json)
(cd ../field_check;shasum -a 256 independent_fields.py)
printf '%s  TRAIN.sha256\n' "$(shasum -a 256 ../duel/LOCK.sha256|cut -d' ' -f1)"
