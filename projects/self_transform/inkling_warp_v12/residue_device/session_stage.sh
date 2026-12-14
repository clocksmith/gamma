#!/bin/bash
set -euo pipefail
p=$STUDY/inkling_warp_v12/residue_device
mkdir -p fine
cp "$p"/{session.sh,session_lock.sh,session_stage.sh} fine/
cp "$p"/{residue_session.py,audit_residue.py,SESSION.sha256} .
shasum -a 256 -c SESSION.sha256
