#!/bin/bash
set -euo pipefail
shasum -a 256 stage.sh start.sh lock.sh PLAN.md PLAN.sha256 PUBLIC.md |sed 's@  @  fq/@'
shasum -a 256 finite_fit.py deploy.py live.py joint_score.py audit_transfer.py test_route.py test_joint.py smoke_transfer.py
(cd ../fold;shasum -a 256 foldcode.py initial.json)
printf '%s  READOUT.sha256\n' "$(shasum -a 256 ../bithead/LOCK.sha256|cut -d' ' -f1)"
