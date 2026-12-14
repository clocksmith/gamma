#!/bin/bash
set -euo pipefail
shasum -a 256 PLAN.md device12.mjs generate12.py pair12.wgsl parse12.mjs test_device.mjs start.sh lock.sh expected.json
shasum -a 256 ../lifts/{pair.c,program12.py,cycle.inc} ../../inkling_warp_v9/switch/merkle_sha256.wgsl|sed -E 's@  .*/@  @'
