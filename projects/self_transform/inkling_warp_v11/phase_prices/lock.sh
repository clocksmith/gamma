#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md BOUND.md profiles.py certify.py lock.sh
shasum -a 256 ../phase_four/{ENUM.sha256,recount.py,cross_group.py,classes.py,products.cpp}
