#!/bin/bash
set -euo pipefail
bash fixed.sh|cmp - FIXED.sha256
shasum -a 256 lock.sh run.sh FIXED.sha256 audit_stream.py decoder.bin projected.json \
  ../phase_fleet/{verdict.json,archive/conclusion.json} \
  ../phase_channel/{frozen.json,decision.json,check_bound.py,limits.py,trial.json} \
  ../phase_many/observed/inventory.json ../phase_many/observed/s[01][0-9].json
