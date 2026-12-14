#!/bin/bash
set -euo pipefail
shasum -a 256 capture.py test_capture.py check_capture.py identity.json identity.py
shasum -a 256 ACQUISITION.md capture_lock.sh capture_stage.sh capture_start.sh |sed 's@  @  taps/@'
printf '%s  TURN.sha256\n' "$(shasum -a 256 ../complex_turn/LOCK.sha256|cut -d' ' -f1)"
