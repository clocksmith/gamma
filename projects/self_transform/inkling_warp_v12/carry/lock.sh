#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md DESIGN.md lock.sh run.sh carry.c {labels,shake,owner,oracle,compare}.py \
    ../range/{cells_range.py,matrices.jsonl,BOUND.md} ../residues/{LOCK.sha256,observed.jsonl} ../stress/stress.py
sed -E 's@  ([^./][^/]*)$@  ../residues/\1@' ../residues/LOCK.sha256
