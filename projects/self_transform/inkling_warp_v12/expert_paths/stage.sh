#!/bin/bash
set -euo pipefail
p=$STUDY/inkling_warp_v12/expert_paths
mkdir -p expert_paths
cp "$p"/{PLAN.md,lock.sh,start.sh,stage.sh,paths_forward.py,audit_paths.py,test_paths.py} expert_paths/
cp "$p"/LOCK.sha256 PATHS.sha256
shasum -a 256 -c PATHS.sha256
