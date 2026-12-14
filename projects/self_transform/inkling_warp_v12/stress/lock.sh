#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md stress.py bridge.c run.sh lock.sh ../residues/{enumerate_codes.py,site_runtime.py,residue.c} \
 ../lifts/{program12.py,pair.c,cycle.inc} ../siblings/group_ops.py ../response/domain.json ../inference/merge12.py
