#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md range.c build.sh lock.sh run.sh {cells,trials,matrices}_range.py \
    ../stress/{bridge.c,stress.py,trials.json} ../residues/{LOCK.sha256,observed.jsonl}
cat ../residues/LOCK.sha256 |sed -E 's@  ([^./][^/]*)$@  ../residues/\1@'
