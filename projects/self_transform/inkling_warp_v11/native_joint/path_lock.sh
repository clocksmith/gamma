#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md FORMAT.md TRAIN.md strip.c paths.c joint.py storage.py fit_paths.py setup.sh test_storage.py path_lock.sh
shasum -a 256 ../native_phase/{RECEIPT.sha256,LOCK.sha256} ../native_gauge/{axes.py,project.py,runtime.py,experiment.py,LOCK.sha256}
(cd ../native_phase && bash lock.sh |cmp - LOCK.sha256 && shasum -a 256 -c RECEIPT.sha256 >/dev/null)
(cd ../native_gauge && bash lock.sh |cmp - LOCK.sha256)
