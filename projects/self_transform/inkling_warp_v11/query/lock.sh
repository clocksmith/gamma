#!/bin/bash
set -euo pipefail
shasum -a 256 qr.py reference.py check_query.py pin.sh PIN_CODE.sha256 test_query.py pins.json pin.txt
shasum -a 256 query_window.py query_fit.py query_train.py query_score.py query_audit.py test_query_score.py smoke_query.py
shasum -a 256 PLAN.md PLAN.sha256 stage.sh start.sh lock.sh |sed 's@  @  query/@'
printf '%s  CS.sha256\n' "$(shasum -a 256 ../coupling/LOCK.sha256|cut -d' ' -f1)"
