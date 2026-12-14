#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md PROOF.md shell.py carrier.c carrier.py reference.py test_shell.py measure.py audit.py setup.sh lock.sh
shasum -a 256 ../fold/{calibrate.py,foldcode.py,bound.py,independent.py,initial.json}
