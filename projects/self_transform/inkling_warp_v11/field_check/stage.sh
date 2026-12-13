#!/bin/bash
set -euo pipefail
: "${STUDY:?absolute path to projects/self_transform}"
test -z "$(ls -A)"
cp "$STUDY"/inkling_warp_v11/field_check/{PLAN.md,independent_fields.py,run_field_check.sh,stage.sh,test_fields.py,compare_synthetic.py,CHECK.sha256} .
shasum -a 256 -c CHECK.sha256
