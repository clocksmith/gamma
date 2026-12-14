#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md lock.sh run.sh choose.py certificate.py test_choose.py
shasum -a 256 ../phase_groups/{LOCK.sha256,physical.json}
shasum -a 256 ../phase_four/{classes.py,classes.json,recount.py,cross_group.py}
shasum -a 256 ../phase_prices/profiles.py
shasum -a 256 ../phase_many/verdict.json ../phase_many/observed/s??.json
