#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md TRAIN.md PROOF.md turn.c test_turn.py setup.sh learn.py reference.py limits.py check_bound.py limits.json run.sh lock.sh ../phase_fourth/fourth.json
