#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PROOF.md summary_exact.py propose.py proof_int.py test_bounds.py replay_rank.py measure_exact.py lock.sh ../phase_response/FIT.sha256
