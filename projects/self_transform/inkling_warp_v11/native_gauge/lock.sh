#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PROOF.md axes.py runtime.py project.py experiment.py recap.py test_rank.py setup.sh lock.sh
shasum -a 256 ../native_phase/{RECEIPT.sha256,LOCK.sha256} ../peft_live/receipts/start.json
(cd ../native_phase && bash lock.sh|cmp - LOCK.sha256 && shasum -a 256 -c RECEIPT.sha256 >/dev/null)
