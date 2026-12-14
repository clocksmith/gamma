#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 PLAN.md pt_code.py pt_train.py pt_check.py path_dp.py search.c setup.sh test_path.py train.sh synthetic_lock.sh
