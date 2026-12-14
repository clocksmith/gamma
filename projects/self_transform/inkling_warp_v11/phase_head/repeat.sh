#!/bin/bash
set -euo pipefail
test ! -e deploy_labeled.py
test ! -e labeled.sh
sha256sum -c REPEAT.sha256
sed "s/emit('final',sha=post,seconds=time.monotonic()-begin,main=name,/emit('final',sha=post,seconds=time.monotonic()-begin,main=frozen['main'],/" deploy_turns.py >deploy_labeled.py
sed -e 's/python3 -B deploy_turns.py/python3 -B deploy_labeled.py/' -e 's/run_name=iw11-phase-head /run_name=iw11-phase-head-replay /' pt/start.sh >labeled.sh
sha256sum -c DERIVED.sha256
bash labeled.sh
