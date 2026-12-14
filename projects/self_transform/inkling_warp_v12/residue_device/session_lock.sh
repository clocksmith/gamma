#!/bin/bash
set -euo pipefail
shasum -a 256 session.sh session_lock.sh session_stage.sh|sed 's@  @  fine/@'
shasum -a 256 residue_session.py audit_residue.py
shasum -a 256 ../hybrid/{deployed.py,judge_hybrid.py,hybrid-run/sibling.json} |sed 's@  ../hybrid/@  @'
printf '%s  PRECISION.sha256\n' "$(shasum -a 256 ../precision/LOCK.sha256|cut -d' ' -f1)"
printf '%s  HYBRID.sha256\n' "$(shasum -a 256 ../hybrid/HYBRID.sha256|cut -d' ' -f1)"
