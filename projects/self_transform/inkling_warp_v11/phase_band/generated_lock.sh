#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md SCORE.md setup.sh band.c screen.py ledger.py test_band.py estimate_band.py estimate.sh generated_lock.sh
shasum -a 256 ../phase_protect/{graphs.py,certify.c,recover_graph.py,rates.json,structures.json,LOCK.sha256} ../phase_stream/wide.c
shasum -a 256 ../phase_fleet/verdict.json ../phase_many/{observed/inventory.json,LOCK.sha256}
(cd ../phase_many;bash lock.sh|cmp - LOCK.sha256)
(cd ../phase_protect;bash lock.sh|cmp - LOCK.sha256)
