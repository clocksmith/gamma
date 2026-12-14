#!/bin/bash
set -euo pipefail
shasum -a 256 DESIGN.md q17_graph.py q17_integer.py q17_train.py q17_score.py test_q17.py
shasum -a 256 stage.sh start.sh lock.sh |sed 's@  @  intervention/@'
(cd ../signed;shasum -a 256 lattice.py direct.py retain.json)
printf '%s  fixture_23.py\n' "$(shasum -a 256 ../query/smoke_query.py|cut -d' ' -f1)"
printf '%s  TRAIN.sha256\n' "$(shasum -a 256 ../duel/LOCK.sha256|cut -d' ' -f1)"
