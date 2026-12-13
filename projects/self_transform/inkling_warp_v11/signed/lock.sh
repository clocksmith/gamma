#!/bin/bash
set -euo pipefail
shasum -a 256 DESIGN.md lattice.py direct.py experiment.py check_integer.py fixture.py fixture.json score_signed.py test_signed.py test_direct.py test_lattice.py retain.json checks.md
shasum -a 256 stage.sh start.sh lock.sh reference.sh |sed 's@  @  integer/@'
p=$(shasum -a 256 ../duel/LOCK.sha256|cut -d' ' -f1)
printf '%s  TRAIN.sha256\n' "$p"
