#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md direct.c directory.py measure_band.py exercise.py run.sh lock.sh \
    ../carry/{LOCK.sha256,controls.json,verdict.json} ../generation/functions-run/q2.bin
sed -E 's@  ([^./][^/]*)$@  ../carry/\1@' ../carry/LOCK.sha256
