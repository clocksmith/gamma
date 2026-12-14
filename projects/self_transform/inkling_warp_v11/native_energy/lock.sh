#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PROOF.md energy.py observations.py stream.py collect.py count_again.py test_energy.py setup.sh lock.sh
shasum -a 256 ../native_phase/{RECEIPT.sha256,LOCK.sha256}
shasum -a 256 ../peft_live/receipts/start.json
(cd ../native_phase && bash lock.sh|cmp - LOCK.sha256 && shasum -a 256 -c RECEIPT.sha256 >/dev/null)
