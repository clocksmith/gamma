#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PROOF.md PROOF.sha256 GRAPH.md CALIBRATE.md graphs.py recover_graph.py \
    choose_graph.py test_graph.py certify.c setup.sh run.sh lock.sh
